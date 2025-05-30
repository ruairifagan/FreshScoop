from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ...database.config import get_db
from ...schemas.auth import User
from ...services.auth import get_current_user
router = APIRouter()

@router.get('/me', response_model=User)
async def read_user_me(current_user: User=Depends(get_current_user)):
    """Get current user information"""
    return current_user