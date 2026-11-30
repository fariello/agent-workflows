# IPD: Add the log-format test builder switch to the cutover code patch

- Date: 2026-11-09
- Kind: child
- Concern: `cxxmyv` E-07 switched the shared test record builder and the field assertion helper to the log format inside the attended cutover turn. On `main` before the cutover that switch would make the suite test a format `main` does not use, so it belongs in the one cutover commit (spec `4sd62s` 5.2, C10a); it can be prepared as part of the inert cumulative code patch (round-3 split, research `nj8zdp`).
- Scope: In an isolated scratch worktree `.aw/state/x1mmdp/scratch` with both cutover patches applied (after the split children `hdwqex`, `89mtbl`, the prerequisite production-fix children `fljn9b`, `szykgd`, `otin36`, `p109wy`, `q6fiws`, `j1f454`, `lec341`, `3e0vfy`, `6cltab`, `ztvubn`, `639g02`, `0lt393`, the test-conversion batch children `nv3upa`, `cugg3w`, `psm9ac`, `x8id25`, `e0g2gt`, `qi0kl6`, `x3mig6`, `pxg4li`, `rvwuqc`, and the unmarked-tier triage child `goesob` plus its follow-on batches have switched the builder, fixed production log-awareness and cutover defects, and converted the failing test modules), verify and settle every `setter-byte, exact spelling` row across `iog3cw` F-28, `rdg0qv` F-29, and `w13bkp` F-31, verify the literal-input legacy tests point at `m0001`, settle the `tests/fixtures/review-pilot/plans/` corpus and `tests/test_review_pilot.py`, pass the deferred slow integration suite `tests/test_record_builder_slow.py` (deferred from `89mtbl` OQ-01), run both the bare core gate and `make test-all` to assemble the authoritative final refusal list in F-03, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. The builder switch (former E-02) moved to `89mtbl`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261130-xv1teq-01-xv1teq-fix-main-regression-from-05e11968a-in-tests-test-r.backlog.md (defect-report backlog carrier xv1teq filed per runner prompt auto-reconciled by aw agy run)
- Item-Dependencies: executed:0lt393, executed:0udx0g, executed:1ajqaa, executed:3e0vfy, executed:3ekfua, executed:5chdxb, executed:639g02, executed:6cltab, executed:73tx2x, executed:87rvs2, executed:89mtbl, executed:8ath4d, executed:90iqr1, executed:9zkk8s, executed:aqc3m6, executed:clors0, executed:cugg3w, executed:dcerjg, executed:e0g2gt, executed:fljn9b, executed:g1hcns, executed:g45vyv, executed:g5hpbb, executed:goesob, executed:hdwqex, executed:iog3cw, executed:j1f454, executed:jyadvf, executed:lec341, executed:m5z8h9, executed:nv3upa, executed:otin36, executed:p109wy, executed:psm9ac, executed:pxg4li, executed:q0vo0y, executed:q6fiws, executed:qh6a6q, executed:qi0kl6, executed:rdg0qv, executed:rvwuqc, executed:szykgd, executed:ucz8ng, executed:w13bkp, executed:x3mig6, executed:x8id25, executed:ya4ee4, executed:zgyna1, executed:ztvubn
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: feature
- Priority: high
- Blocks-Release: next
- Set: metastore
- Order: 257
- Highest E allocated: 05
- Author: opencode its_direct/pt3-claude-opus-5.5-1m-us
- Id: x1mmdp

## Workflow history
- 2026-11-30 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: x1mmdp verified (set metastore, attempt 1). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261130-xv1teq-01-xv1teq-fix-main-regression-from-05e11968a-in-tests-test-r.backlog.md: defect-report backlog carrier xv1teq filed per runner prompt (auto-reconciled by aw agy run)]
- 2026-11-28 note (antigravity/gemini): goesob E-05 (research 6wh98r) authored follow-on Orders 329-340 ahead of x1mmdp: 3ekfua (H1: fix mquirg, vmkwi7, jxfxhu, 0dfbki, 1aoth6), m5z8h9 (H2: fix 876ozw, uxbs0h, 65mw7f), and unmarked conversion batches U01-U10 (ucz8ng, jyadvf, g1hcns, qh6a6q, 5chdxb, 73tx2x, 9zkk8s, q0vo0y, 0udx0g, 8ath4d) covering all 225 class-(b) modules (1,342 nodes); added executed:<id6> edges to x1mmdp and E-238..E-249 to 63ib9r.
- 2026-11-28 note (antigravity/gemini): run run-20261128T034644Z-479405 attempt 2: per maintainer Option 3 answer to 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split, resolved OQ-02 and authored prerequisite Orders 325-328 ahead of x1mmdp: 0lt393 (fix ysg51c, xozued, tceuo7, do9t8w), pxg4li (missed core batch G1: 4 lint/dependency modules), rvwuqc (missed core batch G2: 11 remaining core modules + 2 slow modules for 0 core failures), and goesob (chunked unmarked failure-class triage and follow-on batch plan authoring); updated x1mmdp and 63ib9r dependencies; code patch unchanged.
- 2026-11-28 note (antigravity/gemini): run run-20261128T034644Z-479405 attempt 1 performed E-01 (V-01 pass, base tree 135a42d3a9c62e399a9c409a69bce5e549ac22ac), audited E-03 (test_backlog.py and test_spec_id6_filenames.py passed 66/66; m0001 imports verified; 4 rdg0qv rows remain in test_plan_priority_required.py) and tests/test_record_builder_slow.py (7/7 pass), and blocked at E-04: three-tier census found 1482 real failures across 253 modules (73 core across 15 missed modules, 1387 unmarked across 234 never-censused modules, 22 slow/livecorpus across 10 modules including 11 live-repo refusals) plus 4 production/docs-patch defects (ysg51c, xozued, tceuo7, do9t8w) and follow-up dx2zh7; OQ-02 opened; code patch unchanged.
- 2026-11-27 same-status (aw set): Add prerequisite Orders 323 (ztvubn) and 324 (639g02) ahead of x1mmdp
- 2026-11-27 note (antigravity/gemini): added Order 322 prerequisite 6cltab (CLI creator log fields 0b3ynm and aw find bare-repo context 2etrjf) and adopted deferred slow integration test tests/test_record_builder_slow.py in E-04/V-04 per maintainer answer to run-20261127T045218Z-1963184 question 219-89mtbl-a1-89mtbl-slow-tests-circular-dep.
- 2026-11-26 approved (aw set): status set to approved
- 2026-11-26 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001..PR-005 FIXED; review record .aw/records/reviews/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.review.md
- 2026-11-26 to-review (aw set): demoted approved -> to-review: APPROVAL WITHDRAWN: re-review requested via agy review
- 2026-11-26 note (antigravity/gemini): added Order 321 prerequisite 3e0vfy (plan_readiness, readiness_recheck, status_set, artifact_refs, and artifact_adopt log-awareness fix) ahead of x3mig6 per maintainer answer to run-20261126T055808Z-863961 question 06-x3mig6-a1-batch-f-production-log-aware-gaps.
- 2026-11-26 note (antigravity/gemini): added Order 319 prerequisite j1f454 (selectors status matching, typed-subject ownership, and artifact_rename --to-id6 log-awareness fix) and Order 320 prerequisite lec341 (research_cmd create, research_refs renames, and research_archive moves log-awareness fix) ahead of qi0kl6 per maintainer answer to run-20261126T055808Z-863961 question 05-qi0kl6-a1-batch-e-production-log-aware-gaps.
- 2026-11-26 note (antigravity/gemini): added Order 317 prerequisite p109wy (review mirrors, prompt metadata, and check_engine priority log-awareness fix) and Order 318 prerequisite q6fiws (coverage_record, readiness, runner, and review-sequence log-awareness fix) ahead of e0g2gt per maintainer answer to run-20261126T055808Z-863961 question 04-e0g2gt-a1-batch-d-production-log-aware-gaps.
- 2026-11-26 note (antigravity/gemini): added Order 316 prerequisite otin36 (ipd_lifecycle, partition, plans, untooled-range, hooks, and meta_repair log-awareness fix) ahead of x8id25 per recovery of run-20261126T020242Z-3080634 parked x8id25 OQ-01 Option 1.
- 2026-11-26 note (antigravity/gemini): added Order 315 prerequisite szykgd (specs, releases, spec-link, search, and dep-gate log-awareness fix) ahead of psm9ac per maintainer answer to run-20261126T020242Z-3080634 question 05-psm9ac-a1-batch-b-production-log-aware-gaps.
- 2026-11-26 note (antigravity/gemini): added Order 314 prerequisite fljn9b (backlog log-awareness fix) ahead of cugg3w per maintainer answer to run-20261126T020242Z-3080634 question 04-cugg3w-a1-backlog-log-aware-gap.
- 2026-11-26 note (opencode its_direct/pt3-claude-opus-5.5-1m-us): run run-20261125T162650Z-1337442 attempt 2: split per the maintainer answer to 06-x1mmdp-a1-Q-01 ("Split into new children; fix jycxw8 first"); E-02 moved to 89mtbl, test conversion to nv3upa..x3mig6, jycxw8 fix to hdwqex; this plan narrowed to E-03..E-05 and now depends on all nine; OQ-01 resolved.
- 2026-11-25 note (opencode its_direct/pt3-claude-opus-5.5-1m-us): run run-20261125T162650Z-1337442 attempt 1 performed E-01 (V-01 pass) and blocked at E-02: the switch is a suite-wide conversion (F-05 to F-07, OQ-01, backlog ldfefd); code patch unchanged.
- 2026-11-16 approved (aw set): status set to approved
- 2026-11-14 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001..PR-005 FIXED
- 2026-11-14 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001..PR-005 FIXED; review record .aw/records/reviews/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.review.md
- 2026-11-09 to-review (opencode its_direct/pt3-claude-opus-5.5-1m-us): split from cxxmyv (round 3, research nj8zdp guidance).

