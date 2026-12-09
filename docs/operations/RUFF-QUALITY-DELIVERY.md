# Quality-only delivery: prepared PR

Status: local preparation only. Branch `fix/ruff-code-quality`; target main snapshot
`bc45cda8cf0546f6814943beb83c97ef17d87ec4`. Source tested at
`977aac8e5c45dbaf6822a320ce503ca1e921103c` (use the full SHA in the JSON evidence). No push, remote PR, merge,
deployment or remote settings update has been authorized or performed.

## Scope and dependency audit

The original combined branch was preserved under a local backup ref. Its 32 quality
patches were replayed in order onto original main; stable patch IDs match 32/32.
A 33rd source commit extracts only Excel import sorting from the prior mixed
transaction-fixture commit. It keeps original TestCase inheritance and expectations.
This prevents both losing that I001 correction and importing CI behavior into PR 1.

The first PR changes 78 Python source/test files, plus this report and JSON evidence.
It does not change workflows, the CI runner/settings, frontend, dependency lockfile,
report endpoint behavior, PostgreSQL isolation/fixtures, or any Render setting.
Migration-file changes organize imports only; they do not change database schema.

Mechanical changes preserve ASTs, and public classify/folded reexports remain the
same objects. Script bootstraps preserve paths and insertion order, covered by
network-prohibited imports from a temporary working directory. Existing assertions,
markers and configured Ruff rules remain unchanged. No new allowances are added.

## Independent local validation

| Scope | Observed result |
|---|---|
| Complete configured Ruff | 0 findings |
| Complete SQLite suite | 285 passed, 4 inherited vendor/input conditional skips |
| Doctrine tools | 6 passed |
| NLP tools | 18 passed |
| Currently required reference command, PostgreSQL | 7 tests, success |
| Currently required evidence command, PostgreSQL | 51 tests, success, 1 inherited optional skip |
| Complete PostgreSQL suite | 282 passed, 6 failed, 1 inherited optional skip |

The full PostgreSQL result is intentionally disclosed. Its **six failed test
identities exactly match unchanged main**; no tests were deselected or assertions
weakened. The external observer confirms SQLSTATE 25001 from TestCase fixture
transactions preceding export isolation setup. Those fixture corrections and the
null-date-order portability correction belong to PR 2 and were not smuggled into
quality cleanup. Current mandatory commands pass independently; this does not
claim that the complete PostgreSQL suite is green on this quality-only branch.

A reviewer must consider this unchanged baseline transparently. The CI PR will
require the full PostgreSQL suite and contains the narrowly justified fixes. No
quality criterion is silently waived and no existing failure is called a pass.

Tests use in-memory SQLite or a newly created PostgreSQL 17 container with unique
test database names. Application/production databases and real collection are not
used. Local Python 3.12 results do not replace hosted Python 3.13 execution.

## Prepared publication and team evidence

The prepared English description is local `output/ci/pr-quality-body.md`.
Full changed-file list and exact test summaries are in
`docs/operations/evidence/ruff-quality-pr-2026-12-06.json`; raw logs/XML remain
ignored under `output/ci/quality-*`. No GitHub PR number or Actions run is invented.
Link a real new Sprint 4 quality task before publication; do not close historical
issues automatically. The development team is the internal customer and must
independently accept the result/process evidence.

Before any authorized main merge, separately authorize and verify pausing both
existing Render commit triggers and checking queued/in-progress deployments.
The current healthy release should remain running. The hold has not been applied.
After quality integration, replay only the CI-only commits onto actual updated
main and rerun **all** Commit/Secondary Build validation. CD remains deferred until
CI approval/integration; do not create its branch from today's stale main.
