#!/usr/bin/env python3
"""
Simple script to test database connection
"""
import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from app.database.config import engine
    from sqlalchemy import text

    print("Testing database connection...")
    print(f"Database URL: postgresql://postgres:***@localhost:5432/newsaggregator")

    # Test basic connection
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version()"))
        version = result.fetchone()
        print(f"Database connected successfully!")
        print(f"PostgreSQL version: {version[0] if version else 'Unknown'}")

        # Test if database exists
        result = conn.execute(text("SELECT datname FROM pg_database WHERE datname = 'newsaggregator'"))
        db_exists = result.fetchone()
        if db_exists:
            print("✓ Database 'newsaggregator' exists")
        else:
            print("✗ Database 'newsaggregator' does not exist")

except Exception as e:
    print(f"Database connection failed: {e}")
    print("Make sure PostgreSQL is running and the database exists")

