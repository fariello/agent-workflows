---
subject: 58xud-sub14
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/58xud-sub14.jsonl; use `aw show 58xud-sub14`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 58xud-sub14

## Subject-Path

.aw/records/plans/pending/20261209-runsummary-01-58xud-sub14-distinguish-awaiting-human-worker-questions-from-needs-human.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, specs, and records (`agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_run_summary_table.py`, specs `21bis-mex58`, `40guz-bip54`, and `76hik-sih74`, backlog `22sef-xux91`, and executed plan `80pih-beh89`) were verified directly from repository files and narrow read-only checks. Four findings (`PR-001` through `PR-004`: 1 `MEDIUM`, 3 `LOW`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Referred to backlog item `22sef-xux91` as "open backlog item `22sef-xux91`" | Describes it as "graduated backlog item `22sef-xux91`" | Check P factual accuracy (`PR-003`) |
| `E-01`, `E-02`, `E-03`, `OQ-03` | Packed multiple actions and expected outcomes into long multi-clause sentences; cited `driver.run_queue` for both `oc` and `agy` tests and omitted fixture `run_id`; used shortened `runner_shared.py::run_queue_core` in `OQ-03` | Split `E-01`, `E-02` expected outcome, and `E-03` into concise complete sentences while preserving all obligations; named `driver.run_queue` (`test_oc_runipd.py`) and `agy_runipd.run_queue` (`test_agy_runipd_cli.py`) with `run-test`; qualified `agent_workflows/runner_shared.py::run_queue_core` | Check R1 symbol accuracy (`PR-002`) and Check P Requirement 2 clarity / Section 11.1 consistency (`PR-004`) |
| `## Proposed changes` item 1, point 4 (`_format_remedy`) and `E-03` | Specified substituting `<host>` / `<run-id>` when `host` / `run_id` is a "non-empty string", which would substitute `""` on whitespace-only inputs | Specifies substituting only when `isinstance(..., str) and ....strip()`, preserving placeholders on whitespace-only inputs, and adds whitespace-only coverage in `E-03` | Check R4 edge-case guard (`PR-001`) |
| `## Proposed changes` item 3, point 3 | Referenced `driver.run_queue` for both test files and placeholder `<run-id>` in assertions | References `self._run_and_capture` (`driver.run_queue` in `tests/test_oc_runipd.py`, `agy_runipd.run_queue` in `tests/test_agy_runipd_cli.py`) with concrete fixture `run_id="run-test"` | Check R1 symbol/fixture accuracy (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/58xud-sub14.jsonl` (`plan_role: child`, `order: 1`, `set: runsummary`, `from_backlog: 22sef-xux91`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 7 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 3 resolved non-blocking open questions).

1. Yes - introduces a new disposition code `DISPOSITION_AWAITING_HUMAN = "awaiting_human"`, extends `summarize_dispositions` and `render_disposition_summary` with optional keyword-only `host`/`run_id` parameters, updates end-of-run disposition summary verdict/total output across all four runner hosts, and adds an `attempts` guard to `render_stream.queue_performed_no_work`.
2. No - touches `agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, and four test files; does not touch private data sanitization, commits, worktree isolation, merges to main, or sandbox code.
3. No - focused 4-item bugfix plan across 4 task groups in 3 production modules and 4 test files.
4. Yes - `scope_paths` in `.aw/records/meta/58xud-sub14.jsonl` lists `agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/render_stream.py`, `tests/test_run_selection_policy.py`, `tests/test_zero_dispatch_outcome.py`, `tests/test_oc_runipd.py`, and `tests/test_agy_runipd_cli.py`.
5. Yes - a mistake in `derive_item_disposition`, `SKIP_REASONS` closure, `render_disposition_summary`, or `queue_performed_no_work` would break spec `76hik-sih74` closed-vocabulary contracts, zero-dispatch outcome handling, or runner exit summaries across all four hosts.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/run_selection_policy.py` imports (`L34-51`, confirming `Optional` imported and two-import module purity), `DISPOSITION_ACTED_ON` / `DISPOSITION_MALFORMED_ENTRY` (`L1810-1823`), `derive_item_disposition` (`L1871-2009`), `render_queue_dispositions` (`L2011-2082`), `DISPOSITION_REMEDIES` (`L2143-2170`, confirming no existing remedy contains `<host>` or `<run-id>`), `DISPOSITIONS_NEEDING_NO_REMEDY` (`L2176-2185`), `remedy_for_disposition` (`L2197-2222`), `SUMMARY_*` templates (`L2227-2253`), `summarize_dispositions` (`L2256-2304`), `render_disposition_summary` (`L2306-2388`); `agent_workflows/runner_shared.py` (`AWAITING_HUMAN_STATUS` write sites in `_initialize_run_core_once` `L47687`, `execute_item_core` `L56415` and `L58184`; `drain_parked_questions` `L32608-32750` returning `"exit"` cleanly when non-interactive/empty; `run_queue_core` `L62605-62700` and `L63005-63023` confirming `binding.host_key` and `state.get("run_id")` are already in scope); all four host bindings (`agent_workflows/runners/oc.py:4066`, `agy.py:3448`, `codex.py:2375`, `kiro.py:1969`, plus `oc.py:64` and `agy.py:60` re-exporting `render_disposition_summary` verbatim); `agent_workflows/render_stream.py` (`RUN_OUTCOME_CLASS_BY_STATUS` `L4164-4198`, `outcome_class_of_item` `L4235-4275`, `queue_performed_no_work` `L4331-4365`, `render_run_summary_table` `L5440-5525`); `tests/test_run_selection_policy.py` (`test_the_skip_reason_set_is_closed_and_uses_the_spec_names` `L1556-1578`, malformed entry `L2088-2098`, post-dispatch refusal `L2259-2304`), `tests/test_zero_dispatch_outcome.py` (`L555-585`), `tests/test_oc_runipd.py` (`_make_run_dir` `L53-77`, `EndOfRunDispositionSummaryTests` `L7524-7564`), `tests/test_agy_runipd_cli.py` (`AgyPerArtifactDispositionLineTests` `L2838-2883`, `AgyEndOfRunDispositionSummaryTests` `L2913-2964`), and repo-wide grep confirming zero test monkeypatches of `render_disposition_summary`; specs `21bis-mex58` (`R3.1` `L250-258`), `40guz-bip54` (`L134`), `76hik-sih74`; backlog `22sef-xux91` (`status: graduated`); executed plan `80pih-beh89` (`L370`, `L411-412`). Found and fixed `PR-002`, `PR-003`, and `PR-004`.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`), `scope_paths` exact match with `.aw/records/meta/58xud-sub14.jsonl`, `item_dependencies: none`, concrete non-tautological evidence in `V-01..V-04`, no hardcoded mutable record counts or collected test counts, complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence with finalize reconciliation, pasted-output honesty rule, `aw commit` discipline and never-push, conditional runner/standalone lifecycle transition without manual `git mv`), Technical Writing Standard Requirement 12 Mermaid flowchart alignment with `derive_item_disposition` and `render_disposition_summary`, and absence of disguised prose preconditions (`IPD-Q502`).

