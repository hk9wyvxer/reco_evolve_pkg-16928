"""Sliding window request limiter keyed by client identity.

The limiter protects the discovery endpoints from accidental retry
storms. Windows are kept in memory because the api tier runs as one
process per container in the compose topology.
"""

import threading
import time
from collections import deque

from .errors import RateLimitError


class SlidingWindowLimiter:
    """Allow at most N hits per key inside a rolling minute."""

    def __init__(self, limit_per_minute=600, window_seconds=60.0):
        self.limit = max(1, int(limit_per_minute))
        self.window = float(window_seconds)
        self._hits = {}
        self._lock = threading.Lock()

    def _prune(self, bucket, now):
        horizon = now - self.window
        while bucket and bucket[0] <= horizon:
            bucket.popleft()

    def allow(self, key, now=None):
        moment = time.monotonic() if now is None else now
        with self._lock:
            bucket = self._hits.setdefault(str(key), deque())
            self._prune(bucket, moment)
            if len(bucket) >= self.limit:
                return False
            bucket.append(moment)
            return True

    def check(self, key):
        if not self.allow(key):
            raise RateLimitError("request rate exceeded",
                                 detail={"limit_per_minute": self.limit})
        return True

    def remaining(self, key, now=None):
        moment = time.monotonic() if now is None else now
        with self._lock:
            bucket = self._hits.get(str(key), deque())
            self._prune(bucket, moment)
            return max(0, self.limit - len(bucket))

    def reset(self, key=None):
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(str(key), None)

    def snapshot(self):
        with self._lock:
            return {"limit_per_minute": self.limit,
                    "tracked_keys": len(self._hits),
                    "window_seconds": self.window}
