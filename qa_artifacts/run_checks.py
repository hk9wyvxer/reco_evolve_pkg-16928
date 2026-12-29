#!/usr/bin/env python3
"""Full verification chain for reco_evolve_pkg.

Runs in temporary copies so the working tree is never mutated by a
patch. Writes deterministic logs and reports under qa_artifacts, then
regenerates and checks the checksum manifest last.
"""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from milestone_replay import replay as replay_milestones  # noqa: E402
from mutation_runner import apply_patch, copy_tree, run_mutations, run_suite  # noqa: E402
from negative_controls import run_negative_controls  # noqa: E402
from spdx_scan import scan as spdx_scan  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
QA = ROOT / "qa_artifacts"


def normalize(output, tree):
    text = output.replace(str(tree), "<tree>")
    text = re.sub(r"Ran (\d+) tests in [0-9.]+s", r"Ran \1 tests in <duration>", text)
    return text.rstrip() + "\n"


def write_log(name, title, tree, result, verdict):
    lines = [
        title,
        "exit_code=%d tests_ran=%d failures=%d errors=%d verdict=%s" % (
            result["exit_code"], result["tests_ran"],
            result["failures"], result["errors"], verdict),
        "note: durations and temporary paths are normalized for reproducibility",
        "",
    ]
    (QA / name).write_text("\n".join(lines) + normalize(result["output"], tree),
                           encoding="utf-8")


def suite_in_copy(tmp, name, patch_rel=None):
    tree = Path(tmp) / name
    copy_tree(ROOT, tree)
    if patch_rel:
        apply_patch(tree, tree / patch_rel)
    return tree, run_suite(tree)


def validate_model_trial():
    path = QA / "model_trial_log.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    required = {"timestamp", "step", "action", "exit_code", "duration_ms",
                "input_tokens", "output_tokens"}
    ok = (
        len(rows) >= 4
        and all(required <= set(row) for row in rows)
        and rows[0]["exit_code"] != 0
        and any(row["exit_code"] == 0 and row["failing_tests"] == 0
                and row["tests_ran"] > 0 for row in rows)
    )
    return {"records": len(rows), "ok": ok}


def rebuild_checksums():
    manifest_rel = "qa_artifacts/checksums.sha256"
    rels = []
    if (ROOT / ".git").is_dir():
        proc = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT, capture_output=True,
        )
        if proc.returncode == 0:
            rels = sorted(p.decode("utf-8", "replace")
                          for p in proc.stdout.split(b"\x00") if p)
    if not rels:
        rels = sorted(
            p.relative_to(ROOT).as_posix()
            for p in ROOT.rglob("*")
            if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts
        )
    entries = []
    for rel in rels:
        if rel == manifest_rel:
            continue
        path = ROOT / rel
        if not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        entries.append("%s  %s" % (digest, rel))
    (ROOT / manifest_rel).write_text("\n".join(entries) + "\n", encoding="utf-8")
    check = subprocess.run(
        ["sha256sum", "-c", manifest_rel], cwd=ROOT, capture_output=True, text=True
    )
    return len(entries), check.returncode == 0


