"""Feed content scraping functionality for the scheduler."""
import html
import json
import logging
import re
import time
from datetime import datetime

import feedparser
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
import newspaper
from newspaper import Article as NewsArticle
from newspaper.article import ArticleException
from sqlalchemy import text

from ....database.models import Feed, Article
from ....services.article.keyword_extractor import get_all_terms
from ....services.topic_modeling import topic_modeling_service
from ..anti_scraping import (
    ScrapingMetrics,
    add_random_delay,
    analyze_scraping_difficulty,
    create_advanced_headers,
    create_newspaper_config,
    get_domain_config_for_problematic_site,
    get_domain_specific_config,
    is_problematic_domain,
)

logger = logging.getLogger(__name__)


def process_feed_with_metrics(feed: Feed, db):
    """Process a feed and track metrics about its success."""
    start_time = time.time()
    article_count_before = db.query(Article).filter(Article.feed_id == feed.id).count()
    scraping_failures_count = 0
    error_message = None

    try:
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
            logger.warning(f"No entries found in feed: {feed.url}")
            feed.error_count = (feed.error_count or 0) + 1
            feed.last_error = error_message
            feed.last_fetched = datetime.utcnow()
            db.commit()
            return False, 0, error_message

        feed.description = parsed_feed.feed.get("description", feed.description)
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
        feed.meta_data = {k: v for k, v in meta_data.items() if v is not None}
        db.commit()

        consecutive_failures = 0
        max_consecutive_failures = 3
        entries_processed = 0

        for entry in parsed_feed.entries:
            entries_processed += 1

            if entries_processed <= 5 and consecutive_failures >= max_consecutive_failures:
                error_message = f"Initial {consecutive_failures} articles failed to scrape"
                logger.warning(error_message)
                break

            article_url = entry.get("link")
            if not article_url:
                logger.warning("Entry without URL, skipping")
                continue

            existing = db.query(Article).filter(Article.url == article_url).first()
            if existing:
                logger.debug(f"Article already exists with URL: {article_url}")
                consecutive_failures = 0
                continue

            try:
                added = process_entry(entry, feed, db)
                if added:
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
                    scraping_failures_count += 1
            except Exception as entry_exc:  # pragma: no cover - defensive logging
                logger.exception(f"Error processing feed entry: {entry_exc}")
                consecutive_failures += 1
                scraping_failures_count += 1

            if entries_processed <= 5 and consecutive_failures >= max_consecutive_failures:
                error_message = f"Initial {consecutive_failures} articles failed to scrape"
                logger.warning(error_message)
                break

            add_random_delay(0.1, 0.5)

        article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
        articles_added = max(0, article_count_after - article_count_before)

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

    except Exception as exc:  # pragma: no cover - defensive logging
        logger.exception(f"Error processing feed {feed.url}: {exc}")
        try:
            feed.error_count = (feed.error_count or 0) + 1
            feed.last_error = str(exc)[:255]
            db.commit()
        except Exception:  # pragma: no cover
            db.rollback()

        article_count_after = db.query(Article).filter(Article.feed_id == feed.id).count()
        articles_added = max(0, article_count_after - article_count_before)
        return False, articles_added, str(exc)


