"""
Trending Topic Summarization Service

Provides on-demand summarization for trending topics using newspaper3k and flant5.
"""
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
import nltk
from nltk.tokenize import sent_tokenize

from ...database.models import TrendingTopic, Article
from ...services.article.text_analysis import summarize_article, analyze_sentiment, detect_bias

# Configure logging
logger = logging.getLogger(__name__)

# Make sure NLTK resources are downloaded
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

def generate_newspaper_summary(articles: List[Article], max_sentences: int = 7) -> str:
    """
    Generate a summary of trending topic articles using newspaper3k-style extractive summarization
    
    Args:
        articles: List of Article objects from the trending topic
        max_sentences: Maximum number of sentences to include in summary
        
    Returns:
        Summary text
    """
    if not articles:
        return "No articles available for summarization."
    
    # Group articles by organization
    org_content = {}
    for article in articles:
        if not article.content:
            continue
            
        org_name = "Unknown"
        if article.feed and article.feed.organization:
            org_name = article.feed.organization.name
            
        if org_name not in org_content:
            org_content[org_name] = []
            
        org_content[org_name].append(article.content)
    
    # Create a summary paragraph for each organization
    summary_parts = []
    for org_name, contents in org_content.items():
        # Combine all content for this organization
        combined_content = " ".join(contents)
        
        # Extract sentences
        try:
            sentences = sent_tokenize(combined_content)
            
            # Take only the first few sentences for each organization
            org_sentences = sentences[:min(max_sentences, len(sentences))]
            if org_sentences:
                org_summary = f"{org_name}: " + " ".join(org_sentences)
                summary_parts.append(org_summary)
        except Exception as e:
            logger.error(f"Error extracting sentences for {org_name}: {e}")
    
    # Combine all organization summaries
    if summary_parts:
        return "\n\n".join(summary_parts)
    else:
        return "Could not generate summary from available articles."

def generate_flant5_summary_with_leaning_analysis(articles: List[Article]) -> Dict[str, str]:
    """
    Generate a comprehensive analysis of trending topic articles using flant5
    
    Args:
        articles: List of Article objects from the trending topic
        
    Returns:
        Dictionary with summary, sentiment, and bias analysis
    """
    if not articles:
        return {
            "summary": "No articles available for analysis.",
            "sentiment": "neutral",
            "bias": "center"
        }
    
    # Group articles by organization and political leaning
    org_content = {}
    left_content = []
    center_content = []
    right_content = []
    
    for article in articles:
        if not article.content:
            continue
            
        # Get organization name
        org_name = "Unknown"
        if article.feed and article.feed.organization:
            org_name = article.feed.organization.name
            
        # Add to organization-based content
        if org_name not in org_content:
            org_content[org_name] = []
        org_content[org_name].append(article.content[:500])  # Take first 500 chars to limit input size
        
        # Add to political leaning groups
        if article.flant5_bias:
            if article.flant5_bias in ["left", "mid left"]:
                left_content.append(article.content[:500])
            elif article.flant5_bias in ["right", "mid right"]:
                right_content.append(article.content[:500])
            else:
                center_content.append(article.content[:500])
    
    # Create prompt for combined summary
    combined_text = ""
    for org_name, contents in org_content.items():
        combined_text += f"\n\n{org_name}: " + " ".join(contents[:3])  # Limit to 3 articles per org
    
    # Truncate if too long
    if len(combined_text) > 4000:
        combined_text = combined_text[:4000]
    
    # Generate the bullet-point summary using flant5
    bullet_summary = summarize_article(combined_text)
    
    # Create leaning analysis sections
    leaning_analysis = ""
    
    # Analysis from left-leaning sources
    if left_content:
        left_text = " ".join(left_content[:3])  # Limit to 3 articles
        left_summary = summarize_article(f"Summarize left-leaning perspective: {left_text}")
        leaning_analysis += f"\n\nLeft-leaning coverage: {left_summary}"
    
    # Analysis from center sources
    if center_content:
        center_text = " ".join(center_content[:3])  # Limit to 3 articles
        center_summary = summarize_article(f"Summarize centrist perspective: {center_text}")
        leaning_analysis += f"\n\nCentrist coverage: {center_summary}"
    
    # Analysis from right-leaning sources
    if right_content:
        right_text = " ".join(right_content[:3])  # Limit to 3 articles
        right_summary = summarize_article(f"Summarize right-leaning perspective: {right_text}")
        leaning_analysis += f"\n\nRight-leaning coverage: {right_summary}"
    
    # Generate overall sentiment and bias
    sentiment = analyze_sentiment(combined_text)
    bias = detect_bias(combined_text)
    
    # Combine everything
    full_summary = bullet_summary
    if leaning_analysis:
        full_summary += "\n\nPOLITICAL COVERAGE ANALYSIS:" + leaning_analysis
    
    return {
        "summary": full_summary,
        "sentiment": sentiment,
        "bias": bias
    }

async def summarize_trending_topic(topic_id: int, db: Session) -> Dict[str, Any]:
    """
    Generate summaries and analysis for a trending topic
    
    Args:
        topic_id: ID of the trending topic
        db: Database session
        
    Returns:
        Dictionary with summary information
    """
    try:
        # Get the trending topic
        topic = db.query(TrendingTopic).filter(TrendingTopic.id == topic_id).first()
        if not topic:
            logger.error(f"Trending topic with ID {topic_id} not found")
            return {"error": "Topic not found"}
        
        # Get articles for this topic
        articles = topic.articles
        if not articles:
            logger.warning(f"No articles found for trending topic {topic_id}")
            return {"error": "No articles found for this topic"}
        
        # Generate newspaper3k summary
        newspaper_summary = generate_newspaper_summary(articles)
        
        # Generate flant5 summary and analysis
        flant5_result = generate_flant5_summary_with_leaning_analysis(articles)
        
        # Update the topic with the new summaries
        topic.newspaper3k_summary = newspaper_summary
        topic.flant5_summary = flant5_result["summary"]
        topic.flant5_sentiment = flant5_result["sentiment"]
        topic.flant5_bias = flant5_result["bias"]
        
        # Commit the changes
        db.commit()
        
        return {
            "id": topic.id,
            "name": topic.name,
            "newspaper3k_summary": newspaper_summary,
            "flant5_summary": flant5_result["summary"],
            "flant5_sentiment": flant5_result["sentiment"],
            "flant5_bias": flant5_result["bias"]
        }
    except Exception as e:
        logger.error(f"Error summarizing trending topic {topic_id}: {e}")
        db.rollback()
        return {"error": str(e)} 