from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Table, Float, JSON, LargeBinary
from sqlalchemy.orm import relationship, backref
from sqlalchemy.sql import func
from datetime import datetime
from typing import List, Optional
from sqlalchemy.ext.declarative import declarative_base
Base = declarative_base()
user_articles = Table('user_articles', Base.metadata, Column('user_id', ForeignKey('users.id'), primary_key=True), Column('article_id', ForeignKey('articles.id'), primary_key=True), Column('read', Boolean, default=False), Column('liked', Boolean, default=False), Column('read_at', DateTime, nullable=True))
user_feeds = Table('user_feeds', Base.metadata, Column('user_id', ForeignKey('users.id'), primary_key=True), Column('feed_id', ForeignKey('feeds.id'), primary_key=True), extend_existing=True)
article_topics = Table('article_topics', Base.metadata, Column('article_id', ForeignKey('articles.id'), primary_key=True), Column('topic_id', ForeignKey('topics.id'), primary_key=True), extend_existing=True)
trending_topic_articles = Table('trending_topic_articles', Base.metadata, Column('trending_topic_id', Integer, ForeignKey('trending_topics.id', ondelete='CASCADE')), Column('article_id', Integer, ForeignKey('articles.id', ondelete='CASCADE')))

class User(Base):
    """User model for authentication and personalization"""
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    feeds = relationship('Feed', secondary=user_feeds, back_populates='users')
    articles = relationship('Article', secondary=user_articles)
    preferences = Column(JSON, default={})

class Organization(Base):
    """Organization that owns/publishes feeds"""
    __tablename__ = 'organizations'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)
    website = Column(String, nullable=True)
    region = Column(String, nullable=True, index=True)
    logo_data = Column(LargeBinary, nullable=True)
    logo_type = Column(String, nullable=True)
    created_at = Column(DateTime, default=func.now())
    feeds = relationship('Feed', back_populates='organization')

class Feed(Base):
    """RSS Feed source"""
    __tablename__ = 'feeds'
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    url = Column(String, unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    icon_url = Column(String, nullable=True)
    last_fetched = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    is_active = Column(Boolean, default=True)
    organization_id = Column(Integer, ForeignKey('organizations.id'), nullable=True)
    scraping_difficulty = Column(Integer, default=1, nullable=False)
    error_count = Column(Integer, default=0)
    last_error = Column(String, nullable=True)
    fetch_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    last_success_at = Column(DateTime, nullable=True)
    articles_added = Column(Integer, default=0)
    priority_tier = Column(Integer, default=5)
    articles = relationship('Article', back_populates='feed')
    users = relationship('User', secondary='user_feeds', back_populates='feeds')
    organization = relationship('Organization', back_populates='feeds')
    category = Column(String, nullable=True)
    meta_data = Column(JSON, default={})

class Topic(Base):
    """Topic for categorizing articles"""
    __tablename__ = 'topics'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String, nullable=True, index=True)
    articles = relationship('Article', secondary=article_topics, back_populates='topics')

class Article(Base):
    """News article from RSS feed"""
    __tablename__ = 'articles'
    id = Column(Integer, primary_key=True, index=True)
    feed_id = Column(Integer, ForeignKey('feeds.id'), nullable=False)
    title = Column(String, nullable=False)
    url = Column(String, unique=True, index=True, nullable=False)
    author = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    newspaper3k_summary = Column(Text, nullable=True)
    flant5_summary = Column(Text, nullable=True)
    flant5_sentiment = Column(String, nullable=True)
    flant5_bias = Column(String, nullable=True)
    feed = relationship('Feed', back_populates='articles')
    topics = relationship('Topic', secondary=article_topics, back_populates='articles')
    meta_data = Column(JSON, default={})
    image_url = Column(String, nullable=True)
    categories = Column(String, nullable=True)
    keywords = Column(String, nullable=True)
    sentiment = Column(Float, nullable=True)
    topic_data = Column(JSON, default={})
    trending_topics = relationship('TrendingTopic', secondary=trending_topic_articles, back_populates='articles')

class TrendingTopic(Base):
    __tablename__ = 'trending_topics'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    keywords = Column(JSON, nullable=True)
    score = Column(Float, nullable=False, default=0.0)
    topic_type = Column(String, nullable=False, default='global')
    parent_topic_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    newspaper3k_summary = Column(Text, nullable=True)
    flant5_summary = Column(Text, nullable=True)
    flant5_sentiment = Column(String, nullable=True)
    flant5_bias = Column(String, nullable=True)
    articles = relationship('Article', secondary=trending_topic_articles, back_populates='trending_topics')