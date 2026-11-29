# IPD: Convert unmarked test batch U01 (16 modules, action-table-runner-parity through backlog-already-complete) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U01 converts 16 test modules (134 class-(b) failures, `tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/ucz8ng/scratch` with both cutover patches applied, sequenced after CLI/template parity plan `m5z8h9` (Order 330) and ahead of unmarked batch U02 (`jyadvf`, Order 332). Convert the 16 unmarked test modules assigned to Batch U01 in research report `6wh98r` Sections 3 and 4 (`tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or `m0001` migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in F-02. Two modules in this batch (`tests/test_attention.py` and `tests/test_attention_blind_spot.py`) each include 1 allowed live-repository `REPO_ROOT` schema-1 refusal node listed in research report `6wh98r` Section 1 (`test_name_grammar_agrees_with_naming_authority` and `test_live_repository_no_tree_drift`); keep those 2 live-repo nodes unmodified and record them in F-03 while converting every other failing test in the batch to 0 non-live-repo failures. Verify all 16 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 non-live-repo failures and bare `python3 -m pytest --tb=line` passes with 0 core failures (including mixed-tier core modules `tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py`), then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-331-ucz8ng-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261128-metastore-01-3odgzn-runner-plan-authoring-complete-log-state.backlog.md (Filed on aw/lane/ucz8ng during attempt 1 for blocking bug 3odgzn); .aw/records/backlog/open/20261128-metastore-01-wzkdha-runner-backlog-already-complete-release-gate-log.backlog.md (Filed on aw/lane/ucz8ng during attempt 1 for blocking bug wzkdha)
- Item-Dependencies: executed:m5z8h9
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 331
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: ucz8ng

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-29 executed (antigravity/gemini): Executed Batch U01 (all 16 modules at 0 non-live-repo failures; 3odgzn and wzkdha fixed in cutover patch per maintainer instruction). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261128-metastore-01-3odgzn-runner-plan-authoring-complete-log-state.backlog.md: Filed on aw/lane/ucz8ng during attempt 1 for blocking bug 3odgzn; out-of-scope .aw/records/backlog/open/20261128-metastore-01-wzkdha-runner-backlog-already-complete-release-gate-log.backlog.md: Filed on aw/lane/ucz8ng during attempt 1 for blocking bug wzkdha] [Scope attribution - 6 changed path(s) OUTSIDE Scope-Paths were DISREGARDED as not attributable to this execution (evidence: commit-cohesion), so no --scope-reason was demanded for them: .aw/records/backlog/done/20261117-lflu5y-01-lflu5y-fix-test-proposal-continuation-agy-oc.backlog.md, .aw/records/backlog/done/20261117-o2or8a-01-o2or8a-install-project-json-preview-and-staging.backlog.md, CHANGELOG.md, agent_workflows/agy_runipd.py, agent_workflows/runner_shared.py (... and 1 more; see disregarded_no_evidence_paths in the finalize evidence)]
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U01, 16 modules, 134 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 16 test modules in unmarked Batch U01 (`tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every non-live-repo unmarked test in these modules passes with 0 failures and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/ucz8ng/scratch HEAD`. Inside `.aw/state/ucz8ng/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/ucz8ng/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U01 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 8 modules of Batch U01 inside `.aw/state/ucz8ng/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; note `tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py` are mixed-tier modules carrying `@pytest.mark.core` tests that must stay green):
  1. `tests/test_action_table_runner_parity.py` (4 class-(b) failures at baseline; total 4)
  2. `tests/test_agent_commit_identity.py` (2 class-(b) failures at baseline; total 2)
  3. `tests/test_agy_runipd_cli.py` (12 class-(b) failures at baseline; total 12)
  4. `tests/test_agy_skip_permissions_default.py` (2 class-(b) failures at baseline; total 2)
  5. `tests/test_artifact_adopt.py` (1 class-(b) failures at baseline; total 1)
  6. `tests/test_artifact_group.py` (7 class-(b) failures at baseline; total 7)
  7. `tests/test_artifact_refs_rewrite.py` (12 class-(b) failures at baseline; total 12)
  8. `tests/test_artifact_rename.py` (1 class-(b) failures at baseline; total 1)
  - Depends on: E-01
  - Expected outcome: all non-live-repo unmarked tests in these 8 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 8 modules of Batch U01 inside `.aw/state/ucz8ng/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; keep the 2 allowed `REPO_ROOT` schema-1 refusal nodes from `6wh98r` Section 1 unmodified: `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` and `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`):
  1. `tests/test_attempt_lane_facts.py` (3 class-(b) failures at baseline; total 3)
  2. `tests/test_attempt_model_identity.py` (1 class-(b) failures at baseline; total 1)
  3. `tests/test_attention.py` (48 class-(b) failures at baseline; total 49)
  4. `tests/test_attention_blind_spot.py` (5 class-(b) failures at baseline; total 6)
  5. `tests/test_attention_degraded_item.py` (12 class-(b) failures at baseline; total 12)
  6. `tests/test_attention_excluded_tree_selector.py` (8 class-(b) failures at baseline; total 8)
  7. `tests/test_attention_output_safety.py` (3 class-(b) failures at baseline; total 3)
  8. `tests/test_backlog_already_complete.py` (13 class-(b) failures at baseline; total 13)
  - Depends on: E-02
  - Expected outcome: all non-live-repo unmarked tests in these 8 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, with at most the 2 exact allowed `REPO_ROOT` schema-1 refusal nodes failing), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/ucz8ng/scratch`:
  1. Combined unmarked run across all 16 modules in Batch U01: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_action_table_runner_parity.py tests/test_agent_commit_identity.py tests/test_agy_runipd_cli.py tests/test_agy_skip_permissions_default.py tests/test_artifact_adopt.py tests/test_artifact_group.py tests/test_artifact_refs_rewrite.py tests/test_artifact_rename.py tests/test_attempt_lane_facts.py tests/test_attempt_model_identity.py tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_degraded_item.py tests/test_attention_excluded_tree_selector.py tests/test_attention_output_safety.py tests/test_backlog_already_complete.py` (0 non-live-repo failures; the only allowed failures are the 2 `REPO_ROOT` schema-1 refusal nodes listed in `6wh98r` Section 1 and recorded in F-03: `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` and `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced into `@pytest.mark.core` tests inside mixed-tier modules).
  Record any rule-4 retirements in F-02 (or `none`) and the observed allowed live-repo refusals in F-03 (or `none`).
  - Depends on: E-03
  - Expected outcome: Batch U01 reaches 0 non-live-repo unmarked failures and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/ucz8ng/scratch add -A`) and write `git -C .aw/state/ucz8ng/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/ucz8ng/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit ucz8ng -- .aw/records/plans/pending/20261128-metastore-331-ucz8ng-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U01; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- Two modules in this batch (`tests/test_attention.py` and `tests/test_attention_blind_spot.py`) each include 1 allowed live-repository `REPO_ROOT` schema-1 refusal node listed in research report `6wh98r` Section 1 (`tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` and `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`); keep those 2 live-repo nodes unmodified and record them in F-03 while converting every other failing test in the batch to 0 non-live-repo failures.
