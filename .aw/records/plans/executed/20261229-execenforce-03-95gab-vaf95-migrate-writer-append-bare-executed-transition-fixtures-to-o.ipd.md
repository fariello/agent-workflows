---
id: 95gab-vaf95
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/95gab-vaf95.jsonl; use `aw show 95gab-vaf95`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate writer-append bare executed transition fixtures to op: finalize (batch 2)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 2 of six writer-append test modules (`tests/test_federation_runners.py`, `tests/test_gradcover_end_to_end.py`, `tests/test_ipd_log_format.py`, `tests/test_lane_rule_break_detection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_oc_runipd.py`) from bare non-orchestrator `transition -> executed` `artifact_meta.append` calls to valid `op: finalize` appends for backlog item `43qug-wox10`. This migration lets Order 07 child `87mof-biw64` enable strict execution-record specification `34yef-mak44 R-01` / `34yef-mak44 AC-01` enforcement without breaking these tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate six writer-append test modules to op: finalize

- [x] E-01 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_federation_runners.py` and `tests/test_gradcover_end_to_end.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_federation_runners.py::_move_plan_to_executed` and `tests/test_gradcover_end_to_end.py::TestGradcoverEndToEnd.test_e01_e06_e07_success_path_graduate_review_orchestrate` (the RUN C setup loop over `chd001` and `chd002`) pair their `transition` to `executed` event with a schema-valid `op: finalize` event (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) in the same `append` call, preserving all existing test assertions.
  - Execution state: performed

- [x] E-02 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_ipd_log_format.py` and `tests/test_lane_rule_break_detection.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_ipd_log_format.py::test_lint_file_log_format_pre_transition_and_post_transition` and `tests/test_lane_rule_break_detection.py::LaneRuleBreakDetectionTests.test_hook_bypass_rename_inside_executed_passes_under_real_gate` pair their `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call, preserving all existing linter and hook-bypass test assertions.
  - Execution state: performed

- [x] E-03 Migrate bare `transition -> executed` `artifact_meta.append` calls in `tests/test_multi_from_backlog_cli_and_runner.py` and `tests/test_oc_runipd.py` to include a valid `op: finalize` event in the same `append` group (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_multi_from_backlog_cli_and_runner.py::TestMultiFromBacklogRunnerClose.test_partial_then_complete_multi_id_close_without_double_close` and `tests/test_oc_runipd.py::TestDeferredReattemptBacklogCloseCoordinatorWorktree._mark_sibling_executed` pair their `transition` to `executed` event with a schema-valid `op: finalize` event in the same `append` call, preserving all existing runner and multi-backlog test assertions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::OP_PAYLOAD_SCHEMAS` and `agent_workflows/artifact_meta.py::_validate_finalize_event` (shipped in `42buh-dik66`) already accept the minimal valid `op: finalize` payload `{"op": "finalize", "changed_paths": [], "scope_result": "within", "out_of_scope_paths": [], "widened_paths": [], "items": [], "turns": []}` whenever paired with `{"op": "transition", "from": "<non-terminal>", "to": "executed", ...}` in the same `append` call on an `ipd` artifact.
- In `tests/test_gradcover_end_to_end.py::TestGradcoverEndToEnd.test_e01_e06_e07_success_path_graduate_review_orchestrate` (RUN C setup loop for `chd001` and `chd002`), two transitions (`reviewed -> approved` and `approved -> executed`) occur inside one `append` list; adding `op: finalize` in that same list satisfies `agent_workflows/artifact_meta.py::_validate_finalize_append_group` because `from` on the `executed` transition is `"approved"` (non-terminal) and the prior status (`"reviewed"`) is non-terminal.

## Findings

- Each of the six test modules in this batch has exactly one bare `transition -> executed` `artifact_meta.append` call on child-plan fixtures to establish an executed plan on disk. Pairing each `transition -> executed` with a minimal valid `op: finalize` event in the same `append` call satisfies `34yef-mak44 R-01` while keeping every existing assertion intact.

## Proposed changes (ordered, validatable)

### Ordered changes

1. **`tests/test_federation_runners.py` and `tests/test_gradcover_end_to_end.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `_move_plan_to_executed` and `TestGradcoverEndToEnd.test_e01_e06_e07_success_path_graduate_review_orchestrate` (RUN C child-plan setup for `chd001` and `chd002`).
2. **`tests/test_ipd_log_format.py` and `tests/test_lane_rule_break_detection.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `test_lint_file_log_format_pre_transition_and_post_transition` and `test_hook_bypass_rename_inside_executed_passes_under_real_gate`.
3. **`tests/test_multi_from_backlog_cli_and_runner.py` and `tests/test_oc_runipd.py`:** Add minimal valid `op: finalize` to the `transition -> executed` `artifact_meta.append` event lists in `test_partial_then_complete_multi_id_close_without_double_close` and `_mark_sibling_executed`.

## Deferred / out of scope (with reason)

- Remaining 23 bare `transition -> executed` test files: owned by parallel siblings `52kot-tuz32` (Order 02), `73niz-jaf40` (Order 04), `39beb-jaq80` (Order 05), and `45yow-cim13` (Order 06).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 6 declared test modules are touched.
- Under-scope: none. Every bare `transition -> executed` `artifact_meta.append` call in these 6 modules is covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_federation_runners.py tests/test_gradcover_end_to_end.py tests/test_ipd_log_format.py tests/test_lane_rule_break_detection.py tests/test_multi_from_backlog_cli_and_runner.py tests/test_oc_runipd.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `AC-01`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_federation_runners.py tests/test_gradcover_end_to_end.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_federation_runners.py tests/test_gradcover_end_to_end.py
    Using --randomly-seed=2710495435
    collected 18 items
    tests/test_gradcover_end_to_end.py .....                                 [ 27%]
    tests/test_federation_runners.py .............                           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 18 passed in 23.42s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_ipd_log_format.py tests/test_lane_rule_break_detection.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_ipd_log_format.py tests/test_lane_rule_break_detection.py
    Using --randomly-seed=20420912
    collected 22 items
    tests/test_lane_rule_break_detection.py ..........                       [ 45%]
    tests/test_ipd_log_format.py ............                                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 22 passed in 15.18s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_multi_from_backlog_cli_and_runner.py tests/test_oc_runipd.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_multi_from_backlog_cli_and_runner.py tests/test_oc_runipd.py
    Using --randomly-seed=2524957485
    collected 194 items
    tests/test_oc_runipd.py ....                                             [  2%]
    tests/test_multi_from_backlog_cli_and_runner.py ..............           [  9%]
    tests/test_oc_runipd.py ................................................ [ 34%]
    ........................................................................ [ 71%]
    ........................................................                 [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 194 passed in 47.88s =============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 27.56s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 95gab-vaf95 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `tests/test_federation_runners.py`, `tests/test_gradcover_end_to_end.py`, `tests/test_ipd_log_format.py`, `tests/test_lane_rule_break_detection.py`, `tests/test_multi_from_backlog_cli_and_runner.py`, and `tests/test_oc_runipd.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 95gab-vaf95 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 95gab-vaf95 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
