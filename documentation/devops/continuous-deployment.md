# Continuous deployment â€” Sprint 4

Status: local implementation on `cd/automated-deployment`, based on main
`399f68e6cf76a16829761b2125d830dc1b6ae328`. No push, merge, deployment,
production database access or remote configuration change has been performed.

## Scope

The compatibility robot and capacity/version policy were removed at the user's
request. There is no target scanner, CPU/RAM inventory, extension inventory or
compatibility-report prerequisite. Only essential deployment checks remain.
The existing PostgreSQL, architecture, business logic and SLA are preserved.

## Minimal CI contract change

`testes.yml` remains the only CI workflow. The updated main already includes the separately triggered SLA workflow. The
inventory test now preserves mandatory `testes.yml` and `sla-monitor.yml`, while
allowing only `cd.yml` and `api-health.yml` as additional operational files.
Both `.yml` and `.yaml` files are inspected. Operational files cannot declare
Commit Build or Secondary Build jobs. Unknown workflows fail the contract.

The CI workflow, stage commands, Ruff criteria, unit/integration selections,
PostgreSQL/Windows validation and mandatory integrity contexts are unchanged.
Regression tests verify that an unknown publisher or duplicated CI stage is
rejected and a separate SLA workflow is allowed. SLA code is unchanged from updated main; its existing schedule and manual-only
trigger assertions remain enforced.

## CD workflow

`.github/workflows/cd.yml` listens for completion of `DatumLex CI` on main.
It rechecks provenance through GitHub API, including official repository, push
trigger, workflow path, current main SHA, successful completed run, all three
mandatory stage jobs and both mandatory integrity jobs. It rejects stale,
failed, skipped, missing and duplicated stage results.

Workflow concurrency serializes publication. `workflow_dispatch` is dry-run only.
Publication requires `CD_ENABLED=true`, `RENDER_API_KEY`, SHA-bound reviewed
readiness evidence and an authorized production environment. No remote variable,
secret or environment protection was created or changed in this implementation.
The user's report of an existing secret does not confirm its name or permissions.

Before enabling, verify `render-production` environment protections and independent
reviewers in GitHub. Merely naming the environment in YAML does not configure them.
Moving workflow files locally does not execute them or enable production deployment.

## Essential environment and safety checks

The publisher verifies both existing Render service IDs, official repository,
main branch, backend/frontend root directories and disabled native auto-deploy.
The current API health endpoint must return HTTP 200, status `ok`, and database
`postgresql` before any deployment POST. It uses the application health endpoint;
no database connection string, SQL session or migration command is used by these
scripts. Required API credentials are read only from environment variables.

`CD_READINESS_JSON` contains the exact `sha`, UTC `expires_at`, `approved_by`,
`restore_test_evidence`, `migration_review_evidence` and
`external_trigger_control_evidence`. Each evidence field is a nonempty reviewed
reference. No compatibility report is required. These references are attestations,
not independently verified backups; protect editing access and review their contents.

Render still runs its existing build command, including migrations and
`bootstrap_support`. This change does not alter that command or the PostgreSQL.
A future authorized deployment may execute those existing commands: review pending
migrations and recovery before enabling it. No database migration or rollback is
automated by the new scripts.

## Exact version and evidence

`deploy_render.py` sends `commitId` explicitly, waits for the returned deployment,
requires its commit to match the CI-approved SHA and verifies live status. The
backend is smoke-tested before proceeding to the frontend. The previous SHA,
deployment ID, duration and verified SHA are recorded. A service already live at
the desired SHA is tested without another publication request. Failures stop work;
automatic database rollback is deliberately absent. Independent service updates
are not atomic and may leave a partial release requiring operator recovery.

Dry-run performs only GitHub reads and writes local evidence. It does not call
Render. Execute mode requires both `--execute` and `CD_ENABLED=true`.

## API monitoring

`.github/workflows/api-health.yml` checks the fixed API health endpoint hourly at
minute 17 and supports manual execution. GitHub schedule delivery may be delayed.
`monitor_api.py` makes at most three GET attempts, records availability, attempts,
observation time and duration, and returns failure after exhaustion. Artifacts are
retained for 30 days. Actions reports failed runs; external messaging is not set up.
The monitor never deploys, changes issues or updates SLA state.

An hourly probe may wake a free Render instance, so its first response can reflect
cold start. Retries are bounded. No uptime percentage or recovery time has yet
been measured in the hosted environment. The smoke tests are limited to readiness
and frontend HTML, not all business features.

## Local validation

Run independently without production credentials:

```text
python -m unittest discover -s scripts/devops/tests -v
python -m unittest discover -s scripts/ci/tests -v
python -m ruff check scripts/devops
python -m ruff format --check scripts/devops
```

New CD tests run in the CD workflow. Adding them to Commit Build would be a
separate change; the existing CI execution commands are preserved here.
Results and limitations are in `evidence/cd-local-validation.md`.

## Activation dependencies and recovery

Before an authorized real release: verify secret naming/access, production
environment protection, backup/restore and migration review, PostgreSQL continuity,
and Railway/Vercel trigger controls. The Render database expiration was previously
observed as December 22, 2026; no plan or expiration setting has been changed.

On failure, stop publication and inspect evidence. Revert application code only
when compatible with the current schema. A database restoration needs its own
approval and tested procedure. No real deploy, rollback or hosted validation is
claimed by the local tests. The known local Docker Gunicorn version conflict and
Blueprint drift remain separate documented issues; neither was changed here.

References: [Render exact-commit deployment](https://api-docs.render.com/reference/create-deploy),
[deployment retrieval](https://api-docs.render.com/reference/retrieve-deploy),
[GitHub workflow_run](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run).

## Evidence path security correction

Evidence destinations are fixed in code: `output/cd/deployment.json` and
`output/cd/api-health.json`, relative to the repository root. Neither command
accepts an output-path argument. CLI traversal and absolute paths are rejected
before API requests or report writes.
