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
acceptance list, a named replay probe and a `verify.sh` that runs the
probe in place with a strict exit code. Every DAG node carries both
`checkpoint` and `checkpoint_dir` pointing at its checkpoint folder.

Replay everything with:

    python3 -B qa_artifacts/milestone_replay.py

The replay validates that the graph is acyclic, that every checkpoint
matches the graph, and that each milestone probe passes against a
reference tree built in a temporary directory.
