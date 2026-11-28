# IPD: Fix cutover log-format defects in status_set, artifact_meta, runner_shared, and check_engine

- Date: 2026-11-28
- Kind: child
- Concern: Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) verified four production log-format defects inside `.aw/system/cutover/metastore-code.cutover.patch` (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`), alongside pre-existing open defect `1aoth6` filed during Order 325 (`0lt393`). First (`mquirg`), `agent_workflows/status_set.py::_prepare_status_change` emits a `set` event for `approval` during same-status updates on already-approved plans and emits `unset readiness` on `to-review -> draft` demotions, crashing `agent_workflows/artifact_meta.py::replay`. Second (`vmkwi7`), `agent_workflows/runner_shared.py::run_review_sequence` recurses indefinitely when `review_rereview.run_rereview_loop` raises during pass-2 recovery, hanging `tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2` beyond 600 seconds. Third (`jxfxhu`), `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition` ignores staged `.aw/records/meta/*.jsonl` edits and drops `corrupt` `illegal-transition:` replays returned by `artifact_meta.read_at`. Fourth (`0dfbki`), `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date` ignore `op == "create"` events with `graduated` or `implementing` status, making `check_graduation_incomplete` return no findings on directly created records. Fifth (`1aoth6`), `agent_workflows/runner_shared.py::spec_edit_record` and `spec_edit_summary` read only markdown text instead of log-stored `scope_paths`. Fixing all five defects first prevents downstream unmarked test-conversion batches (`ucz8ng` through `8ath4d`) from hitting hidden production failures mid-run.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/3ekfua/scratch` with both cutover patches applied, sequenced after triage plan `goesob` (Order 328) and ahead of CLI/template fix plan `m5z8h9` (Order 330). Fix all five verified production defects inside `.aw/system/cutover/metastore-code.cutover.patch` while leaving `.aw/system/cutover/metastore-docs.cutover.patch` unchanged: (1) `mquirg` in `agent_workflows/status_set.py::_prepare_status_change` and `agent_workflows/artifact_meta.py::replay`; (2) `vmkwi7` in `agent_workflows/runner_shared.py::run_review_sequence`; (3) `1aoth6` in `agent_workflows/runner_shared.py::spec_edit_record` and `spec_edit_summary`; (4) `jxfxhu` in `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition`; and (5) `0dfbki` in `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date`. Add focused behavioral regression tests in `tests/test_cutover_log_defects_unmarked_h1.py`, verify targeted probes and bare `python3 -m pytest --tb=line` pass with 0 failures, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:goesob
- Status: to-review
- Review-Depth: complex
- From-Spec: 4sd62s
- Work-Kind: bug
- Priority: high
- From-Backlog: mquirg
- Blocks-Release: next
- Set: metastore
- Order: 329
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 3ekfua

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (carriers `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`).

## Goal

Fix all five verified log-format runtime and check-engine defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, and `1aoth6`) inside `.aw/system/cutover/metastore-code.cutover.patch` so status transitions, pass-2 review recovery, staged illegal-backlog-transition checks, direct-create graduation checks, and post-run spec-edit summaries behave correctly on post-cutover log-backed records.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/3ekfua/scratch HEAD`. Inside `.aw/state/3ekfua/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/3ekfua/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: pending

### Task group 2: fix lifecycle, runner, and check-engine defects (scratch worktree only)

- [ ] E-02 Fix backlog items `mquirg`, `vmkwi7`, and `1aoth6` inside `.aw/state/3ekfua/scratch`:
  1. (`mquirg`) In `agent_workflows/status_set.py::_prepare_status_change`, emit `set` for `approval` only on an actual transition entering `approved` (when `not is_same_status`), never on same-status metadata updates (`aw ipd set approved <id6> --priority high`) against an already-approved plan; and in `agent_workflows/artifact_meta.py::replay` (or `status_set.py::_prepare_status_change`), permit unsetting `readiness` on `to-review -> draft` backward transitions (or emit `unset readiness` only when `readiness` is present and permitted by `backward_to_draft_or_review`, including `"to-review"` in the backward source set when `to == "draft"`).
  2. (`vmkwi7`) In `agent_workflows/runner_shared.py::run_review_sequence`, bound the pass-2 re-review resume fallback (`except Exception as r_err:`) so the restarted call from prompt 1 does not re-read the prior interrupted attempt's `rereview` metadata from `item["attempts"]` (pass an explicit restart flag such as `_from_rereview_restart=True` that forces `resumed_rereview = False` and falls through to `_fail_incomplete` if a subsequent exception occurs).
  3. (`1aoth6`) In `agent_workflows/runner_shared.py::spec_edit_record` and `agent_workflows/runner_shared.py::spec_edit_summary`, load `artifact_meta.State` via `_read_state_for_path` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` and pass `state=st` to `declared_spec_paths`, preserving legacy text fallback and fail-soft skipping on missing or unreadable plan files.
  - Depends on: E-01
  - Expected outcome: same-status `aw ipd set approved --priority high` and backward `to-review -> draft` succeed cleanly; pass-2 review recovery exceptions restart at most once without infinite recursion; and `spec_edit_record` / `spec_edit_summary` read log-backed `scope_paths`.
  - Execution state: pending

- [ ] E-03 Fix backlog items `jxfxhu` and `0dfbki` inside `.aw/state/3ekfua/scratch`:
  1. (`jxfxhu`) In `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition`, extend the staged `git diff --cached --name-status` scan to inspect `.aw/records/meta` logs (identifying staged backlog item IDs even when `.backlog.md` is untouched) in addition to `.aw/records/backlog` and `.agents/backlog`, and when `artifact_meta.read_at(item_id, ":0:", ...)` returns `kind == "corrupt"` with an `illegal-transition:` error on a backlog item whose `HEAD` status is valid, emit a `check.staged-illegal-backlog-transition` finding instead of silently dropping the record.
  2. (`0dfbki`) In `agent_workflows/check_engine.py::_item_graduated_date` and `agent_workflows/check_engine.py::_spec_implementing_date`, also extract the creation day from `op == "create"` events whose `ev.get("fields", {}).get("status")` equals `"graduated"` (for backlog items) or `"implementing"` (for specs), so `check_graduation_incomplete` detects post-cutover items created directly in `graduated` or `implementing` status.
  - Depends on: E-02
  - Expected outcome: `check_staged_illegal_backlog_transition` flags both meta-only and meta+markdown staged illegal backlog transitions (`done -> blocked`), and `check_graduation_incomplete` flags directly created post-cutover `graduated` backlog items and `implementing` specs without handoff carriers.
  - Execution state: pending

- [ ] E-04 Add focused behavioral regression tests in `tests/test_cutover_log_defects_unmarked_h1.py` inside `.aw/state/3ekfua/scratch` exercising all five fixes (`mquirg`, `vmkwi7`, `1aoth6`, `jxfxhu`, `0dfbki`) with log-format `RecordBuilder` fixtures and real CLI / function calls (no source-code inspection). Run `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_unmarked_h1.py`, `python3 -m pytest -o addopts="" -m '' tests/test_plan_transition_gate.py -k "test_same_status_metadata_updates or test_case_a_illegal_nonterminal"`, `python3 -m pytest -o addopts="" -m '' tests/test_handoff_ready_gate.py -k "TestGraduationIncompleteCheckRule"`, `python3 -m mypy agent_workflows/status_set.py agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/check_engine.py`, and bare `python3 -m pytest --tb=line` (confirming 0 core failures). Record findings in F-02.
  - Depends on: E-03
  - Expected outcome: all new and targeted regression tests pass with 0 failures, `mypy` passes with 0 errors on all four modified production modules, and bare `python3 -m pytest --tb=line` passes with 0 core failures.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/3ekfua/scratch add -A`) and write `git -C .aw/state/3ekfua/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/3ekfua/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code, test, or docs-patch edits). Commit through `aw commit 3ekfua -- .aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` includes all five production fixes and regression tests; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Authoritative failure-class triage and minimal log-format reproductions for `mquirg`, `vmkwi7`, `jxfxhu`, and `0dfbki` are recorded in research report `6wh98r` Section 2 (plus pre-existing open backlog `1aoth6`).
- Cumulative patch scratch procedure follows executed bootstrap plan `2k5t16` (Step 0, OQ-01).
- Tests exercise behavior and observable outcomes only (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/3ekfua/scratch`. |
| F-02 | (written by E-04) | Behavioral regression verification summary across `mquirg`, `vmkwi7`, `1aoth6`, `jxfxhu`, `0dfbki`, `mypy`, and bare core gate (0 core failures). |
| F-03 | Research report `6wh98r` Section 2 and backlog items `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6` | All five production defects reproduce cleanly on log-format records in the post-`rvwuqc` switched tree and block downstream unmarked test-conversion batches. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/3ekfua/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Fix `mquirg` (`status_set.py`/`artifact_meta.py`), `vmkwi7` (`runner_shared.py::run_review_sequence`), and `1aoth6` (`runner_shared.py::spec_edit_record`/`spec_edit_summary`).
3. E-03: Fix `jxfxhu` (`check_engine.py::check_staged_illegal_backlog_transition`) and `0dfbki` (`check_engine.py::_item_graduated_date`/`_spec_implementing_date`).
4. E-04: Add behavioral tests in `tests/test_cutover_log_defects_unmarked_h1.py`, run targeted tests, `mypy`, and bare `python3 -m pytest --tb=line` (0 core failures).
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Fix mquirg, vmkwi7, and 1aoth6"]
    E02 --> E03["E-03: Fix jxfxhu and 0dfbki"]
    E03 --> E04["E-04: Add regression tests, run mypy and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- CLI check JSON `PosixPath` crash (`876ozw`), `engine.py` embedded inbox README sync (`uxbs0h`), and IPD template parity (`65mw7f`): follow-on Order 330 (`m5z8h9`).
  - Carrier: m5z8h9
- Mechanical conversion of the 225 unmarked test modules (1,342 class-(b) nodes in research report `6wh98r`): follow-on Orders 331 through 340 (`ucz8ng` through `8ath4d`).
  - Carrier: dx2zh7
- Final exact-spelling audit, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live production or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`, and `.aw/system/cutover/metastore-docs.cutover.patch` is left untouched.
- Under-scope: none. All five verified runtime and check-engine defects (`mquirg`, `vmkwi7`, `1aoth6`, `jxfxhu`, `0dfbki`) are fixed and verified with behavioral regression tests.

## Required tests / validation

- New behavioral suite `tests/test_cutover_log_defects_unmarked_h1.py`, targeted tests in `tests/test_plan_transition_gate.py` and `tests/test_handoff_ready_gate.py`, `mypy` on all four modified production modules, and bare `python3 -m pytest --tb=line` (0 core failures) in `.aw/state/3ekfua/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log event schema, replay invariants, `read_at` git-ref reading, and `scope_paths` storage.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/3ekfua/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the `git -C .aw/state/3ekfua/scratch diff --stat` covering `agent_workflows/status_set.py`, `agent_workflows/artifact_meta.py`, and `agent_workflows/runner_shared.py`, plus minimal behavioral probe output showing `mquirg`, `vmkwi7`, and `1aoth6` resolved.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the `git -C .aw/state/3ekfua/scratch diff --stat` covering `agent_workflows/check_engine.py`, plus minimal behavioral probe output showing `jxfxhu` flags both meta-only and meta+markdown staged illegal transitions and `0dfbki` flags direct-create `graduated` / `implementing` records.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the passing output of `tests/test_cutover_log_defects_unmarked_h1.py`, the targeted `tests/test_plan_transition_gate.py` and `tests/test_handoff_ready_gate.py` runs, `python3 -m mypy` exiting 0 on all four modified production modules, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all 3 tests PASSED), `git worktree list` showing `.aw/state/3ekfua/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 3ekfua` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:goesob` is satisfied; open questions: none open. Edit code and tests ONLY inside `.aw/state/3ekfua/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never weaken test assertions or edit live files outside `- Scope-Paths:`. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 3ekfua -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
