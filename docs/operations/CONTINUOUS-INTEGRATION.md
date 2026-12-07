# Two-stage continuous integration

Status: local implementation on `ci/two-stage-build`, based on main
`bc45cda8cf0546f6814943beb83c97ef17d87ec4`. Publication, hosted execution,
independent review and merge are pending authorization. CD has not started.

## Scope and stages

`testes.yml` consolidates the previous test/coverage and reference/NLP workflows.
It runs on PRs targeting main, pushes to main and manual validation. PR execution
checks GitHub's merge candidate; main execution checks the integrated SHA.
No path filters omit validation. `scripts/test-report.py` remains available for
the existing local SQLite HTML report and is not duplicated in Actions.

| Stage | Work | Timeout |
|---|---|---|
| Commit Build (backend) | Strict Ruff; CI tooling tests; Django checks; database-free unit selection | 10 minutes |
| Commit Build (frontend) | Locked install; ESLint; frontend tests and LCOV; monitoring tests; production build | 10 minutes |
| Secondary Build (PostgreSQL) | Missing migrations; fresh migrations; complete backend/ETL/NLP regression; branch and line coverage | 20 minutes |
| Secondary Build (Windows) | Existing scheduling-plan, file locking and source collection regressions | 10 minutes |

Both Secondary Builds require both Commit Builds through `needs`. Unit tests are
repeated within the full PostgreSQL regression for vendor behavior and complete
coverage; independent workflows no longer repeat integrity suites or frontend builds.
The two existing required contexts aggregate all mandatory stages and fail if any
stage fails, is skipped or is cancelled. Local tests execute the actual inline gate
code for each failure combination. Hosted merge blocking still requires a real PR.

Artifacts: PostgreSQL JUnit, coverage XML/HTML and command/SHA/duration metadata;
frontend build and LCOV. Retention is 14 days. Coverage measures exercised code;
no arbitrary threshold is invented. Existing browser scenarios are not claimed as run.
The 10-minute objective is not a measured hosted result. Actions uses Python 3.13
and Node 24; local validation uses installed Python 3.12 and Node 22.

## Isolation

`check.py` disables dotenv and removes inherited provider/support credentials.
Units use in-memory SQLite. `config.ci_settings` accepts only loopback PostgreSQL
with database and username `datumlex_ci`; every run creates a unique
`test_datumlex_ci_<run>` database to prevent concurrent validation interference.
Unsafe remote hosts, application database names and other users are rejected
before connecting. The Actions service has disposable credentials and no real
volumes. Never reuse an application database or a production restore for tests.

PostgreSQL export tests require real request transaction boundaries: fixture writes
must commit before the request sets repeatable-read/read-only isolation. The new
`SnapshotTestCase` uses TransactionTestCase for PostgreSQL and preserves TestCase
for SQLite. All expected HTTP responses, file-content assertions and data integrity
checks remain unchanged. Only administrative fixture flush temporarily lifts the
TRUNCATE guard, restricted to `test_datumlex_*` databases with restoration in
`finally`; mutation/revision guards stay active throughout test execution.

## Strict lint and inherited debt

The initial inspection found 461 Ruff diagnostics across backend, ETL, NLP tools
and scripts, mostly imports and compact statements. Fixing one touched test's import
order leaves 460. Frontend ESLint has zero. `lint-inventory.json` classifies inherited
findings for diagnosis only: **every diagnostic still fails the mandatory gate**.
Neither inventory presence nor `--write-inventory` can approve lint. Original Ruff
rules are unchanged, tests are not deselected and no expected result is weakened.
The new CI code passes the full Ruff rules independently.

An incremental allowlist was considered during preparation but was not retained,
because it would not satisfy the instruction to preserve quality criteria. Final
Commit Build is intentionally **not green** until inherited findings are fixed.
Do not merge, enable deployment or call this increment Done. Plan bounded lint
remediation in new Sprint 4 tasks; do not use this CI change to reexecute historical
feature scopes or hide a broad unrelated reformat. Secondary job commands passed
when run independently for diagnosis, but the real DAG must skip them while Ruff fails.

The transitive `cross-spawn` dependency was updated within existing constraints
after npm audit found critical/high advisories. No new frontend package was added.
The post-update install audit reported zero vulnerabilities.

## Process monitoring

`process-monitor.yml` reads GitHub metadata with read-only contents/PR/Actions
permissions. It writes summaries and JSON/Markdown artifacts (30-day retention),
never comments, labels, issue status, protection rules or other remote mutations.
It runs on PR metadata changes, manual request and weekdays at 12:30 UTC/09:30 BRT.
`pull_request_target` checks out trusted main only and executes no PR code or
dependencies. First activation waits until the trusted script reaches main.

Advisories flag more than 500 added/deleted lines, reviewable PRs over one UTC
weekday old, absent independent approval/task link and explicit merge conflicts.
Drafts do not receive overdue/review alerts. Unknown mergeability remains unknown.
Weekday age excludes weekends, not holidays or local office hours. Exceptions are
documented in the PR and do not automatically fail quality gates.

