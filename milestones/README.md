# Milestones

Four milestones, one dependency graph in `DAG.json`:

    M1 text and index
    M2 ranking        depends on M1
    M3 recommendation depends on M1
    M4 discovery      depends on M2 and M3

M2 and M3 can proceed in parallel once the index contract is stable,
because ranking and recommendation share the index and the filter gate
but not each other. M4 joins them, so it waits for both.

Each milestone has a checkpoint record under `checkpoints/` with its
acceptance list and a named replay probe. `trace.jsonl` records the
authoring trace for this package: timestamp, wait time, milestone id
and token counts. Token counts are estimates derived from brief and
artifact size, labeled as such in every record, because the authoring
environment does not expose exact per step usage to the package.

Replay everything with:

    python3 qa_artifacts/milestone_replay.py

The replay validates that the graph is acyclic, that every checkpoint
matches the graph, that the trace is schema complete and monotonic,
and that each milestone probe passes against a reference tree built
in a temporary directory.
