---
subject: 80cix-juv94
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80cix-juv94.jsonl; use aw show 80cix-juv94; agents read .aw/AGENT_QUICKSTART.md -->
# Review: Fix rename archive partition attention board search and check_engine external-record bugs

## Subject-Path

.aw/records/plans/pending/20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md

## Round 1

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements):
- Rewrote run-on semicolon-chained `E-01..E-04` paragraphs into numbered sub-steps with canonical `agent_workflows/<mod>.py::<Symbol>` references (Reqs 1, 2, 3, 5, 7).
- Added two Mermaid diagrams in `## Proposed changes (ordered, validatable)` illustrating the task execution graph and the logical-vs-physical record routing and git-root partitioning flow (Req 12).
- Verified zero em or en dashes in the revised IPD and this review record.

### Step T

Selected review tier: `complex` (`- Review-Depth: complex`). The plan spans 11 production modules and 2 test files (14 `Scope-Paths`), fixes 9 bug clusters across CLI record verbs, `attention`, `partition`, `plan_readiness`, `artifact_refs`, `ipd_authoring`, and `check_engine`, involves security path-containment and in-flight begin-receipt invariants, and shares files with sibling plans `79yok-goh99` and `16kuf-fet40` inside Set `comphome`.

### Step R1

Verified every cited module, symbol, and call-site contract against the current repository:
- Found broken symbol `research_archive.apply_archive` (does not exist; actual function is `agent_workflows/research_archive.py::apply_moves` at L320) -> `PR-001`.
- Found broken `_core.git_mv` calling contract (`E-01` proposed passing `record_git_root`-relative paths to `_core.git_mv(repo_root, ...)`, which would join onto `repo_root`) and unspecified logical-vs-physical `touched` handoff between `E-01` (`repo_relative_posix` -> `.aw/records/...`) and `E-02` (`_offer_records_commit` / `_offer_archive_commit`) -> `PR-002`.
- Found unspecified return-key contract for `plan_readiness.py::review_staleness_index` across all four callers (`ipd_lint.py`, `status_set.py`, `attention.py`, `check_engine.py::check_review_stale`) and unspecified logical `review_ref` return format for `_resolve_recheck_review_binding` -> `PR-003`.

### Step R2

Audited architecture, edge cases, and failure modes across all 11 modules:
- Found missed `repo_root /` and `relative_to(repo_root)` sites in `partition.py` (`_is_active_member`, `classify_sets` `orch_p`/`mp`), `attention.py` (`_filter_drift_by_selection` `d.location`, `run_attention` `w.location`, legacy `.agents/docs/research` in `scan`), `cli.py` (`_run_plans` JSON/agent mode, `_run_search` `-s`/`--status` and `rel_p`), and `artifact_refs.py` (`rewrite_scope_path_citations` stdout/`Change.path`) -> `PR-004`.
- Identified containment and placement-resolution guards needed in `check_engine.py::stale_record_scope_paths`, `check_engine.py::resolve_gate_ref`, and `ipd_authoring.py::_run_bulk_id_backfill` -> `PR-005`.

### Step R3

Checked security and leak-posture boundaries:
- Added explicit containment checks (`is_relative_to(records_root)`) in `stale_record_scope_paths`, `resolve_gate_ref`, `_resolve_recheck_review_binding`, `_is_pending_plan_file`, and `filter_in_flight_plan_edits` so `..` traversals and out-of-root paths fail closed.
- Replaced absolute-path fallbacks with `artifact_core.py::repo_relative_posix` across all human, JSON, `--agent`, and `Drift` output surfaces to satisfy `docs/cli-output-contract.md` and `assert_valid_agent_record`.

### Step R4

Checked test coverage and validation commands:
- Expanded `## Required tests / validation`, `E-06`, and `V-06` from 2 companion test files to all 14 relevant regression suites (`test_artifact_rename.py`, `test_plans_archive.py`, `test_research_archive.py`, `test_partition.py`, `test_attention.py`, `test_plan_readiness_recheck.py`, `test_plans_board.py`, `test_cli_search.py`, `test_artifact_refs_rewrite.py`, `test_rename_receipt_guard.py`, `test_ipd_authoring.py`, `test_check_engine.py` plus the two companion test files) and mapped concrete companion/`~/.aw/` and negative containment tests into `E-05` -> `PR-006`.

### Step R5

Checked `docs/cli-output-contract.md` and `.aw/records/specs/` (`45xew-rij49`, `76hik-sih74`): upgraded `## Spec / documentation sync` from a bare `N/A` to an explicit verification statement.

