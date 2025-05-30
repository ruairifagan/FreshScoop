"""
Database initialization functions
"""
import logging
from sqlalchemy.exc import SQLAlchemyError
from .models import Base
from .config import engine
logger = logging.getLogger(__name__)

def create_db_and_tables():
    """Create database tables from SQLAlchemy models"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info('Database tables created successfully')
    except Exception as e:
        logger.error(f'Error creating database tables: {e}')