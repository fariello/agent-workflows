---
subject: 71pij-gek38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/71pij-gek38.jsonl; use `aw show 71pij-gek38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 71pij-gek38

## Subject-Path

.aw/records/plans/pending/20261209-fixnondeterm-01-71pij-gek38-order-aw-check-next-actions-deterministically-by-severity.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited source modules, helper functions, documentation files, backlog records, executed plans, and regression test files were verified directly from repository files, and `doctor._categorize_drift`, `check_engine.enrich_drift`, and `artifact_core.drift_exit_code` behaviors were verified against the target rules and edge severities. Two findings (`PR-001` `LOW` and `PR-002` `MEDIUM`, both `Low` Remediation Risk) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Called graduated backlog item `68tax-veh22` "open backlog item `68tax-veh22`" | States "graduated backlog item `68tax-veh22`" | Check P factual accuracy (`PR-001`) |
| `E-02` scenario (a), `## Proposed changes` item 2.1 | Instructed seeding `check.ipd-lint-diagnostic` and `check.scope-path-target-stale` on "a pending plan" without specifying separate files | Specifies two distinct pending plan files (with the `error` plan lint-clean) plus the spec file so `doctor._categorize_drift` emits three distinct location-keyed fix strings | Prevent fallback fix-string collision in `E-02` scenario (a) (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/71pij-gek38.jsonl` (`plan_role: child`, `order: 1`, `set: fixnondeterm`, `from_backlog: 68tax-veh22`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: medium`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 2 resolved non-blocking open questions).

1. Yes - changes the public CLI output ordering of `next_actions` (`--json`), top-level `next` (`--agent`), and `Next` lines (human) emitted by `aw check`.
2. No - edits only the `next_actions` fix-collection and emission loop in `agent_workflows/cli.py::_run_check` and adds `tests/test_check_next_actions_order.py`; does not touch leak sanitization, commit locking, git commit helpers, worktree isolation, egress policy, or sandbox profiles.
3. No - small 3-item plan across 3 task groups and 2 files.
4. Yes - `scope_paths` in `.aw/records/meta/71pij-gek38.jsonl` explicitly lists `agent_workflows/cli.py` and `tests/test_check_next_actions_order.py`.
5. No - read-only check output ordering with zero data mutation, preserving the `exit_code == 0` static-action branch and empty-fix fallback branch verbatim.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/cli.py` (`_run_check`, `_emit_bounded_agent_record`, `--strict-setid-length`, all `seen_*` and `next_actions` sites across `agent_workflows/`), `agent_workflows/result_types.py` (`CommandResult.to_dict`, `CommandResult.to_agent_record`), `agent_workflows/renderers.py` (`HumanRenderer.render`), `agent_workflows/doctor.py` (`resolve_next_actions`, `_categorize_drift`), `agent_workflows/check_engine.py` (`_DEFAULT_RULESPEC`, `enrich_drift`, `check_types`, rules `check.ipd-lint-diagnostic`, `check.scope-path-target-stale`, `check.setid-length-warn`), `agent_workflows/artifact_core.py` (`drift_exit_code`), `agent_workflows/migrations/chain.py` (`write_metadata_schema`), `tests/support.py` (`init_repo`), `docs/cli-output-contract.md`, backlog items `68tax-veh22` (`graduated`), `11nab-voq68` (`done`), and `93dey-gan24` (`done`), executed plan `69nuh-yoz59`, and all seven existing test files listed in `## Required tests / validation` (`tests/test_check_severity_tally.py`, `tests/test_check_recovery_fidelity.py`, `tests/test_check_findings_grouping.py`, `tests/test_check_finding_path_relativity.py`, `tests/test_json_surface_leak_posture.py`, `tests/test_scope_path_stale_companion.py`, `tests/test_scope_path_target_stale.py`, plus confirming `tests/test_check_next_actions_order.py` does not yet exist). Found one stale backlog status label (`PR-001`) and verified every other symbol, file path, and claim.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` completeness (`agent_workflows/cli.py`, `tests/test_check_next_actions_order.py`), `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, zero hardcoded live-artifact counts or frozen collected test counts, reachability of every behavioral demonstration and command (including checking `doctor._categorize_drift` outputs on the three target rules and `check_engine.enrich_drift` / `artifact_core.drift_exit_code` on empty and unknown severities), absence of disguised human preconditions (`IPD-Q502`), and complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence without a "stop and report" out-of-scope clause, pasted-output honesty rule, path-scoped `aw commit` without push, and conditional runner/standalone lifecycle finalization). Fixed `E-02` scenario (a) artifact isolation (`PR-002`) so the subprocess determinism test reliably produces three distinct fix strings.

