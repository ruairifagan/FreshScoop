"""Feed prioritization utilities for the scheduler."""
from ....database.models import Feed

def calculate_feed_priority(feed, feed_success_rates):
    """
    Calculate priority for a feed based on historical success rate.
    Lower number = higher priority
    
    Args:
        feed: Feed model instance
        feed_success_rates: Dictionary tracking success rates
        
    Returns:
        int: Priority value (0-100, lower is higher priority)
    """
    priority = feed.priority_tier + 10 if feed.priority_tier is not None else 50
    if feed.fetch_count and feed.fetch_count > 0:
        success_rate = feed.success_count / feed.fetch_count
        priority = int(100 - (success_rate * 100))
    else:
        success_rate = feed_success_rates.get(feed.id, {}).get('rate', 0.5)
        priority = int(100 - (success_rate * 100))
    
    if feed.scraping_difficulty and feed.scraping_difficulty > 1:
        priority = priority + (feed.scraping_difficulty * 10)
    
    if feed.error_count and feed.error_count > 0:
        priority = priority + min(30, feed.error_count * 5)
    
    return max(0, min(100, priority))

def update_feed_success_rate(feed_success_rates, feed_id, success, added_articles):
    """
    Update success rate tracking for a feed based on the latest scrape results
    
    Args:
        feed_success_rates: Dictionary to store success rates
        feed_id: ID of the feed
        success: Whether the feed processing completed successfully
        added_articles: Number of articles added in this run
    """
    if feed_id not in feed_success_rates:
        feed_success_rates[feed_id] = {'attempts': 0, 'successes': 0, 'articles_added': 0, 'rate': 0.5}
    
    feed_success_rates[feed_id]['attempts'] += 1
    if success:
        feed_success_rates[feed_id]['successes'] += 1
    feed_success_rates[feed_id]['articles_added'] += added_articles
    
    attempts = feed_success_rates[feed_id]['attempts']
    successes = feed_success_rates[feed_id]['successes']
    feed_success_rates[feed_id]['rate'] = successes / attempts if attempts > 0 else 0.5