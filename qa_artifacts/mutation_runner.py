#!/usr/bin/env python3
"""Semantic mutation testing against the reference implementation.

Each mutant is one targeted change to a copy of the reference tree.
A mutant is killed when the behavior suite fails on it. The report is
deterministic: no timestamps, no durations.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# id, file, old text, new text, plain description
MUTANTS = [
    ("title-weight", "app/reco/ranker.py", "TITLE_WEIGHT = 5.0", "TITLE_WEIGHT = 0.5",
     "title matches lose their field strength"),
    ("tag-weight", "app/reco/ranker.py", "TAG_WEIGHT = 3.5", "TAG_WEIGHT = 0.2",
     "tag matches lose their field strength"),
    ("description-weight", "app/reco/ranker.py", "DESCRIPTION_WEIGHT = 1.0",
     "DESCRIPTION_WEIGHT = 6.0", "description spam outranks title matches"),
    ("phrase-bonus", "app/reco/ranker.py", "PHRASE_TITLE_BONUS = 4.0",
     "PHRASE_TITLE_BONUS = 0.0", "exact title phrase earns nothing"),
    ("prefix-factor", "app/reco/ranker.py", "PREFIX_FACTOR = 0.45", "PREFIX_FACTOR = 0.0",
     "prefix queries stop matching"),
    ("synonym-factor", "app/reco/ranker.py", "SYNONYM_FACTOR = 0.85", "SYNONYM_FACTOR = 0.0",
     "synonym matches score zero"),
    ("popularity-weight", "app/reco/ranker.py", "POPULARITY_WEIGHT = 0.6",
     "POPULARITY_WEIGHT = 6.0", "popularity dominates relevance"),
    ("quality-weight", "app/reco/ranker.py", "QUALITY_WEIGHT = 0.5", "QUALITY_WEIGHT = 0.0",
     "quality stops breaking ties"),
    ("freshness-weight", "app/reco/ranker.py", "FRESHNESS_WEIGHT = 0.3",
     "FRESHNESS_WEIGHT = 0.0", "freshness stops breaking ties"),
    ("liked-tag-bonus", "app/reco/ranker.py", "LIKED_TAG_BONUS = 0.8",
     "LIKED_TAG_BONUS = -0.8", "liked tags demote search results"),
    ("disliked-tag-penalty", "app/reco/ranker.py", "DISLIKED_TAG_PENALTY = 2.5",
     "DISLIKED_TAG_PENALTY = -2.5", "disliked tags boost search results"),
    ("stopwords", "app/reco/text.py",
     '"a an the and or of for to in on with by at from is are be this that it its as"',
     '"zzz"', "stopwords stay in the token stream"),
    ("plural-stemming", "app/reco/text.py", "token = token[:-1]", "token = token",
     "plural query terms stop matching singular forms"),
    ("synonym-expansion", "app/reco/text.py",
     "canonical = _SYNONYM_CANONICAL.get(term)", "canonical = None",
     "synonym canonical terms are never indexed"),
    ("index-remove", "app/reco/index.py", "del self._items[item_id]", "pass",
     "removed items stay in the index"),
    ("index-update", "app/reco/index.py", "self._reindex_item(item)", "pass",
     "updated items keep stale vocabulary"),
    ("price-filter", "app/reco/models.py",
     "item.price_cents > filters.max_price_cents",
     "item.price_cents < filters.max_price_cents", "price ceiling inverts"),
    ("stock-filter", "app/reco/models.py",
     "if filters.in_stock_only and not item.in_stock:",
     "if False and not item.in_stock:", "out of stock items leak through"),
    ("locale-filter", "app/reco/models.py",
     "if filters.locale is not None and item.locale not in",
     "if False and item.locale not in", "locale filter is ignored"),
    ("category-filter", "app/reco/models.py",
     "if filters.categories is not None and item.category not in filters.categories:",
     "if False and item.category not in filters.categories:",
     "category filter is ignored"),
    ("exclude-filter", "app/reco/models.py",
     "if item.id in (filters.exclude_ids or frozenset()):", "if False:",
     "excluded ids leak through"),
    ("category-diversity", "app/reco/recommender.py", "CATEGORY_PENALTY = 1.2",
     "CATEGORY_PENALTY = 0.0", "one category fills the top results"),
    ("brand-diversity", "app/reco/recommender.py", "BRAND_PENALTY = 0.8",
     "BRAND_PENALTY = 0.0", "one brand fills the top results"),
    ("history-exclusion", "app/reco/recommender.py",
     "if item.id in profile.history_ids:", "if False:",
     "already seen items are recommended again"),
    ("disliked-exclusion", "app/reco/recommender.py", "if tags & disliked:",
     "if False:", "disliked tag items are recommended"),
    ("liked-recommend-weight", "app/reco/recommender.py", "LIKED_TAG_WEIGHT = 2.0",
     "LIKED_TAG_WEIGHT = 0.0", "liked tags stop shaping recommendations"),
    ("history-similarity", "app/reco/recommender.py",
     "score += min(history_bonus, 6.0)", "score += min(history_bonus, 0.0)",
     "history similarity earns nothing"),
    ("cold-popularity", "app/reco/recommender.py", "COLD_POPULARITY_WEIGHT = 0.9",
     "COLD_POPULARITY_WEIGHT = 0.0", "cold start ignores popularity"),
    ("seed-similarity", "app/reco/recommender.py", "        if seed is not None:\n",
     "        if False:\n", "seed similarity earns nothing"),
    ("pagination-offset", "app/reco/pipeline.py", "ranked[offset:offset + limit]",
     "ranked[0:limit]", "every page repeats the first page"),
    ("total-count", "app/reco/pipeline.py", "total = len(ranked)",
     "total = len(ranked[:limit])", "total reports page size not candidates"),
    ("suggestion-distance", "app/reco/pipeline.py", "best_distance <= 2",
     "best_distance <= 0", "typo suggestions stop being offered"),
    ("empty-query-mode", "app/reco/pipeline.py",
     "    terms = tokenize(query)\n    if not terms:\n        ranked = recommend",
     "    terms = tokenize(query)\n    if False:\n        ranked = recommend",
     "empty discovery query returns nothing"),
    ("tie-break", "app/reco/ranker.py",
     "results.sort(key=lambda r: (-r.score, r.item_id))",
     "results.sort(key=lambda r: (r.score, r.item_id), reverse=True)",
     "equal scores order by descending id"),
    ("limit-validation", "app/reco/ranker.py", "if limit <= 0:", "if limit < 0:",
     "zero limit is silently accepted"),
]


def apply_patch(tree, patch_path):
    # Pure Python unified diff application only. The slim solve and
    # verify containers ship no external patch tooling, so this path
    # must never shell out to anything beyond the Python interpreter.
    proc = subprocess.run(
        [sys.executable, str(tree / "solution" / "apply_patch.py"),
         str(tree), str(patch_path)],
        cwd=tree, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError("patch failed: " + str(patch_path) + " " + proc.stderr[:200])


def copy_tree(root, dest):
    shutil.copytree(
        root, dest,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
    )


def run_suite(tree):
    env = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
    proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
        cwd=tree, capture_output=True, text=True, env=env, timeout=120,
    )
    output = proc.stdout + proc.stderr
    ran = re.search(r"Ran (\d+) tests", output)
    fail_match = re.search(r"failures=(\d+)", output)
    error_match = re.search(r"errors=(\d+)", output)
    skip_match = re.search(r"skipped=(\d+)", output)
    failures = int(fail_match.group(1)) if fail_match else 0
    errors = int(error_match.group(1)) if error_match else 0
    skipped = int(skip_match.group(1)) if skip_match else 0
    return {
        "exit_code": proc.returncode,
        "tests_ran": int(ran.group(1)) if ran else 0,
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
        "output": output,
    }


def run_mutations(root):
    root = Path(root)
    results = []
    with tempfile.TemporaryDirectory(prefix="reco-mutants-") as tmp:
        base = Path(tmp) / "reference"
        copy_tree(root, base)
        apply_patch(base, base / "solution" / "reference.patch")
        for mutant_id, rel, old, new, description in MUTANTS:
            tree = Path(tmp) / mutant_id
            shutil.copytree(base, tree)
            target = tree / rel
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                results.append({
                    "id": mutant_id, "file": rel, "description": description,
                    "status": "invalid", "detail": "pattern count %d" % text.count(old),
                    "failing_tests": 0,
                })
                continue
            target.write_text(text.replace(old, new), encoding="utf-8")
            outcome = run_suite(tree)
            killed = outcome["exit_code"] != 0
            results.append({
                "id": mutant_id, "file": rel, "description": description,
                "status": "killed" if killed else "survived",
                "failing_tests": outcome["failures"] + outcome["errors"],
                "tests_ran": outcome["tests_ran"],
            })
            shutil.rmtree(tree)
    killed = sum(1 for r in results if r["status"] == "killed")
    total = len(results)
    return {
        "mutants_total": total,
        "mutants_killed": killed,
        "mutants_survived": total - killed,
        "kill_rate": round(killed / total, 4) if total else 0.0,
        "threshold": 0.95,
        "results": results,
    }


def main():
    root = Path(__file__).resolve().parent.parent
    report = run_mutations(root)
    out = root / "qa_artifacts" / "mutation_report.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("mutants %d killed %d kill_rate %.4f" % (
        report["mutants_total"], report["mutants_killed"], report["kill_rate"]))
    return 0 if report["kill_rate"] >= report["threshold"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
