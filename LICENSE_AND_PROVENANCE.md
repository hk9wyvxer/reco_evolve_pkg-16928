# License and Provenance

Version 3.0.0 of reco_evolve_pkg. All application source, tests,
fixtures and the synthetic catalog in this repository are original
work released under the MIT license in the LICENSE file. The catalog
contains invented product rows only and no real user data.

## Direct dependencies

Pinned in requirements.lock and installed by the Dockerfile.

    pg8000 1.31.2, SPDX BSD-3-Clause, PostgreSQL driver
    redis 5.2.1, SPDX MIT, Redis client

## Transitive dependencies

Pulled in by the direct dependencies and pinned in the same lock
file so installs are reproducible.

    python-dateutil 2.9.0.post0, SPDX Apache-2.0 OR BSD-3-Clause
    scramp 1.4.5, SPDX MIT-0
    asn1crypto 1.5.1, SPDX MIT
    six 1.16.0, SPDX MIT

## Platform components

    Python 3.12 standard library, SPDX PSF-2.0
    python:3.12-slim image, SPDX PSF-2.0 for the interpreter
    postgres:16.4-alpine image, PostgreSQL License
    redis:7.2-alpine image, BSD-3-Clause for the Redis 7.2 release

Every component above carries a permissive license. The dependency
tree contains zero GPL, AGPL or LGPL components. The machine
readable inventory lives in qa_artifacts/spdx_inventory.json and is
regenerated from requirements.lock by qa_artifacts/spdx_scan.py.
