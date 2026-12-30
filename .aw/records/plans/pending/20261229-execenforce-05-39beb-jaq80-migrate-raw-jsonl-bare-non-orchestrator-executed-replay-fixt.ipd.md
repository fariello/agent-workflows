---
id: 39beb-jaq80
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/39beb-jaq80.jsonl; use `aw show 39beb-jaq80`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Migrate raw-JSONL bare non-orchestrator executed replay fixtures to op: finalize (batch 1)

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Migrate batch 1 of six test modules (`tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_artifact_meta_replay.py`, `tests/test_federation_core.py`, `tests/test_history_order.py`, and `tests/test_ipd_lint.py`) from bare non-orchestrator `transition -> executed` fixtures to valid `op: finalize` fixtures under execution-record specification `34yef-mak44` (`34yef-mak44 R-01`, `34yef-mak44 AC-01`) and backlog item `43qug-wox10` (splitting `34yef-mak44 R-01` enforcement). Five modules update raw JSON Lines (JSONL) replay fixtures to include same-`append` `op: finalize` events so downstream Order 07 child `87mof-biw64` can enable strict replay refusal without breaking tests, and `tests/test_ipd_lint.py` aligns its in-memory `_PlanFixture` executed-history helpers with the post-`34yef-mak44` event sequence.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Migrate six raw-JSONL replay test modules to op: finalize

- [x] E-01 Migrate raw-JSONL bare `transition -> executed` replay fixtures and helpers in `tests/test_artifact_meta_cache.py` and `tests/test_artifact_meta_read.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_artifact_meta_cache.py`, `_create_sample_record` (exercised with `status="executed"` by `test_freshness_dangling_target_appearing`) appends a matching same-`append` `op: finalize` event whenever `target == "executed"`, `test_freshness_dangling_target_appearing` asserts `q2.incomplete == []`, and `test_freshness_disposition_mv` appends a `seq: 6, append: 5` `op: finalize` event alongside its `seq: 5, append: 5` `transition -> executed` event. In `tests/test_artifact_meta_read.py`, `_create_plan_log` appends a matching same-`append` `op: finalize` event whenever `target == "executed"`, and `test_read_at_rename_case` appends a `seq: 6, append: 5` `op: finalize` event alongside its `seq: 5, append: 5` `transition -> executed` event. Every added `op: finalize` event uses consecutive `seq`, shared `append`, identical `at` and `actor`, `changed_paths: []`, `scope_result: "within"`, `out_of_scope_paths: []`, `widened_paths: []`, `items: []`, and `turns: []`, preserving all freshness, cache, and rename assertions.
  - Execution state: performed

- [x] E-02 Migrate raw-JSONL bare `transition -> executed` replay fixtures in `tests/test_artifact_meta_replay.py` and `tests/test_federation_core.py` to include a same-`append` `op: finalize` event (`34yef-mak44 R-01`, `34yef-mak44 R-10`).
  - Depends on: none
  - Expected outcome: In `tests/test_artifact_meta_replay.py`, `test_replay_terminal_reopen_transition` pairs its `seq: 3, append: 3` `transition -> executed` event with a `seq: 4, append: 3` `op: finalize` event (identical `at` and `actor`, empty `changed_paths`/`out_of_scope_paths`/`widened_paths`/`items`/`turns`, `scope_result: "within"`) and shifts `reopen_ev` to `seq: 5, append: 5`. Both `test_replay_refusal_illegal_transition` (`draft -> executed` illegal-transition rejection) and `test_owned_fields_coverage_and_scope` (`op: set` of `scope_result` outside `transition -> executed`) remain unchanged. In `tests/test_federation_core.py`, `test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing` pairs its `seq: 2, append: 2` `transition -> executed` event with a `seq: 3, append: 2` `op: finalize` event (identical `at` and `actor`), preserving all federation replay assertions.
  - Execution state: performed

