---
subject: 35gap-sar89
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/35gap-sar89.jsonl; use `aw show 35gap-sar89`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 35gap-sar89

## Subject-Path

.aw/records/plans/pending/20261208-fixscopepath-01-35gap-sar89-fix-check-scope-paths-todo-substring-false-positive-in-check.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, and records (`agent_workflows/production_checks.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/review_tier.py`, `agent_workflows/status_set.py`, `agent_workflows/artifact_meta.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, `tests/record_builder.py`, `Makefile`, and backlog `46kep-wur23`) were verified directly from repository files. Two findings (`PR-001` HIGH, `PR-002` LOW) were identified, both with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Open questions` (`OQ-01`) | Resolved rationale omitted a recommendation strength label | Appends `Recommendation strength: very strong.` | Check S5 (MD-9) and Check P (`PR-002`) |
| `## Approval and execution gate` | Omitted resolved open-questions declaration and scope fence, used legacy `Status: approved`, and did not prohibit hand-`git mv` or name standalone `aw ipd begin` versus runner leave-in-`pending/` ownership | Adds numbered execution contract covering resolved open questions, `scope_paths` fence with two-way finalize reconciliation, honesty rule, path-scoped `aw commit` / never-push, `status: approved`, prohibition of hand-`git mv` to `.aw/records/plans/executed/`, and runner versus standalone finalize ownership | Check R2 and S7 execution contract (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/35gap-sar89.jsonl` (`plan_role: child`, `order: 1`, `set: fixscopepath`, `from_backlog: 46kep-wur23`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: medium`, 3 `scope_paths`), plan file (3 `E-*` items across 2 task groups, 3 `V-*` items, 1 resolved non-blocking open question `OQ-01`).

1. Yes - modifies `agent_workflows/production_checks.py::_check_ipd_conformance`, the shared production conformance gate invoked by `backlog_graduate_ipd` (`BACKLOG-GRADUATE-IPD`) and `spec_plan_conformance` (`SPEC-PLAN-CONFORMANCE`) across runner production turns.
2. No - touches only `agent_workflows/production_checks.py`, `tests/test_backlog_production.py`, and `tests/test_spec_production.py`; does not touch private-data, commit, worktree-isolation, merge, or sandbox guards.
3. No - bounded 3-item plan across 2 task groups touching 1 production file and 2 unit-test files.
4. Yes - `scope_paths` in `.aw/records/meta/35gap-sar89.jsonl` lists all 3 modified files (`agent_workflows/production_checks.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`).
5. Yes - a flaw in `_has_todo_scope_placeholder` or `_check_ipd_conformance` step 4 could either let plans with unfilled `TODO` placeholders pass production gates or falsely reject valid graduated or spec-produced plans during runner production turns.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/production_checks.py` (`_check_ipd_conformance` L578-681, step 4 `"TODO" in scope_val` at L639, `_lint.S.parse_scope_paths` at L647), `agent_workflows/ipd_schema.py` (`SCOPE_PATHS_GRANDFATHERED` L200, `_scope_path_entry_error` L756-795, `is_todo_scope_placeholder` L798-805, `parse_scope_paths` L808-849), `agent_workflows/ipd_lint.py` (`_scope_paths_gate_applies` L2521-2530, `check_scope_paths` L2563-2635), `agent_workflows/ipd_authoring.py` (`_is_todo_scope_placeholder` L171-178), `agent_workflows/review_tier.py` (`_is_todo_scope_token` L18-25), `agent_workflows/status_set.py` (`run_scope_add_command` L6547-6548, L6572, L6647), `agent_workflows/artifact_meta.py` (`scope_paths` FieldDef L320), `tests/test_backlog_production.py` (`_write_conforming_plan` L99-170, `TestBacklogProductionUnitE10` L197-310), `tests/test_spec_production.py` (`_write_conforming_plan` L108-218, `TestSpecProductionUnitE10` L236-320), `tests/record_builder.py` (`_validate_fields` L201-205, `RecordBuilder.plan` L971-1105), repository-wide `rg` for `["']TODO["'] in` and case-insensitive `todo`/`scope` across `agent_workflows/`, and backlog `46kep-wur23` (`status: graduated`, `blocks_release: next`). Every symbol, behavior, and production-evidence citation resolved accurately.

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` map 1:1 to `V-01`..`V-03`), `scope_paths` (all 3 declared files match planned edits with zero over-scope or under-scope files), `item_dependencies: none`, `from_backlog: 46kep-wur23` and `blocks_release: next` carried from `46kep-wur23`, concrete behavioral evidence and runtime-demonstration reachability in every `V-*` item, no hardcoded live-record or test counts, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (completed under `PR-001`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: `_has_todo_scope_placeholder` is a pure string predicate delegating each comma-separated token to `_lint.S.is_todo_scope_placeholder`. No subprocesses, filesystem I/O, secrets, outbound calls, or privilege bypasses are introduced. The `else` branch in `_check_ipd_conformance` step 4 continues to invoke `_lint.S.parse_scope_paths(scope_val)`, preserving path-traversal (`..`), absolute-path, root-glob, and mixed-`grandfathered` rejections. Leaving `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` unchanged preserves `agent_workflows/status_set.py::run_scope_add_command` L6547-6548 so `aw ipd scope add` never discards existing real scope paths.

### Step R4

- Checked: Reuses the canonical single-token predicate `agent_workflows/ipd_schema.py::is_todo_scope_placeholder` and sentinel `SCOPE_PATHS_GRANDFATHERED` without duplicating prefix logic or regressing `status_set.run_scope_add_command`. Covers both public callers (`backlog_graduate_ipd` and `spec_plan_conformance`), both metadata storage types (`str` and `list[str]`), comma-containing placeholders such as `"TODO (comma-separated repo-relative paths or pathspecs)"`, mixed real-plus-placeholder entries, empty string, and `"grandfathered"`. Uses behavioral P16 tests only (no `inspect`/`ast`/source-text checks), right-sized into 3 cohesive E-items across 3 files, with truthful `## Spec / documentation sync` and a Mermaid `flowchart TD` matching the normative text.

### Step S5

- Checked: Pre-existing open question `OQ-01` is non-blocking (`Blocking: no`), `Status: resolved`, `Owner: plan author`, grounded in `agent_workflows/status_set.py::run_scope_add_command` L6547-6548, and now states `Recommendation strength: very strong.` (`PR-002`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/records/plans/pending/20261208-fixscopepath-01-35gap-sar89-fix-check-scope-paths-todo-substring-false-positive-in-check.ipd.md:142` (`## Approval and execution gate`), `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46` | `## Approval and execution gate` omitted two required execution-contract elements (resolved open questions declaration and declared `scope_paths` fence with two-way finalize reconciliation), used legacy capitalized `Status: approved` instead of `status: approved`, omitted the explicit prohibition against hand-rolled `git mv` to `.aw/records/plans/executed/`, and did not distinguish runner-driven (`aw oc run` / `aw agy run`, leave in `pending/`) versus standalone (`aw ipd begin` + `aw ipd finalize`) ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate paragraph with a complete numbered execution contract containing `status: approved`, resolved open questions (`OQ-01`), declared `scope_paths` fence with two-way finalize reconciliation (no stop clause), honesty rule, path-scoped `aw commit` / never-push, explicit prohibition against hand-`git mv` to `.aw/records/plans/executed/`, and runner versus standalone finalize ownership (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | S5 Open Questions (MD-9) and Check P Technical Writing | `.aw/records/plans/pending/20261208-fixscopepath-01-35gap-sar89-fix-check-scope-paths-todo-substring-false-positive-in-check.ipd.md:116` (`OQ-01`), `.aw/system/workflows/plan-review/steps/s5-questions.md:77` | `OQ-01` recorded a well-evidenced resolution but omitted the required recommendation strength label (`very weak`, `weak`, `medium`, `strong`, or `very strong`) per MD-9. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Appended `Recommendation strength: very strong.` to `OQ-01`'s resolution rationale (recommendation strength: very strong). |
