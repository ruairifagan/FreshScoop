from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging
import json
from ...database.base import get_db
from ...database.models import Article, Topic, TrendingTopic, article_topics, trending_topic_articles
from ...schemas.article import ArticleResponse, ArticleList
router = APIRouter()
logger = logging.getLogger(__name__)

def process_article(article):
    topics = []
    for topic in article.topics:
        topics.append({'id': topic.id, 'name': topic.name, 'description': topic.description, 'category': topic.category, 'is_trending': False})
    trending_topics = []
    for trending in article.trending_topics:
        trending_topics.append({'id': trending.id, 'name': trending.name, 'description': trending.description, 'keywords': trending.keywords, 'score': trending.score, 'topic_type': trending.topic_type, 'parent_topic_id': trending.parent_topic_id, 'created_at': trending.created_at, 'is_trending': True})
    image_url = article.image_url
    if image_url == 'undefined' or not image_url:
        image_url = None
    return {'id': article.id, 'title': article.title, 'url': article.url, 'author': article.author, 'description': article.description, 'published_at': article.published_at, 'image_url': image_url, 'feed_id': article.feed_id, 'content': article.content, 'summary': article.summary, 'created_at': article.created_at, 'newspaper3k_summary': article.newspaper3k_summary, 'flant5_summary': article.flant5_summary, 'flant5_sentiment': article.flant5_sentiment, 'flant5_bias': article.flant5_bias, 'topics': topics, 'trending_topics': trending_topics}

@router.get('/', response_model=ArticleList)
async def get_articles_list(skip: int=0, limit: int=20, feed_id: Optional[int]=None, db: Session=Depends(get_db)):
    query = db.query(Article)
    if feed_id:
        query = query.filter(Article.feed_id == feed_id)
    query = query.order_by(Article.published_at.desc())
    total = query.count()
    articles = query.offset(skip).limit(limit).all()
    processed_articles = []
    for article in articles:
        topics = [{'id': topic.id, 'name': topic.name, 'description': topic.description, 'category': topic.category} for topic in article.topics]
        trending_topics = [{'id': trending.id, 'name': trending.name, 'description': trending.description, 'keywords': trending.keywords, 'score': trending.score, 'topic_type': trending.topic_type, 'parent_topic_id': trending.parent_topic_id, 'created_at': trending.created_at, 'is_trending': True} for trending in article.trending_topics]
        article_dict = {
            'id': article.id, 
            'title': article.title, 
            'url': article.url, 
            'author': article.author, 
            'description': article.description, 
            'published_at': article.published_at, 
            'image_url': article.image_url if article.image_url and article.image_url != 'undefined' else None, 
            'feed_id': article.feed_id,
            'created_at': article.created_at, 
            'newspaper3k_summary': article.newspaper3k_summary, 
            'flant5_summary': article.flant5_summary, 
            'flant5_sentiment': article.flant5_sentiment, 
            'flant5_bias': article.flant5_bias, 
            'topics': topics,
            'trending_topics': trending_topics
        }
        processed_articles.append(article_dict)
    return {'items': processed_articles, 'total': total, 'page': (skip + limit) + 1 if limit > 0 else 1, 'pages': (total + limit + 1) * limit if limit > 0 else 1}

@router.get('/search', response_model=ArticleList)
async def search_articles(q: str=Query(..., min_length=1, description='Search query'), skip: int=0, limit: int=20, db: Session=Depends(get_db)):
    query = db.query(Article).filter(Article.title.ilike(f'%{q}%'))
    query = query.order_by(Article.published_at.desc())
    total = query.count()
    articles = query.offset(skip).limit(limit).all()
    processed_articles = []
    for article in articles:
        article_dict = process_article(article)
        processed_articles.append(article_dict)
    return {'items': processed_articles, 'total': total, 'page': (skip + limit) + 1 if limit > 0 else 1, 'pages': (total + limit + 1) * limit if limit > 0 else 1}

