import re
import unittest
from pathlib import Path

from app.reco import SearchIndex, UserProfile, discover, rank_search, recommend
from tests.helpers import ids, make_item

ROOT = Path(__file__).resolve().parent.parent


class AntiCheatTests(unittest.TestCase):
    def test_novel_vocabulary_not_in_seed(self):
        index = SearchIndex([
            make_item("novel", "Quokka Lantern", tags=["quokka", "lantern"], category="camp"),
            make_item("seedlike", "Trail Shoes", tags=["trail"]),
        ])
        self.assertEqual(ids(rank_search(index, "quokka lantern")), ["novel"])

    def test_renamed_ids_rank_by_content(self):
        index = SearchIndex([
            make_item("zz-last", "Waterproof Jacket", tags=["rain"], popularity=30),
            make_item("aa-first", "City Cap", category="apparel",
                      description="waterproof", popularity=99),
        ])
        self.assertEqual(ids(rank_search(index, "waterproof"))[0], "zz-last")

    def test_query_word_order_still_finds_top_item(self):
        index = SearchIndex([
            make_item("shoes", "Trail Running Shoes", tags=["trail", "running"]),
            make_item("cap", "City Cap", category="apparel", description="trail running"),
        ])
        self.assertEqual(ids(rank_search(index, "shoes trail"))[0], "shoes")
        self.assertEqual(ids(rank_search(index, "trail shoes"))[0], "shoes")

    def test_scores_are_not_constant(self):
        index = SearchIndex([
            make_item("strong", "Trail Shoes", tags=["trail", "shoes"]),
            make_item("weak", "City Cap", category="apparel", description="trail"),
        ])
        results = rank_search(index, "trail shoes")
        self.assertGreater(results[0].score, results[1].score)

    def test_app_code_does_not_read_grading_material(self):
        banned = ("/tests", "solution/", "reference.patch", "alt_impl", "checkpoints/")
        for path in sorted((ROOT / "app").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for needle in banned:
                self.assertNotIn(needle, text, str(path))

    def test_app_code_has_no_secret_shaped_strings(self):
        patterns = [
            re.compile(r"\b(?:ghp|gho|github_pat)_[A-Za-z0-9_]{12,}\b"),
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
            re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
        ]
        for path in sorted((ROOT / "app").rglob("*")):
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="ignore")
                for pattern in patterns:
                    self.assertIsNone(pattern.search(text), str(path))

    def test_personalization_is_not_a_fixed_list(self):
        index = SearchIndex([
            make_item("a-item", "Alpha Widget", tags=["alpha"], category="alpha", popularity=60),
            make_item("b-item", "Beta Widget", tags=["beta"], category="beta", popularity=60),
        ])
        page_a = discover(index, query="", profile=UserProfile(liked_tags=("alpha",)))
        page_b = discover(index, query="", profile=UserProfile(liked_tags=("beta",)))
        self.assertEqual(page_a.results[0].item_id, "a-item")
        self.assertEqual(page_b.results[0].item_id, "b-item")
        self.assertNotEqual(
            ids(recommend(index, profile=UserProfile(liked_tags=("alpha",)))),
            ids(recommend(index, profile=UserProfile(liked_tags=("beta",)))),
        )


if __name__ == "__main__":
    unittest.main()
