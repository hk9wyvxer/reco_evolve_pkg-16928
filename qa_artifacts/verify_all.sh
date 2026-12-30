#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1

python3 -B qa_artifacts/run_checks.py
python3 -B - <<'PYEOF'
import hashlib
from pathlib import Path

root = Path.cwd()
manifest = root / "qa_artifacts" / "checksums.sha256"
checked = 0
for line in manifest.read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    digest, rel = line.split("  ", 1)
    actual = hashlib.sha256((root / rel).read_bytes()).hexdigest()
    if actual != digest:
        raise SystemExit("checksum mismatch: " + rel)
    checked += 1
print("pure python checksum verify ok files=%d" % checked)
PYEOF
