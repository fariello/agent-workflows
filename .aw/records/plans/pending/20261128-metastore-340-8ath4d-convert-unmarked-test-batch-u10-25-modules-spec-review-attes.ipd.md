# IPD: Convert unmarked test batch U10 (25 modules, spec-review-attestation through work-gate-severity) in cutover code patch

- Date: 2026-11-28
- Kind: child
- Concern: Follow-up backlog item `dx2zh7` tracks converting the unmarked tier of `make test-all` inside `.aw/system/cutover/metastore-code.cutover.patch` ahead of capstone plan `x1mmdp`. Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) classified all 1,370 unmarked failures across 233 modules and partitioned the 225 modules with class-(b) mechanical test-fixture failures (1,342 nodes) into ten bounded alphabetical batches U01 through U10 (Orders 331 through 340), sequenced after production-fix plans `3ekfua` (Order 329) and `m5z8h9` (Order 330). Batch U10 converts 25 test modules (109 class-(b) failures, `tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py`) under the shared conversion rules established by backlog item `ldfefd`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/8ath4d/scratch` with both cutover patches applied, sequenced after unmarked batch U09 (`0udx0g`, Order 339) and ahead of capstone plan `x1mmdp` (Order 257). Convert the 25 unmarked test modules assigned to Batch U10 in research report `6wh98r` Sections 3 and 4 (`tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py`) to post-cutover log-format fixtures and assertions under the shared conversion rules: replace `text_only=True` disk writes and literal legacy fixtures with `RecordBuilder(repo)`, stamp schema 2 via `RecordBuilder`, update inline-bullet assertions to `assert_field`/`assert_no_field` or `artifact_meta.read`, keep literal legacy inputs only where legacy parsing or the `m0001` metadata migration is the subject, and retire removed pre-cutover behavior only with spec `4sd62s` clause citations in Findings row F-02. In `tests/test_subtest_row_verdicts.py`, all 5 failures drive `tests/test_executed_transition_gate_e2e.py`, which prerequisite Batch U03 (`g1hcns`) already converted; verify all 5 pass and convert any remaining mechanical assertions. Preserve exported shared helpers imported by other suites (`_build_queue_for_selector`, `_make_test_repo`, and `_write_plan` in `tests/test_typed_queue_entries.py`, imported by already-passing `tests/test_failed_safely_live_writers.py` and `tests/test_manifest_entry_selectable.py`; and `REQUIRED_LEAVES` and `_capture_cli` in `tests/test_usage_refusal_agent_record.py`, imported by already-converted Batch U09 `0udx0g` module `tests/test_shared_flag_honored.py`), and preserve the existing `g45vyv` `INDEX.md`/`STATUS.md` retirement hunk already patched in `tests/test_specs_recursive_read.py`. Verify all 25 modules pass the unmarked tier (`-m 'not core and not slow and not livecorpus'`) with strict 0 failures (exit 0; `6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U10) and bare `python3 -m pytest --tb=line` passes with 0 core failures, then regenerate `.aw/system/cutover/metastore-code.cutover.patch`. If a genuinely new production log-awareness bug surfaces that reproduces on a minimal log-format fixture (a narrow, bounded defect where production code still assumes legacy markdown instead of log-backed metadata, without changing any public contract or architecture), you are pre-authorized by the maintainer (2026-11-30) to fix it directly inside the scratch worktree so the fix lands in `.aw/system/cutover/metastore-code.cutover.patch`, record the fix and its reproduction in Findings, add a focused regression test in scratch, and confirm the bare core suite passes with 0 failures; never weaken assertions, and stop and ask only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:0udx0g
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: followup
- Priority: high
- From-Backlog: dx2zh7
- Blocks-Release: next
- Set: metastore
- Order: 340
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 8ath4d
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-30 note (maintainer): Pre-authorized fixing narrow, verified cutover production log-awareness bugs directly inside the scratch worktree (packaged into .aw/system/cutover/metastore-code.cutover.patch with a targeted regression test and Findings entry) without parking for human permission.
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (Batch U10, 25 modules, 109 class-(b) nodes, backlog `dx2zh7`).

## Goal

