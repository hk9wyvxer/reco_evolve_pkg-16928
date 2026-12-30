"""Deterministic synthetic seed catalog loader."""

import json
from pathlib import Path

from .models import Item

_DATA = Path(__file__).resolve().parent.parent / "data" / "catalog.json"


def seed_items():
    rows = json.loads(_DATA.read_text(encoding="utf-8"))
    items = []
    for row in rows:
        items.append(
            Item(
                id=row["id"],
                title=row["title"],
                description=row["description"],
                tags=tuple(row["tags"]),
                category=row["category"],
                brand=row["brand"],
                price_cents=int(row["price_cents"]),
                popularity=float(row["popularity"]),
                quality=float(row["quality"]),
                freshness_days=int(row["freshness_days"]),
                in_stock=bool(row["in_stock"]),
                locale=row["locale"],
            )
        )
    return items


def items_by_id(items):
    return {item.id: item for item in items}


def catalog_categories(items):
    return sorted({item.category for item in items})


def catalog_brands(items):
    return sorted({item.brand for item in items})


def find_item(items, item_id):
    for item in items:
        if item.id == item_id:
            return item
    return None
