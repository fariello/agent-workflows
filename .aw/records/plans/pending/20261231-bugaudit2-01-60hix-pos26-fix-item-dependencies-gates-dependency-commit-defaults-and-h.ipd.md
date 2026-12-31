---
id: 60hix-pos26
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/60hix-pos26.jsonl; use `aw show 60hix-pos26`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Item-Dependencies gates, dependency commit defaults, and host plan alias

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the verified bugs in `Item-Dependencies` transition gating, dependency-command validation and commit defaults, companion metadata-log path lookup, and `aw <host> plan` flag forwarding (`BUG-01`, `BUG-03`, `BUG-04`, `BUG-05`, `BUG-06`, `BUG-07`, `BUG-08` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    CLI["aw ipd set / aw ipd dependencies set|remove / aw <host> plan"] --> Val["validate_transition_allowed"]
    Val --> Eval["check_engine.evaluate_ipd_dependencies (effective severity + f.detail)"]
    Val --> Read["read_item_dependencies_value (with dependency_declaration fallback)"]
    CLI --> DepSet["run_dependencies_set_command (cycle/self-dep/retired + no forced yes=True)"]
    CLI --> LogP["_log_path_for_record (uses _meta_context_for_record_path)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dependency gate evaluation and reader alignment

- [ ] E-01 Fix `BUG-01` and `BUG-03` in `agent_workflows/status_set.py::validate_transition_allowed` and `agent_workflows/check_engine.py::_evaluate_ipd_dependencies_impl`: filter dependency errors with `f.severity not in ("warning", "info")` (and enrich bare `Drift` constructors in `check_engine.py::_evaluate_ipd_dependencies_impl` or resolve via `rule_spec`), format `f.detail` instead of nonexistent `f.message`, remove the `if _eff_deps is not None:` guard so missing post-cutover `Item-Dependencies` is evaluated, and route `--dependencies` overrides through `check_engine.evaluate_ipd_dependencies(..., phase="review-readiness", plans=..., overlay_states=...)` so self-dependencies, cycles, retired targets, findings-blocked targets, and unavailable-peer severity match the non-override path.
  - Depends on: none
  - Expected outcome: Unenriched dependency errors block transitions cleanly without `AttributeError`, enriched errors print `f.detail`, `--dependencies` overrides cannot bypass self-dep/cycle/retired checks, and missing post-cutover statements fail with `check.ipd-missing-dependency-statement`.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix `BUG-06` in `agent_workflows/status_set.py::read_item_dependencies_value` and `agent_workflows/orchestrator_readiness.py::review_readiness`: fall back to `fields.get("dependency_declaration")` (matching `ipd_lint._format_state_meta_value`) when `item_dependencies` is empty or `None`.
  - Depends on: E-01
  - Expected outcome: A `State` carrying `{"item_dependencies": [], "dependency_declaration": "unresolved"}` returns `"unresolved"` from `read_item_dependencies_value` and triggers `check.ipd-dependency-unresolved` in `orchestrator_readiness.review_readiness`.
  - Action receipt:
  - Execution state: pending

### Task group 2: Dependency mutation verbs and companion log resolution

- [ ] E-03 Fix `BUG-04`, `BUG-05`, and `BUG-07` in `agent_workflows/status_set.py`: in `run_dependencies_set_command`, reject self-dependencies, cross-plan cycles (via proposed overlay), retired targets, and setting `unresolved` on plans already at `to-review`, `reviewed`, `approved`, or `auto-approved` before writing anything; in both `run_dependencies_set_command` and `run_dependencies_remove_command`, remove forced `commit_args.yes = True` so `_offer_self_commit` commits non-interactively only with explicit `--commit` or `--yes`; and in `_log_path_for_record`, resolve context via `_meta_context_for_record_path(repo_root, rec.path)`.
  - Depends on: E-01
  - Expected outcome: Cyclic/self-dep/retired writes fail with exit 2 and no mutation; `aw ipd dependencies set|remove --no-interactive` without `--commit`/`--yes` leaves `HEAD` unchanged; staged companion lane lookups return the staged `meta/<id>.jsonl`.
  - Action receipt:
  - Execution state: pending

### Task group 3: Host plan alias flag safety

- [ ] E-04 Fix `BUG-08` in `agent_workflows/cli.py::expand_host_plan_argv`: refuse conflicting explicit `--action` / `--action=...` flags with exit 2 instead of silently appending `--action plan`, and stop treating option values (such as `--message -h`) or tokens after `--` as help flags.
  - Depends on: none
  - Expected outcome: `aw oc plan <id> --action execute` exits 2 naming the conflicting `--action`, and `aw oc plan <id> --message -h` keeps `--action plan`.
  - Action receipt:
  - Execution state: pending

### Task group 4: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_ipd_dep_unresolved_gates.py` (covering `BUG-01`, `BUG-03`, `BUG-04`, `BUG-05`, `BUG-06`, `BUG-07`) and `tests/test_codex_cli_surface.py` (covering `BUG-08`), updating any existing tests that relied on forced auto-commit without `--commit`/`--yes` if needed.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Targeted pytest suites and `python3 -m mypy` on all touched Python files pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `artifact_core.Drift` defines `.detail` (not `.message`), and empty `Drift.severity == ""` counts as failing in `artifact_core.drift_exit_code`.
- `aw ipd dependencies set` documents in `agent_workflows/cli.py::_build_parser_impl` that malformed, dangling, ambiguous, or cyclic edges are refused before writing.
- Run tests bare with `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`). Test observable behavior only.
- Cite code by symbol (`module.function`) with line numbers only appended to a symbol/quoted string (`IPD-C801`).

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-01 | Blocker | Low (functionality) | QA, operator | `status_set.py::validate_transition_allowed` (lines 2001-2005); `check_engine.py::_evaluate_ipd_dependencies_impl` | Filters `f.severity == "error"` dropping 8 unenriched `Drift` errors; reads nonexistent `f.message` causing `AttributeError` on enriched errors. |
| BUG-03 | High | Medium (functionality) | QA, data integrity | `status_set.py::validate_transition_allowed` (lines 1927-1990) | `--dependencies` override skips self-dep/cycle/retired/findings-blocked checks, refuses unavailable peers as hard errors, and `if _eff_deps is not None:` skips missing post-cutover statements. |
| BUG-04 | High | Low-Medium (functionality) | QA, operator | `status_set.py::run_dependencies_set_command` (lines 7388-7520) | Persists self-dependencies, cycles, retired targets, and allows `unresolved` on already-reviewed/approved plans. |
| BUG-05 | Medium | Low (usability) | Operator, safety | `status_set.py::run_dependencies_set_command` (7583-7592); `run_dependencies_remove_command` (7835-7848) | Forces `commit_args.yes = True`, auto-committing without `--commit` or `--yes`. |
| BUG-06 | Medium | Low (functionality) | QA, maintainer | `orchestrator_readiness.py::review_readiness` (918-925); `status_set.py::read_item_dependencies_value` (7637-7655) | Misses `dependency_declaration: "unresolved"` when `item_dependencies` is empty/`None`. |
| BUG-07 | Medium | Low (functionality) | Companion operator | `status_set.py::_log_path_for_record` (949-957) | Ignores staged companion lane records root. |
| BUG-08 | Medium | Low (functionality) | Operator, CLI | `cli.py::expand_host_plan_argv` (32238-32249) | Appends `--action plan` over explicit conflicting `--action` and treats `--message -h` as help. |

## Proposed changes (ordered, validatable)

1. Unify `validate_transition_allowed` dependency checking across default, override, and missing-field paths using effective severity and `f.detail` (E-01, Low-Medium risk).
2. Share `dependency_declaration` fallback logic between `read_item_dependencies_value` and `orchestrator_readiness.review_readiness` (E-02, Low risk).
3. Enforce cycle/self-dep/retired/`unresolved` guards in `run_dependencies_set_command`, stop forcing `yes=True`, and fix `_log_path_for_record` staged context lookup (E-03, Low-Medium risk).
4. Harden `cli.expand_host_plan_argv` against conflicting `--action` and option-value `-h`/`--help` (E-04, Low risk).
5. Add behavioral regression tests for BUG-01 and BUG-03 through BUG-08 (E-05, Low risk).

## Deferred / out of scope (with reason)

- None inside this slice. Note: `ipd_lifecycle.begin`'s matching empty-severity bug (`BUG-02`) is assigned to Order 02 (`99caw-gin82`) to keep `ipd_lifecycle.py` in a single lane.

## Scope check

- Over-scope: none.
- Under-scope: check whether `expand_host_review_argv` shares the same `-h` value parsing bug as `expand_host_plan_argv` and note if unchanged.

## Required tests / validation

- `python3 -m pytest tests/test_ipd_dep_unresolved_gates.py tests/test_codex_cli_surface.py tests/test_ipd_dependency_check.py tests/test_orchestrator_readiness.py tests/test_federation_dependencies.py tests/test_completion.py`
- `python3 -m mypy agent_workflows/status_set.py agent_workflows/check_engine.py agent_workflows/orchestrator_readiness.py agent_workflows/cli.py`

## Spec / documentation sync

- N/A with reason: aligns runtime behavior with the existing `aw ipd dependencies set`, `Drift.severity`, and `aw <host> plan` contracts documented in `cli.py` and `artifact_core.py`.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual pytest output proving `aw ipd set to-review` refuses dangling, cyclic, self-dep, retired-target (no `AttributeError`), and missing post-cutover `Item-Dependencies` plans, and rejects `--dependencies executed:<self>` and cyclic `--dependencies`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual pytest output proving `read_item_dependencies_value` returns `"unresolved"` and `orchestrator_readiness.review_readiness` emits `check.ipd-dependency-unresolved` when `item_dependencies=[]` and `dependency_declaration="unresolved"`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual pytest output proving `run_dependencies_set_command` refuses self-dep/cycle/retired/non-draft-`unresolved` writes with exit 2 and no mutation, `--no-interactive` without `--commit`/`--yes` does not advance `HEAD`, and `_log_path_for_record` returns the staged companion log path.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual pytest output proving `aw oc plan <id> --action execute` exits 2 naming the conflict and `aw oc plan <id> --message -h` preserves `--action plan`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual output of the full targeted pytest command and `python3 -m mypy` showing 0 errors across all modified files.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. This workflow does not execute the plan; explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/status_set.py`, `agent_workflows/check_engine.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/cli.py`, `tests/test_ipd_dep_unresolved_gates.py`, and `tests/test_codex_cli_surface.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check in `Observed evidence`.
4. **Path-scoped commits:** Commit only via `aw commit 60hix-pos26 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 60hix-pos26 --actor <agent/model> --message "<summary>" --apply`.