### Step R3

- Checked: Pure string formatting and disposition classification over already-validated queue entries; `agent_workflows/run_selection_policy.py` preserves its two-import purity with zero filesystem writes, subprocesses, or network calls; `_format_remedy` performs bounded literal placeholder replacement (`<host>`, `<run-id>`) with no `str.format` injection risk on untrusted strings; `aw sanitize --agent` included in `E-04`/`V-04`. Zero security or privacy findings.

### Step R4

- Checked: Engineering rubric A (`derive_item_disposition` checks `Refusal` first, then `status == "awaiting-human"`, then `needs_input`, preserving refusal precedence and unapproved `reviewed` classification; `DISPOSITION_AWAITING_HUMAN` stays outside `SKIP_REASONS` and `SKIP_REASON_LABELS` so `skip_reason_text` remains fail-closed; `dispatched_awaiting`, `dispatched_refused`, `acted`, and `not_dispatched` form a disjoint partition summing to `matched`; fixed whitespace-only `host`/`run_id` guard in `_format_remedy` via `PR-001`; `queue_performed_no_work` `attempts` guard preserves all zero-dispatch cases including non-mapping entries and preflight parks), C (reuses `derive_item_disposition` as single source of truth across `render_queue_dispositions`, `summarize_dispositions`, `render_disposition_summary`, and `queue_performed_no_work`, and reuses `runner_shared.run_queue_core`'s single exit site across all four hosts with zero new dependencies), D (byte-identical verdict and `total:` output when `dispatched_awaiting == 0`; preserves closed 6-code `SKIP_REASONS` contract and `reviewed` + `needs_input=True` -> `SKIP_NEEDS_HUMAN_APPROVAL`), E (covers single dispatched, preflight-parked, `awaiting-human` without `needs_input`, `Refusal` precedence, closed-vocabulary invariants, whitespace/concrete/default host+run substitution, mixed queues, `queue_performed_no_work`, and `oc`/`agy` `run_queue` end-of-run stdout with zero source-inspection pins per `GUIDING_PRINCIPLES.md` P16), F (KISS, copy-ready `aw runs answer` + `aw <host> run resume` remedies), right-sizing (4 focused E-items across 7 cohesive files, no split needed), and `## Spec / documentation sync` (spec `76hik-sih74`'s closed 6-code skip set is preserved and spec `21bis-mex58` R3.1 already specifies `awaiting-human` with `aw runs answer` and `aw <host> run resume`).

