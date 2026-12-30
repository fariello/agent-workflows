---
id: 45yow-cim13
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/45yow-cim13.jsonl; use `aw show 45yow-cim13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate raw-JSONL bare non-orchestrator executed replay fixtures to op: finalize (batch 2)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 2 of five raw JSON Lines (JSONL) and `RecordBuilder` replay test modules (`tests/test_log_rename_events.py`, `tests/test_meta_repair_cli.py`, `tests/test_readers_ipd_lint.py`, `tests/test_review_split.py`, and `tests/test_show_history_renamed_citations.py`) from bare non-orchestrator `transition -> executed` fixtures to valid same-`append` `op: finalize` fixtures under execution-record specification `34yef-mak44` (`34yef-mak44 R-01`, `34yef-mak44 AC-01`) and backlog item `43qug-wox10` (splitting `34yef-mak44 R-01` enforcement). Updating these five test modules enables downstream Order 07 child `87mof-biw64` to turn on strict writer and replay refusal without breaking tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate five replay and builder test modules to op: finalize

- [x] E-01 Migrate bare `transition -> executed` raw-JSONL fixtures in `tests/test_log_rename_events.py` and `tests/test_meta_repair_cli.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_log_rename_events.py::_executed_plan_log`, pass a minimal valid `op: finalize` dict (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) as the second positional argument to the existing variadic `add(...)` call alongside `transition -> executed`, so both share `append: 5`, `_AT`, and `actor: {"tool": "aw test"}` with `seq: 5` and `seq: 6`. In `tests/test_meta_repair_cli.py::test_move_repair_completes_pending_move_without_new_event`, append a `seq: 3, append: 2` `op: finalize` event sharing `at: "2026-11-09T12:10:00Z"` and `actor: {"tool": "test"}` with `seq: 2`. All rename and repair assertions pass unchanged.
  - Execution state: performed

- [x] E-02 Migrate bare `transition -> executed` fixtures in `tests/test_readers_ipd_lint.py` and `tests/test_review_split.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_readers_ipd_lint.py`, `test_ipd_s405_conforming` and `test_ipd_m105_conforming` add a minimal valid `op: finalize` dict (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) to `history_events` immediately after `transition -> executed`, which `tests/record_builder.py::RecordBuilder` writes in one `artifact_meta.append` call. In `tests/test_review_split.py::ReviewSplitTransactionTests.test_apply_split_graph_transfer_dependencies_and_carrier_closability`, the `artifact_meta.append` event list (covering both `norc01` and `nchl01`) appends the same minimal valid `op: finalize` dict immediately after `approved -> executed`. All linter and split-carrier assertions pass unchanged.
  - Execution state: performed

- [x] E-03 Migrate the raw-JSONL bare `transition -> executed` fixture in `tests/test_show_history_renamed_citations.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_show_history_renamed_citations.py::_write_moved_plan` emits a `seq: 3` `op: finalize` event via `_ev(3, "finalize", append=2, at="2026-11-09T12:00:02Z", changed_paths=[], scope_result="within", out_of_scope_paths=[], widened_paths=[], items=[], turns=[])` sharing `append: 2`, `at: "2026-11-09T12:00:02Z"`, and `actor: {"tool": "aw migrate metadata"}` with `seq: 2`, preserving all renamed-citation history assertions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/record_builder.py::RecordBuilder.plan(..., history=...)` forwards all `followup_events` into a single `artifact_meta.append(...)` call, which stamps every event in the batch with the same `append`, `at`, and `actor`. Placing a minimal valid `op: finalize` dict immediately after `{"op": "transition", "from": "approved", "to": "executed", ...}` inside `history_events` guarantees both share one `append` group.
- `agent_workflows/artifact_meta.py::OP_PAYLOAD_SCHEMAS` requires six payload keys on every `op: finalize` event: `changed_paths` (`list`), `scope_result` (`"within"`, `"widened"`, or `"exceeded"`), `out_of_scope_paths` (`list`), `widened_paths` (`list`), `items` (`list`), and `turns` (`list`). Envelope keys (`by_human`, `overrides`, `message`) are permitted by `agent_workflows/artifact_meta.py::validate_event`.
- `agent_workflows/artifact_meta.py::replay` requires events sharing an `append` group to carry consecutive `seq` values and identical `at` and `actor` fields.

## Findings

