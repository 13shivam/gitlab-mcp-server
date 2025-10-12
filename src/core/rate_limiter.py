"""Rate limiting for GitLab API calls."""

import asyncio
import time
from collections import deque
from threading import RLock
from typing import Deque


class RateLimiter:
    """Rate limiter with sliding window algorithm."""

    def __init__(self, requests_per_window: int = 100, window_seconds: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            requests_per_window: Maximum requests allowed per window
            window_seconds: Window size in seconds
        """
        if requests_per_window <= 0:
            raise ValueError("requests_per_window must be positive")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
            
        self.requests_per_window = requests_per_window
        self.window_seconds = window_seconds
        self._requests: Deque[float] = deque()
        self._lock = RLock()
        self._last_cleanup = 0.0

    def _cleanup_old_requests(self, current_time: float) -> None:
        """Remove requests outside the current window."""
        if current_time - self._last_cleanup < 1.0:
            return
            
        cutoff_time = current_time - self.window_seconds
        while self._requests and self._requests[0] <= cutoff_time:
            self._requests.popleft()
        self._last_cleanup = current_time

    def can_proceed(self) -> bool:
        """Check if request can proceed without blocking."""
        current_time = time.time()
        
        with self._lock:
            self._cleanup_old_requests(current_time)
            return len(self._requests) < self.requests_per_window

    def wait_time(self) -> float:
        """Get time to wait before next request can proceed."""
        current_time = time.time()
        
        with self._lock:
            self._cleanup_old_requests(current_time)
            
            if len(self._requests) < self.requests_per_window:
                return 0.0
                
            if not self._requests:
                return 0.0
                
            oldest_request = self._requests[0]
            return max(0.0, self.window_seconds - (current_time - oldest_request))

    def acquire(self) -> None:
        """Acquire permission for a request (blocking)."""
        while True:
            current_time = time.time()
            
            with self._lock:
                self._cleanup_old_requests(current_time)
                
                if len(self._requests) < self.requests_per_window:
                    self._requests.append(current_time)
                    return
                    
                oldest_request = self._requests[0] if self._requests else current_time
                wait_time = max(0.0, self.window_seconds - (current_time - oldest_request))
            
            if wait_time > 0:
                time.sleep(min(wait_time, 0.1))

    async def acquire_async(self) -> None:
        """Acquire permission for a request (async)."""
        while True:
            current_time = time.time()
            
            with self._lock:
                self._cleanup_old_requests(current_time)
                
                if len(self._requests) < self.requests_per_window:
                    self._requests.append(current_time)
                    return
                    
                oldest_request = self._requests[0] if self._requests else current_time
                wait_time = max(0.0, self.window_seconds - (current_time - oldest_request))
            
            if wait_time > 0:
                await asyncio.sleep(min(wait_time, 0.1))

    def reset(self) -> None:
        """Reset the rate limiter."""
        with self._lock:
            self._requests.clear()
            self._last_cleanup = 0.0
