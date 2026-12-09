---
subject: 73sov-niy55
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/73sov-niy55.jsonl; use `aw show 73sov-niy55`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 73sov-niy55

## Subject-Path

.aw/records/plans/pending/20261209-orchstalefix-01-73sov-niy55-fix-stale-orchestrator-coverage-after-review-sweeps-and-add.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L12`), `## Project conventions discovered` (`L55`), `## Scope check` (`L244`), `## Required tests / validation` (`L253`) | Cited `72keg-cuc75` as `open`, `runner_shared.initialize_run`, and nonexistent `tests/test_command_surface.py` | Corrected to `graduated` backlog item `72keg-cuc75`, `runner_shared.initialize_run_core`, and `tests/test_command_surface_declarations.py` | Verified symbol and file accuracy against repository (`PR-001`) |
| `## Proposed changes` §3 (`L188-L203`), `## Spec / documentation sync` (`L261`) | Omitted `ValueError` handling in `_run_with_scan_once`, omitted `kind_filters`/`not_kind_filters` guard in `is_unfiltered_full_json_audit`, and cited bare `docs/cli-output-contract.md` | Added matching `ValueError` exit-2 handling in `_run_with_scan_once`, required `not kind_filters and not not_kind_filters` in `is_unfiltered_full_json_audit`, and pinned `docs/cli-output-contract.md` Section `16. Artifact Selector Flags` (`16.4`) | Fail-closed error handling, DB-first parity, and exact documentation target (`PR-002`) |
| `V-03` (`L303`) | Demanded CLI output for `aw attention -s approved --kind orchestrator --id6-only` without naming a temporary fixture repository | Scoped CLI demonstrations to a temporary fixture repository containing approved child and orchestrator plans (`--dir <tmp-repo>` or behavioral CLI test output) | Guarantees runtime-demonstration reachability regardless of live repo state (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Tier: complex
- Rationale: Q1=Yes (changes freeze-time preflight semantics, post-review-sweep summary/reconciliation behavior, `aw attention` CLI flags `--kind`/`--not-kind`, and bumps `attention.SCHEMA_VERSION` from `6` to `7`); Q2=No (single Set child plan); Q3=Yes (`13` declared `scope_paths` across 6 production modules, 1 normative doc, and 6 test files spanning two independent subsystems, flagged by `aw ipd lint` with `IPD-Z603`); Q4=Yes (touches freeze-time preflight and post-sweep orchestration); Q5=Yes (modifies `IPD-S408` gating behavior and public JSON schema version). All Checks P, T, R1, R2, R3 (full), R4, R5, R6, S5, S6, and S7 apply.

### Step R1

- Checked: Verified every cited file, module, symbol, spec section, backlog item, and test file against the isolated worktree (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/run_selection_policy.py`, `agent_workflows/coverage_record.py`, `docs/cli-output-contract.md`, `tests/test_freeze_time_refusal.py`, `tests/test_command_surface_declarations.py`, and `.aw/records/backlog/graduated/20261126-orchstalefix-01-72keg-cuc75-orchestrator-coverage-record-stale-after-review-sw.backlog.md`). Found and fixed three broken references in `PR-001` (`tests/test_command_surface.py` does not exist; `runner_shared.initialize_run` is actually `initialize_run_core`; backlog item `72keg-cuc75` is `graduated`, not `open`). Verified all existing `schema_version == 6` assertions across `tests/` are limited to the 3 test files already declared in `scope_paths`.

### Step R2

- Checked: Verified E-01..E-05 and V-01..V-05 1:1 mapping, dependency DAG (`E-01` -> `E-02` -> `E-04` -> `E-05`, `E-03` -> `E-05`), execution contract clauses, scope fence wording, and runtime reachability of every `V-*` demand. Fixed `V-03` (`PR-003`) so the `aw attention -s approved --kind child|orchestrator` demonstrations run against a temporary fixture repository containing approved child and orchestrator plans rather than depending on whatever plans happen to be `approved` in the live repository.

### Step R3

- Checked: Full security and safety review of all proposed changes: (1) `CODE_COVERAGE_STALE` deferral in `enforce_freeze_time_refusal` is tightly restricted to unfinished Sets with at least one lint-passing executable child (`id6 not in failing_ipd_ids` and `evaluate_set_retirement(...).eligible is False`) and never bypasses `CODE_COVERAGE_ABSENT`, `CODE_COVERAGE_FAIL`, `CODE_CHILD_LINT`, `CODE_ROW_NONCONFORMING`, direct orchestrator runs, ready-to-retire Sets, `status_set` transitions, or retirement-time `dispatch_orchestrator_item` re-checks; (2) post-sweep reconciliation reads only local repository state and uses existing `orchestrator_readiness.review_readiness(..., ask=True)` with no shell injection, redacts absolute paths via `_redact_absolute_paths`, and never pushes or auto-approves; (3) `parse_plan_kind_filters` validates against the closed `ipd_schema.KINDS` allowlist and fails closed with exit `2`. No security defects found.

### Step R4

- Checked: Verified correctness, error handling, DB-first vs disk-scan parity, backward compatibility, and right-sizing. Found and fixed `PR-002`: `_run_with_scan_once` had no `try ... except ValueError` around `parse_plan_kind_filters` (risking unhandled exceptions for direct callers), `is_unfiltered_full_json_audit` needed `not kind_filters and not not_kind_filters` so `--all --format json --kind ...` does not bypass filtering, and `docs/cli-output-contract.md` needed its exact target section (`Section 16. Artifact Selector Flags` / `16.4`). Also confirmed that right-sizing is materially violated (`13` `scope_paths`, `IPD-Z603`, 4 files bundled in `E-03`, and two unrelated subsystems), which is escalated under Check R6 (`PR-004`).

### Step R5

- Checked: Reviewed from all four persona lenses (End User / Operator, Maintainer / Reviewer, Security / Compliance, and Execution Agent):
  - Operator: Unfinished-set child runs are no longer blocked by stale parent coverage after review sweeps, post-sweep reconciliation either auto-refreshes or prints one deduplicated `aw ipd coverage <id6>` next step, and `aw attention --kind child` / `--not-kind orchestrator` directly serves operator queue filtering.
  - Maintainer: Preserves spec `76hik-sih74` Sections 2.5b/2.5d/2.5e safety invariants and existing `tests/test_freeze_time_refusal.py` tests; additive `SCHEMA_VERSION` bump `6 -> 7` follows established precedent.
  - Security / Compliance: Closed allowlist for `--kind`, fail-closed exit `2`, and preserved retirement/status-advancement coverage gates.
  - Execution Agent: Executing all 13 `scope_paths` across two independent subsystems in one turn (with `E-03` touching 4 files and overlapping pending plan `52peq-maz16` on `attention.py`, `cli.py`, `docs/cli-output-contract.md`, and `tests/test_attention.py`) overloads a single execution lane and creates avoidable merge contention; decomposing into a 3-child Set resolves this cleanly.

### Step R6

- Checked: Evaluated plan size, file count, subsystem cohesion, and contention with concurrent pending plans (`52peq-maz16`). `73sov-niy55` declares `13` `scope_paths` (7 work files plus 6 test files), already triggers `IPD-Z603` in `aw ipd lint`, bundles 4 files into a single `E-03` checklist item, misstates `- Size assessment: standard` despite exceeding the 8-work-path / 12-total-path guideline, and combines two zero-overlap, zero-dependency subsystems (orchestrator stale-coverage preflight/post-sweep reconciliation vs `aw attention` plan-kind filtering and `SCHEMA_VERSION` 6->7). Furthermore, the `aw attention` subsystem directly overlaps pending plan `52peq-maz16` (`agent_workflows/attention.py`, `agent_workflows/cli.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`), so isolating it into an independent child plan avoids coupling orchestrator-coverage delivery to attention-surface merge reconciliation. Confirmed `orchcovfix` is unused across `.aw/records/` and conforms to the `<= 14`-character setid rule.
- Split-Recommended: yes
- Proposed-Set: orchcovfix
- Orchestrator-Scope: Coordinate stale orchestrator coverage preflight deferral, post-review-sweep coverage reconciliation and summary reporting, and aw attention plan-kind filtering (SCHEMA_VERSION 7) for graduated backlog item 72keg-cuc75, inheriting from_backlog 72keg-cuc75 and blocks_release next.
- Child-Plans:
  - Order 01: Add stale-coverage diagnostic helpers (diagnostic_finding_code, is_coverage_stale_diagnostic, find_stale_orchestrators_in_sets) in agent_workflows/orchestrator_readiness.py and unfinished-set CODE_COVERAGE_STALE deferral in agent_workflows/runner_shared.py::enforce_freeze_time_refusal, with behavioral tests in tests/test_orchestrator_readiness.py and tests/test_freeze_time_refusal.py.
  - Order 02: Add post-review-sweep orchestrator coverage reconciliation (reconcile_post_sweep_orchestrator_coverage) in agent_workflows/runner_shared.py and summary reporting (format_stale_orchestrator_coverage_block) in agent_workflows/render_stream.py, with behavioral tests in tests/test_orchestrator_stale_coverage_sweep.py (depends on executed Order 01).
  - Order 03: Expose Item.plan_role (attention.SCHEMA_VERSION 7) and --kind/--plan-role and --not-kind/--not-plan-role filtering across agent_workflows/attention.py, agent_workflows/cli.py, agent_workflows/command_surface.py, and docs/cli-output-contract.md (Section 16.4), with behavioral tests and schema_version updates in tests/test_attention.py, tests/test_attended_first_class_and_drain_fixes.py, and tests/test_review_staleness_advisory.py (independent of Order 01 and Order 02).

### Step S5

- Checked: Examined `OQ-01`, `OQ-02`, and `OQ-03` plus all review findings (`PR-001`..`PR-004`). `OQ-01`, `OQ-02`, and `OQ-03` are all resolved from repository evidence and non-blocking. `PR-001`, `PR-002`, and `PR-003` are fixed in place (`FIXED`). `PR-004` has `Decision: REPLAN` (`Split-Recommended: yes`), which triggers automated replacement Set authoring under `agent_workflows/review_split.py` rather than escalating a blocking human question (`check.review-finding-unescalated` excludes `replan`). No blocking open questions remain for a human.

### Decisions

| ID | Question | Chosen | Alternatives Considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-01 | Should `73sov-niy55` execute as one 13-file plan or split into a 3-child Set `orchcovfix`? | Recommend splitting via Check R6 (`Split-Recommended: yes`, `Proposed-Set: orchcovfix`, 3 children) with `no-go` / `REJECT - NEEDS REPLAN`. | Keep as a single monolithic 13-file plan and approve with revisions applied. | `aw ipd lint` already flags `IPD-Z603` (13 `scope_paths`), `E-03` bundles 4 work files, the two subsystems share zero code or dependency edges, and isolating `aw attention` avoids merge contention with `52peq-maz16` while letting Order 01/02 execute independently. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Check R1 References | `## Goal` (`L12`), `## Project conventions discovered` (`L55`), `## Scope check` (`L244`), `## Required tests / validation` (`L253`) | Cited nonexistent `tests/test_command_surface.py` (actual file is `tests/test_command_surface_declarations.py`), nonexistent `runner_shared.initialize_run` (actual symbol is `initialize_run_core`), and described `72keg-cuc75` as `open` when its status is `graduated`. | LOW | FIXED | Corrected all three references in place to `tests/test_command_surface_declarations.py`, `runner_shared.initialize_run_core`, and `graduated` backlog item `72keg-cuc75`. |
| PR-002 | MEDIUM | IN-SCOPE | Check R4 Engineering | `## Proposed changes` §3 (`L188-L203`), `## Spec / documentation sync` (`L261`), `agent_workflows/attention.py:7294-7328` | `_run_with_scan_once` had no `try ... except ValueError` around `parse_plan_kind_filters`, `is_unfiltered_full_json_audit` lacked `not kind_filters and not not_kind_filters`, and `docs/cli-output-contract.md` omitted the target section heading. | LOW | FIXED | Added matching `ValueError` handling in `_run_with_scan_once`, required `not kind_filters and not not_kind_filters` in `is_unfiltered_full_json_audit`, and named `docs/cli-output-contract.md` Section `16. Artifact Selector Flags` (`16.4`). |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Reachability | `V-03` (`L303`) | `V-03` demanded live CLI output showing `aw attention -s approved --kind orchestrator --id6-only` without naming a temporary fixture repository; if no approved orchestrator exists in the live repository at execution time, the demonstration is unreachable. | LOW | FIXED | Scoped the `V-03` CLI demonstrations to a temporary fixture repository containing approved child and orchestrator plans (`--dir <tmp-repo>` or behavioral CLI test output). |
| PR-004 | HIGH | IN-SCOPE | Check R6 Decomposition | `aw ipd lint --phase author` (`IPD-Z603`, 13 `scope_paths`), `E-01`..`E-05`, `## Approval and execution gate` (`L319`) | Plan packs 13 `scope_paths` (7 work + 6 test files) and two zero-overlap subsystems (orchestrator stale-coverage preflight/post-sweep reconciliation vs `aw attention` `--kind`/`--not-kind` + `SCHEMA_VERSION` 7, which also contends with `52peq-maz16`) into one child plan with 4 files bundled into `E-03`. | HIGH | REPLAN | Recorded `- Split-Recommended: yes` with 3-child Set `orchcovfix` (Order 01 preflight deferral, Order 02 post-sweep reconciliation/rendering, Order 03 `aw attention` plan-kind filtering) so `review_split.py` can author the replacement Set cleanly. |

### Verdict

- Verdict: **REJECT - NEEDS REPLAN**
- Readiness: **NO-GO**
- Summary: Technical defects in `PR-001`, `PR-002`, and `PR-003` were fixed in place so the specification content is accurate for split authoring, and `PR-004` (`Check R6 Decomposition`) recommends splitting this 13-file two-subsystem plan into the 3-child replacement Set `orchcovfix` (`Split-Recommended: yes`, readiness `no-go`).
