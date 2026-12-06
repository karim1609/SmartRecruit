"""
Neo4j Graph Database Connection Client for SmartRecruit.

Provides a lazily created singleton Neo4j Bolt driver, connectivity check (`ping`),
threadpool helper for async contexts, and clean shutdown (`close`).
Strictly optional: never raises on startup if Neo4j is disabled or unreachable.
"""

import logging
import threading
from typing import Any, Callable, TypeVar

from neo4j import Driver, GraphDatabase
from starlette.concurrency import run_in_threadpool

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

_neo4j_driver: Driver | None = None
_driver_lock = threading.Lock()


def get_neo4j_driver() -> Driver | None:
    """
    Return a thread-safe lazily initialized singleton Neo4j Driver.
    Returns None when NEO4J_ENABLED is False or driver creation fails.
    """
    if not getattr(settings, "NEO4J_ENABLED", False):
        return None

    global _neo4j_driver
    if _neo4j_driver is None:
        with _driver_lock:
            if _neo4j_driver is None:
                uri = getattr(settings, "NEO4J_URI", "bolt://neo4j:7687")
                user = getattr(settings, "NEO4J_USER", "neo4j")
                password = getattr(settings, "NEO4J_PASSWORD", "")
                try:
                    _neo4j_driver = GraphDatabase.driver(
                        uri,
                        auth=(user, password),
                        connection_timeout=5.0,
                    )
                    logger.info("Initialized Neo4j Bolt driver for %s", uri)
                except Exception as exc:
                    logger.warning("Failed to initialize Neo4j driver: %s", exc)
                    return None
    return _neo4j_driver


def ping() -> bool:
    """
    Verify Neo4j connectivity without raising exceptions.
    Returns True if reachable, False otherwise.
    """
    driver = get_neo4j_driver()
    if driver is None:
        return False

    try:
        driver.verify_connectivity()
        return True
    except Exception as exc:
        logger.warning("Neo4j connectivity check failed: %s", exc)
        return False


def close() -> None:
    """Close the singleton Neo4j driver if initialized."""
    global _neo4j_driver
    with _driver_lock:
        if _neo4j_driver is not None:
            try:
                _neo4j_driver.close()
                logger.info("Closed Neo4j driver.")
            except Exception as exc:
                logger.warning("Error closing Neo4j driver: %s", exc)
            finally:
                _neo4j_driver = None


async def run_neo4j(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run a synchronous Neo4j operation in Starlette's threadpool."""
    return await run_in_threadpool(func, *args, **kwargs)
