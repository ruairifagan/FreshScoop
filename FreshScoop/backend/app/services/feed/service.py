import asyncio
import feedparser
import logging
import requests
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import re
from ...core.config import settings
from ...database.base import SessionLocal
from ...database.models import Feed, Article
from .anti_scraping import get_browser_headers, add_random_delay, get_domain_specific_config
logger = logging.getLogger(__name__)

class FeedService:
    """Service for handling RSS feed operations"""

    def __init__(self):
        """Initialize the feed service"""
        self._running = False

    async def initialize(self):
        """Initialize the feed service"""
        logger.info('FeedService ready')

    async def shutdown(self):
        """Shutdown the feed service"""
        self._running = False

    async def monitor_feeds(self):
        """Monitor all active feeds for updates - now uses the FeedScheduler"""
        return None

    async def fetch_feed(self, feed_url: str, db: Session) -> Optional[Feed]:
        """Fetch and process a feed from its URL"""
        try:
            logger.info(f'Fetching feed: {feed_url}')
            headers = get_browser_headers()
            add_random_delay(1.0, 2.0)
            response = requests.get(feed_url, headers=headers, timeout=10)
            if response.status_code != 200:
                logger.error(f'Failed to fetch feed {feed_url}: HTTP {response.status_code}')
                return None
                
            content = response.text
            parsed_feed = feedparser.parse(content)
            if not parsed_feed.entries:
                logger.warning(f'No entries found in feed: {feed_url}')
                return None
                
            feed = db.query(Feed).filter(Feed.url == feed_url).first()
            if not feed:
                feed = Feed(
                    title=parsed_feed.feed.get('title', 'Unknown'),
                    url=feed_url,
                    description=parsed_feed.feed.get('description', ''),
                    icon_url=parsed_feed.feed.get('image', {}).get('href', None),
                    scraping_difficulty=2
                )
                db.add(feed)
                db.commit()
                db.refresh(feed)
                
            self._process_entries(parsed_feed.entries, feed, db)
            feed.last_fetched = datetime.utcnow()
            db.commit()
            return feed
        except Exception as e:
            logger.error(f'Error fetching feed {feed_url}: {e}')
            return None

    def _process_entries(self, entries: List[Dict[str, Any]], feed: Feed, db: Session):
        """Process feed entries and create new articles"""
        for entry in entries:
            article_url = entry.get('link')
            if not article_url:
                continue
            existing = db.query(Article).filter(Article.url == article_url).first()
            if existing:
                continue
            try:
                published = entry.get('published_parsed') or entry.get('updated_parsed')
                published_at = datetime(*published[:6]) if published else datetime.utcnow()
                article = Article(
                    feed_id=feed.id,
                    title=entry.get('title', 'Untitled'),
                    url=article_url,
                    author=entry.get('author', ''),
                    description=entry.get('summary', ''),
                    content=entry.get('content', [{}])[0].get('value', '') if 'content' in entry else '',
                    published_at=published_at,
                    image_url=self._extract_image(entry)
                )
                db.add(article)
            except Exception as e:
                logger.error(f'Error processing article {article_url}: {e}')
        db.commit()

    def _extract_image(self, entry: Dict[str, Any]) -> Optional[str]:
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

feed_service = FeedService()

async def init_feed_service():
    """Initialize the feed service singleton"""
    await feed_service.initialize()
    return feed_service