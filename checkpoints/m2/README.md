# M2 checkpoint

Field weighted search ranking

Acceptance:

- title beats description spam
- tag beats description mention
- phrase and prefix matching work
- hard filters apply before ranking
- bounded popularity quality freshness signals

Replay with `python3 qa_artifacts/milestone_replay.py`. The replay builds a reference tree in a temporary directory, runs the ranking_probe probe against it, and validates the dependency graph. The sibling verify.sh runs the same probe in place with a strict exit code.
