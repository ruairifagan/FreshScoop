from typing import List, Optional
import os
from pathlib import Path
from pydantic import PostgresDsn, field_validator
from pydantic_settings import BaseSettings

BASE_DIR = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))).absolute()

class Settings(BaseSettings):
    # API settings
    PROJECT_NAME: str = 'News Aggregator'
    VERSION: str = '1.0.0'
    API_V1_STR: str = '/api/v1'
    SERVER_HOST: str = '0.0.0.0'
    SERVER_PORT: int = 8090
    BACKEND_CORS_ORIGINS: List[str] = ['http://localhost:3000']
    
    # Database settings
    POSTGRES_SERVER: str = 'localhost'
    POSTGRES_USER: str = 'postgres'
    POSTGRES_PASSWORD: str = 'postgres'
    POSTGRES_DB: str = 'newsaggregator'
    POSTGRES_PORT: int = 5432
    DATABASE_URL: str = 'postgresql://postgres:postgres@localhost:5432/newsaggregator'
    SQLALCHEMY_DATABASE_URI: Optional[PostgresDsn] = None

    # Security settings
    SECRET_KEY: str = 'your-secret-key-here'
    ALGORITHM: str = 'HS256'
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # News API settings
    NEWS_API_KEY: str = 'your-news-api-key'
    NEWS_API_BASE_URL: str = 'https://newsapi.org/v2'
    
    # Feed processing settings
    MAX_FEED_ITEMS: int = 100
    FEED_UPDATE_INTERVAL: int = 3600
    FEED_FETCH_INTERVAL_MINUTES: int = 30
    ENABLE_TOPIC_MODELING: bool = True
    TOPIC_PROCESSING_INTERVAL_HOURS: int = 24
    ENABLE_SCHEDULED_TASKS: bool = True
    
    # Debug settings
    DEBUG: bool = True
    
    # Pydantic settings
    model_config = {
        'case_sensitive': True, 
        'env_file': '.env', 
        'extra': 'ignore', 
        'env_prefix': '', 
        'validate_assignment': True
    }

    @field_validator('SQLALCHEMY_DATABASE_URI', mode='before')
    @classmethod
    def assemble_db_connection(cls, v: Optional[str], info) -> any:
        if isinstance(v, str):
            return v
        return PostgresDsn.build(
            scheme='postgresql',
            username='postgres',
            password='postgres',
            host='localhost',
            port=5432,
            path='newsaggregator'
        )

settings = Settings()