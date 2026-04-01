"""
Test script for IBM MQ Manager

Tests connection setup, queue operations, and health checks.
"""

import logging
import sys
import os
import json
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.mq_manager import get_mq_manager, MQManagerError
from services.mq_connection import close_mq_pool

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def test_connection_and_health():
    """Test basic connection and health check"""
    logger.info("=" * 60)
    logger.info("TEST 1: Connection and Health Check")
    logger.info("=" * 60)
    
    try:
        manager = get_mq_manager()
        logger.info("✓ MQ Manager created successfully")
        
        # Perform health check
        health = manager.health_check()
        logger.info(f"Health check result: {json.dumps(health, indent=2)}")
        
        if health["status"] == "healthy":
            logger.info("✓ IBM MQ connection is healthy")
            logger.info(f"  - Queue Manager: {health['queue_manager']}")
            logger.info(f"  - Host: {health['host']}:{health['port']}")
            logger.info(f"  - Active Connections: {health['active_connections']}/{health['max_connections']}")
            logger.info(f"  - Job Queue: {health['job_queue']}")
            logger.info(f"  - Job Queue Depth: {health['job_queue_depth']}")
            return True
        else:
            logger.error(f"✗ IBM MQ connection is unhealthy: {health.get('error')}")
            return False
            
    except Exception as e:
        logger.error(f"✗ Connection test failed: {e}")
        return False


def test_job_queue_operations():
    """Test job queue put and get operations"""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 2: Job Queue Operations")
    logger.info("=" * 60)
    
    try:
        manager = get_mq_manager()
        
        # Create test job data
        test_job = {
            "job_id": "test-job-001",
            "user_name": "Test User",
            "email": "test@example.com",
            "repo_url": "https://dev.azure.com/test/repo",
            "branch": "main",
            "task_description": "Test task for MQ verification",
            "test_mode": "SKIP",
            "commit_message": "Test commit",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Test putting job to queue
        logger.info("Attempting to enqueue test job...")
        success = manager.put_job(test_job, test_job["job_id"])
        
        if success:
            logger.info("✓ Job enqueued successfully")
        else:
            logger.error("✗ Failed to enqueue job")
            return False
            
        # Check queue depth
        depth = manager.get_queue_depth(manager.job_queue)
        logger.info(f"✓ Job queue depth: {depth}")
        
        # Test getting job from queue
        logger.info("Attempting to dequeue job...")
        retrieved_job = manager.get_job(timeout_ms=5000)
        
        if retrieved_job:
            logger.info("✓ Job retrieved successfully")
            logger.info(f"  - Job ID: {retrieved_job.get('job_id')}")
            logger.info(f"  - User: {retrieved_job.get('user_name')}")
            logger.info(f"  - Task: {retrieved_job.get('task_description')[:50]}...")
            
            # Verify it's the same job
            if retrieved_job["job_id"] == test_job["job_id"]:
                logger.info("✓ Retrieved job matches enqueued job")
                return True
            else:
                logger.error("✗ Retrieved job does not match enqueued job")
                return False
        else:
            logger.error("✗ No job retrieved from queue")
            return False
            
    except MQManagerError as e:
        logger.error(f"✗ MQ Manager error: {e}")
        return False
    except Exception as e:
        logger.error(f"✗ Unexpected error: {e}")
        return False


def test_topic_operations():
    """Test topic publish operations"""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 3: Topic Operations")
    logger.info("=" * 60)
    
    try:
        manager = get_mq_manager()
        test_job_id = "test-job-002"
        
        # Test log publishing
        logger.info("Testing log topic publishing...")
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": "INFO",
            "message": "Test log message",
            "step": "TESTING"
        }
        
        success = manager.publish_log(test_job_id, log_entry)
        if success:
            logger.info("✓ Log published successfully")
        else:
            logger.error("✗ Failed to publish log")
            return False
            
        # Test state publishing
        logger.info("Testing state topic publishing...")
        state_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "status": "TESTING",
            "step": 1,
            "message": "Test state update"
        }
        
        success = manager.publish_state(test_job_id, state_data)
        if success:
            logger.info("✓ State published successfully")
        else:
            logger.error("✗ Failed to publish state")
            return False
            
        logger.info("✓ All topic operations successful")
        return True
        
    except MQManagerError as e:
        logger.error(f"✗ MQ Manager error: {e}")
        return False
    except Exception as e:
        logger.error(f"✗ Unexpected error: {e}")
        return False


def test_connection_pooling():
    """Test connection pooling with multiple operations"""
    logger.info("\n" + "=" * 60)
    logger.info("TEST 4: Connection Pooling")
    logger.info("=" * 60)
    
    try:
        manager = get_mq_manager()
        
        # Perform multiple operations to test pooling
        logger.info("Performing multiple operations to test connection pooling...")
        
        for i in range(5):
            # Health check
            health = manager.health_check()
            
            # Publish log
            manager.publish_log(f"test-job-{i}", {
                "message": f"Test message {i}",
                "timestamp": datetime.utcnow().isoformat()
            })
            
            # Check queue depth
            depth = manager.get_queue_depth(manager.job_queue)
            
            logger.info(f"  Operation {i+1}: Active connections = {health['active_connections']}")
            
        logger.info("✓ Connection pooling test completed successfully")
        return True
        
    except Exception as e:
        logger.error(f"✗ Connection pooling test failed: {e}")
        return False


def run_all_tests():
    """Run all tests"""
    logger.info("\n" + "=" * 60)
    logger.info("IBM MQ MANAGER TEST SUITE")
    logger.info("=" * 60)
    logger.info(f"Started at: {datetime.utcnow().isoformat()}")
    logger.info("")
    
    results = []
    
    # Test 1: Connection and Health
    results.append(("Connection and Health Check", test_connection_and_health()))
    
    # Test 2: Job Queue Operations
    results.append(("Job Queue Operations", test_job_queue_operations()))
    
    # Test 3: Topic Operations
    results.append(("Topic Operations", test_topic_operations()))
    
    # Test 4: Connection Pooling
    results.append(("Connection Pooling", test_connection_pooling()))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)
    
    passed = 0
    failed = 0
    
    for test_name, result in results:
        status = "PASSED" if result else "FAILED"
        symbol = "✓" if result else "✗"
        logger.info(f"{symbol} {test_name}: {status}")
        
        if result:
            passed += 1
        else:
            failed += 1
            
    logger.info("")
    logger.info(f"Total: {len(results)} tests")
    logger.info(f"Passed: {passed}")
    logger.info(f"Failed: {failed}")
    logger.info("")
    
    # Clean up
    logger.info("Cleaning up...")
    close_mq_pool()
    logger.info("Connection pool closed")
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
