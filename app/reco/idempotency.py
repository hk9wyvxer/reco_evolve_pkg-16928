"""Fingerprints and replay memory for event submissions.

A shopper double tap or a client retry must not double count an
event. The store remembers the response for a marker inside a short
window and hands the same answer back on replay.
"""

import hashlib
import threading
import time

from .serialization import dumps_canonical


def fingerprint(payload):
    """Stable digest of a JSON shaped payload, key order aside."""
    return hashlib.sha256(dumps_canonical(payload).encode("utf-8")).hexdigest()


def short_fingerprint(payload, length=16):
    return fingerprint(payload)[:length]


def code_fingerprint(blobs):
    """Digest over source blobs, used to version cache namespaces."""
    digest = hashlib.sha256()
    for blob in blobs:
        digest.update(blob)
        digest.update(b"\n--blob--\n")
    return digest.hexdigest()[:16]


class IdempotencyStore:
    """Bounded replay cache with time based eviction."""

    def __init__(self, ttl_seconds=900, capacity=2048):
        self.ttl = float(ttl_seconds)
        self.capacity = int(capacity)
        self._entries = {}
        self._lock = threading.Lock()

    def _purge(self, now):
        stale = [k for k, (stamp, _v) in self._entries.items()
                 if now - stamp > self.ttl]
        for key in stale:
            del self._entries[key]
        while len(self._entries) > self.capacity:
            oldest = min(self._entries, key=lambda k: self._entries[k][0])
            del self._entries[oldest]

    def lookup(self, marker, now=None):
        moment = time.monotonic() if now is None else now
        with self._lock:
            self._purge(moment)
            entry = self._entries.get(marker)
            return None if entry is None else entry[1]

    def remember(self, marker, response, now=None):
        moment = time.monotonic() if now is None else now
        with self._lock:
            self._purge(moment)
            self._entries[marker] = (moment, response)
            return response

    def seen(self, marker):
        return self.lookup(marker) is not None

    def snapshot(self):
        with self._lock:
            return {"entries": len(self._entries), "ttl_seconds": self.ttl,
                    "capacity": self.capacity}
