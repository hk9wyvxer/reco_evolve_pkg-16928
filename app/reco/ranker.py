"""Baseline ranker. Exact title match, then popularity. Nothing else."""

from .text import tokenize


def rank_search(index, query, profile=None, filters=None, limit=10):
    from .models import Result

    terms = tokenize(query)
    if not terms:
        return []
    results = []
    for item_id in index.candidate_ids(terms):
        item = index.get(item_id)
        results.append(
            Result(
                item_id=item.id,
                score=float(item.popularity),
                reasons=("matched:title:" + terms[0],),
            )
        )
    results.sort(key=lambda r: (-r.score, r.item_id))
    return results[:limit]
