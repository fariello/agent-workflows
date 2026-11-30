# IPD: Convert unmarked test batch U09 (22 modules, runner-active-conflict through spec-production) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U09 converts 22 test modules (141 class-(b) failures, `tests/test_runner_active_conflict.py` through `tests/test_spec_production.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/0udx0g/scratch` with both cutover patches applied, sequenced after unmarked batch U08 (`q0vo0y`, Order 338) and ahead of unmarked batch U10 (`8ath4d`, Order 340). Convert the 22 unmarked test modules assigned to Batch U09 in research report `6wh98r` Sections 3 and 4 (`tests/test_runner_active_conflict.py` through `tests/test_spec_production.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. In `tests/test_runner_resume_clears_stop.py`, all 3 failures occur solely because managed runner lanes export `AW_INVOCATION_START_WALL` predating the test's 60-second backdated stop file (passes 13/13 under clean env); strip `AW_INVOCATION_START_WALL` across all 7 `env_manual` environment setups so every test in the file is hermetic inside runner lanes. Preserve exported shared helpers `_write_conforming_plan` and `_write_spec` in `tests/test_spec_production.py` (imported by already-converted Batch U07 `9zkk8s` module `tests/test_production_baseline_same_commit.py`). Verify all 22 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with strict 0 failures (exit 0; `6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U09) and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture (a narrow, bounded defect where production code still assumes legacy markdown instead of log-backed metadata, without changing any public contract or architecture), you are pre-authorized by the maintainer (2026-11-30) to fix it directly inside the scratch worktree so the fix lands in `.aw/system/cutover/metastore-code.cutover.patch`, record the fix and its reproduction in Findings, add a focused regression test in scratch, and confirm the bare core suite passes with 0 failures; never weaken assertions, and stop and ask only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-339-0udx0g-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:q0vo0y
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 339
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 0udx0g

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 0udx0g verified (set metastore, attempt 1).
- 2026-11-30 note (maintainer): Pre-authorized fixing narrow, verified cutover production log-awareness bugs directly inside the scratch worktree (packaged into .aw/system/cutover/metastore-code.cutover.patch with a targeted regression test and Findings entry) without parking for human permission.
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U09, 22 modules, 141 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 22 test modules in unmarked Batch U09 (`tests/test_runner_active_conflict.py` through `tests/test_spec_production.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules (`-m 'not core and not slow and not livecorpus'`) passes with strict 0 failures (exit 0; 0 unmarked live-repo refusals exist in Batch U09) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/0udx0g/scratch HEAD`. Inside `.aw/state/0udx0g/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/0udx0g/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U09 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 11 modules of Batch U09 inside `.aw/state/0udx0g/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; in `tests/test_runner_resume_clears_stop.py`, strip `AW_INVOCATION_START_WALL` across all 7 `env_manual` environment setups so every test is hermetic inside managed runner lanes):
  1. `tests/test_runner_active_conflict.py` (1 class-(b) failure at baseline; total 1)
  2. `tests/test_runner_backlog_close_behavior.py` (17 class-(b) failures at baseline; total 17)
  3. `tests/test_runner_fallback_bindings.py` (2 class-(b) failures at baseline; total 2)
  4. `tests/test_runner_fullauto_and_sweep_fixes.py` (2 class-(b) failures at baseline; total 2)
  5. `tests/test_runner_resume_clears_stop.py` (3 class-(b) failures at baseline; total 3)
  6. `tests/test_runner_startup_timings.py` (2 class-(b) failures at baseline; total 2)
  7. `tests/test_scaffold_history_clock.py` (8 class-(b) failures at baseline; total 8)
  8. `tests/test_scope_drift_lane_resolution.py` (3 class-(b) failures at baseline; total 3)
  9. `tests/test_scope_exceeded.py` (2 class-(b) failures at baseline; total 2)
  10. `tests/test_scope_path_target_stale.py` (20 class-(b) failures at baseline; total 20)
  11. `tests/test_scope_paths_status_agnostic.py` (4 class-(b) failures at baseline; total 4)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 11 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U09), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 11 modules of Batch U09 inside `.aw/state/0udx0g/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve `_write_conforming_plan` and `_write_spec` in `tests/test_spec_production.py` because already-converted Batch U07 `9zkk8s` module `tests/test_production_baseline_same_commit.py` imports them directly):
  1. `tests/test_selector_echo_sanitization.py` (7 class-(b) failures at baseline; total 7)
  2. `tests/test_selector_precedence_outcomes.py` (1 class-(b) failure at baseline; total 1)
  3. `tests/test_selector_scan_once.py` (1 class-(b) failure at baseline; total 1)
  4. `tests/test_set_dispatch_dedup.py` (10 class-(b) failures at baseline; total 10)
  5. `tests/test_set_dispatch_parity.py` (35 class-(b) failures at baseline; total 35)
  6. `tests/test_set_refuses_review_record.py` (1 class-(b) failure at baseline; total 1)
  7. `tests/test_severity_truth_surfaces.py` (1 class-(b) failure at baseline; total 1)
  8. `tests/test_shared_flag_honored.py` (1 class-(b) failure at baseline; total 1)
  9. `tests/test_spec_citation_anchors.py` (7 class-(b) failures at baseline; total 7)
  10. `tests/test_spec_edit_ack_gate.py` (6 class-(b) failures at baseline; total 6)
  11. `tests/test_spec_production.py` (7 class-(b) failures at baseline; total 7)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 11 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U09), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/0udx0g/scratch`:
  1. Combined unmarked run across all 22 modules in Batch U09: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_runner_active_conflict.py tests/test_runner_backlog_close_behavior.py tests/test_runner_fallback_bindings.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_resume_clears_stop.py tests/test_runner_startup_timings.py tests/test_scaffold_history_clock.py tests/test_scope_drift_lane_resolution.py tests/test_scope_exceeded.py tests/test_scope_path_target_stale.py tests/test_scope_paths_status_agnostic.py tests/test_selector_echo_sanitization.py tests/test_selector_precedence_outcomes.py tests/test_selector_scan_once.py tests/test_set_dispatch_dedup.py tests/test_set_dispatch_parity.py tests/test_set_refuses_review_record.py tests/test_severity_truth_surfaces.py tests/test_shared_flag_honored.py tests/test_spec_citation_anchors.py tests/test_spec_edit_ack_gate.py tests/test_spec_production.py` (strict 0 failures, exit 0; research report `6wh98r` Section 1 lists 0 unmarked live-repo schema-1 refusal nodes in Batch U09).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced across the `@pytest.mark.core` suite).
  Record any rule-4 retirements in F-02 (or `none`) and confirm F-03 is `none` (0 unmarked live-repo refusals in Batch U09).
  - Depends on: E-03
  - Expected outcome: Batch U09 reaches strict 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated (F-03 expected: `none`).
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/0udx0g/scratch add -A`) and write `git -C .aw/state/0udx0g/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/0udx0g/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 0udx0g -- .aw/records/plans/pending/20261128-metastore-339-0udx0g-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U09; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_runner_resume_clears_stop.py`, all 3 failures occur solely because managed runner lanes export `AW_INVOCATION_START_WALL` predating the test's 60-second backdated stop file (passes 13/13 under clean env); strip `AW_INVOCATION_START_WALL` across all 7 `env_manual` environment setups so every test in the module is hermetic inside runner lanes.
- Cross-module shared helper contracts and tier markers: `tests/test_spec_production.py` exports `_write_conforming_plan` and `_write_spec` (imported by already-converted Batch U07 `9zkk8s` module `tests/test_production_baseline_same_commit.py`); preserve their signatures and behavior during conversion. None of the 22 Batch U09 modules carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`, and `6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U09 (`REPO_ROOT` in `tests/test_runner_backlog_close_behavior.py` is passed only to `_SIGNAL_SCRIPT`).
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/0udx0g/scratch` (E-01) | `6dd27f1460f579072332889d0d325a9a84d3cef7` |
| F-02 | Batch U09 conversion audit across all 22 modules (E-02, E-03, E-04) | `none` (0 rule-4 test retirements; all 22 modules retained full behavioral coverage). |
| F-03 | Combined 22-module unmarked sweep in `.aw/state/0udx0g/scratch` (E-04) | `none` (0 unmarked live-repository schema-1 refusals in Batch U09). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U09: 22 modules (`tests/test_runner_active_conflict.py` through `tests/test_spec_production.py`), 141 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 22 U09 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-248`/`V-248`, prerequisite `q0vo0y`, successor `8ath4d`, `.aw/system/cutover/metastore-code.cutover.patch`, and cross-test imports) | Verified all 22 module paths exist on disk and match `6wh98r` Section 4 (64 E-02 + 77 E-03 = 141 class-(b) nodes, 0 class-(a) unmarked live-repo refusals, 0 `@pytest.mark.core`/`slow`/`livecorpus` markers); verified `REPO_ROOT` in `tests/test_runner_backlog_close_behavior.py` is passed only to `_SIGNAL_SCRIPT`; verified `tests/test_runner_resume_clears_stop.py` constructs `env_manual` stripping only `AW_DRIVER_RESTART` in 7 test methods; and identified cross-module shared helpers `_write_conforming_plan` and `_write_spec` in `tests/test_spec_production.py` imported by `tests/test_production_baseline_same_commit.py` (Batch U07 `9zkk8s`). |
| F-06 | Pre-authorized cutover production log-awareness fixes applied inside `.aw/state/0udx0g/scratch` (2026-11-30 maintainer note) and packaged into `.aw/system/cutover/metastore-code.cutover.patch`; verified by `mypy` (`Success: no issues found in 3 source files`), `ruff check --select F811,F821` (`All checks passed!`), targeted regression tests, combined 22-module unmarked sweep (`574 passed`), and bare core gate (`3014 passed, 1 skipped, 0 failed`) | Fixed three narrow cutover log-awareness defects reproduced on log-format fixtures: (1) `agent_workflows/runner_shared.py::commit_backlog_close` scanned only `<records>/backlog` and `.agents/backlog` via `git status --porcelain -uall`, omitting `<records>/meta` so `aw backlog set <id6> --status done` left `.aw/records/meta/<id6>.jsonl` unstaged and dirty on `main`; appended `f"{rel_rec}/meta"` to `possible_roots` (the existing `item_id6 in Path(candidate).name` filter scopes staging strictly to `<id6>.jsonl`), pinned by `tests/test_runner_backlog_close_behavior.py::TestClosesEndToEnd::test_the_move_is_committed_path_scoped_and_leaves_the_tree_clean` and `test_a_coworkers_other_backlog_item_is_never_swept_in`. (2) `agent_workflows/orchestrator_readiness.py::run_coverage` ignored `args.dir` and only checked `project_context.record_owner_root(cand_p)` (which returns `None` for in-repo `.aw/records/` files), falling back to CWD instead of the target file's repository so log-backed `plan_role: orchestrator` in `<target_repo>/.aw/records/meta/<id6>.jsonl` was missed from outside that repo; honored `args.dir` first and fell back to the nearest ancestor containing `.aw/records` for explicit existing file targets before CWD, pinned by `tests/test_shared_flag_honored.py::test_ipd_coverage_fields_branch_behavior`. (3) `agent_workflows/backlog.py::run_set` always resolved `repo_root` via `resolve_verb_repo_root(getattr(args, "dir", None))` without deriving the repository root from an explicit existing file target when `--dir` is omitted (unlike `agent_workflows/specs.py::run_set`), causing `artifact_meta.stored_path` to raise `ValueError` from an unrelated CWD; matched `specs.run_set` by calling `artifact_core.repo_root_of(Path(sel))` when `--dir` is omitted and the target path exists, pinned by `tests/test_set_dispatch_parity.py::TestSetEntryConvergence::test_case_c_unrelated_cwd_absolute_path_selector`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/0udx0g/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 11 modules of Batch U09.
3. E-03: Convert the remaining 11 modules of Batch U09.
4. E-04: Run the combined 22-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 11 Batch U09 modules"]
    E02 --> E03["E-03: Convert remaining 11 Batch U09 modules"]
    E03 --> E04["E-04: Run 22-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batch after U09: owned by Order 340 (`8ath4d`).
  - Carrier: 8ath4d
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U09 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 22-module Batch U09 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/0udx0g/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/0udx0g/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/0udx0g/scratch HEAD` at `14bc719ab38f8c6718e4feba6dbe631b7ce49eea` (exit 0); inside `.aw/state/0udx0g/scratch`, ran `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` (exit 0), recorded `BASE=$(git write-tree)` = `6dd27f1460f579072332889d0d325a9a84d3cef7` in F-01, and ran `git apply --index .aw/system/cutover/metastore-code.cutover.patch` (exit 0).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 11 E-02 modules in `.aw/state/0udx0g/scratch` showing 0 failures (exit 0).
  - Observed evidence: `(cd .aw/state/0udx0g/scratch && python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_runner_active_conflict.py tests/test_runner_backlog_close_behavior.py tests/test_runner_fallback_bindings.py tests/test_runner_fullauto_and_sweep_fixes.py tests/test_runner_resume_clears_stop.py tests/test_runner_startup_timings.py tests/test_scaffold_history_clock.py tests/test_scope_drift_lane_resolution.py tests/test_scope_exceeded.py tests/test_scope_path_target_stale.py tests/test_scope_paths_status_agnostic.py)` (`--randomly-seed=3145299300`) -> exit 0: `152 passed in 24.04s` (0 failures; baseline was `61 failed, 91 passed`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 11 E-03 modules in `.aw/state/0udx0g/scratch` showing 0 failures (exit 0).
  - Observed evidence: `(cd .aw/state/0udx0g/scratch && python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_selector_echo_sanitization.py tests/test_selector_precedence_outcomes.py tests/test_selector_scan_once.py tests/test_set_dispatch_dedup.py tests/test_set_dispatch_parity.py tests/test_set_refuses_review_record.py tests/test_severity_truth_surfaces.py tests/test_shared_flag_honored.py tests/test_spec_citation_anchors.py tests/test_spec_edit_ack_gate.py tests/test_spec_production.py)` (`--randomly-seed=2201941173`) -> exit 0: `422 passed in 46.11s` (0 failures). Cross-module helper importer `tests/test_production_baseline_same_commit.py` (`--randomly-seed=2483879934`) -> exit 0: `4 passed in 19.42s`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 22-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows (F-03 recording `none`).
  - Observed evidence: (1) Combined 22-module unmarked sweep in `.aw/state/0udx0g/scratch` (`--randomly-seed=3726496450`) -> exit 0: `574 passed in 68.64s (0:01:08)` (strict 0 failures). (2) Full bare core gate in `.aw/state/0udx0g/scratch` (`python3 -m pytest --tb=line`): `3014 passed, 1 skipped, 11 warnings in 144.93s (0:02:24)` (0 core failures; wall-time budget advisory only due to host 1-minute load average 10.92 on 12 CPUs). (3) `ruff check --select F811,F821` across all 22 test modules and 3 touched production files: `All checks passed!`; `mypy agent_workflows/backlog.py agent_workflows/orchestrator_readiness.py agent_workflows/runner_shared.py`: `Success: no issues found in 3 source files`. (4) Findings F-02 (`none`), F-03 (`none`), and F-06 (3 pre-authorized cutover log-awareness fixes) populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U09 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/0udx0g/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 0udx0g` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` from base tree `6dd27f1460f579072332889d0d325a9a84d3cef7`; `git apply --stat` shows all 22 Batch U09 modules (`test_runner_active_conflict.py` through `test_spec_production.py`) plus `agent_workflows/backlog.py`, `agent_workflows/orchestrator_readiness.py`, and `agent_workflows/runner_shared.py`, with cumulative total `381 files changed, 50316 insertions(+), 36146 deletions(-)`. Removed `.aw/state/0udx0g/scratch`; `git worktree list` shows only main checkout (`14bc719ab [main]`) and lane worktree (`14bc719ab [aw/lane/0udx0g]`). Guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` (`--randomly-seed=4265175828`): `test_code_patch_applies_after_docs_patch PASSED`, `test_check_refuses_a_patch_that_no_longer_applies PASSED`, `test_code_patch_touches_files PASSED` (`3 passed in 0.62s`, exit 0). `git status --short` confirms only `- Scope-Paths:` modified (`.aw/system/cutover/metastore-code.cutover.patch` and this plan). Path-scoped commit created via `aw commit 0udx0g -- .aw/records/plans/pending/20261128-metastore-339-0udx0g-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md .aw/system/cutover/metastore-code.cutover.patch` (commit hash recorded in lane outcome JSON and execution report; not pushed).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:q0vo0y` is satisfied; open questions: none open. Edit tests and any pre-authorized cutover production log-awareness fixes ONLY inside `.aw/state/0udx0g/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions; for a narrow, verified cutover production log-awareness bug that reproduces on a minimal log-format fixture without changing any public contract or architecture, you are pre-authorized by the maintainer (2026-11-30) to fix it inside `.aw/state/0udx0g/scratch` (packaging the fix into `.aw/system/cutover/metastore-code.cutover.patch`), add a targeted regression test, and record it in Findings rather than stopping to ask; stop and report only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 0udx0g -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
