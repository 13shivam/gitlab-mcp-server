"""in-memory caching with TTL, LRU eviction, and background cleanup."""

import time
import threading
from collections import OrderedDict
from typing import Any, Dict, Optional
from threading import RLock


class CacheManager:
    """Thread-safe in-memory cache with TTL, LRU eviction, and auto-cleanup."""
    
    def __init__(self, ttl: int = 300, max_size: int = 1000, cleanup_interval: int = 60):
        """
        Initialize cache manager.
        
        Args:
            ttl: Time to live in seconds (default: 5 minutes)
            max_size: Maximum cache entries (default: 1000)
            cleanup_interval: Background cleanup interval in seconds (default: 60)
        """
        if ttl <= 0 or max_size <= 0 or cleanup_interval <= 0:
            raise ValueError("TTL, max_size, and cleanup_interval must be positive")
            
        self.ttl = ttl
        self.max_size = max_size
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._lock = RLock()
        self._cleanup_thread = None
        self._stop_cleanup = threading.Event()
        
        # Start background cleanup
        self._start_cleanup_thread(cleanup_interval)
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired (with lazy expiration and LRU update)."""
        if not key:
            return None
            
        with self._lock:
            if key not in self._cache:
                return None
            
            entry = self._cache[key]
            # Lazy expiration check
            if time.time() > entry['expires']:
                del self._cache[key]
                return None
            
            self._cache.move_to_end(key)
            return entry['value']
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache with TTL and LRU eviction."""
        if not key:
            raise ValueError("Cache key cannot be empty")
            
        cache_ttl = ttl or self.ttl
        expires = time.time() + cache_ttl
        
        with self._lock:
            self._cache[key] = {'value': value, 'expires': expires}
            self._cache.move_to_end(key)
            
            # LRU eviction if over size limit
            while len(self._cache) > self.max_size:
                self._cache.popitem(last=False)
    
    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        if not key:
            return False
            
        with self._lock:
            return self._cache.pop(key, None) is not None
    
    def clear(self) -> None:
        """Clear all cache entries."""
        with self._lock:
            self._cache.clear()
    
    def cleanup_expired(self) -> int:
        """Remove expired entries and return count removed."""
        current_time = time.time()
        
        with self._lock:
            expired_keys = [k for k, v in self._cache.items() if current_time > v['expires']]
            for key in expired_keys:
                del self._cache[key]
        
        return len(expired_keys)
    
    def cache_key(self, prefix: str, *args, **kwargs) -> str:
        """Generate cache key from prefix and arguments."""
        if not prefix:
            raise ValueError("Cache key prefix cannot be empty")
            
        key_parts = [str(prefix)]
        key_parts.extend(str(arg) for arg in args if arg is not None)
        key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()) if v is not None)
        return ":".join(key_parts)
    
    def _start_cleanup_thread(self, interval: int) -> None:
        """Start background cleanup thread."""
        def cleanup_worker():
            while not self._stop_cleanup.wait(interval):
                try:
                    self.cleanup_expired()
                except Exception:
                    pass  # Silent cleanup failures
        
        self._cleanup_thread = threading.Thread(target=cleanup_worker, daemon=True)
        self._cleanup_thread.start()
    
    def __del__(self):
        """Cleanup on destruction."""
        if hasattr(self, '_stop_cleanup'):
            self._stop_cleanup.set()
