# Ruff diagnosis and bounded remediation proposal

Date: 2026-12-06. Internal customer: the DatumLex development team.
Status: authorized local remediation complete; strict Ruff now reports **zero** findings.
The original diagnosis below is retained as historical before-state evidence.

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



## Original reproducible comparison (before remediation)

Both scans use **Ruff 0.16.8**, Python 3.12, the same untouched
`backend/pyproject.toml` rule configuration and the same target directories:

```text
python -m ruff check backend etl tools scripts --config backend/pyproject.toml --output-format=json
```

Main is an unchanged archive of `bc45cda8cf0546f6814943beb83c97ef17d87ec4`.
Main: **461 diagnostics / 77 files**. CI branch: **460 / 76 files**.
Fingerprint comparison (relative file, code, message and offending source text)
finds **zero new diagnostics and one removed I001** in `test_excel_report.py`, whose
imports were corrected while adapting its PostgreSQL fixture. Other new CI files
are included in the scan and produce no diagnostics. No rule/configuration changed.

The initial two workflows in main do not invoke these configured Ruff checks.
This confirms a gap in those workflows, not that the team never used static analysis
elsewhere. A historical Sonar workflow is registered but absent from this main tree.
No individual, sprint or root organizational cause is inferred from style counts.

## Codes, types and severity

| Code | Type / confirmed cause | Main | Branch | Tool severity | Contextual impact and correction risk |
|---|---|---:|---:|---|---|
| E702 | Multiple statements joined by semicolons | 201 | 201 | error | Low direct behavior impact; readability/maintenance issue; mechanical expansion must preserve statement scope |
| E701 | Compound statement suite written on one line after a colon | 146 | 146 | error | Low direct behavior impact; review indentation and exception/loop/context-manager boundaries |
| I001 | Unsorted or unformatted import blocks | 91 | 90 | error | Low style impact; medium correction risk where import order has initialization side effects |
| E402 | Module imports occur after module initialization/path/bootstrap assignments | 17 | 17 | error | Medium operational correction risk: blindly moving imports can break path or environment setup |
| F401 | Imported modules/members are unused | 6 | 6 | error | Low expected impact for these candidates; verify reexports and intentional registration before removal |
| **Total** | | **461** | **460** | **All fail CI** | No severity-based waiver |

Ruff reports all 460 as `error`; the contextual low/medium labels are engineering
triage, not Ruff severity or a CVSS/security rating. These five rule classes do not
constitute a security audit, and their absence would not establish application safety.
No syntax/undefined-name diagnostic was reported in this configured scan. All
findings, including style findings, remain mandatory blockers.

## Automation feasibility: evidence without source edits

The installed Ruff JSON supplies **94 direct fixes marked safe**:

- **88 I001** import block findings.
- **6 F401** unused-import findings.

The remaining raw diagnostic partition is **347 E701/E702** plus **19 manual**
(17 E402 and 2 I001 without a supplied safe fix). Counts partition current findings,
not independent transformations: re-count after each delivery because edits overlap.

A read-only experiment formatted only stdin for the **31 files** containing
E701/E702, then linted the formatted strings. It removed **all 347** occurrences.
Python ASTs, including type comments, matched for **31/31 files**; only TypeIgnore
line-number metadata was normalized in the comparison. SHA-256 checks verified
that all source files remained unchanged. No formatter output was written back.
AST equivalence is feasibility evidence, not a substitute for review, comment/pragma
inspection, platform tests or runtime behavior validation.

Therefore:

1. Direct safe autofixes are candidates for automation in selected files, after
   checking import side effects; do not use `--unsafe-fixes`.
2. Mechanical expansion is a strong formatter candidate, using selected files and
   reviewing the resulting diff. Prefer a small mechanical patch if formatting
   the whole selected file would create unrelated churn.
3. Manual bootstrap/import placement work must preserve path initialization,
   existing entrypoints and cross-platform behavior. Do not simply move all
   imports to the first line or remove path setup.

