"""Unit tests for cache manager."""

import pytest
import time
from src.core.cache import CacheManager


class TestCacheManager:
    """Test CacheManager class."""

    def test_init_valid(self):
        """Test valid initialization."""
        cache = CacheManager(ttl=60, max_size=100, cleanup_interval=30)
        assert cache.ttl == 60
        assert cache.max_size == 100

    def test_init_invalid_ttl(self):
        """Test initialization with invalid TTL."""
        with pytest.raises(ValueError, match="must be positive"):
            CacheManager(ttl=0)

    def test_init_invalid_max_size(self):
        """Test initialization with invalid max_size."""
        with pytest.raises(ValueError, match="must be positive"):
            CacheManager(max_size=-1)

    def test_init_invalid_cleanup_interval(self):
        """Test initialization with invalid cleanup_interval."""
        with pytest.raises(ValueError, match="must be positive"):
            CacheManager(cleanup_interval=0)

    def test_set_and_get_basic(self):
        """Test basic set and get operations."""
        cache = CacheManager(ttl=60)
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"

    def test_get_nonexistent_key(self):
        """Test getting non-existent key."""
        cache = CacheManager()
        assert cache.get("nonexistent") is None

    def test_get_empty_key(self):
        """Test getting with empty key."""
        cache = CacheManager()
        assert cache.get("") is None

    def test_set_empty_key(self):
        """Test setting with empty key."""
        cache = CacheManager()
        with pytest.raises(ValueError, match="cannot be empty"):
            cache.set("", "value")

    def test_ttl_expiration(self):
        """Test TTL expiration."""
        cache = CacheManager(ttl=1)
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"
        
        time.sleep(1.1)
        assert cache.get("key1") is None

    def test_custom_ttl(self):
        """Test custom TTL per key."""
        cache = CacheManager(ttl=10)
        cache.set("key1", "value1", ttl=1)
        assert cache.get("key1") == "value1"
        
        time.sleep(1.1)
        assert cache.get("key1") is None

    def test_lru_eviction(self):
        """Test LRU eviction when max_size exceeded."""
        cache = CacheManager(max_size=3, ttl=60)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")
        cache.set("key4", "value4")  # Should evict key1
        
        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
        assert cache.get("key3") == "value3"
        assert cache.get("key4") == "value4"

    def test_lru_update_on_get(self):
        """Test LRU update when accessing key."""
        cache = CacheManager(max_size=3, ttl=60)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.set("key3", "value3")
        
        # Access key1 to move it to end
        cache.get("key1")
        
        # Add key4, should evict key2 (oldest)
        cache.set("key4", "value4")
        
        assert cache.get("key1") == "value1"
        assert cache.get("key2") is None
        assert cache.get("key3") == "value3"
        assert cache.get("key4") == "value4"

    def test_delete_existing_key(self):
        """Test deleting existing key."""
        cache = CacheManager()
        cache.set("key1", "value1")
        assert cache.delete("key1") is True
        assert cache.get("key1") is None

    def test_delete_nonexistent_key(self):
        """Test deleting non-existent key."""
        cache = CacheManager()
        assert cache.delete("nonexistent") is False

    def test_delete_empty_key(self):
        """Test deleting with empty key."""
        cache = CacheManager()
        assert cache.delete("") is False

    def test_clear(self):
        """Test clearing all cache entries."""
        cache = CacheManager()
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        cache.clear()
        
        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_cleanup_expired(self):
        """Test manual cleanup of expired entries."""
        cache = CacheManager(ttl=1)
        cache.set("key1", "value1")
        cache.set("key2", "value2")
        
        time.sleep(1.1)
        removed = cache.cleanup_expired()
        
        assert removed == 2
        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_cleanup_expired_no_expired(self):
        """Test cleanup when no entries expired."""
        cache = CacheManager(ttl=60)
        cache.set("key1", "value1")
        removed = cache.cleanup_expired()
        
        assert removed == 0
        assert cache.get("key1") == "value1"

    def test_cache_key_basic(self):
        """Test cache key generation."""
        cache = CacheManager()
        key = cache.cache_key("prefix", "arg1", "arg2")
        assert key == "prefix:arg1:arg2"

    def test_cache_key_with_kwargs(self):
        """Test cache key generation with kwargs."""
        cache = CacheManager()
        key = cache.cache_key("prefix", "arg1", param1="value1", param2="value2")
        assert "prefix:arg1" in key
        assert "param1=value1" in key
        assert "param2=value2" in key

    def test_cache_key_empty_prefix(self):
        """Test cache key with empty prefix."""
        cache = CacheManager()
        with pytest.raises(ValueError, match="cannot be empty"):
            cache.cache_key("")

    def test_cache_key_none_values(self):
        """Test cache key with None values."""
        cache = CacheManager()
        key = cache.cache_key("prefix", None, "arg2", param1=None, param2="value2")
        assert "None" not in key
        assert "arg2" in key
        assert "param2=value2" in key

    def test_thread_safety(self):
        """Test thread-safe operations."""
        import threading
        cache = CacheManager()
        
        def worker(i):
            cache.set(f"key{i}", f"value{i}")
            cache.get(f"key{i}")
        
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # Should have all keys
        for i in range(10):
            assert cache.get(f"key{i}") == f"value{i}"

    def test_background_cleanup(self):
        """Test background cleanup thread."""
        cache = CacheManager(ttl=1, cleanup_interval=1)
        cache.set("key1", "value1")
        
        time.sleep(2)  # Wait for cleanup
        assert cache.get("key1") is None

    def test_overwrite_existing_key(self):
        """Test overwriting existing key."""
        cache = CacheManager()
        cache.set("key1", "value1")
        cache.set("key1", "value2")
        assert cache.get("key1") == "value2"

    def test_complex_values(self):
        """Test caching complex values."""
        cache = CacheManager()
        value = {"nested": {"data": [1, 2, 3]}}
        cache.set("key1", value)
        assert cache.get("key1") == value
