import math
import unittest

from app.reco import Filters, SearchIndex, UserProfile, rank_search
from app.reco.text import tokenize
from tests.helpers import ids, make_item


class TokenizeTests(unittest.TestCase):
    def test_stopwords_punctuation_and_plurals(self):
        terms = tokenize("The Waterproof HEADPHONES, for the trails!")
        self.assertIn("waterproof", terms)
        self.assertIn("headphone", terms)
        self.assertIn("trail", terms)
        self.assertNotIn("the", terms)
        self.assertNotIn("for", terms)

    def test_verb_forms_normalize(self):
        self.assertIn("run", tokenize("running shoes"))
        self.assertIn("shoe", tokenize("running shoes"))


class RankingTests(unittest.TestCase):
    def test_synonym_query_finds_earbuds(self):
        index = SearchIndex([
            make_item("buds", "Wireless Earbuds", tags=["audio", "earbuds"], category="audio"),
            make_item("mug", "Ceramic Mug", tags=["kitchen"], category="kitchen"),
        ])
        self.assertEqual(ids(rank_search(index, "headphones"))[0], "buds")

    def test_title_beats_description_spam(self):
        index = SearchIndex([
            make_item("title-hit", "Trail Shoes", category="apparel", popularity=40),
            make_item("desc-spam", "City Cap", category="apparel",
                      description="trail trail trail trail",
                      popularity=99, quality=1.0, freshness_days=1),
        ])
        self.assertEqual(ids(rank_search(index, "trail"))[0], "title-hit")

    def test_tag_beats_description_mention(self):
        index = SearchIndex([
            make_item("tagged", "Everyday Jacket", tags=["waterproof"]),
            make_item("mentioned", "Everyday Coat", description="waterproof waterproof waterproof"),
        ])
        self.assertEqual(ids(rank_search(index, "waterproof"))[0], "tagged")

    def test_phrase_bonus_orders_exact_phrase_first(self):
        index = SearchIndex([
            make_item("a-scrambled", "Running Trail Shoes", tags=["trail", "running"]),
            make_item("z-phrase", "Trail Running Shoes", tags=["trail", "running"]),
        ])
        self.assertEqual(ids(rank_search(index, "trail running"))[0], "z-phrase")

    def test_prefix_match(self):
        index = SearchIndex([
            make_item("jacket", "Waterproof Jacket"),
            make_item("mug", "Ceramic Mug", category="kitchen"),
        ])
        self.assertEqual(ids(rank_search(index, "waterp")), ["jacket"])

    def test_popularity_does_not_dominate_relevance(self):
        index = SearchIndex([
            make_item("relevant", "Trail Shoes", popularity=5, quality=0.5, freshness_days=80),
            make_item("weak", "City Cap", category="apparel", description="trail",
                      popularity=100, quality=1.0, freshness_days=0),
        ])
        self.assertEqual(ids(rank_search(index, "trail"))[0], "relevant")

    def test_quality_breaks_relevance_tie(self):
        index = SearchIndex([
            make_item("a-low-q", "Trail Shoes", quality=0.4),
            make_item("z-high-q", "Trail Shoes", quality=0.99),
        ])
        self.assertEqual(ids(rank_search(index, "trail shoes"))[0], "z-high-q")

    def test_freshness_breaks_relevance_tie(self):
        index = SearchIndex([
            make_item("a-stale", "Trail Shoes", freshness_days=85),
            make_item("z-fresh", "Trail Shoes", freshness_days=2),
        ])
        self.assertEqual(ids(rank_search(index, "trail shoes"))[0], "z-fresh")

    def test_popularity_breaks_relevance_tie(self):
        index = SearchIndex([
            make_item("a-quiet", "Trail Shoes", popularity=10),
            make_item("z-loud", "Trail Shoes", popularity=95),
        ])
        self.assertEqual(ids(rank_search(index, "trail shoes"))[0], "z-loud")

    def test_deterministic_tie_break_by_id(self):
        index = SearchIndex([
            make_item("b-item", "Trail Shoes"),
            make_item("a-item", "Trail Shoes"),
        ])
        first = ids(rank_search(index, "trail shoes"))
        second = ids(rank_search(index, "trail shoes"))
        self.assertEqual(first, ["a-item", "b-item"])
        self.assertEqual(first, second)

    def test_liked_tag_boosts_search(self):
        index = SearchIndex([
            make_item("plain", "Trail Shoes", tags=["trail"]),
            make_item("liked", "Trail Shoes", tags=["trail", "grip"]),
        ])
        profile = UserProfile(liked_tags=("grip",))
        self.assertEqual(ids(rank_search(index, "trail shoes", profile=profile))[0], "liked")

    def test_disliked_tag_demotes_but_keeps_search_result(self):
        index = SearchIndex([
            make_item("disliked", "Trail Shoes", tags=["trail", "leather"]),
            make_item("plain", "Trail Shoes", tags=["trail"]),
        ])
        profile = UserProfile(disliked_tags=("leather",))
        found = ids(rank_search(index, "trail shoes", profile=profile))
        self.assertEqual(found, ["plain", "disliked"])

    def test_reasons_name_matched_fields(self):
        index = SearchIndex([
            make_item("jacket", "Waterproof Jacket", tags=["rain"], popularity=90),
        ])
        result = rank_search(index, "waterproof rain")[0]
        joined = " ".join(result.reasons)
        self.assertIn("matched:title:waterproof", joined)
        self.assertIn("matched:tag:rain", joined)

    def test_scores_finite_and_descending(self):
        index = SearchIndex([
            make_item("one", "Trail Shoes", tags=["trail"]),
            make_item("two", "Trail Cap", description="shoes"),
            make_item("three", "City Shoes", category="apparel"),
        ])
        results = rank_search(index, "trail shoes")
        scores = [r.score for r in results]
        self.assertTrue(all(math.isfinite(s) for s in scores))
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_empty_and_stopword_query_return_empty(self):
        index = SearchIndex([make_item("one", "Trail Shoes")])
        self.assertEqual(rank_search(index, ""), [])
        self.assertEqual(rank_search(index, "the and for"), [])

    def test_no_match_returns_empty(self):
        index = SearchIndex([make_item("one", "Trail Shoes")])
        self.assertEqual(rank_search(index, "submarine"), [])

    def test_limit_validation(self):
        index = SearchIndex([make_item("one", "Trail Shoes")])
        with self.assertRaises(ValueError):
            rank_search(index, "trail", limit=0)


