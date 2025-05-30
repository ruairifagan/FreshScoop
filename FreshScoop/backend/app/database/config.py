"""
Database configuration for FreshScoop application.

This module establishes the database connection and session management.
A PostgreSQL database is required for this application.
"""
import logging
import time
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
logger = logging.getLogger(__name__)
SQLALCHEMY_DATABASE_URL = 'postgresql://postgres:postgres@localhost:5432/newsaggregator'
logger.info('Connecting to database: postgresql://postgres:***@localhost:5432/newsaggregator')
engine = create_engine(SQLALCHEMY_DATABASE_URL, pool_pre_ping=True, pool_recycle=3600, connect_args={'connect_timeout': 10})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    """
    Dependency function to provide a database session to routes.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()