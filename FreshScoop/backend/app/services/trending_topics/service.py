"""
Trending Topics Service

Provides pre-computation of trending topics and keyword clusters.
These trending topics are stored in the database and refreshed periodically.
"""
import logging
import threading
import time
import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import defaultdict, Counter
from sqlalchemy import func, desc
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from concurrent.futures import ThreadPoolExecutor

from ...database.base import get_db
from ...database.models import Article, Topic, TrendingTopic, trending_topic_articles
from ...core.config import settings
from .summarization import generate_newspaper_summary, generate_flant5_summary_with_leaning_analysis

logger = logging.getLogger(__name__)

# Maximum number of concurrent summarization tasks
MAX_SUMMARIZATION_WORKERS = 3

class TrendingTopicsService:
    """Service for computing and storing trending topics"""
    
    def __init__(self):
        """Initialize the trending topics service"""
        self.initialized = False
        self._stop_event = threading.Event()
        self._refresh_thread = None
        
    async def initialize(self):
        """Initialize the service"""
        if self.initialized:
            return
            
        logger.info("Initializing trending topics service")
        
        # Run the initial computation
        db = next(get_db())
        self.compute_trending_topics(db)
        db.close()
            
        # Start the refresh thread
        self._stop_event.clear()
        self._refresh_thread = threading.Thread(
            target=self._refresh_loop,
            daemon=True
        )
        self._refresh_thread.start()
        
        self.initialized = True
    
    def stop(self):
        """Stop the service"""
        if self._refresh_thread and self._refresh_thread.is_alive():
            self._stop_event.set()
            self._refresh_thread.join(timeout=10)
        
    def _refresh_loop(self):
        """Loop that refreshes trending topics at regular intervals"""
        # Run every 30 minutes
        interval_seconds = 30 * 60
        
        while not self._stop_event.is_set():
            # Wait for the specified interval or until stop is called
            if self._stop_event.wait(timeout=interval_seconds):
                break
                
            # Refresh the trending topics
            try:
                db = next(get_db())
                self.compute_trending_topics(db)
                db.close()
            except Exception as e:
                logger.error(f"Error refreshing trending topics: {e}")
    
    def compute_trending_topics(self, db: Session):
        """
        Compute trending topics and store them in the database.
        This will replace all existing trending topics.
        """
        # Clear all existing trending topics
        self._clear_trending_topics(db)
        
        # Compute global trending topics
        global_topics = self._compute_global_trending_topics(db)
        
        # Compute topic-specific trending clusters
        specific_topics = self._compute_topic_specific_clusters(db)
        
        # Store all trending topics in the database
        all_topics = global_topics + specific_topics
        self._store_trending_topics(db, all_topics)
    
    def _clear_trending_topics(self, db: Session):
        """Clear all existing trending topics from the database"""
        try:
            # Delete all rows from the association table first
            db.execute(trending_topic_articles.delete())
            
            # Delete all trending topics
            db.query(TrendingTopic).delete()
            
            db.commit()
        except Exception as e:
            logger.error(f"Error clearing trending topics: {e}")
            db.rollback()
            raise
    
    def _compute_global_trending_topics(self, db: Session, days: int = 3, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Compute global trending topics based on keyword clustering of recent articles.
        
        Args:
            db: Database session
            days: Number of days to look back
            limit: Maximum number of trending topics to compute
            
        Returns:
            List of trending topic dictionaries
        """
        logger.info(f"Computing global trending topics (days={days}, limit={limit})")
        
        # Calculate the date threshold for recent articles
        recent_threshold = datetime.now() - timedelta(days=days)
        
        # Get recent articles with keywords
        recent_articles = (
            db.query(Article)
            .filter(Article.published_at >= recent_threshold)
            .filter(Article.keywords != None)
            .filter(Article.keywords != "[]")
            .order_by(Article.published_at.desc())
            .limit(300)  # Limit to 300 most recent articles for performance
            .all()
        )
        
        logger.info(f"Found {len(recent_articles)} recent articles with keywords")
        
        # If too few articles, return empty list
        if len(recent_articles) < 5:
            logger.info("Too few recent articles, skipping global trending topics")
            return []
        
        # Build a keyword co-occurrence graph
        keyword_counts = Counter()
        keyword_articles = defaultdict(list)
        processed_article_ids = set()
        
        # Process each article to extract keywords
        for article in recent_articles:
            try:
                # Parse keywords with validation
                if not article.keywords or not article.keywords.strip().startswith('['):
                    continue
                    
                keywords = json.loads(article.keywords)
                if not keywords or not isinstance(keywords, list):
                    continue
                
                # Add to keyword counts and tracking
                for keyword in keywords:
                    keyword_lower = keyword.lower()
                    keyword_counts[keyword_lower] += 1
                    keyword_articles[keyword_lower].append(article)
            except json.JSONDecodeError:
                # Skip articles with invalid JSON silently
                continue
            except Exception as e:
                logger.error(f"Error processing article {article.id}: {e}")
                continue
        
        # Identify significant keywords (occurring in multiple articles)
        significant_keywords = [kw for kw, count in keyword_counts.items() 
                              if count >= 3 and len(kw) > 3]  # Must appear in at least 3 articles
        
        logger.info(f"Found {len(significant_keywords)} significant keywords")
        
        # Create clusters based on keyword co-occurrence
        clusters = []
        
        # Sort keywords by frequency for processing the most common first
        significant_keywords.sort(key=lambda k: keyword_counts[k], reverse=True)
        
        # High matching threshold - require at least this percentage of keyword overlap
        MIN_KEYWORD_OVERLAP = 0.65  # 65% overlap required
        
        for keyword in significant_keywords[:30]:  # Process top 30 keywords to limit processing time
            # Skip if too few articles with this keyword
            if len(keyword_articles[keyword]) < 3:
                continue
                
            # Get articles containing this keyword
            related_articles = keyword_articles[keyword]
            
            # Skip articles already in clusters
            available_articles = [a for a in related_articles 
                                if a.id not in processed_article_ids]
            
            # Skip if too few articles left
            if len(available_articles) < 3:
                continue
            
            # Find all keywords from these articles to identify co-occurring terms
            cluster_keywords = defaultdict(int)
            
            for article in available_articles:
                if not article.keywords:
                    continue
                    
                try:
                    # Add validation before parsing
                    if not article.keywords.strip().startswith('['):
                        continue
                        
                    article_keywords = json.loads(article.keywords)
                    if not isinstance(article_keywords, list):
                        continue
                        
                    for kw in article_keywords:
                        cluster_keywords[kw.lower()] += 1
                except json.JSONDecodeError:
                    # Skip silently
                    continue
                except:
                    continue
            
            # Calculate keyword significance in this potential cluster
            total_articles = len(available_articles)
            significant_cluster_keywords = [
                (kw, count) for kw, count in cluster_keywords.items()
                if count >= total_articles * MIN_KEYWORD_OVERLAP  # Must appear in 65% of articles
            ]
            
            # Only form cluster if there are enough significant shared keywords
            if len(significant_cluster_keywords) < 2:
                continue
                
            # Calculate average time between articles to measure trending strength
            dates = [a.published_at for a in available_articles if a.published_at]
            if len(dates) >= 3:
                # Sort dates
                dates.sort()
                
                # Calculate average time between consecutive articles
                time_diffs = [(dates[i+1] - dates[i]).total_seconds() 
                            for i in range(len(dates)-1)]
                avg_time_diff = sum(time_diffs) / len(time_diffs)
                
                # Calculate time proximity score (higher for closer articles)
                # 24 hours = 86400 seconds, normalize to 0-1 range
                time_proximity = max(0, 1 - (avg_time_diff / (86400 * 2)))  # Tighter 2-day window
                
                # Skip if articles are too spread out
                if time_proximity < 0.5:  # Require at least moderate time proximity
                    continue
            else:
                continue  # Skip if not enough dates to calculate
            
            # Create a descriptive name from the top keywords
            # Sort by percentage of articles containing the keyword
            sorted_keywords = sorted(significant_cluster_keywords, 
                                    key=lambda k: k[1] / total_articles, 
                                    reverse=True)[:3]
            
            # Create cluster name from top keywords, capitalized and joined
            cluster_name = " ".join([kw.capitalize() for kw, _ in sorted_keywords[:3]])
            
            # Create description from articles
            sample_titles = [a.title for a in available_articles[:3]]
            cluster_description = "Trending: " + " | ".join(sample_titles)
            
            # Calculate cluster score (combining size and time proximity)
            cluster_size_score = min(1.0, len(available_articles) / 10)
            cluster_score = (cluster_size_score * 0.5) + (time_proximity * 0.5)
            
            if cluster_score >= 0.6:  # Only keep high-scoring clusters
                clusters.append({
                    'name': cluster_name,
                    'description': cluster_description,
                    'keywords': [k for k, _ in sorted_keywords],
                    'article_count': len(available_articles),
                    'score': cluster_score,
                    'articles': available_articles,
                    'article_ids': [a.id for a in available_articles],
                    'topic_type': 'global',
                    'parent_topic_id': None
                })
                
                # Mark these articles as processed
                for article in available_articles:
                    processed_article_ids.add(article.id)
        
        # Sort clusters by score
        clusters.sort(key=lambda c: c['score'], reverse=True)
        
        # Take top clusters
        top_clusters = clusters[:limit]
        
        logger.info(f"Created {len(top_clusters)} global trending topics")
        return top_clusters
    
    def _compute_topic_specific_clusters(self, db: Session, days: int = 7, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Compute trending keyword clusters within specific topics.
        
        Args:
            db: Database session
            days: Number of days to look back
            limit: Maximum number of clusters per topic
            
        Returns:
            List of trending topic dictionaries
        """
        logger.info(f"Computing topic-specific trending clusters (days={days}, limit={limit})")
        
        # Get all standard topics
        topics = db.query(Topic).all()
        
        # Skip if no topics exist
        if not topics:
            logger.info("No topics found, skipping topic-specific clusters")
            return []
        
        all_clusters = []
        
        # Process each topic
        for topic in topics:
            try:
                logger.info(f"Computing clusters for topic: {topic.name}")
                
                # Get clusters for this topic
                topic_clusters = self._compute_clusters_for_topic(db, topic, days, limit)
                
                # Add to the list of all clusters
                all_clusters.extend(topic_clusters)
                
                # Log the number of clusters found
                logger.info(f"Found {len(topic_clusters)} clusters for topic {topic.name}")
                
            except Exception as e:
                logger.error(f"Error computing clusters for topic {topic.name}: {e}")
        
        logger.info(f"Created {len(all_clusters)} topic-specific trending clusters")
        return all_clusters
    
    def _compute_clusters_for_topic(self, db: Session, topic: Topic, days: int, limit: int) -> List[Dict[str, Any]]:
        """
        Compute trending keyword clusters for a specific topic.
        
        Args:
            db: Database session
            topic: The topic to compute clusters for
            days: Number of days to look back
            limit: Maximum number of clusters to compute
            
        Returns:
            List of trending topic dictionaries
        """
        # Calculate the date threshold for recent articles
        recent_threshold = datetime.now() - timedelta(days=days)
        
        # Get recent articles for this topic with keywords
        recent_articles = (
            db.query(Article)
            .join(Article.topics)
            .filter(Topic.id == topic.id)
            .filter(Article.published_at >= recent_threshold)
            .filter(Article.keywords != None)
            .filter(Article.keywords != "[]")
            .order_by(Article.published_at.desc())
            .limit(200)  # Limit to 200 most recent articles for this topic
            .all()
        )
        
        logger.info(f"Found {len(recent_articles)} recent articles with keywords for topic {topic.name}")
        
        # If too few articles, return empty list
        if len(recent_articles) < 5:
            return []
        
        # Build a keyword co-occurrence graph
        keyword_counts = Counter()
        keyword_articles = defaultdict(list)
        processed_article_ids = set()
        
        # Process each article to extract keywords
        for article in recent_articles:
            try:
                # Parse keywords with validation
                if not article.keywords or not article.keywords.strip().startswith('['):
                    continue
                    
                keywords = json.loads(article.keywords)
                if not keywords or not isinstance(keywords, list):
                    continue
                
                # Add to keyword counts and tracking
                for keyword in keywords:
                    keyword_lower = keyword.lower()
                    keyword_counts[keyword_lower] += 1
                    keyword_articles[keyword_lower].append(article)
            except json.JSONDecodeError:
                # Skip articles with invalid JSON silently
                continue
            except Exception as e:
                logger.error(f"Error processing article {article.id}: {e}")
                continue
        
        # Identify significant keywords (occurring in multiple articles)
        # Lower threshold for within-topic clustering since we have fewer articles
        significant_keywords = [kw for kw, count in keyword_counts.items() 
                              if count >= 2 and len(kw) > 3]  # Must appear in at least 2 articles
        
        logger.info(f"Found {len(significant_keywords)} significant keywords for topic {topic.name}")
        
        # Create clusters based on keyword co-occurrence
        clusters = []
        
        # Sort keywords by frequency for processing the most common first
        significant_keywords.sort(key=lambda k: keyword_counts[k], reverse=True)
        
        # Lower matching threshold for within-topic clustering
        MIN_KEYWORD_OVERLAP = 0.5  # 50% overlap required for within-topic clustering
        
        for keyword in significant_keywords[:20]:  # Process top 20 keywords to limit processing time
            # Skip if too few articles with this keyword
            if len(keyword_articles[keyword]) < 2:  # Need at least 2 articles
                continue
                
            # Get articles containing this keyword
            related_articles = keyword_articles[keyword]
            
            # Skip articles already in clusters
            available_articles = [a for a in related_articles 
                                if a.id not in processed_article_ids]
            
            # Skip if too few articles left
            if len(available_articles) < 2:  # Need at least 2 articles
                continue
            
            # Find all keywords from these articles to identify co-occurring terms
            cluster_keywords = defaultdict(int)
            
            for article in available_articles:
                if not article.keywords:
                    continue
                    
                try:
                    # Add validation before parsing
                    if not article.keywords.strip().startswith('['):
                        continue
                        
                    article_keywords = json.loads(article.keywords)
                    if not isinstance(article_keywords, list):
                        continue
                        
                    for kw in article_keywords:
                        cluster_keywords[kw.lower()] += 1
                except json.JSONDecodeError:
                    # Skip silently
                    continue
                except:
                    continue
            
            # Calculate keyword significance in this potential cluster
            total_articles = len(available_articles)
            significant_cluster_keywords = [
                (kw, count) for kw, count in cluster_keywords.items()
                if count >= total_articles * MIN_KEYWORD_OVERLAP  # Must appear in 50% of articles
            ]
            
            # Only form cluster if there are enough significant shared keywords
            if len(significant_cluster_keywords) < 2:
                continue
                
            # Calculate average time between articles to measure trending strength
            dates = [a.published_at for a in available_articles if a.published_at]
            if len(dates) >= 2:  # Need at least 2 dates
                # Sort dates
                dates.sort()
                
                # Calculate average time between consecutive articles
                time_diffs = [(dates[i+1] - dates[i]).total_seconds() 
                            for i in range(len(dates)-1)]
                avg_time_diff = sum(time_diffs) / len(time_diffs)
                
                # Calculate time proximity score (higher for closer articles)
                # 24 hours = 86400 seconds, normalize to 0-1 range
                time_proximity = max(0, 1 - (avg_time_diff / (86400 * 3)))  # Wider 3-day window for within-topic
                
                # Skip if articles are too spread out
                if time_proximity < 0.4:  # Lower threshold for within-topic clustering
                    continue
            else:
                continue  # Skip if not enough dates to calculate
            
            # Create a descriptive name from the top keywords
            # Sort by percentage of articles containing the keyword
            sorted_keywords = sorted(significant_cluster_keywords, 
                                    key=lambda k: k[1] / total_articles, 
                                    reverse=True)[:3]
            
            # Create cluster name from top keywords, capitalized and joined
            cluster_name = " ".join([kw.capitalize() for kw, _ in sorted_keywords[:3]])
            
            # Create description from articles
            sample_titles = [a.title for a in available_articles[:2]]
            cluster_description = f"Trending in {topic.name}: " + " | ".join(sample_titles)
            
            # Calculate cluster score (combining size and time proximity)
            cluster_size_score = min(1.0, len(available_articles) / 5)  # Scale relative to topic size
            cluster_score = (cluster_size_score * 0.6) + (time_proximity * 0.4)
            
            if cluster_score >= 0.5:  # Lower threshold for within-topic clustering
                clusters.append({
                    'name': cluster_name,
                    'description': cluster_description,
                    'keywords': [k for k, _ in sorted_keywords],
                    'article_count': len(available_articles),
                    'score': cluster_score,
                    'articles': available_articles,
                    'article_ids': [a.id for a in available_articles],
                    'topic_type': 'topic_specific',
                    'parent_topic_id': topic.id
                })
                
                # Mark these articles as processed
                for article in available_articles:
                    processed_article_ids.add(article.id)
        
        # Sort clusters by score
        clusters.sort(key=lambda c: c['score'], reverse=True)
        
        # Take top clusters
        top_clusters = clusters[:limit]
        
        logger.info(f"Created {len(top_clusters)} clusters for topic {topic.name}")
        return top_clusters
    
    def _store_trending_topics(self, db: Session, trending_topics: List[Dict[str, Any]]):
        """
        Store the computed trending topics in the database.
        
        Args:
            db: Database session
            trending_topics: List of trending topic dictionaries
        """
        logger.info(f"Storing {len(trending_topics)} trending topics in the database")
        
        # First create and store all trending topics without summaries
        created_topics = []
        
        for i, topic_data in enumerate(trending_topics):
            try:
                # Create a new trending topic without summaries initially
                trending_topic = TrendingTopic(
                    name=topic_data['name'],
                    description=topic_data['description'],
                    keywords=topic_data['keywords'],
                    score=topic_data['score'],
                    topic_type=topic_data['topic_type'],
                    parent_topic_id=topic_data['parent_topic_id'],
                    created_at=datetime.utcnow()
                )
                
                # Add to database
                db.add(trending_topic)
                db.flush()  # Flush to get ID
                
                # Store article IDs for async processing
                article_ids = []
                
                # Add article associations
                for article in topic_data['articles']:
                    db.execute(
                        trending_topic_articles.insert().values(
                            trending_topic_id=trending_topic.id,
                            article_id=article.id
                        )
                    )
                    article_ids.append(article.id)
                
                # Store topic data for async processing
                if article_ids:
                    created_topics.append({
                        'topic_id': trending_topic.id,
                        'name': trending_topic.name,
                        'article_ids': article_ids
                    })
                
                logger.info(f"Stored trending topic: {trending_topic.name} with {len(topic_data['articles'])} articles")
                
            except Exception as e:
                logger.error(f"Error storing trending topic {topic_data['name']}: {e}")
                # Continue with next topic
        
        # Commit all changes to ensure topics are saved
        db.commit()
        logger.info("All trending topics stored successfully")
        
        # Launch background thread to generate summaries
        if created_topics:
            summarization_thread = threading.Thread(
                target=self._generate_summaries_in_background,
                args=(created_topics,),
                daemon=True
            )
            summarization_thread.start()
            logger.info(f"Started background summarization for {len(created_topics)} topics")

    def _generate_summaries_in_background(self, topics_data: List[Dict[str, Any]]):
        """
        Generate summaries for trending topics in a background thread.
        
        Args:
            topics_data: List of topic data with IDs and article IDs
        """
        logger.info(f"========== BACKGROUND SUMMARIZATION STARTING for {len(topics_data)} topics ==========")
        
        # Create a new database session for this thread
        db = next(get_db())
        
        try:
            # Count for progress tracking
            completed = 0
            total = len(topics_data)
            
            # Use a thread pool to limit concurrent summarization tasks
            with ThreadPoolExecutor(max_workers=MAX_SUMMARIZATION_WORKERS) as executor:
                # Submit each topic for summarization
                futures = []
                for topic_data in topics_data:
                    logger.info(f"Submitting topic '{topic_data['name']}' (ID: {topic_data['topic_id']}) for summarization")
                    futures.append(executor.submit(
                        self._summarize_single_topic,
                        db,
                        topic_data['topic_id'],
                        topic_data['name'],
                        topic_data['article_ids']
                    ))
                
                # Wait for all to complete
                for future in futures:
                    try:
                        future.result()  # Get the result to catch any exceptions
                        completed += 1
                        # Log progress periodically
                        if completed % 3 == 0 or completed == total:
                            logger.info(f"SUMMARIZATION PROGRESS: {completed}/{total} topics completed")
                    except Exception as e:
                        logger.error(f"ERROR in summarization task: {e}")
        
            logger.info("========== BACKGROUND SUMMARIZATION COMPLETED SUCCESSFULLY ==========")
        except Exception as e:
            logger.error(f"ERROR in background summarization thread: {e}")
        finally:
            db.close()

    def _summarize_single_topic(self, db: Session, topic_id: int, topic_name: str, article_ids: List[int]):
        """
        Generate summaries for a single trending topic.
        
        Args:
            db: Database session
            topic_id: ID of the trending topic
            topic_name: Name of the trending topic for logging
            article_ids: List of article IDs to summarize
        """
        try:
            logger.info(f">>> STARTING SUMMARIZATION for topic '{topic_name}' (ID: {topic_id})")
            
            # First, get fresh copies of the articles from the database
            articles = db.query(Article).filter(Article.id.in_(article_ids)).all()
            
            if not articles:
                logger.warning(f"No articles found for topic '{topic_name}' (ID: {topic_id})")
                return
            
            logger.info(f"Retrieved {len(articles)} articles for topic '{topic_name}' (ID: {topic_id})")
            
            # Generate newspaper3k summary
            logger.info(f"Generating newspaper3k summary for topic {topic_id}")
            newspaper_summary = generate_newspaper_summary(articles)
            
            # Generate flant5 summary and analysis
            logger.info(f"Generating flant5 summary for topic {topic_id}")
            flant5_result = generate_flant5_summary_with_leaning_analysis(articles)
            
            # Get the topic from the database
            topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
            if not topic:
                logger.error(f"Topic {topic_id} not found for updating summaries")
                return
            
            # Update the topic with summaries
            topic.newspaper3k_summary = newspaper_summary
            topic.flant5_summary = flant5_result["summary"]
            topic.flant5_sentiment = flant5_result["sentiment"]
            topic.flant5_bias = flant5_result["bias"]
            
            # Commit the changes
            db.commit()
            logger.info(f">>> COMPLETED SUMMARIZATION for topic '{topic_name}' (ID: {topic_id})")
        except Exception as e:
            logger.error(f"ERROR generating summaries for topic '{topic_name}' (ID: {topic_id}): {e}")
            db.rollback()

# Singleton instance
trending_topics_service = TrendingTopicsService() 