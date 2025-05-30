from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from typing import Optional, List, Dict, Any
from datetime import datetime
import json

class OrganizationBase(BaseModel):
    name: str
    description: Optional[str] = None
    website: Optional[str] = None
    region: Optional[str] = None
    logo_type: Optional[str] = None
    model_config = ConfigDict(arbitrary_types_allowed=True)

class OrganizationCreate(OrganizationBase):
    __module__ = __name__

class Organization(OrganizationBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class FeedBase(BaseModel):
    title: str
    url: str
    description: Optional[str] = None
    icon_url: Optional[str] = None
    category: Optional[str] = None
    organization_id: Optional[int] = None

class FeedCreate(FeedBase):
    pass

class FeedUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    icon_url: Optional[str] = None
    is_active: Optional[bool] = None
    category: Optional[str] = None
    organization_id: Optional[int] = None
    scraping_difficulty: Optional[int] = None

class FeedCreateWithOrg(BaseModel):
    title: str
    url: str
    description: Optional[str] = None
    icon_url: Optional[str] = None
    category: Optional[str] = None
    organization_type: str = Field(..., description="Either 'existing' or 'new'")
    organization_id: Optional[int] = None
    organization_name: Optional[str] = None

class Feed(FeedBase):
    id: int
    last_fetched: Optional[datetime] = None
    created_at: datetime
    is_active: bool
    meta_data: Dict[str, Any] = {}
    organization: Optional[Organization] = None
    scraping_difficulty: int = 1
    model_config = ConfigDict(from_attributes=True)

class FeedWithOrganization(Feed):
    """Feed model that includes the full organization details"""
    organization: Optional[Organization] = None
    model_config = ConfigDict(from_attributes=True)