### Step R6

Evaluated `IPD-Z603` advisories (6 E-items, 14 `Scope-Paths`, 11 production modules). Confirmed `- Size assessment: exception` is justified by single-root-cause cohesion and tight cross-module coupling (`attention` <-> `plan_readiness` <-> `check_engine`, `artifact_rename`/`archive` <-> `cli::_offer_records_commit`); strengthened `- Cohesion rationale:` and added the full execution contract in `## Approval and execution gate` -> `PR-007`.

### Step R7

Verified Set `comphome` dependencies and sibling overlaps:
- `Item-Dependencies: executed:88tus-jaw51` accurately captures the `artifact_core.py::git_mv` and `project_context.py` prerequisite.
- Overlaps with `79yok-goh99` (`cli.py`) and `16kuf-fet40` (`check_engine.py`, `attention.py`, `tests/test_companion_doctor_and_carriers.py`) are functionally disjoint and safely handled by isolated runner worktrees and the merge-and-revalidate gate.
- Preserved `post_relocation_citation_rewrite` return-path compatibility with `15nar-jad44` (`status_set.py`), and documented all five Set `comphome` sibling carriers in `## Deferred / out of scope (with reason)`.

### Step S5

All seven findings (`PR-001..PR-007`) are Low or Medium Remediation Risk and resolved directly from repository code and documented contracts. Zero human-only blocking questions remain; recorded four autonomous engineering decisions (`D-1..D-4`) below.

### Pass 2

