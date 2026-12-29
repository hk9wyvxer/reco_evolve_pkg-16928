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

PATCH_FILE="$SCRIPT_DIR/reference.patch"
if [ ! -f "$PATCH_FILE" ] && [ -f "$ROOT/solution/reference.patch" ]; then
  PATCH_FILE="$ROOT/solution/reference.patch"
fi

cd "$ROOT"
if command -v git >/dev/null 2>&1 && git apply --check "$PATCH_FILE" 2>/dev/null; then
  git apply "$PATCH_FILE"
elif command -v patch >/dev/null 2>&1; then
  patch -p1 < "$PATCH_FILE"
else
  python3 "$SCRIPT_DIR/apply_patch.py" "$ROOT" "$PATCH_FILE"
fi

python3 -m app.reco.cli --query "waterproof trail" >/dev/null
echo "reference solution applied"