- In `tests/test_log_rename_events.py::_executed_plan_log`, the nested `add(*payloads)` helper already accepts multiple positional event dicts and assigns `seq = first + i`, shared `append = first`, identical `at = _AT`, and identical `actor = {"tool": "aw test"}`; passing the `op: finalize` dict as a second argument to the final `add(...)` call needs no helper changes.
- In `tests/test_review_split.py::ReviewSplitTransactionTests.test_apply_split_graph_transfer_dependencies_and_carrier_closability`, the `artifact_meta.append` loop runs on both `norc01` (orchestrator) and `nchl01` (child) with `by_human=True` and `message="executed for carrier check"`, both of which are accepted envelope keys on `op: finalize` and satisfy `34yef-mak44 OQ-29` and `34yef-mak44 R-01`.
- In `tests/test_show_history_renamed_citations.py::_write_moved_plan`, `_ev(seq, op, **extra)` defaults both `append` to `seq` and `at` to `f"2026-11-09T12:00:{seq:02d}Z"`; passing both `append=2` and `at="2026-11-09T12:00:02Z"` on the `seq=3` `op: finalize` event avoids `append-mismatch` in `replay()`.

## Proposed changes (ordered, validatable)

### Replay and builder fixture migration decision flow (batch 2)

```mermaid
flowchart TD
    S["Inspect bare transition to executed in test file"] --> M{"How does the fixture write the event?"}
    M -->|"Raw JSONL list (test_log_rename_events, test_meta_repair_cli, test_show_history_renamed_citations)"| Raw["Emit op: finalize with seq+1, SAME append, SAME at, and SAME actor"]
    M -->|"RecordBuilder history_events or artifact_meta.append (test_readers_ipd_lint, test_review_split)"| App["Include minimal valid op: finalize in the SAME event list"]
    Raw --> Run["Run targeted pytest on all 5 migrated test modules and bare python3 -m pytest"]
    App --> Run
```

### Ordered changes

1. **`tests/test_log_rename_events.py` and `tests/test_meta_repair_cli.py`:** Pass a minimal valid `op: finalize` dict as the second argument to the final `add(...)` call in `_executed_plan_log` (`seq: 6, append: 5`), and append a `seq: 3, append: 2` `op: finalize` event (matching `at` and `actor` of `seq: 2`) in `test_move_repair_completes_pending_move_without_new_event`.
2. **`tests/test_readers_ipd_lint.py` and `tests/test_review_split.py`:** Add minimal valid `op: finalize` alongside `transition -> executed` in `test_ipd_s405_conforming`, `test_ipd_m105_conforming`, and `ReviewSplitTransactionTests.test_apply_split_graph_transfer_dependencies_and_carrier_closability`.
3. **`tests/test_show_history_renamed_citations.py`:** Add `_ev(3, "finalize", append=2, at="2026-11-09T12:00:02Z", ...)` (matching `append`, `at`, and `actor` of `seq: 2`) in `_write_moved_plan`.

## Deferred / out of scope (with reason)

