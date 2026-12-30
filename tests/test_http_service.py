import json
import threading
import unittest
import urllib.error
import urllib.request

from app.reco.config import ServiceConfig
from app.reco.http_server import build_server
from app.reco.service import RecoService


class HttpServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service = RecoService(ServiceConfig())
        cls.service.bootstrap()
        cls.server = build_server("127.0.0.1", 0, cls.service.callbacks())
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever,
                                      daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get_json(self, path):
        with urllib.request.urlopen(
                "http://127.0.0.1:%d%s" % (self.port, path), timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def post_json(self, path, payload):
        request = urllib.request.Request(
            "http://127.0.0.1:%d%s" % (self.port, path),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health_reports_components(self):
        status, payload = self.get_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["catalog_items"], 18)
        self.assertTrue(payload["components"]["postgres"]["ok"])
        self.assertTrue(payload["components"]["redis"]["ok"])

    def test_search_synonym_over_http(self):
        status, payload = self.get_json("/search?query=headphones&limit=5")
        self.assertEqual(status, 200)
        found = [row["item_id"] for row in payload["results"]]
        self.assertEqual(found[0], "item-004")
        self.assertIn("item-003", found)
        self.assertTrue(all(row["reasons"] for row in payload["results"]))

    def test_search_cache_second_hit(self):
        self.get_json("/search?query=waterproof+trail&limit=5")
        _status, payload = self.get_json("/search?query=waterproof+trail&limit=5")
        found = [row["item_id"] for row in payload["results"]]
        self.assertEqual(found[:2], ["item-001", "item-018"])
        self.assertTrue(payload["cache_hit"])

    def test_discover_empty_query_recommendation_mode(self):
        _status, payload = self.get_json("/discover?query=&limit=5")
        found = [row["item_id"] for row in payload["results"]]
        self.assertEqual(payload["mode"], "recommend")
        self.assertEqual(payload["total"], 17)
        self.assertEqual(found[0], "item-003")

    def test_discover_typo_suggestion(self):
        _status, payload = self.get_json("/discover?query=waterprof+jacket")
        self.assertEqual(payload["suggestion"], "waterproof jacket")
        self.assertEqual(payload["results"][0]["item_id"], "item-001")

    def test_recommend_and_item_endpoints(self):
        _status, payload = self.get_json("/recommend?limit=5")
        self.assertEqual(payload["results"][0]["item_id"], "item-003")
        _status, item = self.get_json("/items/item-001")
        self.assertEqual(item["title"], "Waterproof Trail Jacket")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get_json("/items/item-999")
        self.assertEqual(caught.exception.code, 404)

    def test_event_post_and_replay(self):
        body = {"kind": "search", "marker": "http-test-marker-1",
                "query": "trail", "item_id": "item-001"}
        status, payload = self.post_json("/events", body)
        self.assertEqual(status, 200)
        self.assertTrue(payload["accepted"])
        self.assertFalse(payload["replayed"])
        _status, replay = self.post_json("/events", body)
        self.assertTrue(replay["replayed"])


if __name__ == "__main__":
    unittest.main()
