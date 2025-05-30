from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.orm import Session
import logging
from ..database.config import get_db
from ..schemas.auth import Token, UserCreate, User, UserLogin
from ..services.auth import authenticate_user, create_access_token, create_user, get_current_user, ACCESS_TOKEN_EXPIRE_MINUTES, create_admin_user
router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='/api/auth/login')
logger = logging.getLogger(__name__)

@router.post('/register', response_model=User)
def register(user: UserCreate, db: Session=Depends(get_db)):
    """Register a new user"""
    db_user = create_user(db=db, user=user)
    return db_user

@router.post('/login', response_model=Token)
def login(user_login: UserLogin, db: Session=Depends(get_db)):
    """Login a user"""
    user = authenticate_user(db, user_login.email, user_login.password)
    if not user:
        logger.warning(f'Failed login attempt for email: {user_login.email}')
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Incorrect email or password', headers={'WWW-Authenticate': 'Bearer'})
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={'sub': user.email}, expires_delta=access_token_expires)
    logger.info(f'Successful login for user: {user.email}')
    return {'access_token': access_token, 'token_type': 'bearer'}

@router.get('/me', response_model=User)
async def read_users_me(current_user: User=Depends(get_current_user)):
    """Get the current authenticated user"""
    return current_user

@router.post('/logout')
async def logout():
    """Logout a user"""
    return {'message': 'Successfully logged out'}

@router.post('/refresh', response_model=Token)
async def refresh_token(current_user: User=Depends(get_current_user)):
    """Refresh the access token"""
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(data={'sub': current_user.email}, expires_delta=access_token_expires)
    return {'access_token': access_token, 'token_type': 'bearer'}

@router.post('/init-admin', status_code=status.HTTP_201_CREATED, response_model=User)
async def init_admin(db: Session=Depends(get_db)):
    """
    Initialize a default admin user. This should only be used for development.
    """
    admin_data = UserCreate(email='admin@example.com', name='Administrator', password='admin123')
    try:
        admin_user = create_admin_user(db, admin_data)
        return admin_user
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Failed to create admin user: {str(e)}')

@router.get('/healthcheck')
async def auth_healthcheck():
    """Check if auth service is running"""
    return {'status': 'ok', 'service': 'auth'}