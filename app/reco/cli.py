"""Small command line probe over the discovery pipeline."""

import argparse
import json

from .catalog import seed_items
from .index import SearchIndex
from .models import Filters, UserProfile
from .pipeline import discover


def render_probe(query="", limit=5, liked=()):
    """Run one discovery probe and return the JSON shaped payload."""
    index = SearchIndex(seed_items())
    page = discover(
        index,
        query=query,
        profile=UserProfile(liked_tags=tuple(liked)),
        filters=Filters(),
        limit=limit,
    )
    return {
        "query": query,
        "total": page.total,
        "next_offset": page.next_offset,
        "suggestion": page.suggestion,
        "results": [
            {"item_id": r.item_id, "score": round(r.score, 4),
             "reasons": list(r.reasons)}
            for r in page.results
        ],
    }


def build_parser():
    parser = argparse.ArgumentParser(prog="reco-cli")
    parser.add_argument("--query", default="")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--liked", default="")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    liked = tuple(part.strip() for part in args.liked.split(",") if part.strip())
    payload = render_probe(query=args.query, limit=args.limit, liked=liked)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
