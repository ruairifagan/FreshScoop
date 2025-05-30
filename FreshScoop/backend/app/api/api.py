from fastapi import APIRouter
from .endpoints import articles, feeds, topics, user, users, admin, organizations, validation

api_router = APIRouter()

# Include all API endpoint routers
api_router.include_router(articles.router, prefix="/articles", tags=["articles"])
api_router.include_router(feeds.router, prefix="/feeds", tags=["feeds"])
# Register search_router first to ensure its routes take precedence
api_router.include_router(topics.search_router, prefix="/topics", tags=["topics"])
api_router.include_router(topics.router, prefix="/topics", tags=["topics"])
api_router.include_router(user.router, prefix="/user", tags=["user"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(validation.router, prefix="/validation", tags=["validation"]) 