# IPD: Convert unmarked test batch U02 (20 modules, backlog-close-evidence-plan-disposition through check-engine-metadata-region) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U02 converts 20 test modules (136 class-(b) failures, `tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/jyadvf/scratch` with both cutover patches applied, sequenced after unmarked batch U01 (`ucz8ng`, Order 331) and ahead of unmarked batch U03 (`g1hcns`, Order 333). Convert the 20 unmarked test modules assigned to Batch U02 in research report `6wh98r` Sections 3 and 4 (`tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or `m0001` migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in F-02. No live-repository `REPO_ROOT` schema-1 refusals exist in this batch (`6wh98r` Section 1), so every test across all 20 modules must pass with 0 failures (exit 0) on the switched tree. Verify all 20 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with 0 failures and bare `python3 -m pytest --tb=line` passes with 0 core failures (including mixed-tier core module `tests/test_backlog_metadata_duplicate_and_gate_summary.py`), then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture, do not weaken assertions or edit production code silently; stop and report it. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-332-jyadvf-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:ucz8ng
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 332
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: jyadvf

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-29 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: jyadvf verified (set metastore, attempt 1).
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U02, 20 modules, 136 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 20 test modules in unmarked Batch U02 (`tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules passes with 0 failures (exit 0) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/jyadvf/scratch HEAD`. Inside `.aw/state/jyadvf/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/jyadvf/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: performed

### Task group 2: convert Batch U02 unmarked test modules (scratch worktree only)

- [x] E-02 Convert the first 10 modules of Batch U02 inside `.aw/state/jyadvf/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; note `tests/test_backlog_metadata_duplicate_and_gate_summary.py` is a mixed-tier module carrying `@pytest.mark.core` tests that must stay green):
  1. `tests/test_backlog_close_evidence_plan_disposition.py` (25 class-(b) failures at baseline; total 25)
  2. `tests/test_backlog_close_host_label.py` (3 class-(b) failures at baseline; total 3)
  3. `tests/test_backlog_descriptive_safety.py` (1 class-(b) failures at baseline; total 1)
  4. `tests/test_backlog_duplicate_guard.py` (1 class-(b) failures at baseline; total 1)
  5. `tests/test_backlog_gate_follows_status.py` (18 class-(b) failures at baseline; total 18)
  6. `tests/test_backlog_history_dedup_parity.py` (6 class-(b) failures at baseline; total 6)
  7. `tests/test_backlog_history_empty_rule.py` (5 class-(b) failures at baseline; total 5)
  8. `tests/test_backlog_metadata_duplicate_and_gate_summary.py` (5 class-(b) failures at baseline; total 5)
  9. `tests/test_backlog_new_gate_vocabulary.py` (3 class-(b) failures at baseline; total 3)
  10. `tests/test_backlog_positional_close_gate.py` (23 class-(b) failures at baseline; total 23)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 10 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-03 Convert the remaining 10 modules of Batch U02 inside `.aw/state/jyadvf/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature):
  1. `tests/test_backlog_production.py` (15 class-(b) failures at baseline; total 15)
  2. `tests/test_backlog_set_adapter.py` (6 class-(b) failures at baseline; total 6)
  3. `tests/test_backlog_transition_authority.py` (8 class-(b) failures at baseline; total 8)
  4. `tests/test_backlog_transition_gate.py` (5 class-(b) failures at baseline; total 5)
  5. `tests/test_budget_only_combined_red_e2e.py` (3 class-(b) failures at baseline; total 3)
  6. `tests/test_carrier_finished_verification.py` (3 class-(b) failures at baseline; total 3)
  7. `tests/test_carrier_reverse_lookup.py` (2 class-(b) failures at baseline; total 2)
  8. `tests/test_carrier_ungated_rule.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_check_ci_local_parity.py` (1 class-(b) failures at baseline; total 1)
  10. `tests/test_check_engine_metadata_region.py` (1 class-(b) failures at baseline; total 1)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 10 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: performed

- [x] E-04 Run two verification commands inside `.aw/state/jyadvf/scratch`:
  1. Combined unmarked run across all 20 modules in Batch U02: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_backlog_close_evidence_plan_disposition.py tests/test_backlog_close_host_label.py tests/test_backlog_descriptive_safety.py tests/test_backlog_duplicate_guard.py tests/test_backlog_gate_follows_status.py tests/test_backlog_history_dedup_parity.py tests/test_backlog_history_empty_rule.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_backlog_new_gate_vocabulary.py tests/test_backlog_positional_close_gate.py tests/test_backlog_production.py tests/test_backlog_set_adapter.py tests/test_backlog_transition_authority.py tests/test_backlog_transition_gate.py tests/test_budget_only_combined_red_e2e.py tests/test_carrier_finished_verification.py tests/test_carrier_reverse_lookup.py tests/test_carrier_ungated_rule.py tests/test_check_ci_local_parity.py tests/test_check_engine_metadata_region.py` (0 failures, exit 0; no live-repository `REPO_ROOT` schema-1 refusals exist in Batch U02).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced into `@pytest.mark.core` tests inside mixed-tier module `tests/test_backlog_metadata_duplicate_and_gate_summary.py`).
  Record any rule-4 retirements in F-02 (or `none`) and `none` in F-03.
  - Depends on: E-03
  - Expected outcome: Batch U02 reaches 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/jyadvf/scratch add -A`) and write `git -C .aw/state/jyadvf/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/jyadvf/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit jyadvf -- .aw/records/plans/pending/20261128-metastore-332-jyadvf-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U02; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- No live-repository `REPO_ROOT` refusals exist in this batch (`6wh98r` Section 1); every failing test in these modules must reach 0 failures (exit 0) on the switched tree.
