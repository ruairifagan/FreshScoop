#!/usr/bin/env python

"""
Unified migration script that runs all required database migrations in the correct order.
"""

import os
import sys
import importlib.util
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("migrations")

# Define the database URL
database_url = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/newsaggregator"
)

def run_sql_file(filename):
    """Run a SQL file against the database"""
    try:
        engine = create_engine(database_url)
        with engine.connect() as connection:
            with open(filename, "r") as f:
                sql = f.read()
                connection.execute(text(sql))
                connection.commit()
        logger.info(f"Successfully executed SQL file: {filename}")
        return True
    except Exception as e:
        logger.error(f"Error executing SQL file {filename}: {e}")
        return False

def run_python_migration(module_path):
    """Run a Python migration module"""
    try:
        # Import the module from the file path
        module_name = os.path.basename(module_path).replace(".py", "")
        spec = importlib.util.spec_from_file_location(module_name, module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # If the module has a main function, call it
        if hasattr(module, "main"):
            module.main()
        # If the module has a run function, call it
        elif hasattr(module, "run"):
            module.run()
        # Otherwise, assume it runs on import
        
        logger.info(f"Successfully executed Python migration: {module_path}")
        return True
    except Exception as e:
        logger.error(f"Error executing Python migration {module_path}: {e}")
        return False

def check_pg_trgm_extension():
    """Check if the pg_trgm extension is installed"""
    try:
        engine = create_engine(database_url)
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'"))
            if result.scalar():
                logger.info("PostgreSQL pg_trgm extension is installed.")
                return True
            else:
                logger.warning("PostgreSQL pg_trgm extension is not installed.")
                try:
                    connection.execute(text("CREATE EXTENSION pg_trgm"))
                    connection.commit()
                    logger.info("Successfully installed pg_trgm extension.")
                    return True
                except Exception as e:
                    logger.error(f"Error installing pg_trgm extension: {e}")
                    logger.error("You may need to install it manually: CREATE EXTENSION pg_trgm;")
                    return False
    except Exception as e:
        logger.error(f"Error checking pg_trgm extension: {e}")
        return False

def main():
    logger.info("Starting unified database migrations...")
    
    # First, check database connection
    try:
        engine = create_engine(database_url)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        logger.info("Successfully connected to the database.")
    except Exception as e:
        logger.error(f"Error connecting to the database: {e}")
        logger.error("Make sure PostgreSQL is running and accessible.")
        return False
    
    # Check and create pg_trgm extension
    if not check_pg_trgm_extension():
        logger.warning("Continuing without pg_trgm extension...")
    
    # Define migrations in order
    migrations = [
        # Initial database setup
        {"type": "python", "path": "init_db.py"},
        
        # Run SQL migrations
        {"type": "sql", "path": "migrations/add_summary_column.sql"},
        
        # Run Python migrations
        {"type": "python", "path": "migrations/add_keywords_column.py"},
        {"type": "python", "path": "migrations/migrate_topics_table.py"},
        {"type": "python", "path": "migrations/migrate_entities_and_topic_categories.py"},
        
        # New migration to remove recommender columns
        {"type": "python", "path": "app/database/migrations/remove_recommender_columns.py"},
        
        # New migration to remove topic modeling columns
        {"type": "python", "path": "app/database/migrations/remove_topic_modeling_columns.py"},
    ]
    
    # Run migrations in sequence
    success = True
    for migration in migrations:
        logger.info(f"Running migration: {migration['path']}")
        
        if migration["type"] == "sql":
            if not run_sql_file(migration["path"]):
                success = False
                logger.warning(f"Migration {migration['path']} failed, but continuing...")
        
        elif migration["type"] == "python":
            if not run_python_migration(migration["path"]):
                success = False
                logger.warning(f"Migration {migration['path']} failed, but continuing...")
    
    if success:
        logger.info("All migrations completed successfully!")
    else:
        logger.warning("Some migrations had errors. Check the logs for details.")
    
    return success

if __name__ == "__main__":
    if main():
        sys.exit(0)
    else:
        sys.exit(1) 