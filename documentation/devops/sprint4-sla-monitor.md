# Sprint 4 task SLA monitor

Date: December 8, 2026, America/Sao_Paulo. Status: implemented and validated locally
on feat/sprint4-sla-monitor, updated onto the current main for authorized publication.
The hourly monitor is not merged, scheduled or activated remotely.
No changes were made to PRs 215/216, main, deployment providers or production data.

## Verified access and scope

The requested initial commands were executed: gh auth status, gh project list
--owner DatumLex, gh project field-list 1 --owner DatumLex, and gh project item-list
1 --owner DatumLex --format json. Authentication is Bima0195. The CLI has project,
repo and workflow scopes; no scope was added or token copied into repository secrets.
The project is **1 — Product Backlog**, ID PVT_kwDOEzCF4s4BiZg5. GraphQL read access
worked and viewerCanUpdate is true, but the monitor never performs Project mutations.

| Field | ID | Relevant option |
|---|---|---|
| Status | PVTSSF_lADOEzCF4s4BiZg5zhhRuSs | In progress, option 47fc9ee4 |
| Sprint | PVTSSF_lADOEzCF4s4BiZg5zhiM7wI | Sprint 4, option 662c335e |
| Assignees | PVTF_lADOEzCF4s4BiZg5zhhRuSo | Current issue assignee logins |

The initial project item list reports 161 items, but its default page did not include
the six new tasks. The implementation instead queries the six allowlisted issues
and paginates their ProjectV2 status timelines. It rejects incomplete membership,
assignee data, ambiguous membership, repeated cursors and pagination-bound overflows.

Only DatumLex/datumlex-core issues 209–214 are eligible: Trace Requirements to
Delivery; Run CI on Pull Requests; Improve Unit Tests; Test the API with PostgreSQL;
Deploy Automatically from Main; Monitor API Health. A matching Sprint 4 field and
membership in the configured project are also required. No PR or other issue is
monitored, edited or used as task evidence.

## SLA and timing semantics

The board's actual option is In progress, matched case-insensitively to the requested
In Progress. The SLA is 24 elapsed hours in UTC, including weekends. Exactly 24
hours is within the limit; a reminder becomes eligible when elapsed time is greater
than 24 hours. A new reminder is allowed no sooner than 24 hours after the actual
previous comment timestamp, while the same In progress episode remains active.
Leaving that status closes the interval and stops reminders. Reentry creates a new
episode; reassignment does not restart the status clock.

The primary source is the GraphQL ProjectV2ItemStatusChangedEvent createdAt, filtered
by exact project ID. Complete accessible timelines recover intermediate changes
between polls. Event IDs deduplicate the transition log. The issue updated_at is
never requested or used as the status-change time. Status field updatedAt is used
only as an optimistic consistency/version check immediately before a comment; it
is not used to calculate elapsed time.

If authoritative timing is absent or does not match the current snapshot, the
monitor records first_observation with an explicit limitation and starts at that
observation. It does not infer an old entry from an issue edit. Late reliable events
replace a corresponding observation while retaining the reminder episode anchor.
Initial prior-stage time is unknown; historical Sprint/membership/assignee changes
without corresponding observations are not reconstructed from unrelated timestamps.

## Implementation and persistent history

- scripts/sla_monitor.py: standard-library GraphQL/REST client, strict scope, status
  history, completed/current stage durations, SLA evaluation, reminders, restoration,
  atomic checkpoints, sanitized failure reports and dry-run CLI.
- scripts/tests/test_sla_monitor.py: synthetic API, real JSON/ZIP checkpoint tests,
  failure injection, timing boundaries, transition and deduplication tests.
- scripts/ci/pipeline.py: runs the SLA regression suite in Commit Build for this PR
  and future changes, before mandatory secondary jobs.
- scripts/ci/tests/test_pipeline_stages.py: distinguishes the single build workflow
  from the explicitly requested operational SLA workflow. The latter cannot gain
  push/PR triggers or duplicate Commit/Secondary Build jobs through this contract.
- .github/workflows/sla-monitor.yml: hourly cron at minute 17, manual dry-run and
  initialization inputs, serialized runs and artifact persistence.
- .gitignore: runtime output/sla state/reports excluded from source control.

Each non-dry run restores the latest trusted cumulative snapshot from Actions
artifacts. Trust checks require this repository, main, the exact SLA workflow and
schedule/workflow_dispatch events. A separate artifact name contains run ID and
attempt, so reruns cannot collide with earlier attempts. The ZIP is read without
extracting paths; state version, scope and size are validated. Redirected artifact
downloads do not forward Authorization to another host.

State contains the observed transition history, per-episode breach deadlines,
first detection times, timing provenance and notification references. It is
checkpointed before and after each comment and uploaded even after a partial run
failure. Metrics/report artifacts include total known time by stage, completed
In progress intervals meeting/breaching the SLA, compliance rate, current overdue
count and overdue tasks lacking an assignee. Compliance is null when no completed
In progress interval exists; zero is not substituted for missing evidence.

Persistence is cumulative artifact storage, **not an unlimited archive**. Each
snapshot includes all retained monitor history and requests 90-day retention, subject
to repository policy. Hourly snapshots refresh availability without creating Git
commits/refs that could trigger deployments. A stopped monitor, deletion, policy
change, expiry or storage failure can make state unavailable. The monitor then
fails closed rather than silently resetting its clock. Initial state creation
requires the explicit manual initialize_state input; expired trusted state requires
manual recovery. Export a periodic backup for retention beyond the artifact window.

## Notification safety and permissions

