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
from .anti_scraping import (
    create_newspaper_config,
    add_random_delay,
    get_domain_specific_config,
    ScrapingMetrics,
    analyze_scraping_difficulty,
    is_problematic_domain,
    get_domain_config_for_problematic_site,
    create_advanced_headers,
)
from ...database.base import SessionLocal
from ...database.models import Feed, Article
from ...core.config import settings
from .service import feed_service
from ...services.topic_modeling import topic_modeling_service
from ...services.article.keyword_extractor import get_all_terms

logger = logging.getLogger(__name__)


class FeedScheduler:
    """Scheduler for periodic RSS feed fetching."""

    def __init__(self):
        self.scheduler = None
        self.feed_service = feed_service
        self._stop_event = threading.Event()
        self._scheduler_thread = None
        # track per-feed success stats in-memory
        self.feed_success_rates = {}
        # priority queue of (priority_value, feed_id, Feed)
        self.feed_priority_queue = []
        self.feed_queue_lock = threading.Lock()
        # store problematic feeds to retry later with lower priority
        self.problematic_feeds_queue = []

    def start(self):
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            logger.warning("Scheduler is already running")
            return
        logger.info("Starting RSS feed scheduler")
        self._stop_event.clear()
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()
        self.scheduler = type("DummyScheduler", (), {"running": True})()
        logger.info("Scheduler started successfully")

    def stop(self):
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            logger.info("Stopping RSS feed scheduler")
            self._stop_event.set()
            self._scheduler_thread.join(timeout=10)
            logger.info("Scheduler stopped successfully")
            if hasattr(self, "scheduler"):
                self.scheduler.running = False
        else:
            logger.warning("Scheduler is not running")

    def _scheduler_loop(self):
        # Use minutes setting -> seconds
        minutes = getattr(settings, "FEED_FETCH_INTERVAL_MINUTES", None)
        try:
            interval_seconds = int(minutes) * 60 if minutes else 30 * 60
        except Exception:
            interval_seconds = 30 * 60
        # Immediately run once
        while not self._stop_event.is_set():
            try:
                self.fetch_all_feeds()
            except Exception as e:
                logger.exception(f"Unhandled exception in scheduler loop: {e}")
            # wait for next cycle
            if self._stop_event.wait(timeout=interval_seconds):
                break

    def fetch_all_feeds(self):
        logger.info("=============================================")
        logger.info("STARTING SCHEDULED FEED FETCH TASK")
        logger.info(f"Current time: {datetime.utcnow().isoformat()}")
        logger.info("=============================================")

        # Prefer SessionLocal if available
        db = None
        try:
            db = SessionLocal()
        except Exception:
            # fallback to DATABASE_URL if SessionLocal isn't configured
            database_url = os.environ.get("DATABASE_URL", str(settings.SQLALCHEMY_DATABASE_URI))
            engine = create_engine(database_url)
            SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
            db = SessionMaker()

        try:
            feeds = db.query(Feed).filter(Feed.is_active == True).all()
            logger.info(f"Found {len(feeds)} active feeds to process")

            with self.feed_queue_lock:
                self.feed_priority_queue = []
                for feed in feeds:
                    pr = self._calculate_feed_priority(feed)
                    heapq.heappush(self.feed_priority_queue, (pr, feed.id, feed))

                # Add previously problematic feeds with lower priority
                if self.problematic_feeds_queue:
                    logger.info(
                        f"Adding {len(self.problematic_feeds_queue)} problematic feeds back to the queue with lower priority"
                    )
                    for pf in self.problematic_feeds_queue:
                        heapq.heappush(self.feed_priority_queue, (100, pf.id, pf))
                    self.problematic_feeds_queue = []

            feeds_processed = 0
            problematic_count = 0
            successful_count = 0
            articles_added_total = 0

            logger.info("Processing feeds in priority order")

            while True:
                if self._stop_event.is_set():
                    break
                with self.feed_queue_lock:
                    if not self.feed_priority_queue:
                        break
                    priority, _, feed = heapq.heappop(self.feed_priority_queue)

                logger.info(f"Processing feed (priority: {priority}, title: {feed.title}, url: {feed.url})")

                try:
                    success, added_count, error_msg = self._process_feed_with_metrics(feed, db)
                    self._update_feed_success_rate(feed.id, success, added_count)
                    articles_added_total += added_count
                    feeds_processed += 1

                    if success:
                        successful_count += 1
                        if added_count > 0:
                            logger.info(f"Feed {feed.title} added {added_count} articles")
                        else:
                            logger.info(f"Feed {feed.title} processed successfully but no new articles were found")
                    else:
                        logger.warning(f"Feed {feed.title} failed: {error_msg}")
                        # only push problematic if no articles added
                        if added_count == 0:
                            self.problematic_feeds_queue.append(feed)
                            problematic_count += 1
                        else:
                            # it had partial success; keep it but log
                            logger.warning(f"Feed {feed.title} added {added_count} articles but reported an error")

                except Exception as e:
                    logger.exception(f"Error processing feed {feed.url}: {e}")
                    # if an exception happened at feed-level, mark problematic
                    self.problematic_feeds_queue.append(feed)
                    problematic_count += 1

                # polite delay between feeds
                if not self._stop_event.is_set():
                    add_random_delay(0.5, 1.5)

            # Summary
            logger.info("Feed processing summary:")
            logger.info(f"- Total processed: {feeds_processed} feeds")
            logger.info(f"- Successful: {successful_count} feeds")
            logger.info(f"- Problematic: {problematic_count} feeds (will retry later)")
            logger.info(f"- Total articles added: {articles_added_total}")

            if self.problematic_feeds_queue:
                problematic_feed_names = ", ".join([f.title for f in self.problematic_feeds_queue[:5]])
                if len(self.problematic_feeds_queue) > 5:
                    problematic_feed_names += f" and {len(self.problematic_feeds_queue) - 5} more"
                logger.info(f"Problematic feeds: {problematic_feed_names}")

            logger.info("=============================================")
            logger.info("COMPLETED FEED FETCHING TASK")
            logger.info("=============================================")

        finally:
            try:
                if db:
                    db.close()
            except Exception:
                pass

    def _calculate_feed_priority(self, feed: Feed) -> int:
        """Lower is higher priority. Return 0..100."""
        base = feed.priority_tier if feed.priority_tier is not None else 50
        priority = base + 10

        # use historical success_count / fetch_count if present
        try:
            if getattr(feed, "fetch_count", None) and feed.fetch_count > 0:
                success_rate = (feed.success_count or 0) / (feed.fetch_count or 1)
                priority = int(100 - (success_rate * 100))
            else:
                success_rate = self.feed_success_rates.get(feed.id, {}).get("rate", 0.5)
                priority = int(100 - (success_rate * 100))
        except Exception:
            priority = base

        # scraping difficulty increases priority number (worse priority)
        if getattr(feed, "scraping_difficulty", None):
            try:
                priority += int(feed.scraping_difficulty) * 10
            except Exception:
                pass

        # error count penalizes
        if getattr(feed, "error_count", None):
            try:
                priority += min(30, int(feed.error_count) * 5)
            except Exception:
                pass

        # clamp
        return max(0, min(100, priority))

    def _update_feed_success_rate(self, feed_id, success: bool, added_articles: int):
        if feed_id not in self.feed_success_rates:
            self.feed_success_rates[feed_id] = {"attempts": 0, "successes": 0, "articles_added": 0, "rate": 0.5}
        stats = self.feed_success_rates[feed_id]
        stats["attempts"] += 1
        if success:
            stats["successes"] += 1
        stats["articles_added"] += added_articles or 0
        stats["rate"] = stats["successes"] / stats["attempts"] if stats["attempts"] > 0 else 0.5

    def _process_feed_with_metrics(self, feed: Feed, db: Session):
        """
        Process a feed and return (success: bool, articles_added: int, error_message: str|None)
        """
        start_time = time.time()
        article_count_before = db.query(Article).filter(Article.feed_id == feed.id).count()
        scraping_failures_count = 0
        error_message = None
        try:
            # increment fetch_count
            feed.fetch_count = (feed.fetch_count or 0) + 1

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            }

            resp = requests.get(feed.url, headers=headers, timeout=15)
            resp.raise_for_status()
            parsed_feed = feedparser.parse(resp.content)

            if not parsed_feed.entries:
                error_message = "No entries found in feed"
                feed.error_count = (feed.error_count or 0) + 1
                feed.last_error = error_message
                feed.last_fetched = datetime.utcnow()
                db.commit()
                return False, 0, error_message

            # update feed metadata
            feed.description = parsed_feed.feed.get("description", feed.description)
            # feed.icon_url: feedparser returns image differently by feed
            if "image" in parsed_feed.feed and isinstance(parsed_feed.feed["image"], dict):
                feed.icon_url = parsed_feed.feed["image"].get("href", feed.icon_url)
            feed.last_fetched = datetime.utcnow()

            meta_data = feed.meta_data or {}
            meta_data.update(
                {
                    "feed_title": parsed_feed.feed.get("title"),
                    "language": parsed_feed.feed.get("language"),
                    "publisher": parsed_feed.feed.get("publisher"),
                    "copyright": parsed_feed.feed.get("rights"),
                    "updated": parsed_feed.feed.get("updated"),
                    "generator": parsed_feed.feed.get("generator"),
                }
            )
            # remove None values
            feed.meta_data = {k: v for k, v in meta_data.items() if v is not None}
            db.commit()

            consecutive_failures = 0
            max_consecutive_failures = 3
            entries_processed = 0
            for entry in parsed_feed.entries:
                if self._stop_event.is_set():
                    break
                entries_processed += 1
                # very defensive: ensure entry has a link
                article_url = entry.get("link")
                if not article_url:
                    logger.warning("Entry without URL, skipping")
                    continue

                # check existing
                existing = db.query(Article).filter(Article.url == article_url).first()
                if existing:
                    logger.debug(f"Article already exists with URL: {article_url}")
                    consecutive_failures = 0
                    continue

                try:
                    added = self._process_entry(entry, feed, db)
                    if added:
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1
                        scraping_failures_count += 1
                except Exception as entry_exc:
                    logger.exception(f"Error processing feed entry: {entry_exc}")
                    consecutive_failures += 1
                    scraping_failures_count += 1

                # if initial few entries keep failing, bail out to avoid wasting time
                if entries_processed <= 5 and consecutive_failures >= max_consecutive_failures:
                    error_message = f"Initial {consecutive_failures} articles failed to scrape"
                    logger.warning(error_message)
                    break

                # polite pause
                add_random_delay(0.1, 0.5)

            article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
            articles_added = max(0, article_count_after - article_count_before)

            # update feed counters & tier heuristics
            feed.success_count = (feed.success_count or 0) + (1 if articles_added > 0 else 0)
            if articles_added > 0:
                feed.error_count = 0
                feed.articles_added = (feed.articles_added or 0) + articles_added
                feed.last_success_at = datetime.utcnow()
                if getattr(feed, "priority_tier", None) and feed.priority_tier > 0:
                    feed.priority_tier = 1
            else:
                feed.error_count = (feed.error_count or 0) + 1
                if getattr(feed, "priority_tier", None) and feed.priority_tier < 10:
                    feed.priority_tier = 1

            db.commit()
            elapsed = time.time() - start_time
            logger.info(
                f"Finished processing feed {feed.title} in {elapsed:.2f}s. Added {articles_added} articles, failures: {scraping_failures_count}"
            )

            success = (articles_added > 0) or (scraping_failures_count == 0)
            return success, articles_added, error_message

        except Exception as e:
            logger.exception(f"Error processing feed {feed.url}: {e}")
            try:
                feed.error_count = (feed.error_count or 0) + 1
                feed.last_error = str(e)[:255]
                db.commit()
            except Exception:
                db.rollback()
            article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
            articles_added = max(0, article_count_after - article_count_before)
            return False, articles_added, str(e)

    def _scrape_article_content(self, url, scraping_difficulty=None, is_first_scrape=False, feed_id=None, db: Session = None):
        """
        Scrape full article content using newspaper3k with retry logic.
        Returns dict with keys: content, summary, newspaper3k_summary, metadata
        """
        # capture metrics container for first scrape
        scraping_metrics = ScrapingMetrics() if is_first_scrape else None

        # determine if domain is problematic
        domain_problem = is_problematic_domain(url)
        domain_config = get_domain_config_for_problematic_site(url) if domain_problem else {"wait_time": (0.2, 0.5), "retry_count": 2}

        # sanitize url for any domain-specific modifications
        try:
            url_for_config = get_domain_specific_config(url, scraping_difficulty)
        except Exception:
            url_for_config = url

        start_time = time.time()

        retry_count = int(domain_config.get("retry_count", 2))

        @retry(stop=stop_after_attempt(retry_count), wait=wait_exponential(multiplier=1, min=2, max=20), retry=retry_if_exception_type((requests.RequestException, newspaper.ArticleException)))
        def _do_scrape():
            # small randomized delay to look human
            add_random_delay(domain_config.get("wait_time", (0.2, 0.5))[0], domain_config.get("wait_time", (0.2, 0.5))[1])

            # build newspaper config
            config = create_newspaper_config(url_for_config, scraping_difficulty) if callable(create_newspaper_config) else None

            # for problematic domains, tweak headers / UA
            headers = None
            if domain_problem:
                headers = create_advanced_headers(url)
                if config is not None:
                    try:
                        config.headers = headers
                    except Exception:
                        pass

            # instantiate and download
            news_article = NewsArticle(url_for_config, config=config)
            try:
                news_article.download()
                news_article.parse()
            except newspaper.ArticleException as e:
                logger.warning(f"newspaper3k ArticleException for {url}: {e}")
                raise

            full_text = news_article.text or ""
            # detect simple paywall phrases
            paywall_phrases = [
                "subscribe to continue reading",
                "subscription required",
                "premium content",
                "to continue reading",
                "sign up to read",
                "paid subscribers only",
            ]
            lower_text = full_text.lower()
            if any(phrase in lower_text for phrase in paywall_phrases):
                if scraping_metrics:
                    scraping_metrics.add_error("Paywall detected")
                return {"content": "", "summary": "", "newspaper3k_summary": "", "metadata": {"paywall_detected": True}}

            # run NLP summary if long enough
            newspaper_summary = ""
            summary = ""
            if len(full_text) > 300:
                try:
                    news_article.nlp()
                    newspaper_summary = getattr(news_article, "summary", "") or ""
                    summary = newspaper_summary
                except Exception as e:
                    logger.warning(f"Failed to generate newspaper3k summary for {url}: {e}")
                    # proceed without summary

            # basic content quality checks
            metadata = {}
            paragraphs = [p for p in full_text.split("\n") if p.strip()]
            quality_issues = []
            if not full_text or len(full_text.strip()) < 200:
                quality_issues.append("Content too short")
            if len(paragraphs) < 3:
                quality_issues.append("Too few paragraphs")
            if full_text and (not full_text.strip().endswith((".", "!", "?", '"', "'", ")", "]", "}"))):
                quality_issues.append("Text ends without proper punctuation")

            if quality_issues:
                if scraping_metrics:
                    for q in quality_issues:
                        scraping_metrics.add_error(q)
                return {"content": "", "summary": "", "newspaper3k_summary": newspaper_summary, "metadata": {"quality_issues": quality_issues}}

            # collect extra metadata
            extra_metadata = {
                "authors": getattr(news_article, "authors", None),
                "publish_date": getattr(news_article, "publish_date", None).isoformat() if getattr(news_article, "publish_date", None) else None,
                "top_image": getattr(news_article, "top_image", None),
                "keywords": getattr(news_article, "keywords", None),
                "content_length": len(full_text),
                "paragraph_count": len(paragraphs),
            }
            metadata.update({k: v for k, v in extra_metadata.items() if v})

            if scraping_metrics:
                scraping_metrics.set_content_length(len(full_text))

            return {"content": full_text, "summary": summary, "newspaper3k_summary": newspaper_summary, "metadata": metadata}

        try:
            result = _do_scrape()
            # on first scrape, analyze and possibly store difficulty
            if is_first_scrape and scraping_metrics and feed_id and db:
                elapsed_time = time.time() - start_time
                recommended_difficulty = analyze_scraping_difficulty(scraping_metrics) if callable(analyze_scraping_difficulty) else None
                if domain_problem:
                    recommended_difficulty = 3
                if recommended_difficulty is not None:
                    try:
                        feed = db.query(Feed).filter(Feed.id == feed_id).first()
                        if feed:
                            feed.scraping_difficulty = recommended_difficulty
                            db.commit()
                            logger.info(f"Updated feed ID {feed_id} scraping difficulty to {recommended_difficulty}")
                    except Exception as e:
                        logger.warning(f"Could not save scraping difficulty for feed {feed_id}: {e}")

            return result

        except Exception as e:
            if scraping_metrics:
                scraping_metrics.add_error(e)
            logger.warning(f"Error scraping article content from {url}: {e}")
            return {"content": "", "summary": "", "newspaper3k_summary": "", "metadata": {"error": str(e)}}

    def _process_entry(self, entry, feed: Feed, db: Session):
        """
        Process a single feed entry and store it as an Article row.
        Returns True if the article was added (or already existed), False otherwise.
        """
        article_url = entry.get("link")
        if not article_url:
            logger.warning("Entry without URL, skipping")
            return False

        guid = entry.get("id") or entry.get("guid")
        existing = db.query(Article).filter(Article.url == article_url).first()
        if existing:
            logger.debug(f"Article already exists with URL: {article_url}")
            return True

        # optional: check GUID uniqueness in meta_data column (Postgres JSONB query example skipped)
        if guid:
            try:
                # attempt to find by guid inside meta_data->>'guid' if DB supports it
                from sqlalchemy.sql.expression import text

                guid_query = text("meta_data->>'guid' = :guid")
                found = db.query(Article).filter(guid_query.bindparams(guid=guid)).first()
                if found:
                    logger.debug(f"Article already exists with GUID {guid}: {article_url}")
                    return True
            except Exception:
                pass

        published = entry.get("published_parsed") or entry.get("updated_parsed")
        published_at = datetime(*published[:6]) if published else datetime.utcnow()

        # initial content fallback from the feed entry
        initial_content = ""
        if "content" in entry and entry["content"]:
            initial_content = entry["content"][0].get("value", "")
        elif "summary_detail" in entry:
            initial_content = entry["summary_detail"].get("value", "")

        meta_data = {
            "guid": guid or "",
            "tags": [tag.get("term", "") for tag in entry.get("tags", [])] if entry.get("tags") else [],
            "categories": entry.get("categories", []),
            "enclosures": [{"url": e.get("href", ""), "type": e.get("type", "")} for e in entry.get("enclosures", [])] if entry.get("enclosures") else [],
        }

        title = entry.get("title", "Untitled")
        content = ""
        summary = entry.get("summary", "") or ""
        newspaper3k_summary = ""
        flant5_summary = None
        flant5_sentiment = None
        flant5_bias = None

        try:
            is_first_scrape = db.query(Article).filter(Article.feed_id == feed.id).count() == 0
            scraped_data = self._scrape_article_content(article_url, getattr(feed, "scraping_difficulty", None), is_first_scrape=is_first_scrape, feed_id=feed.id if is_first_scrape else None, db=db if is_first_scrape else None)

            if scraped_data:
                # if paywall or quality issues, skip
                md = scraped_data.get("metadata", {})
                if md.get("paywall_detected"):
                    logger.warning(f"Paywall detected for article {article_url}, skipping")
                    return False
                if md.get("quality_issues"):
                    logger.warning(f"Quality issues for {article_url}: {md.get('quality_issues')}, skipping")
                    return False

                # use scraped content or fallback to feed content
                if scraped_data.get("content"):
                    content = scraped_data["content"]
                else:
                    content = initial_content or ""

                if scraped_data.get("summary"):
                    summary = scraped_data["summary"]
                if scraped_data.get("newspaper3k_summary"):
                    newspaper3k_summary = scraped_data["newspaper3k_summary"]
                if scraped_data.get("metadata"):
                    meta_data.update(scraped_data["metadata"])

            # final content checks
            if not content or len(content.strip()) < 200:
                logger.warning(f"No or too-short content for article {article_url}, skipping")
                return False

            paragraphs = [p for p in content.split("\n") if p.strip()]
            if len(paragraphs) < 3:
                logger.warning(f"Too few paragraphs ({len(paragraphs)}) in article {article_url}, skipping")
                return False

            # analyze content with your analysis service if available
            try:
                from ...services.article.text_analysis import analyze_full_article

                analysis_result = analyze_full_article(content)
                if analysis_result:
                    flant5_summary = analysis_result.get("summary")
                    if not summary and flant5_summary:
                        summary = flant5_summary
                    flant5_sentiment = analysis_result.get("sentiment")
                    flant5_bias = analysis_result.get("bias")
                    logger.info(f"Generated FLAN-T5 analysis for article: {title}")
            except Exception:
                # non-fatal; continue without FLAN-T5 analysis
                pass

            # extract keywords
            try:
                key_terms = get_all_terms(content or summary, title)
                keywords_json = json.dumps(key_terms["keywords"]) if key_terms and key_terms.get("keywords") else None
                meta_data["key_terms"] = key_terms
                logger.info(f"Extracted {len(key_terms.get('keywords', []))} keywords for article: {title}")
            except Exception as e:
                logger.warning(f"Failed to extract keywords for article {article_url}: {e}")
                keywords_json = None

            article = Article(
                feed_id=feed.id,
                title=title,
                url=article_url,
                author=entry.get("author", "") or "",
                description=entry.get("summary", "") or "",
                summary=summary,
                newspaper3k_summary=newspaper3k_summary,
                flant5_summary=flant5_summary,
                flant5_sentiment=flant5_sentiment,
                flant5_bias=flant5_bias,
                content=content,
                published_at=published_at,
                image_url=self._extract_image(entry),
                meta_data=meta_data,
                keywords=keywords_json,
            )

            db.add(article)
            db.commit()
            logger.info(f"Added new article: {article.title} from feed: {feed.title}")

            # assign topics (if service exists)
            try:
                article_list = [article]
                if hasattr(topic_modeling_service, "_assign_categories_to_articles"):
                    topic_modeling_service._assign_categories_to_articles(db, article_list)
                    db.commit()
                    logger.info(f"Categorized article: {article.title}")
            except Exception as e:
                logger.warning(f"Failed to categorize article {article.url}: {e}")

            return True

        except Exception as e:
            logger.exception(f"Exception while processing entry {article_url}: {e}")
            try:
                db.rollback()
            except Exception:
                pass
            return False

    def _extract_image(self, entry):
        """Extract image URL from a feed entry"""
        if "media_content" in entry and entry["media_content"]:
            for media in entry["media_content"]:
                if media.get("type", "").startswith("image/"):
                    return media.get("url")
        if "links" in entry:
            for link in entry["links"]:
                if link.get("type", "").startswith("image/"):
                    return link.get("href")
        if "content" in entry and entry["content"]:
            content = entry["content"][0].get("value", "")
            import re

            img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
            if img_match:
                return img_match.group(1)
        return None


# Compatibility shim: expose the modern scheduler package implementation
from .scheduler.scheduler_core import FeedScheduler as _PackageFeedScheduler  # type: ignore  # noqa: E402
from .scheduler.feed_scheduler_singleton import feed_scheduler as _package_feed_scheduler  # type: ignore  # noqa: E402

FeedScheduler = _PackageFeedScheduler
feed_scheduler = _package_feed_scheduler
