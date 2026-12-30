import json
import os
import unittest
import urllib.parse
import urllib.request
import uuid

LIVE = os.environ.get("REQUIRE_LIVE_INFRA") == "1" or bool(os.environ.get("PGHOST"))
API_BASE = os.environ.get("API_BASE_URL", "http://api:8080").rstrip("/")


def pg_connect():
    import pg8000.dbapi

    return pg8000.dbapi.connect(
        host=os.environ.get("PGHOST", "db"),
        port=int(os.environ.get("PGPORT", "5432")),
        database=os.environ.get("PGDATABASE", "reco"),
        user=os.environ.get("PGUSER", "reco"),
        password=os.environ.get("PGPASSWORD", ""),
        timeout=5,
    )


def redis_connect():
    import redis

    return redis.Redis(
        host=os.environ.get("REDIS_HOST", "cache"),
        port=int(os.environ.get("REDIS_PORT", "6379")),
        socket_connect_timeout=3,
        socket_timeout=3,
        decode_responses=True,
    )


def http_get(path):
    with urllib.request.urlopen(API_BASE + path, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def http_post(path, payload):
    request = urllib.request.Request(
        API_BASE + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


@unittest.skipUnless(LIVE, "live infrastructure not configured")
class LiveIntegrationTests(unittest.TestCase):
    def test_postgres_schema_and_seed_rows(self):
        connection = pg_connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'")
            tables = {row[0] for row in cursor.fetchall()}
            for expected in ("items", "item_tags", "search_events",
                             "recommendation_events"):
                self.assertIn(expected, tables)
            cursor.execute("SELECT count(*) FROM items")
            self.assertEqual(int(cursor.fetchone()[0]), 18)
            cursor.execute("SELECT count(*) FROM item_tags")
            self.assertEqual(int(cursor.fetchone()[0]), 72)
            cursor.execute(
                "SELECT title FROM items WHERE id = %s", ("item-001",))
            self.assertEqual(cursor.fetchone()[0], "Waterproof Trail Jacket")
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def test_redis_seed_keys_ttl_and_command_growth(self):
        client = redis_connect()
        try:
            self.assertTrue(client.ping())
            self.assertEqual(client.get("reco:seed"), "catalog-v3")
            self.assertEqual(client.get("reco:catalog:count"), "18")
            self.assertGreater(client.ttl("reco:seed"), 0)
            categories = client.smembers("reco:categories")
            self.assertIn("outdoor", categories)
            self.assertIn("audio", categories)
            brands = client.smembers("reco:brands")
            self.assertIn("northpeak", brands)
            before = int(client.info("stats")["total_commands_processed"])
            probe = "reco:probe:" + uuid.uuid4().hex
            client.setex(probe, 60, "probe-value")
            self.assertEqual(client.get(probe), "probe-value")
            client.sadd(probe + ":set", "alpha")
            self.assertIn("alpha", client.smembers(probe + ":set"))
            client.delete(probe)
            client.delete(probe + ":set")
            after = int(client.info("stats")["total_commands_processed"])
            self.assertGreater(after, before)
        finally:
            client.close()

    def test_health_components_live(self):
        status, payload = http_get("/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["components"]["postgres"]["mode"], "postgres")
        self.assertTrue(payload["components"]["postgres"]["ok"])
        self.assertEqual(payload["components"]["redis"]["mode"], "redis")
        self.assertTrue(payload["components"]["redis"]["ok"])

    def test_http_search_discover_recommend_behavior(self):
        _status, payload = http_get("/search?query=headphones&limit=5")
        found = [row["item_id"] for row in payload["results"]]
        self.assertEqual(found[0], "item-004")
        self.assertIn("item-003", found)
        _status, payload = http_get("/search?query=waterproof+trail&limit=5")
        found = [row["item_id"] for row in payload["results"]]
        self.assertEqual(found[:2], ["item-001", "item-018"])
        _status, payload = http_get("/discover?query=&limit=5")
        self.assertEqual(payload["mode"], "recommend")
        self.assertEqual(payload["total"], 17)
        self.assertEqual(payload["results"][0]["item_id"], "item-003")
        _status, payload = http_get("/discover?query=waterprof+jacket")
        self.assertEqual(payload["suggestion"], "waterproof jacket")
        _status, payload = http_get("/recommend?limit=5")
        self.assertEqual(payload["results"][0]["item_id"], "item-003")
        _status, item = http_get("/items/item-003")
        self.assertEqual(item["title"], "Wireless Earbuds")

    def test_event_post_lands_in_postgres_and_redis(self):
        marker = "live-" + uuid.uuid4().hex
        status, payload = http_post("/events", {
            "kind": "search", "marker": marker,
            "query": "waterproof trail", "item_id": "item-001"})
        self.assertEqual(status, 200)
        self.assertTrue(payload["accepted"])
        connection = pg_connect()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT count(*) FROM search_events WHERE marker = %s",
                (marker,))
            self.assertEqual(int(cursor.fetchone()[0]), 1)
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()
        client = redis_connect()
        try:
            self.assertIsNotNone(client.get("reco:event:" + marker))
            self.assertGreater(client.ttl("reco:event:" + marker), 0)
        finally:
            client.close()


if __name__ == "__main__":
    unittest.main()
