"""
Unit tests for CacheService.

Tests JSON serialization, TTL setting, get/set operations, pattern deletion,
and graceful degradation when Redis is disconnected.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.services.cache_service import CacheService


class MockRedis:
    def __init__(self):
        self.store = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value):
        self.store[key] = value
        return True

    def setex(self, key, ttl, value):
        self.store[key] = value
        return True

    def delete(self, *keys):
        deleted = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                deleted += 1
        return deleted

    def exists(self, key):
        return 1 if key in self.store else 0

    def scan(self, cursor=0, match="*", count=100):
        import fnmatch
        keys = [k for k in self.store.keys() if fnmatch.fnmatch(k, match)]
        return 0, keys


@pytest.fixture
def mock_cache_service():
    mock_redis = MockRedis()
    service = CacheService(default_ttl=300, redis_client=mock_redis)
    return service, mock_redis


def test_set_and_get(mock_cache_service):
    service, _ = mock_cache_service

    payload = {"job_id": "123", "matches": [{"candidate_id": "c1", "score": 0.95}]}
    assert service.set("test_key", payload) is True

    retrieved = service.get("test_key")
    assert retrieved == payload
    assert retrieved["matches"][0]["score"] == 0.95


def test_cache_miss_returns_none(mock_cache_service):
    service, _ = mock_cache_service
    assert service.get("non_existent_key") is None


def test_delete_single_key(mock_cache_service):
    service, _ = mock_cache_service
    service.set("key_to_del", {"a": 1})
    assert service.exists("key_to_del") is True

    assert service.delete("key_to_del") is True
    assert service.exists("key_to_del") is False
    assert service.get("key_to_del") is None


def test_delete_pattern(mock_cache_service):
    service, _ = mock_cache_service
    service.set("matching:job:job_1:top:5", {"res": 1})
    service.set("matching:job:job_1:top:10", {"res": 2})
    service.set("matching:job:job_2:top:5", {"res": 3})
    service.set("other:key", {"res": 4})

    deleted_job_1 = service.invalidate_job_matching("job_1")
    assert deleted_job_1 == 2
    assert service.get("matching:job:job_1:top:5") is None
    assert service.get("matching:job:job_2:top:5") is not None

    deleted_all = service.invalidate_all_matching()
    assert deleted_all == 1
    assert service.get("other:key") is not None


def test_graceful_degradation_when_redis_unavailable():
    """Test that CacheService returns None/False gracefully without crashing when Redis fails."""
    broken_service = CacheService()
    broken_service._client = None
    with patch("app.services.cache_service.get_redis_client", side_effect=Exception("Redis down")):
        assert broken_service.get("any_key") is None
        assert broken_service.set("any_key", {"data": 1}) is False
        assert broken_service.delete("any_key") is False
        assert broken_service.delete_pattern("pattern*") == 0
        assert broken_service.exists("any_key") is False
