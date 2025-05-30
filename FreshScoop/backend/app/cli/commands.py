"""
CLI commands for the FreshScoop application.
"""
import click
import logging
from datetime import datetime
from sqlalchemy import text
from ..database.base import SessionLocal
from ..database.models import Article, article_topics

logger = logging.getLogger(__name__)

@click.command('reset-articles')
@click.option('--force', is_flag=True, help='Skip confirmation prompt')
def reset_articles_command(force):
    """Delete all articles from the database to start fresh."""
    if not force:
        click.confirm('This will delete ALL articles. This action cannot be undone. Continue?', abort=True)
    start_time = datetime.now()
    db = SessionLocal()
    try:
        article_count = db.query(Article).count()
        click.echo(f'Found {article_count} articles in the database')
        if article_count == 0:
            click.echo('No articles to delete')
            return
        click.echo('Deleting article associations...')
        db.execute(article_topics.delete())
        db.execute(text('DELETE FROM article_entities'))
        db.execute(text('DELETE FROM user_articles'))
        click.echo('Deleting all articles...')
        db.query(Article).delete()
        db.commit()
        elapsed = datetime.now() - start_time
        click.echo(f'Successfully deleted {article_count} articles in {elapsed.total_seconds():.2f} seconds')
    except Exception as e:
        click.echo(f'Error during article reset: {str(e)}', err=True)
        db.rollback()
    finally:
        db.close()

def register_commands(app):
    """Register CLI commands with the Flask application."""
    app.cli.add_command(reset_articles_command)