def _scrape_article_content(url, scraping_difficulty=None, is_first_scrape=False, feed_id=None, db=None):
    """Scrape full article content using newspaper3k with retry logic."""
    scraping_metrics = ScrapingMetrics() if is_first_scrape else None

    domain_problem = is_problematic_domain(url)
    domain_config = (
        get_domain_config_for_problematic_site(url)
        if domain_problem
        else {"wait_time": (0.2, 0.5), "retry_count": 2}
    )

    try:
        url_for_config = get_domain_specific_config(url, scraping_difficulty)
    except Exception:
        url_for_config = url

    start_time = time.time()
    retry_count = int(domain_config.get("retry_count", 2))

    @retry(
        stop=stop_after_attempt(retry_count),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type((requests.RequestException, newspaper.ArticleException)),
    )
    def _do_scrape():
        add_random_delay(
            domain_config.get("wait_time", (0.2, 0.5))[0],
            domain_config.get("wait_time", (0.2, 0.5))[1],
        )

        config = (
            create_newspaper_config(url_for_config, scraping_difficulty)
            if callable(create_newspaper_config)
            else None
        )

        headers = None
        if domain_problem:
            headers = create_advanced_headers(url)
            if config is not None:
                try:
                    config.headers = headers
                except Exception:
                    pass

        news_article = NewsArticle(url_for_config, config=config)
        try:
            news_article.download()
            news_article.parse()
        except newspaper.ArticleException as exc:
            logger.warning(f"newspaper3k ArticleException for {url}: {exc}")
            raise

        full_text = news_article.text or ""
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

        newspaper_summary = ""
        summary = ""
        if len(full_text) > 300:
            try:
                news_article.nlp()
                newspaper_summary = getattr(news_article, "summary", "") or ""
                summary = newspaper_summary
            except Exception as exc:
                logger.warning(f"Failed to generate newspaper3k summary for {url}: {exc}")

        metadata = {}
        paragraphs = [p for p in full_text.split("\n") if p.strip()]
        quality_issues = []
        if not full_text or len(full_text.strip()) < 200:
            quality_issues.append("Content too short")
        if len(paragraphs) < 3:
            quality_issues.append("Too few paragraphs")
        if full_text and (not full_text.strip().endswith((".", "!", "?", '"', "'", ")", "]", "}" ))):
            quality_issues.append("Text ends without proper punctuation")

        if quality_issues:
            if scraping_metrics:
                for issue in quality_issues:
                    scraping_metrics.add_error(issue)
            return {
                "content": "",
                "summary": "",
                "newspaper3k_summary": newspaper_summary,
                "metadata": {"quality_issues": quality_issues},
            }

        extra_metadata = {
            "authors": getattr(news_article, "authors", None),
            "publish_date": getattr(news_article, "publish_date", None).isoformat()
            if getattr(news_article, "publish_date", None)
            else None,
            "top_image": getattr(news_article, "top_image", None),
            "keywords": getattr(news_article, "keywords", None),
            "content_length": len(full_text),
            "paragraph_count": len(paragraphs),
        }
        metadata.update({k: v for k, v in extra_metadata.items() if v})

        if scraping_metrics:
            scraping_metrics.set_content_length(len(full_text))

        return {
            "content": full_text,
            "summary": summary,
            "newspaper3k_summary": newspaper_summary,
            "metadata": metadata,
        }

    try:
        result = _do_scrape()
        if is_first_scrape and scraping_metrics and feed_id and db:
            elapsed_time = time.time() - start_time
            recommended_difficulty = (
                analyze_scraping_difficulty(scraping_metrics)
                if callable(analyze_scraping_difficulty)
                else None
            )
            if domain_problem:
                recommended_difficulty = 3
            if recommended_difficulty is not None:
                try:
                    feed = db.query(Feed).filter(Feed.id == feed_id).first()
                    if feed:
                        feed.scraping_difficulty = recommended_difficulty
                        db.commit()
                        logger.info(
                            f"Updated feed ID {feed_id} scraping difficulty to {recommended_difficulty}"
                        )
                except Exception as exc:
                    logger.warning(f"Could not save scraping difficulty for feed {feed_id}: {exc}")

        return result

    except Exception as exc:
        if scraping_metrics:
            scraping_metrics.add_error(exc)
        logger.warning(f"Error scraping article content from {url}: {exc}")
        return {"content": "", "summary": "", "newspaper3k_summary": "", "metadata": {"error": str(exc)}}


