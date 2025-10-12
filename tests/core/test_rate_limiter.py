"""Unit tests for rate limiter."""

import pytest
import time
from src.core.rate_limiter import RateLimiter


class TestRateLimiter:
    """Test RateLimiter class."""

    def test_init_valid(self):
        limiter = RateLimiter(requests_per_window=100, window_seconds=60)
        assert limiter.requests_per_window == 100
        assert limiter.window_seconds == 60

    def test_init_invalid_requests(self):
        with pytest.raises(ValueError, match="must be positive"):
            RateLimiter(requests_per_window=0)

    def test_init_invalid_window(self):
        with pytest.raises(ValueError, match="must be positive"):
            RateLimiter(window_seconds=-1)

    def test_can_proceed_initial(self):
        limiter = RateLimiter(requests_per_window=5, window_seconds=10)
        assert limiter.can_proceed() is True

    def test_can_proceed_at_limit(self):
        limiter = RateLimiter(requests_per_window=3, window_seconds=10)
        for _ in range(3):
            limiter.acquire()
        assert limiter.can_proceed() is False

    def test_wait_time_no_wait(self):
        limiter = RateLimiter(requests_per_window=5, window_seconds=10)
        assert limiter.wait_time() == 0.0

    def test_acquire_basic(self):
        limiter = RateLimiter(requests_per_window=5, window_seconds=10)
        limiter.acquire()
        assert True

    def test_reset(self):
        limiter = RateLimiter(requests_per_window=2, window_seconds=10)
        limiter.acquire()
        limiter.acquire()
        limiter.reset()
        assert limiter.can_proceed() is True

    def test_sliding_window(self):
        limiter = RateLimiter(requests_per_window=2, window_seconds=1)
        limiter.acquire()
        limiter.acquire()
        time.sleep(1.1)
        assert limiter.can_proceed() is True

    @pytest.mark.asyncio
    async def test_acquire_async_basic(self):
        limiter = RateLimiter(requests_per_window=5, window_seconds=10)
        await limiter.acquire_async()
        assert True
