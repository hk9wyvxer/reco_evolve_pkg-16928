# M3 checkpoint

Personalized recommendation and cold start

Acceptance:

- history and disliked exclusions hold
- liked and history signals beat popularity
- cold start follows popularity quality freshness
- category and brand diversity in close fields

Replay with `python3 qa_artifacts/milestone_replay.py`. The replay builds a reference tree in a temporary directory, runs the recommend_probe probe against it, and validates the dependency graph. The sibling verify.sh runs the same probe in place with a strict exit code.
