"""
Initialize database tables.
Run this once to create tables.
"""

from database.connection import init_db
from database.models import Base
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Initializing database...")
    init_db()
    logger.info("✅ Database initialized successfully")