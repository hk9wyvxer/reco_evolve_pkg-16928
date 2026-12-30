"""Aggregate views over the seed catalog for seeding and health.

Counts here feed the Redis seed keys and the operator summary, so
they are computed from the loaded items rather than hard coded.
"""

from collections import Counter


def category_counts(items):
    return dict(sorted(Counter(item.category for item in items).items()))


def brand_counts(items):
    return dict(sorted(Counter(item.brand for item in items).items()))


def tag_counts(items):
    counter = Counter()
    for item in items:
        counter.update(item.tags)
    return dict(sorted(counter.items()))


def top_tags(items, limit=8):
    ranked = sorted(tag_counts(items).items(), key=lambda kv: (-kv[1], kv[0]))
    return [tag for tag, _count in ranked[:limit]]


def price_band(items):
    prices = [item.price_cents for item in items]
    if not prices:
        return {"min_cents": 0, "max_cents": 0, "avg_cents": 0}
    return {"min_cents": min(prices), "max_cents": max(prices),
            "avg_cents": round(sum(prices) / len(prices))}


def stock_summary(items):
    in_stock = sum(1 for item in items if item.in_stock)
    return {"total": len(items), "in_stock": in_stock,
            "out_of_stock": len(items) - in_stock}


def locale_counts(items):
    return dict(sorted(Counter(item.locale for item in items).items()))


def summarize(items):
    items = list(items)
    return {
        "items": len(items),
        "tag_rows": sum(len(item.tags) for item in items),
        "categories": category_counts(items),
        "brands": brand_counts(items),
        "locales": locale_counts(items),
        "stock": stock_summary(items),
        "price": price_band(items),
        "top_tags": top_tags(items),
    }
