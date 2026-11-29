# IPD: Convert unmarked test batch U04 (23 modules, explicit-dir-subdir-resolution through history-consumers-shared-reader) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U04 converts 23 test modules (145 class-(b) failures, `tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/qh6a6q/scratch` with both cutover patches applied, sequenced after unmarked batch U03 (`g1hcns`, Order 333) and ahead of unmarked batch U05 (`5chdxb`, Order 335). Convert the 23 unmarked test modules assigned to Batch U04 in research report `6wh98r` Sections 3 and 4 (`tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. In `tests/test_handoff_ready_gate.py`, prerequisite Order 329 (`3ekfua`, backlog item `0dfbki`) fixes production `op == "create"` / `observed_day` date reading for `TestGraduationIncompleteCheckRule`, while Batch U04 converts both `TestPredicateUnit::test_failure_kind_3_plan_lint_failing` and the pre-cutover `bkprev` and `spprev` fixtures in `TestGraduationIncompleteCheckRule` (which pass `when="2026-10-06"` with legacy `history=[...]` strings per `3ekfua` Step 0). Preserve exported test helpers `_init_repo` and `_write_plan` in `tests/test_freeze_time_refusal.py` (imported by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` in Batch U08 `q0vo0y`). No live-repository `REPO_ROOT` schema-1 refusals exist in this batch (`6wh98r` Section 1), so every test across all 23 modules must pass with 0 failures (exit 0) on the switched tree. Verify all 23 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 failures and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:g1hcns
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 334
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: qh6a6q
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U04, 23 modules, 145 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 23 test modules in unmarked Batch U04 (`tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules passes with 0 failures (exit 0) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/qh6a6q/scratch HEAD`. Inside `.aw/state/qh6a6q/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/qh6a6q/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U04 unmarked test modules (scratch worktree only)

- [ ] E-02 Convert the first 12 modules of Batch U04 inside `.aw/state/qh6a6q/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature):
  1. `tests/test_explicit_dir_subdir_resolution.py` (1 class-(b) failure at baseline; total 1)
  2. `tests/test_finalize_disregarded_record.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_finalize_empty_declared_scope.py` (3 class-(b) failures at baseline; total 3)
  4. `tests/test_finalize_refusal_findings.py` (2 class-(b) failures at baseline; total 2)
  5. `tests/test_finalize_sendback.py` (9 class-(b) failures at baseline; total 9)
  6. `tests/test_find_agent_stream.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_find_filters.py` (19 class-(b) failures at baseline; total 19)
  8. `tests/test_find_human_limit.py` (5 class-(b) failures at baseline; total 5)
  9. `tests/test_find_prompts_lane_status.py` (8 class-(b) failures at baseline; total 8)
  10. `tests/test_find_single_read.py` (6 class-(b) failures at baseline; total 6)
  11. `tests/test_fix_it_global_caps.py` (6 class-(b) failures at baseline; total 6)
  12. `tests/test_fixfirst_end_to_end.py` (1 class-(b) failure at baseline; total 1)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: blocked
  - Execution note: All 12 modules converted to schema-2 log-format fixtures; 11 of 12 modules pass with 0 failures. In `tests/test_find_prompts_lane_status.py`, 7 of 8 tests pass and 1 test (`test_prompt_id6_rendered_for_existing_fixture_prompts`) is blocked by a verified cutover production bug in `agent_workflows/cli.py::_find_type_records` (backlog `ktouce`; F-06).

