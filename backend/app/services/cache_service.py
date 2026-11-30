"""
Cache Service for SmartRecruit.

Provides standardized Redis caching with JSON serialization,
graceful error handling, and matching cache invalidation patterns.
"""

import json
import logging
from datetime import date, datetime
from typing import Any

from app.core.config import settings
from app.core.redis import get_redis_client

logger = logging.getLogger(__name__)


class CacheJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder handling datetime, date, and set objects."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, set):
            return list(obj)
        return super().default(obj)


class CacheService:
    """Service providing Redis caching functionality with automatic JSON serialization."""

    def __init__(self, default_ttl: int | None = None, redis_client: Any = None):
        self._custom_client = redis_client
        self.default_ttl = default_ttl or getattr(settings, "MATCHING_CACHE_TTL_SECONDS", 3600)

    @property
    def _client(self):
        """Lazy access to Redis client."""
        if self._custom_client is not None:
            return self._custom_client
        try:
            return get_redis_client()
        except Exception as e:
            logger.warning("Redis client unavailable: %s", e)
            return None

    @_client.setter
    def _client(self, client: Any):
        self._custom_client = client

    def get(self, key: str) -> Any:
        """
        Retrieve and deserialize a value from Redis cache.
        Returns None on cache miss or Redis error.
        """
        client = self._client
        if client is None:
            return None

        try:
            raw = client.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except Exception as e:
            logger.warning("Cache get error for key '%s': %s", key, e)
            return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        """
        Serialize and store a value in Redis cache with TTL.
        Returns True on success, False on failure.
        """
        client = self._client
        if client is None:
            return False

        expire_seconds = ttl if ttl is not None else self.default_ttl
        try:
            serialized = json.dumps(value, cls=CacheJSONEncoder)
            if expire_seconds and expire_seconds > 0:
                client.setex(key, expire_seconds, serialized)
            else:
                client.set(key, serialized)
            return True
        except Exception as e:
            logger.warning("Cache set error for key '%s': %s", key, e)
            return False

    def delete(self, key: str) -> bool:
        """Delete a single key from cache."""
        client = self._client
        if client is None:
            return False

        try:
            return bool(client.delete(key))
        except Exception as e:
            logger.warning("Cache delete error for key '%s': %s", key, e)
            return False

    def delete_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a glob-style pattern using SCAN.
        Returns count of deleted keys.
        """
        client = self._client
        if client is None:
            return 0

        deleted_count = 0
        try:
            cursor = 0
            while True:
                cursor, keys = client.scan(cursor=cursor, match=pattern, count=100)
                if keys:
                    deleted_count += client.delete(*keys)
                if cursor == 0:
                    break
            return deleted_count
        except Exception as e:
            logger.warning("Cache delete_pattern error for pattern '%s': %s", pattern, e)
            return 0

    def exists(self, key: str) -> bool:
        """Check if a key exists in cache."""
        client = self._client
        if client is None:
            return False
        try:
            return bool(client.exists(key))
        except Exception as e:
            logger.warning("Cache exists error for key '%s': %s", key, e)
            return False

    # --------------------------------------------------------------------------
    # HIGH-LEVEL INVALIDATION HELPERS
    # --------------------------------------------------------------------------

    def invalidate_job_matching(self, job_id: str) -> int:
        """Invalidate all cached matching results for a specific job offer."""
        pattern = f"matching:job:{job_id}*"
        count = self.delete_pattern(pattern)
        logger.info("Invalidated %d cache entries for job %s", count, job_id)
        return count

    def invalidate_all_matching(self) -> int:
        """Invalidate all cached matching queries across the entire system."""
        count = self.delete_pattern("matching:*")
        logger.info("Invalidated all matching cache entries (%d deleted)", count)
        return count


# Singleton instance
cache_service = CacheService()
