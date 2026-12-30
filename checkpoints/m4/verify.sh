#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
python3 -B qa_artifacts/compliance_scan.py --check-only >"$TMP" 2>&1
CODE=$?
if [ "$CODE" -ne 0 ]; then
  cat "$TMP"
  echo "compliance scan failed"
  exit 1
fi
python3 -B - >>"$TMP" 2>&1 <<'PYEOF'
from app.reco import SearchIndex, discover, suggest_query
from app.reco.models import Item

def item(item_id, title, tags=(), category="outdoor", brand="brand-a", popularity=50.0):
    return Item(id=item_id, title=title, description="plain", tags=tuple(tags),
                category=category, brand=brand, price_cents=5000,
                popularity=popularity, quality=0.8, freshness_days=30)

items = [item("trail-%d" % n, "Trail Item %d" % n, ["trail"],
              brand="brand-%d" % n, popularity=90 - n) for n in range(5)]
items.append(item("jacket", "Waterproof Jacket", ["rain"], "apparel"))
index = SearchIndex(items)
page = discover(index, query="trail", limit=2, offset=2)
assert page.total == 5 and page.next_offset == 4
assert suggest_query(index, "waterprof jacket") == "waterproof jacket"
assert discover(index, query="", limit=2).total >= 5
print("m4 pipeline probe ok")
PYEOF

CODE=$?
if [ "$CODE" -ne 0 ]; then
  cat "$TMP"
  echo "checkpoint verify failed"
  exit 1
fi
cat "$TMP"
echo "checkpoint verify ok"
