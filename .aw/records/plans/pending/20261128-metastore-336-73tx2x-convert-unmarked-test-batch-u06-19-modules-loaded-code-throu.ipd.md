# IPD: Convert unmarked test batch U06 (19 modules, loaded-code through orchestrator-shape-gate) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U06 converts 19 test modules (140 class-(b) failures, `tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/73tx2x/scratch` with both cutover patches applied, sequenced after unmarked batch U05 (`5chdxb`, Order 335) and ahead of unmarked batch U07 (`9zkk8s`, Order 337). Convert the 19 unmarked test modules assigned to Batch U06 in research report `6wh98r` Sections 3 and 4 (`tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. Preserve exported shared test helpers imported by other suites: `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` in `tests/test_oc_runipd.py` (imported by 19 test modules across earlier and later batches) and `_init_git_repo` and `_write_conforming_plan` in `tests/test_orchestrator_retirement.py` (imported by `tests/test_finalize_refusal_findings.py` in Batch U04 `qh6a6q`). In `tests/test_orchestrator_retirement.py`, 2 nodes (`MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` and `TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`) read live `REPO_ROOT` schema-1 records (`6wh98r` Section 1); keep those 2 live-repo nodes unmodified and record them in Findings row F-03 while converting all remaining 34 failing tests in that file (and all 10 E-02 modules reach strict 0 failures, exit 0). Verify all 19 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 non-live-repo failures (only those exact 2 allowed `REPO_ROOT` schema-1 refusal nodes failing) and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-336-73tx2x-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:5chdxb
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 336
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 73tx2x
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U06, 19 modules, 140 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 19 test modules in unmarked Batch U06 (`tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every non-live-repo unmarked test in these modules passes with 0 failures (leaving only the 2 allowed `REPO_ROOT` schema-1 refusal nodes in `tests/test_orchestrator_retirement.py`) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/73tx2x/scratch HEAD`. Inside `.aw/state/73tx2x/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/73tx2x/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U06 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 10 modules of Batch U06 inside `.aw/state/73tx2x/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` in `tests/test_oc_runipd.py` because 19 other test modules import them directly):
  1. `tests/test_loaded_code.py` (1 class-(b) failure at baseline; total 1)
  2. `tests/test_merge_conflict_sendback.py` (5 class-(b) failures at baseline; total 5)
  3. `tests/test_merge_gate_spec_anchors.py` (6 class-(b) failures at baseline; total 6)
  4. `tests/test_model_vocab.py` (2 class-(b) failures at baseline; total 2)
  5. `tests/test_mutation_result_facts.py` (7 class-(b) failures at baseline; total 7)
  6. `tests/test_nv_backend_args_climb.py` (4 class-(b) failures at baseline; total 4)
  7. `tests/test_oc_runipd.py` (45 class-(b) failures at baseline; total 45)
  8. `tests/test_orchestrator_child_retired.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_orchestrator_kind_derivation.py` (4 class-(b) failures at baseline; total 4)
  10. `tests/test_orchestrator_not_approved_reason.py` (7 class-(b) failures at baseline; total 7)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 10 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no live-repo refusals exist in E-02), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [ ] E-03 Convert the remaining 9 modules of Batch U06 inside `.aw/state/73tx2x/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; in `tests/test_orchestrator_retirement.py`, preserve `_init_git_repo` and `_write_conforming_plan` imported by `tests/test_finalize_refusal_findings.py` in Batch U04 `qh6a6q`, and keep the 2 allowed `REPO_ROOT` schema-1 refusal nodes `MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` and `TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants` unmodified):
  1. `tests/test_orchestrator_probe_quotes.py` (4 class-(b) failures at baseline; total 4)
  2. `tests/test_orchestrator_probe_scope.py` (1 class-(b) failure at baseline; total 1)
  3. `tests/test_orchestrator_readiness.py` (3 class-(b) failures at baseline; total 3)
  4. `tests/test_orchestrator_refusal_reason_translation.py` (2 class-(b) failures at baseline; total 2)
  5. `tests/test_orchestrator_retire_closes_backlog.py` (2 class-(b) failures at baseline; total 2)
  6. `tests/test_orchestrator_retirement.py` (34 class-(b) failures at baseline; total 36)
  7. `tests/test_orchestrator_row_grammar_source.py` (3 class-(b) failures at baseline; total 3)
  8. `tests/test_orchestrator_shape_composed.py` (3 class-(b) failures at baseline; total 3)
  9. `tests/test_orchestrator_shape_gate.py` (5 class-(b) failures at baseline; total 5)
  - Depends on: E-02
  - Expected outcome: all non-live-repo unmarked tests in these 9 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`; the only remaining failures are the 2 allowed `REPO_ROOT` schema-1 refusal nodes in `tests/test_orchestrator_retirement.py`), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: blocked
  - Execution note: 7 of 9 modules reach 0 non-live-repo failures; 2 tests (`tests/test_orchestrator_shape_gate.py::TheGateReportsEveryFindingAcrossEveryQueuedOrchestrator::test_queue_with_three_non_conforming_orchestrators_reports_all_findings_in_one_exit` and `tests/test_orchestrator_shape_composed.py::TestDistinguishableRefusalsAndMixedQueueOrdering::test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls`) are blocked by verified cutover production bug `lehth3` in `agent_workflows/runner_shared.py::enforce_orchestrator_shape_gate` (see F-06).

- [ ] E-04 Run two verification commands inside `.aw/state/73tx2x/scratch`:
  1. Combined unmarked run across all 19 modules in Batch U06: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_loaded_code.py tests/test_merge_conflict_sendback.py tests/test_merge_gate_spec_anchors.py tests/test_model_vocab.py tests/test_mutation_result_facts.py tests/test_nv_backend_args_climb.py tests/test_oc_runipd.py tests/test_orchestrator_child_retired.py tests/test_orchestrator_kind_derivation.py tests/test_orchestrator_not_approved_reason.py tests/test_orchestrator_probe_quotes.py tests/test_orchestrator_probe_scope.py tests/test_orchestrator_readiness.py tests/test_orchestrator_refusal_reason_translation.py tests/test_orchestrator_retire_closes_backlog.py tests/test_orchestrator_retirement.py tests/test_orchestrator_row_grammar_source.py tests/test_orchestrator_shape_composed.py tests/test_orchestrator_shape_gate.py` (0 non-live-repo failures; the only remaining `FAILED` nodes must be the 2 allowed `REPO_ROOT` schema-1 refusal nodes in `tests/test_orchestrator_retirement.py` listed in `6wh98r` Section 1: `MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` and `TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced across the `@pytest.mark.core` suite).
  Record any rule-4 retirements in F-02 (or `none`) and the 2 allowed live-repo refusal nodes in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U06 reaches 0 non-live-repo unmarked failures (only the 2 allowed `REPO_ROOT` schema-1 refusal nodes in `tests/test_orchestrator_retirement.py` fail) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: blocked
  - Execution note: Full bare core gate passed with 0 core test failures (`3014 passed, 1 skipped`), and F-02/F-03/F-06 are populated; combined 19-module unmarked run remains blocked on the 2 tests affected by `lehth3`.

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/73tx2x/scratch add -A`) and write `git -C .aw/state/73tx2x/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/73tx2x/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 73tx2x -- .aw/records/plans/pending/20261128-metastore-336-73tx2x-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U06; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: blocked
  - Execution note: Attempt 1 partial packaging preserved all 19 converted Batch U06 test modules (0 production edits) in `.aw/system/cutover/metastore-code.cutover.patch`, removed `.aw/state/73tx2x/scratch`, and passed `tests/test_metastore_cutover_code_patch.py` (`3 passed in 0.56s`); final packaging awaits resolution of `lehth3`.

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_orchestrator_retirement.py`, 2 nodes (`MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` and `TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`) read live `REPO_ROOT` schema-1 records (`6wh98r` Section 1); keep those 2 live-repo nodes unmodified and record them in F-03 while converting all remaining 34 failing tests in the file. No other Batch U06 module has live-repo refusals.
- Cross-module shared helper contracts: `tests/test_oc_runipd.py` exports `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` (imported across 19 other test modules spanning earlier batches U01..U05 and later suites), and `tests/test_orchestrator_retirement.py` exports `_init_git_repo` and `_write_conforming_plan` (imported by `tests/test_finalize_refusal_findings.py` in Batch U04 `qh6a6q`). Preserve their signatures and behavior during conversion. None of the 19 modules carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git -C .aw/state/73tx2x/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on `3b477349286e3400c9d0a8eb5f5a775013c2f3aa` | `2face11141b8a9999a886cca46917c7ade9f0b1a` |
| F-02 | Combined 19-module Batch U06 conversion audit in `.aw/state/73tx2x/scratch` | `none` |
| F-03 | Combined 19-module unmarked run in `.aw/state/73tx2x/scratch` (`3 failed, 381 passed in 68.30s`) | 1 allowed live-repository `REPO_ROOT` schema-1 refusal remains: `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` (`MetadataSchemaError: Repository metadata schema is 1 (current is 2); run aw migrate metadata before reading metadata.`). The second listed node (`tests/test_orchestrator_retirement.py::TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`) was kept unmodified and now passes on the switched tree because its `REPO_ROOT` lookup resolves by filename-set matching once `_write_plan` writes schema-2 temp fixtures. |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U06: 19 modules (`tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py`), 140 class-(b) mechanical failure nodes plus 2 class-(a) live-repo refusal nodes in `tests/test_orchestrator_retirement.py`. |
| F-05 | Static audit during `/plan-review` (all 19 U06 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-245`/`V-245`, prerequisite `5chdxb`, successor `9zkk8s`, and cross-test imports) | Verified all 19 module paths exist on disk and match `6wh98r` Section 4 (83 E-02 + 57 E-03 = 140 class-(b) nodes plus 2 class-(a) live-repo refusal nodes in `tests/test_orchestrator_retirement.py`, 0 `@pytest.mark.core`/`slow`/`livecorpus` markers), verified `REPO_ROOT` in `tests/test_oc_runipd.py` is `PYTHONPATH` only and `tests/test_orchestrator_shape_composed.py` reads raw plan markdown text without `artifact_meta`, and identified high-fanout cross-module helper contracts in `tests/test_oc_runipd.py` (19 importers) and `tests/test_orchestrator_retirement.py` (`tests/test_finalize_refusal_findings.py`). |
| F-06 | Minimal schema-2 reproduction in `.aw/state/73tx2x/scratch` and backlog item `lehth3` (commit `0396190288c13891b9549e13e029109166679c32`) | Verified cutover production log-awareness bug in `.aw/system/cutover/metastore-code.cutover.patch`: `agent_workflows/runner_shared.py::enforce_orchestrator_shape_gate` calls `_lint.orchestrator_row_conformance(target.text)` without loading metadata state or passing `doc=_lint.parse(target.text, state=st, path=target.path)`. Under metadata schema 2, `- Kind: orchestrator` is no longer in the markdown file (it lives in `.aw/records/meta/<id6>.jsonl` as `plan_role: "orchestrator"`), so `ipd_lint.orchestrator_row_conformance` parses `target.text` alone, sees `doc.meta_fields.get("Kind") != "orchestrator"`, and returns `OrchestratorRowResult(applies=False, conforming=True, ...)` for every schema-2 orchestrator, silently bypassing `IPD-S407`. Sibling callers `agent_workflows/ipd_lifecycle.py` and `agent_workflows/orchestrator_readiness.py` already pass a state-backed `doc=`. Minimal schema-2 reproduction on a `RecordBuilder` orchestrator with an untyped prose deliverable (`- [ ] E-01 Untyped prose deliverable`) returns `applies=False, conforming=True` instead of raising `DriverError`. Blocks two Batch U06 tests: `tests/test_orchestrator_shape_gate.py::TheGateReportsEveryFindingAcrossEveryQueuedOrchestrator::test_queue_with_three_non_conforming_orchestrators_reports_all_findings_in_one_exit` and `tests/test_orchestrator_shape_composed.py::TestDistinguishableRefusalsAndMixedQueueOrdering::test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls`. Production code was NOT edited in Attempt 1; escalated to maintainer via `lehth3` and Attempt 1 outcome question. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/73tx2x/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 10 modules of Batch U06.
3. E-03: Convert the remaining 9 modules of Batch U06.
4. E-04: Run the combined 19-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 10 Batch U06 modules"]
    E02 --> E03["E-03: Convert remaining 9 Batch U06 modules"]
    E03 --> E04["E-04: Run 19-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U06: owned by Orders 337 through 340 (`9zkk8s` through `8ath4d`).
  - Carrier: 9zkk8s
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U06 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 19-module Batch U06 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/73tx2x/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/73tx2x/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: Ran `git worktree add --detach .aw/state/73tx2x/scratch HEAD` at `3b477349286e3400c9d0a8eb5f5a775013c2f3aa`; `git -C .aw/state/73tx2x/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch` exited 0; `BASE=$(git -C .aw/state/73tx2x/scratch write-tree)` recorded `2face11141b8a9999a886cca46917c7ade9f0b1a` in F-01; `git -C .aw/state/73tx2x/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exited 0.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 10 E-02 modules in `.aw/state/73tx2x/scratch` showing 0 failures (exit 0).
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 10 E-02 modules in `.aw/state/73tx2x/scratch`: `256 passed in 45.94s` (exit 0, 0 failures; baseline was 83 failed, 173 passed). Preserved `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` in `tests/test_oc_runipd.py`.
  - Result: pass
- [ ] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output and `FAILED` lines covering all 9 E-03 modules in `.aw/state/73tx2x/scratch` proving 0 non-live-repo failures and that the only remaining `FAILED` nodes are `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` and `tests/test_orchestrator_retirement.py::TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line` across all 9 E-03 modules in `.aw/state/73tx2x/scratch`: `3 failed, 125 passed in 21.14s` (exit 1). `FAILED` nodes: `tests/test_orchestrator_shape_gate.py::TheGateReportsEveryFindingAcrossEveryQueuedOrchestrator::test_queue_with_three_non_conforming_orchestrators_reports_all_findings_in_one_exit` (`AssertionError: DriverError not raised`, blocked by verified cutover production bug `lehth3` in `agent_workflows/runner_shared.py::enforce_orchestrator_shape_gate`), `tests/test_orchestrator_shape_composed.py::TestDistinguishableRefusalsAndMixedQueueOrdering::test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls` (`AssertionError: DriverError not raised`, blocked by `lehth3`), and `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` (allowed `REPO_ROOT` schema-1 refusal). Preserved `_init_git_repo` and `_write_conforming_plan` in `tests/test_orchestrator_retirement.py` and verified Batch U04 importer `tests/test_finalize_refusal_findings.py` (`4 passed in 3.72s`).
  - Result: blocked
- [ ] V-04 validates E-04
  - Required evidence: paste the combined 19-module unmarked pytest summary output and `FAILED` lines proving 0 non-live-repo failures (only the 2 exact allowed `REPO_ROOT` schema-1 refusal nodes in `tests/test_orchestrator_retirement.py` fail), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: Combined 19-module Batch U06 unmarked run in `.aw/state/73tx2x/scratch`: `3 failed, 381 passed in 68.30s (0:01:08)` (exit 1), with `FAILED` nodes `tests/test_orchestrator_shape_gate.py::TheGateReportsEveryFindingAcrossEveryQueuedOrchestrator::test_queue_with_three_non_conforming_orchestrators_reports_all_findings_in_one_exit` (blocked by `lehth3`), `tests/test_orchestrator_shape_composed.py::TestDistinguishableRefusalsAndMixedQueueOrdering::test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls` (blocked by `lehth3`), and `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` (allowed `REPO_ROOT` schema-1 refusal). Full bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/73tx2x/scratch`: `3014 passed, 1 skipped, 11 warnings in 180.31s (0:03:00)` (0 core test failures; exit 1 only from the 30.00s core wall-time budget check under host 1-minute load average 8.46 on 12 CPUs). Populated F-02 (`none`), F-03, and F-06 (`lehth3`).
  - Result: blocked
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U06 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/73tx2x/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 73tx2x` output naming the commit hash.
  - Observed evidence: Attempt 1 partial packaging preserved all 19 converted Batch U06 test modules (with 0 production code edits) into `.aw/system/cutover/metastore-code.cutover.patch` (`git apply --stat` shows all 19 Batch U06 test modules and cumulative totals `312 files changed, 45770 insertions(+), 32304 deletions(-)`); removed `.aw/state/73tx2x/scratch` (`git worktree list` shows only primary checkout `main` and `.aw/worktrees/73tx2x`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` passed (`3 passed in 0.56s`); `git status --short` shows only `- Scope-Paths:` modified; awaiting maintainer decision on `lehth3` before final Attempt 2 verification and completion.
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:5chdxb` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/73tx2x/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 73tx2x -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