class SearchFilterTests(unittest.TestCase):
    def setUp(self):
        self.index = SearchIndex([
            make_item("cheap", "Trail Shoes", price_cents=5000),
            make_item("pricey", "Trail Shoes", price_cents=5001),
            make_item("gone", "Trail Shoes", in_stock=False),
            make_item("local", "Trail Shoes", locale="en-GB"),
            make_item("other-cat", "Trail Shoes", category="apparel"),
        ])

    def test_max_price_is_inclusive(self):
        found = ids(rank_search(self.index, "trail", filters=Filters(max_price_cents=5000)))
        self.assertIn("cheap", found)
        self.assertNotIn("pricey", found)

    def test_out_of_stock_excluded_by_default(self):
        found = ids(rank_search(self.index, "trail"))
        self.assertNotIn("gone", found)

    def test_out_of_stock_included_when_filter_relaxed(self):
        found = ids(rank_search(self.index, "trail", filters=Filters(in_stock_only=False)))
        self.assertIn("gone", found)

    def test_locale_filter_keeps_global_items(self):
        found = ids(rank_search(self.index, "trail", filters=Filters(locale="en-US")))
        self.assertIn("cheap", found)
        self.assertNotIn("local", found)

    def test_category_filter(self):
        found = ids(rank_search(self.index, "trail", filters=Filters(categories=frozenset({"outdoor"}))))
        self.assertIn("cheap", found)
        self.assertNotIn("other-cat", found)

    def test_exclude_ids_filter(self):
        found = ids(rank_search(self.index, "trail", filters=Filters(exclude_ids=frozenset({"cheap"}))))
        self.assertNotIn("cheap", found)


if __name__ == "__main__":
    unittest.main()
