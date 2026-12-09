# Independent quality, CI and conditional CD deliveries

December 8 revision: the separation/provenance below remains valid for its dated
snapshot. New CI-only work consolidates the first stage and workflow, moves the
frontend build to Secondary Build, checks dependency compatibility, filters process
evidence and executes a real local failure demonstration. Current runtime equality
with the older combined snapshot is therefore not claimed. See
[the current report](SPRINT-4-CI-2026-12-08.md) for validation and limitations.

Status: two local branches and two prepared PR packets; **no remote PRs exist**.
No push, merge, deployment, task transition or remote configuration change occurred.
Internal customer: the DatumLex development team, using new Sprint 4 task evidence.

## Delivery boundaries

| Delivery | Local branch / base | Prepared scope | Current boundary |
|---|---|---|---|
| PR 1 | `fix/ruff-code-quality`, from original main | Ruff/import/style cleanup, bootstrap/public-export compatibility tests, quality evidence | Publish only after explicit permission; main merge needs review, checks and authorized Render hold |
| PR 2 | `ci/two-stage-build`, locally stacked on PR 1 | Two-stage CI, required aggregates, monitoring, isolated test settings, justified PG fixture/null-order corrections, dependency fix | Target actual main only after PR 1 integration and complete revalidation |
| PR 3 | `cd/automated-deployment` | Future one-publisher exact-approved-SHA deployment, health/smoke, records/recovery | Branch not created; implementation must wait for approved/integrated CI |

Independence means distinct review scopes, not ignoring dependencies. CI depends
on the quality result; CD depends on approved main CI. The two CI/CD feature PRs
remain separate from their supporting quality PR.

## Commit dependency audit

The approved combined tree was preserved at
`refs/codex/backups/ci-before-quality-split-20261206`. All 32 quality patches were
replayed onto unchanged main with stable patch IDs identical 32/32. The original
main's extra Excel I001 was extracted into a 33rd quality-source commit, without
changing TestCase inheritance or expected values. A separate report commit records
PR 1 evidence. Quality contains no workflow/CI runner/frontend/lockfile change.

Six CI-only commits were then replayed onto the quality tip. The predicted Excel
import/fixture conflict was resolved explicitly: quality keeps sorted original
imports; CI changes the fixture boundary and removes its now-unused TestCase name.
Its final file is byte-identical to the prior approved combined version. No quality
commit was replayed again in the CI-only range. CI runtime, tests, workflow and
configuration files match the approved combined snapshot **byte-for-byte**; the
only additions at that audit were quality-specific documentation/evidence.

CI retains all changes intentionally excluded from quality: repeatable-read test
fixtures/history guard regression, Pangea null-date portability correction, locked
cross-spawn security update, and the pipeline/gates/process monitor. No correction
was lost, hidden in formatting, or duplicated. The full file lists and old→new
commit mapping are in `docs/operations/evidence/branch-separation-2026-12-06.json`.

## PR 1 validation and known baseline

Source: `977aac8`, before its documentation-only commit. Exact Ruff: zero. Full
SQLite: **285 passed, 4 inherited conditional skips**. Tool suites: **6 + 18 passed**.
Current required PostgreSQL commands: **7 tests success** and **51 tests success
with 1 inherited optional skip**. Full PostgreSQL: **282 passed, 6 failed, 1 skipped**.

The six identities exactly match unchanged main, observed with SQLSTATE 25001.
They are preexisting export-fixture failures, not quality regressions; their fixes
are deliberately in PR 2. They are disclosed in PR 1, not deselected or waived.
Full PostgreSQL is not called green on the quality-only branch. Independent review
must assess the unchanged baseline honestly; no merge authorization is inferred.
No production database, real collection, or production credentials were used.

## PR 2 evidence and mandatory future rerun

The accepted combined-source run remains provenance evidence: backend units 84,
CI tooling 14, frontend 10, monitor 7, full PostgreSQL 290 pass/1 inherited optional
skip, tools 24, Windows 14; all local stage commands passed. After local branch
separation, full Ruff and actionlint pass, and runtime-tree equivalence is verified.
Those earlier results are **not** a new hosted run or validation of future main.

No full rerun against an actually integrated quality main is possible before that
merge is authorized/performed. It remains an explicit required step, not completed
by branch stacking or copied evidence. Actions Python 3.13/Node 24 and real protected
merge demonstrations also remain pending authorized publication.

## Post-quality-merge update without duplicates

Pinned prepared quality base: `4f5cf3a73c0a4a1a6775fce0fec54a83ad62df8e`. After explicit authorization and confirmed
quality integration (merge, squash or rebase), read actual updated main and confirm
its accepted quality contents. Then replay only CI-only commits:

```text
git fetch origin
git switch ci/two-stage-build
git rebase --onto origin/main 4f5cf3a73c0a4a1a6775fce0fec54a83ad62df8e ci/two-stage-build
```

These are future instructions; no fetch/rebase onto a fictitious merged main or
merge has been executed. A squash merge need not preserve ancestry, so verify the
accepted contents/PR record rather than relying only on merge-base ancestry. Check
conflicts individually and compare the CI-only diff. Do not replay the 33 quality
source commits a second time. If quality changes during review, update the pinned
base/mapping deliberately and rerun affected checks.

Run the full Commit Build and Secondary Build on the rebased candidate, including
locked installs, Ruff/ESLint, all units/build/tooling, disposable PG migrations and
complete regressions, existing tools suites, Windows, coverage and all required gate
failure paths. Then run hosted candidate checks after permission to publish, obtain
independent approval, and authorize CI merge separately. Revalidate main's actual
integrated SHA. Only then create the CD branch from that updated main.

## Render hold before any main merge

See `RENDER-PREMERGE-HOLD.md` for the concrete proposed sequence and read-only
service/deploy baseline. Both services still publish main on commit. Publishing a
PR is not permission to change those triggers. Obtain a separate explicit decision,
verify Auto-Deploy Off on API and web, inspect queued/in-progress releases and keep
the existing release. No deployment/cancellation/restart is authorized by a hold.
Retain the hold through quality and CI integration; do not restore an independent
commit publisher when the future Actions-driven CD path is adopted.

## Prepared PR descriptions and files

- PR 1 description: local `output/ci/pr-quality-body.md`; report/evidence is included
  in the quality branch itself. Target main after authorized base refresh/checks.
- PR 2 description: local `output/ci/pr-ci-body.md`; current review comparison is
  `fix/ruff-code-quality...ci/two-stage-build`, not a combined main diff before PR 1.
  Publish it against actual main only after quality integration/update/revalidation.
- Complete quality and CI-only file manifests are in the portable separation JSON;
  metadata-only files added for this preparation are clearly separate from runtime.
- A real new Sprint 4 quality/CI task ID still needs team confirmation. Read-only
  title searches did not confirm one; do not invent an ID or close historical tasks.
- Companion DevOps documentation is in another repository and needs a separately
  authorized publication action; these core PRs cannot include that repository.

The client-facing result is a reviewable process rollout. Demonstrate effectiveness
on new team tasks with requirement/task → PR → checks → review → integrated SHA and
later deployment evidence. Prior sprint records provide diagnosis, not permission
to rerun unrelated old stories or claim new work accepted.
