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

## PR #220 corrective validation

After explicit publication authorization, commit `a5c2e85` was pushed and
[PR #220](https://github.com/DatumLex/datumlex-core/pull/220) was opened by Bima0195.
The first hosted CI run failed:
https://github.com/DatumLex/datumlex-core/actions/runs/48442242409

Its Commit Build failed after 11.757 seconds at strict backend lint: two new
E731 diagnostics in `deploy_render.py`. Dependency checks passed. Secondary jobs
were skipped, the required gate failed, and its sibling matrix job was canceled.
This demonstrates failure propagation; it does not demonstrate a complete build.

SonarCloud reported two high-severity path-injection alerts at report writes in
`deploy_render.main` and `monitor_api.main`. Fix: remove the arbitrary `--output`
option entirely and use constant repository-relative report files. No alert,
security rule or quality requirement was suppressed. Replace the two assigned
lambdas with ordinary functions to satisfy the exact CI Ruff configuration.

Local corrective results: strict backend lint reported zero diagnostics; 20 CD/API
health tests passed in 0.072 seconds, including relative traversal and Unix/Windows
absolute output-path rejection for both commands. Existing CI-control tests passed
(21 tests, 7.505 seconds) and SLA tests passed unchanged (27 tests, 0.159 seconds).
The previous coverage table describes the initial revision, not this correction.
Hosted CI and SonarCloud must rerun before the correction is considered remotely
validated. No merge, manual deployment or production database change was made.

The follow-up run `48443995374` passed Commit Build and started both Secondary
Builds. SonarCloud removed the two high-severity file-path findings but identified
an additional medium API-traversal finding in URL construction. The publisher now
rejects non-allowlisted hosts, repositories, service IDs, endpoint shapes and
deployment identifiers before constructing a request. Encoded traversal and query
injection are rejected. Local validation after this change: 22 CD/health tests
passed in 0.064 seconds and the exact strict backend lint reported zero findings.
Hosted security revalidation remains required.

The next hosted scan still reported the API-traversal finding despite the route
allowlist. The request builder was therefore hardened further: it no longer uses
the input path in the outgoing URL. It constructs canonical URLs from fixed
hosts/repository/service constants, parsed integer run/attempt/page IDs and an
allowlisted, encoded deployment identifier. The same adversarial and positive
route tests pass (22 tests, 0.068 seconds); strict backend lint remains clean.
