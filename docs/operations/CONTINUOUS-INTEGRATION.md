# Continuous integration operations

Current diagnosis, design, evidence and limits: [Sprint 4 report](SPRINT-4-CI-2026-12-08.md).
The December 6 validation report is a dated historical record, superseded for the
current workflow by this December 8 revision.

## Single workflow, sequential stages

`.github/workflows/testes.yml` runs on PRs targeting main, pushes to main and manual
requests. Its schedule collects advisory process evidence only. No path filter
omits mandatory validation. Python 3.13 and Node 24 are the hosted runtimes.

| Stage | Commands | Timeout |
|---|---|---|
| Commit Build | Install/check dependencies, Ruff, ESLint, tooling/monitor/unit tests, Django checks, utility LCOV | 10 minutes |
| Secondary PostgreSQL/frontend | Migration drift/application, full backend plus doctrine/NLP tools, coverage report, frontend production build | 20 minutes |
| Secondary Windows | Scheduler, locking, extraction and STJ-document compatibility tests | 10 minutes |

Both secondary jobs require the single Commit Build and its successful exact-SHA
artifact. Required integrity contexts aggregate all mandatory jobs, rejecting any
failure, cancellation or skip. Artifacts retain metadata, JUnit, coverage and the
frontend build for 14 days. Advisory metrics retain 30 days. Trusted main code
alone executes the read-only API monitor; before that script reaches main, the
workflow reports the monitoring bootstrap limitation explicitly.

## Local reproduction

Use an isolated environment with `backend/requirements-dev.txt`, Node and a
separate PostgreSQL 17 service. Set `CI_DATABASE_URL` to the dedicated loopback
`datumlex_ci` database/user; never point it at an application database. Dotenv and
provider credentials are disabled by the driver. No production dataset is needed.

```text
python scripts/ci/pipeline.py all --output output/ci/local-valid
python scripts/ci/pipeline.py all --simulate-unit-failure --output output/ci/local-failure
```

The second command must exit nonzero: it creates a temporary failing unit test,
runs the real first-stage commands, records both secondary legs as blocked, then
removes the temporary test. Do not run these commands simultaneously in a shared
checkout because `npm ci` reinstalls dependencies. The local driver serializes the
two secondary legs; Actions may run them concurrently after Commit Build succeeds.

Inspect each stage JSON, `commands.log`, JUnit and `pipeline.json`. Coverage reports
separate backend lines/branches from frontend Node utilities; they do not claim
complete UI or expert-validated legal quality. Local timings exclude runner setup,
queueing, checkout and artifact transfer. Hosted execution remains unproven until
authorized publication and real candidate runs.

## Integration and deployment controls

Retain the current protected contexts: `Test 1 - Reference idempotency` and
`Test 3 - NLP evidence integrity`. Require current main, independent review,
linked Sprint 4 task/acceptance evidence and all required checks for the candidate.
Recommend resolved discussions and small PRs; the monitor's 500-line signal is
advisory, with documented team exceptions. Do not infer historical policy bypass
from a missing recorded review in a bounded API snapshot.

Before any quality or CI merge, obtain authorization and verify a hold on both
Render commit triggers. The December 6 snapshot indicated automatic publication
from main, which can race post-merge CI. Remote settings have not been modified.
Quality stays a separate delivery; replay only CI changes onto the actual quality-
integrated main and rerun every stage. CD remains deferred until approved CI is
integrated; no deployment mechanism is installed by this CI delivery.