Convert all 25 test modules in unmarked Batch U10 (`tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py`) inside `.aw/system/cutover/metastore-code.cutover.patch` so every unmarked test in these modules (`-m 'not core and not slow and not livecorpus'`) passes with strict 0 failures (exit 0; 0 unmarked live-repo refusals exist in Batch U10) and bare `python3 -m pytest --tb=line` stays at 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/8ath4d/scratch HEAD`. Inside `.aw/state/8ath4d/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/8ath4d/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$BASE`.
  - Execution state: pending

### Task group 2: convert Batch U10 unmarked test modules (scratch worktree only)

- [ ] E-02 Convert the first 13 modules of Batch U10 inside `.aw/state/8ath4d/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; preserve the existing `g45vyv` `INDEX.md`/`STATUS.md` retirement hunk already patched in `tests/test_specs_recursive_read.py`):
  1. `tests/test_spec_review_attestation.py` (3 class-(b) failures at baseline; total 3)
  2. `tests/test_spec_review_dispatch.py` (2 class-(b) failures at baseline; total 2)
  3. `tests/test_specs_date_containment.py` (2 class-(b) failures at baseline; total 2)
  4. `tests/test_specs_evidence_gate_parity.py` (5 class-(b) failures at baseline; total 5)
  5. `tests/test_specs_from_backlog.py` (8 class-(b) failures at baseline; total 8)
  6. `tests/test_specs_recursive_read.py` (1 class-(b) failure at baseline; total 1)
  7. `tests/test_specs_releases_descriptive_safety.py` (2 class-(b) failures at baseline; total 2)
  8. `tests/test_specs_releases_unsafe_field.py` (10 class-(b) failures at baseline; total 10)
  9. `tests/test_specs_set_adapter.py` (6 class-(b) failures at baseline; total 6)
  10. `tests/test_specs_set_gate_parity.py` (2 class-(b) failures at baseline; total 2)
  11. `tests/test_specs_status_dirs.py` (4 class-(b) failures at baseline; total 4)
  12. `tests/test_specs_verbs.py` (15 class-(b) failures at baseline; total 15)
  13. `tests/test_startup_preflight_perf_behavior.py` (3 class-(b) failures at baseline; total 3)
  - Depends on: E-01
  - Expected outcome: all unmarked tests in these 13 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U10), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: pending

