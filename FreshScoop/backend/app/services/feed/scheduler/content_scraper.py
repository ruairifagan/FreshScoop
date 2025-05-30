"""Feed content scraping functionality for the scheduler."""
import logging
import requests
import feedparser
import time
from datetime import datetime
import re
from ....database.models import Feed, Article
from ..anti_scraping import add_random_delay, get_domain_specific_config, ScrapingMetrics, analyze_scraping_difficulty
logger = logging.getLogger(__name__)

def process_feed_with_metrics(feed: Feed, db):
    """
    Process a feed and track metrics about its success.
    
    Args:
        feed: The Feed object to process
        db: Database session
        
    Returns:
        tuple: (success, articles_added, error_message)
    """
    start_time = time.time()
    article_count_before = db.query(Article).filter(Article.feed_id == feed.id).count()
    success = False
    error_message = None
    scraping_failures_count = 0
    try:
        feed.fetch_count = (feed.fetch_count or 0) + 1
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8', 'Accept-Language': 'en-US,en;q=0.5', 'Accept-Encoding': 'gzip, deflate, br'}
        response = requests.get(feed.url, headers=headers, timeout=15)
        response.raise_for_status()
        parsed_feed = feedparser.parse(response.content)
        if not parsed_feed.entries:
            logger.warning(f'No entries found in feed: {feed.url}')
            error_message = 'No entries found in feed'
            feed.error_count = (feed.error_count or 0) + 1
            feed.last_error = error_message
            db.commit()
            return (False, 0, error_message)
        feed.description = parsed_feed.feed.get('description', feed.description)
        feed.icon_url = parsed_feed.feed.get('image', {}).get('href', feed.icon_url)
        feed.last_fetched = datetime.utcnow()
        meta_data = feed.meta_data or {}
        meta_data.update({'feed_title': parsed_feed.feed.get('title'), 'language': parsed_feed.feed.get('language'), 'publisher': parsed_feed.feed.get('publisher'), 'copyright': parsed_feed.feed.get('rights'), 'updated': parsed_feed.feed.get('updated'), 'generator': parsed_feed.feed.get('generator')})
        feed.meta_data = {k: v for k, v in meta_data.items() if v is not None}
        db.commit()
        consecutive_failures = 0
        max_consecutive_failures = 3
        articles_processed = 0
        for entry in parsed_feed.entries:
            articles_processed = articles_processed + 1
            if articles_processed <= 5 and consecutive_failures >= max_consecutive_failures:
                logger.warning(f'First {consecutive_failures} articles failed to scrape for feed {feed.title}, moving to next feed')
                error_message = f'Initial {consecutive_failures} articles failed to scrape'
                current_article_count = db.query(Article).filter(Article.feed_id == feed.id).count()
                articles_added = current_article_count - article_count_before
                if articles_added > 0:
                    feed.articles_added = (feed.articles_added or 0) + articles_added
                    feed.last_success_at = datetime.utcnow()
                    db.commit()
                return (False, articles_added, error_message)
                
            article_url = entry.get('link')
            if not article_url:
                logger.warning('Entry without URL, skipping')
                continue
                
            existing = db.query(Article).filter(Article.url == article_url).first()
            if existing:
                logger.debug(f'Article already exists with URL: {article_url}')
                consecutive_failures = 0
                continue
                
            try:
                success = process_entry(entry, feed, db)
                if success:
                    consecutive_failures = 0
                else:
                    consecutive_failures = consecutive_failures + 1
                    scraping_failures_count = scraping_failures_count + 1
            except Exception as entry_error:
                logger.warning(f'Error processing feed entry: {entry_error}')
                consecutive_failures = consecutive_failures + 1
                scraping_failures_count = scraping_failures_count + 1
                
        article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
        articles_added = article_count_after - article_count_before
        feed.success_count = (feed.success_count or 0) + 1
        if articles_added > 0:
            feed.error_count = 0
        feed.articles_added = (feed.articles_added or 0) + articles_added
        feed.last_success_at = datetime.utcnow()
        if articles_added > 0:
            if feed.priority_tier and feed.priority_tier > 0:
                feed.priority_tier = feed.priority_tier - 1
        else:
            if feed.priority_tier is not None and feed.priority_tier < 10:
                feed.priority_tier = feed.priority_tier + 1
        db.commit()
        success = True
        if articles_added > 0:
            logger.info(f'Successfully processed feed: {feed.title} - Added {articles_added} articles with {scraping_failures_count} failures')
        else:
            logger.info(f'Processed feed {feed.title} but found no new articles to add')
        return (success, articles_added, None)
        
    except Exception as e:
        error_message = str(e)
        logger.error(f'Error processing feed {feed.url}: {error_message}')
        db.rollback()
        try:
            feed.error_count = (feed.error_count or 0) + 1
            feed.last_error = error_message[:255]
            if feed.error_count > 3 and feed.priority_tier is not None and (feed.priority_tier < 10):
                feed.priority_tier = feed.priority_tier + 1
            db.commit()
        except Exception as commit_error:
            logger.error(f'Error updating feed error status: {commit_error}')
            db.rollback()
        article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
        articles_added = article_count_after - article_count_before
        if articles_added > 0:
            try:
                feed.articles_added = (feed.articles_added or 0) + articles_added
                db.commit()
            except Exception:
                db.rollback()
        return (False, articles_added, error_message)

def process_entry(entry, feed: Feed, db):
    """
    Process a single entry from a feed.
    
    Args:
        entry: The feedparser entry to process
        feed: The Feed model instance
        db: Database session
        
    Returns:
        bool: True if article was successfully added
    """
    article_url = entry.get('link')
    if not article_url:
        return False
    existing = db.query(Article).filter(Article.url == article_url).first()
    if existing:
        return False
    try:
        published = entry.get('published_parsed') or entry.get('updated_parsed')
        published_at = datetime(*published[:6]) if published else datetime.utcnow()
        article = Article(feed_id=feed.id, title=entry.get('title', 'Untitled'), url=article_url, author=entry.get('author', ''), description=entry.get('summary', ''), content=entry.get('content', [{}])[0].get('value', '') if 'content' in entry else '', published_at=published_at, image_url=extract_image(entry))
        db.add(article)
        db.commit()
        return True
    except Exception as e:
        logger.error(f'Error processing article {article_url}: {e}')
        db.rollback()
        return False

def extract_image(entry):
    """Extract image URL from a feed entry"""
    if 'media_content' in entry and entry['media_content']:
        for media in entry['media_content']:
            if media.get('type', '').startswith('image/'):
                return media.get('url')
    if 'links' in entry:
        for link in entry['links']:
            if link.get('type', '').startswith('image/'):
                return link.get('href')
    if 'content' in entry and entry['content']:
        content = entry['content'][0].get('value', '')
        img_match = re.search('<img[^>]+src=\"([^\">]+)\"', content)
        if img_match:
            return img_match.group(1)
    return None