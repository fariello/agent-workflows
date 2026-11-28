# IPD: Fix cutover log-format defects in status_set, artifact_meta, runner_shared, and check_engine

- Date: 2026-11-28
- Kind: child
- Concern: Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) verified four production log-format defects inside `.aw/system/cutover/metastore-code.cutover.patch` (backlog items `mquirg`, `vmkwi7`, `jxfxhu`, and `0dfbki`), alongside pre-existing open defect `1aoth6` filed during Order 325 (`0lt393`). First (`mquirg`), `agent_workflows/status_set.py::_prepare_status_change` emits a `set` event for `approval` during same-status updates on already-approved plans, and `agent_workflows/artifact_meta.py::replay` omits `"to-review"` from backward `readiness` unset validation on `to-review -> draft` demotions, crashing replay. Second (`vmkwi7`), `agent_workflows/runner_shared.py::run_review_sequence` recurses indefinitely when resumed step dispatch (`disp_err`) or pass-2 re-review (`r_err`) raises an exception, because clearing `attempt["review_steps"]` causes the restarted call to re-copy `review_steps` and `rereview` from the prior attempt in `item["attempts"]` (hanging `tests/test_review_rereview.py::TestReviewRereviewRunner::test_ac14_resume_inside_pass2` beyond 600 seconds). Third (`jxfxhu`), `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition` ignores staged `.aw/records/meta/*.jsonl` edits and silently drops `corrupt` `illegal-transition:` results returned by `artifact_meta.read_at`. Fourth (`0dfbki`), `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date` ignore `op == "create"` events carrying `graduated` or `implementing` status, making `check_graduation_incomplete` return no findings on directly created records. Fifth (`1aoth6`), `agent_workflows/runner_shared.py::spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary` read only markdown text instead of companion-log `scope_paths`. Fixing all five defects first prevents downstream unmarked test-conversion batches U01 through U10 (`ucz8ng` through `8ath4d`) from hitting hidden production failures mid-run.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/3ekfua/scratch` with both cutover patches applied, sequenced after triage plan `goesob` (Order 328) and ahead of CLI/template parity plan `m5z8h9` (Order 330). Fix all five verified production defects inside `.aw/system/cutover/metastore-code.cutover.patch` while leaving `.aw/system/cutover/metastore-docs.cutover.patch` unchanged: (1) `mquirg` in `agent_workflows/status_set.py::_prepare_status_change` and `agent_workflows/artifact_meta.py::replay`; (2) `vmkwi7` in `agent_workflows/runner_shared.py::run_review_sequence` (both recursive restart handlers and prior-attempt carry-forward); (3) `1aoth6` in `agent_workflows/runner_shared.py::spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary`; (4) `jxfxhu` in `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition`; and (5) `0dfbki` in `agent_workflows/check_engine.py::_item_graduated_date` and `_spec_implementing_date`. Add focused behavioral regression tests in `tests/test_cutover_log_defects_unmarked_h1.py`, verify targeted probes and bare `python3 -m pytest --tb=line` pass with 0 failures, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Existing unmarked test-module fixture conversions (including legacy `history=[...]` pre-cutover fixtures in `tests/test_handoff_ready_gate.py`, owned by Batch U04 plan `qh6a6q`) stay out of scope. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:goesob
- Status: executed
- Review-Depth: complex
- Readiness: go-pending-approval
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

- 2026-11-28 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 3ekfua verified (set metastore, attempt 1).
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (carriers `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`).

## Goal

Fix all five verified log-format runtime and check-engine defects (backlog items `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, and `1aoth6`) inside `.aw/system/cutover/metastore-code.cutover.patch` so status transitions, resumed review recovery, staged illegal-backlog-transition checks, direct-create graduation checks, and post-run spec-edit summaries behave correctly on post-cutover log-backed records.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/3ekfua/scratch HEAD`. Inside `.aw/state/3ekfua/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/3ekfua/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: fix lifecycle, runner, and check-engine defects (scratch worktree only)

