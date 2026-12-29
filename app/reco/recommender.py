"""Baseline recommender. Global popularity for everyone."""


def recommend(index, profile=None, limit=10, filters=None, seed_item_id=None):
    from .models import Result

    results = [
        Result(item_id=item.id, score=float(item.popularity), reasons=("popular",))
        for item in index.items()
    ]
    results.sort(key=lambda r: (-r.score, r.item_id))
    return results[:limit]
