# Pre-merge Render publication hold: proposed procedure

Status: proposal only; no remote setting, deploy, queue or running instance changed.
Internal customer: the DatumLex development team. This hold must cover any quality
or CI merge, not only the future CD implementation.

## Read-only evidence

Inspection on 2026-12-06 confirmed the existing backend `datumlex-demo-api`
(`srv-dbed9d0473hc73cuknh0`) and frontend `datumlex-demo-web`
(`srv-dbed5jrrjlhs73fall7g`) both track `main` with `autoDeploy=yes` and
`autoDeployTrigger=commit`. A merge can therefore start publication before the
integrated main SHA finishes CI. Passing PR checks alone does not remove that race.

Both inspected live deploys use `bc45cda8cf0546f6814943beb83c97ef17d87ec4`:

- API: `dep-dc1kdmrl550s73eokb3g`, live, API-triggered.
- Web: `dep-dbvm8g8ae00c73br8jhg`, live, commit-triggered.

The five latest records for each service contained no in-progress status at this
inspection. This is a snapshot; service settings and queues must be rechecked just
before an authorized hold/merge. No smoke result is inferred from a live status.

## Strategy requiring separate explicit authorization

1. Obtain explicit permission to pause automatic deployment on **both existing
   services**, separately from permission to publish a branch/PR or merge it.
2. Re-read linked repository/branch, current auto-deploy settings, live deploy IDs
   and SHAs, and pending/in-progress deploys. Record the baseline without reading
   credentials. Do not create resources or change build/runtime/database settings.
3. Change only Auto-Deploy to **Off** for API and web. Verify both settings through
   a fresh read and retain the current healthy release. Do not issue a manual
   deploy, restart, migration, rollback or compensating rebuild to test the switch.
4. Check for already queued/running deployments: changing a future trigger is not
   proof that an existing deployment stopped. Do not cancel or replace one without
   its own authorization; resolve the state before proceeding to an approved merge.
5. After authorized publication, review the quality PR on updated main and require
   the current mandatory checks. Merge only with explicit approval. Record the
   actual integrated SHA and leave both publishers held.
6. Update CI onto that actual main, replaying **CI-only** commits, then rerun all
   Commit/Secondary Build validation and hosted checks. Re-review changes/approvals
   affected by the new base. Do not use earlier combined-branch results as proof
   that the integrated SHA passed. Authorize its merge separately; keep the hold.
7. Only after approved CI integration, create `cd/automated-deployment` from updated
   main and prepare the one-publisher, exact-validated-SHA CD implementation. Its
   production settings/deployment still need explicit authorization.

## Why this transition

The temporary hold is deterministic while CI/CD is being introduced: it does not
replace the running release and does not depend on a newly installed workflow's
timing. Render's native `After CI Checks Pass` option is an alternative only after
separate assessment: Render accepts neutral/skipped conclusions as passed, while
our required aggregates demand success of every mandatory stage. Do not combine
native commit publication and an Actions publisher or automatically restore the
current commit trigger once Actions-driven CD is adopted.

Reference: [Render deployment behavior](https://render.com/docs/deploys).

## Approval and recovery boundaries

No hold has been applied by this document. If a setting read or approval is missing,
do not merge. Preserve existing production data and the current release. Changing
auto-deploy behavior is not permission to deploy, migrate or roll back. Any recovery
must account for database compatibility; reverting code does not revert migrations.
After future authorized work, verify settings and actual service health/version
instead of assuming the previous configuration or release is still active.
