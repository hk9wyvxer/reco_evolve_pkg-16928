#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -d "$SCRIPT_DIR/../app/reco" ]; then
  ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
elif [ -d "/workspace/app/reco" ]; then
  ROOT="/workspace"
elif [ -d "./app/reco" ]; then
  ROOT="$(pwd)"
else
  echo "cannot locate app workspace" >&2
  exit 1
fi

PATCH_NAME="reference.patch"
if [ "${ALT:-0}" = "1" ]; then
  PATCH_NAME="alt_impl.patch"
fi

PATCH_FILE="$SCRIPT_DIR/$PATCH_NAME"
if [ ! -f "$PATCH_FILE" ] && [ -f "$ROOT/solution/$PATCH_NAME" ]; then
  PATCH_FILE="$ROOT/solution/$PATCH_NAME"
fi

APPLIER="$SCRIPT_DIR/apply_patch.py"
if [ ! -f "$APPLIER" ] && [ -f "$ROOT/solution/apply_patch.py" ]; then
  APPLIER="$ROOT/solution/apply_patch.py"
fi

cd "$ROOT"
# Pure Python unified diff application: the slim container has no
# external patch tooling, and none is needed.
python3 -B "$APPLIER" "$ROOT" "$PATCH_FILE"

python3 -B -m app.reco.cli --query "waterproof trail" >/dev/null
echo "$PATCH_NAME applied"
