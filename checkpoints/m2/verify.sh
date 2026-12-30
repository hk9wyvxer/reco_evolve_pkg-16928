#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
python3 -B - >"$TMP" 2>&1 <<'PYEOF'
from app.reco import Filters, SearchIndex, rank_search
from app.reco.models import Item

def item(item_id, title, tags=(), category="outdoor", description="plain", popularity=50.0):
    return Item(id=item_id, title=title, description=description, tags=tuple(tags),
                category=category, brand="brand-a", price_cents=5000,
                popularity=popularity, quality=0.8, freshness_days=30)

index = SearchIndex([
    item("title-hit", "Trail Shoes", popularity=40),
    item("desc-spam", "City Cap", category="apparel",
         description="trail shoes trail shoes", popularity=99),
    item("buds", "Wireless Earbuds", ["audio"], "audio"),
])
assert rank_search(index, "trail shoes")[0].item_id == "title-hit"
assert rank_search(index, "headphones")[0].item_id == "buds"
assert rank_search(index, "trail", filters=Filters(max_price_cents=1)) == []
print("m2 ranking probe ok")
PYEOF

CODE=$?
if [ "$CODE" -ne 0 ]; then
  cat "$TMP"
  echo "checkpoint verify failed"
  exit 1
fi
cat "$TMP"
echo "checkpoint verify ok"
