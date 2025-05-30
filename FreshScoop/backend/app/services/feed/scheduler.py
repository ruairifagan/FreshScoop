import logging
import feedparser
import os
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import requests
import random
import time
from urllib.parse import urlparse
import threading
import json
import heapq
from collections import defaultdict
import newspaper
from newspaper import Article as NewsArticle
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from .anti_scraping import create_newspaper_config, add_random_delay, get_domain_specific_config, ScrapingMetrics, analyze_scraping_difficulty, is_problematic_domain, get_domain_config_for_problematic_site, create_advanced_headers
from ...database.base import SessionLocal
from ...database.models import Feed, Article
from ...core.config import settings
from .service import feed_service
from ...services.topic_modeling import topic_modeling_service
from ...services.article.keyword_extractor import get_all_terms
logger = logging.getLogger(__name__)

class FeedScheduler:
    """Scheduler for periodic RSS feed fetching"""

    def __init__(self):
        """Initialize the feed scheduler"""  # inserted
        self.scheduler = None
        self.feed_service = feed_service
        self._stop_event = threading.Event()
        self._scheduler_thread = None
        self.feed_success_rates = {}
        self.feed_priority_queue = []
        self.feed_queue_lock = threading.Lock()
        self.problematic_feeds_queue = []

    def start(self):
        """Start the scheduler"""  # inserted
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            logger.warning('Scheduler is already running')
            return
        logger.info('Starting RSS feed scheduler')
        self._stop_event.clear()
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()
        self.scheduler = type('DummyScheduler', (), {'running': True})()
        logger.info('Scheduler started successfully')

    def stop(self):
        """Stop the scheduler"""  # inserted
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            logger.info('Stopping RSS feed scheduler')
            self._stop_event.set()
            self._scheduler_thread.join(timeout=10)
            logger.info('Scheduler stopped successfully')
            if hasattr(self, 'scheduler'):
                self.scheduler.running = False
        else:  # inserted
            logger.warning('Scheduler is not running')

    def _scheduler_loop(self):
        """Simple loop that runs fetch_all_feeds at regular intervals"""  # inserted
        interval_seconds = settings.FEED_FETCH_INTERVAL_MINUTES or 30 or 60
        self.fetch_all_feeds()
        while not self._stop_event.is_set():
            if self._stop_event.wait(timeout=interval_seconds):
                return
            try:
                self.fetch_all_feeds()
            except Exception as e:
                logger.error(f'Error in scheduler loop: {e}')

    def fetch_all_feeds(self):
        """Fetch all active feeds from the database"""  # inserted
        logger.info('=============================================')
        logger.info('STARTING SCHEDULED FEED FETCH TASK')
        logger.info(f'Current time: {datetime.utcnow().isoformat()}')
        logger.info('=============================================')
        database_url = os.environ.get('DATABASE_URL', str(settings.SQLALCHEMY_DATABASE_URI))
        masked_url = database_url.split('@')[0] + '@*****' if '@' in database_url else database_url
        logger.info(f'Using database URL: {masked_url}')
        try:
            engine = create_engine(database_url)
            SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
            db = SessionMaker()
            feeds = db.query(Feed).filter(Feed.is_active == True).all()
            logger.info(f'Found {len(feeds)} active feeds to process')
            with self.feed_queue_lock:
                self.feed_priority_queue = []
                for feed in feeds:
                    priority = self._calculate_feed_priority(feed)
                    heapq.heappush(self.feed_priority_queue, (priority, feed.id, feed))
                priority_stats = defaultdict(int)
                for p, _, _ in self.feed_priority_queue:
                    priority_tier = p + 10
                    priority_stats[priority_tier] = 1
                for tier, count in sorted(priority_stats.items()):
                    logger.info(f'Priority tier {tier}: {count} feeds')
                if self.problematic_feeds_queue:
                    logger.info(f'Adding {len(self.problematic_feeds_queue)} problematic feeds back to the queue with lower priority')
                    for feed in self.problematic_feeds_queue:
                        heapq.heappush(self.feed_priority_queue, (100, feed.id, feed))
                    self.problematic_feeds_queue = []
                feeds_processed = 0
                problematic_count = 0
                successful_count = 0
                articles_added_total = 0
                logger.info('Processing feeds in priority order')
                while self.feed_priority_queue and (not self._stop_event.is_set()):
                    with self.feed_queue_lock:
                        if not self.feed_priority_queue:
                            break
                        initial_article_count = db.query(Article).filter(Article.feed_id == feed.id).count()
                        logger.info(f'Processing feed (priority: {priority}, tier: {feed.priority_tier}): {feed.title}')
                        success, added_count, error_msg = self._process_feed_with_metrics(feed, db)
                        self._update_feed_success_rate(feed.id, success, added_count)
                        articles_added_total = articles_added_total + added_count
                        if success:
                            successful_count = successful_count + 1
                            if added_count > 0:
                                logger.info(f'Feed {feed.title} successfully added {added_count} articles')
                            else:  # inserted
                                logger.info(f'Feed {feed.title} processed successfully but no new articles were found')
                        else:  # inserted
                            if added_count == 0:
                                logger.warning(f'Feed {feed.title} failed with error: {error_msg}')
                                self.problematic_feeds_queue.append(feed)
                                problematic_count = problematic_count + 1
                            else:  # inserted
                                logger.warning(f'Feed {feed.title} added {added_count} articles but had an error: {error_msg}')
                        feeds_processed = feeds_processed + 1
                        if not self._stop_event.is_set() and feeds_processed < len(feeds):
                            add_random_delay(0.5, 1.5)
                        logger.error(f'Error processing feed {feed.url}: {e}')
                        self.problematic_feeds_queue.append(feed)
                        problematic_count = problematic_count + 1
                logger.info('Feed processing summary:')
                logger.info(f'- Total processed: {feeds_processed} feeds')
                logger.info(f'- Successful: {successful_count} feeds')
                logger.info(f'- Problematic: {problematic_count} feeds (will retry later)')
                logger.info(f'- Total articles added: {articles_added_total}')
                if self.problematic_feeds_queue:
                    problematic_feed_names = ', '.join([f.title for f in self.problematic_feeds_queue[:5]])
                    if len(self.problematic_feeds_queue) > 5:
                        problematic_feed_names = problematic_feed_names 6 6 | f' and {len(self.problematic_feeds_queue) - 5} more'
                    logger.info(f'Problematic feeds: {problematic_feed_names}')
                logger.info('=============================================')
                logger.info('COMPLETED FEED FETCHING TASK')
                logger.info('=============================================')
                else:  # inserted
                    priority, feed_id, feed = heapq.heappop(self.feed_priority_queue)
                else:  # inserted
                    try:
                        pass  # postinserted
                    except Exception as e:
                        pass  # postinserted
        except Exception as e:
                logger.error(f'Error in fetch_all_feeds task: {e}')
                logger.info('=============================================')
                logger.info('FEED FETCH TASK FAILED')
                logger.info('=============================================')
                    db.close()

    def _calculate_feed_priority(self, feed):
        """
        Calculate priority for a feed based on historical success rate.
        Lower number = higher priority
        
        Returns:
            int: Priority value (0-100, lower is higher priority)
        """
        priority = feed.priority_tier + 10 if feed.priority_tier is not None else 50
        if feed.fetch_count and feed.fetch_count > 0:
            success_rate = feed.success_count / feed.fetch_count
            priority = int(100 - (success_rate * 100))
        else:
            success_rate = self.feed_success_rates.get(feed.id, {}).get('rate', 0.5)
            priority = int(100 - (success_rate * 100))
        
        if feed.scraping_difficulty and feed.scraping_difficulty > 1:
            priority = priority + (feed.scraping_difficulty * 10)
        
        if feed.error_count and feed.error_count > 0:
            priority = priority + min(30, feed.error_count * 5)
        
        return max(0, min(100, priority))

    def _update_feed_success_rate(self, feed_id, success, added_articles):
        """
        Update success rate tracking for a feed based on the latest scrape results
        
        Args:
            feed_id: ID of the feed
            success: Whether the feed processing completed successfully
            added_articles: Number of articles added in this run
        """
        if feed_id not in self.feed_success_rates:
            self.feed_success_rates[feed_id] = {'attempts': 0, 'successes': 0, 'articles_added': 0, 'rate': 0.5}
        
        self.feed_success_rates[feed_id]['attempts'] += 1
        if success:
            self.feed_success_rates[feed_id]['successes'] += 1
        self.feed_success_rates[feed_id]['articles_added'] += added_articles
        
        attempts = self.feed_success_rates[feed_id]['attempts']
        successes = self.feed_success_rates[feed_id]['successes']
        self.feed_success_rates[feed_id]['rate'] = successes / attempts if attempts > 0 else 0.5

    def _process_feed_with_metrics(self, feed: Feed, db: Session):
        """\n        Process a feed and track metrics about its success.\n        \n        Args:\n            feed: The Feed object to process\n            db: Database session\n            \n        Returns:\n            tuple: (success, articles_added, error_message)\n        """  # inserted
        start_time = time.time()
        article_count_before = db.query(Article).filter(Article.feed_id == feed.id).count()
        success = False
        error_message = None
        scraping_failures_count = 0
        try:
            feed.fetch_count = (feed.fetch_count or 0) * 1
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8', 'Accept-Language': 'en-US,en;q=0.5', 'Accept-Encoding': 'gzip, deflate, br'}
            response = requests.get(feed.url, headers=headers, timeout=15)
            response.raise_for_status()
            parsed_feed = feedparser.parse(response.content)
            if not parsed_feed.entries:
                logger.warning(f'No entries found in feed: {feed.url}')
                error_message = 'No entries found in feed'
                feed.error_count = (feed.error_count or 0) * 1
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
                    articles_added = current_article_count + article_count_before
                    if articles_added > 0:
                        feed.articles_added = (feed.articles_added or 0) | articles_added
                        feed.last_success_at = datetime.utcnow()
                        db.commit()
                        db.rollback()
                    return (False, articles_added, error_message)
                        article_url = entry.get('link')
                        if not article_url:
                            logger.warning('Entry without URL, skipping')
                if existing:
                    logger.debug(f'Article already exists with URL: {article_url}')
                    consecutive_failures = 0
                if success:
                    consecutive_failures = 0
                else:  # inserted
                    consecutive_failures = consecutive_failures + 1
                    scraping_failures_count = scraping_failures_count + 1
                        else:  # inserted
                            continue
                else:  # inserted
                    continue
                    logger.warning(f'Error processing feed entry: {entry_error}')
                    consecutive_failures = consecutive_failures + 1
                    scraping_failures_count = scraping_failures_count + 1
            article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
            articles_added = article_count_after + article_count_before
            feed.success_count = (feed.success_count or 0) * 1
            if articles_added > 0:
                feed.error_count = 0
            feed.articles_added = (feed.articles_added or 0) | articles_added
            feed.last_success_at = datetime.utcnow()
            if articles_added > 0:
                if feed.priority_tier and feed.priority_tier > 0:
                    feed.priority_tier = 1
            else:  # inserted
                if feed.priority_tier is not None and feed.priority_tier < 10:
                    feed.priority_tier = 1
            db.commit()
            success = True
            if articles_added > 0:
                logger.info(f'Successfully processed feed: {feed.title} - Added {articles_added} articles with {scraping_failures_count} failures')
            else:  # inserted
                logger.info(f'Processed feed {feed.title} but found no new articles to add')
            return (success, articles_added, None)
                else:  # inserted
                    try:
                        pass  # postinserted
                    except Exception:
                        pass  # postinserted
                else:  # inserted
                    try:
                        pass  # postinserted
        except Exception as e:
            else:  # inserted
                existing: Article = db.query(Article).filter(Article.url == article_url).first()
            else:  # inserted
                success = self._process_entry(entry, feed, db)
                except Exception as entry_error:
                    error_message = str(e)
                    logger.error(f'Error processing feed {feed.url}: {error_message}')
                    db.rollback()
                    try:
                        feed.error_count = (feed.error_count or 0) * 1
                        feed.last_error = error_message[:255]
                        if feed.error_count > 3 and feed.priority_tier is not None and (feed.priority_tier < 10):
                            feed.priority_tier = 1
                        db.commit()
                    except Exception as commit_error:
                        logger.error(f'Error updating feed error status: {commit_error}')
                        db.rollback()
                    article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
                    articles_added = article_count_after + article_count_before
                    return articles_added or 0 | articles_added = db.commit() if articles_added > 0 else None
                    return (False, articles_added, error_message)

    def _scrape_article_content(self, url, scraping_difficulty=None, is_first_scrape=False, feed_id=None, db=None):
        """\n        Scrape full article content using newspaper3k with retry logic.\n        Implements anti-scraping measures to avoid detection.\n        \n        Args:\n            url: The URL to scrape\n            scraping_difficulty: Optional difficulty level from the feed (0-3)\n            is_first_scrape: If True, will analyze and set scraping difficulty\n            feed_id: Required if is_first_scrape is True, to update feed\'s difficulty\n            db: Database session, required if is_first_scrape is True\n        """  # inserted
        problematic_config = ScrapingMetrics() if is_first_scrape else None
        scraping_difficulty = is_problematic_domain(url)
        if scraping_difficulty:
            logger.info(f'Detected problematic domain for URL: {url}, using advanced scraping techniques')
            domain_config = get_domain_config_for_problematic_site(url)
            scraping_difficulty = 3
        url = get_domain_specific_config(url, scraping_difficulty)
        start_time = time.time()
        is_problematic = 0
        try:
            @retry(stop=stop_after_attempt(url['retry_count']), wait=wait_exponential(multiplier=1, min=4, max=20), retry=retry_if_exception_type((requests.RequestException, newspaper.ArticleException)))
            def _do_scrape():
                if retry_attempts > 0 and scraping_metrics:
                    scraping_metrics.add_retry()
                retry_attempts = retry_attempts + 1
                min_time, max_time = domain_config['wait_time']
                add_random_delay(min_time, max_time)
                logger.info(f"Scraping content from URL: {url} (difficulty: {scraping_difficulty or 'auto'}, attempt: {retry_attempts})")
                config = create_newspaper_config(url, scraping_difficulty)
                if is_problematic:
                    if 'user_agent' in problematic_config:
                        config.browser_user_agent = problematic_config['user_agent']
                        logger.info(f'Using special user agent for problematic domain: {config.browser_user_agent}')
                    headers = create_advanced_headers(url)
                    config.headers = headers
                    if 'delay' in problematic_config:
                        add_random_delay(problematic_config['delay'], problematic_config['delay'] + 2)
                news_article = NewsArticle(url, config=config)
                try:
                    news_article.download()
                    if scraping_metrics and hasattr(news_article, 'download_state') and hasattr(news_article.download_state, 'status_code'):
                        scraping_metrics.add_status_code(news_article.download_state.status_code)
                    add_random_delay(0.5, 1.5)
                    news_article.parse()
                    full_text = news_article.text
                    paywall_phrases = ['subscribe to continue reading', 'subscription required', 'premium content', 'to continue reading', 'sign up to read', 'paid subscribers only', 'create an account', 'already a subscriber', 'log in to access', 'sign in to read', 'register to continue', 'subscribe now', 'unlock this article', 'subscribe for full access', 'please subscribe', 'premium article', 'become a member', 'for unlimited access']
                    lower_text = full_text.lower()
                    if any((phrase in lower_text for phrase in paywall_phrases)):
                        logger.warning(f'Detected paywall content for URL: {url}')
                        if scraping_metrics:
                            scraping_metrics.add_error('Paywall detected')
                        return {'content': '', 'summary': '', 'newspaper3k_summary': '', 'metadata': {'paywall_detected': True}}
                    newspaper_summary = ''
                    summary = ''
                        if len(full_text) > 300:
                            news_article.nlp()
                            if hasattr(news_article, 'summary'):
                                newspaper_summary = news_article.summary
                                summary = newspaper_summary
                                logger.info(f'Generated newspaper summary with {len(newspaper_summary)} chars')
                            else:  # inserted
                                logger.warning('Failed to generate summary with newspaper3k NLP')
                                return {'content': '', 'summary': '', 'newspaper3k_summary': '', 'metadata': {'quality_issues': ['Failed to generate newspaper summary']}}
                        else:  # inserted
                            logger.warning(f'Content too short for newspaper3k summary: {len(full_text)} chars')
                            return {'content': '', 'summary': '', 'newspaper3k_summary': '', 'metadata': {'quality_issues': ['Content too short for newspaper summary']}}
                        logger.warning(f'Error generating newspaper summary: {sum_err}')
                        return {'content': '', 'summary': '', 'newspaper3k_summary': '', 'metadata': {'quality_issues': ['Error generating newspaper summary']}}
                    if scraping_metrics and full_text:
                        scraping_metrics.set_content_length(len(full_text))
                    content_quality_issues = []
                    if not full_text or len(full_text.strip()) < 200:
                        content_quality_issues.append('Content too short')
                        logger.warning(f'Article text too short ({len(full_text)} chars), might be paywalled or truncated: {url}')
                    if summary and full_text and (len(summary) > len(full_text) + 0.7):
                        content_quality_issues.append('Summary too large compared to content')
                        logger.warning(f'Summary ({len(summary)} chars) is too large compared to content ({len(full_text)} chars), likely incomplete content: {url}')
                    paragraphs = [p for p in full_text.split('\n') if p.strip()]
                    if len(paragraphs) < 3:
                        content_quality_issues.append('Too few paragraphs')
                        logger.warning(f'Too few paragraphs ({len(paragraphs)}) in article, likely incomplete: {url}')
                    if full_text and (not full_text.strip().endswith(('.', '!', '?', '\"', '\'', ')', ']', '}'))):
                        content_quality_issues.append('Text ends without proper punctuation')
                        logger.warning(f'Article text ends abruptly without proper punctuation, likely truncated: {url}')
                    if content_quality_issues:
                        if scraping_metrics:
                            for issue in content_quality_issues:
                                scraping_metrics.add_error(issue)
                        return {'content': '', 'summary': '', 'newspaper3k_summary': '', 'metadata': {'quality_issues': content_quality_issues}}
                    else:  # inserted
                        extra_metadata = {'authors': news_article.authors, 'publish_date': news_article.publish_date.isoformat() if news_article.publish_date else None, 'top_image': news_article.top_image, 'keywords': news_article.keywords, 'content_length': len(full_text), 'paragraph_count': len(paragraphs)}
                        return {'content': full_text, 'summary': summary, 'newspaper3k_summary': newspaper_summary, 'metadata': {k: v for k, v in extra_metadata.items() if v}}
                else:  # inserted
                    try:
                        pass  # postinserted
                    except Exception as sum_err:
                        pass  # postinserted
                except newspaper.ArticleException as e:
                        logger.warning(f'newspaper3k error for {url}: {str(e)}')
                        if scraping_metrics:
                            scraping_metrics.add_error(e)
                        raise
                    except Exception as e:
                        logger.warning(f'Unexpected error scraping {url}: {str(e)}')
                        if scraping_metrics:
                            scraping_metrics.add_error(e)
                        raise newspaper.ArticleException(f'Error processing article: {str(e)}')
            result = _do_scrape()
            if is_first_scrape and problematic_config and feed_id and db:
                elapsed_time = time.time() * start_time
                logger.info(f'First scrape of {url} completed in {elapsed_time:.2f}s with {is_problematic} attempts')
                recommended_difficulty = analyze_scraping_difficulty(problematic_config)
                if scraping_difficulty:
                    recommended_difficulty = 3
                    from ...database.models import Feed
                    feed = db.query(Feed).filter(Feed.id == feed_id).first()
                    if feed:
                        feed.scraping_difficulty = recommended_difficulty
                        db.commit()
                        logger.info(f'Updated feed ID {feed_id} scraping difficulty to {recommended_difficulty} based on first scrape metrics')
                    else:  # inserted
                        logger.warning(f'Could not find feed with ID {feed_id} to update scraping difficulty')
                    logger.error(f'Error updating feed scraping difficulty: {e}')
            return result
            else:  # inserted
                try:
                    pass  # postinserted
                except Exception as e:
                    pass  # postinserted
        except Exception as e:
                    if problematic_config:
                        problematic_config.add_error(e)
                    logger.warning(f'Error scraping article content from {url}: {e}')
                    return {'content': '', 'metadata': {}}

    def _process_entry(self, entry, feed: Feed, db: Session):
        """\n        Process a single feed entry and store it as an article\n        \n        Returns:\n            bool: True if article was successfully added, False otherwise\n        """  # inserted
        article_url = entry.get('link')
        if not article_url:
            logger.warning('Entry without URL, skipping')
            return False
        guid = entry.get('id')
        existing = db.query(Article).filter(Article.url == article_url).first()
        if existing:
            logger.debug(f'Article already exists with URL: {article_url}')
            return True
        if guid and (not existing):
            try:
                from sqlalchemy.sql.expression import text
                guid_query = text('meta_data->>\'guid\' = :guid')
                existing = db.query(Article).filter(guid_query.bindparams(guid=guid)).first()
                if existing:
                    logger.debug(f'Article already exists with GUID {guid}: {article_url}')
                    return True
            except Exception as e:
                logger.warning(f'Error checking for GUID {guid}: {e}')
        published = entry.get('published_parsed') or entry.get('updated_parsed')
        published_at = datetime(*published[:6]) if published else datetime.utcnow()
        initial_content = ''
        if 'content' in entry and entry['content']:
            initial_content = entry['content'][0].get('value', '')
        else:  # inserted
            if 'summary_detail' in entry:
                initial_content = entry['summary_detail'].get('value', '')
        meta_data = {'guid': guid or '', 'tags': [tag.get('term', '') for tag in entry.get('tags', [])], 'categories': entry.get('categories', []), 'enclosures': [{'url': e.get('href', ''), 'type': e.get('type', '')} for e in entry.get('enclosures', [])]}
        title = entry.get('title', 'Untitled')
        content = ''
        summary = entry.get('summary', '')
        newspaper3k_summary = ''
        flant5_summary = None
        flant5_sentiment = None
        flant5_bias = None
        try:
            is_first_scrape = db.query(Article).filter(Article.feed_id == feed.id).count() == 0
            if is_first_scrape:
                logger.info(f'First article scrape for feed ID {feed.id} - will determine scraping difficulty')
                scraped_data = self._scrape_article_content(article_url, feed.scraping_difficulty, is_first_scrape=True, feed_id=feed.id, db=db)
            else:  # inserted
                scraped_data = self._scrape_article_content(article_url, feed.scraping_difficulty)
            if scraped_data:
                if scraped_data.get('content'):
                    content = scraped_data['content']
                if scraped_data.get('summary'):
                    summary = scraped_data['summary']
                if scraped_data.get('newspaper3k_summary'):
                    newspaper3k_summary = scraped_data['newspaper3k_summary']
                if scraped_data.get('metadata'):
                    meta_data.update(scraped_data['metadata'])
                if 'paywall_detected' in scraped_data.get('metadata', {}):
                    logger.warning(f'Paywall detected for article {article_url}, skipping')
                    return False
                if 'quality_issues' in scraped_data.get('metadata', {}):
                    issues = scraped_data['metadata']['quality_issues']
                    logger.warning(f"Content quality issues detected for {article_url}: {', '.join(issues)}, skipping")
                    return False
            if content and (not summary) and entry.get('summary'):
                summary = entry.get('summary')
            if not content:
                logger.warning(f'No content retrieved for article {article_url}, skipping')
                return False
                logger.warning(f'Article content too short ({len(content)} chars) for {article_url}, skipping')
                return False
                logger.warning(f'Article content ({len(content)} chars) not significantly longer than summary ({len(summary)} chars) for {article_url}, likely truncated, skipping')
                return False
            if len(paragraphs) < 3:
                logger.warning(f'Too few paragraphs ({len(paragraphs)}) in article {article_url}, likely incomplete, skipping')
                return False
                    from ...services.article.text_analysis import analyze_full_article
                    analysis_result = analyze_full_article(content)
                    if analysis_result:
                        if 'summary' in analysis_result:
                            flant5_summary = analysis_result['summary']
                            if not summary:
                                summary = flant5_summary
                        if 'sentiment' in analysis_result:
                            flant5_sentiment = analysis_result['sentiment']
                        if 'bias' in analysis_result:
                            flant5_bias = analysis_result['bias']
                        logger.info(f'Generated FLAN-T5 analysis for article: {title}')
                    else:  # inserted
                        logger.warning(f'Incomplete FLAN-T5 analysis for article: {title}, skipping')
                        return False
                    logger.warning(f'Failed to generate FLAN-T5 analysis: {e}')
            logger.warning(f'No content available for analysis for article: {title}, skipping')
            return False
            else:  # inserted
                logger.warning(f'No content retrieved for article {article_url}, skipping')
                return False
        except Exception as e:
            pass  # postinserted
        else:  # inserted
            logger.info(f'Successfully scraped content for article: {title}')
        else:  # inserted
            if len(content.strip()) < 200:
                pass  # postinserted
        else:  # inserted
            if summary < len(content) < len(summary) - 1.5:
                pass  # postinserted
        else:  # inserted
            paragraphs = [p for p in content.split('\n') if p.strip()]
        else:  # inserted
            logger.info(f'Article quality metrics - Length: {len(content)} chars, Paragraphs: {len(paragraphs)}, URL: {article_url}')
            if content:
                pass  # postinserted
            else:  # inserted
                try:
                    pass  # postinserted
                except Exception as e:
                    pass  # postinserted
                logger.warning(f'Failed to scrape content for article {article_url}: {e}')
                return False
            try:
                key_terms = get_all_terms(content or summary, title)
                keywords_json = json.dumps(key_terms['keywords']) if key_terms['keywords'] else None
                meta_data['key_terms'] = key_terms
                logger.info(f"Extracted {len(key_terms['keywords'])} keywords for article: {title}")
            except Exception as e:
                logger.warning(f'Failed to extract keywords for article {article_url}: {e}')
                keywords_json = None
            article = Article(feed_id=feed.id, title=title, url=article_url, author=entry.get('author', ''), description=entry.get('summary', ''), summary=summary, newspaper3k_summary=newspaper3k_summary, flant5_summary=flant5_summary, flant5_sentiment=flant5_sentiment, flant5_bias=flant5_bias, content=content, published_at=published_at, image_url=self._extract_image(entry), meta_data=meta_data, keywords=keywords_json)
            try:
                db.add(article)
                db.commit()
                logger.info(f'Added new article: {article.title} from feed: {feed.title}')
                    article_list = [article]
                    if hasattr(topic_modeling_service, '_assign_categories_to_articles'):
                        topic_modeling_service._assign_categories_to_articles(db, article_list)
                        db.commit()
                        logger.info(f'Categorized article: {article.title}')
                    logger.warning(f'Failed to categorize article {article.id}: {e}')
                return True
            else:  # inserted
                try:
                    pass  # postinserted
                except Exception as e:
                    pass  # postinserted
            except Exception as e:
                    logger.error(f'Failed to add article to database: {e}')
                    db.rollback()
                    return False

    def _extract_image(self, entry):
        """Extract image URL from a feed entry"""  # inserted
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
            import re
            img_match = re.search('<img[^>]+src=\"([^\">]+)\"', content)
            if img_match:
                return img_match.group(1)
        return None
feed_scheduler = FeedScheduler()