- [ ] E-03 Convert the remaining 12 modules of Batch U10 inside `.aw/state/8ath4d/scratch` under the shared conversion rules (research report `6wh98r` Section 4 lists each module's baseline failure signature; in `tests/test_subtest_row_verdicts.py`, verify all 5 tests driving Batch U03's converted `tests/test_executed_transition_gate_e2e.py` pass and convert any remaining mechanical assertions; preserve `_build_queue_for_selector`, `_make_test_repo`, and `_write_plan` in `tests/test_typed_queue_entries.py` imported by already-passing `tests/test_failed_safely_live_writers.py` and `tests/test_manifest_entry_selectable.py`; and preserve `REQUIRED_LEAVES` and `_capture_cli` in `tests/test_usage_refusal_agent_record.py` imported by Batch U09 `0udx0g` module `tests/test_shared_flag_honored.py`):
  1. `tests/test_status_set_descriptive_safety.py` (5 class-(b) failures at baseline; total 5)
  2. `tests/test_status_set_metadata_region.py` (2 class-(b) failures at baseline; total 2)
  3. `tests/test_status_set_partial_batch.py` (14 class-(b) failures at baseline; total 14)
  4. `tests/test_subtest_row_verdicts.py` (5 class-(b) failures at baseline; total 5)
  5. `tests/test_suite_baseline_mode_gate.py` (2 class-(b) failures at baseline; total 2)
  6. `tests/test_support_section.py` (1 class-(b) failure at baseline; total 1)
  7. `tests/test_typed_queue_entries.py` (1 class-(b) failure at baseline; total 1)
  8. `tests/test_unmeasured_refusal_console.py` (2 class-(b) failures at baseline; total 2)
  9. `tests/test_usage_refusal_agent_record.py` (1 class-(b) failure at baseline; total 1)
  10. `tests/test_validator_nonsurveyable_dir.py` (3 class-(b) failures at baseline; total 3)
  11. `tests/test_verification_sendback.py` (8 class-(b) failures at baseline; total 8)
  12. `tests/test_work_gate_severity.py` (2 class-(b) failures at baseline; total 2)
  - Depends on: E-02
  - Expected outcome: all unmarked tests in these 12 modules pass with 0 failures (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`, exit 0; no unmarked live-repo refusals exist in Batch U10), and any rule-4 retirement cites its spec `4sd62s` clause for F-02.
  - Execution state: pending

- [ ] E-04 Run two verification commands inside `.aw/state/8ath4d/scratch`:
  1. Combined unmarked run across all 25 modules in Batch U10: `python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line tests/test_spec_review_attestation.py tests/test_spec_review_dispatch.py tests/test_specs_date_containment.py tests/test_specs_evidence_gate_parity.py tests/test_specs_from_backlog.py tests/test_specs_recursive_read.py tests/test_specs_releases_descriptive_safety.py tests/test_specs_releases_unsafe_field.py tests/test_specs_set_adapter.py tests/test_specs_set_gate_parity.py tests/test_specs_status_dirs.py tests/test_specs_verbs.py tests/test_startup_preflight_perf_behavior.py tests/test_status_set_descriptive_safety.py tests/test_status_set_metadata_region.py tests/test_status_set_partial_batch.py tests/test_subtest_row_verdicts.py tests/test_suite_baseline_mode_gate.py tests/test_support_section.py tests/test_typed_queue_entries.py tests/test_unmeasured_refusal_console.py tests/test_usage_refusal_agent_record.py tests/test_validator_nonsurveyable_dir.py tests/test_verification_sendback.py tests/test_work_gate_severity.py` (strict 0 failures, exit 0; research report `6wh98r` Section 1 lists 0 unmarked live-repo schema-1 refusal nodes in Batch U10).
  2. Full bare core gate (`python3 -m pytest --tb=line`), confirming 0 core failures (no regressions introduced across the `@pytest.mark.core` suite).
  Record any rule-4 retirements in F-02 (or `none`) and confirm F-03 is `none` (0 unmarked live-repo refusals in Batch U10).
  - Depends on: E-03
  - Expected outcome: Batch U10 reaches strict 0 unmarked failures (exit 0) and bare `python3 -m pytest --tb=line` remains at 0 core failures; F-02 and F-03 are populated (F-03 expected: `none`).
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/8ath4d/scratch add -A`) and write `git -C .aw/state/8ath4d/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/8ath4d/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits). Commit through `aw commit 8ath4d -- .aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier changes plus Batch U10; guard tests pass; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Module-by-module failure counts, dominant error signatures, and allowed live-repo refusal nodes are preserved in research report `6wh98r` (do not duplicate full per-node tables here).
- Shared conversion rules (from backlog `ldfefd` and executed batches `nv3upa`..`rvwuqc`): (1) replace removed Phase-B API calls with `artifact_meta.create` / `artifact_meta.append` keyed by `id6` or `tests.record_builder.assert_field` / `assert_no_field`; (2) rebuild on-disk bullet-format fixtures through `tests.record_builder.RecordBuilder(repo)` under the `89mtbl` F-02 `text_only` contract (which stamps `metadata_schema: 2` and avoids `FileExistsError` by updating existing logs via `artifact_meta.append` rather than calling `create` twice on the same path); (3) tests whose subject is legacy input keep literal legacy text and call `m0001`; (4) a test of removed pre-cutover behavior may be retired only with its spec `4sd62s` clause cited in F-02; (5) never weaken an assertion to hide a production bug.
- In `tests/test_subtest_row_verdicts.py`, all 5 failures drive `tests/test_executed_transition_gate_e2e.py`, which prerequisite Batch U03 (`g1hcns`) already converted; verify all 5 pass and convert any remaining mechanical assertions.
- Cross-module shared helper contracts, existing patch hunks, and tier markers: `tests/test_typed_queue_entries.py` exports `_build_queue_for_selector`, `_make_test_repo`, and `_write_plan` (imported by already-passing `tests/test_failed_safely_live_writers.py` and `tests/test_manifest_entry_selectable.py`), and `tests/test_usage_refusal_agent_record.py` exports `REQUIRED_LEAVES` and `_capture_cli` (imported by Batch U09 `0udx0g` module `tests/test_shared_flag_honored.py`); preserve their signatures and behavior during conversion. `tests/test_specs_recursive_read.py` already carries a `g45vyv` `INDEX.md`/`STATUS.md` retirement hunk in `.aw/system/cutover/metastore-code.cutover.patch`; preserve it when converting the remaining fixture write. None of the 25 Batch U10 modules carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`, and none reference `REPO_ROOT` (`6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U10).
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/8ath4d/scratch`. |
| F-02 | (written by E-04) | Conversion rule-4 retirements in Batch U10 with spec `4sd62s` clauses (or `none`). |
| F-03 | (written by E-04) | Allowed live-repository schema-1 refusals remaining in Batch U10 for `x1mmdp` F-03 (expected: `none`; `6wh98r` Section 1 lists 0 unmarked live-repo refusal nodes in Batch U10). |
| F-04 | Research report `6wh98r` Section 3 and Section 4 | Post-`rvwuqc` unmarked baseline for Batch U10: 25 modules (`tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py`), 109 class-(b) mechanical failure nodes. |
| F-05 | Static audit during `/plan-review` (all 25 U10 modules verified against `6wh98r` Sections 1, 3, and 4, orchestrator `63ib9r` `E-249`/`V-249`, prerequisite `0udx0g`, capstone `x1mmdp`, `.aw/system/cutover/metastore-code.cutover.patch`, and cross-test imports) | Verified all 25 module paths exist on disk and match `6wh98r` Section 4 (63 E-02 + 46 E-03 = 109 class-(b) nodes, 0 class-(a) unmarked live-repo refusals, 0 `REPO_ROOT` references, 0 `@pytest.mark.core`/`slow`/`livecorpus` markers); verified `tests/test_specs_releases_descriptive_safety.py` calls removed Phase-B `specs._render_new_spec`, `tests/test_subtest_row_verdicts.py` drives 5 tests from Batch U03's `tests/test_executed_transition_gate_e2e.py`, and `tests/test_specs_recursive_read.py` already carries a `g45vyv` retirement hunk in `.aw/system/cutover/metastore-code.cutover.patch`; and identified cross-module shared helper contracts in `tests/test_typed_queue_entries.py` (`tests/test_failed_safely_live_writers.py`, `tests/test_manifest_entry_selectable.py`) and `tests/test_usage_refusal_agent_record.py` (`tests/test_shared_flag_honored.py`). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/8ath4d/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Convert the first 13 modules of Batch U10.
3. E-03: Convert the remaining 12 modules of Batch U10.
4. E-04: Run the combined 25-module unmarked pytest check and the full bare `python3 -m pytest --tb=line` core gate (0 core failures); record F-02 and F-03.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Convert first 13 Batch U10 modules"]
    E02 --> E03["E-03: Convert remaining 12 Batch U10 modules"]
    E03 --> E04["E-04: Run 25-module unmarked check and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Fixing verified production and cutover parity defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): prerequisite Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Final exact-spelling verification, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Every module assigned to Batch U10 in research report `6wh98r` is converted in E-02 and E-03 and verified in E-04.

## Required tests / validation

- Unmarked pytest runs on the E-02 subset, E-03 subset, and full 25-module Batch U10 (`python3 -m pytest -o addopts="-n auto --dist=worksteal" -m 'not core and not slow and not livecorpus' --tb=line ...`) plus full bare core gate (`python3 -m pytest --tb=line`, 0 failures) in `.aw/state/8ath4d/scratch` (V-02, V-03, V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format and `artifact_meta` readers.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/8ath4d/scratch HEAD` command, both `git apply --index` commands exiting 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the unmarked pytest summary output covering all 13 E-02 modules in `.aw/state/8ath4d/scratch` showing 0 failures (exit 0).
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the unmarked pytest summary output covering all 12 E-03 modules in `.aw/state/8ath4d/scratch` showing 0 failures (exit 0).
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the combined 25-module unmarked pytest summary output showing 0 failures (exit 0), the full bare `python3 -m pytest --tb=line` summary line showing 0 core failures, and populated F-02 and F-03 rows (F-03 recording `none`).
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` showing the Batch U10 modules plus cumulative totals, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/8ath4d/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 8ath4d` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0udx0g` is satisfied; open questions: none open. Edit tests and any pre-authorized cutover production log-awareness fixes ONLY inside `.aw/state/8ath4d/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions; for a narrow, verified cutover production log-awareness bug that reproduces on a minimal log-format fixture without changing any public contract or architecture, you are pre-authorized by the maintainer (2026-11-30) to fix it inside `.aw/state/8ath4d/scratch` (packaging the fix into `.aw/system/cutover/metastore-code.cutover.patch`), add a targeted regression test, and record it in Findings rather than stopping to ask; stop and report only if a defect changes a public contract, requires a design choice, or breaks unrelated tests. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 8ath4d -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
