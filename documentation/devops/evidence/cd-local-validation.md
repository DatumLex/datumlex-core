# Local CD and API monitoring validation

Scope revision: the compatibility robot, its policy, exclusive tests and target
report prerequisite have been removed. This record supersedes the earlier local
compatibility validation. No compatibility robot is part of this delivery.

Branch: `cd/automated-deployment`, updated onto main `399f68e`. Changes remain local,
uncommitted and unpublished. No production requests, database sessions, migrations,
provider changes, deploys, pushes or merges were performed by these validations.

## Actual results

| Check | Result |
|---|---|
| CD and API health unittest suite | 19 passed, 0 failed; 0.085 seconds in coverage run |
| CI control unittest suite | 21 passed, 0 failed; 9.375 seconds |
| Ruff checks and formatting, new scripts | Passed |
| Both workflow YAML files, triggers and minimum permissions | Parsed and assertions passed |
| Whitespace check after preserving LF endings | Passed |
| Existing CI YAML, stage commands, integrity-gate tests and SLA paths | Unchanged from base |

The only modified existing file is `scripts/ci/tests/test_pipeline_stages.py`:
it permits the explicitly named operational workflows and adds two regression
tests for unknown publishers, preserved SLA allowance and duplicate CI stages.
No quality rule, required stage or application expectation was disabled.

The CI control tests use controlled failures and mocks. Printed migration commands
in those tests are mocked stage-runner expectations, not production migrations.
These results do not constitute a full new Commit Build or Secondary Build run.

## Coverage

Combined statement/branch coverage, excluding tests:

| Script | Statements | Missed | Branches | Partial branches | Coverage |
|---|---:|---:|---:|---:|---:|
| `deploy_render.py` | 126 | 30 | 46 | 5 | 73% |
| `monitor_api.py` | 35 | 9 | 8 | 1 | 77% |
| Total | 161 | 39 | 54 | 6 | 73% |

No hosted uptime, deployment duration, actual rollback or production success is
claimed. Provider calls and health requests in these tests are simulated.

## Demonstrated controls

- Wrong, failed, stale, skipped or incomplete CI cannot approve publication.
- Exact SHA, current main and all mandatory stage/integrity jobs are required.
- Readiness evidence must reference the approved SHA and remain unexpired.
- Render auto-deploy or unexpected service identity blocks every deployment POST.
- Existing API health must confirm PostgreSQL before publication.
- Fake deployments pin the SHA and verify it before frontend progression.
- Main advancing, provider failure, mismatched SHA or timeout interrupts delivery.
- API monitoring succeeds immediately, recovers after a simulated transient failure,
  or fails after at most three attempts without exposing raw error details.
- Dry-run uses only mocked GitHub GET requests and never calls Render.

## Activation boundary

CD and health workflow files are now in `.github/workflows` in the local branch.
No hosted workflow was activated. Before real publication, review environment
protection, secret name/access, recovery/migrations and external provider triggers.
`CD_ENABLED` and explicit readiness remain required; no remote values were changed.
The hourly health schedule only takes effect after integration into default main.

## Pre-publication verification

The official main advanced through PRs #217 and #218. The local CD branch was
fast-forwarded to `399f68e6cf76a16829761b2125d830dc1b6ae328`, and the small
workflow inventory adjustment was reapplied while preserving all SLA trigger
assertions and the additional period unit tests. CD/health tests passed again
(19 tests, 0.047 seconds); SLA tests passed unchanged (27 tests, 0.180 seconds).
GitHub maps the configured author email to Bima0195 on existing commit `eca1887`.
The private email-list API is unavailable to the current token; no extra scope
was requested.

Render auto-deploy was rechecked and remains off for both services. Publication
is blocked by unresolved Vercel deployment risk: official main `399f68e` has a
successful Vercel deployment status, while `frontend/vercel.json` is absent on
main. This does not establish whether a branch push would publish to production,
but the no-real-deployment constraint cannot be guaranteed. No branch push or
PR creation was attempted. Railway settings remain owner-reported only.
