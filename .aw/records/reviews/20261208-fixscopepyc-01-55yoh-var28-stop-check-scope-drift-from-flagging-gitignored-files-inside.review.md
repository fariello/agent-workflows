---
subject: 55yoh-var28
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/55yoh-var28.jsonl; use `aw show 55yoh-var28`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 55yoh-var28

## Subject-Path

.aw/records/plans/pending/20261208-fixscopepyc-01-55yoh-var28-stop-check-scope-drift-from-flagging-gitignored-files-inside.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, records, and commit evidence (`agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `agent_workflows/work_cmd.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, `tests/test_check_scope_drift.py`, `tests/support.py`, `CHANGELOG.md`, `docs/cli-output-contract.md`, commit `7c6682f56`, backlog `88tad-gud39`, and concurrent pending plan `54zad-tiy67`) were verified directly from repository files, plus an empirical temp-repo check of `git status --porcelain --no-renames --untracked-files=all` on new untracked packages containing gitignored `__pycache__/*.pyc` files and ignored-only directories. Three LOW findings (`PR-001`..`PR-003`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Findings` (`F-02`), `## Project conventions discovered` | Called graduated backlog `88tad-gud39` "open", cited its old `.aw/records/backlog/open/...` path, and pinned mutable status `to-review` on `54zad-tiy67` | Updates `88tad-gud39` to "graduated" and `.aw/records/backlog/graduated/...`, and drops the mutable status pin on `54zad-tiy67` | Check P & R1 reference accuracy (`PR-001`) |
| `E-04`, `## Proposed changes`, `## Spec / documentation sync`, `V-04` | Truncated the `CHANGELOG.md` heading to `## 2.0.0 (pending)` | Cites exact `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` heading | Check P Section 11.1 (`PR-001`) |
| `## Project conventions discovered`, `## Scope check` | Documented only `check_scope_drift` consumption of `_changed_path_sources` | Notes shared `ipd_lifecycle.py::finalize_precheck` consumption and non-regression coverage via `tests/test_ipd_lifecycle_cli.py` | Check R4 anti-regression (`PR-003`) |
| `## Approval and execution gate` | Used legacy `Status: approved`, `- Item-Dependencies:`, `Scope-Paths` spellings, omitted `aw kiro run`, and omitted `aw ipd begin` in standalone ownership | Normalizes `status: approved`, `item_dependencies`, `scope_paths` and states conditional standalone vs. managed-runner (`aw oc run`, `aw agy run`, or `aw kiro run`) ownership for both `aw ipd begin` and `aw ipd finalize` | Check R2 & S7 execution contract (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/55yoh-var28.jsonl` (`plan_role: child`, `order: 1`, `set: fixscopepyc`, `from_backlog: 88tad-gud39`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 4 `scope_paths`), plan file (4 `E-*` items across 2 task groups, 4 `V-*` items, 0 open questions).

1. No - preserves `check.scope-drift` rule ID, severity (`error`), output contract, and `_changed_path_sources` / `_paths_changed_by_this_execution` signatures; fixes false-positive flagging of gitignored files in new untracked directories.
2. Yes - modifies `agent_workflows/ipd_lifecycle.py::_changed_path_sources`, which feeds both `finalize_precheck` scope auditing and `check_engine.check_scope_drift` (invoked by `aw commit` via `work_cmd._validate_plan_via_engine`).
3. No - small, focused 4-item bug-fix plan across 2 functions (`_changed_path_sources`, `check_scope_drift`), 1 existing test file, and `CHANGELOG.md`.
4. Yes - `scope_paths` in `.aw/records/meta/55yoh-var28.jsonl` declares all 4 modified files (`agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_check_scope_drift.py`, `CHANGELOG.md`).
5. Yes - a defect in `_changed_path_sources` would affect scope auditing in both `aw ipd finalize` and `check.scope-drift` across every execution.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/ipd_lifecycle.py` (`ChangedPathSources` L2996, `_changed_path_sources` L3029-3050, `_paths_changed_by_this_execution` L3053-3075, `finalize_precheck` L4168), `agent_workflows/check_engine.py` (`"check.scope-drift"` `RuleSpec("error", ...)` L745-747, `_SCOPE_DRIFT_RULE` L5244, `check_scope_drift` L5641-5870, `expanded_changed` / `.rglob("*")` L5824-5849), `agent_workflows/work_cmd.py` (`_validate_plan_via_engine` L398, `run_commit` L992), `agent_workflows/git_commit_helper.py` (`_contained_files` L964), `agent_workflows/runner_shared.py` (`UNTRACKED_REPORT_STATUS_ARGS` L22011), `agent_workflows/lane_containment.py` (`LANE_INVENTORY_STATUS_ARGS` L3660), `tests/support.py` (`scope_drift_repo` L850), `tests/test_check_scope_drift.py` (`test_core_contract_table` L98-155), `CHANGELOG.md` (L7), `docs/cli-output-contract.md`, commit `7c6682f56`, and backlog `88tad-gud39` (`graduated`). Empirically verified `git status --porcelain --no-renames --untracked-files=all` with git 2.53.0 on new untracked packages containing gitignored `__pycache__/*.pyc` and ignored-only directories. Fixed stale `backlog/open/` path, graduated status, mutable `54zad-tiy67` status pin, and truncated `CHANGELOG.md` heading (`PR-001`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (all 4 declared paths match planned edits with zero under-scope or over-scope files), `item_dependencies: none` (composes cleanly with concurrent plan `54zad-tiy67`), concrete behavioral evidence in every `V-*` item (no hardcoded mutable counts, no test-function-name bars, no unsatisfiable exit-0 demands), runtime-demonstration reachability, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (polished under `PR-002`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Removing the `.gitignore`-blind `Path.rglob("*")` walk in `check_scope_drift` eliminates potential traversal into gitignored or nested `.git/` internals while preserving the defensive `.aw/state/` and `.aw/worktrees/` prefix filter, `_is_implicitly_allowed`, and `_scope_match`. Adding the fixed literal `"--untracked-files=all"` argument to the existing `git status --porcelain` list introduces no shell interpolation, untrusted input expansion, credential exposure, or privilege bypass.

### Step R4

- Checked: Correctness and composition with concurrent plan `54zad-tiy67` (`--no-renames` + `--untracked-files=all` verified empirically in git 2.53.0); shared-caller consistency with `ipd_lifecycle.py::finalize_precheck` (`PR-003`); reuse of Git's canonical `.gitignore` handling matching `_contained_files`, `UNTRACKED_REPORT_STATUS_ARGS`, and `LANE_INVENTORY_STATUS_ARGS`; P16 black-box behavioral tests across all 5 scenarios (`E-03`/`V-03`) including anti-vacuity control and end-to-end `aw commit`; right-sizing (4 focused E-items, 4 `scope_paths`, no split needed); and truthful `## Spec / documentation sync` (`CHANGELOG.md` bullet with zero em/en dashes, `docs/cli-output-contract.md` unchanged).

### Step S5

- Checked: Zero pre-existing open questions; all three findings (`PR-001`..`PR-003`, all `LOW` severity and `Low` overall Remediation Risk) fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | R1 References and Check P | `.aw/records/backlog/graduated/20261116-fixscopepyc-01-88tad-gud39-check-scope-drift-flags-gitignored-pycache-pyc-ins.backlog.md:3`, `CHANGELOG.md:7`, plan `L12,L53,L64,L74,L103,L128,L152` | `F-02` cited the pre-graduation path `.aw/records/backlog/open/...` for `88tad-gud39` and `## Goal` called it "open"; `## Project conventions discovered` pinned mutable status `to-review` on `54zad-tiy67`; and `E-04`, `## Proposed changes`, `## Spec / documentation sync`, and `V-04` truncated the `CHANGELOG.md` heading to `## 2.0.0 (pending)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `88tad-gud39` to "graduated" and its `.aw/records/backlog/graduated/...` path, removed the mutable status pin on `54zad-tiy67`, and cited the exact `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` heading (recommendation strength: strong). |
| PR-002 | LOW | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`, `agent_workflows/runners/kiro.py:186`, plan `L161-169` | `## Approval and execution gate` used legacy `Status: approved`, `- Item-Dependencies:`, and `Scope-Paths` spellings, omitted `aw kiro run` beside `aw oc run` and `aw agy run`, and omitted `aw ipd begin` in the conditional standalone vs. managed-runner ownership clause. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Normalized metadata field names and stated conditional standalone vs. managed-runner (`aw oc run`, `aw agy run`, or `aw kiro run`) ownership for both `aw ipd begin` and `aw ipd finalize` (recommendation strength: strong). |
| PR-003 | LOW | IN-SCOPE | R4 Anti-Regression | `agent_workflows/ipd_lifecycle.py:4168-4320` (`finalize_precheck`), `agent_workflows/check_engine.py:5824-5852` (`check_scope_drift`), plan `L59,L115` | `E-01` edits `_changed_path_sources`, which is consumed by both `check_scope_drift` and `ipd_lifecycle.py::finalize_precheck`, but the plan did not note the shared `finalize_precheck` consumer or its regression coverage in `tests/test_ipd_lifecycle_cli.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Documented the shared `agent_workflows/ipd_lifecycle.py::finalize_precheck` consumer and its `tests/test_ipd_lifecycle_cli.py` coverage in `## Project conventions discovered` and `## Scope check` (recommendation strength: medium). |
