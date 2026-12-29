"""Small command line probe over the discovery pipeline."""

import argparse
import json

from .catalog import seed_items
from .index import SearchIndex
from .models import Filters, UserProfile
from .pipeline import discover


def main(argv=None):
    parser = argparse.ArgumentParser(prog="reco-cli")
    parser.add_argument("--query", default="")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--liked", default="")
    args = parser.parse_args(argv)
    index = SearchIndex(seed_items())
    liked = tuple(part.strip() for part in args.liked.split(",") if part.strip())
    page = discover(
        index,
        query=args.query,
        profile=UserProfile(liked_tags=liked),
        filters=Filters(),
        limit=args.limit,
    )
    payload = {
        "query": args.query,
        "total": page.total,
        "next_offset": page.next_offset,
        "suggestion": page.suggestion,
        "results": [
            {"item_id": r.item_id, "score": round(r.score, 4), "reasons": list(r.reasons)}
            for r in page.results
        ],
    }
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
