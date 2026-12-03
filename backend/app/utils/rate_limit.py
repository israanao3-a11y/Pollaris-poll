"""Simple thread-safe in-memory sliding-window rate limiter."""

from collections import defaultdict, deque
import threading
import time


class SlidingWindowRateLimiter:
    """Track request timestamps per key within a rolling window."""

    def __init__(self, max_requests=10, window_seconds=60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key):
        """Record a hit for key and return (allowed: bool, retry_after_seconds: int)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self):
        """Clear all recorded hits (useful for test isolation)."""
        with self._lock:
            self._hits.clear()


login_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)