Re-read the revised IPD end-to-end: every `E-01..E-06` pairs 1:1 with `V-01..V-06`, all symbol names and line-verified contracts match the codebase, zero unresolved `TODO` or open questions exist, both Mermaid diagrams render cleanly, `- Readiness: go-pending-approval` and `- Review-Depth: complex` are set, and `ipd lint --phase review-finalize` is ready to run.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | High | in-scope | References / Atomicity | `agent_workflows/research_archive.py:320-386` | Plan cited nonexistent `research_archive.apply_archive` instead of `research_archive.py::apply_moves` and did not specify pre-validating source/destination existence and `research_root` containment before `artifact_meta.append` mutates status on disk. | Medium | fixed | Fixed in `Concern`, `E-01`, `Findings`, and `V-01` to name `research_archive.py::apply_moves` and require pre-validation of all move paths and companion dirs before the first status write (recommendation strength: very strong). |
| PR-002 | High | in-scope | Contract / Self-Commit | `agent_workflows/artifact_core.py:465-540,656-665`; `agent_workflows/artifact_rename.py:286-290,521,564,697-711`; `agent_workflows/cli.py:8753-8813`; `agent_workflows/plans_archive.py:486-538`; `agent_workflows/research_archive.py:763-816` | `E-01` instructed passing `record_git_root`-relative paths to `_core.git_mv(repo_root, ...)` (which joins onto `repo_root` and fails) and left the logical-vs-physical `touched` handoff between `E-01` (`repo_relative_posix` -> `.aw/records/...`) and `E-02` (`_offer_records_commit`/`_offer_archive_commit`) unspecified; `artifact_rename.py` L289 and L564 also misresolved external roots. | Medium | fixed | Updated `E-01` to pass full resolved paths for external `_core.git_mv` moves (and `move_with_log_event` rollback), use `repo_relative_posix` for display/`touched`, and fix `_meta_target_for_file`/`find_unrewritable_path_citations`; updated `E-02` to resolve logical `.aw/records/...` paths before `record_git_root` partitioning in `cli.py::_offer_records_commit` and delegate both `_offer_archive_commit` helpers to it (recommendation strength: very strong). |
| PR-003 | High | in-scope | Contract / Callers | `agent_workflows/plan_readiness.py:1219-1252,1474-1617`; `agent_workflows/attention.py:957-968`; `agent_workflows/check_engine.py:4300-4340`; `agent_workflows/ipd_lint.py:3080-3085`; `agent_workflows/status_set.py:1723-1732` | `E-03` did not specify the return-key contract for `plan_readiness.py::review_staleness_index` across its 4 callers (where `ipd_lint`/`status_set` pass `companion_root` while `attention`/`check_engine` pass `target_repo`), omitted `check_engine.py::check_review_stale`, and did not specify leak-free logical `review_ref` formatting in `_resolve_recheck_review_binding`. | Medium | fixed | Specified per-`git_root` partitioning, `(git_root, git_rel, mtime_ns)` caching, and `repo_relative_posix(abs_path, repo_root_path)` return keys in `E-03`, updated `attention.py::scan` and `check_engine.py::check_review_stale`, and required contained logical `review_ref` output in `_resolve_recheck_review_binding` (recommendation strength: very strong). |
| PR-004 | High | in-scope | Completeness / Leak Posture | `agent_workflows/partition.py:281,531,609`; `agent_workflows/attention.py:786,4104-4132,5402-5440`; `agent_workflows/cli.py:13099,17756,17816`; `agent_workflows/artifact_refs.py:1096-1133` | Several sibling `repo_root /` and `relative_to(repo_root)` sites in already-scoped modules were missed (`partition.py::_is_active_member` and `classify_sets` `orch_p`/`mp`, `attention.py` warning/drift location matching and legacy `.agents/docs/research`, `cli.py::_run_plans` JSON/agent mode and `_run_search` `-s`/`rel_p`, and `artifact_refs.py::rewrite_scope_path_citations` stdout/`Change` paths). | Medium | fixed | Added all missed sites to `E-02`, `E-03`, and `E-04` using a shared logical-to-physical resolver and `repo_relative_posix` while keeping `post_relocation_citation_rewrite` return paths compatible with `15nar-jad44` (recommendation strength: strong). |
| PR-005 | High | in-scope | Security / Containment | `agent_workflows/check_engine.py:9510-9525,10369-10435`; `agent_workflows/ipd_authoring.py:1036-1053` | `E-04` did not explicitly mandate strict `records_root` containment (`is_relative_to`) when resolving `.aw/records/<rest>` in `stale_record_scope_paths` and `resolve_gate_ref`, nor `resolve_verb_repo_root` in `ipd_authoring.py::_run_bulk_id_backfill`. | Medium | fixed | Added explicit containment guards against `..` traversal in `stale_record_scope_paths` and `resolve_gate_ref`, required `_core.repo_relative_posix` normalization on `hit_rels` and `StaleScopePath.resolved`, and specified `resolve_verb_repo_root` + `has_stored_records_placement` in `_run_bulk_id_backfill` (recommendation strength: very strong). |
| PR-006 | Medium | in-scope | Testing / Validation | `.aw/records/plans/pending/20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md` (`E-05`, `E-06`, `## Required tests / validation`, `V-06`) | Validation only ran 2 companion test files and omitted the 12 existing unit/contract regression suites covering the 11 modified production modules; `E-05` did not specify negative traversal or in-flight receipt skip cases. | Low | fixed | Added all 12 existing module regression suites to `## Required tests / validation`, `E-06`, and `V-06`, and detailed per-file positive and negative behavioral test coverage in `E-05` (recommendation strength: strong). |
| PR-007 | Medium | in-scope | Structure / Prose / Diagrams | `.aw/records/plans/pending/20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md` | Plan lacked Mermaid diagrams (Technical Writing Standard Req 12), used dense semicolon-chained `E-*` paragraphs and informal symbol names, lacked full execution-contract clauses in `## Approval and execution gate`, and listed only one Set `comphome` sibling in `## Deferred / out of scope`. | Low | fixed | Added two Mermaid diagrams, structured numbered sub-steps with canonical `path::Symbol` citations, strengthened `- Cohesion rationale:` and execution contract, upgraded `## Spec / documentation sync`, and listed all Set `comphome` sibling carriers (recommendation strength: strong). |

### Decisions

- D-1: Delegate `agent_workflows/plans_archive.py::_offer_archive_commit` and `agent_workflows/research_archive.py::_offer_archive_commit` to `agent_workflows/cli.py::_offer_records_commit` rather than duplicating git-root partitioning logic across three files (recommendation strength: strong; eliminates ~90 lines of duplicated self-commit logic with zero new `Scope-Paths`).
- D-2: Key `agent_workflows/plan_readiness.py::review_staleness_index` results by `artifact_core.py::repo_relative_posix(abs_path, repo_root_path)` and cache by `(git_root, git_rel, st.st_mtime_ns)` so all four callers (`ipd_lint.py`, `status_set.py`, `attention.py`, `check_engine.py::check_review_stale`) share one consistent contract without touching `ipd_lint.py` or `status_set.py` (recommendation strength: very strong).
- D-3: Keep `agent_workflows/artifact_refs.py::post_relocation_citation_rewrite`'s returned path list contract unchanged for `status_set.py` (`15nar-jad44`) while using `artifact_core.py::repo_relative_posix` for `rewrite_scope_path_citations` stdout and `Change` entries to satisfy `assert_valid_agent_record` (recommendation strength: strong).
- D-4: Retain `80cix-juv94` as a single `- Size assessment: exception` child IPD rather than splitting into additional Set `comphome` children (recommendation strength: strong; preserves cross-module key/path cohesion and avoids churning orchestrator `12fed-fuf45`'s child table).

## Round 2

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements):
- Changes: Corrected four drifted symbol names (`_order_key`, `prune_drift_to_selection`, `_run_with_scan_once`, `check_ipd_review_stale`), updated `metadata_schema: 2` terminology (`status: approved`, `scope_paths`, `meta/<id6>.jsonl`), aligned `E-06`/`## Required tests / validation`/`V-06` to `aw sanitize --agent` and bare `python3 -m pytest`, and rewrote the `## Approval and execution gate` execution contract for conditional finalize ownership and scope-fence handling.
- Issues: None remaining. Verified zero em or en dashes across the IPD and this review record, and confirmed both Mermaid diagrams (Requirement 12) remain accurate and syntactically clean.

