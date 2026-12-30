"""Wire shapes for items, results and pages.

Keeping every JSON conversion in one module means the HTTP transport,
the CLI probe and the cache payloads all agree byte for byte on field
names, rounding and ordering.
"""

import json

from .errors import ValidationError


def dumps_canonical(payload):
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def loads_object(raw):
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    try:
        value = json.loads(raw or "{}")
    except ValueError as exc:
        raise ValidationError("body is not valid JSON", detail=str(exc))
    if not isinstance(value, dict):
        raise ValidationError("body must be a JSON object")
    return value


def item_to_dict(item):
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "tags": list(item.tags),
        "category": item.category,
        "brand": item.brand,
        "price_cents": item.price_cents,
        "popularity": item.popularity,
        "quality": item.quality,
        "freshness_days": item.freshness_days,
        "in_stock": bool(item.in_stock),
        "locale": item.locale,
    }


def result_to_dict(result):
    return {
        "item_id": result.item_id,
        "score": round(float(result.score), 6),
        "reasons": [str(reason) for reason in result.reasons],
    }


def page_to_dict(page):
    return {
        "results": [result_to_dict(r) for r in page.results],
        "total": int(page.total),
        "next_offset": page.next_offset,
        "suggestion": page.suggestion,
    }


def results_to_list(results):
    return [result_to_dict(r) for r in results]


def encode_cache_payload(payload):
    return dumps_canonical({"v": 3, "payload": payload})


def decode_cache_payload(raw):
    if raw is None:
        return None
    if isinstance(raw, (bytes, bytearray)):
        raw = raw.decode("utf-8")
    try:
        envelope = json.loads(raw)
    except ValueError:
        return None
    if isinstance(envelope, dict) and envelope.get("v") == 3:
        return envelope.get("payload")
    return None
