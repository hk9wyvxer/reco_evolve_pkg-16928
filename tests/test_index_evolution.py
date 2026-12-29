import json
import subprocess
import sys
import unittest
from pathlib import Path

from app.reco import SearchIndex, rank_search, seed_items
from tests.helpers import ids, make_item

ROOT = Path(__file__).resolve().parent.parent


class IndexEvolutionTests(unittest.TestCase):
    def test_add_makes_item_searchable(self):
        index = SearchIndex([make_item("one", "Trail Shoes")])
        index.add(make_item("two", "Waterproof Jacket", tags=["rain"]))
        self.assertEqual(ids(rank_search(index, "waterproof")), ["two"])
        self.assertEqual(len(index), 2)

    def test_remove_makes_item_unfindable(self):
        index = SearchIndex([
            make_item("one", "Trail Shoes"),
            make_item("two", "Waterproof Jacket", tags=["rain"]),
        ])
        index.remove("two")
        self.assertEqual(rank_search(index, "waterproof"), [])
        self.assertEqual(len(index), 1)
        self.assertNotIn("two", index)

    def test_update_replaces_vocabulary(self):
        index = SearchIndex([make_item("one", "Trail Shoes", tags=["trail"])])
        index.update(make_item("one", "Ceramic Mug", tags=["kitchen"], category="kitchen"))
        self.assertEqual(rank_search(index, "trail"), [])
        self.assertEqual(ids(rank_search(index, "ceramic")), ["one"])
        self.assertEqual(ids(rank_search(index, "kitchen")), ["one"])

    def test_mutation_errors(self):
        index = SearchIndex([make_item("one", "Trail Shoes")])
        with self.assertRaises(ValueError):
            index.add(make_item("one", "Other Shoes"))
        with self.assertRaises(KeyError):
            index.remove("missing")
        with self.assertRaises(KeyError):
            index.update(make_item("missing", "Other Shoes"))

    def test_mutation_sequence_matches_fresh_index(self):
        index = SearchIndex([
            make_item("one", "Trail Shoes", tags=["trail"]),
            make_item("two", "Rain Jacket", tags=["rain"]),
            make_item("three", "Desk Lamp", tags=["desk"], category="desk"),
        ])
        index.update(make_item("two", "Waterproof Shell", tags=["waterproof", "rain"]))
        index.remove("three")
        index.add(make_item("four", "Trail Backpack", tags=["trail", "hiking"]))
        fresh = SearchIndex(index.items())
        for query in ("trail", "waterproof", "rain", "desk"):
            self.assertEqual(
                ids(rank_search(index, query)),
                ids(rank_search(fresh, query)),
                query,
            )

    def test_seed_catalog_shape(self):
        items = seed_items()
        self.assertGreaterEqual(len(items), 16)
        self.assertEqual(len({item.id for item in items}), len(items))
        self.assertGreaterEqual(len({item.category for item in items}), 4)
        self.assertEqual([i.id for i in items], [i.id for i in seed_items()])

    def test_cli_probe_returns_json_results(self):
        proc = subprocess.run(
            [sys.executable, "-m", "app.reco.cli", "--query", "waterproof trail"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertGreaterEqual(payload["total"], 1)
        self.assertTrue(payload["results"])
        self.assertTrue(all(r["reasons"] for r in payload["results"]))


if __name__ == "__main__":
    unittest.main()
