
# =============================================================================
# FILE: database/init_db.py
# =============================================================================
from pymongo import MongoClient
import logging
from config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Database:
    def __init__(self):
        self.client = None
        self.db = None

    def connect(self):
        """Connect to MongoDB database"""
        try:
            self.client = MongoClient(Config.MONGODB_URI)
            # Extract database name from URI
            db_name = Config.MONGODB_URI.split('/')[-1]
            self.db = self.client[db_name]
            
            # Test connection
            self.client.server_info()
            logger.info("Connected to MongoDB successfully")
            
            # Create indexes
            self._create_indexes()
            
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            raise

    def _create_indexes(self):
        """Create database indexes for better performance"""
        try:
            # Students collection indexes
            self.db.students.create_index("email", unique=True)
            self.db.students.create_index("created_at")
            
            # Profiles collection indexes
            self.db.profiles.create_index("student_id", unique=True)
            self.db.profiles.create_index("updated_at")
            
            logger.info("Database indexes created successfully")
        except Exception as e:
            logger.error(f"Error creating indexes: {e}")

    def get_database(self):
        """Get database instance"""
        if self.db is None:
            self.connect()
        return self.db

    def close(self):
        """Close database connection"""
        if self.client:
            self.client.close()
            logger.info("Database connection closed")

# Global database instance
db_instance = Database()
