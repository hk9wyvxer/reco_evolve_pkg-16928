# M1 checkpoint

Text normalization and incremental index

Acceptance:

- stopwords and plurals normalize
- synonym canonical terms indexed
- add remove update keep postings exact
- mutation sequence equals fresh index

Replay with `python3 qa_artifacts/milestone_replay.py`. The replay builds a reference tree in a temporary directory, runs the index_probe probe against it, and validates the dependency graph. The sibling verify.sh runs the same probe in place with a strict exit code.
