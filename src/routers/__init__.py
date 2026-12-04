from .auth import router as auth_router
from .comments import router as comments_router
from .events import router as events_router
from .posts import router as posts_router

__all__ = ["posts_router", "comments_router", "auth_router", "events_router"]
