from pydantic import BaseModel, ConfigDict
from typing import List, Optional, Dict, Any, Union
from datetime import datetime

class TopicBase(BaseModel):
    """Base topic schema"""
    name: str
    description: Optional[str] = None
    category: Optional[str] = None

class TopicCreate(TopicBase):
    """Schema for creating a topic"""

class TopicUpdate(TopicBase):
    """Schema for updating a topic"""
    name: Optional[str] = None

class TopicResponse(TopicBase):
    """Schema for returning a topic"""
    id: int
    model_config = ConfigDict(from_attributes=True)

class TopicList(BaseModel):
    """List of topics with pagination"""
    items: List[TopicResponse]
    total: int
    page: int
    pages: int

class TopicTrendingResponse(TopicList):
    """List of trending topics with articles"""
    trending_topic_articles: Optional[Dict[str, List[Any]]] = None
    model_config = ConfigDict(from_attributes=True, arbitrary_types_allowed=True)

class TopicSummary(BaseModel):
    """Schema for topic summary with article count"""
    topics: List[Dict[str, Any]]
    total: int

class ArticlesByTopic(BaseModel):
    """Schema for returning articles by topic"""
    topic: TopicResponse
    articles: List[Dict[str, Any]]
    total: int
    page: int
    pages: int