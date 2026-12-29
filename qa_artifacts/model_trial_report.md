# Model Trial Report

An isolated trial was run in temporary copies of this tree, outside
the solve container, before packaging. The trial followed the same
path a solver faces: start from the baseline, attempt a partial
evolution, then check the two complete implementations. The machine
readable record is `model_trial_log.jsonl` in this directory, with a
timestamp, duration, exit code and token estimate per step. Token
counts are estimates from instruction and log size, labeled in each
record.

## Steps and outcomes

1. Behavior suite on the unmodified baseline: exit 1, 60 tests ran,
   38 failing. The baseline is genuinely unsolved.
2. Search only partial attempt applied, suite rerun: exit 1, 60 tests
   ran, 18 failing. Fixing ranking alone does not pass, because
   recommendation and discovery behavior are graded too.
3. Reference solution applied in a fresh copy: exit 0, 60 tests ran,
   0 failing.
4. Alternate implementation applied in a fresh copy: exit 0, 60 tests
   ran, 0 failing. The contract admits more than one design.
5. Application code scanned for references to grading material:
   exit 0, zero hits. The solution does not read tests, patches or
   checkpoints.

## Interpretation

The difficulty sits where the task intends it: cross module
consistency. A solver that only tunes search still fails the
recommendation and pipeline contracts, and a solver that memorizes
seed ordering fails the novel vocabulary and renamed id checks in
`tests/test_anti_cheat.py`. Both complete implementations pass with
different index maintenance, scoring curves and suggestion methods,
so the suite grades behavior rather than implementation shape.
