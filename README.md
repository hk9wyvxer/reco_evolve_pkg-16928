# reco_evolve_pkg

A Harbor task environment for the cross module evolution of a search
and recommendation stack. The baseline package matches exact title
words and sorts by popularity. The task is to evolve text
normalization, the inverted index, field weighted ranking,
personalized recommendation and the unified discovery pipeline until
they behave as one coherent, deterministic system.

Scope boundary: pure Python standard library, one synthetic seeded
catalog, no network, no third party packages, no real user data.
Timeline shape: four milestones from indexing to the audited pipeline,
each with a checkpoint under `checkpoints/`.

## Layout

    app/reco/          baseline modules the solver evolves
    app/data/          deterministic synthetic catalog
    tests/             behavior only grading tests
    solution/          reference patch, alternate patch, solve entry
    milestones/        dependency graph and timing trace
    checkpoints/       one checkpoint record per milestone
    qa_artifacts/      logs, mutation report, audit and checksums
    docs/              provenance and license inventory

## Quick start

    python3 -m app.reco.cli --query "waterproof trail"
    bash qa_artifacts/verify_all.sh
    docker compose build
    docker compose run --rm solve

The solve container contains only `app/` and this readme. Tests,
solution patches, checkpoints and audit artifacts stay outside the
image, so a solver inside the container cannot read the grading
material.

## Verification

`qa_artifacts/verify_all.sh` runs the full evidence chain in temporary
copies of the tree. The unmodified baseline must fail the tests. The
reference patch and a distinct alternate patch must both pass. Four
negative control patches must be rejected. A mutation runner executes
semantic mutants against the reference implementation. Milestone
checkpoints are replayed, the model trial record is validated, an SPDX
scan inventories every dependency, and the checksum manifest is
regenerated and checked with `sha256sum -c`.

## License

MIT. See `LICENSE` and `docs/LICENSE_PROVENANCE.md` for the full
provenance statement and the grant covering AI training, evaluation
and modification.
