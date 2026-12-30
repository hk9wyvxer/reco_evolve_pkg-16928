"""Presentation joins between ranked results and catalog rows.

Ranking returns ids, scores and reason codes. Shoppers need titles,
prices and stock flags too, so the presenter enriches each result
with its catalog row without touching the ordering.
"""

from .serialization import item_to_dict, result_to_dict
from .timeutil import freshness_label


def present_result(result, item):
    row = result_to_dict(result)
    if item is not None:
        row["title"] = item.title
        row["category"] = item.category
        row["brand"] = item.brand
        row["price_cents"] = item.price_cents
        row["in_stock"] = bool(item.in_stock)
        row["freshness"] = freshness_label(item.freshness_days)
    return row


def present_results(results, items_by_id):
    return [present_result(r, items_by_id.get(r.item_id)) for r in results]


def present_page(page, items_by_id, query=""):
    return {
        "query": query,
        "results": present_results(page.results, items_by_id),
        "total": int(page.total),
        "next_offset": page.next_offset,
        "suggestion": page.suggestion,
    }


def present_item(item):
    payload = item_to_dict(item)
    payload["price_display"] = "$%d.%02d" % (item.price_cents // 100,
                                              item.price_cents % 100)
    payload["freshness"] = freshness_label(item.freshness_days)
    return payload


def present_health(health):
    return {
        "status": health.get("status", "unknown"),
        "service": health.get("service"),
        "version": health.get("version"),
        "components": health.get("components", {}),
        "catalog_items": health.get("catalog_items"),
        "checked_at": health.get("checked_at"),
    }


def reason_summary(results):
    counts = {}
    for result in results:
        for reason in result.reasons:
            head = str(reason).split(":", 1)[0]
            counts[head] = counts.get(head, 0) + 1
    return dict(sorted(counts.items()))