- [x] E-02 Fix backlog items `mquirg`, `vmkwi7`, and `1aoth6` inside `.aw/state/3ekfua/scratch`:
  1. (`mquirg`) In `agent_workflows/status_set.py::_prepare_status_change`, guard the `set` event for `approval` with `not is_same_status` so `approval` is emitted only on transitions entering `approved`, never on same-status metadata updates (`aw ipd set approved <id6> --priority high`) against an already-approved plan. Keep `status_set.py::_prepare_status_change` emitting `unset` for `readiness` on backward plan transitions to `draft` or `to-review` (required by spec `4sd62s` Section 4.4 and `agent_workflows/artifact_meta.py::_check_owned_fields`). In `agent_workflows/artifact_meta.py::replay`, update `backward_to_draft_or_review` to permit `("to-review", "draft")` in addition to transitions from `reviewed`, `approved`, or `executed` to `draft` or `to-review` (matching `agent_workflows/ipd_lifecycle.py::_LEGAL_BACKWARD_EDGES` for `to_s in ("draft", "to-review")` while preserving `"executed"` compatibility and never permitting `to-review -> to-review`).
  2. (`vmkwi7`) In `agent_workflows/runner_shared.py::run_review_sequence`, add an internal keyword parameter (such as `_allow_resume: bool = True`) and pass `_allow_resume=False` at both recursive restart call sites: the step-dispatch exception handler (`except Exception as disp_err:`) and the pass-2 re-review exception handler (`except Exception as r_err:`). Before recursing, clear `attempt["review_steps"] = []` and remove stale `rereview`, `review_tier`, `review_tier_answers`, and `review_tier_facts` keys from `attempt`. When `_allow_resume` is `False`, skip the prior-attempt carry-forward copy from `item["attempts"]` and skip resume hydration (`resumed_from_step` stays `0`, `resumed_rereview` stays `False`), so the restarted call runs fresh from prompt 1 and falls through to `_fail_incomplete` if a subsequent exception occurs.
  3. (`1aoth6`) In `agent_workflows/runner_shared.py::spec_edit_record`, preserve the existing keyword-only `state: str` parameter (which carries `SPEC_RECONCILED`, `SPEC_RECONCILE_REFUSED`, or `SPEC_NOT_FINALIZED`) and add optional `repo: Path | None = None` and `meta_state: Any = None` parameters. When `meta_state` is supplied or `repo` is provided, load `artifact_meta.State` via `_read_state_for_path(repo, plan_path, record_type="ipd")` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` and pass `state=st` to `declared_spec_paths`, preserving legacy text fallback and fail-soft skipping on missing or unreadable plan files. Update `agent_workflows/runner_shared.py::record_item_spec_edits` and `agent_workflows/runner_shared.py::spec_edit_summary` (both its queue-declared loop and its legacy `spec_edits_reconciliation` calls to `spec_edit_record`) to load `artifact_meta.State` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` and pass `repo=repo` or `meta_state=st` so log-backed `scope_paths` populate both per-item records and the run summary.
  - Depends on: E-01
  - Expected outcome: same-status `aw ipd set approved --priority high` and backward `to-review -> draft` succeed cleanly while non-backward `unset readiness` remains refused; both resumed-dispatch and pass-2 re-review recovery exceptions restart at most once from prompt 1 without infinite recursion; and `spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary` read log-backed `scope_paths`.
  - Execution state: performed

