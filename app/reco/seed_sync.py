"""Idempotent seed synchronization into Postgres and Redis.

Boot runs this once: the catalog mirror is upserted in one
transaction and the seed cache keys are rewritten with a fresh TTL.
Running it again, as a verify rerun does, converges to the same
rows and keys instead of duplicating them.
"""

import json
from pathlib import Path

from .catalog_stats import summarize
from .errors import require


def load_seed_manifest(fixtures_dir):
    path = Path(fixtures_dir) / "seed_manifest.json"
    if not path.is_file():
        return {"catalog_items": None, "tag_rows": None, "source": "absent"}
    data = json.loads(path.read_text(encoding="utf-8"))
    data["source"] = "fixtures/seed_manifest.json"
    return data


def load_service_contract(fixtures_dir):
    path = Path(fixtures_dir) / "service_contract.json"
    if not path.is_file():
        return {"endpoints": [], "source": "absent"}
    data = json.loads(path.read_text(encoding="utf-8"))
    data["source"] = "fixtures/service_contract.json"
    return data


def check_manifest(manifest, summary):
    expected_items = manifest.get("catalog_items")
    if expected_items is not None:
        require(summary["items"] == expected_items,
                "seed manifest item count mismatch",
                detail={"expected": expected_items, "actual": summary["items"]})
    expected_tags = manifest.get("tag_rows")
    if expected_tags is not None:
        require(summary["tag_rows"] == expected_tags,
                "seed manifest tag count mismatch",
                detail={"expected": expected_tags, "actual": summary["tag_rows"]})
    return True


def sync_seed(items, pg_store, cache, fixtures_dir="fixtures"):
    items = list(items)
    summary = summarize(items)
    manifest = load_seed_manifest(fixtures_dir)
    check_manifest(manifest, summary)
    pg_outcome = pg_store.sync_catalog(items)
    cache_outcome = cache.seed_catalog(summary)
    return {
        "summary": summary,
        "manifest": manifest,
        "postgres": pg_outcome,
        "redis": cache_outcome,
    }


def verify_seed_counts(pg_store, summary):
    counts = pg_store.counts()
    return {
        "counts": counts,
        "items_match": counts.get("items") == summary["items"],
        "tags_match": counts.get("tag_rows") == summary["tag_rows"],
    }