- [x] E-03 Migrate raw-JSONL bare `transition -> executed` replay fixtures in `tests/test_history_order.py` and align in-memory executed-history helpers in `tests/test_ipd_lint.py` to include `op: finalize` events (`34yef-mak44 R-01`).
  - Depends on: none
  - Expected outcome: In `tests/test_history_order.py`, `ArtifactMetaHistoryMigrationTests.test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` (`full_events`, `seq: 3, append: 3`) adds a `seq: 4, append: 3` `op: finalize` event, and `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_unauthorized_terminal` (`seq: 4, append: 4`) adds a `seq: 5, append: 4` `op: finalize` event (each using identical `at` and `actor: {"tool": "aw set"}` with empty `changed_paths`/`out_of_scope_paths`/`widened_paths`/`items`/`turns` and `scope_result: "within"`). Both tests still replay cleanly so `check_lifecycle_transitions` reaches and reports `"unauthorized terminal transition"`, while `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition` continues testing `illegal-transition:` unchanged. In `tests/test_ipd_lint.py`, `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` (in-memory `_PlanFixture` helpers) append a companion `op: finalize` dict immediately after their `transition -> executed` dict so `ipd_lint` `post-transition` checks (`C_EXEC_HISTORY` and `C_EXEC_ATTRIBUTION`) exercise the post-`34yef-mak44` event sequence without breaking assertions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::replay` enforces contiguous `append` runs where every event sharing `append` must carry identical `at` and `actor` values and consecutive `seq` integers starting at `append`.
- `agent_workflows/artifact_meta.py::OP_PAYLOAD_SCHEMAS` requires six keys on every `op: finalize` event: `changed_paths` (`list`), `scope_result` (`"within"`, `"widened"`, or `"exceeded"`), `out_of_scope_paths` (`list`), `widened_paths` (`list`), `items` (`list`), and `turns` (`list`).
- In `tests/test_history_order.py`, `ArtifactMetaHistoryMigrationTests.test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` and `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_unauthorized_terminal` write raw JSONL logs to test `check_lifecycle_transitions` catching unauthorized actor `{"tool": "aw set"}`. Pairing `transition -> executed` with a same-`append` `op: finalize` event using the same `actor: {"tool": "aw set"}` and `at` keeps `replay()` valid, and `agent_workflows/ipd_lifecycle.py::_plan_status_event_groups_from_history` ignores `op: finalize`, so the unauthorized-actor rule still triggers.
- In `tests/test_ipd_lint.py`, static inspection verified zero log-backed or replayed bare `transition -> executed` fixtures. `_executed_child_fixture`, `ReadinessRequiredTests._plan`, and `PostTransitionExecutedHistoryTests._executed_with` construct in-memory `_PlanFixture` instances passed to `ipd_lint.lint_text(..., _history_loader=...)` without calling `artifact_meta.replay()`, and `SharedLifecycleRenderingTests._render` writes `status="executed"` via `op: create` through `RecordBuilder` without emitting `history_events`. Pairing a companion `op: finalize` dict in `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` verifies `agent_workflows/ipd_lint.py::_newest_executed_history` skips a trailing `op: finalize` event when locating `transition -> executed`.

## Findings

- `tests/test_artifact_meta_cache.py::_create_sample_record` builds a non-orchestrator (`order: 1`) log via a `ladder` loop ending at `"executed"` without `op: finalize`, and `tests/test_artifact_meta_cache.py::test_freshness_dangling_target_appearing` calls `_create_sample_record(records_root, "tgt999", "executed")` before `meta.query(project_context=ctx, depends_on="tgt999")`. Updating `_create_sample_record` (and asserting `q2.incomplete == []`) prevents `tgt999.jsonl` from failing replay once `87mof-biw64` enables strict `34yef-mak44 R-01` refusal. `tests/test_artifact_meta_read.py::_create_plan_log` has the same `ladder` loop (currently called only with `"draft"` or `"approved"`) and is updated in E-01 to remove the latent bare-transition generator.
- `tests/test_artifact_meta_replay.py::test_replay_terminal_reopen_transition` hardcodes `reopen_ev` at `seq: 4, append: 4` right after `seq: 3, append: 3` (`transition -> executed`); inserting `op: finalize` at `seq: 4, append: 3` requires shifting `reopen_ev` to `seq: 5, append: 5` so `replay()` does not raise `seq-duplicate`. `tests/test_artifact_meta_replay.py::test_replay_refusal_illegal_transition` mutates `events[1]["to"] = "executed"` from `"draft"` to test `illegal-transition` refusal and stays unchanged.
- `tests/test_history_order.py::ArtifactMetaHistoryMigrationTests.test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` passes `with_post_cutover` directly to `_plan_status_event_groups_from_history` in memory without calling `replay()`, so only its `full_events` disk log needs `op: finalize`. `tests/test_history_order.py::ArtifactMetaHistoryMigrationTests.test_schema2_single_owner_authority_and_inline_history_ignored` injects `injected_events` via `mock.patch.object(artifact_meta, "history", ...)` without invoking `replay()`, so it needs no log migration.
- `tests/test_ipd_lint.py::ReadinessRequiredTests.CASES` row `"executed in terminal directory with absent Readiness"` passes a single `review` dict to `ReadinessRequiredTests._plan` and lints at `author` phase in `executed/`, short-circuiting to `legacy` before inspecting `history_events`; it stays unchanged.

## Proposed changes (ordered, validatable)

### Raw-JSONL replay fixture migration decision flow (batch 1)

```mermaid
flowchart TD
    S["Inspect executed transition fixture in batch 1 test module"] --> I{"Testing illegal-transition replay rejection (draft -> executed)?"}
    I -->|"Yes (test_replay_refusal_illegal_transition, test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition)"| Keep["Keep illegal transition edge unchanged"]
    I -->|"No"| M{"In-memory _PlanFixture history dict in tests/test_ipd_lint.py?"}
    M -->|"Yes (_executed_child_fixture, _executed_with)"| PairMem["Append companion op: finalize dict after transition -> executed"]
    M -->|"No (raw JSONL log or ladder helper)"| Add["Add op: finalize with consecutive seq, SAME append, SAME at, and SAME actor"]
    Add --> Shift{"Do later events follow in the same list?"}
    Shift -->|"Yes (reopen_ev in test_artifact_meta_replay.py)"| Renum["Shift subsequent event seq/append numbers by +1"]
    Shift -->|"No"| Run["Run targeted pytest on all 6 migrated test modules and bare python3 -m pytest"]
    Renum --> Run
    PairMem --> Run
    Keep --> Run
