---
subject: 42zug-gey60
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/42zug-gey60.jsonl; use `aw show 42zug-gey60`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 42zug-gey60

## Subject-Path

.aw/records/plans/pending/20261209-orchcovfix-03-42zug-gey60-expose-item-plan-role-and-add-plan-kind-filtering-to-aw-atte.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). Every cited module, symbol, CLI parser option, command-surface declaration, doc section, test assertion, and Set sibling (`agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/selectors.py`, `agent_workflows/renderers.py`, `agent_workflows/result_types.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`, `tests/test_attention_priority_blocker.py`, `tests/test_command_surface_declarations.py`, backlog `72keg-cuc75`, and Set `orchcovfix` orchestrator `44cot-rib46`) was verified directly from repository files. Five actionable findings (`PR-001` through `PR-005`: 1 `BLOCKER`, 1 `HIGH`, 1 `MEDIUM`, 2 `LOW`, all `Overall: Low` Remediation Risk) were fixed in place, including the critical omission of `"plan_role": it.plan_role` from `attention.py::render_json` (which builds item dicts explicitly rather than calling `_item_dict`) and the schema distinction between `--format json`/`--json` versus `--agent`/`--agent --verbose`. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, `outcome: clean`, 0 findings). Zero open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Single run-on sentence with unexpanded `IPD` and `CLI`; omitted `render_json` and `_item_dict` | Four short active-voice sentences expanding `Implementation Plan Document (IPD)` and `command-line interface (CLI)` and naming `Item`, `render_json`, and `_item_dict` | Check P Requirements 1-2 (`PR-005`) and `PR-001` |
| `E-01`, `## Findings` (`F-01`), `## Proposed changes` section 1, Mermaid flowchart, `OQ-01`, `V-01` | Claimed `_item_dict` emits `"plan_role"` automatically for JSON output; left filter placement ambiguous between `open_questions_filter` and `attended_filter`; allowed empty `--kind ""` to silently disable filtering | Explicitly requires adding `"plan_role": it.plan_role` inside `render_json` alongside `_item_dict` for `--agent`; pins filter placement right after `attended_filter` (after `_annotate_attended_orchestrators` and `stranded_lane_drift`); requires `parse_plan_kind_filters` to fail closed on empty-only inputs such as `--kind ""` or `--kind ","` | Check R4-A correctness (`PR-001`, `PR-003`) and Check P diagram sync (`PR-005`) |
| `E-04`, `## Proposed changes` section 4 | Conflated `--format json` (`schema_version == 7`) with `--agent` (`schema == "aw.agent/v1"`, `data["items"]` under `--verbose`) and conflated `--agent` (`outcome == "cannot-run"`, `exit == 2`) with `--json` (`status == "cannot-run"`, `exit_code == 2`); unexpanded `DB` | Separated exact JSON vs `--agent`/`--agent --verbose` schema and error-record assertions, added empty `--kind ""` test coverage, and expanded `database (DB)` on first use | Check R1/R4-E test accuracy (`PR-002`, `PR-003`) and Check P (`PR-005`) |
| `## Project conventions discovered (Step 0)` | Cited `ipd_schema.KINDS` as a tuple `(KIND_CHILD, KIND_ORCHESTRATOR)` | Corrected to `KINDS: FrozenSet[str] = frozenset((KIND_CHILD, KIND_ORCHESTRATOR))` | Check R1 reference accuracy (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/42zug-gey60.jsonl` (`plan_role: child`, `order: 3`, `set: orchcovfix`, `from_backlog: 72keg-cuc75`, `item_dependencies: none`, `work_kind: bug`, `priority: high`, 7 `scope_paths`), plan file (5 `E-*` items across 3 task groups, 5 `V-*` items, 1 resolved non-blocking open question `OQ-01`).

1. Yes - bumps `attention.SCHEMA_VERSION` from `6` to `7`, adds `plan_role` to `attention.Item` and JSON/`--agent` item payloads, adds public CLI flags `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` on `aw next` / `aw attention`, updates `command_surface.py`, and updates `docs/cli-output-contract.md` Section `16.4`.
2. No - touches read-only attention views, CLI argument parsing, command-surface declarations, output contract documentation, and tests; does not touch private-data sanitizers, commit helpers, worktree isolation, merge-to-main gates, or OS sandbox profiles.
3. No - bounded 5-item plan across 3 task groups delivering one cohesive feature (`Item.plan_role` and plan-kind filtering on `aw attention`).
4. Yes - `scope_paths` in `.aw/records/meta/42zug-gey60.jsonl` lists all 7 modified files (`agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`).
5. Yes - bumping `attention.SCHEMA_VERSION` and changing `render_json` / `_item_dict` / `cli.py` affects machine consumers and pinned schema-version tests across the test suite.

Tier: `standard`.

### Step R1

- Checked: `SCHEMA_VERSION` (`6`), `Item`, `_attended_from_fields`, `_plan_set_and_order`, `_annotate_attended_orchestrators`, `_item_dict`, `_item_from_state`, `_scan_db_first`, `_plans_record`, `render_json`, `validate_status_tokens`, `prune_drift_to_selection`, `run`, and `_run_with_scan_once` (`is_unfiltered_full_json_audit`, `early_need_terminal_fields`, `stranded_lane_drift`, `stale_review_filter`, `attended_filter`, `ctx.is_agent`, `fmt == "json" or ctx.is_json`) in `agent_workflows/attention.py`; `p_attention` and `_DESCRIPTIONS["next"]` in `agent_workflows/cli.py`; `add_selector_args` in `agent_workflows/selectors.py` (confirmed zero flag collision with `--kind`/`--plan-role`/`--not-kind`/`--not-plan-role`); `KIND_CHILD`, `KIND_ORCHESTRATOR`, `KINDS` in `agent_workflows/ipd_schema.py`; `next`/`attention`/`att`/`todo` declarations in `agent_workflows/command_surface.py`; `AgentRenderer`/`JsonRenderer` in `agent_workflows/renderers.py` and `to_agent_record` in `agent_workflows/result_types.py`; `docs/cli-output-contract.md` Section `16.4`; repo-wide grep for `schema_version` / `SCHEMA_VERSION` confirming only `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py` pin `6` (`tests/test_attention_priority_blocker.py` compares dynamically against `attention.SCHEMA_VERSION`). Caught and fixed `PR-001` (`render_json` hand-builds item dicts), `PR-002` (`--agent` vs `--json` output schemas), and `PR-004` (`KINDS` frozenset type).

### Step R2

- Checked: 1:1 `E-01`..`E-05` to `V-01`..`V-05` bijection with concrete diffs, static checks, pytest runs, and observed CLI output (`V-04` is reachable via `E-01` + `E-02` + `E-04`); `scope_paths` matches all 7 edited files with zero file overlap against Orders 01 and 02 (`78xey-pud52`, `56cuq-wur40`); `item_dependencies: none` is accurate; no hardcoded mutable-tree counts; no disguised human preconditions (`IPD-Q502`); execution contract in `## Approval and execution gate` covers resolved open questions, scope fence with `--scope-reason`/`--scope-ack`, honesty rule, `aw commit` in isolated worktree without push, and conditional runner/standalone lifecycle transition without manual `git mv`.

### Step R3

- Checked: full security and privacy rubric. `aw next` / `aw attention` is strictly read-only (writes nothing to disk, runs no shell commands, makes no outbound network calls). `parse_plan_kind_filters` validates every input token against the closed two-value enum `ipd_schema.KINDS` and fails closed with exit code `2` on unrecognized or empty-only values (`PR-003`). No secrets, sensitive logging, or privilege bypasses are introduced.

### Step R4

- Checked: (A) Correctness: fixed the `BLOCKER` omission of `"plan_role": it.plan_role` in `attention.py::render_json` (`PR-001`), fixed filter ordering relative to `_annotate_attended_orchestrators` and `stranded_lane_drift` and empty-token fail-closed validation (`PR-003`). (C) Architecture: reuses `ipd_schema.KINDS`, `_plan_set_and_order`, `prune_drift_to_selection`, and the `validate_status_tokens` fail-closed `ValueError` -> exit `2` / `cannot-run` pattern; keeps `Item.plan_role` optional and trailing so positional `Item(...)` constructions remain compatible. (D) Anti-regression: preserves default unfiltered output, preserves `attended_waiting_on` under `--kind orchestrator`, and updates all 3 pinned `schema_version == 6` test files in lockstep. (E) Testing: fixed `--format json`/`--json` vs `--agent`/`--agent --verbose` schema assertions (`PR-002`) and added empty `--kind ""` test coverage (`PR-003`); all tests are behavioral with zero source inspection. (F) KISS/UX: right-sized 5-item plan across 3 task groups, zero overlap with siblings `78xey-pud52` and `56cuq-wur40`, and full CLI/command-surface/`docs/cli-output-contract.md` synchronization.

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`) matches backlog `72keg-cuc75` AC 3 and `aw ipd scaffold`'s existing `--plan-role`/`--kind` flag pairing. Zero disguised prose preconditions (`IPD-Q502`), zero uncarried obligations, zero irreversible autonomous decisions, and all five findings (`PR-001`..`PR-005`) had `Overall: Low` Remediation Risk and were fixed in place. Recorded the two reversible reviewer decisions (`D-1`, `D-2`) below. Zero human decisions remain.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Where in `_run_with_scan_once` should `kind_filters` and `not_kind_filters` execute? | Immediately after `attended_filter` (after `_annotate_attended_orchestrators` and `stranded_lane_drift`, before `sort_items_with_notices`), pruning `drift` via `prune_drift_to_selection(..., selected_trees=type_filters or None)`. | Run beside `open_questions_filter` (line 7785, before `_annotate_attended_orchestrators` and `stranded_lane_drift`, which could hide children before orchestrator annotation or leave stranded-lane drift unpruned). | `agent_workflows/attention.py:7785-7915` (`_annotate_attended_orchestrators`, `stale_review_filter`, `attended_filter`). | yes |
| D-2 | How should `parse_plan_kind_filters` handle an explicitly supplied empty/comma-only argument such as `--kind ""` or `--kind ","`? | Fail closed by raising `ValueError` (exit `2` / `cannot-run`) whenever a non-empty `raw_values` sequence yields zero tokens, while returning `frozenset()` when `raw_values` is `None` or `[]`. | Silently ignore empty segments and return `frozenset()` (would treat `--kind ""` as an unfiltered view, defeating fail-closed filtering). | `agent_workflows/attention.py::run:7241-7270` and `docs/cli-output-contract.md:656` (fail-closed filter validation contract). | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | Check R1 References / Check R4-A Correctness | `agent_workflows/attention.py::render_json:3932-3956`, `agent_workflows/attention.py::_item_dict:522-527` | `E-01`, `F-01`, `## Proposed changes` section 1, and `V-01` assumed `_item_dict` emits `"plan_role"` in JSON output. In reality, `_item_dict` is used only by `--agent`, while `render_json` (used by `--format json` and `--json`) constructs item dicts explicitly by hand, so following the plan literally would bump `SCHEMA_VERSION` to `7` while omitting `"plan_role"` from JSON payloads. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `E-01`, `F-01`, `## Proposed changes` section 1, `OQ-01`, the Mermaid flowchart, and `V-01` to require adding `"plan_role": it.plan_role` inside `render_json` alongside `_item_dict` for `--agent` (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | Check R1 References / Check R4-E Testing | `agent_workflows/attention.py:7261-7268,7397-7404,7999-8100`, `agent_workflows/renderers.py:247,376`, `agent_workflows/result_types.py:368-370` | `E-04` and `## Proposed changes` section 4 asserted that `--agent` emits `schema_version == 7` and `status == "cannot-run"` / `exit == 2` identically to `--json`. In reality, `--format json`/`--json` emit `schema_version == 7` (via `render_json`) and `status == "cannot-run"` / `exit_code == 2` on error (via `JsonRenderer`), whereas `--agent` emits `schema == "aw.agent/v1"`, includes `data["items"]` only under `--verbose`, and emits `outcome == "cannot-run"` / `exit == 2` on error (via `AgentRenderer`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Separated the exact JSON (`--format json`, `--json`) and `--agent` / `--agent --verbose` payload and error-record assertions in `E-01`, `E-04`, and `## Proposed changes` section 4 (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R4-A Correctness / Check R4-C Architecture | `agent_workflows/attention.py:7785-7915` (`open_questions_filter`, `_annotate_attended_orchestrators`, `attended_filter`) | `## Proposed changes` section 1 placed filtering "alongside `attended_filter` / `open_questions_filter`" (which sit on opposite sides of `_annotate_attended_orchestrators` and `stranded_lane_drift`), and allowed `parse_plan_kind_filters` to silently return an empty filter set on explicit empty inputs like `--kind ""` or `--kind ","`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Pinned filter placement to immediately after `attended_filter` (after `_annotate_attended_orchestrators` and `stranded_lane_drift`, before `sort_items_with_notices`) and required `parse_plan_kind_filters` to raise `ValueError` on non-empty input lists containing zero non-empty tokens, with corresponding test coverage in `E-04` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check R1 References | `agent_workflows/ipd_schema.py:52` (`KINDS: FrozenSet[str] = frozenset((KIND_CHILD, KIND_ORCHESTRATOR))`) | `## Project conventions discovered (Step 0)` cited `ipd_schema.KINDS` as a tuple `(KIND_CHILD, KIND_ORCHESTRATOR)` instead of `FrozenSet[str]`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected the `ipd_schema.KINDS` citation in `## Project conventions discovered (Step 0)` to `KINDS: FrozenSet[str] = frozenset((KIND_CHILD, KIND_ORCHESTRATOR))` (recommendation strength: strong). |
| PR-005 | LOW | IN-SCOPE | Check P Proofreading (Technical Writing Standard) | `.aw/records/plans/pending/20261209-orchcovfix-03-42zug-gey60-expose-item-plan-role-and-add-plan-kind-filtering-to-aw-atte.ipd.md#Goal`, `#Detailed Implementation Checklist (TODO)`, `#Open questions` | Long multi-clause sentences in `## Goal`, `E-01`, `E-04`, and `OQ-01`, unexpanded first-use acronyms (`IPD`, `CLI`, `DB`), and Mermaid flowchart label needing sync with `render_json` vs `--agent`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences into shorter active-voice sentences, expanded `Implementation Plan Document (IPD)`, `command-line interface (CLI)`, and `database (DB)` on first use, and synchronized the Mermaid flowchart with `render_json` and `_item_dict` (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
