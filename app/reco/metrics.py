"""In process counters for request and cache observability.

The registry is deliberately small: named counters, a last value map
for gauges and a latency ring per operation. Snapshots are plain
dicts so the health endpoint can embed them without conversion.
"""

import threading
import time
from collections import deque


class MetricsRegistry:
    """Thread safe counters shared by every handler thread."""

    def __init__(self, latency_window=64):
        self._lock = threading.Lock()
        self._counters = {}
        self._gauges = {}
        self._latencies = {}
        self._window = latency_window
        self._started = time.monotonic()

    def increment(self, name, amount=1):
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + amount
            return self._counters[name]

    def set_gauge(self, name, value):
        with self._lock:
            self._gauges[name] = value
            return value

    def observe_latency(self, name, seconds):
        with self._lock:
            ring = self._latencies.setdefault(name, deque(maxlen=self._window))
            ring.append(float(seconds))

    def timed(self, name):
        registry = self

        class _Timer:
            def __enter__(self):
                self.begin = time.monotonic()
                return self

            def __exit__(self, exc_type, exc, tb):
                registry.observe_latency(name, time.monotonic() - self.begin)
                registry.increment(name + ".calls")
                if exc_type is not None:
                    registry.increment(name + ".errors")
                return False

        return _Timer()

    def counter_value(self, name):
        with self._lock:
            return self._counters.get(name, 0)

    def snapshot(self):
        with self._lock:
            latency = {}
            for name, ring in sorted(self._latencies.items()):
                if ring:
                    latency[name] = {
                        "samples": len(ring),
                        "avg_ms": round(1000.0 * sum(ring) / len(ring), 3),
                        "max_ms": round(1000.0 * max(ring), 3),
                    }
            return {
                "uptime_seconds": round(time.monotonic() - self._started, 3),
                "counters": dict(sorted(self._counters.items())),
                "gauges": dict(sorted(self._gauges.items())),
                "latency": latency,
            }