### Step S5

- Checked: Pre-existing open questions `OQ-01`, `OQ-02`, and `OQ-03` are all `Blocking: no`, `Status: resolved`, `Owner: plan author`, state recommendation strength (`very strong`), and are grounded in verified repository code, tests, and specs. All four review findings (`PR-001` through `PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Check R4 Edge-Case Guard | `agent_workflows/run_selection_policy.py:2143-2170,2256-2330`, plan `## Proposed changes` item 1, point 4 (`L104`) | `_format_remedy` specified substituting `<host>` with `host.strip()` when `host` is a "non-empty string" (and similarly for `run_id`), which would substitute an empty string `""` when passed a whitespace-only string (`"   "`), producing malformed remedies such as `` `aw  run resume ` ``. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Proposed changes` item 1, point 4 to require `isinstance(host, str) and host.strip()` and `isinstance(run_id, str) and run_id.strip()` (preserving placeholders on whitespace-only inputs) and added whitespace-only fallback coverage to `E-03` clause (c) (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check R1 Symbol & Fixture Accuracy | `tests/test_oc_runipd.py:62,7524-7542` (`_make_run_dir`, `EndOfRunDispositionSummaryTests`), `tests/test_agy_runipd_cli.py:2847-2876,2913-2941` (`AgyPerArtifactDispositionLineTests._run_and_capture`, `AgyEndOfRunDispositionSummaryTests`), plan `E-03` (`L34`) and `## Proposed changes` item 3, point 3 (`L182`) | `E-03` and `## Proposed changes` item 3, point 3 instructed running `driver.run_queue` in both `test_oc_runipd.py` and `test_agy_runipd_cli.py`, whereas `tests/test_agy_runipd_cli.py` imports the driver as `agy_runipd` (`agy_runipd.run_queue` via `self._run_and_capture(repo, queue)`), and both fixtures set `run_id="run-test"` rather than placeholder `<run-id>`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` and `## Proposed changes` item 3, point 3 to reference `self._run_and_capture` (`driver.run_queue` in `tests/test_oc_runipd.py`, `agy_runipd.run_queue` in `tests/test_agy_runipd_cli.py`) and concrete fixture `run_id="run-test"` (`aw runs answer run-test`, `aw oc run resume run-test`, `aw agy run resume run-test`) (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P Factual Accuracy | `.aw/records/backlog/graduated/20261208-runsummary-01-22sef-xux91-distinguish-awaiting-human-in-run-summary.backlog.md:3`, `.aw/records/meta/22sef-xux91.jsonl`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `22sef-xux91` as "open backlog item `22sef-xux91`", whereas `22sef-xux91` is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "graduated backlog item `22sef-xux91`" (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check P Technical Writing Clarity & Citation Consistency | Plan `E-01..E-03` (`L20-34`), `OQ-03` (`L225`) | `E-01` (description and expected outcome), `E-02` expected outcome, and `E-03` packed multiple actions and expectations into long multi-clause sentences (Technical Writing Standard Requirement 2), and `OQ-03` used shortened `runner_shared.py::run_queue_core` instead of repo-relative `agent_workflows/runner_shared.py::run_queue_core`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `E-01`, `E-02` expected outcome, and `E-03` into concise complete sentences preserving all obligations and structural markers unchanged, and qualified `agent_workflows/runner_shared.py::run_queue_core` in `OQ-03` (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (3 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 58xud-sub14 --by-human`)
