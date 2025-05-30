"""Standardized error handling for consistent API responses."""
import logging
from fastapi import HTTPException, status
from typing import Dict, Any, Optional
logger = logging.getLogger(__name__)

class ErrorDetail:
    """Constants for error details to ensure consistency."""
    INTERNAL_ERROR = 'Internal server error'
    NOT_FOUND = 'Resource not found'
    BAD_REQUEST = 'Invalid request'
    UNAUTHORIZED = 'Authentication required'
    FORBIDDEN = 'Not authorized'
    CONFLICT = 'Resource conflict'
    GONE = 'Resource no longer available'
    FEED_NOT_FOUND = 'Feed not found'
    ARTICLE_NOT_FOUND = 'Article not found'
    FEED_ALREADY_EXISTS = 'Feed already exists'
    FEED_FETCH_ERROR = 'Failed to fetch feed'
    FEED_PARSE_ERROR = 'Failed to parse feed'
    INVALID_CREDENTIALS = 'Invalid credentials'
    EXPIRED_TOKEN = 'Token has expired'
    INVALID_TOKEN = 'Invalid token'
    INACTIVE_USER = 'User is inactive'
pass
pass
pass

def create_http_exception(status_code: int, detail: str, headers: Optional[Dict[str, Any]]=None, log_message: Optional[str]=None, log_level: str='error') -> HTTPException:
    """Create a standardized HTTPException with optional logging.
    
    Args:
        status_code: HTTP status code
        detail: Error detail message for the client
        headers: Optional HTTP headers to include in the response
        log_message: Optional message to log (defaults to detail if not provided)
        log_level: Logging level to use ("debug", "info", "warning", "error", "critical")
        
    Returns:
        HTTPException: Configured exception ready to be raised
    """
    if log_message is not None or detail is not None:
        message = log_message if log_message is not None else detail
        if log_level == 'debug':
            logger.debug(message)
        elif log_level == 'info':
            logger.info(message)
        elif log_level == 'warning':
            logger.warning(message)
        elif log_level == 'critical':
            logger.critical(message)
        else:
            logger.error(message)
    return HTTPException(status_code=status_code, detail=detail, headers=headers)

def not_found_exception(detail: str=ErrorDetail.NOT_FOUND, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 404 Not Found exception."""
    return create_http_exception(status_code=status.HTTP_404_NOT_FOUND, detail=detail, log_message=log_message)

def bad_request_exception(detail: str=ErrorDetail.BAD_REQUEST, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 400 Bad Request exception."""
    return create_http_exception(status_code=status.HTTP_400_BAD_REQUEST, detail=detail, log_message=log_message)

def unauthorized_exception(detail: str=ErrorDetail.UNAUTHORIZED, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 401 Unauthorized exception."""
    return create_http_exception(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={'WWW-Authenticate': 'Bearer'}, log_message=log_message)

def forbidden_exception(detail: str=ErrorDetail.FORBIDDEN, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 403 Forbidden exception."""
    return create_http_exception(status_code=status.HTTP_403_FORBIDDEN, detail=detail, log_message=log_message)

def conflict_exception(detail: str=ErrorDetail.CONFLICT, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 409 Conflict exception."""
    return create_http_exception(status_code=status.HTTP_409_CONFLICT, detail=detail, log_message=log_message)

def gone_exception(detail: str=ErrorDetail.GONE, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 410 Gone exception."""
    return create_http_exception(status_code=status.HTTP_410_GONE, detail=detail, log_message=log_message)

def internal_error_exception(detail: str=ErrorDetail.INTERNAL_ERROR, log_message: Optional[str]=None) -> HTTPException:
    """Return a standardized 500 Internal Server Error exception."""
    return create_http_exception(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail, log_message=log_message, log_level='critical')