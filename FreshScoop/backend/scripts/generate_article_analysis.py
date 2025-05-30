#!/usr/bin/env python3
"""
Script to generate article summaries and analysis for all existing articles in the database.
This script will:
1. Generate newspaper3k summaries
2. Generate FLAN-T5 analysis (summary, sentiment, bias)
3. Save all results to the respective fields in the Article model

NOTE: Articles that cannot be fully analyzed will be DELETED from the database,
as incomplete article analysis makes them unsuitable for research comparisons.
"""
import sys
import os
import logging
import asyncio
import argparse
import json
import traceback
from datetime import datetime
from tqdm import tqdm
import time
import newspaper
from newspaper import Article as NewsArticle
from newspaper.article import ArticleException
import nltk
from nltk.tokenize import sent_tokenize

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Add parent directory to path
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)

from app.core.config import settings
from app.database.models import Article
from sqlalchemy import create_engine, desc
from sqlalchemy.orm import sessionmaker
from app.services.feed.anti_scraping import create_newspaper_config
from app.services.article.text_analysis import analyze_full_article

# Batch processing settings
BATCH_SIZE = 10  # Process in smaller batches due to memory requirements of ML models

# Make sure NLTK resources are downloaded
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

def get_database_session():
    """
    Create a database session using fixed connection parameters.
    
    Returns:
        tuple: (session, engine) or (None, None) if connection failed
    """
    try:
        # Use fixed development connection
        database_url = "postgresql://postgres:postgres@localhost:5432/newsaggregator"
        
        logger.info(f"Connecting to database: postgresql://postgres:***@localhost:5432/newsaggregator")
        
        # Create engine and session
        engine = create_engine(database_url)
        session = sessionmaker(bind=engine)
        
        return session(), engine
    except Exception as e:
        logger.error(f"Failed to connect to database: {str(e)}")
        return None, None

def generate_newspaper_summary(article_url, article_text, max_sentences=5):
    """Generate a summary of article text using a simple extractive approach"""
    try:
        if not article_text:
            logger.warning(f"No article text provided for {article_url}")
            return None
            
        # Simple extractive summarization based on sentence position
        sentences = sent_tokenize(article_text)
        
        # For thesis requirements - require minimum sentence count
        if len(sentences) < 3:
            logger.warning(f"Not enough sentences ({len(sentences)}) for summary for {article_url}")
            return None
            
        # Use first few sentences as summary (like newspaper3k does)
        if len(sentences) <= max_sentences:
            return " ".join(sentences)
        else:
            return " ".join(sentences[:max_sentences])
            
    except Exception as e:
        logger.error(f"Error generating newspaper summary for {article_url}: {e}")
        return None

