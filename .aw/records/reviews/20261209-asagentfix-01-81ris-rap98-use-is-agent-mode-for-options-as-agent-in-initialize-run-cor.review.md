---
subject: 81ris-rap98
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/81ris-rap98.jsonl; use `aw show 81ris-rap98`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 81ris-rap98

## Subject-Path

.aw/records/plans/pending/20261209-asagentfix-01-81ris-rap98-use-is-agent-mode-for-options-as-agent-in-initialize-run-cor.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit `0`, `outcome: clean`, `0` findings). All cited files, symbols, parser vectors, downstream readers, test helpers, git provenance, and records (`agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runner_profiles.py`, `agent_workflows/config.py`, `tests/test_fix_it_global_caps.py`, `tests/test_runner_shared.py`, `tests/repo_template.py`, `tests/record_builder.py`, `conftest.py`, `GUIDING_PRINCIPLES.md`, backlog `15suh-cud57`, and executed plan `92tab-hes52`) were verified directly from the repository. Four `LOW` findings (`PR-001` through `PR-004`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` and `aw check meta` passed cleanly with zero findings. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Described graduated backlog item `15suh-cud57` as "open backlog item `15suh-cud57`" inside a 53-word second sentence | Describes `15suh-cud57` as "graduated backlog item `15suh-cud57`" and splits the second sentence into two shorter complete sentences | Check P factual accuracy and Technical Writing Standard Requirement 2 (`PR-001`) |
| `## Deferred / out of scope (with reason)` | Listed `- None.` despite `## Scope check` and `OQ-01` explicitly excluding `kiro.py::_extract_kiro_agent_and_sanitize_args` and downstream persisted-state readers `report_red_ci_warning` and `ring_bell_on_first_park` | Explicitly lists both out-of-scope items with their rationales, matching `## Scope check` and `OQ-01` | Check P / R2 internal consistency (`PR-002`) |
| `E-02` scenario `(d)` and `## Proposed changes` item 2 | Direct `initialize_run_core` matrix tested `agent=None, as_agent=True` without testing `as_agent=True` with no `agent` attribute (`agy`/`codex` parser shape shown in flowchart branch `F`) | Adds `argparse.Namespace` with `as_agent=True` and no `agent` attribute (`agy`/`codex` parser shape) to scenario `(d)` and the direct matrix | Check R4 testing coverage and Technical Writing Standard Requirement 12(d) alignment (`PR-003`) |
| `E-02`, `## Findings` row 3, `## Proposed changes` item 2, `## Scope check`, `OQ-01` | Cited `tests/test_fix_it_global_caps.py::test_initialize_run_core_freezes_fix_it_caps` without its class name (`TestFrozenFixItCaps`) and used shorthand/dotted citations (`oc.py::build_parser`, `kiro.py::_extract_kiro_agent_and_sanitize_args`, `tests.repo_template.copy_template_repo`, `tests.record_builder.RecordBuilder`, unqualified `report_red_ci_warning` / `ring_bell_on_first_park`) | Uses canonical repo-relative `path::Symbol` and `path::Class.method` citations (`tests/test_fix_it_global_caps.py::TestFrozenFixItCaps.test_initialize_run_core_freezes_fix_it_caps`, `agent_workflows/runners/oc.py::build_parser`, `agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args`, `tests/repo_template.py::copy_template_repo`, `tests/record_builder.py::RecordBuilder`, `agent_workflows/runner_shared.py::report_red_ci_warning`, `agent_workflows/runner_shared.py::ring_bell_on_first_park`) | Check P Section 11.1 code citation compliance (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/81ris-rap98.jsonl` (`plan_role: child`, `order: 1`, `set: asagentfix`, `from_backlog: 15suh-cud57`, `item_dependencies: none`, `work_kind: bug`, `blocks_release: next`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 1 resolved non-blocking open question).

1. Yes - fixes the value persisted to `state["options"]["as_agent"]` in `state.json` (a durable run-state contract read by downstream runner code) when CLI callers pass `--agent <name>`.
2. No - touches only the `options["as_agent"]` assignment in `agent_workflows/runner_shared.py::_initialize_run_core_once` and a new regression test file; does not touch leak sanitization, commits, worktree isolation, merges to main, or sandbox containment code.
3. No - focused 3-item plan across 3 task groups in 2 files (`agent_workflows/runner_shared.py` and `tests/test_initialize_as_agent_coercion.py`).
4. Yes - `scope_paths` in `.aw/records/meta/81ris-rap98.jsonl` lists `agent_workflows/runner_shared.py` and `tests/test_initialize_as_agent_coercion.py`.
5. Yes - a mistake in `state["options"]["as_agent"]` could invert human vs. machine-output (`aw.agent/v1` JSONL) mode across all four shipped runners (`oc`, `kiro`, `agy`, `codex`).

Tier: `standard`.

### Step R1

- Checked: AST verification of all 18 cited symbols across `agent_workflows/runner_shared.py` (`is_agent_mode` L29453-29459, `enforce_red_ci_gate` L29462, `report_red_ci_warning` L29791-29821, `handle_unexpected_runner_failure` L29843, `ring_bell_on_first_park` L31796-31836, `_initialize_run_core_once` L46655-48255 including `_raw_agent` at L47785 and `"as_agent"` at L47958-47960), `agent_workflows/runners/oc.py` (`resolve_launch_pair` L1843-1908, `initialize_run` L1961-2090, `build_parser` `--agent`/`--as-agent` L4735-4749), `agent_workflows/runners/kiro.py` (`_extract_kiro_agent_and_sanitize_args` L2051-2068, `initialize_run` L2126-2228, `build_parser` L2507-2520), `agent_workflows/runners/agy.py` (`build_parser` L3836-3843), `agent_workflows/runners/codex.py` (`build_parser` L2865-2872), `agent_workflows/runner_profiles.py` (`store_dir`/`store_path`/`load` L1396-1447), `agent_workflows/config.py` (`config_dir` L862-886 honoring `AW_CONFIG_DIR` then `XDG_CONFIG_HOME`), `tests/test_fix_it_global_caps.py` (`TestFrozenFixItCaps.test_initialize_run_core_freezes_fix_it_caps` L38-151), `tests/test_runner_shared.py` (`frozen_options` L2249-2271), `tests/repo_template.py::copy_template_repo`, `tests/record_builder.py::RecordBuilder`, `conftest.py` (`pytest_sessionfinish` core-tier wall-time budget L215-279), backlog `15suh-cud57` (`status: graduated` in `.aw/records/backlog/graduated/` and `.aw/records/meta/15suh-cud57.jsonl`, filed from `92tab-hes52` in commit `57db9c0c7`), and live `oc.build_parser().parse_args(...)` evaluation on all four CLI vectors in `E-02`. Caught `PR-001` (backlog `15suh-cud57` status) and `PR-004` (missing `TestFrozenFixItCaps.` class qualifier and shorthand citations); all other claims and citations verified accurately.

### Step R2

- Checked: `E-01`..`E-03` to `V-01`..`V-03` 1:1 bijection; `scope_paths` (`agent_workflows/runner_shared.py`, `tests/test_initialize_as_agent_coercion.py`) and `item_dependencies` (`none`) in `.aw/records/meta/81ris-rap98.jsonl`; concrete pasted evidence demanded by `V-01`, `V-02`, and `V-03` without hardcoded live-artifact counts, hardcoded test counts, or binding test-function names; runtime-demonstration reachability (all `V-*` items demand diffs, pytest outputs, and static/integrity CLI checks reachable by construction); complete `## Approval and execution gate` execution contract (resolved OQ, declarative scope fence with two-way reconciliation and no stop-on-scope clause, pasted-output honesty rule, path-scoped `aw commit` with never-push, and conditional runner vs. standalone lifecycle transition without manual `git mv`); absence of disguised prose preconditions (`IPD-Q502`). Caught `PR-002` (`## Deferred / out of scope (with reason)` listed `- None.` despite explicit exclusions in `## Scope check` and `OQ-01`).

### Step R3

- Checked: Security and privacy rubric (full form). `is_agent_mode(args)` is a pure boolean predicate over parsed CLI `argparse.Namespace` attributes (`as_agent` and `agent is True`) with no secrets, no trust-boundary bypass, no subprocess/command/file/network invocation, and no sensitive data collection or logging. Correcting `options["as_agent"]` prevents accidental suppression or distortion of human-mode vs. machine-mode diagnostics when operators pass `--agent <name>`. Isolating `XDG_CONFIG_HOME` and `AW_CONFIG_DIR` in `E-02` prevents leaking host user profile config into test runs. No security or privacy defects found.

### Step R4

- Checked: Engineering rubric A (correctness/data integrity: single atomic dictionary expression in `_initialize_run_core_once`, no state-schema migration needed, preserves all other `state["options"]` keys), C (architecture/operability: reuses canonical `runner_shared.is_agent_mode(args)` already used by `enforce_red_ci_gate`, `handle_unexpected_runner_failure`, and all 4 runner modules, eliminating duplicate logic per `GUIDING_PRINCIPLES.md` P6/P8), D (anti-regression/invariants: preserves `as_agent=True` for `--as-agent` and bare `--agent`, fixes unintended truthiness coercion of string `--agent <name>`), E (testing/verification: behavioral-only `state.json` assertions complying with `GUIDING_PRINCIPLES.md` P16, zero source-inspection/code-pinning, exact `ruff`/`mypy`/pytest/bare-pytest/`aw check`/`aw sanitize` commands), F (KISS, principles, UX: smallest correct 1-line fix), right-sizing and conceptual density (3 focused E-items, 1 concern per E-item, easily executable by a modest model in one pass), and `## Spec / documentation sync` (verified via grep across `.aw/records/specs/` and `docs/` that no spec or user doc prescribes the inline boolean expression; `N/A` claim is truthful). Caught `PR-003` (`agy`/`codex` parser shape with `as_agent=True` and absent `agent` attribute from flowchart branch `F` was omitted from `E-02` scenario `(d)` and `## Proposed changes` item 2).

### Step S5

- Checked: Pre-existing open question `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`) is a reversible scope decision grounded in verified code (`agent_workflows/runners/kiro.py::_extract_kiro_agent_and_sanitize_args` L2051-2068 and `initialize_run` L2135) and backlog `15suh-cud57`. No disguised prose preconditions (`IPD-Q502`), no uncarried open/deferred questions, no unfixed findings, and no irreversible autonomous decisions. Zero human decisions are required to complete review.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261206-hostcli-01-15suh-cud57-initialize-as-agent-string-coercion.backlog.md:3`, `.aw/records/meta/15suh-cud57.jsonl:2`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `15suh-cud57` as "open backlog item `15suh-cud57`" inside a 53-word sentence, whereas `15suh-cud57` is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference "graduated backlog item `15suh-cud57`" and split the long second sentence into two complete sentences (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check P / R2 Consistency | Plan `## Deferred / out of scope (with reason)` (`L120`), `## Scope check` (`L124-125`), `OQ-01` (`L146`) | `## Deferred / out of scope (with reason)` stated `- None.`, contradicting `## Scope check` and `OQ-01`, which explicitly exclude removing `kiro.py::_extract_kiro_agent_and_sanitize_args`'s workaround and changing downstream state-dictionary readers `report_red_ci_warning` and `ring_bell_on_first_park`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `- None.` in `## Deferred / out of scope (with reason)` with both explicitly excluded items, their rationales, and typed `- Carrier-Declined:` subfields so the section matches `## Scope check` and `OQ-01` and satisfies `check.ipd-uncarried-obligation` (recommendation strength: strong). |
| PR-003 | LOW | UNDER-SCOPE | Check R4 Testing Coverage & Diagram Alignment | Plan `## Proposed changes` Mermaid flowchart (`L81`), `E-02` (`L27`), `## Proposed changes` item 2 (`L102-105`), `agent_workflows/runners/agy.py:3836`, `agent_workflows/runners/codex.py:2865` | The Mermaid flowchart branch `F` and `## Project conventions discovered (Step 0)` document that `agy` and `codex` set `as_agent=True` with no `agent` attribute, but `E-02` scenario `(d)` and `## Proposed changes` item 2 tested only `agent=None, as_agent=True` and never tested `as_agent=True` with `agent` absent. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `argparse.Namespace` with `as_agent=True` and no `agent` attribute (`agy`/`codex` parser shape) to `E-02` scenario `(d)` and `## Proposed changes` item 2 so behavioral tests cover every flowchart branch (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | Check P Code Citations | `tests/test_fix_it_global_caps.py:38`, `tests/test_fix_it_global_caps.py:70`, plan `E-02` (`L27`), `## Findings` (`L57`), `## Proposed changes` (`L95-108`), `## Scope check` (`L125`), `OQ-01` (`L146`) | `tests/test_fix_it_global_caps.py::test_initialize_run_core_freezes_fix_it_caps` omitted its enclosing class name (`TestFrozenFixItCaps`), and several other code references used shorthand or dotted forms instead of repo-relative `path::Symbol` / `path::Class.method` citations per Check P Section 11.1. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated the class-method citation to `tests/test_fix_it_global_caps.py::TestFrozenFixItCaps.test_initialize_run_core_freezes_fix_it_caps` and normalized the remaining shorthand/dotted code citations to repo-relative `path::Symbol` form (recommendation strength: very strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (1 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 81ris-rap98 --by-human`)
