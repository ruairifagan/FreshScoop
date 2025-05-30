"""
Logging configuration for the application
"""
import logging
import sys

def setup_logging() -> None:
    """
    Configure application-wide logging settings
    """
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', handlers=[logging.StreamHandler(sys.stdout)])
    logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('fastapi').setLevel(logging.WARNING)