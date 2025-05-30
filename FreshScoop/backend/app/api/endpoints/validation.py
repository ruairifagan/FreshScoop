from fastapi import APIRouter, Depends, HTTPException, status, Security
from sqlalchemy.orm import Session
from typing import Dict, Optional, Any
import requests
import logging
import random
import time
from urllib.parse import urlparse
from pydantic import BaseModel, HttpUrl
from ...database.config import get_db
from ...database.models import Feed, Organization, User
from ...services.auth import get_current_active_user, get_admin_user
from ...services.feed.anti_scraping import get_browser_headers, add_random_delay, get_domain_specific_config
from ...services.feed.feed_parser import parse_feed_with_fallbacks, detect_binary_content
router = APIRouter()
logger = logging.getLogger(__name__)

class ValidationResult(BaseModel):
    is_valid: bool
    message: str
    details: Optional[Dict[str, Any]] = None
    recommended_difficulty: Optional[int] = None

@router.get('/test', response_model=Dict)
async def test_validation_router():
    """
    Simple test endpoint to check if the validation router is accessible
    """
    logger.info('Test validation router endpoint accessed')
    return {'status': 'ok', 'message': 'Validation router is working'}

@router.get('/rss', response_model=ValidationResult)
async def validate_rss_feed(url: HttpUrl):
    """
    Validate an RSS feed by URL.
    Returns validation status and details.
    """
    try:
        logger.info(f'Validating RSS feed: {url}')
        for difficulty_level in range(1, 4):
            logger.info(f'Attempting validation with difficulty level {difficulty_level}')
            domain = urlparse(str(url)).netloc
            domain_config = get_domain_specific_config(str(url), scraping_difficulty=difficulty_level)
            min_time, max_time = domain_config['wait_time']
            add_random_delay(min_time, max_time)
            headers = get_browser_headers()
            headers['Accept'] = 'application/rss+xml, application/atom+xml, application/xml, text/xml, */*'
            for key, value in domain_config['headers'].items():
                headers[key] = value
            
            try:
                response = requests.get(str(url), headers=headers, timeout=15)
                
                if response.status_code != 200:
                    logger.warning(f'HTTP {response.status_code} with difficulty level {difficulty_level}')
                    if response.status_code in (403, 429, 503) and difficulty_level < 3:
                        logger.info(f'Blocked with status {response.status_code}, trying higher difficulty')
                        continue
                    
                    if difficulty_level == 3:
                        logger.error(f'RSS validation failed: HTTP {response.status_code} at max difficulty')
                        return ValidationResult(
                            is_valid=False, 
                            message=f'Failed to fetch feed: HTTP {response.status_code}', 
                            details={'status_code': response.status_code}, 
                            recommended_difficulty=3
                        )
                
                content = response.text
                
                if detect_binary_content(content):
                    logger.warning(f'Binary content detected with difficulty {difficulty_level}, trying higher level')
                    if difficulty_level < 3:
                        continue
                
                parsed_feed, error, recommended_difficulty = parse_feed_with_fallbacks(
                    content, str(url), current_difficulty=difficulty_level
                )
                
                if recommended_difficulty is not None and recommended_difficulty > difficulty_level:
                    logger.info(f'Parser recommends difficulty {recommended_difficulty}, current is {difficulty_level}')
                    if difficulty_level < 3:
                        continue
                
                if parsed_feed:
                    entry_count = len(parsed_feed.get('entries', [])) if isinstance(parsed_feed, dict) else len(parsed_feed.entries)
                    final_difficulty = recommended_difficulty if recommended_difficulty is not None else difficulty_level
                    details = {
                        'entry_count': entry_count, 
                        'feed_type': 'atom' if hasattr(parsed_feed, 'feed') and hasattr(parsed_feed.feed, 'xmlns') and ('atom' in parsed_feed.feed.xmlns) else 'rss', 
                        'difficulty_used': difficulty_level, 
                        'recommended_difficulty': final_difficulty
                    }
                    logger.info(f'Feed validated successfully at difficulty {difficulty_level}, recommended: {final_difficulty}')
                    return ValidationResult(
                        is_valid=True, 
                        message=f'Feed validated successfully. Found {entry_count} entries.', 
                        details=details, 
                        recommended_difficulty=final_difficulty
                    )
                
                logger.info(f'Trying next difficulty level after failure with level {difficulty_level}')
            
            except requests.RequestException as e:
                logger.warning(f'Request error with difficulty {difficulty_level}: {str(e)}')
                if difficulty_level < 3:
                    continue
                
                return ValidationResult(
                    is_valid=False, 
                    message=f'Network error accessing feed: {str(e)}', 
                    details={'exception': str(e)}, 
                    recommended_difficulty=3
                )
        
        # If we've tried all difficulty levels and still failed
        logger.error('All parsing methods failed at max difficulty')
        return ValidationResult(
            is_valid=False, 
            message=f'RSS feed validation failed: {error if "error" in locals() else "Unable to parse feed"}', 
            details={'error': error if "error" in locals() else "Unknown parsing error"}, 
            recommended_difficulty=3
        )
        
    except Exception as e:
        logger.error(f'Error validating feed: {str(e)}')
        return ValidationResult(
            is_valid=False, 
            message=f'Error validating feed: {str(e)}', 
            details={'exception': str(e)}
        )

@router.get('/feed-title', response_model=Dict)
async def check_feed_title_exists(title: str, organization_id: Optional[str]=None, db: Session=Depends(get_db)):
    """
    Check if a feed with the given title already exists for an organization.
    If organization_id is provided, check only for that organization.
    Returns { "exists": true/false }
    """
    query = db.query(Feed).filter(Feed.title == title)
    if organization_id:
        query = query.filter(Feed.organization_id == organization_id)
    db_feed = query.first()
    return {'exists': db_feed is not None}

@router.get('/feed-url', response_model=Dict)
async def check_feed_url_exists(url: str, db: Session=Depends(get_db)):
    """
    Check if a feed with the given URL already exists and is active.
    Returns { "exists": true/false }
    """
    db_feed = db.query(Feed).filter(Feed.url == url, Feed.is_active == True).first()
    return {'exists': db_feed is not None}