### Step T

AW-TIER: complex

Selected review tier: `complex` (unchanged from Round 1). The plan spans 11 production modules and 2 test files (14 declared `scope_paths`), fixes 9 bug clusters across CLI record verbs, `attention`, `partition`, `plan_readiness`, `artifact_refs`, `ipd_authoring`, and `check_engine`, involves post-`m0001` (`metadata_schema: 2`) companion log invariants and path-containment security boundaries, and shares files with sibling plans inside Set `comphome`.

### Step R1

Re-verified every cited module, symbol, line anchor, and caller contract after the `2026-12-03` `m0001` (`metadata_schema: 2`) cutover and subsequent commits:
- Found four non-existent symbol names in the plan (`attention.py::_order_primary` -> `_order_key` L1128; `attention.py::_filter_drift_by_selection` -> `prune_drift_to_selection` L4173; `attention.py::run_attention` -> `_run_with_scan_once` L4936; `check_engine.py::check_review_stale` -> `check_ipd_review_stale` L4590) plus a newly added `repo_root /` site in `attention.py::directly_named_item_paths` (L3715, L3747, L3793, commit `95ca0c8e4`) -> `PR-008`.
- Found three `metadata_schema: 2` companion-log regressions/gaps: `plan_readiness.py::review_staleness_index` (L1802) now uses a 6-tuple `_STALENESS_CACHE` key `(repo_root_path, rel_posix, st.st_mtime_ns, st.st_size, log_sig[0], log_sig[1])` and queries `log_rel` (`meta/<id6>.jsonl`) via `relative_to(repo_root_path)` (dropping companion logs); `research_refs.py` (L634-636) and `research_archive.py::apply_moves` (L388-396) drop external `meta/<meta_id6>.jsonl` from `touched`; and `artifact_refs.py::post_relocation_citation_rewrite` (L1234-1241) drops external `meta/<plan_id6>.jsonl` logs from its returned list -> `PR-009`.

### Step R2

Audited end-to-end executability, failure modes, and gate contracts:
- Confirmed `check_engine.py::graduated_closable_warnings` (L8984) emits `Drift.location = str(item_path)` and `tests/test_graduated_closable_warning.py` (L155) explicitly pins `d.location == str(item_file)`. To prevent absolute-path leaks in `aw attention` uncolored/`--long` output without breaking that contract, `attention.py::_run_with_scan_once` (L5528, L5559) must format displayed `w.location` via `artifact_core.py::repo_relative_posix(Path(w.location), repo_root)` -> `PR-010`.
- Found gate contract defects in `## Approval and execution gate` (unconditional `aw ipd finalize 80cix-juv94` breaking runner-owned finalize, missing `--scope-reason`/`--scope-ack` scope-fence clause, and retired `- Status:`/`- Scope-Paths:` bullet wording) -> `PR-011`.

### Step R3

Security, threat-model, and leak-posture audit (full form):
- Path traversal / containment: verified strict `is_relative_to(records_root)` containment remains specified for `check_engine.py::stale_record_scope_paths`, `check_engine.py::resolve_gate_ref`, `plan_readiness.py::_resolve_recheck_review_binding`, `artifact_refs.py::_is_pending_plan_file`, `artifact_refs.py::filter_in_flight_plan_edits`, and `research_archive.py::apply_moves` (before the first `artifact_meta.append` status write).
- Machine-local path leak posture: verified `artifact_core.py::repo_relative_posix` is mandated across all human, JSON, `--agent`, `MutationTarget`, `MutationRefEdit`, `Change`, and `aw attention` warning-display surfaces (`PR-010`).
- In-flight lane integrity: verified `artifact_refs.py::filter_in_flight_plan_edits` and `_is_pending_plan_file` fail closed on external companion/`~/.aw/` plans holding begin receipts.
- Subprocess / git safety: verified `_offer_records_commit` and `review_staleness_index` skip unversioned `~/.aw/` (`record_git_root is None`) cleanly without invoking git and pass argument arrays without shell interpolation.

