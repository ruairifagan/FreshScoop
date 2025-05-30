"""Feed scheduler singleton instance."""
from .scheduler_core import FeedScheduler
feed_scheduler = FeedScheduler()

async def init_feed_scheduler():
    """Initialize the feed scheduler singleton if needed.
    Returns the singleton instance."""
    return feed_scheduler