```

### Ordered changes

1. **`tests/test_artifact_meta_cache.py` and `tests/test_artifact_meta_read.py`:** Update `_create_sample_record` (and assert `q2.incomplete == []` in `test_freshness_dangling_target_appearing`) and `_create_plan_log` to emit a same-`append` `op: finalize` event when `target == "executed"`; append `seq: 6, append: 5` `op: finalize` alongside `seq: 5, append: 5` `transition -> executed` in `test_freshness_disposition_mv` and `test_read_at_rename_case`.
2. **`tests/test_artifact_meta_replay.py` and `tests/test_federation_core.py`:** Add `seq: 4, append: 3` `op: finalize` and shift `reopen_ev` to `seq: 5, append: 5` in `test_replay_terminal_reopen_transition` (leaving `test_replay_refusal_illegal_transition` and `test_owned_fields_coverage_and_scope` intact); add `seq: 3, append: 2` `op: finalize` in `test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing`.
3. **`tests/test_history_order.py` and `tests/test_ipd_lint.py`:** Add same-`append` `op: finalize` events to `full_events` in `ArtifactMetaHistoryMigrationTests.test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` (`seq: 4, append: 3`) and `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_unauthorized_terminal` (`seq: 5, append: 4`) in `tests/test_history_order.py`; append a companion `op: finalize` dict after `transition -> executed` in `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with` in `tests/test_ipd_lint.py`.

## Deferred / out of scope (with reason)

- Remaining 23 bare `transition -> executed` test files: owned by parallel siblings `52kot-tuz32` (Order 02), `95gab-vaf95` (Order 03), `73niz-jaf40` (Order 04), and `45yow-cim13` (Order 06).
  - Carrier: 87mof-biw64
- Enabling strict `34yef-mak44 R-01` writer and replay refusal in `agent_workflows/artifact_meta.py`: owned by downstream child `87mof-biw64` (Order 07).
  - Carrier: 87mof-biw64

## Scope check

- Over-scope: none. Only the 6 declared test modules are touched.
- Under-scope: none. Every raw-JSONL bare non-orchestrator `transition -> executed` replay fixture and helper in the five log-backed modules, plus the executed-history `_PlanFixture` helpers in `tests/test_ipd_lint.py`, are covered.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py tests/test_artifact_meta_replay.py tests/test_federation_core.py tests/test_history_order.py tests/test_ipd_lint.py`
- Routine core suite: `python3 -m pytest`

