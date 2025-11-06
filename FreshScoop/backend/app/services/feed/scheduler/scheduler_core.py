"""Core scheduler functionality for feed processing."""
import logging
import threading
import time
from datetime import datetime
import asyncio
import heapq
from collections import defaultdict
from ....core.config import settings
from ....database.models import Feed, Article
from ...feed.service import feed_service
from ..anti_scraping import add_random_delay
from .priority_queue import calculate_feed_priority, update_feed_success_rate
from .content_scraper import process_feed_with_metrics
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
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        import os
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
                    priority = calculate_feed_priority(feed, self.feed_success_rates)
                    heapq.heappush(self.feed_priority_queue, (priority, feed.id, feed))
                priority_stats = defaultdict(int)
                for p, _, _ in self.feed_priority_queue:
                    priority_tier = p + 10
                    priority_stats[priority_tier] += 1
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
                        priority, feed_id, feed = heapq.heappop(self.feed_priority_queue)

                    start_time = time.monotonic()
                    logger.info(
                        'Processing feed id=%s (priority_score=%s, stored_tier=%s): %s',
                        feed_id,
                        priority,
                        getattr(feed, 'priority_tier', None),
                        feed.title,
                    )

                    try:
                        success, added_count, error_msg = process_feed_with_metrics(feed, db)
                    except Exception as exc:
                        duration = time.monotonic() - start_time
                        logger.exception(
                            'Feed %s (id=%s) raised an exception after %.2fs',
                            feed.title,
                            feed_id,
                            duration,
                        )
                        self.problematic_feeds_queue.append(feed)
                        problematic_count += 1
                        feeds_processed += 1
                        if not self._stop_event.is_set() and feeds_processed < len(feeds):
                            add_random_delay(0.5, 1.5)
                        continue

                    duration = time.monotonic() - start_time
                    logger.info(
                        'Finished feed id=%s in %.2fs (success=%s, articles_added=%s)',
                        feed_id,
                        duration,
                        success,
                        added_count,
                    )

                    update_feed_success_rate(self.feed_success_rates, feed.id, success, added_count)
                    articles_added_total += added_count

                    if success:
                        successful_count += 1
                        if added_count > 0:
                            logger.info(f'Feed {feed.title} successfully added {added_count} articles')
                        else:
                            logger.info(f'Feed {feed.title} processed successfully but no new articles were found')
                    else:
                        if added_count == 0:
                            logger.warning(f'Feed {feed.title} failed with error: {error_msg}')
                            self.problematic_feeds_queue.append(feed)
                            problematic_count += 1
                        else:
                            logger.warning(f'Feed {feed.title} added {added_count} articles but had an error: {error_msg}')

                    feeds_processed += 1
                    if not self._stop_event.is_set() and feeds_processed < len(feeds):
                        add_random_delay(0.5, 1.5)
                logger.info('Feed processing summary:')
                logger.info(f'- Total processed: {feeds_processed} feeds')
                logger.info(f'- Successful: {successful_count} feeds')
                logger.info(f'- Problematic: {problematic_count} feeds (will retry later)')
                logger.info(f'- Total articles added: {articles_added_total}')
                if self.problematic_feeds_queue:
                    problematic_feed_names = ', '.join([f.title for f in self.problematic_feeds_queue[:5]])
                    if len(self.problematic_feeds_queue) > 5:
                        problematic_feed_names = problematic_feed_names + f' and {len(self.problematic_feeds_queue) - 5} more'
                    logger.info(f'Problematic feeds: {problematic_feed_names}')
                logger.info('=============================================')
                logger.info('COMPLETED FEED FETCHING TASK')
                logger.info('=============================================')
                
        except Exception as e:
            logger.error(f'Error in fetch_all_feeds task: {e}')
            logger.info('=============================================')
            logger.info('FEED FETCH TASK FAILED')
            logger.info('=============================================')
        finally:
            db.close()