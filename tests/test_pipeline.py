import unittest

from app.reco import Filters, SearchIndex, UserProfile, discover, suggest_query
from tests.helpers import ids, make_item


def catalog_index():
    items = []
    for n in range(6):
        items.append(make_item("trail-%d" % n, "Trail Item %d" % n, tags=["trail"],
                               category="outdoor", brand="brand-%d" % n,
                               popularity=90 - n, quality=0.9))
    items.append(make_item("kitchen-trail", "Trail Snack Box", tags=["trail"],
                           category="kitchen", brand="kitbrand", popularity=84, quality=0.9))
    items.append(make_item("speaker", "Studio Speaker", tags=["audio"], category="audio",
                           popularity=99, quality=0.95))
    return SearchIndex(items)


class DiscoverTests(unittest.TestCase):
    def test_query_mode_excludes_irrelevant_liked_item(self):
        index = catalog_index()
        profile = UserProfile(liked_tags=("audio",))
        page = discover(index, query="trail", profile=profile, limit=10)
        self.assertNotIn("speaker", ids(page.results))
        self.assertTrue(all(r.reasons for r in page.results))

    def test_empty_query_is_recommendation_mode(self):
        index = SearchIndex([
            make_item("past", "Trail Jacket", tags=["trail"], popularity=99),
            make_item("liked", "Trail Shoes", tags=["trail", "grip"], popularity=30),
            make_item("other", "Desk Lamp", tags=["desk"], category="desk", popularity=80),
        ])
        profile = UserProfile(liked_tags=("grip",), history_ids=("past",))
        page = discover(index, query="", profile=profile)
        self.assertEqual(page.results[0].item_id, "liked")
        self.assertNotIn("past", ids(page.results))

    def test_stopword_query_is_recommendation_mode(self):
        page = discover(catalog_index(), query="the and for", limit=3)
        self.assertEqual(len(page.results), 3)
        self.assertGreater(page.total, 3)

    def test_pagination_is_stable_and_total_counts_candidates(self):
        index = catalog_index()
        full = discover(index, query="trail", limit=20)
        pages = [discover(index, query="trail", limit=2, offset=n) for n in (0, 2, 4)]
        stitched = [r.item_id for page in pages for r in page.results]
        self.assertEqual(stitched, ids(full.results)[:6])
        self.assertEqual(len(set(stitched)), 6)
        self.assertEqual(full.total, 7)
        self.assertEqual(pages[0].next_offset, 2)
        last = discover(index, query="trail", limit=2, offset=6)
        self.assertEqual(len(last.results), 1)
        self.assertIsNone(last.next_offset)

    def test_diversity_in_discovery_top_four(self):
        page = discover(catalog_index(), query="trail", limit=4)
        outdoor = sum(1 for r in page.results if r.item_id.startswith("trail-"))
        self.assertLessEqual(outdoor, 3)
        self.assertIn("kitchen-trail", ids(page.results))

    def test_filters_are_hard_in_discovery(self):
        index = SearchIndex([
            make_item("cheap", "Trail Shoes", price_cents=3000),
            make_item("pricey", "Trail Shoes", price_cents=9000, popularity=99),
            make_item("gone", "Trail Shoes", in_stock=False, popularity=98),
        ])
        page = discover(index, query="trail", filters=Filters(max_price_cents=5000))
        self.assertEqual(ids(page.results), ["cheap"])
        self.assertEqual(page.total, 1)

    def test_typo_suggestion(self):
        index = SearchIndex([make_item("jacket", "Waterproof Jacket", tags=["rain"])])
        self.assertEqual(suggest_query(index, "waterprof jacket"), "waterproof jacket")
        page = discover(index, query="waterprof jacket")
        self.assertEqual(page.suggestion, "waterproof jacket")

    def test_correct_query_has_no_suggestion(self):
        index = SearchIndex([make_item("jacket", "Waterproof Jacket", tags=["rain"])])
        self.assertIsNone(suggest_query(index, "waterproof jacket"))

    def test_no_match_page_shape(self):
        page = discover(catalog_index(), query="submarine")
        self.assertEqual(page.results, ())
        self.assertEqual(page.total, 0)
        self.assertIsNone(page.next_offset)

    def test_validation(self):
        index = catalog_index()
        with self.assertRaises(ValueError):
            discover(index, query="trail", limit=0)
        with self.assertRaises(ValueError):
            discover(index, query="trail", offset=-1)


if __name__ == "__main__":
    unittest.main()
