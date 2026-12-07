# CI implementation: technical validation report

Date: 2026-12-06, America/Sao_Paulo. Internal customer: the DatumLex development
team, which needs a reliable integration, validation, publication and monitoring
process for **new Sprint 4 tasks**. Prior sprint findings are diagnostic inputs,
not authorization to reexecute their feature scopes.

## Outcome and acceptance status

Two-stage CI and advisory monitoring are implemented locally on
`ci/two-stage-build` in the isolated `datumlex-ci-sprint4` checkout. The original
checkout, pending automation work and application database were preserved.

PostgreSQL regressions, Windows compatibility, frontend tests/build and CI tooling
pass. **Overall CI remains blocked by strict Ruff: 460 inherited diagnostics.**
No rule was disabled, no new skip/xfail was introduced, no existing assertion was
weakened and no diagnostic inventory grants a waiver. Local passing commands are
not an approved hosted pipeline, an accepted increment or a completed DoD.

No push, PR creation, merge, deploy, task status change or remote configuration
mutation has occurred. CD implementation has not started.
The implementation and reports are uncommitted local changes on the named branch;
there is no new published commit or PR number to cite.

## Source and method

- Original main: `bc45cda8cf0546f6814943beb83c97ef17d87ec4`.
- An unchanged `git archive` of that main was tested using the same Python packages
  and PostgreSQL 17 as the branch. Its external settings/observer only isolated the
  database and captured SQLSTATE; source and test expectations were unchanged.
- Main and branch used separate disposable databases, never application data.
- Local Python 3.12/Node 22 differ from Actions Python 3.13/Node 24; hosted runner
  execution remains unverified. All recorded commands were local.
- Test metadata identifies the base HEAD and dirty working tree. It is not evidence
  of a published or CI-approved SHA. Logs/XML remain under ignored `output/ci/`.

## PostgreSQL: before and after

| Version / scope | Passed | Failed | Skipped | pytest console duration |
|---|---:|---:|---:|---:|
| Unchanged main, complete suite | 280 | 6 | 1 | 170.60 s |
| Initial CI branch, complete suite | 280 | 6 | 1 | 282.39 s |
| Corrected branch, complete suite | 288 | 0 | 1 | 200.51 s |
| Changed tests, SQLite compatibility | 22 | 0 | 0 | 8.97 s |

The initial six failing test identities match exactly between main and branch:

- Excel: document/filter/type export; permissions/invalid-query response.
- Historical PDF: Pangea dates/review/court scope; filtering/empty denominator.
- Precedent usage: endpoint permissions/pagination/PDF reconciliation.
- NLP PDF: processing coverage without a legal-review claim.

### Confirmed fixture cause

The external observer recorded PostgreSQL SQLSTATE **25001**, with
`SET TRANSACTION ISOLATION LEVEL must be called before any query`. Django
`TestCase` wrapped fixture writes and the export request in the same transaction.
The endpoint correctly attempted repeatable-read/read-only isolation, which cannot
be applied after those writes. SQLite did not expose this transaction-boundary error.

`SnapshotTestCase` now uses real PostgreSQL transaction boundaries and preserves
SQLite TestCase behavior. Four affected fixture classes inherit it. Every original
HTTP/content assertion remains. Administrative flush is restricted to a disposable
`test_datumlex_*` name; TRUNCATE guards are restored in `finally`. A new regression
confirms history guards remain enabled and still reject actual TRUNCATE attempts.
Application isolation, mutation and revision guards were not weakened.

### Confirmed source portability defect

Correcting fixtures exposed a Pangea sample-ordering difference. PostgreSQL's
descending null ordering placed unknown update dates ahead of known dates;
SQLite placed them last. In unchanged main, an external deterministic oracle
returned `[unknown, latest, older]` instead of `[latest, older, unknown]`.
The original PDF scenario passes on main with SQLite but is masked by SQLSTATE
25001 on PostgreSQL. This is an inherited database-specific behavior, not a CI regression.