Ruff's fix-safety distinction and formatter behavior are documented at
[Ruff linter](https://docs.astral.sh/ruff/linter/#fix-safety) and
[Ruff formatter](https://docs.astral.sh/ruff/formatter/). The installed-version JSON,
not availability described for a newer rule version, determines the counts above.

## Specific unused imports to review

| File | Candidates | Review note |
|---|---|---|
| `backend/src/services/corpus_catalog.py` | `classify`, `folded` | The existing TOPICS import keeps the same source module loaded; verify no intentional public reexport |
| `backend/tests/test_elt_job_isolation.py` | `hashlib` | Standard-library import unused in the test body |
| `backend/tests/test_elt_runtime.py` | `file_lock` | Other members of the same module remain imported; do not remove file-locking tests or production locking |
| `tools/doctrine/discover_ril.py` | `urlparse` | Verify URL validation uses the actually referenced parser; do not weaken validation |
| `tools/nlp_validation/collect_multicourt_publications.py` | `Path` | Remove only the unused name; do not alter source paths or collection behavior |

## Manual-review locations

The line numbers refer to this diagnostic snapshot and may move after mechanical edits.

| Location | Code | Reason for separate review |
|---|---|---|
| `backend/scripts/check_etl_setup.py:13` | E402 | No safe fix supplied by installed Ruff |
| `backend/scripts/scheduled_datajud_sync.py:15` | E402 | No safe fix supplied by installed Ruff |
| `backend/scripts/scheduled_datajud_sync.py:16` | E402 | No safe fix supplied by installed Ruff |
| `tools/doctrine/collect_doctrine.py:22` | E402 | No safe fix supplied by installed Ruff |
| `tools/doctrine/collect_doctrine.py:23` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collect_djen_acordaos.py:21` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collect_djen_acordaos.py:22` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collect_ementas.py:15` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collect_pangea_raw.py:24` | I001 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collect_tjdft_texts.py:20` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collection_coverage.py:10` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/collection_coverage.py:11` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/elt.py:105` | I001 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/nlp_validation.py:13` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/nlp_validation.py:14` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/nlp_validation.py:15` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/report_coverage.py:10` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/report_coverage.py:11` | E402 | No safe fix supplied by installed Ruff |
| `tools/nlp_validation/run_nlp_local.py:19` | E402 | No safe fix supplied by installed Ruff |

E402 is primarily associated with constants and `sys.path` bootstrap before imports.
Potential fixes include moving independent constants below the import section while
preserving supported path bootstrap, or using an existing package entrypoint. Review
per script. Two I001 cases occur inside import/bootstrap control flow and receive
no safe direct fix from the installed tool; do not assume ordinary import sorting
is safe there.

## Proposed Sprint 4 quality task

Proposed task title: **Restore strict Ruff compliance for the Sprint 4 CI**.
This is a proposal, not a created issue or status change. The team is the internal
customer; its acceptance is a reliable, usable developer feedback loop, not merely
a smaller diagnostic count. Use a real new Sprint 4 task ID before publication;
historical #209/#168 remain diagnostic references rather than cleanup scope.

DoR inputs: pinned tool/config, this per-file inventory, clear mechanical versus
behavioral boundaries, responsible developer/reviewer, agreed small batch, fixture
commands and isolated environments. Dependencies include review of script startup
semantics for manual batches. No production credentials, real collection or legal
corpus acceptance are required for formatting work.

| Proposed delivery | Scope | Boundary and validation |
|---|---|---|
| Q1 | Six F401 candidates in five files | Review each name/reexport, apply only safe removals; targeted corpus/ETL and related tests |
| Q2 | Safe I001 in backend API/services/config | Split into batches of 2–5 related files; import/Django checks and affected units |
| Q3 | Safe I001 in tests, management commands, ETL and tools | Separate test modules from operational entrypoints; 2–5 files per batch; relevant fixture suites and import checks |
| Q4 | E701/E702 in backend production modules | Selected-file mechanical expansion; AST comparison, affected units and PostgreSQL regressions |
| Q5 | E701/E702 in backend tests | Preserve every assertion, marker and fixture; corresponding tests on required vendors |
| Q6 | E701/E702 in collector/NLP/doctrine/runtime tools | Batches by subsystem, not all 31 files; fixture-only collectors, runtime/file-locking and Windows regressions |
| Q7 | 17 E402 + 2 I001 without safe fixes | Review bootstrap/initialization per entrypoint; preserve startup/path behavior, test Linux/Windows-safe paths without network collection |
| Q8 | Global acceptance and process demonstration | Exact full Ruff command exits 0; both Commit/Secondary Builds, existing required gates and hosted protected-PR evidence pass after authorization |

These are logical delivery groups, not a proposal for eight oversized PRs. Each
group can contain short-lived small commits/child tasks with at most 2–5 files
where practical and an advisory 500-line target. Explain exceptions instead of
silently accepting a broad format. I001 can span 76 files, so one repository-wide
sort would be unsuitable for independent review.

**Recommended alternative:** incremental selected-file corrections, with global
Ruff kept strict and blocked until all agreed batches are complete. Local targeted
checks provide feedback between batches; they do not replace the final full gate.

**Alternative:** finish mechanical batches in a separately authorized quality
change before publishing the CI feature PR. This yields a smaller CI review but
requires the team to approve any additional branch/PR sequencing; none is created
by this proposal. Keep the required CI-then-CD order.

**Avoid:** a single repository-wide `ruff check --fix`/`ruff format`, rules ignored,
new noqa/xfail/skip, a passing inventory allowance, changed expected values, or
collector runs against real sources just to validate formatting. This was the pre-authorization boundary; the user subsequently approved the local batches summarized above.

DoD: full configured Ruff exits 0, no disabled rules, no new allowances or skipped
tests, reviewed evidence for affected behavior/platforms, small traceable changes,
updated documentation, independent approval, and the required integration run on
the authorized main SHA. Only then assess the CI increment for acceptance. CD
remains conditional on approved/integrated CI and its own authorization boundaries.

## Initial file inventory (historical; all findings resolved)

All listed findings have tool severity `error`; contextual severity is defined by
code above. This is a snapshot, not permission to edit every listed file.

| File | E702 | E701 | I001 | E402 | F401 | Total |
|---|---:|---:|---:|---:|---:|---:|
| `backend/config/urls.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/scripts/check_etl_setup.py` | 0 | 0 | 1 | 1 | 0 | 2 |
| `backend/scripts/etl_status.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/scripts/scheduled_datajud_sync.py` | 0 | 0 | 2 | 2 | 0 | 4 |
| `backend/src/accounts/views.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/api/datajud_client.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/api/pangea_client.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/api/pangea_scope.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/management/commands/extract_datajud.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/management/commands/import_pangea_raw.py` | 13 | 4 | 1 | 0 | 0 | 18 |
| `backend/src/db/management/commands/index_jurisprudence_queues.py` | 3 | 5 | 1 | 0 | 0 | 9 |
| `backend/src/db/management/commands/refresh_datajud.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/management/commands/refresh_legal_corpus.py` | 9 | 8 | 1 | 0 | 0 | 18 |
| `backend/src/db/management/commands/register_courts.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/management/commands/sync_datajud.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/management/commands/sync_pangea.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/migrations/0015_legalnarrativedraft.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/db/models.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/nlp/__main__.py` | 6 | 4 | 1 | 0 | 0 | 11 |
| `backend/src/nlp/adapters.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/nlp/cache.py` | 4 | 4 | 1 | 0 | 0 | 9 |
| `backend/src/nlp/reference_sources.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/nlp/thesis_display.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/routes/corpus.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/routes/legal_chat.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/routes/statistics.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/analytical_context.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/corpus_catalog.py` | 1 | 14 | 1 | 0 | 2 | 18 |
| `backend/src/services/excel_report.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/legal_chat.py` | 1 | 0 | 1 | 0 | 0 | 2 |
| `backend/src/services/nlp_evidence.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/research.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/statistics_service.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/src/services/subject_groups.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_corpus_catalog.py` | 2 | 2 | 1 | 0 | 0 | 5 |
| `backend/tests/test_corpus_queue_index.py` | 1 | 1 | 1 | 0 | 0 | 3 |
| `backend/tests/test_court_coverage.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_cross_source_matching.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_dashboard_filter_options.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_elt_job_isolation.py` | 5 | 0 | 1 | 0 | 1 | 7 |
| `backend/tests/test_elt_runtime.py` | 7 | 4 | 2 | 0 | 1 | 14 |
| `backend/tests/test_extraction_automation.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_legal_chat.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_manual_datajud.py` | 3 | 2 | 2 | 0 | 0 | 7 |
| `backend/tests/test_nlp_computation_cache.py` | 11 | 1 | 1 | 0 | 0 | 13 |
| `backend/tests/test_pangea_raw_import.py` | 15 | 1 | 1 | 0 | 0 | 17 |
| `backend/tests/test_pangea_scope.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_reference_nlp.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `backend/tests/test_thesis_display.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `etl/pangea.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `tools/doctrine/collect_doctrine.py` | 3 | 5 | 3 | 2 | 0 | 13 |
| `tools/doctrine/collect_doctrine_raw.py` | 3 | 0 | 1 | 0 | 0 | 4 |
| `tools/doctrine/discover_ril.py` | 11 | 12 | 1 | 0 | 1 | 25 |
| `tools/doctrine/import_doctrine_local.py` | 2 | 1 | 1 | 0 | 0 | 4 |
| `tools/doctrine/test_discover_ril.py` | 6 | 1 | 1 | 0 | 0 | 8 |
| `tools/nlp_validation/collect_batch.py` | 2 | 1 | 1 | 0 | 0 | 4 |
| `tools/nlp_validation/collect_djen_acordaos.py` | 0 | 0 | 2 | 2 | 0 | 4 |
| `tools/nlp_validation/collect_ementas.py` | 1 | 3 | 1 | 1 | 0 | 6 |
| `tools/nlp_validation/collect_multicourt_publications.py` | 16 | 11 | 1 | 0 | 1 | 29 |
| `tools/nlp_validation/collect_other_courts.py` | 9 | 5 | 1 | 0 | 0 | 15 |
| `tools/nlp_validation/collect_pangea_raw.py` | 10 | 4 | 3 | 0 | 0 | 17 |
| `tools/nlp_validation/collect_priority.py` | 2 | 1 | 1 | 0 | 0 | 4 |
| `tools/nlp_validation/collect_tjdft_texts.py` | 0 | 0 | 1 | 1 | 0 | 2 |
| `tools/nlp_validation/collect_until_target.py` | 2 | 1 | 1 | 0 | 0 | 4 |
| `tools/nlp_validation/collection_coverage.py` | 0 | 0 | 1 | 2 | 0 | 3 |
| `tools/nlp_validation/elt.py` | 18 | 18 | 2 | 0 | 0 | 38 |
| `tools/nlp_validation/etl_runtime.py` | 17 | 15 | 1 | 0 | 0 | 33 |
| `tools/nlp_validation/import_local_results.py` | 0 | 0 | 3 | 0 | 0 | 3 |
| `tools/nlp_validation/nlp_review_server.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `tools/nlp_validation/nlp_validation.py` | 0 | 7 | 2 | 3 | 0 | 12 |
| `tools/nlp_validation/report_coverage.py` | 0 | 0 | 1 | 2 | 0 | 3 |
| `tools/nlp_validation/run_nlp_local.py` | 0 | 0 | 2 | 1 | 0 | 3 |
| `tools/nlp_validation/test_multicourt_collection.py` | 0 | 4 | 1 | 0 | 0 | 5 |
| `tools/nlp_validation/test_nlp_validation.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `tools/nlp_validation/test_tjdft_collection.py` | 0 | 0 | 1 | 0 | 0 | 1 |
| `tools/popular_datajud_historico.py` | 18 | 7 | 2 | 0 | 0 | 27 |

## Other preexisting problems and applied corrections

The companion `CI-VALIDATION.md` records the unchanged-main six PostgreSQL
failures, SQLSTATE 25001 fixture cause, transactional fixture correction, null-date
ordering defect and fix, before/after suite results, Windows sandbox restriction,
invalidated concurrent experiment and unique-test-database correction, dependency
advisories and bounded update, required-gate scenarios, timings and Render race.
No historical task was reopened or closed and no production data was changed.

Remaining approval steps: authorize publication/hosted validation; independent review;
verify pre-merge Render trigger control before authorizing integration. Workflow
installation alone does not prove effectiveness on new Sprint 4 work: capture
real task → PR → checks → review → integration evidence as that work occurs.