def _clean_html_fragment(value: str) -> str:
    """Strip simple HTML tags and normalise whitespace."""
    if not value:
        return ""
    text = re.sub(r"<[^>]+>", " ", value)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def process_entry(entry, feed: Feed, db):
    """Process a single feed entry and store it as an article."""
    article_url = entry.get("link")
    if not article_url:
        logger.warning("Entry without URL, skipping")
        return False

    guid = entry.get("id") or entry.get("guid")
    existing = db.query(Article).filter(Article.url == article_url).first()
    if existing:
        logger.debug(f"Article already exists with URL: {article_url}")
        return True

    if guid:
        try:
            guid_query = text("meta_data->>'guid' = :guid")
            found = db.query(Article).filter(guid_query.bindparams(guid=guid)).first()
            if found:
                logger.debug(f"Article already exists with GUID {guid}: {article_url}")
                return True
        except Exception:
            pass

    published = entry.get("published_parsed") or entry.get("updated_parsed")
    published_at = datetime(*published[:6]) if published else datetime.utcnow()

    initial_content = ""
    if "content" in entry and entry["content"]:
        initial_content = entry["content"][0].get("value", "")
    elif "summary_detail" in entry:
        initial_content = entry["summary_detail"].get("value", "")

    meta_data = {
        "guid": guid or "",
        "tags": [tag.get("term", "") for tag in entry.get("tags", [])] if entry.get("tags") else [],
        "categories": entry.get("categories", []),
        "enclosures": [
            {"url": e.get("href", ""), "type": e.get("type", "")}
            for e in entry.get("enclosures", [])
        ]
        if entry.get("enclosures")
        else [],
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
        scraped_data = _scrape_article_content(
            article_url,
            getattr(feed, "scraping_difficulty", None),
            is_first_scrape=is_first_scrape,
            feed_id=feed.id if is_first_scrape else None,
            db=db if is_first_scrape else None,
        )

        if scraped_data:
            metadata = scraped_data.get("metadata", {})
            if metadata.get("paywall_detected"):
                logger.warning(f"Paywall detected for article {article_url}, skipping")
                return False
            if metadata.get("quality_issues"):
                logger.warning(f"Quality issues for {article_url}: {metadata.get('quality_issues')}, skipping")
                return False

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

        # Relax initial threshold to widen ingestion; we still require some substance
        if not content or len(content.strip()) < 120:
            logger.info(f"Accepting short content (len={len(content.strip()) if content else 0}) for {article_url}")

        paragraphs = [p for p in content.split("\n") if p.strip()]
        if len(paragraphs) < 2:
            logger.info(f"Accepting low-paragraph content ({len(paragraphs)}) for {article_url}")

        try:
            from ....services.article.text_analysis import analyze_full_article

            analysis_result = analyze_full_article(content)
            if analysis_result:
                flant5_summary = analysis_result.get("summary")
                if not summary and flant5_summary:
                    summary = flant5_summary
                flant5_sentiment = analysis_result.get("sentiment")
                flant5_bias = analysis_result.get("bias")
                logger.info(f"Generated FLAN-T5 analysis for article: {title}")
        except Exception:
            pass

        try:
            key_terms = get_all_terms(content or summary, title)
            keywords_json = json.dumps(key_terms["keywords"]) if key_terms and key_terms.get("keywords") else None
            meta_data["key_terms"] = key_terms
            logger.info(f"Extracted {len(key_terms.get('keywords', []))} keywords for article: {title}")
        except Exception as exc:
            logger.warning(f"Failed to extract keywords for article {article_url}: {exc}")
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
            image_url=extract_image(entry),
            meta_data=meta_data,
            keywords=keywords_json,
        )

        db.add(article)
        db.commit()
        logger.info(f"Added new article: {article.title} from feed: {feed.title}")

        try:
            article_list = [article]
            if hasattr(topic_modeling_service, "_assign_categories_to_articles"):
                topic_modeling_service._assign_categories_to_articles(db, article_list)
                db.commit()
                logger.info(f"Categorized article: {article.title}")
        except Exception as exc:
            logger.warning(f"Failed to categorize article {article.url}: {exc}")

        return True

    except Exception as exc:  # pragma: no cover
        logger.exception(f"Exception while processing entry {article_url}: {exc}")
        try:
            db.rollback()
        except Exception:
            pass
        return False


def extract_image(entry):
    """Extract image URL from a feed entry."""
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
        img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
        if img_match:
            return img_match.group(1)
    return None