- Two E-02 modules (`tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py`) carry `@pytest.mark.core` tests alongside unmarked tests; preserve all passing core assertions.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 (`git -C .aw/state/ucz8ng/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on rebased HEAD `303c42851`) | `BASE=f81daa64b215372c0ccde55e30a3c426219ccdf3` (initial attempt 1 on `3483c25e8` recorded `823143195bf20b0cd3d6f4fa4ff930ff043e9d25`) |
| F-02 | E-02/E-03/E-04 conversion audit across all 16 modules | `none` (zero rule-4 test retirements; pure legacy-text unit tests in `tests/test_attention.py::UnbulletedFrontmatterDetailTests` and `PlansIdWindowTests` retained literal legacy inputs under rule 3). |
| F-03 | E-03/E-04 combined unmarked run in `.aw/state/ucz8ng/scratch` | 2 allowed `REPO_ROOT` schema-1 refusal nodes from `6wh98r` Section 1 (unmodified): `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` and `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`. |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U01: 16 modules (`tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py`), 134 class-(b) mechanical failure nodes. |
| F-05 | Post-patch static audit during `/plan-review` (all 16 U01 modules verified against `6wh98r` Section 1 and Section 4, orchestrator `63ib9r` `E-240`/`V-240`, and successor `jyadvf`) | Verified all 16 module paths exist and match `6wh98r` Section 4 (41 E-02 nodes + 93 E-03 nodes = 134 class-(b) nodes plus 2 named `REPO_ROOT` schema-1 refusal nodes in `test_attention.py` and `test_attention_blind_spot.py`), confirmed `test_artifact_refs_rewrite.py` and `test_artifact_rename.py` are mixed-tier core modules, and verified `test_artifact_adopt.py` fails on pre-cutover `validate_frontmatter` assumptions (class-(b)). |
| F-06 | Maintainer-authorized fix for `3odgzn` inside `.aw/system/cutover/metastore-code.cutover.patch` (`agent_workflows/runner_shared.py::plan_authoring_complete` and `_consuming_actions_for`) | Fixed both `plan_authoring_complete` and `_consuming_actions_for` (with `repo=repo` passed from `preflight_dependency_findings`) to load log-backed `artifact_meta.State` via `_read_state_for_path` and pass `state=plan_state` to `ipd_authoring.authoring_placeholders_resolved`; all 4 previously failing tests in `tests/test_action_table_runner_parity.py` now pass (`ruff` and `mypy` clean). |
| F-07 | Maintainer-authorized fix for `wzkdha` inside `.aw/system/cutover/metastore-code.cutover.patch` (`agent_workflows/runner_shared.py::_close_already_complete_backlog_item`) | Fixed `_close_already_complete_backlog_item` to read `blocks_release` for both backlog item and carrier via `_read_state_for_path` (falling back to `check_engine._read_blocks_release` only when no log exists); `tests/test_backlog_already_complete.py::TestBacklogAlreadyCompleteIntegrationE05::test_case_g_gated_item_no_gate_on_carrier` now passes (`ruff` and `mypy` clean). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/ucz8ng/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 8 modules of Batch U01.
3. E-03: Convert the remaining 8 modules of Batch U01.
4. E-04: Run the combined 16-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 8 Batch U01 modules"]
    E02 --> E03["E-03: Convert remaining 8 Batch U01 modules"]
    E03 --> E04["E-04: Run 16-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U01: owned by Orders 332 through 340 (`jyadvf` through `8ath4d`).
  - Carrier: jyadvf
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U01 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 16-module Batch U01 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/ucz8ng/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/ucz8ng/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: `git worktree add --detach .aw/state/ucz8ng/scratch HEAD && git -C .aw/state/ucz8ng/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch && BASE=$(git -C .aw/state/ucz8ng/scratch write-tree) && echo "BASE=$BASE" && git -C .aw/state/ucz8ng/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch && echo "APPLY_CODE_OK"` exited 0: `Preparing worktree (detached HEAD 303c42851)`, `BASE=f81daa64b215372c0ccde55e30a3c426219ccdf3`, `APPLY_CODE_OK`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 8 E-02 modules in `.aw/state/ucz8ng/scratch` showing 0 non-live-repo failures.
  - Observed evidence: After fixing `3odgzn` (`plan_authoring_complete` and `_consuming_actions_for` in `agent_workflows/runner_shared.py`, `ruff` `All checks passed!`, `mypy` `Success: no issues found in 1 source file`), `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_action_table_runner_parity.py tests/test_agent_commit_identity.py tests/test_agy_runipd_cli.py tests/test_agy_skip_permissions_default.py tests/test_artifact_adopt.py tests/test_artifact_group.py tests/test_artifact_refs_rewrite.py tests/test_artifact_rename.py` exited 0: `162 passed in 18.68s` (0 failures).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output and any `FAILED` lines covering all 8 E-03 modules in `.aw/state/ucz8ng/scratch`, confirming 0 non-live-repo failures and that any remaining failures are strictly the 2 allowed `REPO_ROOT` schema-1 refusal nodes from `6wh98r` Section 1 (`test_name_grammar_agrees_with_naming_authority` and `test_live_repository_no_tree_drift`).
  - Observed evidence: After fixing `wzkdha` (`_close_already_complete_backlog_item` in `agent_workflows/runner_shared.py`), `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_attempt_lane_facts.py tests/test_attempt_model_identity.py tests/test_attention.py tests/test_attention_blind_spot.py tests/test_attention_degraded_item.py tests/test_attention_excluded_tree_selector.py tests/test_attention_output_safety.py tests/test_backlog_already_complete.py` returned: `2 failed, 152 passed in 26.12s`; `FAILED tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority`, `FAILED tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift` (both `MetadataSchemaError: Repository metadata schema is 1 (current is 2)`; 0 non-live-repo failures).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 16-module unmarked pytest summary output and any `FAILED` lines (confirming 0 non-live-repo failures and at most the 2 exact allowed `REPO_ROOT` refusal nodes from `6wh98r` Section 1), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: Combined 16-module unmarked run: `2 failed, 314 passed in 36.19s`; `FAILED tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift`, `FAILED tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` (both `MetadataSchemaError`; 0 non-live-repo failures). Full bare core gate `python3 -m pytest --tb=line` in `.aw/state/ucz8ng/scratch`: `3005 passed, 1 skipped, 11 warnings in 176.00s (0:02:56)` (0 core failures). F-02 (`none`) and F-03 (2 allowed `REPO_ROOT` refusal nodes) populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U01 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/ucz8ng/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit ucz8ng` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` (`git apply --stat`: `agent_workflows/runner_shared.py | 1371 ++++++--`, `tests/test_backlog_already_complete.py | 216 +`, cumulative `202 files changed, 36354 insertions(+), 22813 deletions(-)`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` exited 0 (`3 passed in 0.59s`: `test_check_refuses_a_patch_that_no_longer_applies PASSED`, `test_code_patch_touches_files PASSED`, `test_code_patch_applies_after_docs_patch PASSED`); `git worktree list` shows `.aw/state/ucz8ng/scratch` removed; `git status --short` shows only `- Scope-Paths:` (`M .aw/system/cutover/metastore-code.cutover.patch` and this plan); committed via `aw commit ucz8ng`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:m5z8h9` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/ucz8ng/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit ucz8ng -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
