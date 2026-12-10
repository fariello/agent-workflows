---
subject: 91joh-hip62
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91joh-hip62.jsonl; use `aw show 91joh-hip62`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91joh-hip62

## Subject-Path

.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-10 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, `findings: 0`). All cited files, symbols, specifications, backlog records, and test behaviors were verified directly, including a targeted `--no-cov` pytest verification of `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py` confirming the exact baseline failure profile (`6 failed, 14 passed`). Three `MEDIUM` findings (`PR-001`, `PR-002`, `PR-003`) were identified and fixed in place. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (`L12`), `## Project conventions discovered (Step 0)` (`L56`, `L60`) | Cited backlog `76xah-gin70` under `.aw/records/backlog/open/`, spec `50wuq-buw14` under `.aw/records/specs/implementing/`, and `find_head_status_mismatches` inside `execute_item_core` | Updated paths to `.aw/records/backlog/graduated/...` and `.aw/records/specs/implemented/...`, and cited `agent_workflows/runner_shared.py::_check_item_head_status_mismatch` for `execute_item_core` | Fix stale record paths and exact per-item function symbol (`PR-001`) |
| `V-01` (`L146`), `V-02` (`L151`), `V-03` (`L156`) | Hardcoded collected test counts (`all 8 test items`, `all 12 test items`, `20 passed`) and parametrized test names as V-item pass bars | Required re-derivation of all collected tests in each module at execution time (`0` failures, `0` errors), named the pinned behaviors and mechanisms, and marked current test function names as non-binding pointers | Enforce Check R2 re-derivation convention for collected test counts and test names (`PR-002`) |
| `E-03` step 4 (`L49`), `V-03` (`L156`) | Required globally clean `git status --short` immediately after committing only the two test files | Required `git show --stat --oneline -1` showing only the two declared `scope_paths` and empty `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` | Avoid an unsatisfiable global cleanliness check while the plan file is modified in-progress or in a shared checkout (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

- Checked: `.aw/records/meta/91joh-hip62.jsonl` (`plan_role: child`, `order: 1`, `set: dirtytestfix`, `from_backlog: 76xah-gin70`, `item_dependencies: none`, `priority: medium`, `work_kind: followup`, `highest_e_allocated: "03"`, 2 `scope_paths`: `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 0 open questions).

1. No - updates only two non-core test files; does not change any specification, CLI option, output format, file format, or external contract.
2. No - does not modify production code guarding private data, commits, worktree isolation, merges to `main`, or the sandbox (however, `tests/test_review_sweep_lane_refusal_isolation.py` verifies review-sweep worktree isolation and `dirty_tree_overlap` deferral semantics, so reviewing at `standard` tier ensures full reference, executability, security, and engineering coverage).
3. No - small, focused 3-item plan across 2 test files in a single-plan Set (`dirtytestfix`).
4. Yes - `scope_paths` in `.aw/records/meta/91joh-hip62.jsonl` declares both modified files (`tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py`).
5. No - localized, easily reversible test-fixture updates that cannot lose data or break production behavior.

- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md`; `.aw/records/meta/91joh-hip62.jsonl`; `.aw/records/backlog/graduated/20261210-update-non-01-76xah-gin70-update-non-core-test-fixtures-in-test-review-sweep.backlog.md`; `.aw/records/plans/executed/20261210-dirtyplanov-01-39teh-xoj62-gate-overlapping-dirty-tracked-paths-and-head-status-drift-i.ipd.md`; `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` (`R5.4`, `L444-L470`); `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`; `agent_workflows/runner_shared.py` (`DriverError` `L285`, `dirty_tree_overlap` `L6860`, `INTEGRATION_DEFERRED_STATUS` `L15379`, `CLEAN_BASE_CONSENTED` `L23412`, `clean_base_launch_decision` `L23452-L23497`, `item_dirty_overlap_paths` `L29505`, `find_head_status_mismatches` `L29809`, `enforce_overlapping_dirty_base_gate` `L29854-L29937`, `_initialize_run_core_once` `L48575` calling `enforce_overlapping_dirty_base_gate` at `L50067`, `evaluate_clean_base_for_launch` `L52937`, `execute_item_core` `L55471` calling `_check_item_head_status_mismatch` at `L56366` and `item_dirty_overlap_paths` at `L56423`); `tests/test_review_sweep_lane_refusal_isolation.py` (`L157-L278`); `tests/test_prompt_runner.py` (`L26-L51`, `L228-L236`, `L429-L531`); and targeted `python3 -m pytest --no-cov tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` (`6 failed, 14 passed`).
- Found `PR-001`: `## Goal` (`L12`) cited backlog `76xah-gin70` at `.aw/records/backlog/open/...` (moved to `graduated/`), `## Project conventions discovered (Step 0)` (`L56`) cited spec `50wuq-buw14` at `.aw/records/specs/implementing/...` (lives in `implemented/`), and `L60` named `find_head_status_mismatches` instead of `_check_item_head_status_mismatch` inside `execute_item_core`. Fixed in place.
- Confirmed all other file paths, symbols, quotes (`clean_base_launch_decision` consent contract text at `runner_shared.py:23494-23496`), test comment anchors (`tests/test_prompt_runner.py:442,488`), and baseline failures (`F-01`..`F-04`).

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection; `scope_paths` alignment across both declared test files; `item_dependencies: none` (sole plan in Set `dirtytestfix`); concrete pasted evidence demands and runtime reachability; Mermaid `flowchart TD` synchronization with text (Technical Writing Standard Requirement 12); `## Approval and execution gate` execution contract (human approval gate, scope fence with `--scope-reason`/`--scope-ack` and no STOP-on-scope, hard-MUST output-pasting honesty rule, path-scoped `aw commit 91joh-hip62` with never-push/never-tag, and conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership); absence of disguised prose preconditions (`IPD-Q502`); and Check R2 re-derivation convention.
- Found `PR-002`: `V-01`, `V-02`, and `V-03` hardcoded collected test counts (`all 8 test items`, `all 12 test items`, `20 passed`) and parametrized test names as pass bars rather than demanding re-derivation at execution time and pinning the verified behaviors. Fixed in place.
- Found `PR-003`: `E-03` step 4 and `V-03` demanded a globally clean `git status --short` immediately after committing only the two test files, which fails whenever the IPD file itself has in-progress execution updates or a shared checkout holds un-owned edits. Fixed in place (`D-1`).

### Step R3

- Checked (full form, `standard` tier):
  - Identity and authorization: neither fixture change relaxes human approval or `HEAD`-status-drift enforcement; `"allow_dirty_base": True` in `tests/test_review_sweep_lane_refusal_isolation.py` exercises the documented `clean_base_launch_decision` contract that consent covers only the pre-launch gate while keeping integration-time `dirty_tree_overlap` deferral (`merge-retry`) active.
  - Secrets and trust-boundary inputs: no secrets, credentials, or external inputs are introduced; `E-03` runs `aw sanitize --agent` (`outcome: "clean"`, `findings: 0`).
  - Command and file safety: both `tests/test_prompt_runner.py` fixture commits run fixed list-argv `subprocess.run(["git", ...], cwd=repo, check=True)` inside pytest `tmp_path` temporary repositories with no shell interpolation; `E-03` commits strictly the two declared `scope_paths` through `aw commit 91joh-hip62` without touching un-owned files in a shared checkout.
  - Sensitive data minimization and privileged bypasses: `"allow_dirty_base": True` is scoped solely to the single temporary-repo test case that intentionally dirties `plans[0]` before `execute_item` to reach integration-time deferral, preserving unconsented refusal coverage in `tests/test_clean_base_*.py` and `39teh-xoj62` tests.
- Zero security or privacy defects found.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/documentation sync.
- (A) Correctness and data integrity: adding `"allow_dirty_base": True` in `state["options"]` allows `rd0001` to pass `execute_item_core`'s pre-launch overlap check via `CLEAN_BASE_CONSENTED` while preserving `CLEAN_BASE_WARN` for disjoint `rd0002` (because `if not base.refuses:` precedes `if allow_dirty_base:` at `runner_shared.py:23479-23488`) and preserving `dirty_tree_overlap` deferral (`merge-retry`). Committing seeded artifacts in `tests/test_prompt_runner.py` matches `test_queue_runner_discovers_and_executes_tracked_prompt` (`L235-L236`) and commits both artifact files and `.aw/records/meta/*.jsonl` logs (`.gitignore` excludes only `.aw/state/`, `.aw/worktrees/`, `.aw/records/runs/`).
- (C) Architecture and operability: no production code changes; reuses existing test repo commit pattern.
- (D) Anti-regression and domain invariants: preserves every assertion for parked branches, sweep-lane reset, Review 2 landing, `retry_deferred_integrations`, `--type prompt` selection/mismatch refusal, `[RUN-MIXED-TYPES]`, `resolve_selected_artifact_paths`, and `--allow-mixed`.
- (E) Testing and verification: behavioral temp-repo pytest checks on both `oc` and `agy` plus bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) and `aw sanitize --agent`.
- (F) KISS and right-sizing: 3 concise single-concern `E-*` items across 2 test files; no split warranted.
- Spec/documentation sync: verified truthful (`50wuq-buw14` and `76hik-sih74` were already updated by executed IPD `39teh-xoj62`; this plan updates only legacy test fixtures).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (both items carry `- Carrier-Declined:` citing backlog `76xah-gin70`), and all findings (`PR-001`, `PR-002`, `PR-003`).
- All three findings have `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded reversible reviewer decision `D-1` below. Zero open blocking or non-blocking questions remain, and `{"questions": []}` was written to `.aw/state/lane-submissions/run-20261210T094421Z-4180421/01-91joh-hip62/attempt-1/outcomes/01-91joh-hip62.json`.

### Pass 2

- Re-read the complete revised `.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md` after applying fixes for `PR-001`, `PR-002`, and `PR-003`.
- Verified structural preservation (no front-matter, H2 order, `E-*`/`V-*` IDs, checkboxes, or `Execution state` values altered), synchronized text and Mermaid diagram, and clean `aw ipd lint --phase review-finalize --agent` disposition. No additional pass is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Check R1 References / Check P Proofreading | `.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md:12,56,60`; `.aw/records/backlog/graduated/20261210-update-non-01-76xah-gin70-update-non-core-test-fixtures-in-test-review-sweep.backlog.md`; `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`; `agent_workflows/runner_shared.py:56366` | `## Goal` cited backlog `76xah-gin70` at `.aw/records/backlog/open/...` (already graduated to `graduated/`), `## Project conventions discovered (Step 0)` cited spec `50wuq-buw14` at `.aw/records/specs/implementing/...` (lives in `implemented/`), and `L60` named `find_head_status_mismatches` rather than `_check_item_head_status_mismatch` for `execute_item_core`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated both record paths to their actual on-disk directories (`graduated/` and `implemented/`) and updated `L60` to cite `agent_workflows/runner_shared.py::_check_item_head_status_mismatch`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | Check R2 Executability (re-derivation convention) | `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md:146,151,156` | `V-01`, `V-02`, and `V-03` hardcoded collected test counts (`all 8 test items`, `all 12 test items`, `20 passed`) and parametrized test IDs as the pass bar instead of requiring re-derivation of the collected test set at execution time and stating the pinned behaviors with test function names as non-binding pointers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01`, `V-02`, and `V-03` to require every collected test in the target modules to pass (re-derived at execution time, `0` failures, `0` errors), named the pinned behaviors and mechanisms explicitly, and marked current test function names as non-binding pointers. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Executability / Shared-checkout safety | `.aw/records/plans/pending/20261210-dirtytestfix-01-91joh-hip62-update-non-core-test-fixtures-for-isolated-overlap-and-head.ipd.md:49,156`; `AGENTS.md` (Shared checkout) | `E-03` step 4 and `V-03` required a globally clean `git status --short` immediately after committing only the two test files, which is unsatisfiable while the IPD file itself holds unsaved execution/validation updates before `aw ipd finalize` and conflicts with shared-checkout safety when co-workers have uncommitted work. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Narrowed `E-03` step 4 and `V-03` to verify `git show --stat --oneline -1` (confirming only the two declared `scope_paths` were committed) and empty `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` (`D-1`). Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `E-03` step 4 and `V-03` verify post-commit cleanliness after committing only the two declared test files via `aw commit 91joh-hip62`? | Verify `git show --stat --oneline -1` lists only the two declared `scope_paths` and `git status --short -- tests/test_review_sweep_lane_refusal_isolation.py tests/test_prompt_runner.py` is empty, without requiring global `git status --short` cleanliness. | Keep global `git status --short` cleanliness check (rejected: fails whenever the in-progress IPD file has ticked `E-*`/`V-*` updates before `aw ipd finalize` or when a shared checkout has un-owned edits). | `91joh-hip62` `E-03` (`L49`), `V-03` (`L156`), `## Approval and execution gate` (`L173`), and `AGENTS.md` shared-checkout rules. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 91joh-hip62 --by-human`)
