#!/bin/sh
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
python3 -B - >"$TMP" 2>&1 <<'PYEOF'
from app.reco import SearchIndex, UserProfile, recommend
from app.reco.models import Item

def item(item_id, title, tags=(), category="outdoor", popularity=50.0):
    return Item(id=item_id, title=title, description="plain", tags=tuple(tags),
                category=category, brand="brand-a", price_cents=5000,
                popularity=popularity, quality=0.8, freshness_days=30)

index = SearchIndex([
    item("past", "Trail Jacket", ["trail", "waterproof"]),
    item("similar", "Rain Shell", ["waterproof", "rain"], popularity=35),
    item("popular", "Studio Speaker", ["audio"], "audio", 97),
])
found = recommend(index, profile=UserProfile(history_ids=("past",)))
assert found[0].item_id == "similar"
assert "past" not in [r.item_id for r in found]
print("m3 recommend probe ok")
PYEOF

CODE=$?
if [ "$CODE" -ne 0 ]; then
  cat "$TMP"
  echo "checkpoint verify failed"
  exit 1
fi
cat "$TMP"
echo "checkpoint verify ok"
