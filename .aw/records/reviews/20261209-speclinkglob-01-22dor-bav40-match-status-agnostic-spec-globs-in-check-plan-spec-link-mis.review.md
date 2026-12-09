---
subject: 22dor-bav40
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/22dor-bav40.jsonl; use `aw show 22dor-bav40`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 22dor-bav40

## Subject-Path

.aw/records/plans/pending/20261209-speclinkglob-01-22dor-bav40-match-status-agnostic-spec-globs-in-check-plan-spec-link-mis.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit `0`, `outcome: clean`, `0` findings). All cited files, symbols, glob matching paths, test fixtures, and records (`agent_workflows/check_engine.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/artifact_meta.py`, `tests/test_check_engine_from_spec_missing.py`, `tests/record_builder.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_cutover_log_checkers.py`, `tests/test_readers_check_engine.py`, executed IPD `42tuz-wuf50`, `AGENTS.md`, and backlog `67cek-doj88`) were verified directly from the repository. Three findings (one `MEDIUM`, two `LOW`: `PR-001` through `PR-003`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` and `aw check meta --agent` passed cleanly with zero findings. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Called graduated backlog item `67cek-doj88` "open backlog item `67cek-doj88`" | References "graduated backlog item `67cek-doj88`" | Check P / R1 factual accuracy (`PR-001`) |
| `## Proposed changes` Section 2 item 3 | Instructed creating a flat specification directly at `.aw/records/specs/<spec-filename>` using `_create_spec` / `RecordBuilder` | Specifies creating the flat specification via `agent_workflows/artifact_meta.py::create` with `destination=repo / ".aw" / "records" / "specs" / <spec-filename>` and `project_context=artifact_meta.legacy_context(repo)` because `RecordBuilder.spec` enforces a status-subdirectory disposition | Check R1 / R4 test fixture accuracy (`PR-002`) |
| `## Project conventions discovered (Step 0)`, `## Proposed changes` Section 2, `OQ-01` | Used double-`::` method citation (`::TestCheckPlanSpecLinkMissing::test_plan_with_directory_scope_paths_fires`) and shorthand module references (`RecordBuilder`, `check_engine.check_plan_spec_link_missing`, `ipd_lifecycle._scope_match`) | Uses canonical repo-relative `path::Symbol` and `path::Class.method` citations per Check P Section 11.1 | Check P Section 11.1 code citation compliance (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/22dor-bav40.jsonl` (`plan_role: child`, `order: 1`, `set: speclinkglob`, `from_backlog: 67cek-doj88`, `item_dependencies: none`, `work_kind: bug`, `blocks_release: next`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 1 resolved non-blocking open question).

1. Yes - changes the exemption contract of repository check rule `check.plan-spec-link-missing` in `agent_workflows/check_engine.py::check_plan_spec_link_missing` (surfaced by `aw check plans` and `aw check all`).
2. No - touches only the advisory `info` spec-link check in `agent_workflows/check_engine.py` and its unit test file; does not touch leak sanitization, commits, worktree isolation, merges to main, or sandbox containment code.
3. No - focused 3-item plan across 3 task groups in 2 files (`agent_workflows/check_engine.py` and `tests/test_check_engine_from_spec_missing.py`).
4. Yes - `scope_paths` in `.aw/records/meta/22dor-bav40.jsonl` lists `agent_workflows/check_engine.py` and `tests/test_check_engine_from_spec_missing.py`.
5. No - `check.plan-spec-link-missing` is an advisory `info` rule (never exits nonzero via `drift_exit_code`) and any matching regression is caught immediately by unit tests and easily reversible.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/check_engine.py` (`from agent_workflows import artifact_core as _core` at L42, `check_plan_spec_link_missing` L11552-11670 including literal `scope_set` exemption at L11632-11641 and `spec_files_by_id6` construction at L11574-11585); full repo search across `agent_workflows/` for `spec_files_by_id6` and `scope_set` confirming `check_plan_spec_link_missing` is the sole site; `agent_workflows/ipd_lifecycle.py::_scope_match` (L3591-3614) and live check that `_scope_match` returns `True` for flat zero-segment `**` (`.aw/records/specs/20260901-62zek-fof27-01-62zek-fof27-test.spec.md` vs. `.aw/records/specs/**/20260901-62zek-fof27-01-62zek-fof27-test.spec.md`); `agent_workflows/ipd_schema.py::parse_scope_paths`; `tests/test_check_engine_from_spec_missing.py` (L1-701 confirming `_create_minimal_repo`, `_create_spec`, `_create_plan`, `TestCheckPlanSpecLinkMissing`, `test_plan_with_directory_scope_paths_fires`, and `artifact_meta` import at L52); `tests/record_builder.py` (`_resolve_disposition` L226-244 and `RecordBuilder.spec` L1107-1151 proving `RecordBuilder.spec` refuses flat disposition `""`); `agent_workflows/artifact_meta.py::create(..., destination=flat_path)` verifying flat spec discovery in `_meta_state_map(repo, "spec")`; existence of all four targeted test files; `AGENTS.md` and `.aw/records/specs/` grep for `plan-spec-link-missing`; executed IPD `42tuz-wuf50`; and backlog `67cek-doj88` (`status: graduated` in `.aw/records/backlog/graduated/` and `.aw/records/meta/67cek-doj88.jsonl`). Caught `PR-001`, `PR-002`, and `PR-003`.

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection; `scope_paths` (`agent_workflows/check_engine.py`, `tests/test_check_engine_from_spec_missing.py`) and `item_dependencies` (`none`) in `.aw/records/meta/22dor-bav40.jsonl`; concrete pasted evidence demanded by `V-01`, `V-02`, and `V-03` without hardcoded live-artifact counts or hardcoded test counts; runtime-demonstration reachability (all `V-*` items demand diffs, pytest outputs, and static/integrity CLI checks reachable by construction); complete `## Approval and execution gate` execution contract (resolved OQ, declarative scope fence with two-way reconciliation and no stop-on-scope clause, pasted-output honesty rule, path-scoped `aw commit` with never-push, and conditional runner vs. standalone lifecycle transition without manual `git mv`); absence of disguised prose preconditions (`IPD-Q502`); and truthful `- None.` in `## Deferred / out of scope (with reason)`.

### Step R3

- Checked: Security and privacy rubric (full form). `_scope_entry_targets_spec_file` is a pure string/path predicate over repo-relative `Scope-Paths` entries and spec paths using `ipd_lifecycle._scope_match` and `artifact_core.iter_artifact_ids_in_text`, with no subprocess calls, file I/O, network calls, secrets, or sensitive data exposure. Explicitly rejecting directory-bounded entries (`dir/`, `dir/**`, bare directory prefixes) and catch-all filename wildcards (`*.spec.md`, `*`, `**`) prevents overly broad `Scope-Paths` entries from silently suppressing `check.plan-spec-link-missing`. No security or privacy defects found.

### Step R4

- Checked: Engineering rubric A (correctness/data integrity: traced every edge case of `_scope_entry_targets_spec_file`, including exact literal paths, status-dir `**` globs, flat zero-segment `**` globs, single-segment `*` globs, ID-targeted filename globs, bare `**`, trailing `/`, trailing `/**`, bare directory prefix, catch-all `*.spec.md`, empty inputs, and backslash normalization; all behave accurately), C (architecture/operability: reuses canonical `agent_workflows/ipd_lifecycle.py::_scope_match` via function-local import avoiding circular imports, and reuses `agent_workflows/artifact_core.py::iter_artifact_ids_in_text` per `GUIDING_PRINCIPLES.md` P6/P8), D (anti-regression/invariants: preserves `test_plan_with_directory_scope_paths_fires` and all existing `TestCheckPlanSpecLinkMissing` behaviors from `42tuz-wuf50`), E (testing/verification: behavioral-only `Drift` assertions complying with `GUIDING_PRINCIPLES.md` P16, zero source inspection, 9 comprehensive positive and negative scenarios, exact `ruff`/`mypy`/pytest/bare-pytest/`aw check`/`aw sanitize` commands), F (KISS, principles, UX: small pure helper + one loop replacement), right-sizing and conceptual density (3 focused E-items, 1 concern per E-item, easily executable in one pass), and `## Spec / documentation sync` (verified no spec governs `check.plan-spec-link-missing` and `AGENTS.md` advisory wording remains accurate). Caught `PR-002` (flat spec fixture construction in scenario 3).

### Step S5

- Checked: Pre-existing open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`) is a reversible design decision grounded in executed IPD `42tuz-wuf50` and `tests/test_check_engine_from_spec_missing.py::TestCheckPlanSpecLinkMissing.test_plan_with_directory_scope_paths_fires`. No disguised prose preconditions (`IPD-Q502`), no uncarried obligations, no unfixed findings, and no irreversible autonomous decisions. Zero human decisions are required to complete review.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261208-speclinkglob-01-67cek-doj88-check-plan-spec-link-missing-glob-match.backlog.md:3`, `.aw/records/meta/67cek-doj88.jsonl:2`, plan `## Goal` (`L12`) | `## Goal` described backlog item `67cek-doj88` as "open backlog item `67cek-doj88`", whereas `67cek-doj88` is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference "graduated backlog item `67cek-doj88`" (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R1 / R4 Test Fixture Accuracy | `tests/record_builder.py:240-244`, `tests/record_builder.py:1136`, `tests/test_check_engine_from_spec_missing.py:52`, plan `## Proposed changes` Section 2 (`L141`, `L145`) | Section 2 instructed creating scenario 3 (flat zero-segment `**` spec directly at `.aw/records/specs/<spec-filename>`) using `_create_spec` / `RecordBuilder`, but `RecordBuilder.spec` enforces a status-subdirectory disposition and raises `ValueError` for `disposition=""`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated Section 2 item 3 to specify creating the flat spec via `agent_workflows/artifact_meta.py::create` with `destination=repo / ".aw" / "records" / "specs" / <spec-filename>` and `project_context=artifact_meta.legacy_context(repo)` (verified to register the flat path in `_meta_state_map`) (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P Code Citations | Plan `## Project conventions discovered (Step 0)` (`L43`), `## Proposed changes` Section 2 (`L141`), `OQ-01` (`L185`) | Used double-`::` method citation (`::TestCheckPlanSpecLinkMissing::test_plan_with_directory_scope_paths_fires`) and shorthand module references instead of Check P Section 11.1 repo-relative `path::Symbol` / `path::Class.method` syntax. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized method and symbol citations to repo-relative `path::Symbol` and `path::Class.method` form (recommendation strength: very strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (1 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 22dor-bav40 --by-human`)