`pangea_report.py` now explicitly uses descending `source_updated_at` with
`nulls_last=True`. The only product behavior change makes this order consistent.
A new test specifies the same order on both databases. The complete final suite
includes both new regressions, explaining 289 collected tests instead of 287.

The one optional real-corpus test already depended on `NLP_REAL_ROOT`; that input
was absent. Synthetic engineering tests do not establish legal corpus approval or
real-data quality. No new optionality was introduced to approve the pipeline.

## Windows validation

The first sandbox run had 13 passes and one script-signing-policy failure in a
temporary schedule-plan test. The same suite outside that sandbox passed
**14/14**, in **11.52 s** console time (JUnit: 11.316 s). It used mocked registration
and `WhatIf`; no actual task was installed. This was an environmental restriction,
not a scheduler product regression.

## Invalidated local experiment and isolation correction

An auxiliary run accidentally shared a disposable test database with an active
validation. Its results, including history-guard/flush errors, were invalidated;
they are not treated as product failures or acceptance evidence. No real database
was involved. `config.ci_settings` and the runner now assign a distinct
`test_datumlex_ci_<run>` name for every run and reject unsafe names. New tooling
tests verify uniqueness and pre-connection rejection. The final 288-pass run used
a unique database. The earlier main/branch comparison used separate databases and
was unaffected. Invalid-run logs are retained with explicit invalid labels.

## Required gates and merge protection

Both Secondary Builds declare `needs: [commit-backend, commit-frontend]`.
The existing required contexts, `Test 1 - Reference idempotency` and
`Test 3 - NLP evidence integrity`, aggregate every mandatory stage with `always()`.
They fail unless every prerequisite's result is `success`.

The actual inline workflow gate was executed locally for each of four stages with
`failure`, `skipped` and `cancelled`: all **12 negative combinations reject**.
The all-success case passes and records its candidate SHA. Static tests verify
the dependency wiring/context names; `actionlint` validates syntax/expressions.
The final CI tooling suite has **13 passing tests**; monitoring has **7**.

Read-only GitHub inspection confirmed one required approval, stale-review dismissal,
administrator enforcement, updated-main validation and the two required names.
Actual remote merge refusal, queued/cancelled-run behavior and notification delivery
still require an authorized hosted demonstration. No bypass or remote rule change
was applied. With strict Ruff currently failing, the real DAG must not start the
Secondary Builds; their manually executed results are diagnostic evidence only.

## Measured local stage times

| Scope | Observed time | Result / interpretation |
|---|---:|---|
| Final strict Commit Build backend | 1.732 s | Stops at Ruff, exit 1; subsequent commands must not run |
| Commit Build frontend validation commands | 60.554 s | ESLint, 10 unit tests/LCOV, 7 monitor tests and build pass |
| Secondary PostgreSQL commands | 221.766 s | Checks, migration validation/application, complete suite and coverage pass, independently executed |
| Secondary Windows pytest command | 11.52 s | 14 pass, independently executed; runner setup not measured |

These warm local timings exclude checkout, interpreter setup, initial dependency
installation and hosted queue time. They are not directly comparable performance
benchmarks: instrumentation, caches and competing local work differ. The earlier
backend component measurement was 51.910 s with independently passing units/tooling
under the discarded incremental lint approach; it does not establish final strict
stage approval. Current units separately passed 83 tests in 15.08 s, and final tooling
passed 13 tests in 6.423 s. Hosted stage duration/10-minute feedback target remains
pending. The monitor is ready to collect job start/end times separately from queue data.

Backend coverage: **3,920/4,524 lines (86.65%)**, **1,060/1,406 branches (75.39%)**;
combined Coverage.py display rounds to 84%. Frontend utility coverage is not React
UI/browser coverage. No unagreed minimum or fabricated improvement rate is claimed.

## Ruff blocker and bounded remediation