### Step R4

Checked engineering rigor, testing strategy, and validation commands:
- Verified all 14 listed test files exist and none carries `pytestmark = pytest.mark.slow`, so bare `python3 -m pytest <14 files>` executes every test without `-m ""` and new fast behavioral tests in `tests/test_companion_doctor_and_carriers.py` and `tests/test_research_companion.py` run under the default `python3 -m pytest` core-tier merge gate.
- Upgraded `E-06`, `## Required tests / validation`, and `V-06` from bare `aw sanitize` to canonical `aw sanitize --agent` and added bare `python3 -m pytest` -> `PR-012`.

### Step R5

Persona and documentation check:
- Verified `docs/cli-output-contract.md` and specs `45xew-rij49` (metadata-v2 store) and `76hik-sih74` (plan readiness/lifecycle) remain satisfied with zero public CLI flag or schema changes; `## Spec / documentation sync` stays accurate.

### Step R6

Decomposition and sizing check:
- Confirmed `IPD-Z603` advisories (6 E-items, 14 `scope_paths`, 11 production modules) remain justified under `- Size assessment: exception` by the single shared root cause and cross-module key/path coupling across `attention`, `plan_readiness`, `check_engine`, `partition`, and CLI self-commits.

### Step R7

Cross-plan and Set `comphome` check:
- Verified `item_dependencies: ["executed:88tus-jaw51"]` matches `88tus-jaw51` (`reviewed` in Round 2 of this sweep; `88tus-jaw51` `E-05` `artifact_core.py::git_mv` contract unchanged).
- Verified `artifact_refs.py::post_relocation_citation_rewrite` returning `log_path.resolve().as_posix()` on `ValueError` matches `status_set.py` (`L4508`, owned by `15nar-jad44`) and preserves clean compatibility with `15nar-jad44` without editing `status_set.py`.
- Verified disjoint function boundaries with `79yok-goh99` (`cli.py`), `16kuf-fet40` (`check_engine.py`, `attention.py`), and `75yov-gej68`.

### Step S5

All five Round 2 findings (`PR-008..PR-012`) are Low or Medium Remediation Risk and resolved unambiguously from current repository code, existing tests, and documented workflow contracts. Zero human-owned blocking questions remain; recorded three autonomous engineering decisions (`D-5..D-7`) below.

### Pass 2

