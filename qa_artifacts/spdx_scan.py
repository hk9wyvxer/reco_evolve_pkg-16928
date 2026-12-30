#!/usr/bin/env python3
"""SPDX inventory from requirements.lock plus imported modules.

Direct and transitive dependencies are declared with their SPDX
identifiers. The verdict is clean only when every lock entry is a
known permissive component and no copyleft marker appears.
"""

import ast
import json
import sys
from pathlib import Path

KNOWN_COMPONENTS = {
    "pg8000": {"spdx": "BSD-3-Clause", "kind": "direct",
               "source": "PostgreSQL driver pinned in requirements.lock"},
    "redis": {"spdx": "MIT", "kind": "direct",
              "source": "Redis client pinned in requirements.lock"},
    "python-dateutil": {"spdx": "Apache-2.0 OR BSD-3-Clause",
                        "kind": "transitive",
                        "source": "dependency of pg8000"},
    "scramp": {"spdx": "MIT-0", "kind": "transitive",
               "source": "dependency of pg8000"},
    "asn1crypto": {"spdx": "MIT", "kind": "transitive",
                   "source": "dependency of scramp"},
    "six": {"spdx": "MIT", "kind": "transitive",
            "source": "dependency of python-dateutil"},
}
COPYLEFT_SPDX = ("GPL", "AGPL", "LGPL")


def parse_lock(root):
    entries = []
    lock = Path(root) / "requirements.lock"
    if lock.is_file():
        for line in lock.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                name, _, version = stripped.partition("==")
                entries.append({"name": name, "version": version,
                                "pin": stripped})
    return entries


def imported_roots(root):
    imported = set()
    for base in ("app", "tests", "qa_artifacts", "solution"):
        folder = Path(root) / base
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imported.add(alias.name.split(".")[0])
                elif isinstance(node, ast.ImportFrom) and node.level == 0 \
                        and node.module:
                    imported.add(node.module.split(".")[0])
    return imported


def scan(root):
    root = Path(root)
    entries = parse_lock(root)
    components = [
        {"name": "reco_evolve_pkg source", "spdx": "MIT",
         "kind": "original", "source": "original work"},
        {"name": "synthetic catalog", "spdx": "MIT",
         "kind": "original", "source": "invented seed data"},
        {"name": "Python 3.12 standard library", "spdx": "PSF-2.0",
         "kind": "platform", "source": "python.org distribution"},
        {"name": "python:3.12-slim image", "spdx": "PSF-2.0",
         "kind": "platform", "source": "Docker official image"},
        {"name": "postgres:16.4-alpine image", "spdx": "PostgreSQL",
         "kind": "platform", "source": "Docker official image"},
        {"name": "redis:7.2-alpine image", "spdx": "BSD-3-Clause",
         "kind": "platform", "source": "Docker official image"},
    ]
    unknown = []
    for entry in entries:
        known = KNOWN_COMPONENTS.get(entry["name"])
        if known is None:
            unknown.append(entry["pin"])
            components.append({"name": entry["name"], "spdx": "unknown",
                               "kind": "unknown",
                               "version": entry["version"],
                               "source": "requirements.lock"})
        else:
            components.append({"name": entry["name"], "spdx": known["spdx"],
                               "kind": known["kind"],
                               "version": entry["version"],
                               "source": known["source"]})
    copyleft_hits = [c["name"] for c in components
                     if any(marker in c["spdx"] for marker in COPYLEFT_SPDX)]
    imported = imported_roots(root)
    stdlib = set(sys.stdlib_module_names)
    third_party = sorted(m for m in imported
                         if m not in stdlib
                         and m not in ("app", "tests", "qa_artifacts",
                                       "solution", "milestone_replay",
                                       "mutation_runner",
                                       "negative_controls", "spdx_scan",
                                       "compliance_scan", "helpers"))
    clean = bool(entries) and not unknown and not copyleft_hits
    return {
        "components": components,
        "requirements_entries": [entry["pin"] for entry in entries],
        "direct_dependencies": [c["name"] for c in components
                                if c["kind"] == "direct"],
        "transitive_dependencies": [c["name"] for c in components
                                    if c["kind"] == "transitive"],
        "stdlib_modules_imported": sorted(m for m in imported if m in stdlib),
        "third_party_packages": third_party,
        "copyleft_hits": copyleft_hits,
        "unknown_entries": unknown,
        "verdict": "clean" if clean else "review",
    }


def main():
    root = Path(__file__).resolve().parent.parent
    report = scan(root)
    out = root / "qa_artifacts" / "spdx_inventory.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    print("spdx verdict=%s entries=%d copyleft_hits=%d" % (
        report["verdict"], len(report["requirements_entries"]),
        len(report["copyleft_hits"])))
    return 0 if report["verdict"] == "clean" else 1


if __name__ == "__main__":
    raise SystemExit(main())
