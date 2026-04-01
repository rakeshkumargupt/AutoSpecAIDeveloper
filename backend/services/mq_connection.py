"""
IBM MQ Connection

Simple per-operation connect/disconnect to IBM MQ.
No connection pool — each context manager call opens and closes a fresh connection.
"""

import logging
from contextlib import contextmanager
from typing import Any

try:
    import pymqi
    _PYMQI_AVAILABLE = True
    _MQMIError = pymqi.MQMIError
except ImportError:
    pymqi = None  # type: ignore
    _PYMQI_AVAILABLE = False
    _MQMIError = Exception

from backend.config import settings

logger = logging.getLogger(__name__)


def _fmt_mq(e: Exception) -> str:
    """Format an MQ error safely when pymqi may be unavailable."""
    comp = getattr(e, "comp", None)
    reason = getattr(e, "reason", None)
    if comp is not None and reason is not None:
        return f"{comp} {reason}"
    return str(e)


class MQConnectionError(Exception):
    """Custom exception for MQ connection errors."""
    pass


def _open_qmgr() -> Any:
    """Open a fresh connection to the queue manager and return it."""
    if not _PYMQI_AVAILABLE:
        raise MQConnectionError("pymqi is not installed; IBM MQ is unavailable")

    conn_info = f"{settings.ibm_mq_host}({settings.ibm_mq_port})"
    user = settings.ibm_mq_user
    password = settings.ibm_mq_password

    try:
        if user and password:
            qmgr = pymqi.connect(
                settings.ibm_mq_queue_manager,
                settings.ibm_mq_channel,
                conn_info,
                user,
                password,
            )
        else:
            qmgr = pymqi.connect(
                settings.ibm_mq_queue_manager,
                settings.ibm_mq_channel,
                conn_info,
            )
        logger.debug(f"Connected to {settings.ibm_mq_queue_manager} at {conn_info}")
        return qmgr
    except _MQMIError as e:
        raise MQConnectionError(f"Failed to connect to IBM MQ: {_fmt_mq(e)}") from e


@contextmanager
def mq_connection():
    """
    Context manager that yields a live pymqi QueueManager.

    Usage:
        with mq_connection() as qmgr:
            queue = pymqi.Queue(qmgr, "DEV.QUEUE.1")
            ...
    """
    qmgr = _open_qmgr()
    try:
        yield qmgr
    finally:
        try:
            qmgr.disconnect()
            logger.debug("Disconnected from IBM MQ")
        except Exception as e:
            logger.warning(f"Error disconnecting from IBM MQ: {e}")


def mq_health_check() -> dict:
    """Quick connectivity check against the queue manager."""
    if not _PYMQI_AVAILABLE:
        return {
            "status": "unavailable",
            "error": "pymqi is not installed; IBM MQ support is disabled",
            "queue_manager": settings.ibm_mq_queue_manager,
            "host": settings.ibm_mq_host,
            "port": settings.ibm_mq_port,
        }
    try:
        with mq_connection() as qmgr:
            qmgr.inquire(pymqi.CMQC.MQCA_Q_MGR_NAME)
        return {
            "status": "healthy",
            "queue_manager": settings.ibm_mq_queue_manager,
            "host": settings.ibm_mq_host,
            "port": settings.ibm_mq_port,
        }
    except Exception as e:
        logger.error(f"MQ health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "queue_manager": settings.ibm_mq_queue_manager,
            "host": settings.ibm_mq_host,
            "port": settings.ibm_mq_port,
        }


# ── backwards-compat shim so mq_manager.py needs zero changes ──────────────

class _CompatPool:
    """Thin shim that looks like MQConnectionPool but uses simple connections."""

    @property
    def queue_manager(self):
        return settings.ibm_mq_queue_manager

    @property
    def host(self):
        return settings.ibm_mq_host

    @property
    def port(self):
        return settings.ibm_mq_port

    def get_connection(self):
        return mq_connection()

    def health_check(self) -> dict:
        return mq_health_check()

    def close_all(self):
        pass  # nothing to do — connections are per-operation


def get_mq_pool() -> _CompatPool:
    """Return compat shim; mq_manager.py calls pool.get_connection() as before."""
    return _CompatPool()


def close_mq_pool():
    """No-op — connections close automatically after each operation."""
    pass
