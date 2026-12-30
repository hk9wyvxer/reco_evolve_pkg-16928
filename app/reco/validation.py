"""Input guard rails for queries, paging and event payloads.

The ranking core trusts its arguments, so every value that arrives
over HTTP or from a fixture file passes through these checks first.
Bounds are generous for real shoppers and tight enough to keep a
malformed request from turning into an unbounded scan.
"""

from .errors import ValidationError, require

MAX_QUERY_CHARS = 240
MAX_LIMIT = 100
MAX_OFFSET = 100000
EVENT_KINDS = ("search", "recommend", "discover", "click", "view", "purchase")


def clean_query(raw):
    if raw is None:
        return ""
    text = " ".join(str(raw).split())
    require(len(text) <= MAX_QUERY_CHARS, "query too long",
            detail={"max_chars": MAX_QUERY_CHARS})
    return text


def parse_limit(raw, default=10):
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError("limit must be an integer", detail={"limit": str(raw)})
    require(1 <= value <= MAX_LIMIT, "limit out of range",
            detail={"min": 1, "max": MAX_LIMIT})
    return value


def parse_offset(raw, default=0):
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError("offset must be an integer", detail={"offset": str(raw)})
    require(0 <= value <= MAX_OFFSET, "offset out of range",
            detail={"min": 0, "max": MAX_OFFSET})
    return value


def parse_price_ceiling(raw):
    if raw is None or raw == "":
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValidationError("max_price_cents must be an integer")
    require(value >= 0, "max_price_cents must not be negative")
    return value


def clean_marker(raw):
    marker = str(raw or "").strip()
    require(0 < len(marker) <= 120, "marker length out of range")
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
    require(all(ch in allowed for ch in marker), "marker has unsafe characters")
    return marker


def validate_event_payload(payload):
    require(isinstance(payload, dict), "event body must be a JSON object")
    kind = str(payload.get("kind", "search")).strip().lower()
    require(kind in EVENT_KINDS, "unknown event kind", detail={"kind": kind})
    marker = clean_marker(payload.get("marker", ""))
    query = clean_query(payload.get("query", ""))
    item_id = str(payload.get("item_id", "")).strip()
    require(len(item_id) <= 80, "item_id too long")
    return {"kind": kind, "marker": marker, "query": query, "item_id": item_id}


def validate_catalog_row(row):
    fields = ("id", "title", "description", "tags", "category", "brand",
              "price_cents", "popularity", "quality", "freshness_days")
    for field in fields:
        require(field in row, "catalog row missing field", detail={"field": field})
    require(isinstance(row["tags"], list), "catalog tags must be a list")
    require(int(row["price_cents"]) >= 0, "catalog price must not be negative")
    return True
