"""
IBM MQ Manager

High-level interface for IBM MQ operations including queue and topic management.
Builds on top of the connection pool to provide job queue, log topic, and approval queue operations.
"""

import json
import logging
from typing import Optional, Any, Callable
from datetime import datetime

try:
    import pymqi
    _PYMQI_AVAILABLE = True
    _MQMIError = pymqi.MQMIError
except ImportError:
    pymqi = None  # type: ignore
    _PYMQI_AVAILABLE = False
    _MQMIError = Exception  # fallback so except clauses don't crash at definition time

from backend.services.mq_connection import get_mq_pool, MQConnectionError
from backend.config import settings

logger = logging.getLogger(__name__)


def _fmt_mq(e: Exception) -> str:
    """Format an MQ error, safely handling cases where pymqi is unavailable."""
    comp = getattr(e, "comp", None)
    reason = getattr(e, "reason", None)
    if comp is not None and reason is not None:
        return f"{comp} {reason}"
    return str(e)


class MQManagerError(Exception):
    """Custom exception for MQ manager errors"""
    pass


class MQManager:
    """
    High-level IBM MQ manager for ARAP operations.
    
    Provides methods for:
    - Job queue operations (producer/consumer)
    - Log topic publishing
    - State topic publishing
    - Approval queue operations
    """
    
    def __init__(self):
        self.pool = get_mq_pool()
        self.job_queue = settings.ibm_mq_job_queue
        
    def put_job(self, job_data: dict, job_id: str) -> bool:
        """
        Put a job message to the job queue.
        
        Args:
            job_data: Job data dictionary
            job_id: Unique job identifier
            
        Returns:
            bool: True if successful
            
        Raises:
            MQManagerError: If message cannot be sent
        """
        try:
            with self.pool.get_connection() as qmgr:
                # Open queue for output
                queue = pymqi.Queue(qmgr, self.job_queue)
                
                try:
                    # Prepare message
                    message = json.dumps(job_data)
                    
                    # Create message descriptor
                    md = pymqi.MD()
                    md.Format = pymqi.CMQC.MQFMT_STRING
                    md.Persistence = pymqi.CMQC.MQPER_PERSISTENT
                    md.MsgId = pymqi.CMQC.MQMI_NONE
                    md.CorrelId = pymqi.CMQC.MQCI_NONE
                    
                    # Set message expiry (24 hours = 864000 deciseconds)
                    md.Expiry = 864000
                    
                    # Put message
                    queue.put(message.encode('utf-8'), md)
                    
                    logger.info(f"Job {job_id} enqueued to {self.job_queue}")
                    return True
                    
                finally:
                    queue.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to enqueue job {job_id}: {_fmt_mq(e)}")
            raise MQManagerError(f"Failed to enqueue job: {_fmt_mq(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error enqueueing job {job_id}: {e}")
            raise MQManagerError(f"Failed to enqueue job: {e}") from e
            
    def get_job(self, timeout_ms: int = 5000) -> Optional[dict]:
        """
        Get a job message from the job queue (consumer).
        
        Args:
            timeout_ms: Wait timeout in milliseconds
            
        Returns:
            dict: Job data or None if no message available
            
        Raises:
            MQManagerError: If message cannot be retrieved
        """
        try:
            with self.pool.get_connection() as qmgr:
                # Open queue for input
                queue = pymqi.Queue(qmgr, self.job_queue, pymqi.CMQC.MQOO_INPUT_AS_Q_DEF)
                
                try:
                    # Create get message options
                    gmo = pymqi.GMO()
                    gmo.Options = pymqi.CMQC.MQGMO_WAIT | pymqi.CMQC.MQGMO_FAIL_IF_QUIESCING
                    gmo.WaitInterval = timeout_ms
                    
                    # Create message descriptor
                    md = pymqi.MD()
                    
                    # Get message
                    message = queue.get(None, md, gmo)
                    
                    # Parse JSON
                    job_data = json.loads(message.decode('utf-8'))
                    
                    logger.info(f"Job retrieved from {self.job_queue}")
                    return job_data
                    
                except _MQMIError as e:
                    _no_msg = getattr(pymqi, "CMQC", None) and pymqi.CMQC.MQRC_NO_MSG_AVAILABLE
                    if _no_msg and getattr(e, "reason", None) == _no_msg:
                        # No message available - this is normal
                        return None
                    raise
                    
                finally:
                    queue.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to get job from queue: {_fmt_mq(e)}")
            raise MQManagerError(f"Failed to get job: {_fmt_mq(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error getting job: {e}")
            raise MQManagerError(f"Failed to get job: {e}") from e
            
    def publish_log(self, job_id: str, log_entry: dict) -> bool:
        """
        Publish a log entry to the job's log topic.
        
        Args:
            job_id: Job identifier
            log_entry: Log entry dictionary
            
        Returns:
            bool: True if successful
        """
        topic_string = f"ARAP/LOGS/{job_id}"
        return self._publish_to_topic(topic_string, log_entry)
        
    def publish_state(self, job_id: str, state_data: dict) -> bool:
        """
        Publish a state update to the job's state topic.
        
        Args:
            job_id: Job identifier
            state_data: State data dictionary
            
        Returns:
            bool: True if successful
        """
        topic_string = f"ARAP/STATE/{job_id}"
        return self._publish_to_topic(topic_string, state_data)
        
    def _publish_to_topic(self, topic_string: str, data: dict) -> bool:
        """
        Publish data to an IBM MQ topic.
        
        Args:
            topic_string: Topic string
            data: Data dictionary to publish
            
        Returns:
            bool: True if successful
            
        Raises:
            MQManagerError: If publish fails
        """
        try:
            with self.pool.get_connection() as qmgr:
                # Create topic object
                topic = pymqi.Topic(qmgr, topic_string=topic_string)
                
                try:
                    # Prepare message
                    message = json.dumps(data)
                    
                    # Create message descriptor
                    md = pymqi.MD()
                    md.Format = pymqi.CMQC.MQFMT_STRING
                    md.Persistence = pymqi.CMQC.MQPER_NOT_PERSISTENT
                    
                    # Publish message
                    topic.pub(message.encode('utf-8'), md)
                    
                    logger.debug(f"Published to topic {topic_string}")
                    return True
                    
                finally:
                    topic.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to publish to topic {topic_string}: {_fmt_mq(e)}")
            raise MQManagerError(f"Failed to publish to topic: {_fmt_mq(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error publishing to topic {topic_string}: {e}")
            raise MQManagerError(f"Failed to publish to topic: {e}") from e
            
    def subscribe_to_logs(
        self,
        job_id: str,
        callback: Callable[[dict], None],
        timeout_ms: int = 1000
    ) -> None:
        """
        Subscribe to log messages for a job.
        
        Args:
            job_id: Job identifier
            callback: Function to call with each log entry
            timeout_ms: Wait timeout in milliseconds
            
        Note:
            This is a blocking call. Run in a separate thread for async behavior.
        """
        topic_string = f"ARAP/LOGS/{job_id}"
        
        try:
            with self.pool.get_connection() as qmgr:
                # Create subscription
                sub_desc = pymqi.SD()
                sub_desc.Options = pymqi.CMQC.MQSO_CREATE | pymqi.CMQC.MQSO_NON_DURABLE | pymqi.CMQC.MQSO_FAIL_IF_QUIESCING
                sub_desc.ObjectString = topic_string
                
                sub = pymqi.Subscription(qmgr)
                sub.sub(sub_desc=sub_desc)
                
                try:
                    # Get message options
                    gmo = pymqi.GMO()
                    gmo.Options = pymqi.CMQC.MQGMO_WAIT | pymqi.CMQC.MQGMO_FAIL_IF_QUIESCING
                    gmo.WaitInterval = timeout_ms
                    
                    while True:
                        try:
                            # Get message
                            md = pymqi.MD()
                            message = sub.get(None, md, gmo)
                            
                            # Parse and callback
                            log_entry = json.loads(message.decode('utf-8'))
                            callback(log_entry)
                            
                        except _MQMIError as e:
                            _no_msg = getattr(pymqi, "CMQC", None) and pymqi.CMQC.MQRC_NO_MSG_AVAILABLE
                            if _no_msg and getattr(e, "reason", None) == _no_msg:
                                continue
                            raise
                            
                finally:
                    sub.close()
                    
        except _MQMIError as e:
            logger.error(f"Subscription error for {topic_string}: {_fmt_mq(e)}")
            raise MQManagerError(f"Subscription failed: {_fmt_mq(e)}") from e
            
    def put_approval_response(self, job_id: str, approved: bool, feedback: str = "") -> bool:
        """
        Put an approval response to the approval queue.
        
        Args:
            job_id: Job identifier
            approved: Whether the plan was approved
            feedback: Optional feedback message
            
        Returns:
            bool: True if successful
        """
        queue_name = f"ARAP.APPROVAL.{job_id}"
        
        try:
            with self.pool.get_connection() as qmgr:
                # Open queue for output
                queue = pymqi.Queue(qmgr, queue_name)
                
                try:
                    # Prepare approval message
                    approval_data = {
                        "job_id": job_id,
                        "approved": approved,
                        "feedback": feedback,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    message = json.dumps(approval_data)
                    
                    # Create message descriptor
                    md = pymqi.MD()
                    md.Format = pymqi.CMQC.MQFMT_STRING
                    md.Persistence = pymqi.CMQC.MQPER_PERSISTENT
                    
                    # Put message
                    queue.put(message.encode('utf-8'), md)
                    
                    logger.info(f"Approval response sent for job {job_id}: {approved}")
                    return True
                    
                finally:
                    queue.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to send approval for job {job_id}: {_fmt_mq(e)}")
            raise MQManagerError(f"Failed to send approval: {_fmt_mq(e)}") from e
            
    def wait_for_approval(self, job_id: str, timeout_ms: int = 1800000) -> Optional[dict]:
        """
        Wait for approval response from the approval queue.
        
        Args:
            job_id: Job identifier
            timeout_ms: Wait timeout in milliseconds (default 30 minutes)
            
        Returns:
            dict: Approval response or None if timeout
        """
        queue_name = f"ARAP.APPROVAL.{job_id}"
        
        try:
            with self.pool.get_connection() as qmgr:
                # Open queue for input
                queue = pymqi.Queue(qmgr, queue_name, pymqi.CMQC.MQOO_INPUT_AS_Q_DEF)
                
                try:
                    # Create get message options
                    gmo = pymqi.GMO()
                    gmo.Options = pymqi.CMQC.MQGMO_WAIT | pymqi.CMQC.MQGMO_FAIL_IF_QUIESCING
                    gmo.WaitInterval = timeout_ms
                    
                    # Create message descriptor
                    md = pymqi.MD()
                    
                    # Wait for message
                    message = queue.get(None, md, gmo)
                    
                    # Parse approval response
                    approval_data = json.loads(message.decode('utf-8'))
                    
                    logger.info(f"Approval received for job {job_id}: {approval_data['approved']}")
                    return approval_data
                    
                except _MQMIError as e:
                    _no_msg = getattr(pymqi, "CMQC", None) and pymqi.CMQC.MQRC_NO_MSG_AVAILABLE
                    if _no_msg and getattr(e, "reason", None) == _no_msg:
                        logger.warning(f"Approval timeout for job {job_id}")
                        return None
                    raise
                    
                finally:
                    queue.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to wait for approval for job {job_id}: {_fmt_mq(e)}")
            raise MQManagerError(f"Failed to wait for approval: {_fmt_mq(e)}") from e
            
    def get_queue_depth(self, queue_name: str) -> int:
        """
        Get the current depth of a queue.
        
        Args:
            queue_name: Name of the queue
            
        Returns:
            int: Number of messages in the queue
        """
        try:
            with self.pool.get_connection() as qmgr:
                # Open queue for inquire
                queue = pymqi.Queue(qmgr, queue_name, pymqi.CMQC.MQOO_INQUIRE)
                
                try:
                    # Inquire current depth
                    depth = queue.inquire(pymqi.CMQC.MQIA_CURRENT_Q_DEPTH)
                    return depth
                    
                finally:
                    queue.close()
                    
        except _MQMIError as e:
            logger.error(f"Failed to get queue depth for {queue_name}: {_fmt_mq(e)}")
            return -1
            
    def health_check(self) -> dict:
        """
        Perform comprehensive health check.
        
        Returns:
            dict: Health status including connection pool and queue status
        """
        # Get connection pool health
        pool_health = self.pool.health_check()
        
        # Check job queue depth
        job_queue_depth = self.get_queue_depth(self.job_queue)
        
        return {
            **pool_health,
            "job_queue": self.job_queue,
            "job_queue_depth": job_queue_depth,
            "timestamp": datetime.utcnow().isoformat()
        }


# Global MQ manager instance
_mq_manager: Optional[MQManager] = None


def get_mq_manager() -> MQManager:
    """
    Get or create the global MQ manager instance.
    
    Returns:
        MQManager: The global MQ manager instance
    """
    global _mq_manager
    
    if _mq_manager is None:
        logger.info("Creating global MQ manager")
        _mq_manager = MQManager()
        
    return _mq_manager
