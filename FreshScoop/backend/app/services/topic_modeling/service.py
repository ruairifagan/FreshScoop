"""\nArticle Categorization Service\n\nThis service provides categorization functionality for news articles,\nallowing the system to automatically assign standard categories to articles.\n"""
import logging
import json
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from ...core.config import settings
from ...database.models import Article, Topic, article_topics
from ...database.base import get_db
from .standard_categories import STANDARD_CATEGORIES, identify_category
logger = logging.getLogger(__name__)

class TopicModelingService:
    """Service for categorizing news articles using standard categories"""

    def __init__(self):
        """Initialize the topic modeling service"""
        self.initialized = True

    async def initialize(self):
        """Async initialization method (required for service interface)"""
        logger.info('Topic modeling service initialized')

    async def process_new_articles(self, db: Session, max_age_days: int=7):
        """Process new articles that don't have topics assigned yet"""
        if not settings.ENABLE_TOPIC_MODELING:
            logger.info('Article categorization is disabled in settings')
            return
        
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        query = db.query(Article).filter(
            (Article.topic_data == None) | 
            (Article.topic_data == {}) | 
            (Article.topic_data == '{}')
        ).filter(Article.created_at >= cutoff_date).order_by(Article.created_at.desc())
        
        articles = query.all()
        if not articles:
            return
        
        logger.info(f'Found {len(articles)} articles for category assignment')
        self._assign_categories_to_articles(db, articles)

    def _assign_categories_to_articles(self, db: Session, articles: List[Article]):
        """Assign standard categories to articles"""
        for article in articles:
            article_text = self._get_article_text(article)
            category_code = identify_category(article_text)
            if category_code:
                self._assign_category(db, article, category_code)
            else:
                self._assign_uncategorized(db, article)
        db.commit()

    def _get_article_text(self, article: Article) -> str:
        """Extract text from an article for categorization"""
        text = article.title or ''
        if article.description:
            text = text + f' {article.description}'
        if article.content:
            text = text + f' {article.content}'
        return text

    def _assign_category(self, db: Session, article: Article, category_code: str):
        """Assign a specific category to an article"""
        category_data = STANDARD_CATEGORIES[category_code]
        category_name = category_data['name']
        article.topic_data = {
            'model_type': 'standard_category',
            'timestamp': datetime.now().isoformat(),
            'standard_category': category_name,
            'category_code': category_code
        }
        article.categories = json.dumps([{
            'name': category_name,
            'code': category_code,
            'confidence': 1.0
        }])
        self._link_article_to_topic(db, article, category_name, category_data['description'], category_name)

    def _assign_uncategorized(self, db: Session, article: Article):
        """Assign article to uncategorized category"""
        article.topic_data = {
            'model_type': 'standard_category',
            'timestamp': datetime.now().isoformat(),
            'standard_category': 'Uncategorized',
            'category_code': 'UNCATEGORIZED'
        }
        article.categories = json.dumps([{
            'name': 'Uncategorized',
            'code': 'UNCATEGORIZED',
            'confidence': 1.0
        }])
        self._link_article_to_topic(db, article, 'Uncategorized', 'Articles without a specific category', 'Uncategorized')

    def _link_article_to_topic(self, db: Session, article: Article, topic_name: str, description: str, category: str):
        """Find or create a topic and link it to an article"""
        topic = db.query(Topic).filter(Topic.name == topic_name).first()
        if not topic:
            topic = Topic(name=topic_name, description=description, category=category)
            db.add(topic)
            db.flush()
        db.execute(article_topics.delete().where(article_topics.c.article_id == article.id))
        db.execute(article_topics.insert().values(article_id=article.id, topic_id=topic.id))

topic_modeling_service = TopicModelingService()