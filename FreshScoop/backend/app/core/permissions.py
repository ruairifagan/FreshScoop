"""Permission handling for API endpoints."""
import logging
from fastapi import Depends, Request
from sqlalchemy.orm import Session
from typing import Callable, Optional, Any
from ..database.base import get_db
from ..database.models import User
from ..services.auth import get_current_user
from .errors import forbidden_exception, unauthorized_exception, ErrorDetail
logger = logging.getLogger(__name__)

class PermissionDependency:
    """Base class for permission dependencies."""

    def __init__(self, db_dependency: Callable=get_db):
        """Initialize with database dependency."""
        self.db_dependency = db_dependency

    async def __call__(self, request: Request, db: Session=Depends(get_db)) -> Any:
        """
        Check permissions and return appropriate value or raise exception.
        
        Args:
            request: FastAPI request object
            db: Database session
            
        Returns:
            Any: Return value depends on the specific permission check
            
        Raises:
            HTTPException: If permission check fails
        """
        raise NotImplementedError('Subclasses must implement __call__')

class IsAuthenticated(PermissionDependency):
    """Permission dependency that requires authenticated user."""

    async def __call__(self, request: Request, db: Session=Depends(get_db), current_user: User=Depends(get_current_user)) -> User:
        """
        Check if user is authenticated.
        
        Args:
            request: FastAPI request object
            db: Database session
            current_user: Current authenticated user
            
        Returns:
            User: The authenticated user object
            
        Raises:
            HTTPException: If user is not authenticated or inactive
        """
        if not current_user:
            logger.warning(f'Authentication required for {request.url.path}')
            raise unauthorized_exception(detail=ErrorDetail.UNAUTHORIZED, log_message=f'Authentication required for {request.url.path}')
        if not current_user.is_active:
            logger.warning(f'Inactive user {current_user.email} attempted to access {request.url.path}')
            raise unauthorized_exception(detail=ErrorDetail.INACTIVE_USER, log_message=f'Inactive user {current_user.email} attempted to access {request.url.path}')
        logger.debug(f'User {current_user.email} authenticated for {request.url.path}')
        return current_user

class IsAdmin(PermissionDependency):
    """Permission dependency that requires admin user."""

    async def __call__(self, request: Request, db: Session=Depends(get_db), current_user: User=Depends(get_current_user)) -> User:
        """
        Check if user is authenticated and has admin privileges.
        
        Args:
            request: FastAPI request object
            db: Database session
            current_user: Current authenticated user
            
        Returns:
            User: The authenticated admin user object
            
        Raises:
            HTTPException: If user is not authenticated, inactive, or not an admin
        """
        if not current_user:
            logger.warning(f'Authentication required for admin access to {request.url.path}')
            raise unauthorized_exception(detail=ErrorDetail.UNAUTHORIZED, log_message=f'Authentication required for admin access to {request.url.path}')
        if not current_user.is_active:
            logger.warning(f'Inactive user {current_user.email} attempted admin access to {request.url.path}')
            raise unauthorized_exception(detail=ErrorDetail.INACTIVE_USER, log_message=f'Inactive user {current_user.email} attempted admin access to {request.url.path}')
        if not current_user.is_admin:
            logger.warning(f'Non-admin user {current_user.email} attempted admin access to {request.url.path}')
            raise forbidden_exception(detail=ErrorDetail.FORBIDDEN, log_message=f'Non-admin user {current_user.email} attempted admin access to {request.url.path}')
        logger.debug(f'Admin user {current_user.email} authenticated for {request.url.path}')
        return current_user
is_authenticated = IsAuthenticated()
is_admin = IsAdmin()