def main():
    failures = []
    with tempfile.TemporaryDirectory(prefix="reco-verify-") as tmp:
        tree, nop = suite_in_copy(tmp, "baseline")
        verdict = "FAIL_AS_EXPECTED" if nop["exit_code"] != 0 else "UNEXPECTED_PASS"
        write_log("baseline_nop.log", "Baseline (nop) behavior suite", tree, nop, verdict)
        if nop["exit_code"] == 0:
            failures.append("baseline unexpectedly passes")

        ref_tree, ref = suite_in_copy(tmp, "reference", "solution/reference.patch")
        write_log("oracle_verified.log", "Reference solution behavior suite",
                  ref_tree, ref, "PASS" if ref["exit_code"] == 0 else "FAIL")
        if ref["exit_code"] != 0:
            failures.append("reference solution fails")

        alt_tree, alt = suite_in_copy(tmp, "alternate", "solution/alt_impl.patch")
        write_log("alt_verified.log", "Alternate implementation behavior suite",
                  alt_tree, alt, "PASS" if alt["exit_code"] == 0 else "FAIL")
        if alt["exit_code"] != 0:
            failures.append("alternate implementation fails")

        milestones = replay_milestones(ROOT, reference_tree=ref_tree)
        (QA / "milestones_report.json").write_text(
            json.dumps(milestones, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        milestone_lines = ["Milestone checkpoint replay",
                           "verdict=%s checks=%d trace_records=%d" % (
                               milestones["verdict"], len(milestones["checks"]),
                               milestones["trace_records"])]
        milestone_lines += ["%s ok=%s" % (c["check"], c["ok"]) for c in milestones["checks"]]
        (QA / "milestones.log").write_text("\n".join(milestone_lines) + "\n", encoding="utf-8")
        if milestones["verdict"] != "pass":
            failures.append("milestone replay fails")

    negatives = run_negative_controls(ROOT)
    neg_lines = ["Negative control verdicts"]
    for outcome in negatives:
        neg_lines.append("%s exit_code=%d tests_ran=%d failing=%d verdict=%s" % (
            outcome["name"], outcome["exit_code"], outcome["tests_ran"],
            outcome["failing_tests"], outcome["verdict"]))
        neg_lines.append("  " + outcome["description"])
    (QA / "negative_rejects.log").write_text("\n".join(neg_lines) + "\n", encoding="utf-8")
    if not all(o["verdict"] == "REJECTED" for o in negatives):
        failures.append("a negative control was accepted")

    mutation = run_mutations(ROOT)
    (QA / "mutation_report.json").write_text(
        json.dumps(mutation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    mut_lines = ["Semantic mutation testing against the reference implementation",
                 "mutants_total=%d mutants_killed=%d kill_rate=%.4f threshold=%.2f" % (
                     mutation["mutants_total"], mutation["mutants_killed"],
                     mutation["kill_rate"], mutation["threshold"])]
    for result in mutation["results"]:
        mut_lines.append("%s status=%s failing_tests=%d file=%s" % (
            result["id"], result["status"], result["failing_tests"], result["file"]))
    (QA / "mutation.log").write_text("\n".join(mut_lines) + "\n", encoding="utf-8")
    if mutation["mutants_total"] < 24 or mutation["kill_rate"] < mutation["threshold"]:
        failures.append("mutation kill rate below threshold")

    spdx = spdx_scan(ROOT)
    (QA / "spdx_inventory.json").write_text(
        json.dumps(spdx, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    spdx_lines = ["SPDX dependency inventory",
                  "verdict=%s third_party=%d requirements=%d copyleft_hits=%d" % (
                      spdx["verdict"], len(spdx["third_party_packages"]),
                      len(spdx["requirements_entries"]), len(spdx["copyleft_hits"]))]
    spdx_lines += ["component %s spdx=%s" % (c["name"], c["spdx"])
                   for c in spdx["components"]]
    (QA / "spdx.log").write_text("\n".join(spdx_lines) + "\n", encoding="utf-8")
    if spdx["verdict"] != "clean":
        failures.append("spdx scan is not clean")

    trial = validate_model_trial()
    if not trial["ok"]:
        failures.append("model trial record is invalid")

    count, checksum_ok = rebuild_checksums()
    if not checksum_ok:
        failures.append("checksum verification fails")

    print("baseline_nop exit=%d failing=%d" % (
        nop["exit_code"], nop["failures"] + nop["errors"]))
    print("oracle exit=%d tests=%d" % (ref["exit_code"], ref["tests_ran"]))
    print("alt exit=%d tests=%d" % (alt["exit_code"], alt["tests_ran"]))
    print("negative_controls rejected=%d/%d" % (
        sum(1 for o in negatives if o["verdict"] == "REJECTED"), len(negatives)))
    print("mutation killed=%d/%d kill_rate=%.4f" % (
        mutation["mutants_killed"], mutation["mutants_total"], mutation["kill_rate"]))
    print("milestones verdict=%s checks=%d" % (
        milestones["verdict"], len(milestones["checks"])))
    print("spdx verdict=%s" % spdx["verdict"])
    print("model_trial records=%d ok=%s" % (trial["records"], trial["ok"]))
    print("checksums files=%d sha256sum_ok=%s" % (count, checksum_ok))
    if failures:
        print("VERIFY_FAIL " + "; ".join(failures))
        return 1
    print("VERIFY_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