## Spec / documentation sync

- N/A: test-fixture migration only; specification `34yef-mak44` (`R-01`, `R-10`, `AC-01`, `AC-08`) needs no amendment, and documentation updates (`34yef-mak44 R-11`, `34yef-mak44 AC-10`) are owned by Set `execrecord` child `87fux-now67`.

## Open questions

No open questions. Specification `34yef-mak44` is `approved` and the 7-child split under Set `execenforce` was authorized by maintainer resolution of `OQ-01` on superseded plan `34piy-cog36` (2026-12-29).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff -- tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` confirming same-`append` `op: finalize` events were added to `_create_sample_record`, `test_freshness_disposition_mv`, `_create_plan_log`, and `test_read_at_rename_case` (plus `q2.incomplete == []` in `test_freshness_dangling_target_appearing`), and pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py` output showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py
    diff --git a/tests/test_artifact_meta_cache.py b/tests/test_artifact_meta_cache.py
    index 7d05218bd..47af9ef24 100644
    --- a/tests/test_artifact_meta_cache.py
    +++ b/tests/test_artifact_meta_cache.py
    @@ -132,20 +132,40 @@ def _create_sample_record(
         if status in ladder:
             idx = ladder.index(status)
             for target in ladder[1 : idx + 1]:
    +            append_id = seq
    +            at = f"2026-11-06T12:0{append_id}:00Z"
                 events.append(
                     {
                         "v": 1,
                         "seq": seq,
    -                    "append": seq,
    -                    "at": f"2026-11-06T12:0{seq}:00Z",
    +                    "append": append_id,
    +                    "at": at,
                         "actor": {"tool": "test"},
                         "op": "transition",
                         "from": cur,
                         "to": target,
                     }
                 )
    -            cur = target
                 seq += 1
    +            if target == "executed":
    +                events.append(
    +                    {
    +                        "v": 1,
    +                        "seq": seq,
    +                        "append": append_id,
    +                        "at": at,
    +                        "actor": {"tool": "test"},
    +                        "op": "finalize",
    +                        "changed_paths": [],
    +                        "scope_result": "within",
    +                        "out_of_scope_paths": [],
    +                        "widened_paths": [],
    +                        "items": [],
    +                        "turns": [],
    +                    }
    +                )
    +                seq += 1
    +            cur = target
         elif status != "draft":
             events.append(
                 {
    @@ -310,8 +330,23 @@ def test_freshness_disposition_mv(tmp_path: Path):
             "to": "executed",
             "path": "plans/executed/mv1234.ipd.md",
         }
    +    fin_ev = {
    +        "v": 1,
    +        "seq": 6,
    +        "append": 5,
    +        "at": "2026-11-06T12:05:00Z",
    +        "actor": {"tool": "test"},
    +        "op": "finalize",
    +        "changed_paths": [],
    +        "scope_result": "within",
    +        "out_of_scope_paths": [],
    +        "widened_paths": [],
    +        "items": [],
    +        "turns": [],
    +    }
         with open(log_p, "a", encoding="utf-8") as f:
             f.write(meta.encode_event(ev))
    +        f.write(meta.encode_event(fin_ev))

         # Next query should see executed status and path without explicit rebuild
         q2 = meta.query(project_context=ctx, status="executed")
    @@ -398,6 +433,7 @@ def test_freshness_dangling_target_appearing(tmp_path: Path):
         q2 = meta.query(project_context=ctx, depends_on="tgt999")
         assert len(q2) == 1
         assert q2[0].id6 == "plna01"
    +    assert q2.incomplete == []


     def test_freshness_new_nested_directory(tmp_path: Path):
    diff --git a/tests/test_artifact_meta_read.py b/tests/test_artifact_meta_read.py
    index 8fcb28838..522ccd2f0 100644
    --- a/tests/test_artifact_meta_read.py
    +++ b/tests/test_artifact_meta_read.py
    @@ -63,20 +63,40 @@ def _create_plan_log(
         if status in ladder:
             idx = ladder.index(status)
             for target in ladder[1 : idx + 1]:
    +            append_id = seq
    +            at = f"2026-11-06T12:0{append_id}:00Z"
                 events.append(
                     {
                         "v": 1,
                         "seq": seq,
    -                    "append": seq,
    -                    "at": f"2026-11-06T12:0{seq}:00Z",
    +                    "append": append_id,
    +                    "at": at,
                         "actor": {"tool": "test"},
                         "op": "transition",
                         "from": cur,
                         "to": target,
                     }
                 )
    -            cur = target
                 seq += 1
    +            if target == "executed":
    +                events.append(
    +                    {
    +                        "v": 1,
    +                        "seq": seq,
    +                        "append": append_id,
    +                        "at": at,
    +                        "actor": {"tool": "test"},
    +                        "op": "finalize",
    +                        "changed_paths": [],
    +                        "scope_result": "within",
    +                        "out_of_scope_paths": [],
    +                        "widened_paths": [],
    +                        "items": [],
    +                        "turns": [],
    +                    }
    +                )
    +                seq += 1
    +            cur = target

         log_p.write_bytes("".join(meta.encode_event(e) for e in events).encode("utf-8"))
         return log_p
    @@ -409,7 +429,7 @@ def test_read_at_rename_case(tmp_path: Path):
         subprocess.run(["git", "add", "."], cwd=repo_dir, check=True)
         subprocess.run(["git", "commit", "-m", "initial commit"], cwd=repo_dir, check=True)

    -    # Commit 2: Transition from approved to executed at new path (seq 5)
    +    # Commit 2: Transition from approved to executed at new path (seq 5..6)
         ev2 = {
             "v": 1,
             "seq": 5,
    @@ -421,8 +441,23 @@ def test_read_at_rename_case(tmp_path: Path):
             "to": "executed",
             "path": "plans/executed/rn0001.ipd.md",
         }
    +    ev2_finalize = {
    +        "v": 1,
    +        "seq": 6,
    +        "append": 5,
    +        "at": "2026-11-06T12:05:00Z",
    +        "actor": {"tool": "test"},
    +        "op": "finalize",
    +        "changed_paths": [],
    +        "scope_result": "within",
    +        "out_of_scope_paths": [],
    +        "widened_paths": [],
    +        "items": [],
    +        "turns": [],
    +    }
         with open(log_p, "a", encoding="utf-8", newline="\n") as f:
             f.write(meta.encode_event(ev2))
    +        f.write(meta.encode_event(ev2_finalize))
         new_md = records_root / "plans" / "executed" / "rn0001.ipd.md"
         new_md.parent.mkdir(parents=True, exist_ok=True)
         old_md.unlink()
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_read.py
    Using --randomly-seed=3008332869
    collected 55 items
    tests/test_artifact_meta_cache.py ...........................            [ 49%]
    tests/test_artifact_meta_read.py ............................            [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 55 passed in 2.44s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff -- tests/test_artifact_meta_replay.py tests/test_federation_core.py` confirming same-`append` `op: finalize` events were added to `test_replay_terminal_reopen_transition` (with `reopen_ev` shifted to `seq: 5, append: 5`) and `test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing` while `test_replay_refusal_illegal_transition` and `test_owned_fields_coverage_and_scope` remain unchanged, and pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_replay.py tests/test_federation_core.py` output showing 0 failures (`34yef-mak44 AC-01`, `34yef-mak44 AC-08`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_artifact_meta_replay.py tests/test_federation_core.py
    diff --git a/tests/test_artifact_meta_replay.py b/tests/test_artifact_meta_replay.py
    index d4ddedc1f..4ee9c0e71 100644
    --- a/tests/test_artifact_meta_replay.py
    +++ b/tests/test_artifact_meta_replay.py
    @@ -199,13 +199,27 @@ def test_replay_terminal_reopen_transition():
                 "to": "executed",
                 "path": "plans/executed/test.ipd.md",
             },
    +        {
    +            "v": 1,
    +            "seq": 4,
    +            "append": 3,
    +            "at": "2026-11-06T12:02:00Z",
    +            "actor": {"tool": "test"},
    +            "op": "finalize",
    +            "changed_paths": [],
    +            "scope_result": "within",
    +            "out_of_scope_paths": [],
    +            "widened_paths": [],
    +            "items": [],
    +            "turns": [],
    +        },
         ]

         # Without overrides, executed -> approved is refused
         reopen_ev = {
             "v": 1,
    -        "seq": 4,
    -        "append": 4,
    +        "seq": 5,
    +        "append": 5,
             "at": "2026-11-06T12:03:00Z",
             "actor": {"tool": "status_set"},
             "op": "transition",
    diff --git a/tests/test_federation_core.py b/tests/test_federation_core.py
    index 4785396c0..697513c43 100644
    --- a/tests/test_federation_core.py
    +++ b/tests/test_federation_core.py
    @@ -1112,18 +1112,34 @@ def test_ref_reader_working_tree_isolation_meta_replay_and_utf8_framing(tmp_path
         assert plan_at_ref_before_commit.status == "approved"

         # (b) Committing the move + meta transition updates the ref inventory to executed
    -    meta_events.append(
    -        {
    -            "v": 1,
    -            "seq": 2,
    -            "append": 2,
    -            "at": "2026-12-11T11:00:00+00:00",
    -            "actor": {"tool": "aw ipd finalize"},
    -            "op": "transition",
    -            "from": "approved",
    -            "to": "executed",
    -            "path": f"plans/executed/2026-W50/{pending_file.name}",
    -        }
    +    meta_events.extend(
    +        [
    +            {
    +                "v": 1,
    +                "seq": 2,
    +                "append": 2,
    +                "at": "2026-12-11T11:00:00+00:00",
    +                "actor": {"tool": "aw ipd finalize"},
    +                "op": "transition",
    +                "from": "approved",
    +                "to": "executed",
    +                "path": f"plans/executed/2026-W50/{pending_file.name}",
    +            },
    +            {
    +                "v": 1,
    +                "seq": 3,
    +                "append": 2,
    +                "at": "2026-12-11T11:00:00+00:00",
    +                "actor": {"tool": "aw ipd finalize"},
    +                "op": "finalize",
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
    +        ]
         )
         meta_file.write_text(
             "\n".join(json.dumps(ev, ensure_ascii=False) for ev in meta_events) + "\n",
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_replay.py tests/test_federation_core.py
    Using --randomly-seed=1740333855
    collected 30 items
    tests/test_artifact_meta_replay.py ..................                    [ 60%]
    tests/test_federation_core.py ............                               [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 30 passed in 1.82s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff -- tests/test_history_order.py tests/test_ipd_lint.py` confirming same-`append` `op: finalize` events were added to `full_events` in `ArtifactMetaHistoryMigrationTests.test_plan_status_event_groups_from_history_collapsed_legacy_seeds_from_status` and to `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_unauthorized_terminal` (leaving `ArtifactMetaHistoryMigrationTests.test_schema2_check_lifecycle_transitions_replay_rejected_illegal_transition` unchanged) and companion `op: finalize` dicts were added to `_executed_child_fixture` and `PostTransitionExecutedHistoryTests._executed_with`, plus pasted `python3 -m pytest -o addopts="" tests/test_history_order.py tests/test_ipd_lint.py` and bare `python3 -m pytest` outputs showing 0 failures (`34yef-mak44 AC-01`).
  - Observed evidence:
    ```diff
    $ git diff -- tests/test_history_order.py tests/test_ipd_lint.py
    diff --git a/tests/test_history_order.py b/tests/test_history_order.py
    index 24136a756..5d389e270 100644
    --- a/tests/test_history_order.py
    +++ b/tests/test_history_order.py
    @@ -1096,6 +1096,20 @@ class ArtifactMetaHistoryMigrationTests(unittest.TestCase):
                     "from": "approved",
                     "to": "executed",
                 },
    +            {
    +                "v": 1,
    +                "seq": 4,
    +                "append": 3,
    +                "op": "finalize",
    +                "at": "2026-12-04T12:00:00+00:00",
    +                "actor": {"tool": "aw set"},
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
             ]
             with tempfile.TemporaryDirectory() as tmpdir:
                 repo = Path(tmpdir)
    @@ -1252,6 +1266,20 @@ class ArtifactMetaHistoryMigrationTests(unittest.TestCase):
                     "from": "approved",
                     "to": "executed",
                 },
    +            {
    +                "v": 1,
    +                "seq": 5,
    +                "append": 4,
    +                "op": "finalize",
    +                "at": "2026-12-10T09:15:00+00:00",
    +                "actor": {"tool": "aw set"},
    +                "changed_paths": [],
    +                "scope_result": "within",
    +                "out_of_scope_paths": [],
    +                "widened_paths": [],
    +                "items": [],
    +                "turns": [],
    +            },
             ]
             with tempfile.TemporaryDirectory() as tmpdir:
                 repo = Path(tmpdir)
    diff --git a/tests/test_ipd_lint.py b/tests/test_ipd_lint.py
    index 582a846d8..5d2bdf945 100644
    --- a/tests/test_ipd_lint.py
    +++ b/tests/test_ipd_lint.py
    @@ -445,14 +445,26 @@ def _executed_child_fixture(
                 {"op": "create", "actor": {"tool": "tester"}, "message": "created."}
             ]
             if include_executed_history:
    -            eff_events.append(
    -                {
    -                    "op": "transition",
    -                    "from": "approved",
    -                    "to": "executed",
    -                    "actor": {"tool": "tester"},
    -                    "message": "executed.",
    -                }
    +            eff_events.extend(
    +                [
    +                    {
    +                        "op": "transition",
    +                        "from": "approved",
    +                        "to": "executed",
    +                        "actor": {"tool": "tester"},
    +                        "message": "executed.",
    +                    },
    +                    {
    +                        "op": "finalize",
    +                        "actor": {"tool": "tester"},
    +                        "changed_paths": [],
    +                        "scope_result": "within",
    +                        "out_of_scope_paths": [],
    +                        "widened_paths": [],
    +                        "items": [],
    +                        "turns": [],
    +                    },
    +                ]
                 )
         else:
             eff_events = [dict(ev) for ev in history_events]
    @@ -1661,6 +1673,7 @@ class PostTransitionExecutedHistoryTests(unittest.TestCase):
             ``scope_paths`` declares a real (post-cutoff) or ``grandfathered`` (pre-cutoff) allowlist, or
             is None to omit the field entirely, which is also pre-cutoff.
             """
    +        actor_dict = _actor_dict(actor)
             return _executed_child_fixture(
                 scope_paths=scope_paths,
                 history_events=[
    @@ -1669,9 +1682,19 @@ class PostTransitionExecutedHistoryTests(unittest.TestCase):
                         "op": "transition",
                         "from": "approved",
                         "to": "executed",
    -                    "actor": _actor_dict(actor),
    +                    "actor": actor_dict,
                         "message": msg,
                     },
    +                {
    +                    "op": "finalize",
    +                    "actor": actor_dict,
    +                    "changed_paths": [],
    +                    "scope_result": "within",
    +                    "out_of_scope_paths": [],
    +                    "widened_paths": [],
    +                    "items": [],
    +                    "turns": [],
    +                },
                 ],
             )
    ```
    ```text
    $ python3 -m pytest -o addopts="" tests/test_history_order.py tests/test_ipd_lint.py
    Using --randomly-seed=2151887166
    collected 127 items
    tests/test_ipd_lint.py ..........                                        [  7%]
    tests/test_history_order.py ...........................                  [ 29%]
    tests/test_ipd_lint.py ................................................. [ 67%]
    .........................................                                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 127 passed in 27.72s =============================

    $ python3 -m pytest
    NOTE: 12447 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3988 passed, 1 skipped, 7 warnings in 27.51s
    ```
  - Result: pass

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
