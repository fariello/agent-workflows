---
subject: 72dem-qic85
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/72dem-qic85.jsonl; use `aw show 72dem-qic85`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 72dem-qic85

## Subject-Path

.aw/records/plans/pending/20261209-filterpreexec-01-72dem-qic85-filter-pre-executed-skip-items-from-runner-startup-output.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit `0`, `outcome: clean`, `0` findings). All cited source modules, host wrappers, tests, commits, and records (`agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, commit `64ec9a016`, graduated backlog `59rof-sey41`, executed plan `45mih-hop53`, `tests/test_runner_shared.py`, `tests/test_runner_shared_restored_behavior.py`, `tests/test_run_summary_table.py`, `tests/test_spec_edit_ack_gate.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, and `aw ipd finalize --help`) were verified directly. Four findings (`PR-001` HIGH, `PR-002` HIGH, `PR-003` MEDIUM, `PR-004` LOW) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` (`L12`), `## Project conventions discovered` (`L83`) | Cited `59rof-sey41` under `.aw/records/backlog/open/...` as "graduates" and quoted legacy bullet `- Item-Dependencies: executed:45mih-hop53` | Cites graduated backlog `59rof-sey41` under `.aw/records/backlog/graduated/...` as "implements graduated backlog item" and references `item_dependencies: executed:45mih-hop53` in metadata log | Factual accuracy against `aw show 59rof-sey41` and metadata-schema-2 convention (`PR-004`) |
| `E-04` item 4 (`L69`), `V-04` (`L162`) | Instructed passing `include_skipped=True` to host wrappers `agy.print_status` and `oc.print_status` despite `E-03` leaving host wrapper signatures unchanged | Verifies default omission and omitted count through `agy.print_status(run_dir)` / `oc.print_status(run_dir)` and `include_skipped=True` through `runner_shared.print_status(run_dir, driver_label=..., include_skipped=True)` and `format_slated_artifacts_table(..., include_skipped=True)` | Resolves internal signature contradiction that would raise `TypeError` (`PR-001`) |
| `E-02` (`L47-L49`), `E-03` (`L57`), `## Proposed changes` items 1-3 (`L102-L110`) | Left `omitted_count` source, safe visible-index lookup, `refusal_of_item` guard in `format_slated_artifacts_table`, `Collection` import in `render_stream.py`, and `by_id` active-queue lookup in `enforce_spec_edit_ack_gate` implicit | Specifies deterministic `executed`-based `omitted_count`, dict-based `visible_req_idx.get(id6) != visible_exec_idx`, `refusal_of_item(q_item) is None` guard, `Collection` import, and `active_queue` in `by_id` | Closes edge cases and aligns with `render_run_summary_table` safety guard (`PR-003`) |
| `E-05` (`L73-L75`), `## Required tests / validation` (`L125-L132`), `V-05` (`L167`) | Included pytest runs only (omitted `ruff`, `mypy`, `aw sanitize --agent`, and core-tier wall-time corroboration note) | Adds `ruff`, `mypy`, `aw sanitize --agent`, and the `aw suite` wall-time corroboration note | Standard repository validation coverage (`PR-004`) |
| `## Approval and execution gate` (`L176`) | Unconditionally instructed `aw ipd begin` and `aw ipd finalize ... -m "<summary>" --apply` and omitted scope fence, honesty rule, and never-push | Replaces with complete execution contract: human approval gate, scope fence with reconciliation, honesty rule, path-scoped `aw commit` + never-push, and conditional runner vs standalone lifecycle transition using `--message` | Check R2/S7 execution-contract compliance and valid `aw ipd finalize --message` flag (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/72dem-qic85.jsonl` (`plan_role: child`, `order: 1`, `set: filterpreexec`, `from_backlog: 59rof-sey41`, `blocks_release: next`, `item_dependencies: executed:45mih-hop53`, `priority: medium`, `work_kind: bug`, `highest_e_allocated: "05"`, 3 `scope_paths`), plan file (5 `E-*` items across 2 task groups, 5 `V-*` items, 0 open questions).

1. Yes - changes runner startup terminal output across all four host runners (`aw agy run`, `aw oc run`, `aw codex run`, `aw kiro run`), adds optional keyword arguments to `render_stream.format_run_order_announcement`, `runner_shared.format_slated_artifacts_table`, and `runner_shared.print_status`, and narrows `enforce_spec_edit_ack_gate` / `spec_impacts_for_queue` to exclude pre-executed skip items.
2. No - does not touch private-data sanitizers, commit helpers, worktree isolation, merge locks, or host sandbox profiles.
3. No - focused 5-item bug fix across 2 shared runner modules and 1 new test file implementing one graduated backlog item (`59rof-sey41`).
4. Yes - `scope_paths` in `.aw/records/meta/72dem-qic85.jsonl` declares all 3 modified/added paths (`agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_runner_startup_omit_pre_executed.py`).
5. Yes - `enforce_spec_edit_ack_gate` guards specification edits across all four host runners, and `announce_run_order` writes durable `run-order` events consumed by `aw runs` and `render_run_summary_table`.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/run_selection_policy.py::is_pre_executed_skip_item:1537-1548`; `agent_workflows/runner_shared.py` (`spec_impacts_for_queue:693-734`, `print_status:1427-1440`, `format_slated_artifacts_table:24027-24095`, `enforce_spec_edit_ack_gate:28409-28628`, `initialize_run_core:48207-48302`, `run_order_rationale:67749-67843`, `announce_run_order:67912-68047`, `queue_with_plan_paths:68154-68176`); `agent_workflows/render_stream.py` (`L41` imports, `format_spec_impact_announcement:3565`, `format_run_order_announcement:3779-3846`, `render_run_summary_table:5093-5275`); host wrappers `agent_workflows/runners/agy.py:3614`, `oc.py:4543`, `codex.py:570`, `kiro.py:443` (confirmed all four declare `def print_status(run_dir: Path) -> None:`, proving `PR-001`); commit `64ec9a016`; backlog `.aw/records/backlog/graduated/20261129-filterpreexec-01-59rof-sey41-runner-startup-omit-pre-executed-noise.backlog.md` (`status: graduated`, proving `PR-004`); executed plan `.aw/records/plans/executed/20261102-metastore-13-45mih-hop53-perform-the-attended-metadata-cutover-commit.ipd.md`; `aw ipd finalize --help` (confirmed `--message MESSAGE`, no `-m` flag, proving `PR-002`); and cited test suites `tests/test_runner_shared.py::PrintStatusRenderingTests:347-391`, `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue:126-250`, `tests/test_run_summary_table.py`, `tests/test_spec_edit_ack_gate.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py`.

### Step R2

- Checked: `E-01..E-05` to `V-01..V-05` 1:1 bijection; `scope_paths` alignment across all 3 paths; `item_dependencies: executed:45mih-hop53` (already satisfied on `main`); runtime-demonstration reachability of all `V-*` items (all demand diffs and concrete behavioral pytest runs); Mermaid flowchart consistency with prose (Technical Writing Standard Requirement 12); `E-03` vs `E-04` `print_status` signature consistency (fixed via `PR-001`); complete `## Approval and execution gate` execution contract (fixed via `PR-002`); absence of disguised human preconditions (`IPD-Q502`); and Check R2 re-derivation compliance. Post-revision `aw ipd lint --phase review-finalize --agent` passed with 0 findings.

### Step R3

- Checked: all five full-form Security and Privacy rubric items. (1) Identity and authorization: `enforce_spec_edit_ack_gate` continues to gate every runnable plan declaring `.spec.md` edits (including TTY confirmation and unattended refusal), excluding only items already `executed` with zero `attempts` and `action == "skip"` or `initial_status == "executed"` (`is_pre_executed_skip_item`), so no runnable spec edit can bypass human acknowledgement. (2) Trust-boundary inputs and secrets: no secrets or external inputs are introduced; `format_slated_artifacts_table` preserves `refusal_of_item(q_item) is None` (`PR-003`) so refused items are never hidden. (3) Queries, commands, and file safety: read-only display filtering and in-memory queue filtering; durable `state.json` and `events.jsonl` remain complete and unmodified. (4) Sensitive data/error minimization: no sensitive paths or payloads logged; `aw sanitize --agent` added to `E-05`/`V-05` (`PR-004`). (5) Privileged bypasses/abuse controls: none introduced; `is_pre_executed_skip_item` returns `False` for `reviewed` plans awaiting human approval, so they remain visible and gated. Zero security defects found.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/doc sync. (A) Correctness and data integrity: durable `state.json`, `state["run_order"]`, and `events.jsonl` remain completely unfiltered; `PR-001` resolved the `print_status` signature mismatch in `E-04`; `PR-003` tightened `omitted_count` determinism, dict-based visible-index lookup (`visible_req_idx.get(id6) != visible_exec_idx`), `refusal_of_item` parity in `format_slated_artifacts_table`, and `active_queue` usage in `enforce_spec_edit_ack_gate`'s `by_id` lookup. (C) Architecture and operability: reuses `run_selection_policy.is_pre_executed_skip_item` as the single predicate, preserves `render_stream.py` purity (no `runner_shared` module-level import), and reaches all four host drivers through shared functions without modifying `agent_workflows/runners/*.py`. (D) Anti-regression and domain invariants: preserves minimal-dict callers in `TestSpecImpactsForQueue`, preserves `PrintStatusRenderingTests` host-wrapper parity, preserves exact output when `omitted_ids` is `None`/empty, and preserves visibility of `reviewed` plans awaiting approval. (E) Testing and verification: new behavioral suite `tests/test_runner_startup_omit_pre_executed.py` covering all four startup surfaces and both `agy` and `oc` `initialize_run --prepare-only` plus 6 regression suites, static checks (`ruff`, `mypy`), bare `python3 -m pytest`, and `aw sanitize --agent` (`PR-004`). (F) KISS, principles, and UX: concise one-line omitted counts eliminate hundreds of lines of startup noise on large partially executed Sets while preserving full audit logs. Right-sizing: 5 focused `E-*` items across 2 task groups (3 `scope_paths`), each executable in one focused pass. Spec/doc sync: `N/A` substantiated because no spec or doc pins exact line-by-line startup announcement formatting and durable auditability invariants remain intact.

### Step S5

- Checked: zero pre-existing open questions; zero disguised prose preconditions (`IPD-Q502`); all four findings (`PR-001`..`PR-004`) had `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded the two reversible reviewer decisions (`D-1`, `D-2`) below. Zero unresolved blocking or non-blocking open questions remain, and zero human decisions are needed.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` test `include_skipped=True` for `print_status` given that `E-03` preserves the 1-argument host wrapper signatures? | Test default omission and omitted-count output through `agy.print_status(run_dir)` and `oc.print_status(run_dir)`, and test `include_skipped=True` through `runner_shared.print_status(run_dir, driver_label=..., include_skipped=True)` and `format_slated_artifacts_table(..., include_skipped=True)`. | Widen all four `agent_workflows/runners/*.py::print_status` signatures (expands `scope_paths` by 4 files with no CLI consumer). | `agent_workflows/runners/agy.py:3614`, `oc.py:4543`, `codex.py:570`, `kiro.py:443`, `tests/test_runner_shared.py:347-391`, and plan `E-03` item 4. | yes |
| D-2 | Should `format_slated_artifacts_table` include the `refusal_of_item(q_item) is None` guard when omitting pre-executed skip items? | Yes - guard omission with `is_pre_executed_skip_item(q_item) and refusal_of_item(q_item) is None`, matching `render_stream.render_run_summary_table`. | Check only `is_pre_executed_skip_item(q_item)` (diverges from `render_run_summary_table` and could hide an item carrying a recorded refusal). | `agent_workflows/render_stream.py:5226-5233`. | yes |

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Check R2 Executability / Signature Contradiction | `agent_workflows/runners/agy.py::print_status:3614`, `agent_workflows/runners/oc.py::print_status:4543`, plan `E-03` item 4 (`L58`), `E-04` item 4 (`L69`) | `E-03` explicitly preserves host `print_status(run_dir)` wrapper signatures unchanged, yet `E-04` item 4 required passing `include_skipped=True` to `agy.print_status` and `oc.print_status`, which would raise `TypeError`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` item 4 and `V-04` to test default omission via `agy.print_status(run_dir)` / `oc.print_status(run_dir)` and `include_skipped=True` via `runner_shared.print_status(..., include_skipped=True)` and `format_slated_artifacts_table(..., include_skipped=True)` (recommendation strength: very strong). |
| PR-002 | HIGH | UNDER-SCOPE | Check R2 Executability / Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `steps/s7-finalize.md:31-36`, `aw ipd finalize --help` (`--message`), plan `## Approval and execution gate` (`L176`) | `## Approval and execution gate` unconditionally instructed `aw ipd begin` and `aw ipd finalize` (missing runner-vs-standalone conditional ownership), used invalid flag `-m` instead of `--message` on `aw ipd finalize`, and omitted the scope fence, honesty rule, and never-push clause. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `L176` with the complete execution contract covering human approval gate, scope fence with reconciliation, honesty rule, path-scoped `aw commit` + never-push, and conditional runner vs standalone lifecycle transition using `--message` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R4-A Correctness / Edge Cases | `agent_workflows/render_stream.py:41,3806-3846,5226-5233`, `agent_workflows/runner_shared.py:24027-24095,28603`, plan `E-02` (`L47-L49`), `E-03` (`L57`), `## Proposed changes` items 1-3 (`L102-L110`) | `E-02` did not pin deterministic `executed`-based `omitted_count`, safe dict-based visible-index comparison (avoiding `ValueError` on missing `visible_requested` IDs), or `Collection` import; `E-03` omitted `refusal_of_item(q_item) is None` parity in `format_slated_artifacts_table`; `E-01` prose omitted `active_queue` on `enforce_spec_edit_ack_gate`'s `by_id` refusal lookup. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02`, `E-03`, and `## Proposed changes` items 1-3 with all five edge-case specifications (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check R1 References / Check P Proofreading / Check R4-E Testing | `.aw/records/backlog/graduated/20261129-filterpreexec-01-59rof-sey41-runner-startup-omit-pre-executed-noise.backlog.md:3`, plan `## Goal` (`L12`), `L83`, `E-05` (`L73-L75`), `## Required tests / validation` (`L125-L132`), `V-05` (`L167`) | `## Goal` cited `59rof-sey41` at `backlog/open/...` ("graduates") when it is already `status: graduated` at `backlog/graduated/...`; `L83` used legacy bullet syntax `- Item-Dependencies:`; and `E-05`/`V-05` omitted `ruff`, `mypy`, and `aw sanitize --agent`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` path/wording, updated `L83` to reference metadata-log `item_dependencies`, and added `ruff`, `mypy`, `aw sanitize --agent`, and the `aw suite` wall-time corroboration note to `E-05`, `## Required tests / validation`, and `V-05` (recommendation strength: very strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 72dem-qic85 --by-human`)
