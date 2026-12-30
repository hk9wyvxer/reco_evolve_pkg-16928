#!/usr/bin/env python3
"""Repository compliance scan with a read only mode.

Checks banned punctuation, duplicate files, the single SQL schema,
fake trial artifacts and checkpoint verifier mechanics. With
--out-dir the JSON report lands in that directory; with
--check-only nothing is written at all, so running a checkpoint
verifier never dirties the working tree.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANNED_CHARS = ("\u2014", "\u2013", "\u2022", "\u2192")
SKIP_DIRS = {".git", "__pycache__", ".ruff_cache", ".pytest_cache"}


def repo_files(root):
    return sorted(
        p for p in root.rglob("*")
        if p.is_file() and not (SKIP_DIRS & set(p.relative_to(root).parts))
        and p.suffix != ".pyc")


def scan(root):
    root = Path(root)
    files = repo_files(root)
    banned_hits = []
    bold_label_hits = []
    hashes = {}
    duplicates = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in hashes:
            duplicates.append([hashes[digest], rel])
        else:
            hashes[digest] = rel
        text = path.read_text(encoding="utf-8", errors="ignore")
        for char in BANNED_CHARS:
            if char in text:
                banned_hits.append(rel + ":" + repr(char))
        for line in text.splitlines():
            if re.match(r"^- \*\*[^*]+\*\*:", line):
                bold_label_hits.append(rel)
    sql_files = [p.relative_to(root).as_posix() for p in files
                 if p.suffix == ".sql"]
    sealed_evidence = {
        "checks/live_compose_proof.txt",
        "checks/model_trial_diff.patch",
        "checks/model_trial_log.jsonl",
        "checks/model_trial_report.md",
        "milestones/trace.jsonl",
    }
    fake_trial = [
        p.relative_to(root).as_posix() for p in files
        if p.relative_to(root).as_posix() not in sealed_evidence
        and ("model" + "_trial" in p.name or p.name == "trace" + ".jsonl")]
    verify_scripts = {}
    for folder in ("m1", "m2", "m3", "m4"):
        script = root / "checkpoints" / folder / "verify.sh"
        text = script.read_text(encoding="utf-8") if script.is_file() else ""
        verify_scripts[folder] = {
            "exists": script.is_file(),
            "shebang_sh": text.startswith("#!/bin/sh"),
            "no_bytecode_env": "export PYTHONDONTWRITEBYTECODE=1" in text,
            "python_dash_b": "python3 -B" in text,
            "no_pipe_tail": "| tail" not in text,
            "exit_on_failure": "exit 1" in text,
        }
    checks = {
        "banned_punctuation_hits": banned_hits,
        "bold_label_hits": sorted(set(bold_label_hits)),
        "duplicate_files": duplicates,
        "sql_files": sql_files,
        "fake_trial_artifacts": fake_trial,
        "verify_scripts": verify_scripts,
    }
    ok = (
        not banned_hits and not bold_label_hits and not duplicates
        and sql_files == ["db/init/001_schema.sql"] and not fake_trial
        and all(all(flags.values()) for flags in verify_scripts.values())
    )
    return {"ok": ok, "files_scanned": len(files), "checks": checks}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="compliance_scan")
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)
    report = scan(ROOT)
    if args.out_dir and not args.check_only:
        out = Path(args.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "compliance_report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    print("compliance ok=%s files=%d" % (report["ok"], report["files_scanned"]))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
