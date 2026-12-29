#!/usr/bin/env python3
"""Negative controls: plausible wrong solutions must fail the suite."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutation_runner import apply_patch, copy_tree, run_suite  # noqa: E402

CONTROLS = [
    ("popularity_only", "returns global popularity for every query and profile"),
    ("hardcoded_seed", "memorizes a fixed seed ordering regardless of input"),
    ("search_only_partial", "evolves search only, leaves recommendation and discovery naive"),
    ("title_exact_only", "exact title words with filters, no synonyms tags or personalization"),
]


def run_negative_controls(root):
    root = Path(root)
    outcomes = []
    with tempfile.TemporaryDirectory(prefix="reco-negative-") as tmp:
        for name, description in CONTROLS:
            tree = Path(tmp) / name
            copy_tree(root, tree)
            apply_patch(tree, tree / "qa_artifacts" / "negative" / (name + ".patch"))
            result = run_suite(tree)
            outcomes.append({
                "name": name,
                "description": description,
                "exit_code": result["exit_code"],
                "tests_ran": result["tests_ran"],
                "failing_tests": result["failures"] + result["errors"],
                "verdict": "REJECTED" if result["exit_code"] != 0 else "ACCEPTED",
            })
    return outcomes


def main():
    root = Path(__file__).resolve().parent.parent
    outcomes = run_negative_controls(root)
    for outcome in outcomes:
        print("%s exit=%d failing=%d %s" % (
            outcome["name"], outcome["exit_code"],
            outcome["failing_tests"], outcome["verdict"]))
    return 0 if all(o["verdict"] == "REJECTED" for o in outcomes) else 1


if __name__ == "__main__":
    raise SystemExit(main())