- [x] E-03 Fix backlog items `jxfxhu` and `0dfbki` inside `.aw/state/3ekfua/scratch`:
  1. (`jxfxhu`) In `agent_workflows/check_engine.py::check_staged_illegal_backlog_transition`, extend the staged `git diff --cached --name-status -M` scan to inspect `.aw/records/meta` and `.agents/meta` in addition to `.aw/records/backlog` and `.agents/backlog`. For staged `meta/<id6>.jsonl` entries, resolve the `id6` from the filename stem, filter strictly to backlog items (`record_type == "backlog"` on `HEAD`) so non-backlog logs (`ipd`, `spec`, `research`, `prompt`, `review`) are never flagged, and deduplicate by `item_id` when both `.backlog.md` and `meta/<id6>.jsonl` are staged. When `HEAD` holds a valid backlog item whose status is in `backlog.STATUSES` and `artifact_meta.read_at(item_id, ":0:", ...)` returns `kind == "corrupt"` with an `illegal-transition:` error, verify that the illegal target status is also in `backlog.STATUSES` (preserving Refusal-to-Refuse (4) so unknown status vocabulary remains owned by `backlog.status-invalid`) and emit one `check.staged-illegal-backlog-transition` finding instead of silently dropping the record. Preserve all five documented Refusals-to-Refuse (newly created items, deleted items, equal statuses, unknown status vocabulary, and absent or unreadable ID6).
  2. (`0dfbki`) In `agent_workflows/check_engine.py::_item_graduated_date` and `agent_workflows/check_engine.py::_spec_implementing_date`, also extract the day from `op == "create"` events whose `(ev.get("fields") or {}).get("status")` equals `"graduated"` (for backlog items) or `"implementing"` (for specs), checking `ev.get("observed_day")` first and falling back to `str(ev["at"])[:10]` (matching the `op == "transition"` branch), so `check_graduation_incomplete` flags directly created post-cutover `graduated` backlog items and `implementing` specs without handoff carriers while still grandfathering pre-cutover `observed_day` creates.
  - Depends on: E-02
  - Expected outcome: `check_staged_illegal_backlog_transition` flags both meta-only and meta+markdown staged illegal backlog transitions (`done -> blocked`) with one finding per item while ignoring non-backlog logs and unknown target status vocabulary; `check_graduation_incomplete` flags directly created post-cutover `graduated` backlog items and `implementing` specs while grandfathering pre-cutover `observed_day` creates.
  - Execution state: performed

- [x] E-04 Add focused behavioral regression tests in `tests/test_cutover_log_defects_unmarked_h1.py` inside `.aw/state/3ekfua/scratch` exercising all five fixes and their guards (`mquirg` same-status approved update, `to-review -> draft` demotion, and non-backward `unset readiness` refusal; `vmkwi7` bounded single restart on both `r_err` and `disp_err` exceptions; `1aoth6` log-backed `scope_paths` through `spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary` plus legacy fallback and missing-file fail-soft; `jxfxhu` meta-only, meta+markdown dedup, non-backlog log skip, new-item skip, and unknown-status skip; `0dfbki` post-cutover direct-create flagging and pre-cutover `observed_day` grandfathering for backlog items and specs) using log-format `RecordBuilder` fixtures and real CLI or function calls (no source-code inspection). Run `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_unmarked_h1.py`, `python3 -m pytest -o addopts="" -m '' tests/test_plan_transition_gate.py -k "test_same_status_metadata_updates or test_case_a_illegal_nonterminal"`, `python3 -m pytest -o addopts="" -m '' tests/test_handoff_ready_gate.py -k "test_cli_check_backlog_reports_finding"`, `python3 -m mypy agent_workflows/status_set.py agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/check_engine.py`, and bare `python3 -m pytest --tb=line` (confirming 0 core failures). Record findings in F-02.
  - Depends on: E-03
  - Expected outcome: all new and targeted regression tests pass with 0 failures, `mypy` passes with 0 errors on all four modified production modules, and bare `python3 -m pytest --tb=line` passes with 0 core failures.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/3ekfua/scratch add -A`) and write `git -C .aw/state/3ekfua/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/3ekfua/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code, test, or docs-patch edits). Commit through `aw commit 3ekfua -- .aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` includes all five production fixes and regression tests; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Authoritative failure-class triage and minimal log-format reproductions for `mquirg`, `vmkwi7`, `jxfxhu`, and `0dfbki` are recorded in research report `6wh98r` Section 2 (plus pre-existing open backlog item `1aoth6`).