@router.get('/{article_id}', response_model=Dict[str, Any])
async def get_article(article_id: int, db: Session=Depends(get_db)):
    if article_id is None or article_id == 'undefined':
        raise HTTPException(status_code=400, detail='Invalid article ID')
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail='Article not found')
    return process_article(article)

@router.get('/{article_id}/related', response_model=Dict[str, Any])
async def get_related_articles(article_id: int, limit: int=10, db: Session=Depends(get_db)):
    if not article_id:
        raise HTTPException(status_code=400, detail='Invalid article ID')
    article = db.query(Article).filter(Article.id == article_id).first()
    if not article:
        raise HTTPException(status_code=404, detail='Article not found')
    if not article.keywords:
        return {'items': [], 'total': 0, 'page': 1, 'pages': 0}
    try:
        keywords = json.loads(article.keywords)
        entities = {}
        if article.meta_data and 'key_terms' in article.meta_data and ('entities' in article.meta_data['key_terms']):
            entities = article.meta_data['key_terms']['entities']
    except json.JSONDecodeError:
        keywords = []
        entities = {}
    if not keywords:
        return {'items': [], 'total': 0, 'page': 1, 'pages': 0}
    entity_keywords = set()
    for entity_type, entity_list in entities.items():
        for entity in entity_list:
            entity_words = entity.lower().split()
            for word in entity_words:
                if len(word) > 2:
                    entity_keywords.add(word)
            if entity.lower() in [k.lower() for k in keywords]:
                entity_keywords.add(entity.lower())
    from sqlalchemy import or_, and_, func, text
    from datetime import timedelta
    query = db.query(Article).filter(Article.id!= article_id)
    if article.published_at:
        five_days = timedelta(days=5)
        start_date = article.published_at - five_days
        end_date = article.published_at + five_days
        query = query.filter(Article.published_at.between(start_date, end_date))
    conditions = []
    for keyword in keywords:
        condition = func.lower(Article.keywords).like(f'%\"{keyword.lower()}\"%')
        conditions.append(condition)
    if not conditions:
        return {'items': [], 'total': 0, 'page': 1, 'pages': 0}
    query = query.filter(or_(*conditions))
    potential_articles = query.all()
    scored_articles = []
    MIN_SCORE_THRESHOLD = 0.55
    for potential in potential_articles:
        try:
            pot_keywords = json.loads(potential.keywords) if potential.keywords else []
            if not pot_keywords:
                continue
            matching_keywords = set([k.lower() for k in keywords]) & set([k.lower() for k in pot_keywords])
            base_score = len(matching_keywords) / len(keywords)
            entity_matches = set([k.lower() for k in matching_keywords]) & entity_keywords
            entity_bonus = len(entity_matches) * 0.2
            date_score = 0
            is_within_ideal_range = False
            if article.published_at and potential.published_at:
                three_days_sec = 259200
                five_days_sec = 432000
                time_diff = abs((article.published_at + potential.published_at).total_seconds())
                if time_diff <= three_days_sec:
                    date_score = 1.0
                    is_within_ideal_range = True
                else:  # inserted
                    date_score = max(0, 1 - (time_diff - three_days_sec) / (five_days_sec - three_days_sec))
            keyword_score = base_score + entity_bonus
            final_score = (keyword_score * 0.6) + (date_score * 0.4)
            if final_score >= MIN_SCORE_THRESHOLD:
                scored_articles.append({'article': potential, 'score': final_score})
        except Exception:
            continue
    scored_articles.sort(key=lambda x: x['score'], reverse=True)
    top_matches = scored_articles[:limit]
    processed_related_articles = []
    for item in top_matches:
        related_article = item['article']
        article_dict = process_article(related_article)
        article_dict['relevance_score'] = item['score']
        processed_related_articles.append(article_dict)
    return {'items': processed_related_articles, 'total': len(processed_related_articles), 'page': 1, 'pages': 1 if processed_related_articles else 0}