- One E-02 module (`tests/test_backlog_metadata_duplicate_and_gate_summary.py`) carries `@pytest.mark.core` tests alongside unmarked tests; preserve all passing core assertions.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 (`git -C .aw/state/jyadvf/scratch write-tree` after applying `.aw/system/cutover/metastore-docs.cutover.patch` on HEAD `8609dfade`) | `BASE=b95e0051e0b93929bde7afe89d9c021f1a509984` |
| F-02 | E-02/E-03/E-04 conversion audit across all 20 modules | `none` (zero rule-4 test retirements; pure legacy-text unit tests in `tests/test_backlog_history_empty_rule.py`, `tests/test_backlog_metadata_duplicate_and_gate_summary.py`, and `tests/test_check_engine_metadata_region.py` retained literal legacy inputs under rule 3; `tests/test_backlog_history_dedup_parity.py::test_f_sidecar_behavior_suppressed_call_adds_no_line` checks `.aw/records/meta/bk0001.jsonl` per spec `4sd62s` Sections 4.1-4.2). |
| F-03 | E-04 combined unmarked run in `.aw/state/jyadvf/scratch` | `none` (zero allowed live-repository `REPO_ROOT` schema-1 refusals in Batch U02). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U02: 20 modules (`tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py`), 136 class-(b) mechanical failure nodes. |
| F-05 | Post-patch static audit during `/plan-review` (all 20 U02 modules verified against `6wh98r` Sections 1 and 4, orchestrator `63ib9r` `E-241`/`V-241`, and successor `g1hcns`) | Verified all 20 module paths exist and match `6wh98r` Section 4 (90 E-02 + 46 E-03 = 136 class-(b) nodes, 0 live-repo refusals), confirmed `tests/test_backlog_metadata_duplicate_and_gate_summary.py` is a mixed-tier `@pytest.mark.core` module, and verified `tests/test_check_ci_local_parity.py` and `tests/test_check_engine_metadata_region.py` failures are class-(b) `text_only=True` / inline-text fixtures. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/jyadvf/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 10 modules of Batch U02.
3. E-03: Convert the remaining 10 modules of Batch U02.
4. E-04: Run the combined 20-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 10 Batch U02 modules"]
    E02 --> E03["E-03: Convert remaining 10 Batch U02 modules"]
    E03 --> E04["E-04: Run 20-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Remaining unmarked test batches after U02: owned by Orders 333 through 340 (`g1hcns` through `8ath4d`).
  - Carrier: g1hcns
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U02 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 20-module Batch U02 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/jyadvf/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/jyadvf/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence: `git worktree add --detach .aw/state/jyadvf/scratch HEAD && git -C .aw/state/jyadvf/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch && BASE=$(git -C .aw/state/jyadvf/scratch write-tree) && echo "BASE=$BASE" && git -C .aw/state/jyadvf/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch && echo "APPLY_CODE_OK"` exited 0: `Preparing worktree (detached HEAD 8609dfade)`, `BASE=b95e0051e0b93929bde7afe89d9c021f1a509984`, `APPLY_CODE_OK`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 10 E-02 modules in `.aw/state/jyadvf/scratch` showing 0 failures (exit 0).
  - Observed evidence: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_backlog_close_evidence_plan_disposition.py tests/test_backlog_close_host_label.py tests/test_backlog_descriptive_safety.py tests/test_backlog_duplicate_guard.py tests/test_backlog_gate_follows_status.py tests/test_backlog_history_dedup_parity.py tests/test_backlog_history_empty_rule.py tests/test_backlog_metadata_duplicate_and_gate_summary.py tests/test_backlog_new_gate_vocabulary.py tests/test_backlog_positional_close_gate.py` in `.aw/state/jyadvf/scratch` exited 0: `125 passed in 18.16s` (0 failures; 2 `@pytest.mark.core` tests in `tests/test_backlog_metadata_duplicate_and_gate_summary.py` separately verified `2 passed, 8 deselected in 0.22s` and included in V-04 bare core gate).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 10 E-03 modules in `.aw/state/jyadvf/scratch` showing 0 failures (exit 0).
  - Observed evidence: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_backlog_production.py tests/test_backlog_set_adapter.py tests/test_backlog_transition_authority.py tests/test_backlog_transition_gate.py tests/test_budget_only_combined_red_e2e.py tests/test_carrier_finished_verification.py tests/test_carrier_reverse_lookup.py tests/test_carrier_ungated_rule.py tests/test_check_ci_local_parity.py tests/test_check_engine_metadata_region.py` in `.aw/state/jyadvf/scratch` exited 0: `77 passed in 29.98s` (0 failures; `ruff check --select F` across all 20 converted modules: `All checks passed!`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the combined 20-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows.
  - Observed evidence: Combined 20-module unmarked run in `.aw/state/jyadvf/scratch` exited 0: `202 passed in 42.06s` (0 failures). Full bare core gate `python3 -m pytest --tb=line` in `.aw/state/jyadvf/scratch`: `3005 passed, 1 skipped, 11 warnings in 190.85s (0:03:10)` (0 core failures; budget-only wall-time notice under host load 9.28 on 12 CPUs). F-02 (`none`) and F-03 (`none`) populated.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U02 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/jyadvf/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit jyadvf` output naming the commit hash.
  - Observed evidence: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` from `BASE=b95e0051e0b93929bde7afe89d9c021f1a509984`; `git apply --stat` includes all 20 Batch U02 modules (`test_backlog_close_evidence_plan_disposition.py` through `test_check_engine_metadata_region.py`, cumulative `222 files changed, 37872 insertions(+), 24395 deletions(-)`); `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` exited 0 (`3 passed in 0.54s`: `test_check_refuses_a_patch_that_no_longer_applies PASSED`, `test_code_patch_applies_after_docs_patch PASSED`, `test_code_patch_touches_files PASSED`); `git worktree list` shows `.aw/state/jyadvf/scratch` removed; `git status --short` shows only `- Scope-Paths:` (`M .aw/system/cutover/metastore-code.cutover.patch` and this plan); committed via `aw commit jyadvf` (commit hash recorded in turn outcome JSON and execution report).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:ucz8ng` is satisfied; open questions: none open. Edit tests ONLY inside `.aw/state/jyadvf/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or silently edit production code outside scope (if a newly verified production bug reproduces on a log-format fixture, stop and report). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit jyadvf -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