- Cumulative patch scratch procedure follows executed bootstrap plan `2k5t16` (Step 0, OQ-01).
- Existing unmarked test-module conversions remain in Orders 331 through 340 (`ucz8ng` through `8ath4d`); specifically, `tests/test_handoff_ready_gate.py`'s pre-cutover `bkprev` and `spprev` fixtures use legacy `history=[...]` strings that `RecordBuilder` emits as `op == "note"` rather than `observed_day` events, so converting those fixtures stays in Batch U04 (`qh6a6q`, Order 334).
- Tests exercise behavior and observable outcomes only (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01, 2026-11-28: `git write-tree` in `.aw/state/3ekfua/scratch` after `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` on HEAD `221b4f78dbd3ebd87aa6e3aacf3bef7a694edad1` | Base tree id (`$BASE`): `4e720a74ad8229366c00fdaeb82f525f2afbcf5b`. |
| F-02 | E-04, 2026-11-28: `tests/test_cutover_log_defects_unmarked_h1.py`, targeted `test_plan_transition_gate.py` and `test_handoff_ready_gate.py`, `mypy`, and bare `python3 -m pytest --tb=line` in `.aw/state/3ekfua/scratch` | All 11 new regression tests covering `mquirg`, `vmkwi7`, `1aoth6`, `jxfxhu`, and `0dfbki` passed in 3.42s; targeted `test_plan_transition_gate.py` (`2 passed`) and `test_handoff_ready_gate.py` (`1 passed`) passed; `mypy` reported 0 errors across all 4 modified modules; bare core gate passed with 0 failures (`3004 passed, 1 skipped, 11 warnings in 154.78s`). During core-gate validation, two subtleties were caught and fixed: (1) `artifact_meta.State` uses `.type` (not `.record_type`), and staged hand-edited logs omitting `fields.type` must rely on `HEAD` backlog identity; (2) `_item_graduated_date` and `_spec_implementing_date` must treat `op == "create"` dates as a fallback when no explicit `legacy` or `transition` graduation/implementing event exists so migration-time `create.at` does not shadow historical dates. |
| F-03 | Research report `6wh98r` Section 2 and backlog items `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6` | All five production defects reproduce cleanly on log-format records in the post-`rvwuqc` switched tree and block downstream unmarked test-conversion batches. |
| F-04 | Post-patch static audit during `/plan-review` (`status_set.py::_prepare_status_change`, `artifact_meta.py::replay`, `artifact_meta.py::_check_owned_fields`, `artifact_meta.py::validate_transition_edge`, `ipd_lifecycle.py::_LEGAL_BACKWARD_EDGES`, `runner_shared.py::run_review_sequence`, `runner_shared.py::spec_edit_record`, `runner_shared.py::record_item_spec_edits`, `runner_shared.py::spec_edit_summary`, `check_engine.py::check_staged_illegal_backlog_transition`, `check_engine.py::_item_graduated_date`, `check_engine.py::_spec_implementing_date`, `tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule`, `tests/record_builder.py::_history_entries_to_events`) | Verified all five defect mechanisms and four review constraints: (1) `run_review_sequence` carries forward `prev_att["review_steps"]` and `rereview` on empty `attempt["review_steps"]` and recurses at both `disp_err` and `r_err`; (2) `spec_edit_record` already owns `state: str` and is called live by `record_item_spec_edits`; (3) `validate_transition_edge` emits `illegal backlog transition from ... to '<dst>'` for unknown target statuses too, so `jxfxhu` must check `backlog.STATUSES` and `record_type == "backlog"`; (4) `tests/test_handoff_ready_gate.py`'s `bkprev`/`spprev` pass legacy `history=[...]` strings emitted as `op == "note"`, so only `test_cli_check_backlog_reports_finding` is targeted here while Batch U04 (`qh6a6q`) owns converting `bkprev`/`spprev`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/3ekfua/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Fix `mquirg` (`status_set.py::_prepare_status_change` and `artifact_meta.py::replay`), `vmkwi7` (`runner_shared.py::run_review_sequence` both restart paths and carry-forward), and `1aoth6` (`runner_shared.py::spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary`).
3. E-03: Fix `jxfxhu` (`check_engine.py::check_staged_illegal_backlog_transition` with backlog-only, dedup, and vocabulary guards) and `0dfbki` (`check_engine.py::_item_graduated_date` and `_spec_implementing_date` reading `op == "create"` with `observed_day` precedence).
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

- CLI check JSON `PosixPath` crash (`876ozw`), `.aw/inbox/README.md` docs-patch sync (`uxbs0h`), and IPD template parity (`65mw7f`): follow-on Order 330 (`m5z8h9`).
  - Carrier: m5z8h9
- Mechanical conversion of the 225 unmarked test modules (1,342 class-(b) nodes in research report `6wh98r`, including converting legacy pre-cutover `history=[...]` strings on `bkprev` and `spprev` in `tests/test_handoff_ready_gate.py` in Batch U04 `qh6a6q`): follow-on Orders 331 through 340 (`ucz8ng` through `8ath4d`, tracked under orchestrator `63ib9r`).
  - Carrier: 63ib9r
- Final exact-spelling audit, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live production or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`, and `.aw/system/cutover/metastore-docs.cutover.patch` is left untouched.
- Under-scope: none. All five verified runtime and check-engine defects (`mquirg`, `vmkwi7`, `1aoth6`, `jxfxhu`, `0dfbki`) are fixed and verified with behavioral regression tests.

## Required tests / validation

- New behavioral suite `tests/test_cutover_log_defects_unmarked_h1.py`, targeted tests in `tests/test_plan_transition_gate.py` (`test_same_status_metadata_updates or test_case_a_illegal_nonterminal`) and `tests/test_handoff_ready_gate.py` (`test_cli_check_backlog_reports_finding`), `mypy` on all four modified production modules, and bare `python3 -m pytest --tb=line` (0 core failures) in `.aw/state/3ekfua/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 (`AC-15`, `AC-39`) already define the log event schema, transition-owned `approval` and `readiness` replay invariants, `read_at` git-ref reading, and `scope_paths` storage.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/3ekfua/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence:
    ```text
    $ git worktree add --detach .aw/state/3ekfua/scratch HEAD
    Preparing worktree (detached HEAD 221b4f78d)
    HEAD is now at 221b4f78d chore(records): set status approved
    WORKTREE_EXIT=0
    $ git -C .aw/state/3ekfua/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch
    DOCS_APPLY_EXIT=0
    $ BASE=$(git -C .aw/state/3ekfua/scratch write-tree)
    BASE=4e720a74ad8229366c00fdaeb82f525f2afbcf5b
    $ git -C .aw/state/3ekfua/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch
    CODE_APPLY_EXIT=0
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git -C .aw/state/3ekfua/scratch diff --stat` covering `agent_workflows/status_set.py`, `agent_workflows/artifact_meta.py`, and `agent_workflows/runner_shared.py`, plus minimal behavioral probe output showing `mquirg` (same-status `approved` update, `to-review -> draft` demotion, and non-backward `unset readiness` refusal), `vmkwi7` (single bounded restart on both `r_err` and `disp_err`), and `1aoth6` (`spec_edit_record`, `record_item_spec_edits`, and `spec_edit_summary` reading log-backed `scope_paths`) resolved.
  - Observed evidence:
    ```text
    $ git -C .aw/state/3ekfua/scratch diff --stat -- agent_workflows/status_set.py agent_workflows/artifact_meta.py agent_workflows/runner_shared.py
     agent_workflows/artifact_meta.py |  12 ++-
     agent_workflows/runner_shared.py | 194 +++++++++++++++++++++++++--------------
     agent_workflows/status_set.py    |   2 +-
     3 files changed, 136 insertions(+), 72 deletions(-)

    Behavioral probes (in .aw/state/3ekfua/scratch):
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_same_status_approved_update_succeeds PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_to_review_to_draft_demotion_succeeds PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_non_backward_unset_readiness_still_refused PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_vmkwi7_rereview_resume_exception_restarts_once_then_fails_incomplete PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_vmkwi7_dispatch_resume_exception_restarts_once_then_fails_incomplete PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_1aoth6_log_backed_spec_edit_record_and_record_item_spec_edits PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_1aoth6_spec_edit_summary_log_backed_legacy_fallback_and_missing_failsoft PASSED
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `git -C .aw/state/3ekfua/scratch diff --stat` covering `agent_workflows/check_engine.py`, plus minimal behavioral probe output showing `jxfxhu` flags both meta-only and meta+markdown staged illegal transitions (one finding per item) while skipping non-backlog logs and unknown target status vocabulary, and `0dfbki` flags post-cutover direct-create `graduated` / `implementing` records while grandfathering pre-cutover `observed_day` creates.
  - Observed evidence:
    ```text
    $ git -C .aw/state/3ekfua/scratch diff --stat -- agent_workflows/check_engine.py
     agent_workflows/check_engine.py | 193 +++++++++++++++++++++++++++++++++++-----
     1 file changed, 170 insertions(+), 23 deletions(-)

    Behavioral probes (in .aw/state/3ekfua/scratch):
    tests/test_cutover_log_defects_unmarked_h1.py::test_jxfxhu_meta_only_and_meta_plus_markdown_dedup PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_jxfxhu_skips_non_backlog_new_deleted_and_unknown_status PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_0dfbki_backlog_direct_create_and_pre_cutover_grandfathering PASSED
    tests/test_cutover_log_defects_unmarked_h1.py::test_0dfbki_spec_direct_create_and_pre_cutover_grandfathering PASSED
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the passing output of `tests/test_cutover_log_defects_unmarked_h1.py`, the targeted `tests/test_plan_transition_gate.py` (`test_same_status_metadata_updates or test_case_a_illegal_nonterminal`) and `tests/test_handoff_ready_gate.py` (`test_cli_check_backlog_reports_finding`) runs, `python3 -m mypy` exiting 0 on all four modified production modules, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -m '' -v tests/test_cutover_log_defects_unmarked_h1.py
    collected 11 items
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_non_backward_unset_readiness_still_refused PASSED [  9%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_to_review_to_draft_demotion_succeeds PASSED [ 18%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_jxfxhu_skips_non_backlog_new_deleted_and_unknown_status PASSED [ 27%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_vmkwi7_dispatch_resume_exception_restarts_once_then_fails_incomplete PASSED [ 36%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_jxfxhu_meta_only_and_meta_plus_markdown_dedup PASSED [ 45%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_vmkwi7_rereview_resume_exception_restarts_once_then_fails_incomplete PASSED [ 54%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_1aoth6_log_backed_spec_edit_record_and_record_item_spec_edits PASSED [ 63%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_0dfbki_spec_direct_create_and_pre_cutover_grandfathering PASSED [ 72%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_mquirg_same_status_approved_update_succeeds PASSED [ 81%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_0dfbki_backlog_direct_create_and_pre_cutover_grandfathering PASSED [ 90%]
    tests/test_cutover_log_defects_unmarked_h1.py::test_1aoth6_spec_edit_summary_log_backed_legacy_fallback_and_missing_failsoft PASSED [100%]
    11 passed in 3.42s

    $ python3 -m pytest -o addopts="" -m '' tests/test_plan_transition_gate.py -k "test_same_status_metadata_updates or test_case_a_illegal_nonterminal"
    collected 18 items / 16 deselected / 2 selected
    tests/test_plan_transition_gate.py ..                                    [100%]
    2 passed, 16 deselected in 2.76s

    $ python3 -m pytest -o addopts="" -m '' tests/test_handoff_ready_gate.py -k "test_cli_check_backlog_reports_finding"
    collected 16 items / 15 deselected / 1 selected
    tests/test_handoff_ready_gate.py .                                       [100%]
    1 passed, 15 deselected in 0.56s

    $ python3 -m mypy agent_workflows/status_set.py agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/check_engine.py
    Success: no issues found in 4 source files

    $ python3 -m pytest --tb=line
    3004 passed, 1 skipped, 11 warnings in 154.78s (0:02:34)
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/3ekfua/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 3ekfua` output naming the commit hash.
  - Observed evidence:
    ```text
    $ git apply --stat .aw/system/cutover/metastore-code.cutover.patch | grep -E "status_set\.py|artifact_meta\.py|runner_shared\.py|check_engine\.py|test_cutover_log_defects_unmarked_h1\.py|files changed"
     agent_workflows/artifact_meta.py                   | 3589 +++-----------------
     agent_workflows/check_engine.py                    | 1130 +++++-
     agent_workflows/runner_shared.py                   | 1297 +++++--
     agent_workflows/status_set.py                      |  361 +-
     tests/test_cutover_log_defects_unmarked_h1.py      | 1090 ++++++
     186 files changed, 34977 insertions(+), 21680 deletions(-)

    $ python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py
    collected 3 items
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [ 33%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [ 66%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [100%]
    3 passed in 0.59s

    $ git worktree list (sanitized; 0 scratch entries remaining)
    <repo>                    221b4f78d [main]
    <lane>                    221b4f78d [aw/lane/3ekfua]

    $ git status --short (before work commit)
     M .aw/system/cutover/metastore-code.cutover.patch

    $ aw commit 3ekfua -m "fix(metastore): fix five cutover log-format defects (3ekfua)" -- .aw/system/cutover/metastore-code.cutover.patch
    aw commit: committed 1 path(s): 7eb2563b678fd26b663563cb3847a55c908d074c
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:goesob` is satisfied; open questions: none open. Edit code and tests ONLY inside `.aw/state/3ekfua/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or leave live files outside `- Scope-Paths:` modified. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 3ekfua -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
