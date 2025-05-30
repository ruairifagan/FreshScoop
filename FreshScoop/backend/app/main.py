from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
import logging
import importlib
from typing import List, Optional
import asyncio
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
import os
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
import uvicorn
import time
import spacy
import newspaper
import json
import feedparser
from .api import api_router
from .api.auth import router as auth_router
from .core.config import settings
from .services.feed import FeedService
from .services.feed.scheduler import FeedScheduler, feed_scheduler
from .services.topic_modeling import topic_modeling_service
from .services.trending_topics import trending_topics_service
from .database.models import Feed, Article
from .database.base import get_db
from .database.init_db import create_db_and_tables
from .services.feed.service import feed_service, init_feed_service
from .core.logging_config import setup_logging
from .cli import register_commands

setup_logging()
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for the FastAPI application.
    """
    create_db_and_tables()
    try:
        await feed_service.initialize()
        await topic_modeling_service.initialize()
        await trending_topics_service.initialize()
        if settings.ENABLE_SCHEDULED_TASKS:
            feed_scheduler.start()
    except Exception as e:
        logger.error(f'Startup error: {str(e)}')
        raise
    yield
    logger.info('Shutting down...')
    if settings.ENABLE_SCHEDULED_TASKS:
        feed_scheduler.stop()
    trending_topics_service.stop()
app = FastAPI(title='FreshScoop API', description='API for managing news feeds and articles', version='1.0.0', lifespan=lifespan, docs_url='/api/docs', redoc_url='/api/redoc', openapi_url='/api/openapi.json')
origins = ['*']
logger.info(f'Configuring CORS with origins: {origins}')
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
app.include_router(api_router, prefix='/api')
app.include_router(auth_router, prefix='/api/auth', tags=['auth'])

@app.on_event('startup')
async def startup_checks():
    try:
        spacy.load('en_core_web_sm')
        next(get_db())
        if settings.ENABLE_SCHEDULED_TASKS:
            if not feed_scheduler.scheduler:
                feed_scheduler.start()
    except Exception as e:
        logger.error(f'Startup check failed: {e}')
        raise
static_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static')
os.makedirs(static_dir, exist_ok=True)
app.mount('/static', StaticFiles(directory=static_dir), name='static')

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled exceptions"""
    logger.error(f'Unhandled exception: {exc}', exc_info=True)
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={'detail': 'Internal server error'})

@app.get('/')
async def root():
    """Health check endpoint"""
    return {'status': 'ok', 'message': 'FreshScoop API is running'}

@app.get('/health')
async def health_check():
    """Docker health check endpoint"""
    try:
        db = next(get_db())
        db_status = 'ok'
    except Exception:
        db_status = 'error'
    return {'status': 'ok' if db_status == 'ok' else 'degraded', 'timestamp': datetime.utcnow().isoformat(), 'api_version': settings.VERSION, 'services': {'database': db_status, 'auth': 'ok'}}

@app.get('/scheduler-status')
async def scheduler_status():
    """Check the status of the feed scheduler"""
    scheduler_running = feed_scheduler.scheduler and feed_scheduler.scheduler.running
    next_run_time = (datetime.utcnow() - timedelta(minutes=settings.FEED_FETCH_INTERVAL_MINUTES or 30)).isoformat()
    interval_minutes = settings.FEED_FETCH_INTERVAL_MINUTES or 30
    db_stats = {}
    try:
        db = next(get_db())
        article_count = db.query(Article).count()
        feed_count = db.query(Feed).count()
        db_stats = {'article_count': article_count, 'feed_count': feed_count}
    except Exception as e:
        db_stats['error'] = str(e)
    return {'scheduler_running': scheduler_running, 'next_scheduled_run': next_run_time, 'feed_fetch_interval_minutes': interval_minutes, 'database_stats': db_stats}

@app.post('/run-feed-fetch')
async def run_feed_fetch(background_tasks: BackgroundTasks):
    """Manually trigger feed fetching (for testing)"""
    try:
        background_tasks.add_task(feed_scheduler.fetch_all_feeds)
        return {'status': 'success', 'message': 'Feed fetch task started in the background.'}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Error triggering feed fetch: {str(e)}')

@app.get('/test-feed-fetch', status_code=202)
async def test_feed_fetch():
    """
    Manually trigger feed fetching for testing purposes.
    """
    if not feed_scheduler.scheduler or not feed_scheduler.scheduler.running:
        return {'status': 'error', 'message': 'Scheduler is not running'}
    asyncio.create_task(run_feed_fetch())
    return {'status': 'success', 'message': 'Feed fetch task triggered.'}

async def run_feed_fetch():
    """Run the feed fetch task asynchronously"""
    try:
        feed_scheduler.fetch_all_feeds()
    except Exception as e:
        logger.error(f'Error in manual feed fetch: {e}')
if __name__ == '__main__':
    uvicorn.run('app.main:app', host=settings.SERVER_HOST, port=settings.SERVER_PORT, reload=settings.DEBUG)