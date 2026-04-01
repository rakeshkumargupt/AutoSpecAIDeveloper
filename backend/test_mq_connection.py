"""
Test script for IBM MQ connection

Run this to verify the MQ connection is working properly.
"""

import logging
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.mq_connection import get_mq_pool, close_mq_pool

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_connection():
    """Test IBM MQ connection"""
    logger.info("Starting IBM MQ connection test...")
    
    try:
        # Get connection pool
        pool = get_mq_pool()
        logger.info("Connection pool created successfully")
        
        # Test getting a connection
        logger.info("Testing connection acquisition...")
        with pool.get_connection() as qmgr:
            logger.info(f"Successfully connected to queue manager: {qmgr}")
            logger.info("Connection test successful!")
            
        # Perform health check
        logger.info("Performing health check...")
        health = pool.health_check()
        logger.info(f"Health check result: {health}")
        
        if health["status"] == "healthy":
            logger.info("✓ IBM MQ connection is healthy")
            return True
        else:
            logger.error("✗ IBM MQ connection is unhealthy")
            return False
            
    except Exception as e:
        logger.error(f"✗ Connection test failed: {e}")
        return False
        
    finally:
        # Clean up
        logger.info("Closing connection pool...")
        close_mq_pool()
        logger.info("Connection pool closed")


if __name__ == "__main__":
    success = test_connection()
    sys.exit(0 if success else 1)
