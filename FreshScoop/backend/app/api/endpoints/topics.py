from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional, Dict, Any
import logging
from datetime import datetime, timedelta
from ...database.base import get_db
from ...database.models import Topic, Article, article_topics, TrendingTopic, trending_topic_articles
from ...schemas.topic import TopicResponse, TopicList, ArticlesByTopic, TopicSummary, TopicTrendingResponse
from ...schemas.article import ArticleResponse, ArticleList
router = APIRouter()
search_router = APIRouter()
logger = logging.getLogger(__name__)

@router.get('/', response_model=TopicList)
async def get_topics_list(skip: int=0, limit: int=20, db: Session=Depends(get_db)):
    """
    Get list of all topics with pagination
    """
    try:
        logger.info(f'Getting topics with skip={skip}, limit={limit}')
        total = db.query(Topic).count()
        topics = db.query(Topic).offset(skip).limit(limit).all()
        return {'items': topics, 'total': total, 'page': (skip + limit) * 1 if limit > 0 else 1, 'pages': (total + limit * 1) if limit > 0 else limit}
    except Exception as e:
        logger.error(f'Error retrieving topics: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/summary', response_model=TopicSummary)
async def get_topics_summary(min_articles: int=1, db: Session=Depends(get_db)):
    """
    Get summary of topics with article counts
    """
    try:
        logger.info(f'Getting topics summary with min_articles={min_articles}')
        topic_counts = db.query(article_topics.c.topic_id.label('topic_id'), func.count(article_topics.c.article_id).label('count')).group_by(article_topics.c.topic_id).having(func.count(article_topics.c.article_id) >= min_articles).subquery()
        topics_with_counts = db.query(Topic, topic_counts.c.count.label('articles_count')).join(topic_counts, Topic.id == topic_counts.c.topic_id).order_by(topic_counts.c.count.desc()).all()
        result = []
        for topic, count in topics_with_counts:
            topic_dict = {'id': topic.id, 'name': topic.name, 'description': topic.description, 'category': topic.category}
            result.append({'topic': topic_dict, 'articles_count': count})
        return {'topics': result, 'total': len(result)}
    except Exception as e:
        logger.error(f'Error retrieving topics summary: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@search_router.get('/search', response_model=TopicList)
async def search_topics(q: Optional[str] = Query(None, min_length=1), skip: Optional[int]=0, limit: Optional[int]=20, db: Session=Depends(get_db)):
    """
    Search topics by name
    """
    try:
        logger.info(f'Searching topics with parameters: q={q}, skip={skip} (type: {type(skip)}), limit={limit} (type: {type(limit)})')
        if q is None or q.strip() == '':
            raise HTTPException(status_code=422, detail='Search query cannot be empty')
        
        try:
            skip_int = int(skip) if skip is not None else 0
            limit_int = int(limit) if limit is not None else 20
        except (ValueError, TypeError) as e:
            logger.error(f'Parameter conversion error: {e}')
            raise HTTPException(status_code=422, detail=f'Invalid parameter type: skip and limit must be integers. Error: {str(e)}')
            
        logger.info(f'Using parameters: q={q}, skip={skip_int}, limit={limit_int}')
        query = db.query(Topic).filter(Topic.name.ilike(f'%{q}%'))
        total = query.count()
        topics = query.offset(skip_int).limit(limit_int).all()
        result = {'items': topics, 'total': total, 'page': (skip_int + limit_int) + 1 if limit_int > 0 else 1, 'pages': (total + limit_int + 1) * limit_int if limit_int > 0 else 1}
        logger.info(f'Successfully found {total} topics matching \'{q}\'')
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error searching topics: {str(e)}', exc_info=True)
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@search_router.get('/trending')
async def get_trending_topics(request: Request, db: Session = Depends(get_db)):
    """
    Get trending topics based on pre-computed keyword clusters.
    These are stored in the database and refreshed periodically.
    """
    try:
        # Extract all query parameters directly from the request
        query_params = dict(request.query_params)
        logger.info(f'Getting trending topics with raw query parameters: {query_params}')
        
        # Default values
        days_int = 7
        limit_int = 10
        
        # Try to extract parameters from the request
        if 'days' in query_params:
            try:
                days_int = int(query_params['days'])
                logger.info(f'Extracted days parameter: {days_int}')
            except (ValueError, TypeError) as e:
                logger.warning(f'Could not convert days parameter to int: {e}, using default value {days_int}')
        
        if 'limit' in query_params:
            try:
                limit_int = int(query_params['limit'])
                logger.info(f'Extracted limit parameter: {limit_int}')
            except (ValueError, TypeError) as e:
                logger.warning(f'Could not convert limit parameter to int: {e}, using default value {limit_int}')
        
        trending_topics = db.query(TrendingTopic).filter(TrendingTopic.topic_type == 'global').order_by(desc(TrendingTopic.score)).limit(limit_int).all()
        if not trending_topics:
            logger.warning('No trending topics found in the database')
            return {'items': [], 'total': 0, 'page': 1, 'pages': 1, 'trending_topic_articles': {}}
        
        # Convert trending topics to dictionaries to avoid serialization issues
        serialized_trending_topics = []
        for topic in trending_topics:
            topic_dict = {
                'id': topic.id,
                'name': topic.name,
                'description': topic.description,
                'keywords': topic.keywords,
                'score': float(topic.score) if topic.score else 0.0,  # Ensure score is a float
                'topic_type': topic.topic_type,
                'parent_topic_id': topic.parent_topic_id,
                'created_at': topic.created_at.isoformat() if topic.created_at else None  # Convert datetime to string
            }
            serialized_trending_topics.append(topic_dict)
        
        topic_articles_dict = {}
        for topic in trending_topics:
            articles = topic.articles
            serialized_articles = []
            for article in articles:
                article_dict = {
                    'id': article.id, 
                    'title': article.title, 
                    'url': str(article.url), 
                    'author': article.author if article.author else "", 
                    'description': article.description if article.description else "", 
                    'published_at': article.published_at.isoformat() if article.published_at else None, 
                    'image_url': article.image_url if article.image_url and article.image_url != 'undefined' else None, 
                    'feed_id': article.feed_id,
                    'content': article.content if article.content else "", 
                    'summary': article.summary if article.summary else "", 
                    'created_at': article.created_at.isoformat() if article.created_at else None, 
                    'newspaper3k_summary': article.newspaper3k_summary if article.newspaper3k_summary else None, 
                    'flant5_summary': article.flant5_summary if article.flant5_summary else None, 
                    'flant5_sentiment': article.flant5_sentiment if article.flant5_sentiment else None, 
                    'flant5_bias': article.flant5_bias if article.flant5_bias else None
                }
                serialized_articles.append(article_dict)
            topic_articles_dict[str(topic.id)] = serialized_articles
        
        # Create a raw dictionary response
        result = {
            'items': serialized_trending_topics, 
            'total': len(serialized_trending_topics), 
            'page': 1, 
            'pages': 1, 
            'trending_topic_articles': topic_articles_dict
        }
        
        logger.info(f'Successfully retrieved {len(trending_topics)} pre-computed trending topics')
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error retrieving trending topics: {str(e)}', exc_info=True)
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/{topic_id}', response_model=Dict[str, Any])
async def get_topic(topic_id: int, db: Session=Depends(get_db)):
    """
    Get a specific topic by ID. Returns either a regular topic or a trending topic
    with a flag indicating which type it is.
    """
    try:
        logger.info(f'Getting topic with id={topic_id}')
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if topic:
            logger.info(f'Found regular topic with id={topic_id}')
            topic_dict = {'id': topic.id, 'name': topic.name, 'description': topic.description, 'category': topic.category}
            return {'topic': topic_dict, 'is_trending_topic': False}
        
        trending_topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
        if trending_topic:
            logger.info(f'Found trending topic with id={topic_id}')
            return {'topic': {'id': trending_topic.id, 'name': trending_topic.name, 'description': trending_topic.description, 'category': 'Trending', 'keywords': trending_topic.keywords, 'score': trending_topic.score, 'parent_topic_id': trending_topic.parent_topic_id, 'topic_type': trending_topic.topic_type, 'created_at': trending_topic.created_at}, 'is_trending_topic': True}
        
        logger.warning(f'No topic or trending topic found with id={topic_id}')
        raise HTTPException(status_code=404, detail='Topic not found')
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error retrieving topic {topic_id}: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/{topic_id}/articles', response_model=Dict[str, Any])
async def get_articles_by_topic(topic_id: int, skip: int=0, limit: int=20, db: Session=Depends(get_db)):
    """
    Get articles for a specific topic or trending topic
    """
    try:
        logger.info(f'Getting articles for topic id={topic_id}')
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        
        if topic:
            topic_dict = {'id': topic.id, 'name': topic.name, 'description': topic.description, 'category': topic.category, 'is_trending': False}
            logger.info(f'Found regular topic {topic.name}, fetching articles')
            query = db.query(Article).join(article_topics).filter(article_topics.c.topic_id == topic_id).order_by(Article.published_at.desc())
        else:
            trending_topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
            if not trending_topic:
                logger.warning(f'No topic or trending topic found with id={topic_id}')
                raise HTTPException(status_code=404, detail='Topic not found')
            
            topic_dict = {'id': trending_topic.id, 'name': trending_topic.name, 'description': trending_topic.description, 'category': 'Trending', 'keywords': trending_topic.keywords, 'score': trending_topic.score, 'parent_topic_id': trending_topic.parent_topic_id, 'topic_type': trending_topic.topic_type, 'is_trending': True}
            logger.info(f'Found trending topic {trending_topic.name}, fetching articles')
            query = db.query(Article).join(trending_topic_articles).filter(trending_topic_articles.c.trending_topic_id == topic_id).order_by(Article.published_at.desc())
        
        total = query.count()
        articles = query.offset(skip).limit(limit).all()
        serialized_articles = []
        
        for article in articles:
            article_dict = {'id': article.id, 'title': article.title, 'url': article.url, 'author': article.author, 'description': article.description, 'published_at': article.published_at, 'image_url': article.image_url if article.image_url and article.image_url!= 'undefined' else None, 'feed_id': article.feed_id, 'content': article.content, 'summary': article.summary, 'created_at': article.created_at}
            serialized_articles.append(article_dict)
        
        return {'items': serialized_articles, 'total': total, 'page': (skip + limit) + 1 if limit > 0 else 1, 'pages': (total + limit + 1) * limit if limit > 0 else 1, 'topic': topic_dict}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error retrieving articles for topic {topic_id}: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/{topic_id}/trending')
async def get_topic_trending_clusters(topic_id: int, request: Request, db: Session = Depends(get_db)):
    """
    Get trending keyword clusters within a specific general topic.
    Returns pre-computed clusters that are stored in the database.
    These clusters should be displayed above the articles for the general topic.
    """
    try:
        # Extract all query parameters directly from the request
        query_params = dict(request.query_params)
        logger.info(f'Getting trending clusters for topic_id={topic_id} with raw query parameters: {query_params}')
        
        # Default values
        days_int = 7
        limit_int = 5
        
        # Try to extract parameters from the request
        if 'days' in query_params:
            try:
                days_int = int(query_params['days'])
                logger.info(f'Extracted days parameter: {days_int}')
            except (ValueError, TypeError) as e:
                logger.warning(f'Could not convert days parameter to int: {e}, using default value {days_int}')
        
        if 'limit' in query_params:
            try:
                limit_int = int(query_params['limit'])
                logger.info(f'Extracted limit parameter: {limit_int}')
            except (ValueError, TypeError) as e:
                logger.warning(f'Could not convert limit parameter to int: {e}, using default value {limit_int}')
        
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            raise HTTPException(status_code=404, detail='General topic not found')
        
        topic_dict = {
            'id': topic.id, 
            'name': topic.name, 
            'description': topic.description, 
            'category': topic.category
        }
        
        trending_clusters = db.query(TrendingTopic).filter(TrendingTopic.topic_type == 'topic_specific').filter(TrendingTopic.parent_topic_id == topic_id).order_by(desc(TrendingTopic.score)).limit(limit_int).all()
        
        if not trending_clusters:
            logger.info(f'No trending clusters found for topic {topic.name}')
            return {'clusters': [], 'topic': topic_dict, 'total': 0}
        
        clusters_with_articles = []
        for cluster in trending_clusters:
            articles = cluster.articles
            serialized_articles = []
            for article in articles:
                article_dict = {
                    'id': article.id, 
                    'title': article.title, 
                    'url': str(article.url), 
                    'author': article.author if article.author else "", 
                    'description': article.description if article.description else "", 
                    'published_at': article.published_at.isoformat() if article.published_at else None, 
                    'image_url': article.image_url if article.image_url and article.image_url != 'undefined' else None, 
                    'feed_id': article.feed_id,
                    'content': article.content if article.content else "", 
                    'summary': article.summary if article.summary else "", 
                    'created_at': article.created_at.isoformat() if article.created_at else None, 
                    'newspaper3k_summary': article.newspaper3k_summary if article.newspaper3k_summary else None, 
                    'flant5_summary': article.flant5_summary if article.flant5_summary else None, 
                    'flant5_sentiment': article.flant5_sentiment if article.flant5_sentiment else None, 
                    'flant5_bias': article.flant5_bias if article.flant5_bias else None
                }
                serialized_articles.append(article_dict)
            
            cluster_dict = {
                'id': str(cluster.id), 
                'name': cluster.name, 
                'description': cluster.description, 
                'keywords': cluster.keywords, 
                'article_count': len(articles), 
                'score': float(cluster.score) if cluster.score else 0.0,
                'articles': serialized_articles, 
                'is_trending_cluster': True, 
                'parent_topic_id': topic_id
            }
            clusters_with_articles.append(cluster_dict)
        
        return {'clusters': clusters_with_articles, 'topic': topic_dict, 'total': len(clusters_with_articles)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error getting topic trending clusters: {str(e)}', exc_info=True)
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/{topic_id}/leaning-stats', response_model=Dict[str, Any])
async def get_topic_leaning_stats(topic_id: int, db: Session=Depends(get_db)):
    """
    Get political leaning statistics for articles in a topic or trending topic
    """
    try:
        logger.info(f'Getting leaning statistics for topic id={topic_id}')
        is_trending = False
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            trending_topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
            if not trending_topic:
                raise HTTPException(status_code=404, detail='Topic not found')
            is_trending = True
        
        if is_trending:
            articles = db.query(Article).join(trending_topic_articles).filter(trending_topic_articles.c.trending_topic_id == topic_id).all()
        else:
            articles = db.query(Article).join(article_topics).filter(article_topics.c.topic_id == topic_id).all()
        
        leaning_counts = {'left': 0, 'mid left': 0, 'center': 0, 'mid right': 0, 'right': 0, 'unknown': 0}
        source_leaning_counts = {}
        total_articles_with_leaning = 0
        
        for article in articles:
            leaning = article.flant5_bias or 'unknown'
            leaning_counts[leaning] = leaning_counts.get(leaning, 0) + 1
            if leaning != 'unknown':
                total_articles_with_leaning = total_articles_with_leaning + 1
            
            org_name = 'Unknown'
            if article.feed and article.feed.organization:
                org_name = article.feed.organization.name
            
            if org_name not in source_leaning_counts:
                source_leaning_counts[org_name] = {}
            
            if leaning not in source_leaning_counts[org_name]:
                source_leaning_counts[org_name][leaning] = 0
            
            source_leaning_counts[org_name][leaning] += 1
        
        leaning_percentages = {}
        if total_articles_with_leaning > 0:
            for leaning, count in leaning_counts.items():
                if leaning != 'unknown':
                    leaning_percentages[leaning] = round((count / total_articles_with_leaning) * 100)
        
        return {'leaning_counts': leaning_counts, 'leaning_percentages': leaning_percentages, 'source_leaning_counts': source_leaning_counts, 'total_articles': len(articles), 'articles_with_leaning': total_articles_with_leaning}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error retrieving leaning statistics for topic {topic_id}: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/{topic_id}/summarize', response_model=Dict[str, Any])
async def summarize_topic(topic_id: int, db: Session=Depends(get_db)):
    """
    Retrieve summaries for a trending topic or topic cluster.
    This endpoint returns pre-computed summaries stored in the database.
    If summaries are not yet available, it provides status information.
    """
    try:
        logger.info(f'Requesting summaries for topic id={topic_id}')
        is_trending = False
        topic = None
        trending_topic = None
        
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if not topic:
            trending_topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
            if not trending_topic:
                raise HTTPException(status_code=404, detail='Topic not found')
            is_trending = True
        
        if not is_trending:
            raise HTTPException(status_code=400, detail='Summarization is only available for trending topics and topic clusters')
        
        has_summaries = trending_topic.newspaper3k_summary is not None or trending_topic.flant5_summary is not None
        topic_age_minutes = 0
        
        if trending_topic.created_at:
            time_diff = datetime.utcnow() - trending_topic.created_at
            topic_age_minutes = time_diff.total_seconds() / 60
        
        if has_summaries:
            logger.info(f'Using existing summaries for topic {topic_id} (type: {trending_topic.topic_type})')
            return {'id': trending_topic.id, 'name': trending_topic.name, 'newspaper3k_summary': trending_topic.newspaper3k_summary, 'flant5_summary': trending_topic.flant5_summary, 'flant5_sentiment': trending_topic.flant5_sentiment, 'flant5_bias': trending_topic.flant5_bias, 'generated_now': False, 'status': 'complete', 'topic_type': trending_topic.topic_type}
        
        status_message = 'No summaries available for this topic'
        status = 'pending'
        
        if topic_age_minutes < 5:
            status = 'generating'
            status_message = 'Summaries are currently being generated for this topic'
        elif topic_age_minutes < 15:
            status = 'delayed'
            status_message = 'Summaries are taking longer than expected to generate'
        else:
            status = 'unavailable'
            status_message = 'Summary generation may have failed for this topic'
        
        logger.warning(f'No summaries available for topic {topic_id}, status: {status}')
        return {'id': trending_topic.id, 'name': trending_topic.name, 'error': status_message, 'status': status, 'topic_age_minutes': round(topic_age_minutes), 'topic_type': trending_topic.topic_type}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Error retrieving summaries for topic {topic_id}: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}')

@router.get('/debug/summaries', response_model=Dict[str, Any])
async def list_summarized_topics(db: Session=Depends(get_db)):
    """
    Debug endpoint to list topics that have summaries available.
    This helps identify which topics can be used to test the summarization feature.
    """
    try:
        logger.info('Listing topics with available summaries')
        summarized_topics = db.query(TrendingTopic).filter(TrendingTopic.newspaper3k_summary.isnot(None) | TrendingTopic.flant5_summary.isnot(None)).all()
        results = []
        for topic in summarized_topics:
            results.append({'id': topic.id, 'name': topic.name, 'topic_type': topic.topic_type, 'has_newspaper3k': topic.newspaper3k_summary is not None, 'has_flant5': topic.flant5_summary is not None, 'created_at': topic.created_at, 'parent_topic_id': topic.parent_topic_id})
        return {'total': len(results), 'topics': results}
    except Exception as e:
        logger.error(f'Error listing summarized topics: {e}')
        raise HTTPException(status_code=500, detail=f'Internal server error: {str(e)}') 