The workflow concurrency group serializes scheduled/manual runs without cancelling
an active run. Reminder comments carry a stable hidden episode marker. Before a
write, all candidate comment histories are paginated and checked; a trusted existing
github-actions[bot] marker recovers deduplication after a timeout/crash before state
was saved. Writes are not blindly retried. Status version, Sprint, membership and
current assignees are rechecked immediately before posting. These checks reduce
stale notifications but cannot create an atomic transaction across Projects and
issue comments. A status can change after the final check; that polling race is
an explicit limitation. Exactly-once delivery is not claimed under arbitrary data
deletion or external concurrent writers.

All current responsible developers are mentioned using validated GitHub logins.
If no assignee exists, no arbitrary user is mentioned: the overdue condition is
recorded and surfaced in metrics, with no comment. The monitor does not assign users,
change issue state or modify Project fields.

Minimum workflow repository permissions are contents:read, actions:read and
issues:write. The automatic GITHUB_TOKEN reads artifacts and posts issue comments;
it has no contents/deployments/packages write or OIDC permission. Project queries
use a separate **SLA_PROJECTS_TOKEN**, because a repository-scoped GITHUB_TOKEN
cannot read organization Projects. The needed scope is read:project for classic
read-only queries, or an approved GitHub App/fine-grained equivalent with organization
Projects read access and Issues read access to this repository. No Project write
permission is required. A short-lived App credential needs an approved renewal
mechanism before substituting it for the configured secret.

Repository secret names and inherited organization-secret names were checked: no
SLA_PROJECTS_TOKEN is currently available. This blocks hosted activation, not local
CLI access. No token was generated, exposed, or taken from the CLI and uploaded.
Configure the credential through approved secret management, not chat or Git.
See [Projects API authentication](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects)
and [Projects with Actions](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/automating-projects-using-actions).

## Local operation and actual validation

```text
python -m unittest discover -s scripts/tests -p test_sla_monitor.py -v
python scripts/sla_monitor.py --dry-run --use-gh
```

The local gh transport is query/read-only and refuses issue-comment writes and
GraphQL mutations. Notification and remote state-restore CLI modes additionally
require official main Actions context. Dry-run does not post comments or persist
new history; it writes only its requested local report/projected metrics. Hosted
dry-run may download an existing state locally but never uploads a new state snapshot.

Final local validation: **27 tests passed**, zero failures. Strict configured Ruff
reported no diagnostics in the two new Python files. actionlint accepted the new
workflow. No unrelated full-application success is claimed. Unit coverage of the
monitor is 243/309 statements (78.64%) and 89/134 branches (66.42%), combined 74.94%.
It does not cover a real hosted artifact round trip or a live comment write.

| Required scenario | Observed local result |
|---|---|
| Backlog | No reminder regardless of age |
| In progress under 24 hours | No reminder |
| In progress over 24 hours | Responsible developer mention and checkpoint |
| No assignee | Overdue metric/breach history; no comment |
| Status change/reentry | Clock closes; intermediate timeline events retained; new episode |
| Duplicate prevention | No repeat before 24 hours; marker recovery after ambiguous POST |
| API access failure | Sanitized HTTP 403/CLI error; no unauthorized/partial-read-driven writes |

Additional tests cover exact deadline, timeline pagination, first-observation
fallback, late events, dry-run immutability, scope mismatch, stale status version,
corrupt/foreign/expired state, explicit bootstrap, query-only Project access and
trusted-main CLI guards. The initial real dry-run found an unhandled Iteration
field union variant; the parser was corrected to ignore unrelated field variants,
with a regression test. That failed attempt is not presented as a passing result.

The final successful read-only live snapshot was observed at
2026-12-09T01:24:03.242471Z (December 8, 22:24 in Sao Paulo). All six tasks are
Backlog/Sprint 4. Issue 209 is assigned to pedromattos11; issues 210–214 have no
assignees. All six have reliable Project status events. Overdue count: 0;
notifications planned: 0; notifications posted: 0; completed SLA intervals: 0;
compliance rate: null. No persistent live state file was created. These are real
read-only observations, distinct from the synthetic overdue test fixtures.

## Activation checklist and limitations

1. Control the known automatic-deploy risks before any branch publication. The
   user has subsequently authorized pushing this feature and opening its PR. This
   does not certify the unresolved external deployment hold or activate the monitor.
   Nothing in this task edits PRs 215/216 or their branches.
2. Configure SLA_PROJECTS_TOKEN with approved minimum read access and expiry/rotation.
3. Review/publish the feature separately and follow the existing main approvals and
   protection. Do not bypass them or enable the workflow on an unreviewed ref.
4. After authorized integration, dispatch dry_run=true and inspect the report.
5. Dispatch dry_run=false/initialize_state=true once for explicit first initialization.
   Confirm a trusted state artifact; verify the next hourly run restores it.
6. Verify real notification behavior under controlled conditions and record actual
   run/comment/artifact URLs. Those hosted results do not exist yet.

The scheduler is configured hourly but Actions can queue/delay scheduled runs.
Detection and repeated reminders occur on eligible polls, not at a guaranteed exact
second. API failures, removed history, clock anomalies and artifact loss fail closed
and remain visible as failed runs/reports. Public artifact visibility and retention
must be reviewed before production activation. No database, provider service, paid
infrastructure or deployment pipeline is needed for this task monitor.

Evidence: evidence/sprint4-sla-validation-2026-12-08.json and the accompanying final
unit-test log. Runtime reports remain under output/ci locally. Source contribution
authorship is Bima0195; future issue comments use the actual GitHub Actions bot
identity rather than impersonating a developer.
