from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from ...database.config import get_db
from ...database.models import User, Feed, user_feeds
from ...schemas.feed import Feed as FeedSchema
from ...services.auth import get_current_active_user
router = APIRouter()

@router.get('/feeds', response_model=List[FeedSchema])
async def get_user_feeds(db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    """Get all feeds followed by the current user"""
    return current_user.feeds

@router.post('/feeds/{feed_id}', status_code=status.HTTP_201_CREATED)
async def follow_feed(feed_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    """Follow a feed"""
    feed = db.query(Feed).filter(Feed.id == feed_id, Feed.is_active == True).first()
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found or is inactive')
    if feed in current_user.feeds:
        return {'message': 'Already following this feed'}
    current_user.feeds.append(feed)
    db.commit()
    return {'message': 'Feed followed successfully'}

@router.delete('/feeds/{feed_id}', status_code=status.HTTP_200_OK)
async def unfollow_feed(feed_id: int, db: Session=Depends(get_db), current_user: User=Depends(get_current_active_user)):
    """Unfollow a feed"""
    feed = db.query(Feed).filter(Feed.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Feed not found')
    if feed not in current_user.feeds:
        return {'message': 'Not following this feed'}
    current_user.feeds.remove(feed)
    db.commit()
    return {'message': 'Feed unfollowed successfully'}