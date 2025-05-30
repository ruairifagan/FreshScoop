from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import os
from ...database.config import get_db
from ...database.models import User
from ...services.auth import get_admin_user, create_admin_user
from ...schemas.auth import UserCreate, User as UserSchema
router = APIRouter()

@router.get('/test')
async def admin_test(current_user: User=Depends(get_admin_user)):
    """Test endpoint that requires admin access"""
    return {'message': 'You have admin access', 'user_id': current_user.id, 'email': current_user.email}

@router.get('/admin-check')
async def check_admin_status(current_user: User=Depends(get_admin_user)):
    """Check if user has admin privileges"""
    return {'is_admin': True, 'user_id': current_user.id, 'email': current_user.email}

@router.post('/create-admin', response_model=UserSchema)
async def create_admin(user: UserCreate, db: Session=Depends(get_db)):
    """
    Create an admin user.
    """
    return create_admin_user(db, user)