async def process_articles(confirm=True, dry_run=False, limit=None, batch_size=BATCH_SIZE):
    """Process all articles and generate summaries and analysis"""
    logger.info("Starting article analysis generation process")
    
    if not confirm and not dry_run:
        logger.warning("This will generate summaries and analysis for all articles that don't have them.")
        logger.warning("Articles that cannot be fully analyzed will be DELETED from the database.")
        logger.warning("Run with --confirm to proceed or --dry-run to see what would be done.")
        return
    
    try:
        # Create a database session
        db, engine = get_database_session()
        if db is None:
            logger.error("Failed to establish database connection")
            return
        
        articles_processed = 0
        articles_deleted = 0
        articles_updated = 0
        
        try:
            # Get articles that need processing
            query = db.query(Article).filter(
                (Article.newspaper3k_summary == None) | 
                (Article.flant5_summary == None) |
                (Article.flant5_sentiment == None) |
                (Article.flant5_bias == None)
            )
            
            # Add content check - we need content to generate summaries
            query = query.filter(Article.content != None, Article.content != '')
            
            # Order by most recent first
            query = query.order_by(desc(Article.created_at))
            
            # Apply limit if specified
            if limit:
                query = query.limit(limit)
                
            articles = query.all()
            total_articles = len(articles)
            
            logger.info(f"Found {total_articles} articles that need analysis")
            
            if dry_run:
                logger.info("DRY RUN: Would process these articles:")
                for i, article in enumerate(articles[:10], 1):
                    logger.info(f"  {i}. {article.title} (ID: {article.id})")
                if total_articles > 10:
                    logger.info(f"  ... and {total_articles - 10} more articles")
                db.close()
                return
            
            # Process articles in batches to manage memory usage
            for i in range(0, total_articles, batch_size):
                batch = articles[i:i + batch_size]
                
                logger.info(f"Processing batch {i//batch_size + 1}/{(total_articles + batch_size - 1)//batch_size}")
                
                # Use tqdm for progress tracking
                for article in tqdm(batch, desc="Analyzing articles"):
                    articles_processed += 1
                    try:
                        # Track if article was updated
                        updated = False
                        delete_article = False
                        
                        # Generate newspaper3k summary if missing
                        if article.newspaper3k_summary is None and article.content:
                            try:
                                newspaper_summary = generate_newspaper_summary(article.url, article.content)
                                if newspaper_summary:
                                    article.newspaper3k_summary = newspaper_summary
                                    updated = True
                                    logger.debug(f"Generated newspaper summary for article {article.id}")
                                else:
                                    logger.warning(f"Failed to generate newspaper summary for article {article.id}")
                                    delete_article = True
                            except Exception as e:
                                logger.error(f"Error in newspaper summary generation for article {article.id}: {e}")
                                delete_article = True
                        
                        # Generate FLAN-T5 analysis if any are missing
                        if not delete_article and (article.flant5_summary is None or 
                            article.flant5_sentiment is None or 
                            article.flant5_bias is None) and article.content:
                            try:
                                # Run full analysis
                                analysis_result = analyze_full_article(article.content)
                                
                                # Update fields if we got results
                                if analysis_result and "summary" in analysis_result and "sentiment" in analysis_result and "bias" in analysis_result:
                                    article.flant5_summary = analysis_result["summary"]
                                    article.flant5_sentiment = analysis_result["sentiment"]
                                    article.flant5_bias = analysis_result["bias"]
                                    updated = True
                                    logger.debug(f"Generated FLAN-T5 analysis for article {article.id}")
                                else:
                                    logger.warning(f"Failed to generate complete FLAN-T5 analysis for article {article.id}")
                                    delete_article = True
                            except Exception as e:
                                logger.error(f"Error in FLAN-T5 analysis for article {article.id}: {e}")
                                delete_article = True
                        
                        # Delete article if analysis failed
                        if delete_article:
                            logger.warning(f"Deleting article {article.id} due to failed analysis")
                            db.delete(article)
                            articles_deleted += 1
                            db.commit()
                            continue
                        
                        # Also set the main summary field if it's empty
                        if updated and (article.summary is None or article.summary == ''):
                            # Prefer FLAN-T5 summary if available, otherwise use newspaper
                            if article.flant5_summary:
                                article.summary = article.flant5_summary
                            elif article.newspaper3k_summary:
                                article.summary = article.newspaper3k_summary
                            
                        if updated:
                            articles_updated += 1
                            
                    except Exception as article_error:
                        logger.error(f"Error processing article {article.id}: {article_error}")
                        traceback.print_exc()
                        
                        # Delete article on any processing error
                        try:
                            logger.warning(f"Deleting article {article.id} due to processing error")
                            db.delete(article)
                            articles_deleted += 1
                            db.commit()
                        except Exception as delete_error:
                            logger.error(f"Error deleting article {article.id}: {delete_error}")
                            db.rollback()
                
                # Commit the batch
                try:
                    db.commit()
                    logger.info(f"Committed analysis for batch {i//batch_size + 1}")
                except Exception as commit_error:
                    logger.error(f"Error committing batch: {commit_error}")
                    db.rollback()
                
                # Small delay between batches to avoid memory issues
                if i + batch_size < total_articles:
                    time.sleep(1)
            
            logger.info(f"Article analysis completed: {articles_processed} articles processed, {articles_updated} updated, {articles_deleted} deleted")
            
        finally:
            if db is not None:
                db.close()
            if engine is not None:
                engine.dispose()
            
    except Exception as e:
        logger.error(f"Error in article analysis process: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    try:
        parser = argparse.ArgumentParser(description='Generate article summaries and analysis')
        parser.add_argument('--confirm', action='store_true', help='Confirm the operation')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be done without making changes')
        parser.add_argument('--limit', type=int, help='Limit the number of articles to process')
        parser.add_argument('--batch-size', type=int, default=BATCH_SIZE, help='Number of articles to process in each batch')
        args = parser.parse_args()
        
        # Run the async function
        asyncio.run(process_articles(
            confirm=args.confirm, 
            dry_run=args.dry_run,
            limit=args.limit,
            batch_size=args.batch_size
        ))
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        traceback.print_exc()
        sys.exit(1) 