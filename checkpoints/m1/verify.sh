#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
python3 -B - >"$TMP" 2>&1 <<'PYEOF'
from app.reco import SearchIndex, rank_search
from app.reco.models import Item
from app.reco.text import tokenize

def item(item_id, title, tags=(), category="outdoor"):
    return Item(id=item_id, title=title, description="plain", tags=tuple(tags),
                category=category, brand="brand-a", price_cents=5000,
                popularity=50.0, quality=0.8, freshness_days=30)

assert "headphone" in tokenize("The HEADPHONES for trails")
index = SearchIndex([item("one", "Trail Shoes", ["trail"])])
index.update(item("one", "Ceramic Mug", ["kitchen"], "kitchen"))
assert rank_search(index, "trail") == []
assert [r.item_id for r in rank_search(index, "ceramic")] == ["one"]
index.remove("one")
assert len(index) == 0
print("m1 index probe ok")
PYEOF

CODE=$?
if [ "$CODE" -ne 0 ]; then
  cat "$TMP"
  echo "checkpoint verify failed"
  exit 1
fi
cat "$TMP"
echo "checkpoint verify ok"
