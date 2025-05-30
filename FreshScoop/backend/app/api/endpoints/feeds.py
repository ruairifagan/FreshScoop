from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import logging
import requests
import feedparser
from sqlalchemy.exc import IntegrityError
from pydantic import BaseModel
import time
from urllib.parse import urlparse
from ...database.config import get_db
from ...database.models import Feed, Organization, User, Article, user_feeds
from ...schemas.feed import Feed as FeedSchema
from ...schemas.feed import FeedCreate, FeedCreateWithOrg, FeedUpdate, FeedWithOrganization
from ...services.auth import get_current_active_user, get_admin_user
from ...services.feed.anti_scraping import (
    get_browser_headers, 
    add_random_delay, 
    get_domain_specific_config, 
    analyze_scraping_difficulty, 
    ScrapingMetrics,
    get_difficulty_description
)
from ...services.feed.feed_parser import parse_feed_with_fallbacks
router = APIRouter()
logger = logging.getLogger(__name__)

class ScrapingDifficultyUpdate(BaseModel):
    scraping_difficulty: int

class ActiveStateUpdate(BaseModel):
    is_active: bool

@router.get('/', response_model=List[FeedSchema])
async def list_feeds(skip: int=0, limit: int=100, include_inactive: bool=False, organization_id: int=None, db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    query = db.query(Feed)
    if not include_inactive:
        query = query.filter(Feed.is_active == True)
    if organization_id:
        query = query.filter(Feed.organization_id == organization_id)
    feeds = query.offset(skip).limit(limit).all()
    return feeds

@router.post('/', response_model=FeedSchema)
async def create_feed(feed: FeedCreate, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    existing_feed = db.query(Feed).filter(Feed.url == str(feed.url)).first()
    if existing_feed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Feed with URL '{feed.url}' already exists")
    db_feed = Feed(**feed.model_dump())
    db.add(db_feed)
    db.commit()
    db.refresh(db_feed)
    return db_feed

@router.post('/with-organization', response_model=FeedSchema)
async def create_feed_with_organization(feed_data: FeedCreateWithOrg, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    existing_feed = db.query(Feed).filter(Feed.url == feed_data.url).first()
    if existing_feed and (not existing_feed.is_active):
        organization_id = None
        if feed_data.organization_type == 'existing' and feed_data.organization_id:
            organization_id = feed_data.organization_id
        elif feed_data.organization_type == 'new':
            if feed_data.organization_name:
                db_org = Organization(name=feed_data.organization_name)
                db.add(db_org)
                db.commit()
                db.refresh(db_org)
                organization_id = db_org.id
        existing_feed.title = feed_data.title
        existing_feed.description = feed_data.description
        existing_feed.organization_id = organization_id
        existing_feed.is_active = True
        db.commit()
        db.refresh(existing_feed)
        return existing_feed
    active_feed = db.query(Feed).filter(Feed.url == feed_data.url, Feed.is_active == True).first()
    if active_feed:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Feed with URL '{feed_data.url}' already exists")
    try:
        time.sleep(1)
        headers = get_browser_headers()
        response = requests.get(feed_data.url, headers=headers, timeout=15)
        if response.status_code != 200:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Failed to access feed URL. Server returned HTTP {response.status_code}')
        content = response.text
        parsed_feed, error, difficulty = parse_feed_with_fallbacks(content, feed_data.url, feed_title=feed_data.title, current_difficulty=2)
        if not parsed_feed:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Failed to parse feed: {error}')
        if not parsed_feed.get('entries', []):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='The feed does not contain any entries')
        scraping_difficulty = difficulty if difficulty is not None else 2
    except requests.RequestException as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Failed to access feed URL: {str(e)}')
    organization_id = None
    if feed_data.organization_type == 'existing' and feed_data.organization_id:
        organization_id = feed_data.organization_id
        org = db.query(Organization).filter(Organization.id == organization_id).first()
        if not org:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f'Organization with ID {organization_id} not found')
    elif feed_data.organization_type == 'new' and feed_data.organization_name:
        db_org = Organization(name=feed_data.organization_name)
        db.add(db_org)
        db.commit()
        db.refresh(db_org)
        organization_id = db_org.id
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid organization information. For 'existing' type, provide organization_id. For 'new' type, provide organization_name.")
    feed_dict = feed_data.model_dump(exclude={'organization_type', 'organization_name'})
    feed_dict['organization_id'] = organization_id
    feed_dict['scraping_difficulty'] = scraping_difficulty
    db_feed = Feed(**feed_dict)
    db.add(db_feed)
    db.commit()
    db.refresh(db_feed)
    return db_feed

@router.get('/{feed_id}', response_model=FeedSchema)
async def get_feed(feed_id: int, include_inactive: bool=False, db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not db_feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
    if not db_feed.is_active and (not include_inactive):
        raise HTTPException(status_code=status.HTTP_410_GONE, detail='This feed has been deleted')
    return db_feed

@router.put('/{feed_id}', response_model=FeedSchema)
async def update_feed(feed_id: int, feed_data: FeedCreate, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    """Update a feed by ID (admin only)"""
    try:
        logger.info(f'Feed update request from user: {current_user.email}, is_admin: {current_user.is_admin}')
        logger.info(f'Feed update data: {feed_data}')
        db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
        if db_feed is None:
            logger.error(f'Feed with ID {feed_id} not found')
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
        if not db_feed.is_active:
            logger.error(f'Cannot update feed with ID {feed_id} because it is inactive (deleted)')
            raise HTTPException(status_code=status.HTTP_410_GONE, detail='This feed has been deleted and cannot be updated')
        if feed_data.url != db_feed.url:
            existing_feed = db.query(Feed).filter(Feed.url == str(feed_data.url), Feed.is_active == True, Feed.id != feed_id).first()
            if existing_feed:
                logger.error(f"Another active feed with URL '{feed_data.url}' already exists")
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Another feed with URL '{feed_data.url}' already exists")
        for key, value in feed_data.model_dump().items():
            setattr(db_feed, key, value)
        if 'organization_id' not in feed_data.model_dump() and db_feed.organization_id is None:
            logger.warning('Feed update missing organization_id, preserving original value if exists')
            original_feed = db.query(Feed).filter(Feed.id == feed_id).first()
            if original_feed and original_feed.organization_id:
                db_feed.organization_id = original_feed.organization_id
                logger.info(f'Restored organization_id: {original_feed.organization_id} for feed: {feed_id}')
        db.commit()
        db.refresh(db_feed)
        logger.info(f'Feed updated successfully: {db_feed.title} (ID: {db_feed.id})')
        return db_feed
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f'Unexpected error updating feed: {str(e)}', exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Unexpected error updating feed: {str(e)}')

@router.delete('/{feed_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_feed(feed_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    """Delete a feed by ID (admin only)"""
    db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if db_feed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
    db.query(Article).filter(Article.feed_id == feed_id).delete()
    db.execute(user_feeds.delete().where(user_feeds.c.feed_id == feed_id))
    db_feed.is_active = False
    db.commit()

@router.put('/{feed_id}/scraping-difficulty', response_model=FeedSchema)
async def update_scraping_difficulty(feed_id: int, difficulty_data: ScrapingDifficultyUpdate, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    """
    Update a feed's scraping difficulty setting (admin only)
    
    Difficulty levels:
    - 0: Easy/No protection (minimal delays)
    - 1: Normal (standard delays)
    - 2: Moderate protection (increased delays)
    - 3: Heavy protection (maximum delays)
    """
    try:
        logger.info(f'Scraping difficulty update request from user: {current_user.email}, is_admin: {current_user.is_admin}')
        db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
        if db_feed is None:
            logger.error(f'Feed with ID {feed_id} not found')
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
        if not db_feed.is_active:
            logger.error(f'Cannot update feed with ID {feed_id} because it is inactive (deleted)')
            raise HTTPException(status_code=status.HTTP_410_GONE, detail='This feed has been deleted and cannot be updated')
        if difficulty_data.scraping_difficulty not in [0, 1, 2, 3]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Scraping difficulty must be between 0-3')
        db_feed.scraping_difficulty = difficulty_data.scraping_difficulty
        db.commit()
        db.refresh(db_feed)
        logger.info(f'Updated scraping difficulty for feed ID {feed_id} to {difficulty_data.scraping_difficulty}')
        return db_feed
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f'Error updating scraping difficulty: {str(e)}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error updating scraping difficulty: {str(e)}')

@router.get('/{feed_id}/scraping-difficulty', response_model=Dict[str, Any])
async def get_feed_scraping_difficulty(feed_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    """
    Get a feed's scraping difficulty setting with human-readable description
    
    Returns:
    {
        "difficulty": 0-3,
        "description": "Human-readable description"
    }
    """
    db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if db_feed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
    if not db_feed.is_active:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail='This feed has been deleted')
    return {'difficulty': db_feed.scraping_difficulty, 'description': get_difficulty_description(db_feed.scraping_difficulty)}

@router.put('/{feed_id}/active-state', response_model=FeedSchema)
async def update_feed_active_state(feed_id: int, active_state: ActiveStateUpdate, db: Session=Depends(get_db), current_user: User=Depends(get_admin_user)):
    """
    Update a feed's active state (admin only)
    """
    try:
        logger.info(f'Feed active state update request from user: {current_user.email}, is_admin: {current_user.is_admin}')
        logger.info(f'Setting feed {feed_id} active state to: {active_state.is_active}')
        db_feed = db.query(Feed).filter(Feed.id == feed_id).first()
        if db_feed is None:
            logger.error(f'Feed with ID {feed_id} not found')
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
        db_feed.is_active = active_state.is_active
        db.commit()
        db.refresh(db_feed)
        logger.info(f'Updated active state for feed ID {feed_id} to {active_state.is_active}')
        return db_feed
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f'Error updating feed active state: {str(e)}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error updating feed active state: {str(e)}')