Metrics retain PR sizes/durations, merges by date/author, first independent review
time, pending reviewers, conflicts, CI outcomes and individual job execution times.
Queue timestamps remain separate. Sample windows and pagination completeness are
explicit. Empty samples produce null rates. DoR/DoD section detection proves only
presence, not human acceptance. Historical metrics are not retrospectively assigned
to a sprint solely by date. Deployment/recovery metrics remain pending CD.

## Remote controls observed on 2026-12-06

Main requires one independent review, dismisses stale reviews, enforces protection
for administrators and requires updated-main validation plus these contexts:

- `Test 1 - Reference idempotency`
- `Test 3 - NLP evidence integrity`

Names remain unchanged as aggregate gates. Auto-merge and deletion of merged
branches are currently disabled. A historic `sonar.yml` remains registered in
Actions but is absent from main; it has not been remotely disabled or recreated.
After authorized publication, verify real checks, keep strict-main/review rules
and assess enabling conditional auto-merge/merged-branch deletion. No setting was
changed. Gate tests do not prove that a pending review blocks an actual remote merge.

## Mandatory pre-merge deployment decision

The confirmed Render workspace has `datumlex-demo-api` and `datumlex-demo-web`,
both tracking main with `autoDeploy=yes` and `autoDeployTrigger=commit`.
Main's post-merge CI can therefore still be running when Render starts deployment.
A passing PR candidate does not eliminate this race for the integrated main SHA.
The API currently runs migrations and `bootstrap_support` in its build command.
Blueprint service names differ from live names and must not be applied blindly.

Before authorizing the CI merge, explicitly authorize an administrator to pause
auto-deploy on **both** existing services and verify the result. This is the most
deterministic transition while CD is not implemented: the current healthy release
stays running, main CI can finish, and subsequent publication still requires
authorization. Do not assume this document changes that setting.

Alternatively, Render offers `After CI Checks Pass`, but considers neutral/skipped
checks passed. Evaluate it only with the non-skippable aggregate failure gates and
validate behavior in an agreed safe environment. It is not claimed configured.
In the later Actions-driven CD design, disable the independent commit trigger to
avoid duplicate publishers, deploy only the successful main SHA and inspect the
actual deployed SHA. Do not implement that phase before CI integration approval.

Reference: [Render deployment behavior](https://render.com/docs/deploys).

## Reproduction and safe demonstrations

Install existing backend dev requirements and run `npm ci` inside frontend.
From the repository root, using that Python environment:

```text
python scripts/ci/lint.py backend
python scripts/ci/lint.py frontend
python -m unittest discover -s scripts/ci/tests -v
node --test scripts/ci/tests/process-monitor.test.mjs
python scripts/ci/check.py unit
```

Inside frontend: `npm test` and `npm run build`; native coverage uses the exact
Node command in the workflow. For integration, create a separate PostgreSQL 17
container with disposable user/database `datumlex_ci`, set `CI_DATABASE_URL` to
its loopback port and run `python scripts/ci/check.py integration`. Remove only
that identified test container after retaining evidence. Never use real DB volumes.

Windows commands run inside backend:

```text
python -m pytest --ds=config.test_settings -q tests/test_extraction_automation.py tests/test_elt_runtime.py tests/test_local_scheduler.py tests/test_stj_documents.py
```

Scheduling tests use temporary copies, mocked registration and `WhatIf`, never
real tasks. A sandbox execution-policy error must be recorded separately from
an unrestricted rerun; it is not evidence of a product regression.

For the professor: show task/readiness links, stage dependencies, unchanged
required context names and local reports. After publication is authorized, use a
disposable test PR for a failing unit assertion, then a failing integration fixture,
then restore both. Verify skipped dependent stages and failed aggregate checks;
attempt merge without approval and capture actual blocking evidence. No intentional
failure belongs on main or production. Show monitor fixture alerts separately from
the real read-only sample. Record independent review, authorized merge and main CI
before starting CD. Notifications depend on GitHub subscription/settings; no external
notification delivery has been demonstrated by local tests.

## Publication boundary and remaining acceptance

No push, PR creation, merge, production deploy or remote setting update has been
performed. Prepare the first core PR as a draft from `ci/two-stage-build` to main;
identify the actual new Sprint 4 CI task before publication. References to #209 and
#168 are diagnostic only and must not auto-close broader historical tasks. The separate
documentation repository has companion local edits on a branch of the same name;
a core PR cannot include another repository's files. Its publication needs a
separate approved repository action. The second planned **core** PR remains CD.

See `CI-VALIDATION.md` for actual results, stage times and remaining limitations.
Method: [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html),
[DoR](https://github.com/DatumLex/documentation/blob/main/agile/definition-of-ready.md),
[DoD](https://github.com/DatumLex/documentation/blob/main/agile/definition-of-done.md).
Workflow installation alone does not prove improved integration frequency or acceptance.
