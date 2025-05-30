import os
from app.database.base import SessionLocal
from app.database.models import User
from app.schemas.auth import UserCreate
from app.services.auth import create_admin_user
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Set the correct database connection
os.environ["DATABASE_URL"] = "postgresql://postgres:postgres@localhost:5432/newsaggregator"
os.environ["POSTGRES_SERVER"] = "localhost"

def reset_accounts():
    # Create a database session
    db = SessionLocal()
    
    try:
        # Delete all existing users
        logger.info("Deleting all existing users...")
        user_count = db.query(User).count()
        db.query(User).delete()
        db.commit()
        logger.info(f"Deleted {user_count} users from database.")
        
        # Create default admin account
        default_admin = UserCreate(
            email="admin@example.com",
            name="Admin User",
            password="admin123"
        )
        
        # Create custom admin account
        custom_admin = UserCreate(
            email="ruairi15fagan@gmail.com",
            name="Ruairi Fagan",
            password="admin123"
        )
        
        # Create both admin accounts
        logger.info("Creating default admin account...")
        admin1 = create_admin_user(db, default_admin)
        logger.info(f"Created admin account: {admin1.email} (ID: {admin1.id})")
        
        logger.info("Creating custom admin account...")
        admin2 = create_admin_user(db, custom_admin)
        logger.info(f"Created admin account: {admin2.email} (ID: {admin2.id})")
        
        logger.info("Admin accounts created successfully!")
        
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    reset_accounts() 