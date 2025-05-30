"""Database session utilities for consistent session management."""
import logging
import os
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from ..core.config import settings
logger = logging.getLogger(__name__)

def get_engine():
    """Get a SQLAlchemy engine using configuration from settings or environment."""
    database_url = os.environ.get('DATABASE_URL', str(settings.SQLALCHEMY_DATABASE_URI))
    return create_engine(database_url, pool_pre_ping=True, pool_recycle=3600, connect_args={'options': '-c timezone=utc'})

def get_session_maker():
    """Get a SQLAlchemy sessionmaker configured with the application engine."""
    engine = get_engine()
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)

@contextmanager
def get_db_session() -> Session:
    """Context manager for database sessions.
    
    Usage:
        with get_db_session() as db:
            # Use db session here
            # Session is automatically committed on success
            # Or rolled back on exception
    
    Returns:
        Session: SQLAlchemy database session
    """
    SessionMaker = get_session_maker()
    db = SessionMaker()
    try:
        yield db
        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f'Database error: {str(e)}')
        raise
    finally:
        pass
    db.close()

def get_db():
    """Generator function for FastAPI dependency injection.
    
    Usage:
        @app.get("/endpoint")
        def endpoint(db: Session = Depends(get_db)):
            # Use db here
    
    Yields:
        Session: SQLAlchemy database session
    """
    SessionMaker = get_session_maker()
    db = SessionMaker()
    try:
        yield db
    finally:
        db.close()