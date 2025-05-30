from pydantic import BaseModel, HttpUrl, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import datetime
from .topic import TopicResponse

class ArticleBase(BaseModel):
    """Base article schema"""
    title: str
    url: HttpUrl
    author: Optional[str] = None
    description: Optional[str] = None
    published_at: Optional[datetime] = None
    image_url: Optional[str] = None

class ArticleCreate(ArticleBase):
    """Schema for creating articles"""
    feed_id: int

class ArticleResponse(ArticleBase):
    """Schema for returning article"""
    id: int
    feed_id: int
    content: Optional[str] = None
    summary: Optional[str] = None
    created_at: datetime
    topics: Optional[List[TopicResponse]] = None
    newspaper3k_summary: Optional[str] = None
    flant5_summary: Optional[str] = None
    flant5_sentiment: Optional[str] = None
    flant5_bias: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)

class ArticleList(BaseModel):
    """Schema for paginated article list"""
    items: List[ArticleResponse]
    total: int
    page: int
    pages: int
    model_config = ConfigDict(from_attributes=True)