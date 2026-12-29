---
id: 45yow-cim13
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/45yow-cim13.jsonl; use `aw show 45yow-cim13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate raw-JSONL bare non-orchestrator executed replay fixtures to op: finalize (batch 2)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 2 of five raw JSON Lines (JSONL) and `RecordBuilder` replay test modules (`tests/test_log_rename_events.py`, `tests/test_meta_repair_cli.py`, `tests/test_readers_ipd_lint.py`, `tests/test_review_split.py`, and `tests/test_show_history_renamed_citations.py`) from bare non-orchestrator `transition -> executed` fixtures to valid same-`append` `op: finalize` fixtures so child `87mof-biw64` can enable strict `34yef-mak44 R-01` / `34yef-mak44 AC-01` enforcement without breaking tests (backlog `43qug-wox10`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate five replay and builder test modules to op: finalize

- [ ] E-01 Migrate bare `transition -> executed` raw-JSONL fixtures in `tests/test_log_rename_events.py` and `tests/test_meta_repair_cli.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_log_rename_events.py`, the log-seeding helper (`add`) emits `transition -> executed` and a minimal valid `op: finalize` event (`changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) sharing the same `append`, `at`, and `actor` with consecutive `seq` values. In `tests/test_meta_repair_cli.py::test_move_repair_completes_pending_move_without_new_event`, the raw JSONL event list adds a `seq: 3, append: 2` `op: finalize` event sharing `at` and `actor` with `seq: 2`. All rename and repair assertions pass unchanged.
  - Execution state: pending

- [ ] E-02 Migrate bare `transition -> executed` fixtures in `tests/test_readers_ipd_lint.py` and `tests/test_review_split.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_readers_ipd_lint.py`, `test_ipd_s405_conforming` and `test_ipd_m105_conforming` add a minimal valid `op: finalize` event into `history_events` right after the `transition -> executed` event (which `tests/record_builder.py::RecordBuilder` writes in one `artifact_meta.append` call). In `tests/test_review_split.py::ReviewSplitTransactionTests.test_apply_split_graph_transfer_dependencies_and_carrier_closability`, the `artifact_meta.append` event list adds a minimal valid `op: finalize` event in the same call as `approved -> executed`. All linter and split-carrier assertions pass unchanged.
  - Execution state: pending

- [ ] E-03 Migrate the raw-JSONL bare `transition -> executed` fixture in `tests/test_show_history_renamed_citations.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_show_history_renamed_citations.py::_write_moved_plan` emits a `seq: 3` `op: finalize` event sharing `append: 2`, `at`, and `actor` with the `seq: 2` `transition -> executed` event, preserving all renamed-citation history assertions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/record_builder.py::RecordBuilder.plan(..., history=...)` forwards all `followup_events` into a single `artifact_meta.append(...)` call, so placing a minimal valid `op: finalize` event immediately after `{"op": "transition", "from": "approved", "to": "executed", ...}` inside `history_events` guarantees both share one `append` group.
- `agent_workflows/artifact_meta.py::replay` requires events sharing an `append` group to carry consecutive `seq` values and identical `at` and `actor` fields.

## Findings

- In `tests/test_log_rename_events.py`, the nested `add(ev)` helper currently sets `append = seq` on every call; adding a multi-event append helper (or optional `append` override sharing `at` and `actor`) keeps `transition -> executed` and `op: finalize` in one valid `append` group without affecting earlier transition events.
- In `tests/test_show_history_renamed_citations.py::_write_moved_plan`, `_ev(seq, op, ...)` defaults `append` to `seq`; passing explicit `append=2` (and matching `at`/`actor`) on the `seq=3` `op: finalize` event satisfies `replay()`'s append-run invariant.

## Proposed changes (ordered, validatable)

### Replay and builder fixture migration decision flow (batch 2)

```mermaid
flowchart TD
    S["Inspect bare transition to executed in test file"] --> M{"How does the fixture write the event?"}
    M -->|"Raw JSONL list (test_log_rename_events, test_meta_repair_cli, test_show_history_renamed_citations)"| Raw["Emit op: finalize with seq+1, SAME append, SAME at, and SAME actor"]
    M -->|"RecordBuilder history_events or artifact_meta.append (test_readers_ipd_lint, test_review_split)"| App["Include minimal valid op: finalize in the SAME event list"]
    Raw --> Run["Run targeted pytest on all 5 migrated test modules"]
    App --> Run
```

### Ordered changes

1. **`tests/test_log_rename_events.py` and `tests/test_meta_repair_cli.py`:** Pair `transition -> executed` with a same-`append` `op: finalize` event (consecutive `seq`, matching `at` and `actor`) in `_seed_log`'s `add` helper and `test_move_repair_completes_pending_move_without_new_event`.
2. **`tests/test_readers_ipd_lint.py` and `tests/test_review_split.py`:** Add minimal valid `op: finalize` alongside `transition -> executed` in `test_ipd_s405_conforming`, `test_ipd_m105_conforming`, and `test_apply_split_graph_transfer_dependencies_and_carrier_closability`.
3. **`tests/test_show_history_renamed_citations.py`:** Add `seq: 3, append: 2` `op: finalize` (matching `at` and `actor` of `seq: 2`) in `_write_moved_plan`.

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

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_log_rename_events.py tests/test_meta_repair_cli.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_readers_ipd_lint.py tests/test_review_split.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_show_history_renamed_citations.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
  - Result: pending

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