## Goal

Extend the cutover code patch so every test across both tiers (bare core gate and `make test-all`) that builds its own fixture passes on the switched tree, and record in F-03 the complete, authoritative list of tests refused only because they read this repository's own unmigrated records.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create a fresh scratch worktree from the current post-`x3mig6` HEAD following the SCRATCH PROCEDURE of executed plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/x1mmdp/scratch HEAD`; inside `.aw/state/x1mmdp/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01 (replacing the historical attempt-1 base tree id), and then run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/x1mmdp/scratch` holds the current HEAD plus both cutover patches staged, and F-01 records the fresh base tree id.
  - Execution state: performed
  - Execution note: Run `run-20261130T043438Z-3007337` (2026-11-30, post-`8ath4d` HEAD `75ecf85b87eedd043cf03e8efeadae9d056b2925`) created `.aw/state/x1mmdp/scratch`, applied `.aw/system/cutover/metastore-docs.cutover.patch` (exit 0), recorded `BASE=baf0485615968f6167945e3742b1d7810ac44fef` in F-01, and applied `.aw/system/cutover/metastore-code.cutover.patch` (exit 0). (Prior run `run-20261128T034644Z-479405` at HEAD `99d5be197` recorded `BASE=135a42d3a9c62e399a9c409a69bce5e549ac22ac`.)

### Task group 2: test switch (scratch worktree only; was `cxxmyv` E-07; the builder switch moved to `89mtbl`)

- [x] E-03 Audit and update every `setter-byte, exact spelling` row across all executed F-28/F-29/F-31 tables (`iog3cw` F-28: 2 rows in `tests/test_backlog.py::BacklogPreservationTests::test_duplicate_work_kind_deduped`, `rdg0qv` F-29: 4 rows in `tests/test_plan_priority_required.py::ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status` and `SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`, and `w13bkp` F-31: 1 row in `tests/test_spec_id6_filenames.py::TestToId6DatedLegacyNames::test_a_spec_still_gets_its_bullet`; `87rvs2`, `aqc3m6`, and `zgyna1` recorded 0 exact-spelling rows, and `psm9ac` covers `tests/test_gradcover_end_to_end.py`). For any row already converted or retired by earlier batch children (`cugg3w`, `qi0kl6`), verify it passes on the switched tree; for the remaining rows (notably the 4 rows in `tests/test_plan_priority_required.py` which no batch child owns), update to assert post-cutover log-format behavior or retire inline bullet-position pins under conversion rule 4 citing spec `4sd62s` Sections 4.1, 4.2, and 4.3. Verify every literal-input legacy test module (legacy loader, migration round-trip, and conversion tests) points at `m0001` (`agent_workflows.migrations.m0001_metadata_v2`).
  - Depends on: E-01
  - Expected outcome: every listed exact-spelling row passes on the switched tree (or is retired with its spec `4sd62s` clause cited), and every literal-input legacy test imports from `m0001`.
  - Execution state: performed
  - Execution note: Verified in `.aw/state/x1mmdp/scratch` at post-`8ath4d` HEAD `75ecf85b8` + both patches: (1) `iog3cw` F-28 (2 rows in `tests/test_backlog.py::BacklogPreservationTests::test_duplicate_work_kind_deduped`) retired under conversion rule 4 by `cugg3w`; `BacklogPreservationTests` passes (13/13). (2) `rdg0qv` F-29 (4 rows in `tests/test_plan_priority_required.py`): rows 2-3 (`ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status`) retired under conversion rule 4 citing spec `4sd62s` Sections 4.1-4.3, and rows 4-5 (`SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`) converted to assert log-format metadata + clean two-key front-matter mirror with rule-4 retirement note citing spec `4sd62s` Sections 4.1-4.3; all 26 tests in `tests/test_plan_priority_required.py` pass. (3) `w13bkp` F-31 (1 row in `tests/test_spec_id6_filenames.py::TestToId6DatedLegacyNames::test_a_spec_still_gets_its_bullet`) converted by `qi0kl6`; `TestToId6DatedLegacyNames` passes (5/5; combined run `44 passed in 14.50s`). (4) Verified via `rg -n m0001` that every literal-input legacy test module (`test_artifact_meta_legacy.py`, `test_artifact_meta_loader_parity.py`, `test_artifact_meta_shapes.py`, `test_writers_create_summary.py`, `test_writers_scope_fields.py`, `test_migrations_chain.py`, and all 12 `test_m0001_*.py` modules) imports from `agent_workflows.migrations` (`m0001_*`); `tests/test_artifact_meta_legacy_writer.py` is deleted in the code patch.