### Step R3

- Checked: trust boundaries and leak posture for `next_actions` and `--agent` `next` (`CommandResult.to_agent_record` and `CommandResult.to_dict` continue to apply `_schema.redact_home_paths`, and `tests/test_json_surface_leak_posture.py` remains in the targeted validation suite). No secrets, authorization changes, file writes, or egress changes are introduced by reordering in-memory `fix` strings in `_run_check`.

### Step R4

- Checked: correctness and determinism (replacing `seen_fixes = set()` with `fixes_by_severity: dict[int, list[str]] = {0: [], 1: [], 2: []}` and `dict.fromkeys` across ranks `(0, 1, 2)` removes all `set` iteration, aligns `sev_rank` with `err_cnt`/`warn_cnt`/`info_cnt` and `artifact_core.drift_exit_code`, preserves encounter order inside each tier, and promotes duplicate cross-severity fixes upward to their highest tier without repetition); architecture and scope (confirmed `_run_check` is the sole unordered `set` feeding `next_actions` in `agent_workflows/`, preserving `93dey-gan24`'s separation between `Remediation.detailed_fix` and `Drift.recovery`, `exit_code == 0` static actions, and empty-fix fallback); anti-regression and behavioral testing per `GUIDING_PRINCIPLES.md` P16 (zero source-inspection assertions, real `PYTHONHASHSEED` subprocess checks across `--agent`, `--json`, and human `--no-color`, bare `python3 -m pytest` invocation); right-sizing (3 focused E-items); Technical Writing Standard Requirement 12 (Mermaid `flowchart TD` matches the normative text cleanly); and `## Spec / documentation sync` (`docs/cli-output-contract.md` verified to require no update).

### Step S5

- Checked: `OQ-01` and `OQ-02` are both `- Blocking: no`, `- Status: resolved`, `- Owner: plan author`, reversible (`yes`), and grounded in verified repository evidence (`agent_workflows/cli.py::_run_check`, `agent_workflows/check_engine.py::_DEFAULT_RULESPEC`, and `agent_workflows/artifact_core.py::drift_exit_code`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261204-fixnondeterm-01-68tax-veh22-check-agent-next-actions-deterministically-by-severity.backlog.md:3` (`status: graduated`), `.aw/records/plans/pending/20261209-fixnondeterm-01-71pij-gek38-order-aw-check-next-actions-deterministically-by-severity.ipd.md:12` (`## Goal`) | `## Goal` described backlog item `68tax-veh22` as "open backlog item `68tax-veh22`", whereas `68tax-veh22` is already `status: graduated` under `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "graduated backlog item `68tax-veh22`" (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R2 / R4 Test Fixture Reachability | `agent_workflows/doctor.py::_categorize_drift`, `.aw/records/plans/pending/20261209-fixnondeterm-01-71pij-gek38-order-aw-check-next-actions-deterministically-by-severity.ipd.md:27,130-135` (`E-02`, `## Proposed changes` item 2.1) | `E-02` scenario (a) and `## Proposed changes` item 2.1 instructed seeding `check.ipd-lint-diagnostic` (`info`) and `check.scope-path-target-stale` (`error`) on "a pending plan" without specifying separate files. Because `doctor._categorize_drift` emits the location-keyed fallback `'inspect <location> frontmatter and schema conformity.'` for all three target rules, placing both findings on the same pending plan collapses their fix strings into one string and prevents verifying distinct `error` vs. `info` ordering across `PYTHONHASHSEED` values. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified in `E-02` scenario (a) and `## Proposed changes` item 2.1 that `check.ipd-lint-diagnostic` and `check.scope-path-target-stale` must live on two separate pending plan files (with the `error` plan lint-clean) alongside the spec file so `doctor._categorize_drift` produces three distinct fix strings (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (2 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 71pij-gek38 --by-human`)