Re-read the complete revised IPD end-to-end: every `E-01..E-06` pairs 1:1 with `V-01..V-06`, all symbol names and `metadata_schema: 2` log contracts match the codebase, both Mermaid diagrams render cleanly, zero unresolved `TODO` or open questions exist, and the gate execution contract is compliant.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-008 | High | in-scope | References / Drifted Symbols | `agent_workflows/attention.py::_order_key` (L1128), `directly_named_item_paths` (L3715, L3747, L3793), `prune_drift_to_selection` (L4173, L4211, L4238), `_run_with_scan_once` (L4936, L5507-5559); `agent_workflows/check_engine.py::check_ipd_review_stale` (L4590) | Four cited function names did not exist in the codebase (`_order_primary`, `_filter_drift_by_selection`, `run_attention`, `check_review_stale`), and `attention.py::directly_named_item_paths` (added in `95ca0c8e4`) introduced two new `repo_root /` joins that fail on external companion/home paths. | Low | fixed | Corrected all four symbol names across `Concern`, `E-03`, `Findings`, `Proposed changes`, `E-05`, and `V-03`, and added `attention.py::directly_named_item_paths` to `E-03` item 3, `E-05`, and `V-03` (recommendation strength: very strong). |
| PR-009 | High | in-scope | Contract / Metadata-v2 Drift | `agent_workflows/plan_readiness.py::review_staleness_index` (L1802, L1872-1949); `agent_workflows/research_refs.py` (L634-636); `agent_workflows/research_archive.py::apply_moves` (L388-396); `agent_workflows/artifact_refs.py::post_relocation_citation_rewrite` (L1234-1241) | After `m0001` (`metadata_schema: 2`), `review_staleness_index` uses a 6-tuple `_STALENESS_CACHE` key including `meta/<id6>.jsonl` `(mtime_ns, size)` and queries `log_rel` in git (which drops companion logs via `relative_to(repo_root_path)`), while `research_refs.py`, `research_archive.py::apply_moves`, and `artifact_refs.py::post_relocation_citation_rewrite` all catch `ValueError` on `log_path.relative_to(repo_root)` and silently drop companion `meta/<id6>.jsonl` logs from `touched` / returned paths. | Medium | fixed | Updated `E-03` item 4 to preserve the 6-tuple cache key `(git_root, git_rel, st.st_mtime_ns, st.st_size, log_sig[0], log_sig[1])` and compute `log_rel` relative to `git_root`; updated `E-01` item 1 to use `repo_relative_posix` for `log_rel` in `research_refs.py` and `research_archive.py::apply_moves`; updated `E-04` item 4 so `post_relocation_citation_rewrite` falls back to `log_path.resolve().as_posix()` matching `status_set.py` (recommendation strength: very strong). |
| PR-010 | Medium | in-scope | Completeness / Leak Posture | `agent_workflows/check_engine.py::graduated_closable_warnings` (L8982-8988); `agent_workflows/attention.py::_run_with_scan_once` (L5528, L5559); `tests/test_graduated_closable_warning.py` (L155) | `graduated_closable_warnings` and `release_gate_warnings` emit `Drift.location = str(item_path)` (pinned by `tests/test_graduated_closable_warning.py` L155), causing `attention.py::_run_with_scan_once` to leak absolute companion/home paths in uncolored or `--long` output. | Low | fixed | Updated `E-03` item 3 to format displayed `w.location` in `attention.py::_run_with_scan_once` via `artifact_core.py::repo_relative_posix(Path(w.location), repo_root)` while preserving `Drift.location == str(item_path)` in `E-04` item 3 (recommendation strength: strong). |
| PR-011 | High | in-scope | Gate Contract / Metadata-v2 Wording | `.aw/records/plans/pending/20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md` (`## Approval and execution gate`) | Gate contract unconditionally instructed `aw ipd finalize 80cix-juv94` (conflicting with runner-owned finalization), omitted the `--scope-reason`/`--scope-ack` scope-fence declaration rule, and used retired pre-`m0001` `- Status: approved` and `- Scope-Paths:` bullet wording. | Low | fixed | Rewrote the `Execution contract:` bullets in `## Approval and execution gate` with conditional runner/standalone finalize ownership, explicit `--scope-reason`/`--scope-ack` scope-fence handling, and `metadata_schema: 2` wording (recommendation strength: very strong). |
| PR-012 | Medium | in-scope | Testing / Validation Commands | `.aw/records/plans/pending/20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md` (`E-06`, `## Required tests / validation`, `V-06`); `pyproject.toml` | Validation used bare `aw sanitize` instead of canonical `aw sanitize --agent` and omitted the bare `python3 -m pytest` core-tier merge gate. | Low | fixed | Updated `E-06`, `## Required tests / validation`, and `V-06` to run bare `python3 -m pytest` alongside the 14 targeted suites (noting none carries `pytestmark = pytest.mark.slow`), `mypy` on all 11 modules, and `aw sanitize --agent` (recommendation strength: strong). |

### Decisions

- D-5: Preserve the post-`m0001` 6-tuple `_STALENESS_CACHE` key `(git_root, git_rel, st.st_mtime_ns, st.st_size, log_sig[0], log_sig[1])` in `plan_readiness.py::review_staleness_index` and compute `log_rel` relative to `git_root` so companion-repo `meta/<id6>.jsonl` edits invalidate staleness cache and resolve `plan-review:` commits via `artifact_meta.read_at` (recommendation strength: very strong).
- D-6: Keep `check_engine.py::graduated_closable_warnings` emitting `Drift.location = str(item_path)` (preserving `tests/test_graduated_closable_warning.py` L155) and prevent absolute-path leaks at the `attention.py::_run_with_scan_once` render boundary via `artifact_core.py::repo_relative_posix` (recommendation strength: strong).
- D-7: In `artifact_refs.py::post_relocation_citation_rewrite`, fall back to `log_path.resolve().as_posix()` on `ValueError` rather than setting `log_rel = None` so companion-repo `meta/<plan_id6>.jsonl` rewrites are returned to `status_set.py` (`15nar-jad44`) consistently with `status_set.py` L4508 (recommendation strength: very strong).