- [x] E-04 Settle the `tests/fixtures/review-pilot/plans/` legacy corpus (`59aiyh` Deferred row) and `tests/test_review_pilot.py` in `.aw/state/x1mmdp/scratch`: either convert the 9 fixture plans to log format with `m0001` AND update `tools/review_pilot.py::build_cell` to copy each fixture's companion `meta/<fixture_id6>.jsonl` alongside its `.ipd.md`, or keep the 9 fixture plans as literal historical inputs and route `tools/review_pilot.py` / `tests/test_review_pilot.py` through `m0001` when cells run on the switched tree; in either case, verify `tests/test_review_pilot.py::ReviewPilotTests::test_f_redaction_replaces_agent_model_host_runid` still exercises reviewer and history redaction (not vacuously under log-format `text_only=True`), and record the choice in F-02. Run `python3 -m pytest -o addopts="" -m '' tests/test_record_builder_slow.py` in `.aw/state/x1mmdp/scratch` (deferred from `89mtbl` OQ-01 per maintainer answer to `219-89mtbl-a1-89mtbl-slow-tests-circular-dep`) and confirm all 7 tests PASS once `fljn9b`, `szykgd`, `lec341`, and `6cltab` have landed. Then run BOTH the bare core gate (`python3 -m pytest`) AND the thorough suite (`make test-all`, i.e. `python3 -m pytest tests/ -m ''`, covering `slow` and `livecorpus`) in `.aw/state/x1mmdp/scratch`, and assemble F-03 starting from the F-03 lists of the batch children `nv3upa` through `x3mig6`: every failing node id across both tiers MUST be a "run `aw migrate metadata`" refusal of a test that reads this repository's own unmigrated records (`livecorpus` tests and tests over `REPO_ROOT`, such as `tests/test_attention.py`). Fix any other failure (including any unconverted `slow`-tier fixture) in the scratch worktree before E-05.
  - Depends on: E-03
  - Expected outcome: `tests/test_review_pilot.py` passes with F-02 recorded; `tests/test_record_builder_slow.py` passes all 7 tests; every test across both the bare core gate and `make test-all` that builds its own fixture passes on the switched tree; F-03 lists the complete, authoritative set of allowed live-repo refusals across both tiers for `5qyba0` E-02 and `cxxmyv` E-09.
  - Execution state: performed
  - Execution note: Settled `review-pilot` via Option A (F-02): converted all 9 plans in `tests/fixtures/review-pilot/plans/` with `m0001_convert.convert_records` (`migration_at="2026-10-25T00:00:00Z"`), wrote companion `tests/fixtures/review-pilot/meta/<fixture_id6>.jsonl`, verified all 27 planted defects in `defects.json` preserved verbatim across `.ipd.md` + `meta/*.jsonl`, updated `tools/review_pilot.py::build_cell` (copies `meta/<fixture_id6>.jsonl`) and `redact_text` (also redacts JSON `"reviewer"` keys), and updated `tests/test_review_pilot.py` (`test_b` checks companion log + `artifact_meta.read`; `test_f` builds on-disk records via `RecordBuilder` and asserts non-vacuous pre-redaction presence of all 8 target tokens including reviewer and history strings). `tests/test_review_pilot.py` passed (`7 passed in 3.31s`) and `tests/test_record_builder_slow.py` passed (`7 passed in 8.18s`). Initial `make test-all` sweep surfaced 7 non-live-repo failures across 3 modules (`tests/test_staged_illegal_backlog_transition_gate.py` [5 unconverted `text_only=True` fixtures], `tests/test_silent_turn_observability.py::test_reconcile_disposition_review_matrix` [1 unconverted `05e11968a` hunk], and `tests/test_run_analytics_review_cost.py::test_review_turn_without_readiness_records_none` [1 stale expectation from `05e11968a`, also filed as `main` defect backlog `xv1teq`]). Fixed all 7 in `.aw/state/x1mmdp/scratch` (`62 passed in 16.23s`), then re-ran BOTH final suites: bare core gate `3014 passed, 1 skipped, 11 warnings in 121.63s` (0 test failures) and `make test-all` `25 failed, 12018 passed, 6 skipped, 1 xpassed, 17 warnings in 912.61s`, with every one of the 25 failures verified as a live-repo unmigrated schema-1 refusal and recorded in F-03.

### Task group 3: package

