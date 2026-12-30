"""Query string codecs for profiles and hard filters.

HTTP parameters arrive as flat strings. These helpers turn them into
the typed profile and filter objects the core modules consume, with
the same normalization the catalog uses for tags.
"""

from .models import Filters, UserProfile, normalized_tag
from .validation import parse_price_ceiling


def decode_csv(raw):
    if raw is None:
        return ()
    if isinstance(raw, (list, tuple)):
        parts = []
        for chunk in raw:
            parts.extend(decode_csv(chunk))
        return tuple(parts)
    return tuple(part.strip() for part in str(raw).split(",") if part.strip())


def decode_tags(raw):
    return tuple(normalized_tag(tag) for tag in decode_csv(raw))


def encode_tag_list(tags):
    return ",".join(normalized_tag(tag) for tag in tags)


def parse_profile_params(params):
    return UserProfile(
        liked_tags=decode_tags(params.get("liked", "")),
        disliked_tags=decode_tags(params.get("disliked", "")),
        history_ids=decode_csv(params.get("history", "")),
    )


def parse_filter_params(params):
    categories = decode_csv(params.get("categories", ""))
    in_stock_raw = str(params.get("in_stock_only", "true")).strip().lower()
    return Filters(
        categories=frozenset(categories) if categories else None,
        max_price_cents=parse_price_ceiling(params.get("max_price_cents")),
        locale=(params.get("locale") or None),
        in_stock_only=in_stock_raw not in ("0", "false", "no", "off"),
        exclude_ids=frozenset(decode_csv(params.get("exclude", ""))),
    )


def profile_to_params(profile):
    params = {}
    if profile is None:
        return params
    if profile.liked_tags:
        params["liked"] = encode_tag_list(profile.liked_tags)
    if profile.disliked_tags:
        params["disliked"] = encode_tag_list(profile.disliked_tags)
    if profile.history_ids:
        params["history"] = ",".join(profile.history_ids)
    return params


def filters_to_params(filters):
    params = {}
    if filters is None:
        return params
    if filters.categories:
        params["categories"] = ",".join(sorted(filters.categories))
    if filters.max_price_cents is not None:
        params["max_price_cents"] = str(filters.max_price_cents)
    if filters.locale:
        params["locale"] = filters.locale
    if not filters.in_stock_only:
        params["in_stock_only"] = "false"
    if filters.exclude_ids:
        params["exclude"] = ",".join(sorted(filters.exclude_ids))
    return params
