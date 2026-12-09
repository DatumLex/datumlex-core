> Historical December 6 validation. Current workflow and evidence: [December 8 report](SPRINT-4-CI-2026-12-08.md). The statements below describe the earlier source/layout only.

# CI implementation: technical validation report

## Authorized quality remediation — final local results

The user authorized local remediation after the diagnosis. All local blockers are
now eliminated; publication, hosted validation, independent review and merge remain
pending approval. Tested source: `f562f26ea86d2272be99d60f5bdd5eff82ab1ffc`, with a
clean working tree at execution. Subsequent changes are documentation only.

| Validation | Final result |
|---|---|
| Exact configured repository-wide Ruff | **0 findings**, exit 0; same configuration/rules |
| Backend Commit Build | **84 unit tests**, **14 CI tooling/gate tests**, configuration and strict lint pass |
| Frontend Commit Build | Locked install, **10 tests**, **7 monitor tests**, ESLint, coverage and build pass; npm reports 0 vulnerabilities |
| PostgreSQL Secondary Build | **290 passed, 1 inherited optional real-corpus skip**; migrations and coverage pass |
| Existing tools added to Secondary Build | **6 doctrine + 18 NLP tests pass**; their failures propagate to the stage result |
| Windows Secondary Build | **14 pass** |
| Original test preservation | **297 existing test methods retained; no assertion AST changes** |
| Workflow validation | actionlint passes; actual required-gate positive/negative tests pass |

Both Commit Builds completed before either Secondary Build started in the local
validation driver. Actual hosted scheduling, protected merge refusal and the
Python 3.13/Node 24 Actions runtime are still pending authorized GitHub execution;
local runtimes were Python 3.12 and Node 22.

| Complete local command stage | Duration | Result |
|---|---:|---|
| Commit backend, including pinned pip install | 40.250 s | pass |
| Commit frontend, including npm ci | 58.750 s | pass |
| Secondary PostgreSQL, migrations/backend/tools/coverage | 191.203 s | pass |
| Secondary Windows fixtures | 10.625 s | pass |

Interpreter provisioning, GitHub checkout, queue time and artifact transfer are not
part of these local durations. Exact logs and per-command timings are under
`output/ci/final-quality-run/`. This is a local feedback measurement, not a claim
that the hosted feedback objective or effectiveness on new Sprint 4 tasks is proven.

### Batch results and preserved behavior

The progression was **460 → 367 → 18 → 0**. The safe phase resolved the 94 identified
findings; splitting one alias import into two lines exposed one additional E402.
The mechanical phase removed all 347 E701/E702 with equivalent ASTs in 31 files
and also resolved the two I001 cases containing `import django; django.setup()`.
The final 18 E402 occurrences represented the reviewed bootstrap cases across
10 scripts and were removed without changing effective paths or insertion order.
A new regression imports each standalone script from a temporary working directory
with network access prohibited and verifies its project/backend paths.

One F401 autofix attempt removed a genuine public reexport: consumers import
`classify` from `corpus_catalog`, despite no use inside that module. Tests rejected
the batch before commit. `classify` and `folded` remain available as explicit
reexports of the same objects; a new identity test protects that contract. The
other four unused names were removed without changing their modules' behavior.
No expected result or assertion was changed to make the batch pass.

An initial formatter wrapper passed CRLF input through Windows text translation,
creating extra blank lines and I001 noise. Those local results/commits were
invalidated and replaced before publication. Input normalization was corrected,
only the mechanical targets were restored to their tested safe-phase state, and
all accepted mechanical batches were rerun with AST checks and tests. This tooling
issue is not counted as an application defect or left in the final branch.

Every accepted batch was tested before its commit. The branch contains **32 quality
commits** separately from structural CI commits, including 17 automatic batches,
9 mechanical batches, 4 manual bootstrap batches and 2 compatibility/import commits.
The accepted quality range is `a7df118..b01745b`. The additional `f562f26` commit
only adds existing tool suites and failure propagation to Secondary Build.
New noqa allowances: **0**. Ruff configuration matches the original main byte-for-byte.

Current backend coverage is **3,968/4,602 lines (86.22%)** and
**1,078/1,434 branches (75.17%)**. Formatting changes the measured line/branch
structure, so this must not be interpreted as a before/after quality trend. Coverage
is collected for backend src, not a claim of complete collector/browser/legal coverage.

### PR boundary and team approval

The quality range changes **77 files, +3,712/-1,808 lines**, largely expansion of
compact code. An independent quality PR is recommended to keep it separate from
workflow/security/dependency review; small commits alone do not make a combined
5,520-line change small. No independent branch or PR has been created or published.
If the team approves extraction onto main, include the isolated Excel import-order
correction already included in the earlier transactional-fixture commit; otherwise
main's original extra I001 would remain. Revalidate that proposed base independently.
Do not cherry-pick the transaction/ordering behavior changes as if they were formatting.

The two feature stages remain CI then CD. Any supporting quality PR or companion
publication in the separate documentation repository requires its own explicit
approval. Preserve the required review/current-main policy and verify a pause or
approved CI-gated configuration for **both Render services before any main merge**,
including a supporting quality merge. No remote trigger has been changed.

The development team is the internal customer. Link the actual new Sprint 4 tasks
and capture their task → PR → checks → review → integration evidence after authorized
publication. Do not automatically change old task status or claim that new sprint
work has used a process that is only prepared locally. CD remains deferred until
CI approval and integration. Results are ready for the user's review, not merge authority.

Machine-readable closure: `docs/operations/evidence/ci-quality-remediation-2026-12-06.json`.
The original investigation below is historical evidence of the problems encountered.

## Initial investigation (historical)

Date: 2026-12-06, America/Sao_Paulo. Internal customer: the DatumLex development
team, which needs a reliable integration, validation, publication and monitoring
process for **new Sprint 4 tasks**. Prior sprint findings are diagnostic inputs,
not authorization to reexecute their feature scopes.

## Outcome and acceptance status

Two-stage CI and advisory monitoring are implemented locally on
`ci/two-stage-build` in the isolated `datumlex-ci-sprint4` checkout. The original
checkout, pending automation work and application database were preserved.

PostgreSQL regressions, Windows compatibility, frontend tests/build and CI tooling
pass. **At the initial investigation, strict Ruff blocked CI with 460 inherited diagnostics; the authorized remediation above has resolved them.**
No rule was disabled, no new skip/xfail was introduced, no existing assertion was
weakened and no diagnostic inventory grants a waiver. Local passing commands are
not an approved hosted pipeline, an accepted increment or a completed DoD.

No push, PR creation, merge, deploy, task status change or remote configuration
mutation has occurred. CD implementation has not started.
At that initial snapshot, implementation was uncommitted. It is now organized in local commits; no published commit or PR number is claimed.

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
was applied. During the initial Ruff failure, the real DAG could not start Secondary Builds; those first manually executed results were diagnostic evidence. Final local stage-barrier execution is recorded above.

## Initial local stage measurements (historical)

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
All 460 were strict gate errors at the initial snapshot; the final count is zero. A read-only formatter experiment and exact
fingerprint comparison provide feasibility evidence without broad source edits.

The approved local batches above completed the technical cleanup; task linkage, independent acceptance and hosted evidence are still required. Do not silently add allowances,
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