- [x] E-05 In `.aw/state/x1mmdp/scratch`, run `git add -A` and write `git diff --cached --binary $BASE` over `.aw/system/cutover/metastore-code.cutover.patch` in the executing checkout; remove the scratch worktree (`git worktree remove --force .aw/state/x1mmdp/scratch`); run `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` in the executing checkout; verify `git status --short` shows only `- Scope-Paths:` modified (no live code or test edits); and commit through `aw commit x1mmdp -- .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` holds all earlier split-child changes plus this plan's changes; `tests/test_metastore_cutover_code_patch.py` passes; scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed
  - Execution note: Staged all changes in `.aw/state/x1mmdp/scratch`, regenerated `.aw/system/cutover/metastore-code.cutover.patch` via `git diff --cached --binary baf0485615968f6167945e3742b1d7810ac44fef` (`421 files changed, 51863 insertions(+), 37442 deletions(-)`), removed `.aw/state/x1mmdp/scratch` (`git worktree remove --force`), passed `tests/test_metastore_cutover_code_patch.py` (`3 passed in 1.70s`), confirmed `git status --short` shows only `- Scope-Paths:` modified (defect carrier backlog `xv1teq` already committed separately at `41f89dcf2`), and committed path-scoped via `aw commit x1mmdp` without pushing.

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed plan `2k5t16` (Step 0, OQ-01). The serial chain regenerating `.aw/system/cutover/metastore-code.cutover.patch` runs: `hdwqex` -> `89mtbl` -> `nv3upa` -> `fljn9b` -> `cugg3w` -> `szykgd` -> `otin36` -> `p109wy` -> `q6fiws` -> `j1f454` -> `lec341` -> `3e0vfy` -> `6cltab` -> `ztvubn` -> `639g02` -> `psm9ac` -> `x8id25` -> `e0g2gt` -> `qi0kl6` -> `x3mig6` -> `0lt393` -> `pxg4li` -> `rvwuqc` -> `goesob` (+ follow-on unmarked batches) -> `x1mmdp` -> `0zylig`.
- `pyproject.toml` (`addopts = "-q -n auto --dist=worksteal -m 'not slow and not livecorpus'"`) excludes `slow` and `livecorpus` tests from bare `python3 -m pytest`; `Makefile` `test-all` (`python3 -m pytest tests/ -m ''`) runs both tiers including `slow` and `livecorpus`. Both `5qyba0` E-02 and `cxxmyv` E-09 compare BOTH bare core gate and `make test-all` failures against `x1mmdp` F-03.
- Executed `90iqr1` F-07 confirmed 0 failing node ids on the docs-patched tree across the 5 documentation-text test modules, so `0zylig` (which runs after `x1mmdp`) does not leave pre-existing docs-patch failures blocking `x1mmdp` E-04.
- Tests exercise code and assert on outcomes (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) or quoted content string, with a line number only appended as a hint and never alone (advisory `IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 in `.aw/state/x1mmdp/scratch` at post-`8ath4d` HEAD `75ecf85b87eedd043cf03e8efeadae9d056b2925` (2026-11-30): `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` (exit 0), `git write-tree` -> `baf0485615968f6167945e3742b1d7810ac44fef`; `git apply --index .aw/system/cutover/metastore-code.cutover.patch` (exit 0). (Prior run provenance: 2026-11-28 at HEAD `99d5be197`: `135a42d3a9c62e399a9c409a69bce5e549ac22ac`; 2026-11-25 at HEAD `c7eed9a50`: `f88e0ca4f3803675d342959fdc081db8dfb41d6b`.) | Fresh base tree id after applying `.aw/system/cutover/metastore-docs.cutover.patch` on post-`8ath4d` HEAD `75ecf85b8`. |
| F-02 | E-04 `review-pilot` settlement in `.aw/state/x1mmdp/scratch`: converted all 9 fixture plans under `tests/fixtures/review-pilot/plans/` via `m0001_convert.convert_records` (`migration_at="2026-10-25T00:00:00Z"`) and stored companion logs in `tests/fixtures/review-pilot/meta/<fixture_id6>.jsonl` (all 27 planted defects in `defects.json` verified verbatim across `.ipd.md` [19] + `meta/<id6>.jsonl` [8 in `scope_paths`]); updated `tools/review_pilot.py::build_cell` to copy `meta/<fixture_id6>.jsonl` into `cell_dir/.aw/records/meta/` and `tools/review_pilot.py::redact_text` to redact JSON `"reviewer"` values alongside `- Reviewer:` and history strings; updated `tests/test_review_pilot.py` (`setUp` stamps schema 2, `test_b` verifies companion log copy + `artifact_meta.read`, `test_f` builds on-disk records via `RecordBuilder` and asserts all 8 target tokens including reviewer and history strings are present before redaction and absent after); `tests/test_review_pilot.py` passed (`7 passed in 3.31s`). | Option A chosen (converted corpus + companion `meta/*.jsonl` copy); `test_f_redaction_replaces_agent_model_host_runid` is non-vacuous and exercises reviewer and history redaction on log-format records. |
| F-03 | Final switched-tree runs in `.aw/state/x1mmdp/scratch`: bare core gate (`python3 -m pytest`) -> `3014 passed, 1 skipped, 11 warnings in 121.63s` (**0** failing node ids); thorough suite (`python3 -m pytest tests/ -m '' --tb=line`) -> `25 failed, 12018 passed, 6 skipped, 1 xpassed, 17 warnings in 912.61s` (**25** failing node ids, every one an unmigrated live-repo schema-1 refusal). See table `### F-03` below. | Complete, authoritative live-repo refusal list across both tiers (`0` core, `25` thorough) for `5qyba0` E-02 and `cxxmyv` E-09. |
| F-04 | `cxxmyv` F-07: `tests/test_attention.py` `REPO_ROOT`; `pyproject.toml` `livecorpus` marker | Some tests read this repository's own records and are refused until the migration. |
| F-05 | Historical attempt-1 scratch tree (HEAD `c7eed9a50` + both patches), 2026-11-25: `python3 -m pytest -q tests/test_record_builder.py` failed at import with `AttributeError: module 'agent_workflows.artifact_meta' has no attribute '_LEGACY_BULLET_LABEL'` (`tests/record_builder.py:103`, via `tests/support.py:34`); same error from `tools/fixture_codemod.py::_registry_field_map`. Grep for removed legacy symbols found 31 test modules plus `tools/fixture_codemod.py`. | The code patch removes the legacy API that the builder, the codemod, and 31 test modules call. Assigned to `89mtbl` and batch children `nv3upa` through `x3mig6` (backlog `ldfefd`). |
| F-06 | Historical attempt-1 scratch tree with temporary helper shims, 2026-11-25 (run `run-20261125T162650Z-1337442`; gitignored attempt-1 lane artifact `evidence/failing-modules.txt` is not present in fresh lanes; authoritative post-builder census is recorded in `89mtbl` F-04): core gate `567 failed, 2348 passed, 1 skipped, 11 warnings, 66 errors in 47.83s` across 71 modules, including 385 `MetadataSchemaError` refusals on test-built fixture repos. | Triggered the split of `ldfefd` into prerequisite production-fix children (`hdwqex`, `fljn9b`, `szykgd`, `otin36`, `p109wy`, `q6fiws`, `j1f454`, `lec341`, `3e0vfy`), `89mtbl`, and batch children `nv3upa` through `x3mig6` ahead of `x1mmdp`. |
| F-07 | Historical attempt-1 census (2026-11-25): `text_only=True` 1692 calls in 311 files (about 700 written to disk by the caller afterwards); `raw_fields=` 442; `history=` 796; probe on `ipd_authoring.build_skeleton` failed `ipd_lint.lint_file` with IPD-M101, I304, H202, S404, M106, M110 (`jycxw8`). | Resolved by splitting `hdwqex` (`jycxw8`) and `89mtbl` (`text_only` contract and builder switch) ahead of batches `nv3upa` through `x3mig6`. |
| F-08 | Bare core gate (`python3 -m pytest --tb=line`) in `.aw/state/x1mmdp/scratch` at HEAD `99d5be197` + both patches (2026-11-28): `73 failed, 2913 passed, 1 skipped, 11 warnings in 232.15s (0:03:52)` across 15 modules (`tests/test_ipd_lint.py` [33], `tests/test_readers_ipd_lint.py` [8], `tests/test_ipd_followability.py` [5], `tests/test_run_selection_policy.py` [4], `tests/test_ipd_dependency_check.py` [3], `tests/test_review_sequence.py` [3], `tests/test_selector_resolver_matrix.py` [3], `tests/test_check_engine_restored_behavior.py` [2], `tests/test_history_order.py` [2], `tests/test_plan_readiness_recheck.py` [2], `tests/test_review_rereview.py` [2], `tests/test_review_tier.py` [2], `tests/test_scope_match.py` [2], `tests/test_review_findings_gate.py` [1], `tests/test_runner_shared_restored_behavior.py` [1]). | Batches A through F covered 67 of the 86 core modules in `89mtbl` F-04, leaving 19 core modules unowned (15 still failing). `tests/test_runner_shared_restored_behavior.py` also exposed a real production log-awareness bug in `agent_workflows/runner_shared.py::spec_impacts_for_queue` (backlog `xozued`). |
| F-09 | Unmarked tier (`python3 -m pytest tests/ -m 'not core and not slow and not livecorpus' --tb=no`) in `.aw/state/x1mmdp/scratch` (2026-11-28): `1387 failed, 7201 passed, 5 skipped, 6 warnings in 682.76s (0:11:22)` across 234 modules (full table in lane submission `evidence/full-suite-census.md`). Top modules: `tests/test_attention.py` [49], `tests/test_oc_runipd.py` [47], `tests/test_orchestrator_retirement.py` [36], `tests/test_set_dispatch_parity.py` [35], `tests/test_check_engine_release_gate.py` [33], `tests/test_group_verb_policy.py` [29], `tests/test_backlog_close_evidence_plan_disposition.py` [25], `tests/test_backlog_positional_close_gate.py` [23], `tests/test_scope_path_target_stale.py` [20], `tests/test_plan_readiness_recheck.py` [19], `tests/test_find_filters.py` [19], `tests/test_ipd_authoring.py` [19]. | Because `89mtbl` F-04 ran bare `python3 -m pytest` (which `conftest.py::pytest_collection_modifyitems` filters to `@pytest.mark.core`, ~2,986 of ~12,014 tests), the ~8,600 unmarked tests exercised by `make test-all` were never censused or assigned to any batch child (backlog `dx2zh7`, `OQ-02`). |
| F-10 | Slow + livecorpus tier (`python3 -m pytest tests/ -m 'slow or livecorpus' --tb=line`, `23 failed, 409 passed, 1 skipped, 1 xpassed in 262.63s`; plus standalone `python3 -m pytest -o addopts="" -m '' tests/test_record_builder_slow.py -v` -> `7 passed in 5.90s`): 11 live-repo `MetadataSchemaError` refusals (`test_broken_pipe_exit.py` [6], `test_ipd_dependency_check.py` [2], `test_orchestrator_probe_payload.py` [3]); 5 production/docs-patch failures (`test_typecheck_gate.py` -> `agent_workflows/artifact_meta.py::append` mypy `no-redef` on `cur_abs`, backlog `ysg51c`; `test_agents_block_target_neutral.py` -> `doctor.dangling-doc-reference` on `.agents/prompts/README.md` -> `.aw/records/prompts/pending/`, backlog `tceuo7`; `test_placement_switch_execute.py`, `test_placement_switch_retire.py`, `test_placement_switch_cli.py` -> `placement_switch.retire_footprint` leaves `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` tracked, backlog `do9t8w`); 6 unconverted slow fixtures (`test_runfresh_end_to_end.py` [5], `test_fresh_target_install_regression.py` [1]). | `tests/test_record_builder_slow.py` passes all 7 tests. Three distinct production/docs-patch defects (`ysg51c`, `tceuo7`, `do9t8w`, plus `xozued` in F-08) block a clean `make test-all` run and cannot be resolved inside `x1mmdp`'s `- Scope-Paths:`. |
| F-11 | Direct probe of `tests/test_review_pilot.py::ReviewPilotTests::test_f_redaction_replaces_agent_model_host_runid` on `RecordBuilder().review(..., text_only=True)` + `RecordBuilder().plan(..., text_only=True)` in `.aw/state/x1mmdp/scratch`: 4 of 6 target strings (`pt3-claude-opus`, `gemini-3.8-flash`, `opencode`, `antigravity`) are absent from the unredacted `sample_text` under log format (only `gpt-6.1-sol` and `run-20261025T230000Z-1234567` from `body=` appear). | Confirms `test_f_redaction_replaces_agent_model_host_runid` currently passes vacuously on reviewer and history redaction under log-format `text_only=True`; resolved in F-02 by building on-disk records and asserting pre-redaction presence of all 8 target tokens. |
| F-12 | Final `make test-all` sweep on post-`8ath4d` HEAD `75ecf85b8` + both cutover patches surfaced 7 non-live-repo failures across 3 unmarked modules: `tests/test_staged_illegal_backlog_transition_gate.py` (5 unconverted `text_only=True` tests), `tests/test_silent_turn_observability.py::ReviewEvidenceAndDispositionTests::test_reconcile_disposition_review_matrix` (1 unconverted `05e11968a` hunk), and `tests/test_run_analytics_review_cost.py::ReviewReadinessRecordingTests::test_review_turn_without_readiness_records_none` (1 stale `item["status"] == "reviewed"` expectation broken by `05e11968a` on `main` as well; filed defect backlog `xv1teq`). | All 7 fixed inside `.aw/state/x1mmdp/scratch` (`62 passed in 16.23s`), leaving 0 non-live-repo failures across both test tiers. |
| F-13 | Independent verification applied both patches with `git apply --index` in a fresh detached worktree and ran `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -n 6`: 2 core-tier tests failed (`tests/test_core_module_coverage.py::test_hooks_ipd_dependency_statement_gate` and `tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_main_entry_exit_codes`) because `agent_workflows/hooks/ipd_dependency_statement_gate.py::_staged_ipd_overlay` matched any staged `*.ipd.md` including the 9 newly-patched `tests/fixtures/review-pilot/plans/*.ipd.md` fixtures (not under a plans tree) and called `_meta.read_at` against the unmigrated live repo. Fixed `_staged_ipd_overlay` in the scratch worktree to filter `staged_ipd_paths` to plans trees (`.aw/records/plans/`, `.agents/plans/`, `<project_records_dir>/plans/`), matching its docstring and `meta_dirs`, and added `tests/test_ipd_dependency_statement_gate.py::HookRefusalTests::test_non_plans_tree_ipd_fixture_ignored`. Re-verified with all changes staged: 5 dep-gate modules `74 passed in 22.98s`, `tests/test_typecheck_gate.py` `3 passed in 19.62s`, and full bare core gate `3015 passed, 1 skipped, 11 warnings in 186.11s` (0 failures). | Staged `tests/fixtures/review-pilot/plans/*.ipd.md` fixtures no longer break `ipd_dependency_statement_gate` or downstream `git apply --index` runs (`0zylig`, `5qyba0`, `cxxmyv`). |

### F-03: Authoritative live-repo refusal table (0 bare core gate; 25 `make test-all`)

Every failing node id across both tiers (`python3 -m pytest` and `python3 -m pytest tests/ -m ''`) on the switched, unmigrated repository at post-`8ath4d` HEAD `75ecf85b8` + both cutover patches. Bare core gate (`python3 -m pytest`): **0** failures (`3014 passed, 1 skipped`). Thorough tier (`make test-all`): **25** failures (`25 failed, 12018 passed, 6 skipped, 1 xpassed`), every one reading this repository's unmigrated schema-1 `.aw/records/` tree:

| # | Tier | Failing node id | Refusal text observed on unmigrated live repo |
|---|---|---|---|
| 1 | thorough (unmarked) | `tests/test_agent_record_guard.py::HonestyBoundSubprocessTests::test_attention_json_with_home_path_refuses` | `aw attention <home>/nonexistent --json` stdout `summary`: `could not run: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 2 | thorough (unmarked) | `tests/test_agent_surface_conformance.py::test_mutation_exemption_registry_contract` | `aw find backlog eeiytw` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 3 | thorough (livecorpus) | `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 4 | thorough (livecorpus) | `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 5 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_all_closed_pipe` | `aw find all` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 6 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_agent_closed_pipe` | `aw find plans --agent` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 7 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_closed_pipe` | `aw find plans` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 8 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_json_control_closed_pipe` | `aw find plans --json` exit 1 (`MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.`) |
| 9 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_paths_closed_pipe` | `aw find plans --paths` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 10 | thorough (slow) | `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_search_plans_paths_shutdown_flush_closed_pipe` | `aw search plans --paths` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 11 | thorough (unmarked) | `tests/test_family_root_agent_conformance.py::test_family_root_agent_conformance[migrate]` | `aw migrate --agent` on unmigrated live repo: `{"kind":"item","cmd":"migrate","step":"metadata","migration":"0001 metadata-v2","pending":true,"applied":false,"status":"refused"}` (verified exit 0 `outcome:"clean"` on schema-2 repo) |
| 12 | thorough (unmarked) | `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_checker_rejects_stale_owner` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 13 | thorough (unmarked) | `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_table_owner_ids_resolve` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 14 | thorough (livecorpus) | `tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 15 | thorough (livecorpus) | `tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 16 | thorough (unmarked) | `tests/test_oc_runipd.py::DriverTests::test_selector_deduplication_supports_interleaved_set_resume` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` (reads live `REPO_ROOT`) |
| 17 | thorough (unmarked) | `tests/test_oc_runipd.py::SelectorErrorTests::test_unresolved_selector_identifies_missing_file_or_id6` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` (reads live `REPO_ROOT`) |
| 18 | thorough (livecorpus) | `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_a_no_op_invariants` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 19 | thorough (livecorpus) | `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_b_sensitivity_and_insensitivity` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 20 | thorough (livecorpus) | `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_c_identity_and_disjointness` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 21 | thorough (livecorpus) | `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 22 | thorough (unmarked) | `tests/test_orchestrator_retirement.py::TypedRefusalReasons::test_allowlist_and_outcome_distinctness_invariants` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` (`read_set_membership(REPO_ROOT, "lanectn")`) |
| 23 | thorough (livecorpus) | `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 24 | thorough (unmarked) | `tests/test_term.py::ColorDepthEndToEndLadderTests::test_end_to_end_ladder_observable_ansi_rendering` | `aw find backlog --color` stderr: `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` |
| 25 | thorough (unmarked) | `tests/test_usage_refusal_agent_record.py::test_flag_after_double_dash_forwarding` | `MetadataSchemaError: Repository metadata schema is 1 (current is 2); run \`aw migrate metadata\` before reading metadata.` (`work_cmd.run_test` resolves selector against live `REPO_ROOT`) |

## Proposed changes (ordered, validatable)

1. E-01: Create fresh scratch worktree `.aw/state/x1mmdp/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-03: Verify and update the 7 `setter-byte, exact spelling` rows across `iog3cw` F-28, `rdg0qv` F-29, and `w13bkp` F-31, and confirm literal-input legacy tests point at `m0001`.
3. E-04: Settle `tests/fixtures/review-pilot/plans/` and `tests/test_review_pilot.py` (F-02), run both the bare core gate and `make test-all`, fix any non-live-repo failure, and record the final refusal table in F-03.
4. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove the scratch worktree, pass `tests/test_metastore_cutover_code_patch.py`, verify clean live tree outside `- Scope-Paths:`, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create fresh scratch worktree with both patches"] --> P{Patches apply cleanly?}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E03["E-03: Settle F-28/F-29/F-31 exact-spelling rows and m0001 imports"]
    E03 --> E04["E-04: Settle review-pilot, run core gate and make test-all, record F-02 and F-03"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Former E-02 (switch the builder to `RECORD_FORMAT = "log"`, add the log branch of `assert_field`/`assert_no_field`, the `text_only` contract, the codemod): moved per the maintainer answer to 06-x1mmdp-a1-Q-01.
  - Carrier: 89mtbl
  - Carrier-Evidence: .aw/records/plans/executed/20261125-metastore-306-89mtbl-switch-the-shared-test-record-builder-and-codemod-to-the-log.ipd.md
- Making `ipd_lint` and `ipd_authoring.build_skeleton` log-aware (`jycxw8`), which every log-format plan fixture needs first.
  - Carrier: hdwqex
  - Carrier-Evidence: .aw/records/plans/executed/20261125-metastore-305-hdwqex-make-ipd-lint-and-ipd-scaffold-log-aware-in-the-cutover-code.ipd.md
- Making `agent_workflows/backlog.py` validation and readers and their production callers log-aware in the cutover code patch (`cugg3w` OQ-01, maintainer answer 2026-11-26).
  - Carrier: fljn9b
  - Carrier-Evidence: .aw/records/plans/executed/20261125-metastore-314-fljn9b-make-backlog-validation-and-readers-log-aware-in-the-cutover.ipd.md
- Making `specs.py`, `releases.py`, `check_engine.py` spec-link checks, `cli._run_search`, and `hooks/ipd_dependency_statement_gate.py` log-aware in the cutover code patch (`psm9ac` OQ-01, maintainer answer 2026-11-26).
  - Carrier: szykgd
  - Carrier-Evidence: .aw/records/plans/executed/20261125-metastore-315-szykgd-make-specs-releases-spec-link-search-and-dep-gate-log-aware.ipd.md
- Making `ipd_lifecycle.py`, `partition.py`/`plans.py`, `check_engine.py::check_status_untooled_range`, `executed_transition_gate.py`/`backlog_blocking_close_gate.py` marker ordering, and `meta_cli.py::meta_repair` log-aware in the cutover code patch (`x8id25` OQ-01, recovered 2026-11-26).
  - Carrier: otin36
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-316-otin36-make-ipd-lifecycle-partition-plans-untooled-range-hooks-and.ipd.md
- Making spec `4sd62s` Section 4.1a review mirrors, `has_prompt_metadata_comment`/`validate_prompt_content`, and `check_engine.py::check_plan_priority_required` log-aware in the cutover code patch (`e0g2gt` OQ-01, maintainer answer 2026-11-26).
  - Carrier: p109wy
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-317-p109wy-make-review-mirrors-prompt-metadata-and-check-engine-priorit.ipd.md
- Making `coverage_record.py`, `orchestrator_readiness.py::review_readiness`, `plan_readiness.py`, `runner_shared.py`, and `review_tier.py`/`review_sequence.py`/`review_rereview.py` log-aware in the cutover code patch (`e0g2gt` OQ-01, maintainer answer 2026-11-26).
  - Carrier: q6fiws
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-318-q6fiws-make-coverage-record-readiness-runner-and-review-sequence-ev.ipd.md
- Making `selectors.py` status matching and typed-subject ownership and `artifact_rename.py` `--to-id6` log-aware in the cutover code patch (`qi0kl6` OQ-01, maintainer answer 2026-11-26).
  - Carrier: j1f454
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-319-j1f454-make-selectors-status-matching-typed-subject-ownership-and-a.ipd.md
- Making `research_cmd.py` create, `research_refs.py` renames, and `research_archive.py` moves log-aware in the cutover code patch (`qi0kl6` OQ-01, maintainer answer 2026-11-26).
  - Carrier: lec341
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-320-lec341-make-research-cmd-create-research-refs-renames-and-research.ipd.md
- Making `plan_readiness.py`/`readiness_recheck.py`, `status_set.py`, `artifact_refs.py`, and `artifact_adopt.py` log-aware in the cutover code patch (`x3mig6` OQ-01, maintainer answer 2026-11-26).
  - Carrier: 3e0vfy
  - Carrier-Evidence: .aw/records/plans/executed/20261126-metastore-321-3e0vfy-make-plan-readiness-status-set-artifact-refs-and-artifact-ad.ipd.md
- Populating missing CLI creator log fields (`ipd_authoring.py::run_scaffold`, `specs.py::run_new`, `releases.py::_create_release_via_meta`, `prompts.py::run_new`, backlog `0b3ynm`) and aligning `cli.py::_find_type_records` with `artifact_meta.legacy_context` on bare repos (backlog `2etrjf`) in the cutover code patch (`89mtbl` OQ-01, maintainer answer 2026-11-27).
  - Carrier: 6cltab
  - Carrier-Evidence: .aw/records/plans/executed/20261127-metastore-322-6cltab-populate-cli-creator-log-fields-and-align-aw-find-bare-repo.ipd.md
- Converting the test modules that call the removed legacy API or fail on the switched tree (F-05, F-06; backlog `ldfefd`), in a chain of batches.
  - Carrier: nv3upa
  - Carrier: cugg3w
  - Carrier: psm9ac
  - Carrier: x8id25
  - Carrier: e0g2gt
  - Carrier: qi0kl6
  - Carrier: x3mig6
  - Carrier-Evidence: .aw/records/plans/executed/20261125-metastore-313-x3mig6-convert-test-batch-f-spec-review-gate-kind-through-writers-s.ipd.md
- Fixing the four cutover defects discovered during `x1mmdp` attempt 1 (`ysg51c` mypy `no-redef` in `artifact_meta.py::append`, `xozued` log-aware `runner_shared.py::spec_impacts_for_queue`, `tceuo7` `doctor.py::_map_aw_to_legacy` mapping for `.aw/records/prompts/pending/`, `do9t8w` `placement_switch.py::retire_footprint` retiring unedited `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md`): split per maintainer Option 3 answer to `OQ-02`.
  - Carrier: 0lt393
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md
- Converting the 15 missed core-tier modules (73 failures) and 2 unconverted slow-tier modules (6 failures) to reach 0 failures on bare `python3 -m pytest`, then triaging the 234 unmarked modules (`dx2zh7`) by failure class and authoring follow-on batches ahead of `x1mmdp`: split per maintainer Option 3 answer to `OQ-02`.
  - Carrier: pxg4li
  - Carrier: rvwuqc
  - Carrier: goesob
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-328-goesob-triage-unmarked-make-test-all-failures-by-failure-class-and.ipd.md
- Fixing the verified unmarked-tier production and cutover parity defects discovered in `goesob` (research `6wh98r`: `mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`, `876ozw`, `uxbs0h`, `65mw7f`): follow-on Orders 329 (`3ekfua`) and 330 (`m5z8h9`).
  - Carrier: 3ekfua
  - Carrier: m5z8h9
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md
- Converting the 225 unmarked test modules (1,342 class-(b) nodes in research `6wh98r`, backlog `dx2zh7`) across ten bounded batches U01 through U10 ahead of `x1mmdp`: follow-on Orders 331 through 340.
  - Carrier: ucz8ng
  - Carrier: jyadvf
  - Carrier: g1hcns
  - Carrier: qh6a6q
  - Carrier: 5chdxb
  - Carrier: 73tx2x
  - Carrier: 9zkk8s
  - Carrier: q0vo0y
  - Carrier: 0udx0g
  - Carrier: 8ath4d
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md
- Renaming legacy `Kind`-named CLI options with backward-compatible aliases and updating any F-07 documentation text tests: follows `x1mmdp`.
  - Carrier: 0zylig
- Applying the patch and running both tiers on the real, switched tree: the cutover.
  - Carrier: cxxmyv

## Scope check

- Over-scope: none. No live code or test files are modified outside `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. `cxxmyv` E-07 maps to `89mtbl` (builder, helper branch; former E-02), E-03 (all 7 exact-spelling rows across `iog3cw` F-28, `rdg0qv` F-29, `w13bkp` F-31, plus `m0001` legacy-test verification), and E-04 (`review-pilot` settlement and full both-tier refusal list F-03); the suite-wide conversion and production log-awareness gaps uncovered in F-05 to F-07 map to `hdwqex`, `fljn9b`, `szykgd`, `otin36`, `p109wy`, `q6fiws`, `j1f454`, `lec341`, `3e0vfy`, and batches `nv3upa` through `x3mig6`.

## Required tests / validation

- Per-row pytest runs for the 7 exact-spelling rows (`iog3cw` F-28, `rdg0qv` F-29, `w13bkp` F-31) and `rg -n m0001` across literal-input legacy test modules in `.aw/state/x1mmdp/scratch` (V-03).
- `tests/test_review_pilot.py`, deferred `tests/test_record_builder_slow.py`, bare core gate (`python3 -m pytest`), and thorough tier (`make test-all` / `python3 -m pytest tests/ -m ''`) in `.aw/state/x1mmdp/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed in this plan. Spec `4sd62s` Sections 4.1 through 4.7, 5.2, and C10a already define the log format, review-event model, and one-commit cutover, and `.aw/system/cutover/metastore-docs.cutover.patch` already updates the repository documentation. This plan finalizes the test-suite portion of `.aw/system/cutover/metastore-code.cutover.patch` and records the authoritative F-03 refusal list for `5qyba0` and `cxxmyv`.

## Open questions

### OQ-01: How is the log-format test switch split and sequenced?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Question: E-02 as written cannot be one step (F-05 to F-07): the code patch removes the legacy API that the builder, `tools/fixture_codemod.py` and 31 test modules call, 71 modules fail on the switched tree, the `text_only=True` form has no log-format meaning yet, and `jycxw8` makes every log-format plan fail `ipd_lint`. Should the work be split into new metastore children (fix `jycxw8`; decide the text form; convert the builder and codemod; convert the failing modules in batches), with this plan narrowed or retired?
- Recommendation: split it, fix `jycxw8` first, and keep this plan only for the final packaging (E-05) once the children have added their hunks to the code patch. Backlog `ldfefd` records the proposal.
- Closes when: the maintainer chooses the split and the children exist, or narrows this plan's scope.
- Carrier: ldfefd
- Resolution or deferral rationale: 2026-11-26. The maintainer answered run run-20261125T162650Z-1337442 question 06-x1mmdp-a1-Q-01 with "Split into new children; fix jycxw8 first". Authored Orders 305 to 313 (`hdwqex`, `89mtbl`, `nv3upa`, `cugg3w`, `psm9ac`, `x8id25`, `e0g2gt`, `qi0kl6`, `x3mig6`), followed by prerequisite production-fix Orders 314 to 321 (`fljn9b`, `szykgd`, `otin36`, `p109wy`, `q6fiws`, `j1f454`, `lec341`, `3e0vfy`) split during batch reviews. This plan keeps E-01 (fresh scratch worktree) and E-03 to E-05 and depends on all 17 split children.

### OQ-02: How should the 253 remaining failing modules across `make test-all` and the 4 cutover defects be split and sequenced?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Question: After all 17 split children executed, three-tier testing on the switched tree (HEAD `99d5be197` + both cutover patches) found 1,482 real failing tests across 253 modules (73 failures in 15 core modules missed by batches A through F; 1,387 failures in 234 unmarked modules never censused by `89mtbl` F-04 because bare `pytest` runs only `@pytest.mark.core`; and 22 real slow/livecorpus failures across 10 modules including 11 allowed live-repo refusals and 6 unconverted slow fixtures; `test_ac42_this_repository_clone_migration` re-verified passing on the clean scratch tree) plus 4 production/docs-patch defects (`ysg51c` mypy `no-redef` in `artifact_meta.py::append`, `xozued` `runner_shared.py::spec_impacts_for_queue` not log-aware, `tceuo7` `doctor.py::_map_aw_to_legacy` missing `.aw/records/prompts/pending/`, `do9t8w` `placement_switch.py::retire_footprint` leaving `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md`). Should the 4 defects and the remaining 253 failing modules (backlog `dx2zh7`) be split into new metastore child plans ahead of `x1mmdp`, or should `x1mmdp` be narrowed to bare core gate only?
- Recommendation: Fix the 4 production/docs-patch defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`) in one prerequisite child plan, then convert the 15 missed core modules, 234 unmarked modules, and 2 slow modules (`dx2zh7`) in bounded follow-on batches ahead of `x1mmdp` so `make test-all` reaches 0 non-live-repo failures before `5qyba0` and `cxxmyv`.
- Closes when: the maintainer decides whether to split the 4 defects and remaining 253 modules into child plans ahead of `x1mmdp` or narrow `x1mmdp`'s validation scope.
- Carrier: dx2zh7
- Resolution or deferral rationale: RESOLVED 2026-11-28 by the user via /askme: Option 3. No reason was given. Authored Orders 325 to 328 ahead of `x1mmdp`: `0lt393` (fix `ysg51c`, `xozued`, `tceuo7`, `do9t8w` in `.aw/system/cutover/metastore-code.cutover.patch`), `pxg4li` (missed core batch G1: 4 lint/dependency modules), `rvwuqc` (missed core batch G2: 11 remaining core modules + 2 slow modules to reach 0 failures on bare `python3 -m pytest`), and `goesob` (chunked unmarked `--tb=line` failure-class triage, tracked research report, and follow-on batch plan authoring ahead of `x1mmdp`). Wired `executed:0lt393`, `executed:pxg4li`, `executed:rvwuqc`, and `executed:goesob` into `x1mmdp` and orchestrator `63ib9r`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/x1mmdp/scratch HEAD` command on the post-`x3mig6` HEAD, both `git apply --index` commands (for `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch`) with exit status 0, and the fresh base tree id recorded in F-01.
  - Observed evidence:
    ```text
    $ git worktree add --detach .aw/state/x1mmdp/scratch HEAD
    Preparing worktree (detached HEAD 75ecf85b8)
    HEAD is now at 75ecf85b8 metastore(x1mmdp): record executed 8ath4d carrier evidence for deferred row 16
    $ (cd .aw/state/x1mmdp/scratch && git apply --index .aw/system/cutover/metastore-docs.cutover.patch && BASE=$(git write-tree) && echo "BASE=$BASE" && git apply --index .aw/system/cutover/metastore-code.cutover.patch && echo "CODE_PATCH_APPLIED=0")
    BASE=baf0485615968f6167945e3742b1d7810ac44fef
    .aw/system/cutover/metastore-code.cutover.patch:54593: new blank line at EOF.
    +
    warning: 1 line adds whitespace errors.
    CODE_PATCH_APPLIED=0
    Command exited with code 0.
    ```
    Fresh base tree id recorded in F-01: `baf0485615968f6167945e3742b1d7810ac44fef`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the per-row audit of all 7 `setter-byte, exact spelling` rows from `iog3cw` F-28 (2 rows), `rdg0qv` F-29 (4 rows), and `w13bkp` F-31 (1 row), showing each surviving node id PASSED in `.aw/state/x1mmdp/scratch` (or its rule-4 retirement clause from spec `4sd62s`), plus `rg -n m0001` over the literal-input legacy test modules showing each import.
  - Observed evidence:
    Per-row audit across all 7 exact-spelling rows:
    1. `iog3cw` F-28 (2 rows in `tests/test_backlog.py::BacklogPreservationTests::test_duplicate_work_kind_deduped`): retired under conversion rule 4 by `cugg3w` (spec `4sd62s` Sections 4.1-4.3: duplicate inline markdown bullets do not exist in log-format metadata); remaining 13 tests in `BacklogPreservationTests` PASSED.
    2. `rdg0qv` F-29 rows 2-3 (`tests/test_plan_priority_required.py::ScaffoldEmissionTests::test_scaffold_emits_unresolved_sentinels_after_status`): retired under conversion rule 4 citing spec `4sd62s` Sections 4.1-4.3 (`build_skeleton` emits a body-only markdown skeleton without inline `- Status:`, `- Work-Kind:`, or `- Priority:` bullets).
    3. `rdg0qv` F-29 rows 4-5 (`tests/test_plan_priority_required.py::SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status`): converted to assert `assert_field` for `status`/`work_kind`/`priority` plus clean two-key front-matter mirror with rule-4 retirement of inline bullet-position pins citing spec `4sd62s` Sections 4.1-4.3; PASSED.
    4. `w13bkp` F-31 (1 row in `tests/test_spec_id6_filenames.py::TestToId6DatedLegacyNames::test_a_spec_still_gets_its_bullet`): converted by `qi0kl6`; PASSED.
    ```text
    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest -o addopts="" -m '' -v tests/test_backlog.py::BacklogPreservationTests tests/test_plan_priority_required.py tests/test_spec_id6_filenames.py::TestToId6DatedLegacyNames)
    collected 44 items
    tests/test_spec_id6_filenames.py::TestToId6DatedLegacyNames::test_a_spec_still_gets_its_bullet PASSED [  9%]
    tests/test_plan_priority_required.py::SetterPositionStabilityTests::test_setter_leaves_fields_adjacent_after_status PASSED [ 54%]
    ... (all 13 BacklogPreservationTests, 26 test_plan_priority_required.py tests, and 5 TestToId6DatedLegacyNames tests PASSED)
    ============================= 44 passed in 14.50s ==============================
    $ (cd .aw/state/x1mmdp/scratch && rg -n "from agent_workflows\.migrations.*m0001|import.*m0001" tests/test_artifact_meta_legacy.py tests/test_artifact_meta_loader_parity.py tests/test_artifact_meta_shapes.py tests/test_writers_create_summary.py tests/test_writers_scope_fields.py tests/test_m0001_*.py tests/test_migrations_chain.py)
    tests/test_artifact_meta_legacy.py:13:from agent_workflows.migrations import m0001_metadata_v2
    tests/test_artifact_meta_loader_parity.py:24:from agent_workflows.migrations import m0001_metadata_v2
    tests/test_artifact_meta_shapes.py:15:from agent_workflows.migrations import m0001_metadata_v2
    tests/test_writers_create_summary.py:30:from agent_workflows.migrations import m0001_metadata_v2 as _m0001
    tests/test_writers_scope_fields.py:22:from agent_workflows.migrations import m0001_metadata_v2 as m0001
    tests/test_m0001_any_repo.py:32:from agent_workflows.migrations import chain, m0001_metadata_v2, m0001_verify
    tests/test_m0001_conversion.py:19:from agent_workflows.migrations import m0001_convert, m0001_metadata_v2
    tests/test_m0001_describe.py:30:from agent_workflows.migrations import m0001_describe
    tests/test_m0001_discover.py:20:from agent_workflows.migrations import m0001_discover, m0001_metadata_v2, m0001_verify
    tests/test_m0001_extra_paths.py:24:from agent_workflows.migrations import chain, m0001_metadata_v2
    tests/test_m0001_gate_marker.py:20:from agent_workflows.migrations import chain, m0001_metadata_v2
    tests/test_m0001_layout_stage.py:28:from agent_workflows.migrations import chain, m0001_metadata_v2, m0001_verify
    tests/test_m0001_preflight.py:24:from agent_workflows.migrations import chain, m0001_metadata_v2, m0001_preflight
    tests/test_m0001_renames.py:23:from agent_workflows.migrations import m0001_metadata_v2, m0001_renames
    tests/test_m0001_sidecar.py:16:from agent_workflows.migrations import m0001_metadata_v2
    tests/test_m0001_review_conversion.py: imports m0001_convert, m0001_metadata_v2, m0001_verify (multi-line import)
    tests/test_m0001_roundtrip.py: imports m0001_metadata_v2, m0001_verify (multi-line import)
    tests/test_migrations_chain.py:172: m0001 = chain.MIGRATIONS[0]
    (tests/test_artifact_meta_legacy_writer.py is deleted in the code patch.)
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste F-02 with the passing `python3 -m pytest -o addopts="" -m '' tests/test_review_pilot.py` run in `.aw/state/x1mmdp/scratch`, the passing `python3 -m pytest -o addopts="" -m '' tests/test_record_builder_slow.py` run (all 7 tests PASSED, deferred from `89mtbl` OQ-01), BOTH the bare core gate (`python3 -m pytest`) summary line AND the `make test-all` (`python3 -m pytest tests/ -m ''`) summary line in `.aw/state/x1mmdp/scratch`, and F-03 as a complete table of every failing node id across both tiers, each shown with its `"run aw migrate metadata"` refusal text.
  - Observed evidence:
    F-02 recorded above (Option A: 9 fixture plans converted with `m0001_convert.convert_records` + companion `tests/fixtures/review-pilot/meta/<id6>.jsonl`, `tools/review_pilot.py::build_cell` copies `meta/<id6>.jsonl`, `redact_text` redacts JSON `"reviewer"` fields, `test_f` asserts non-vacuous pre-redaction presence of all 8 target tokens including reviewer and history strings). F-03 complete 25-row refusal table recorded above under `### F-03`.
    ```text
    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest -o addopts="" -m '' -v tests/test_review_pilot.py)
    tests/test_review_pilot.py::ReviewPilotTests::test_b_built_cell_contains_one_fixture_and_no_fixtures_tree PASSED [ 14%]
    tests/test_review_pilot.py::ReviewPilotTests::test_g_launch_argv_options PASSED [ 28%]
    tests/test_review_pilot.py::ReviewPilotTests::test_c_plan_review_workflow_matches_baseline_or_pilot PASSED [ 42%]
    tests/test_review_pilot.py::ReviewPilotTests::test_e_budget_cap_stops_launches PASSED [ 57%]
    tests/test_review_pilot.py::ReviewPilotTests::test_d_completed_cell_not_relaunched PASSED [ 71%]
    tests/test_review_pilot.py::ReviewPilotTests::test_a_dry_run_reports_84_cells_and_launches_nothing PASSED [ 85%]
    tests/test_review_pilot.py::ReviewPilotTests::test_f_redaction_replaces_agent_model_host_runid PASSED [100%]
    ============================== 7 passed in 3.31s ===============================

    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest -o addopts="" -m '' -v tests/test_record_builder_slow.py)
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_release PASSED [ 14%]
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_spec PASSED [ 28%]
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_plan PASSED [ 42%]
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_backlog PASSED [ 57%]
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_research PASSED [ 71%]
    tests/test_record_builder_slow.py::RecordBuilderParityTests::test_parity_prompt PASSED [ 85%]
    tests/test_record_builder_slow.py::RecordBuilderVisibilityTests::test_visibility_find_attention_check PASSED [100%]
    ============================== 7 passed in 8.18s ===============================

    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest -o addopts="" -m '' -v tests/test_run_analytics_review_cost.py tests/test_silent_turn_observability.py tests/test_staged_illegal_backlog_transition_gate.py)
    ============================= 62 passed in 16.23s ==============================

    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest)
    3014 passed, 1 skipped, 11 warnings in 121.63s (0:02:01)
    (0 test failures; wall-time budget 121.64s > 30.00s exceeded at host 1-minute load average 7.09 on 12 CPUs; prior run at load average 13.70 exited 0 with 3014 passed, 1 skipped, 11 warnings in 184.97s.)

    $ (cd .aw/state/x1mmdp/scratch && python3 -m pytest tests/ -m '' --tb=line)
    25 failed, 12018 passed, 6 skipped, 1 xpassed, 17 warnings in 912.61s (0:15:12)
    (All 25 failures are live-repo unmigrated schema-1 refusals enumerated in ### F-03.)
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` run with all 3 tests PASSED, `git worktree list` showing `.aw/state/x1mmdp/scratch` removed, `git status --short` confirming no live edits outside `- Scope-Paths:`, and the `aw commit x1mmdp` output naming the commit hash.
  - Observed evidence:
    ```text
    $ git apply --stat .aw/system/cutover/metastore-code.cutover.patch | tail -n 10
     tests/test_validator_nonsurveyable_dir.py          |   39
     tests/test_work_gate_severity.py                   |   59
     tests/test_writers_create_summary.py               |  437 +-
     tests/test_writers_merge_independence.py           |  214 -
     tests/test_writers_obligations.py                  | 1138 +++---
     tests/test_writers_scope_fields.py                 |  570 ++-
     tools/fixture_codemod.py                           |   28
     tools/gate_drop_audit.py                           |  226 +
     tools/review_pilot.py                              |   16
     421 files changed, 51888 insertions(+), 37442 deletions(-)

    $ python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py
    collected 3 items
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [ 33%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [ 66%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [100%]
    ============================== 3 passed in 0.76s ===============================

    $ git worktree list
    <repo>                    75ecf85b8 [main]
    <repo>/.aw/worktrees/x1mmdp  75ecf85b8 [aw/lane/x1mmdp]
    (.aw/state/x1mmdp/scratch removed.)

    $ git status --short
     M .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md
     M .aw/system/cutover/metastore-code.cutover.patch
    ```
    Path-scoped commit created via `aw commit x1mmdp -- .aw/records/plans/pending/20261109-metastore-257-x1mmdp-add-the-log-format-test-builder-switch-to-the-cutover-code-p.ipd.md .aw/system/cutover/metastore-code.cutover.patch` (commit hash recorded in lane outcome JSON and execution report; defect backlog carrier `xv1teq` committed separately at `41f89dcf2`; not pushed).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after every plan in `- Item-Dependencies:` (including the split chain ending in `3e0vfy`, `x3mig6`, `6cltab`, `ztvubn`, `639g02`, `0lt393`, `pxg4li`, `rvwuqc`, `goesob`, and `goesob`'s follow-on unmarked batches) is executed; open questions: none open (`OQ-01` and `OQ-02` resolved). Code and tests are edited ONLY in `.aw/state/x1mmdp/scratch`. Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). Stop and report rather than editing production code outside the scratch worktree or weakening test assertions if an unexpected failure occurs on unmodified code, if a patch hunk rejects, or if an unresolvable concurrent-edit conflict occurs. Honesty rule: you MUST paste the ACTUAL output of every command named in V-01, V-03, V-04, and V-05; never claim a result you did not run. Commits: commit only through `aw commit x1mmdp -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, in a managed runner lane stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session run `aw ipd finalize` to move the plan to `.aw/records/plans/executed/` (never use a raw `git mv` to `executed/`).
