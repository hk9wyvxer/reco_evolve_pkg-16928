#!/usr/bin/env python3
"""Replay milestone checkpoints against a fresh reference tree."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutation_runner import apply_patch, copy_tree  # noqa: E402

PROBES = {
    "index_probe": (
        "from app.reco import SearchIndex, rank_search\n"
        "from app.reco.text import tokenize\n"
        "from tests.helpers import make_item, ids\n"
        "assert 'headphone' in tokenize('The HEADPHONES for trails')\n"
        "index = SearchIndex([make_item('one', 'Trail Shoes', tags=['trail'])])\n"
        "index.update(make_item('one', 'Ceramic Mug', tags=['kitchen'], category='kitchen'))\n"
        "assert rank_search(index, 'trail') == []\n"
        "assert ids(rank_search(index, 'ceramic')) == ['one']\n"
        "index.remove('one')\n"
        "assert len(index) == 0\n"
        "print('index probe ok')\n"
    ),
    "ranking_probe": (
        "from app.reco import Filters, SearchIndex, rank_search\n"
        "from tests.helpers import make_item, ids\n"
        "index = SearchIndex([\n"
        " make_item('title-hit', 'Trail Shoes', popularity=40),\n"
        " make_item('desc-spam', 'City Cap', category='apparel',\n"
        "           description='trail shoes trail shoes', popularity=99),\n"
        " make_item('buds', 'Wireless Earbuds', tags=['audio'], category='audio'),\n"
        "])\n"
        "assert ids(rank_search(index, 'trail shoes'))[0] == 'title-hit'\n"
        "assert ids(rank_search(index, 'headphones'))[0] == 'buds'\n"
        "assert rank_search(index, 'trail', filters=Filters(max_price_cents=1)) == []\n"
        "print('ranking probe ok')\n"
    ),
    "recommend_probe": (
        "from app.reco import SearchIndex, UserProfile, recommend\n"
        "from tests.helpers import make_item, ids\n"
        "index = SearchIndex([\n"
        " make_item('past', 'Trail Jacket', tags=['trail', 'waterproof']),\n"
        " make_item('similar', 'Rain Shell', tags=['waterproof', 'rain'], popularity=35),\n"
        " make_item('popular', 'Studio Speaker', tags=['audio'], category='audio', popularity=97),\n"
        "])\n"
        "found = recommend(index, profile=UserProfile(history_ids=('past',)))\n"
        "assert found[0].item_id == 'similar'\n"
        "assert 'past' not in ids(found)\n"
        "print('recommend probe ok')\n"
    ),
    "pipeline_probe": (
        "from app.reco import SearchIndex, discover, suggest_query\n"
        "from tests.helpers import make_item, ids\n"
        "items = [make_item('trail-%d' % n, 'Trail Item %d' % n, tags=['trail'],\n"
        "                   brand='brand-%d' % n, popularity=90 - n) for n in range(5)]\n"
        "items.append(make_item('jacket', 'Waterproof Jacket', tags=['rain'], category='apparel'))\n"
        "index = SearchIndex(items)\n"
        "page = discover(index, query='trail', limit=2, offset=2)\n"
        "assert page.total == 5 and page.next_offset == 4\n"
        "assert suggest_query(index, 'waterprof jacket') == 'waterproof jacket'\n"
        "assert discover(index, query='', limit=2).total >= 5\n"
        "print('pipeline probe ok')\n"
    ),
}


def _is_acyclic(nodes):
    deps = {node["id"]: list(node.get("depends_on", [])) for node in nodes}
    visiting, done = set(), set()

    def visit(node_id):
        if node_id in done:
            return True
        if node_id in visiting:
            return False
        visiting.add(node_id)
        for dep in deps.get(node_id, []):
            if not visit(dep):
                return False
        visiting.discard(node_id)
        done.add(node_id)
        return True

    return all(visit(node_id) for node_id in deps)


def replay(root, reference_tree=None):
    root = Path(root)
    dag = json.loads((root / "milestones" / "DAG.json").read_text(encoding="utf-8"))
    nodes = dag["nodes"]
    checks = []
    checks.append({"check": "dag_acyclic", "ok": _is_acyclic(nodes)})
    checks.append({"check": "dag_milestones_m1_m4",
                   "ok": [n["id"] for n in nodes] == ["M1", "M2", "M3", "M4"]})
    checkpoints = {}
    for folder in ("m1", "m2", "m3", "m4"):
        path = root / "checkpoints" / folder / "checkpoint.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        checkpoints[data["milestone_id"]] = data
    checks.append({"check": "checkpoints_match_dag",
                   "ok": all(checkpoints[n["id"]]["depends_on"] == n["depends_on"]
                             for n in nodes)})
    trace = [json.loads(line) for line in
             (root / "milestones" / "trace.jsonl").read_text(encoding="utf-8").splitlines()
             if line.strip()]
    required = {"timestamp", "wait_ms", "input_tokens", "output_tokens", "milestone_id"}
    checks.append({"check": "trace_schema",
                   "ok": all(required <= set(row) for row in trace) and len(trace) >= 4})
    stamps = [row["timestamp"] for row in trace]
    checks.append({"check": "trace_monotonic", "ok": stamps == sorted(stamps)})
    checks.append({"check": "trace_covers_milestones",
                   "ok": {row["milestone_id"] for row in trace} == {"M1", "M2", "M3", "M4"}})

    def run_probes(tree):
        env = dict(os.environ, PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
        for milestone_id in ("M1", "M2", "M3", "M4"):
            probe = checkpoints[milestone_id]["probe"]
            proc = subprocess.run(
                [sys.executable, "-c", PROBES[probe]],
                cwd=tree, capture_output=True, text=True, env=env, timeout=60,
            )
            checks.append({
                "check": "probe_" + milestone_id.lower(),
                "probe": probe,
                "ok": proc.returncode == 0,
                "output": proc.stdout.strip(),
            })

    if reference_tree is not None:
        run_probes(Path(reference_tree))
    else:
        with tempfile.TemporaryDirectory(prefix="reco-milestones-") as tmp:
            tree = Path(tmp) / "reference"
            copy_tree(root, tree)
            apply_patch(tree, tree / "solution" / "reference.patch")
            run_probes(tree)
    return {
        "milestones": [n["id"] for n in nodes],
        "trace_records": len(trace),
        "checks": checks,
        "verdict": "pass" if all(c["ok"] for c in checks) else "fail",
    }


def main():
    root = Path(__file__).resolve().parent.parent
    report = replay(root)
    out = root / "qa_artifacts" / "milestones_report.json"
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("milestones verdict=%s checks=%d" % (report["verdict"], len(report["checks"])))
    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
