"""Redis backed cache for seed keys, search pages and event markers.

When REDIS_HOST is configured every operation talks to a real Redis
server through the redis-py client over TCP. Without that variable
the client falls back to a process local map so offline unit runs
stay hermetic. Connections are opened per operation and always
closed in a finally block.
"""

import time

from .serialization import decode_cache_payload, encode_cache_payload

SEED_KEY = "reco:seed"
COUNT_KEY = "reco:catalog:count"
CATEGORIES_KEY = "reco:categories"
BRANDS_KEY = "reco:brands"


class CacheClient:
    """Cache facade with identical semantics on Redis and memory."""

    def __init__(self, config):
        self.config = config
        self._memory = {}
        self._memory_sets = {}

    @property
    def live(self):
        return bool(self.config.redis_host)

    def _connect(self):
        import redis

        return redis.Redis(
            host=self.config.redis_host,
            port=self.config.redis_port,
            socket_connect_timeout=3,
            socket_timeout=3,
            decode_responses=True,
        )

    def ping(self):
        if not self.live:
            return {"mode": "memory", "ok": True}
        client = self._connect()
        try:
            answer = client.ping()
            return {"mode": "redis", "ok": bool(answer)}
        finally:
            client.close()

    def setex(self, key, ttl, value):
        if not self.live:
            self._memory[key] = (time.monotonic() + ttl, value)
            return True
        client = self._connect()
        try:
            return bool(client.setex(key, int(ttl), value))
        finally:
            client.close()

    def get(self, key):
        if not self.live:
            entry = self._memory.get(key)
            if entry is None or entry[0] <= time.monotonic():
                self._memory.pop(key, None)
                return None
            return entry[1]
        client = self._connect()
        try:
            return client.get(key)
        finally:
            client.close()

    def delete(self, key):
        if not self.live:
            existed = key in self._memory or key in self._memory_sets
            self._memory.pop(key, None)
            self._memory_sets.pop(key, None)
            return 1 if existed else 0
        client = self._connect()
        try:
            return int(client.delete(key))
        finally:
            client.close()

    def sadd(self, key, members, ttl=None):
        members = [str(member) for member in members]
        if not members:
            return 0
        if not self.live:
            bucket = self._memory_sets.setdefault(key, set())
            before = len(bucket)
            bucket.update(members)
            return len(bucket) - before
        client = self._connect()
        try:
            added = int(client.sadd(key, *members))
            if ttl:
                client.expire(key, int(ttl))
            return added
        finally:
            client.close()

    def smembers(self, key):
        if not self.live:
            return sorted(self._memory_sets.get(key, set()))
        client = self._connect()
        try:
            return sorted(client.smembers(key))
        finally:
            client.close()

    def ttl(self, key):
        if not self.live:
            entry = self._memory.get(key)
            if entry is None:
                return -2
            return max(0, int(entry[0] - time.monotonic()))
        client = self._connect()
        try:
            return int(client.ttl(key))
        finally:
            client.close()

    def seed_catalog(self, summary):
        ttl = self.config.cache_ttl_seconds
        self.setex(SEED_KEY, ttl, "catalog-v3")
        self.setex(COUNT_KEY, ttl, str(summary["items"]))
        self.delete(CATEGORIES_KEY)
        self.delete(BRANDS_KEY)
        self.sadd(CATEGORIES_KEY, sorted(summary["categories"]), ttl=ttl)
        self.sadd(BRANDS_KEY, sorted(summary["brands"]), ttl=ttl)
        return {"seed_key": SEED_KEY, "count_key": COUNT_KEY,
                "categories": sorted(summary["categories"]),
                "brands": sorted(summary["brands"])}

    def get_search_page(self, cache_key):
        return decode_cache_payload(self.get(cache_key))

    def put_search_page(self, cache_key, payload):
        return self.setex(cache_key, self.config.search_cache_ttl_seconds,
                          encode_cache_payload(payload))

    def record_event_key(self, marker, payload):
        key = "reco:event:" + marker
        self.setex(key, self.config.cache_ttl_seconds,
                   encode_cache_payload(payload))
        return key

    def snapshot(self):
        return {"mode": "redis" if self.live else "memory",
                "host": self.config.redis_host or None,
                "seed_ttl": self.ttl(SEED_KEY)}