- Remaining 24 bare `transition -> executed` test files: owned by parallel siblings `52kot-tuz32` (Order 02), `95gab-vaf95` (Order 03), `73niz-jaf40` (Order 04), and `39beb-jaq80` (Order 05).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 5 declared test modules are touched.
- Under-scope: none. Every bare non-orchestrator `transition -> executed` fixture in these 5 modules is covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_log_rename_events.py tests/test_meta_repair_cli.py tests/test_readers_ipd_lint.py tests/test_review_split.py tests/test_show_history_renamed_citations.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `AC-01`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on superseded plan `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff -- tests/test_log_rename_events.py tests/test_meta_repair_cli.py` confirming same-`append` `op: finalize` events were added to `_executed_plan_log` and `test_move_repair_completes_pending_move_without_new_event`, and pasted `python3 -m pytest -o addopts="" tests/test_log_rename_events.py tests/test_meta_repair_cli.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_log_rename_events.py tests/test_meta_repair_cli.py
    diff --git a/tests/test_log_rename_events.py b/tests/test_log_rename_events.py
    index 2cbad3236..3f9d56e5d 100644
    --- a/tests/test_log_rename_events.py
    +++ b/tests/test_log_rename_events.py
    @@ -304,7 +304,16 @@ def _executed_plan_log() -> str:
                 "from": "approved",
                 "to": "executed",
                 "path": _PLAN_EXECUTED,
    -        }
    +        },
    +        {
    +            "op": "finalize",
    +            "changed_paths": [],
    +            "scope_result": "within",
    +            "out_of_scope_paths": [],
    +            "widened_paths": [],
    +            "items": [],
    +            "turns": [],
    +        },
         )
         return "".join(meta.encode_event(e) for e in events)

    diff --git a/tests/test_meta_repair_cli.py b/tests/test_meta_repair_cli.py
    index 3c2272c11..9cbbb0e93 100644
    --- a/tests/test_meta_repair_cli.py
    +++ b/tests/test_meta_repair_cli.py
    @@ -213,6 +213,20 @@ def test_move_repair_completes_pending_move_without_new_event(tmp_path: Path) ->
                     "to": "executed",
                     "path": new_rel,
                 },
    +            {
    +                "v": 1,
    +                "seq": 3,
    +                "append": 2,
    +                "at": "2026-11-09T12:10:00Z",
    +                "actor": {"tool": "test"},
    +                "op": "finalize",
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
             ],
         )
         _commit_all(repo)
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_log_rename_events.py tests/test_meta_repair_cli.py
    Using --randomly-seed=4119692798
    collected 12 items
    tests/test_meta_repair_cli.py .......                                    [ 58%]
    tests/test_log_rename_events.py .....                                    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 12 passed in 1.36s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff -- tests/test_readers_ipd_lint.py tests/test_review_split.py` confirming minimal valid `op: finalize` events were added alongside `transition -> executed` in `test_ipd_s405_conforming`, `test_ipd_m105_conforming`, and `ReviewSplitTransactionTests.test_apply_split_graph_transfer_dependencies_and_carrier_closability`, and pasted `python3 -m pytest -o addopts="" tests/test_readers_ipd_lint.py tests/test_review_split.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_readers_ipd_lint.py tests/test_review_split.py
    diff --git a/tests/test_readers_ipd_lint.py b/tests/test_readers_ipd_lint.py
    index e9a5c6452..5bc6c06a1 100644
    --- a/tests/test_readers_ipd_lint.py
    +++ b/tests/test_readers_ipd_lint.py
    @@ -167,6 +167,15 @@ def test_ipd_s405_conforming(tmp_path: Path) -> None:
                     "actor": {"tool": "tester", "model": "model"},
                     "message": "completed sample step.",
                 },
    +            {
    +                "op": "finalize",
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
             ),
             e_checked=True,
             e_state="performed",
    @@ -443,6 +452,15 @@ def test_ipd_m105_conforming(tmp_path: Path) -> None:
                     "actor": {"tool": "tester", "model": "model"},
                     "message": "done.",
                 },
    +            {
    +                "op": "finalize",
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
             ),
         )
         res_file = L.lint_file(plan_path, checkpoint="author")
    diff --git a/tests/test_review_split.py b/tests/test_review_split.py
    index 990431cf9..8395da2ab 100644
    --- a/tests/test_review_split.py
    +++ b/tests/test_review_split.py
    @@ -1134,6 +1134,15 @@ class ReviewSplitTransactionTests(unittest.TestCase):
                                 "to": "executed",
                                 "path": f"plans/executed/{np.name}",
                             },
    +                        {
    +                            "op": "finalize",
    +                            "changed_paths": [],
    +                            "scope_result": "within",
    +                            "out_of_scope_paths": [],
    +                            "widened_paths": [],
    +                            "items": [],
    +                            "turns": [],
    +                        },
                         ],
                         project_context=ctx,
                         actor={"tool": "test"},
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_readers_ipd_lint.py tests/test_review_split.py
    Using --randomly-seed=1450692287
    collected 35 items
    tests/test_review_split.py ........................                      [ 68%]
    tests/test_readers_ipd_lint.py ...........                               [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 35 passed in 12.06s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff -- tests/test_show_history_renamed_citations.py` confirming `seq: 3, append: 2` `op: finalize` with matching `at: "2026-11-09T12:00:02Z"` was added to `_write_moved_plan`, plus pasted `python3 -m pytest -o addopts="" tests/test_show_history_renamed_citations.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_show_history_renamed_citations.py
    diff --git a/tests/test_show_history_renamed_citations.py b/tests/test_show_history_renamed_citations.py
    index 3bb800f8c..b27af0754 100644
    --- a/tests/test_show_history_renamed_citations.py
    +++ b/tests/test_show_history_renamed_citations.py
    @@ -177,6 +177,18 @@ def _write_moved_plan(repo: Path) -> None:
                     path=f"plans/executed/{MOVED_NAME}",
                     **{"from": "approved", "to": "executed"},
                 ),
    +            _ev(
    +                3,
    +                "finalize",
    +                append=2,
    +                at="2026-11-09T12:00:02Z",
    +                changed_paths=[],
    +                scope_result="within",
    +                out_of_scope_paths=[],
    +                widened_paths=[],
    +                items=[],
    +                turns=[],
    +            ),
             ],
             "executed",
         )
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_show_history_renamed_citations.py
    Using --randomly-seed=2920856610
    collected 15 items
    tests/test_show_history_renamed_citations.py ...............             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 15 passed in 0.68s ==============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 26.71s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 45yow-cim13 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `tests/test_log_rename_events.py`, `tests/test_meta_repair_cli.py`, `tests/test_readers_ipd_lint.py`, `tests/test_review_split.py`, and `tests/test_show_history_renamed_citations.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 45yow-cim13 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 45yow-cim13 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
