"""Shared data model for search, recommendation and discovery.

These types are the stable contract between modules. The evolution
task changes behavior inside the other modules, not these shapes.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    description: str
    tags: tuple
    category: str
    brand: str
    price_cents: int
    popularity: float
    quality: float
    freshness_days: int
    in_stock: bool = True
    locale: str = "global"


@dataclass(frozen=True)
class UserProfile:
    liked_tags: tuple = ()
    disliked_tags: tuple = ()
    history_ids: tuple = ()


@dataclass(frozen=True)
class Filters:
    categories: frozenset = None
    max_price_cents: int = None
    locale: str = None
    in_stock_only: bool = True
    exclude_ids: frozenset = field(default_factory=frozenset)


@dataclass(frozen=True)
class Result:
    item_id: str
    score: float
    reasons: tuple = ()


@dataclass(frozen=True)
class Page:
    results: tuple
    total: int
    next_offset: int = None
    suggestion: str = None


def normalized_tag(tag):
    return str(tag).strip().lower().replace("-", "_").replace(" ", "_")


def item_tags(item):
    return {normalized_tag(tag) for tag in item.tags}


def passes_filters(item, filters):
    """Hard filter gate shared by every module. Filters are not hints."""
    if filters is None:
        filters = Filters()
    if filters.in_stock_only and not item.in_stock:
        return False
    if filters.categories is not None and item.category not in filters.categories:
        return False
    if filters.max_price_cents is not None and item.price_cents > filters.max_price_cents:
        return False
    if filters.locale is not None and item.locale not in (filters.locale, "global"):
        return False
    if item.id in (filters.exclude_ids or frozenset()):
        return False
    return True