- [ ] E-03 Convert the remaining 11 modules of Batch U04 inside `.aw/state/qh6a6q/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve `_init_repo` and `_write_plan` signatures in `tests/test_freeze_time_refusal.py` because `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` import them directly; in `tests/test_handoff_ready_gate.py`, convert both `TestPredicateUnit::test_failure_kind_3_plan_lint_failing` and the pre-cutover `bkprev`/`spprev` fixtures in `TestGraduationIncompleteCheckRule` handed off by `3ekfua`):
  1. `tests/test_freeze_time_refusal.py` (9 class-(b) failures at baseline; total 9)
  2. `tests/test_gate_drop_audit.py` (8 class-(b) failures at baseline; total 8)
  3. `tests/test_gate_pair_validation_parity.py` (11 class-(b) failures at baseline; total 11)
  4. `tests/test_gate_ref_resolution.py` (5 class-(b) failures at baseline; total 5)
  5. `tests/test_generic_color_depth.py` (1 class-(b) failure at baseline; total 1)
  6. `tests/test_graduated_closable_warning.py` (4 class-(b) failures at baseline; total 4)
  7. `tests/test_graduation_forward_links.py` (7 class-(b) failures at baseline; total 7)
  8. `tests/test_group_verb_policy.py` (29 class-(b) failures at baseline; total 29)
  9. `tests/test_handoff_ready_gate.py` (1 class-(b) failure at baseline plus `bkprev`/`spprev` pre-cutover fixtures after `3ekfua`; total 4)
  10. `tests/test_history_block_bounding.py` (3 class-(b) failures at baseline; total 3)
  11. `tests/test_history_consumers_shared_reader.py` (2 class-(b) failures at baseline; total 2)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 11 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: blocked
  - Execution note: All 11 modules converted to schema-2 log-format fixtures (preserving `tests/test_freeze_time_refusal.py::_init_repo` and `_write_plan` signatures); 9 of 11 modules pass with 0 failures. Two modules are blocked by verified cutover production bugs: `tests/test_graduation_forward_links.py::GraduationForwardLinksTests::test_case_8_spec_source` (8 passed, 1 failed; `agent_workflows/artifact_meta.py::TYPE_FIELDS["spec"]` omits `graduated_to`, backlog `7zhf0k`) and `tests/test_gate_drop_audit.py` (3 passed, 7 failed; `tools/gate_drop_audit.py::census` and `extract_close_info` read only legacy markdown text and are absent from the cutover patch, backlog `xx7f5q`). See F-06.

- [ ] E-04 Run two verification commands inside `.aw/state/qh6a6q/scratch`:
  1. Combined unmarked run across all 23 modules in Batch U04: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_explicit_dir_subdir_resolution.py tests/test_finalize_disregarded_record.py tests/test_finalize_empty_declared_scope.py tests/test_finalize_refusal_findings.py tests/test_finalize_sendback.py tests/test_find_agent_stream.py tests/test_find_filters.py tests/test_find_human_limit.py tests/test_find_prompts_lane_status.py tests/test_find_single_read.py tests/test_fix_it_global_caps.py tests/test_fixfirst_end_to_end.py tests/test_freeze_time_refusal.py tests/test_gate_drop_audit.py tests/test_gate_pair_validation_parity.py tests/test_gate_ref_resolution.py tests/test_generic_color_depth.py tests/test_graduated_closable_warning.py tests/test_graduation_forward_links.py tests/test_group_verb_policy.py tests/test_handoff_ready_gate.py tests/test_history_block_bounding.py tests/test_history_consumers_shared_reader.py` (0 failures, exit 0; no live-repository `REPO_ROOT` schema-1 refusals exist in Batch U04).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced across the `@pytest.mark.core` suite).
  Record any rule-4 retirements in F-02 (or `none`) and `none` in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U04 reaches 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: blocked
  - Execution note: Combined 23-module unmarked run stands at `9 failed, 366 passed in 56.58s` (all 9 failures are the 3 verified production bugs `ktouce`, `7zhf0k`, and `xx7f5q`; the 20 non-blocked modules pass at `348 passed in 52.94s`, exit 0); bare core gate passes with 0 test failures (`3007 passed, 1 skipped, 11 warnings in 154.73s`). F-02 and F-03 are populated (`none`).

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/qh6a6q/scratch add -A`) and write `git -C .aw/state/qh6a6q/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/qh6a6q/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit qh6a6q -- .aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U04; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: blocked
  - Execution note: Partial patch containing all 23 converted Batch U04 test modules (20 modules passing with 0 failures; 3 modules converted and awaiting production fixes `ktouce`, `7zhf0k`, `xx7f5q`) is preserved on branch `aw/lane/qh6a6q` with guard tests passing (`3 passed in 0.56s`) and scratch worktree removed; final completion awaits maintainer decision on `prod-bugs-u04`.

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- No live-repository `REPO_ROOT` refusals exist in this batch (`6wh98r` Section 1); every failing test in these modules must reach 0 failures (exit 0) on the switched tree.
- In `tests/test_handoff_ready_gate.py`, prerequisite Order 329 (`3ekfua`, backlog `0dfbki`) fixes production `op == "create"` / `observed_day` date reading for `TestGraduationIncompleteCheckRule`, while Batch U04 owns converting both `TestPredicateUnit::test_failure_kind_3_plan_lint_failing` and the pre-cutover `bkprev`/`spprev` fixtures in `TestGraduationIncompleteCheckRule` (which pass `when="2026-10-06"` with legacy `history=[...]` strings that `RecordBuilder` emits as `op == "note"` rather than pre-cutover `observed_day` events, per `3ekfua` Step 0).
- Cross-module helper contract: `tests/test_freeze_time_refusal.py` exports `_init_repo` and `_write_plan`, which are imported directly by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` (Batch U08 `q0vo0y`); preserve their signatures and return shapes. None of the 23 modules carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 (`git -C .aw/state/qh6a6q/scratch write-tree`) | `66e472363ee86e89d55b2593dae0426180c9e1d8` (base tree id after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/qh6a6q/scratch` on `00fe630eb4f2a46bc06e3b3266ad5c33ff08a296`). |
| F-02 | E-02..E-04 review of all 23 converted Batch U04 modules | `none` (zero Rule-4 retirements). |
| F-03 | E-02..E-04 unmarked runs across all 23 Batch U04 modules | `none` (zero live-repository schema-1 refusals). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U04: 23 modules (`tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py`), 145 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 23 U04 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-243`/`V-243`, prerequisites `3ekfua` and `g1hcns`, successor `5chdxb`, and cross-test imports) | Verified all 23 module paths exist on disk and match `6wh98r` Section 4 (65 E-02 + 80 E-03 = 145 class-(b) nodes plus 3 class-(c) nodes in `tests/test_handoff_ready_gate.py`, 0 live-repo refusals, 0 `@pytest.mark.core`/`slow`/`livecorpus` markers; `REPO_ROOT` in `tests/test_explicit_dir_subdir_resolution.py` is `PYTHONPATH` only), reconciled the `3ekfua` handoff for `bkprev`/`spprev` pre-cutover fixtures in `tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule`, and identified the cross-module helper contract on `tests/test_freeze_time_refusal.py::_init_repo` and `_write_plan` (imported by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py`). |
| F-06 | Minimal schema-2 log-format reproductions in `.aw/state/qh6a6q/scratch` and backlog items `ktouce`, `7zhf0k`, `xx7f5q` (committed at `3266f4e65f9f92b67c6fa40a63e1bb4d10ce1f68`) | Three verified cutover production log-awareness bugs block 9 tests across 3 Batch U04 modules: (1) `ktouce` (`agent_workflows/cli.py::_find_type_records`): generic post-cutover branch reads `raw_id = None if st.id_derived else (st.id6 or None)` without validating `_core.ID6_RE.fullmatch(raw_id)`, printing invalid `prnot-` instead of `-` (`tests/test_find_prompts_lane_status.py::test_prompt_id6_rendered_for_existing_fixture_prompts`, 1 failure); (2) `7zhf0k` (`agent_workflows/artifact_meta.py::TYPE_FIELDS["spec"]`): omits `graduated_to` even though spec `4sd62s`, `.aw/records/specs/README.md`, `check_engine.py::read_source_graduated_to`, and `releases.py::check_graduated_to` require `graduated_to` on specs (`tests/test_graduation_forward_links.py::GraduationForwardLinksTests::test_case_8_spec_source`, 1 failure); (3) `xx7f5q` (`tools/gate_drop_audit.py::census` and `extract_close_info`): absent from `.aw/system/cutover/metastore-code.cutover.patch` and reads `blocks_release`, `work_kind`, and `## Workflow history` solely from markdown text, returning `candidates_checked: 0` on schema-2 repos (`tests/test_gate_drop_audit.py`, 7 failures; must wrap reads in `artifact_meta.ephemeral_if_uninitialized()` to preserve read-only guarantees). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/qh6a6q/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 12 modules of Batch U04.
3. E-03: Convert the remaining 11 modules of Batch U04.
4. E-04: Run the combined 23-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 12 Batch U04 modules"]
    E02 --> E03["E-03: Convert remaining 11 Batch U04 modules"]
    E03 --> E04["E-04: Run 23-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U04: owned by Orders 335 through 340 (`5chdxb` through `8ath4d`).
  - Carrier: 5chdxb
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U04 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 23-module Batch U04 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/qh6a6q/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/qh6a6q/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/qh6a6q/scratch HEAD` at `00fe630eb4f2a46bc06e3b3266ad5c33ff08a296`; `git -C .aw/state/qh6a6q/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch` exited 0; `BASE=$(git -C .aw/state/qh6a6q/scratch write-tree)` recorded `66e472363ee86e89d55b2593dae0426180c9e1d8` in F-01; `git -C .aw/state/qh6a6q/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exited 0.
  - Result: pass
- [ ] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-02 modules in `.aw/state/qh6a6q/scratch` showing 0 failures (exit 0).
  - Observed evidence: 11 of 12 E-02 modules pass with 0 failures (included in the 20-module passing run `348 passed in 52.94s`, exit 0); 1 test in `tests/test_find_prompts_lane_status.py` (`test_prompt_id6_rendered_for_existing_fixture_prompts`, 7 passed / 1 failed in module) fails (`AssertionError: Expected id6 '-' for not-executed, got 'prnot-'`) due to verified production bug `ktouce` in `agent_workflows/cli.py::_find_type_records`.
  - Result: blocked
- [ ] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 11 E-03 modules in `.aw/state/qh6a6q/scratch` showing 0 failures (exit 0).
  - Observed evidence: 9 of 11 E-03 modules pass with 0 failures (included in the 20-module passing run `348 passed in 52.94s`, exit 0); 2 modules are blocked by verified production bugs (included in the 3-module run `9 failed, 18 passed in 5.97s`, exit 1): `tests/test_graduation_forward_links.py::GraduationForwardLinksTests::test_case_8_spec_source` (`ValueError: unknown field 'graduated_to' for record type 'spec'`, bug `7zhf0k` in `agent_workflows/artifact_meta.py::TYPE_FIELDS["spec"]`) and 7 tests in `tests/test_gate_drop_audit.py` (`AssertionError: 0 != 1`, bug `xx7f5q` in `tools/gate_drop_audit.py::census` and `extract_close_info`).
  - Result: blocked
- [ ] V-04 validates E-04
  - Required evidence: paste the combined 23-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: 20 non-blocked Batch U04 modules: `348 passed in 52.94s` (exit 0). Combined 23-module Batch U04 unmarked run: `9 failed, 366 passed in 56.58s` (exit 1; all 9 failures are the 3 verified production bugs `ktouce`, `7zhf0k`, and `xx7f5q`). Full bare core gate in scratch (`python3 -m pytest --tb=line`): `3007 passed, 1 skipped, 11 warnings in 154.73s (0:02:34)` (0 core test failures; wall-time budget notice under host load 7.94 on 12 CPUs). F-02=`none` and F-03=`none` populated.
  - Result: blocked
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U04 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/qh6a6q/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit qh6a6q` output naming the commit hash.
  - Observed evidence: Partial work preserved on branch `aw/lane/qh6a6q`: regenerated `.aw/system/cutover/metastore-code.cutover.patch` (`270 files changed, 42236 insertions(+), 29228 deletions(-)`, including all 23 Batch U04 modules), removed `.aw/state/qh6a6q/scratch` (`git worktree list` shows only main and `aw/lane/qh6a6q`), guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` passed (`3 passed in 0.56s`), `git status --short` shows only `- Scope-Paths:` modified; awaiting maintainer decision on `prod-bugs-u04` before final completion of the 9 blocked tests.
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:g1hcns` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/qh6a6q/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit qh6a6q -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