See `RUFF-DIAGNOSIS.md` for code/type/severity/file classification and the proposed
quality task. Identical tool/config/scope gives main **461** findings in 77 files
and branch **460** in 76 files: zero introduced, one corrected import-order finding.
All 460 remain strict gate errors. A read-only formatter experiment and exact
fingerprint comparison provide feasibility evidence without broad source edits.

The next step is a dedicated new Sprint 4 quality task, with small approved child
deliveries and unchanged global acceptance criteria. Do not silently add allowances,
suppress rules, change test expectations or bundle unrelated historical feature work.

## Other implemented controls and evidence

- Removed duplicate independent reference/NLP workflow executions, retained tests
  in the complete PostgreSQL suite and preserved protected check names.
- Added read-only advisory PR/process reporting and a DoR/DoD evidence template.
  Alerts do not auto-block legitimate size/age exceptions or change task state.
- A real read-only sample collected 53 PR records, 5 open PRs and 20 test-workflow
  runs. Its window is explicit; it is not a retrospective sprint reassignment or
  proof of improvement on Sprint 4 tasks not yet executed. Review state is a snapshot,
  not proof that a merge violated policy at its original time.
- Updated transitive `cross-spawn` to 7.1.2 within existing constraints after
  critical/high advisories; the post-update npm audit reported zero vulnerabilities.
- New/changed CI and fixture code passes full Ruff independently. Global lint is
  still blocked. No unrelated formatting cleanup has been applied.

## Render risk before the first merge

Both observed services (`datumlex-demo-api`, `datumlex-demo-web`) track main and
deploy on commits. They can publish an integrated main SHA before its CI finishes.
A passing PR candidate is not sufficient evidence for the post-merge SHA.
API build currently also applies migrations and runs support bootstrap.

Before any authorized CI merge, explicitly authorize and verify a pause of
auto-deploy on both existing services, keeping the current release running. No such
pause has been applied. Render's alternative `After CI Checks Pass` must be assessed
carefully because neutral/skipped checks count as passing; it is not claimed configured.
Source: [Render deploy behavior](https://render.com/docs/deploys).

Only after CI is approved and integrated may the CD branch be created. One publisher,
exact successful main SHA, controlled migrations, health/smoke checks, deployment
records and compatible rollback remain deferred. No production validation was invented.

## Artifacts, review and remaining work

Local raw evidence under `output/ci/`: `main-postgres.xml/log`,
`branch-postgres-before.xml/json`, `main-reference-order.xml/log`, `integration.xml/json`,
`branch-postgres-final.log`, coverage XML/HTML, `changed-tests-sqlite.xml`,
`windows.xml`, `unit.xml`, `gate-tests-final.log`, `process-monitor-tests.log`,
stage timing JSON, Ruff JSON comparison/dry-run and process JSON/Markdown.
These generated files are ignored by Git. Summaries are versioned as documentation;
future authorized Actions runs will publish their own artifacts, not these local runs.

The first PR description is prepared locally at `output/ci/pr-description.md`.
After quality remediation and explicit publication authorization, review the diff,
create small English Conventional Commits and use the following commands from
the isolated checkout. They are instructions only and have not been executed:

```text
git push --set-upstream origin ci/two-stage-build
gh pr create --repo DatumLex/datumlex-core --base main --head ci/two-stage-build --draft --title "ci: add strict two-stage validation and process monitoring" --body-file output/ci/pr-description.md
```

Identify the actual new Sprint 4 CI/quality issues before publication. #209/#168
are diagnostic references only and must not be automatically closed. No task was
invented, created or transitioned. Independent review and applicable PO acceptance
remain pending. The separate documentation repository has companion local edits;
its files cannot be included in a core PR and need a separate authorized action.

Do not mark the increment Done or start CD until strict lint, authorized hosted
validation, review and CI integration are complete. The next decisions belong to
the development team as the internal customer, using the bounded alternatives in
the Ruff diagnosis.
