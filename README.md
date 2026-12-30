# reco_evolve_pkg

Version 3.0.0. A Harbor task environment for the cross module
evolution of a search and recommendation stack, running against real
PostgreSQL, real Redis and a real threaded HTTP service. The task is
to evolve text normalization, the inverted index, field weighted
ranking, personalized recommendation and the unified discovery
pipeline until they behave as one coherent, deterministic system.

Scope boundary: one synthetic seeded catalog of 18 items, pinned
permissive drivers only, no real user data, no external network
beyond the internal compose network. Timeline shape: four milestones
from indexing to the audited pipeline, each with a checkpoint under
checkpoints/.

## Layout

    app/reco/          service modules and the ranking core
    app/data/          deterministic synthetic catalog
    db/init/           PostgreSQL schema, single SQL file
    fixtures/          seed manifest and service contract
    tests/             behavior, anti cheat, HTTP and live tests
    solution/          reference patch, alternate patch, solve entry
    milestones/        dependency graph for M1 to M4
    checkpoints/       one checkpoint record and verifier per milestone
    qa_artifacts/      logs, mutation report, SPDX scan and checksums

## Runtime

requirements.lock pins pg8000 1.31.2 for Postgres and redis 5.2.1
for the cache, plus transitive dependencies. The Dockerfile installs
the lock file and packages only app/, db/init/, fixtures/ and
instruction.md. Compose runs db on PostgreSQL 16.4, cache on Redis
7.2, api as the HTTP service, solve with only app/ mounted writable,
and verify with the test suite against healthy live services.

## Quick start

    python3 -B -m app.reco.cli --query "waterproof trail"
    bash qa_artifacts/verify_all.sh
    docker compose up -d db cache api
    docker compose run --rm verify

## Verification

qa_artifacts/verify_all.sh runs the full evidence chain in temporary
copies of the tree. The unmodified baseline must fail the tests. The
reference patch and a distinct alternate patch must both pass. Four
negative control patches must be rejected. A mutation runner
executes semantic mutants against the reference implementation.
Milestone checkpoints are replayed, an SPDX scan inventories every
dependency from the lock file, and the checksum manifest is
regenerated and verified in pure Python.

## License

MIT. See LICENSE and LICENSE_AND_PROVENANCE.md for the full
provenance statement covering every direct and transitive
dependency.
