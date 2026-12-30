"""Local ledger of accepted shopper events for the process.

Durable event rows live in Postgres and replay markers live in
Redis. This ledger mirrors what the process accepted so health and
debug views can answer without a database round trip.
"""

import threading
from collections import Counter, deque

from .timeutil import epoch_ms, utc_now_iso


class EventLog:
    """Append only ledger with per kind tallies."""

    def __init__(self, capacity=512):
        self.capacity = int(capacity)
        self._rows = deque(maxlen=self.capacity)
        self._lock = threading.Lock()
        self._sequence = 0

    def append(self, kind, marker, query="", item_id=""):
        with self._lock:
            self._sequence += 1
            row = {
                "sequence": self._sequence,
                "kind": kind,
                "marker": marker,
                "query": query,
                "item_id": item_id,
                "at": utc_now_iso(),
                "epoch_ms": epoch_ms(),
            }
            self._rows.append(row)
            return dict(row)

    def counts_by_kind(self):
        with self._lock:
            counter = Counter(row["kind"] for row in self._rows)
        return dict(sorted(counter.items()))

    def find_by_marker(self, marker):
        with self._lock:
            for row in reversed(self._rows):
                if row["marker"] == marker:
                    return dict(row)
        return None

    def snapshot(self):
        with self._lock:
            total = len(self._rows)
            sequence = self._sequence
        return {"entries": total, "accepted_total": sequence,
                "capacity": self.capacity, "by_kind": self.counts_by_kind()}
