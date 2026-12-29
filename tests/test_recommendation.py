import unittest

from app.reco import Filters, SearchIndex, UserProfile, recommend
from tests.helpers import ids, make_item


class RecommendationTests(unittest.TestCase):
    def test_cold_start_follows_popularity(self):
        index = SearchIndex([
            make_item("a-quiet", "Plain Mug", category="kitchen", popularity=20, quality=0.8),
            make_item("z-loud", "Plain Cap", category="apparel", popularity=95, quality=0.8),
            make_item("m-mid", "Plain Lamp", category="desk", popularity=55, quality=0.8),
        ])
        found = recommend(index, limit=3)
        self.assertEqual(found[0].item_id, "z-loud")
        self.assertIn("cold_start", found[0].reasons)

    def test_liked_tags_beat_popularity(self):
        index = SearchIndex([
            make_item("popular", "City Cap", category="apparel", tags=["city"], popularity=98),
            make_item("liked", "Trail Shoes", tags=["trail", "grip"], popularity=30),
        ])
        profile = UserProfile(liked_tags=("grip",))
        self.assertEqual(ids(recommend(index, profile=profile))[0], "liked")

    def test_history_similarity_beats_popularity(self):
        index = SearchIndex([
            make_item("past", "Trail Jacket", tags=["trail", "waterproof"], category="outdoor"),
            make_item("similar", "Rain Shell", tags=["waterproof", "rain"], category="outdoor",
                      popularity=35),
            make_item("popular", "Studio Speaker", tags=["audio"], category="audio",
                      popularity=97),
        ])
        profile = UserProfile(history_ids=("past",))
        found = recommend(index, profile=profile)
        self.assertEqual(found[0].item_id, "similar")
        self.assertIn("similar_to:past", found[0].reasons)

    def test_history_items_are_excluded(self):
        index = SearchIndex([
            make_item("past", "Trail Jacket", tags=["trail"], popularity=99),
            make_item("next", "Trail Shoes", tags=["trail"], popularity=40),
        ])
        profile = UserProfile(history_ids=("past",))
        self.assertNotIn("past", ids(recommend(index, profile=profile)))

    def test_disliked_tag_items_are_excluded(self):
        index = SearchIndex([
            make_item("leather", "Leather Boots", tags=["leather"], popularity=99),
            make_item("mesh", "Mesh Shoes", tags=["mesh"], popularity=40),
        ])
        profile = UserProfile(disliked_tags=("leather",))
        self.assertEqual(ids(recommend(index, profile=profile)), ["mesh"])

    def test_seed_item_recommends_similar_and_excludes_itself(self):
        index = SearchIndex([
            make_item("seed", "Trail Jacket", tags=["trail", "waterproof"], category="outdoor"),
            make_item("kin", "Rain Shell", tags=["waterproof"], category="outdoor", popularity=30),
            make_item("far", "Desk Lamp", tags=["desk"], category="desk", popularity=96),
        ])
        found = recommend(index, seed_item_id="seed")
        self.assertEqual(found[0].item_id, "kin")
        self.assertNotIn("seed", ids(found))

    def test_filters_apply_to_recommendation(self):
        index = SearchIndex([
            make_item("pricey", "Trail Shoes", price_cents=9000, popularity=99),
            make_item("gone", "Trail Cap", in_stock=False, popularity=98),
            make_item("local", "Trail Mug", locale="en-GB", popularity=97),
            make_item("ok", "Trail Socks", price_cents=2000, popularity=40),
        ])
        filters = Filters(max_price_cents=5000, locale="en-US")
        self.assertEqual(ids(recommend(index, filters=filters)), ["ok"])

    def test_category_diversity_in_close_field(self):
        items = [
            make_item("out-%d" % n, "Outdoor Item %d" % n, category="outdoor",
                      brand="brand-%d" % n, popularity=90 - n, quality=0.9)
            for n in range(4)
        ] + [
            make_item("kit-%d" % n, "Kitchen Item %d" % n, category="kitchen",
                      brand="kitbrand-%d" % n, popularity=85 - n, quality=0.9)
            for n in range(3)
        ]
        top = recommend(SearchIndex(items), limit=4)
        outdoor = sum(1 for r in top if r.item_id.startswith("out-"))
        self.assertLessEqual(outdoor, 2)

    def test_brand_diversity_in_close_field(self):
        items = [
            make_item("same-%d" % n, "Item Same %d" % n, category="cat-%d" % n,
                      brand="samebrand", popularity=90 - n, quality=0.9)
            for n in range(3)
        ] + [
            make_item("diff-%d" % n, "Item Diff %d" % n, category="other-%d" % n,
                      brand="diffbrand-%d" % n, popularity=86 - n, quality=0.9)
            for n in range(2)
        ]
        top = recommend(SearchIndex(items), limit=3)
        same = sum(1 for r in top if r.item_id.startswith("same-"))
        self.assertLessEqual(same, 2)

    def test_profile_change_changes_order(self):
        index = SearchIndex([
            make_item("trail-item", "Trail Shoes", tags=["trail"], popularity=60),
            make_item("audio-item", "Studio Speaker", tags=["audio"], category="audio",
                      popularity=60),
        ])
        trail_first = ids(recommend(index, profile=UserProfile(liked_tags=("trail",))))[0]
        audio_first = ids(recommend(index, profile=UserProfile(liked_tags=("audio",))))[0]
        self.assertEqual(trail_first, "trail-item")
        self.assertEqual(audio_first, "audio-item")

    def test_limit_validation_and_determinism(self):
        index = SearchIndex([make_item("one", "Trail Shoes"), make_item("two", "Trail Cap")])
        with self.assertRaises(ValueError):
            recommend(index, limit=0)
        self.assertEqual(ids(recommend(index)), ids(recommend(index)))


if __name__ == "__main__":
    unittest.main()
