from typing import Dict, Any
from FreshScoop.models import Article
from FreshScoop.utils import logger

class TopicService:
    async def get_topic_trending_clusters(self, topic_id: int, days: int = 7, limit: int = 5) -> Dict[str, Any]:
        # ... existing method implementation ...

    async def get_topic_leaning_stats(self, topic_id: int) -> Dict[str, Any]:
        """Get the political leaning statistics for articles in a topic"""
        try:
            async with self.db_session() as db:
                # Get articles for this topic
                topic_articles = (
                    db.query(Article)
                    .join(Article.topics)
                    .filter(Article.topics.c.topic_id == topic_id)
                    .all()
                )

                # Count articles by leaning and source
                leaning_counts = {"left": 0, "mid left": 0, "center": 0, "mid right": 0, "right": 0, "unknown": 0}
                source_leaning_counts = {}  # Format: {organization_name: {leaning: count}}

                # Track total articles with leaning info for percentage calculation
                total_articles_with_leaning = 0

                for article in topic_articles:
                    # Get article leaning
                    leaning = article.flant5_bias or "unknown"
                    leaning_counts[leaning] = leaning_counts.get(leaning, 0) + 1
                    
                    if leaning != "unknown":
                        total_articles_with_leaning += 1

                    # Get organization name
                    org_name = "Unknown"
                    if article.feed and article.feed.organization:
                        org_name = article.feed.organization.name

                    # Initialize nested dict if needed
                    if org_name not in source_leaning_counts:
                        source_leaning_counts[org_name] = {}
                    
                    # Count this leaning for this organization
                    if leaning not in source_leaning_counts[org_name]:
                        source_leaning_counts[org_name][leaning] = 0
                    source_leaning_counts[org_name][leaning] += 1

                # Calculate percentages (avoiding division by zero)
                leaning_percentages = {}
                if total_articles_with_leaning > 0:
                    for leaning, count in leaning_counts.items():
                        if leaning != "unknown":
                            leaning_percentages[leaning] = round((count / total_articles_with_leaning) * 100)

                return {
                    "leaning_counts": leaning_counts,
                    "leaning_percentages": leaning_percentages,
                    "source_leaning_counts": source_leaning_counts,
                    "total_articles": len(topic_articles),
                    "articles_with_leaning": total_articles_with_leaning
                }
        except Exception as e:
            logger.error(f"Error getting topic leaning stats: {e}")
            return {
                "leaning_counts": {},
                "leaning_percentages": {},
                "source_leaning_counts": {},
                "total_articles": 0,
                "articles_with_leaning": 0
            } 