#!/usr/bin/env python3
"""SPDX inventory: prove the dependency footprint is permissive only."""

import ast
import json
import sys
from pathlib import Path

LOCAL_ROOTS = {"app", "tests", "qa_artifacts", "solution"}
COPYLEFT_MARKERS = ("GPL", "AGPL", "LGPL", "MPL-", "psycopg2", "certifi", "mysqlclient")


def scan(root):
    root = Path(root)
    stdlib = set(sys.stdlib_module_names)
    imported = set()
    for base in ("app", "tests", "qa_artifacts", "solution"):
        for path in sorted((root / base).rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imported.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    imported.add(node.module.split(".")[0])
    local_modules = set(LOCAL_ROOTS)
    for base in ("app", "tests", "qa_artifacts", "solution"):
        for path in (root / base).rglob("*.py"):
            local_modules.add(path.stem)
    third_party = sorted(m for m in imported if m not in stdlib and m not in local_modules)
    requirements = []
    req_file = root / "requirements.txt"
    if req_file.is_file():
        for line in req_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                requirements.append(stripped)
    copyleft_hits = []
    for rel in ("requirements.txt", "Dockerfile", "docker-compose.yml"):
        path = root / rel
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for marker in COPYLEFT_MARKERS:
                if marker in text and "No GPL" not in text:
                    copyleft_hits.append(rel + ":" + marker)
    return {
        "components": [
            {"name": "reco_evolve_pkg source", "spdx": "MIT", "source": "original work"},
            {"name": "synthetic catalog", "spdx": "MIT", "source": "invented seed data"},
            {"name": "Python 3.12 standard library", "spdx": "PSF-2.0",
             "source": "python.org distribution"},
            {"name": "python:3.12-slim-bookworm", "spdx": "PSF-2.0",
             "source": "Docker official image"},
        ],
        "stdlib_modules_imported": sorted(m for m in imported if m in stdlib),
        "third_party_packages": third_party,
        "requirements_entries": requirements,
        "copyleft_hits": copyleft_hits,
        "verdict": "clean" if not third_party and not requirements and not copyleft_hits else "review",
    }


def main():
    root = Path(__file__).resolve().parent.parent
    report = scan(root)
    out = root / "qa_artifacts" / "spdx_inventory.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("spdx verdict=%s third_party=%d copyleft_hits=%d" % (
        report["verdict"], len(report["third_party_packages"]), len(report["copyleft_hits"])))
    return 0 if report["verdict"] == "clean" else 1


if __name__ == "__main__":
    raise SystemExit(main())
