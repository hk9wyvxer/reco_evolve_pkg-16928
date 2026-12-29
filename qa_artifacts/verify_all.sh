#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export PYTHONHASHSEED=0
export PYTHONDONTWRITEBYTECODE=1

python3 qa_artifacts/run_checks.py
sha256sum -c qa_artifacts/checksums.sha256 >/dev/null
echo "sha256sum -c qa_artifacts/checksums.sha256 ok"
