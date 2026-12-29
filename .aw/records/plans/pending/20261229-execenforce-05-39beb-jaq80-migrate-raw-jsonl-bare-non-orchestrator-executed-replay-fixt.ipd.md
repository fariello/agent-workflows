---
id: 39beb-jaq80
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/39beb-jaq80.jsonl; use `aw show 39beb-jaq80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate raw-JSONL bare non-orchestrator executed replay fixtures to op: finalize (batch 1)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 1 of six raw JSON Lines (JSONL) replay test modules (`tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_meta_replay.py`, `tests/test_federation_core.py`, `tests/test_history_order.py`, and `tests/test_ipd_lint.py`) from bare non-orchestrator `transition -> executed` replay fixtures to valid same-`append` `op: finalize` fixtures so child `87mof-biw64` can enable strict `34yef-mak44 R-01` / `34yef-mak44 AC-01` replay refusal without breaking tests (backlog `43qug-wox10`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate six raw-JSONL replay test modules to op: finalize

- [ ] E-01 Migrate raw-JSONL bare `transition -> executed` replay fixtures in `tests/test_artifact_meta_cache.py` and `tests/test_artifact_meta_read.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: `tests/test_artifact_meta_cache.py::test_freshness_disposition_mv` and `tests/test_artifact_meta_read.py::test_read_at_rename_case` append a matching `op: finalize` event (consecutive `seq: 6`, shared `append: 5`, identical `at` and `actor`, `changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, `turns: []`) alongside their `seq: 5` `transition -> executed` event, preserving all freshness and rename assertions.
  - Execution state: pending

- [ ] E-02 Migrate raw-JSONL bare `transition -> executed` replay fixtures in `tests/test_artifact_meta_replay.py` and `tests/test_federation_core.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`, `34yef-mak44 R-10`).
  - Depends on: none
  - Expected outcome: `tests/test_artifact_meta_replay.py::test_replay_terminal_reopen_transition` pairs its `seq: 3, append: 3` `transition -> executed` event with a `seq: 4, append: 3` `op: finalize` event (shifting `reopen_ev` to `seq: 5, append: 5`) while leaving `tests/test_artifact_meta_replay.py::test_owned_fields_coverage_and_scope` intact (`replay()` still rejects `op: set` of `scope_result` outside `transition -> executed`). `tests/test_federation_core.py::test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing` pairs its `seq: 2, append: 2` `transition -> executed` event with a `seq: 3, append: 2` `op: finalize` event (same `at` and `actor`), preserving all federation replay assertions.
  - Execution state: pending

- [ ] E-03 Migrate raw-JSONL bare `transition -> executed` replay fixtures in `tests/test_history_order.py` and `tests/test_ipd_lint.py` to include same-`append` `op: finalize` events (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_history_order.py`, `test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` (`full_events`, `seq: 3, append: 3`) and `test_schema2_check_lifecycle_transitions_unauthorized_terminal` (`seq: 4, append: 4`) add a matching same-`append` `op: finalize` event (identical `at` and `actor`, consecutive `seq`) so `replay()` succeeds and `check_lifecycle_transitions` continues reaching and reporting `"unauthorized terminal transition"`; `test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition` continues testing `illegal-transition:` cleanly. In `tests/test_ipd_lint.py`, every log-backed or fixture-backed child `transition -> executed` (`_executed_child_fixture`, `_plan`, and `_executed_with`) pairs `transition -> executed` with `op: finalize` where persisted or replayed without breaking `ipd_lint` history-event assertions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::replay` enforces contiguous `append` runs where every event sharing `append` must carry identical `at` and `actor` values and consecutive `seq` integers starting at `append`.
- In `tests/test_history_order.py`, `test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` and `test_schema2_check_lifecycle_transitions_unauthorized_terminal` write raw JSONL logs to test `check_lifecycle_transitions` catching unauthorized actor `{"tool": "aw set"}`; pairing the `transition -> executed` event with a same-`append` `op: finalize` event (using the same `actor: {"tool": "aw set"}` and `at`) keeps `replay()` valid so the unauthorized-actor rule still triggers.
- In `tests/test_ipd_lint.py`, check whether `_executed_child_fixture`, `_plan`, and `_executed_with` pass events through `RecordBuilder` / `artifact_meta.replay` vs in-memory `_PlanFixture` dicts; update any log-backed or replayed fixture so `op: finalize` shares the `transition -> executed` append group.

## Findings

- `tests/test_artifact_meta_replay.py::test_replay_terminal_reopen_transition` hardcodes `reopen_ev` at `seq: 4, append: 4` right after `seq: 3, append: 3` (`transition -> executed`); inserting `op: finalize` at `seq: 4, append: 3` requires shifting `reopen_ev` to `seq: 5, append: 5` so `replay()` does not raise `seq-duplicate`.
- `tests/test_history_order.py::ArtifactMetaHistoryMigrationTests.test_schema2_single_owner_authority_and_inline_history_ignored` injects `injected_events` via `mock.patch.object(artifact_meta, "history", ...)` without invoking `replay()`, so it does not require log migration.

## Proposed changes (ordered, validatable)

### Raw-JSONL replay fixture migration decision flow (batch 1)

```mermaid
flowchart TD
    S["Inspect raw-JSONL transition to executed in test file"] --> I{"Testing illegal-transition replay rejection (draft -> executed)?"}
    I -->|"Yes (test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition)"| Keep["Keep illegal transition edge unchanged"]
    I -->|"No"| Add["Add op: finalize with consecutive seq, SAME append, SAME at, and SAME actor"]
    Add --> Shift{"Do later events follow in the same list?"}
    Shift -->|"Yes (e.g. reopen_ev in test_artifact_meta_replay.py)"| Renum["Shift subsequent event seq/append numbers by +1"]
    Shift -->|"No"| Run["Run targeted pytest on all 6 migrated test modules"]
    Renum --> Run
    Keep --> Run
```

### Ordered changes

1. **`tests/test_artifact_meta_cache.py` and `tests/test_artifact_meta_read.py`:** Append `seq: 6, append: 5` `op: finalize` alongside `seq: 5, append: 5` `transition -> executed` in `test_freshness_disposition_mv` and `test_read_at_rename_case`.
2. **`tests/test_artifact_meta_replay.py` and `tests/test_federation_core.py`:** Add `seq: 4, append: 3` `op: finalize` and shift `reopen_ev` to `seq: 5, append: 5` in `test_replay_terminal_reopen_transition`; add `seq: 3, append: 2` `op: finalize` in `test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing`.
3. **`tests/test_history_order.py` and `tests/test_ipd_lint.py`:** Add same-`append` `op: finalize` events to the two raw-JSONL unauthorized-terminal fixtures in `test_history_order.py` and migrate any replayed child `transition -> executed` fixtures in `test_ipd_lint.py` (`_executed_child_fixture`, `_plan`, `_executed_with`).

## Deferred / out of scope (with reason)

- Remaining 23 bare `transition -> executed` test files: owned by parallel siblings `52kot-tuz32` (Order 02), `95gab-vaf95` (Order 03), `73niz-jaf40` (Order 04), and `45yow-cim13` (Order 06).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 6 declared test modules are touched.
- Under-scope: none. Every raw-JSONL bare non-orchestrator `transition -> executed` replay fixture in these 6 modules is covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py tests/test_federation_core.py tests/test_history_order.py tests/test_ipd_lint.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `R-10`, `AC-01`, `AC-08`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_replay.py tests/test_federation_core.py` output showing 0 failures (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_history_order.py tests/test_ipd_lint.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 39beb-jaq80 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_meta_replay.py`, `tests/test_federation_core.py`, `tests/test_history_order.py`, and `tests/test_ipd_lint.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 39beb-jaq80 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 39beb-jaq80 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
