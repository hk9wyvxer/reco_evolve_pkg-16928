"""Bounded in memory journal of served discovery queries.

Operators use the journal to spot zero result queries and suggestion
rates without shipping shopper text to a third party. Entries keep
the normalized query, the mode and the candidate total.
"""

import threading
from collections import deque

from .timeutil import utc_now_iso


class QueryLog:
    """Ring buffer of recent query outcomes, newest last."""

    def __init__(self, capacity=256):
        self.capacity = int(capacity)
        self._entries = deque(maxlen=self.capacity)
        self._lock = threading.Lock()

    def record(self, query, mode, total, suggestion=None, cache_hit=False):
        entry = {
            "at": utc_now_iso(),
            "query": query,
            "mode": mode,
            "total": int(total),
            "suggestion": suggestion,
            "cache_hit": bool(cache_hit),
        }
        with self._lock:
            self._entries.append(entry)
        return entry

    def recent(self, limit=20):
        with self._lock:
            rows = list(self._entries)
        return rows[-limit:]

    def zero_result_queries(self):
        with self._lock:
            return [row["query"] for row in self._entries if row["total"] == 0]

    def snapshot(self):
        with self._lock:
            rows = list(self._entries)
        modes = {}
        for row in rows:
            modes[row["mode"]] = modes.get(row["mode"], 0) + 1
        return {"entries": len(rows), "capacity": self.capacity,
                "modes": dict(sorted(modes.items())),
                "zero_results": sum(1 for row in rows if row["total"] == 0),
                "cache_hits": sum(1 for row in rows if row["cache_hit"])}
