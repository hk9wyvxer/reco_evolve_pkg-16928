"""Shared factories for behavior tests. No implementation imports here."""

from app.reco.models import Item


def make_item(item_id, title, tags=(), category="outdoor", description="plain item",
              popularity=50.0, quality=0.8, freshness_days=30, price_cents=5000,
              in_stock=True, locale="global", brand="brand-a"):
    return Item(
        id=item_id,
        title=title,
        description=description,
        tags=tuple(tags),
        category=category,
        brand=brand,
        price_cents=price_cents,
        popularity=popularity,
        quality=quality,
        freshness_days=freshness_days,
        in_stock=in_stock,
        locale=locale,
    )


def ids(results):
    return [r.item_id for r in results]
