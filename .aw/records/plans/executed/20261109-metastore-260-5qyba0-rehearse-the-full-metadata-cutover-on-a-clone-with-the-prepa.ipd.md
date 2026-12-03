# IPD: Rehearse the full metadata cutover on a clone with the prepared patches

- Date: 2026-11-09
- Kind: child
- Concern: `cxxmyv` E-17 rehearsed the whole cutover on a clone during the attended turn, after the code switch had been written there. With the switch now prepared as the docs and code patches (`90iqr1` family and `2k5t16` family) and the demonstrations as a script (`33vxoi`), the rehearsal can run BEFORE the attended cutover turn, on a `git clone --no-hardlinks` copy, without touching this checkout or `main` (spec `4sd62s` 5.2, C10a). It proves the one-commit mechanism (`clors0` E-19 extra-path argument) on a full copy, and rehearses the demonstration script on a migrated tree. Round-3 split, research `nj8zdp`.
- Scope: In a gitignored clone of the maintainer's main checkout: apply both patches, copy the sidecar and the description journal, run both test tiers on the switched unmigrated tree, run `aw migrate metadata --apply` without `--force` with the extra-path argument, check the one commit and both tiers, run the demonstration script; record the exact invocation for `cxxmyv`. Edits only this plan.
- Scope-Paths: .aw/records/plans/pending/20261109-metastore-260-5qyba0-rehearse-the-full-metadata-cutover-on-a-clone-with-the-prepa.ipd.md
- Item-Dependencies: executed:0p4b6x, executed:0zylig, executed:1ajqaa, executed:33vxoi, executed:3xpxrk, executed:4kxuec, executed:4xjdl3, executed:60mazt, executed:696d5y, executed:7qoo4v, executed:830ru9, executed:87rvs2, executed:90iqr1, executed:9ho69g, executed:aqc3m6, executed:clors0, executed:dcerjg, executed:g5hpbb, executed:heujjc, executed:i1gsan, executed:i7wzcf, executed:iog3cw, executed:k40g6i, executed:mozn7l, executed:n8c11t, executed:rdg0qv, executed:tub3ir, executed:w13bkp, executed:wej4v0, executed:ya4ee4, executed:zgyna1
- Status: executed
- Readiness: go-pending-approval
- Review-Depth: standard
- From-Spec: 4sd62s
- Work-Kind: feature
- Priority: high
- Blocks-Release: next
- Attended: required
- Set: metastore
- Order: 260
- Highest E allocated: 05
- Author: opencode its_direct/pt3-claude-opus-5.5-1m-us
- Id: 5qyba0

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 5qyba0 verified (set metastore, attempt 2).
- 2026-12-03 note (antigravity/gemini): added Orders 349-354 (executed:7qoo4v, executed:4kxuec, executed:k40g6i, executed:heujjc, executed:mozn7l, executed:830ru9 graduating 4t4kjv, nkg7am, j0ld00, lern3a, wi0btu, g2x1a4 from run-20261202T185923Z-2748870 and open AC-10/AC-11 blockers) to Item-Dependencies ahead of retrying 5qyba0.
- 2026-12-02 note (antigravity/gemini): added Orders 346-348 (executed:9ho69g, executed:696d5y, executed:4xjdl3 graduating kljpwc, g3ovsb, owalp5 from run-20261201T214211Z-960006) to Item-Dependencies ahead of retrying 5qyba0.
- 2026-12-01 note (antigravity/gemini): added Orders 341-345 (executed:0p4b6x, executed:wej4v0, executed:n8c11t, executed:i1gsan, executed:3xpxrk graduating blnx50, xlensb, w2g712, hei7g6, lhwdtb from run-20261130T043438Z-3007337) plus executed:i7wzcf (o97nzp AC-41 case 4) to Item-Dependencies ahead of retrying 5qyba0.
- 2026-11-18 same-status (aw set): Add executed:60mazt per maintainer decision on g5hpbb-ac42-order08-circular-dependency
- 2026-11-16 approved (aw set): status set to approved

- 2026-11-14 reviewed (antigravity/gemini-3.8-flash): /plan-review (antigravity/gemini-3.8-flash): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-09 to-review (opencode its_direct/pt3-claude-opus-5.5-1m-us): split from cxxmyv (round 3, research nj8zdp guidance).

## Goal

Prove, on a full copy of this repository and before the attended turn, that the prepared patches plus `aw migrate metadata --apply` produce ONE commit that passes every hook and both test tiers, and that the demonstration script runs on the migrated tree; hand `cxxmyv` the exact invocation.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare the clone

- [x] E-01 In the maintainer's main checkout, record `git status --porcelain | sha256sum` in F-01, ensure the clone parent directory exists (`mkdir -p tmp/`), then `git clone --no-hardlinks . tmp/cxxmyv-rehearsal`. In the clone, apply `.aw/system/cutover/metastore-docs.cutover.patch` and then `.aw/system/cutover/metastore-code.cutover.patch` with `git apply` (working tree only, not committed), delete the two patch files, `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py` (as `cxxmyv` E-08 does), and copy the history sidecar and the `tub3ir` description journal into the clone so no new model call is made.
  - Depends on: none
  - Expected outcome: the clone holds the switched, patched, unmigrated tree with the sidecar and journal; this checkout is untouched.
  - Execution state: performed

### Task group 2: rehearse

- [x] E-02 In the clone, rehearse `cxxmyv` E-09 on the switched, unmigrated tree: run the bare core gate and `make test-all`; the only allowed failures are the tests `x1mmdp` F-03 lists ("run `aw migrate metadata`" refusals). Then run `aw migrate metadata` (dry run). Any other failure or a census refusal stops here: report it as a defect in the patch-writing plan that owns the failing file.
  - Depends on: E-01
  - Expected outcome: both tiers pass except the listed refusals; the dry run is clean.
  - Execution state: performed

- [x] E-03 In the clone, run `aw migrate metadata --apply` without `--force`, passing the task group 2 paths (every file the two patches touched or deleted) through the `clors0` E-19 extra-path argument (spec 5.2 step 7 as amended there), and let the migration's one `aw commit --no-plan` run through every installed hook. If the docs patch's hunks under `.aw/records/` (the records READMEs) trip the uncommitted-records preflight, find a form that needs no `--force`. Stop condition: if no form produces ONE commit containing both the migration and the patched paths without `--force` and without `--no-verify`, stop and report to the maintainer; do not write a new mechanism. Record the exact invocation in F-02.
  - Depends on: E-02
  - Expected outcome: one commit holds the migrated records and every patched path and passes every installed hook; F-02 holds the invocation.
  - Execution state: performed

- [x] E-04 In the clone, on the migrated commit, run the bare core gate and `make test-all` (0 failed), then `bash .aw/system/cutover/metastore-acceptance-demo.sh` from this checkout against the clone (`all` section, with the `tub3ir` F-02 before values) and record each criterion's pass or fail in F-03. A failing criterion is reported against the plan that owns it; it does not stop this plan unless the script itself is broken (then report against `33vxoi`).
  - Depends on: E-03
  - Expected outcome: both tiers pass on the migrated clone; F-03 has one row per criterion.
  - Execution state: performed

### Task group 3: clean up

- [x] E-05 Delete the clone and every demo clone the script made; confirm `git status --porcelain | sha256sum` of this checkout equals F-01; commit this plan's findings through `aw commit 5qyba0 -- <this plan>`; never push.
  - Depends on: E-04
  - Expected outcome: no clone remains; this checkout is unchanged apart from this plan; one path-scoped commit.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The sidecar lives only in the main checkout (spec 5.2 step 1, 3c), so this plan is `Attended: required` and runs there; all mutation happens in the clone.
- The step-1 preflight refuses uncommitted change under `.aw/records/` (`dcerjg` E-04 condition (2)); E-03 must show a form that passes it.
- `cxxmyv` Step 0 records that the one-commit mechanism is proven only by this rehearsal (its review's named feasibility risk).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git status --porcelain \| sha256sum` in executing lane worktree `.aw/worktrees/5qyba0` at `main` tip `356d6d85e8ad1e5978179716da0ee05e75879553` (2026-12-03, after maintainer staged gitignored `.aw/records/history.jsonl` and `.aw/state/durable/migrations/m0001/descriptions.jsonl` into the worktree per attended decision). | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  -` |
| F-02 | Proven in `tmp/cxxmyv-rehearsal` with all `.pre-commit-config.yaml` hooks installed (`pre-commit install`), no `--force`, no `--no-verify` -> single commit `071c604ae2b5c1a26c8adccfb92b365c463db82a` (`9602 files changed, 126690 insertions(+), 253620 deletions(-)`), clean `git status --porcelain`, `aw check meta` 0 findings across 3,726 records, `aw sanitize --agent` clean across 11,192 files, and repeat `--apply` no-op (`metadata_schema is 2; nothing to do`). | Exact invocation for `cxxmyv` E-10: `mapfile -t EXTRA_PATHS < <(git status --porcelain=v1 -uall \| cut -c4-)` then `aw migrate metadata --apply --describe-host oc --describe-model uri/its_direct/pt1-glm-4.7-flash-us --include-paths "${EXTRA_PATHS[@]}"` (pass `--describe-limit 0` instead of `--describe-host`/`--describe-model` when `descriptions.jsonl` already covers every record on HEAD). Passing `-uall` expands untracked directories such as `tests/fixtures/review-pilot/meta/*.jsonl` into explicit file paths (`--include-paths` refuses directories) and explicitly covers the 10 patched files under `.aw/records/` outside `meta/`, clearing the step-1 `UNCOMMITTED` preflight without `--force`. Note: 4 patched test files (`tests/test_ipd_lint.py`, `tests/test_ipd_templates.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_v_item_evidence_durability.py`) were auto-reformatted by the pre-commit hooks and succeeded on `aw commit`'s single automatic retry. |
| F-03 | `bash .aw/system/cutover/metastore-acceptance-demo.sh tmp/cxxmyv-rehearsal all --plan-id6 cxxmyv --before-plan-bytes 31029 --before-find-cold-ms 855.5 --before-find-warm-ms 843.6 --before-attention-cold-ms 6356.7 --before-attention-warm-ms 6517.7` (exit 0; `SUMMARY: passed=15 failed=0`; before/after checkout status match: `EQUAL`). See table `### F-03` below. | All 15 acceptance criteria printed by `metastore-acceptance-demo.sh` passed on the migrated rehearsal clone (`passed=15 failed=0`). |

### F-03: Per-criterion results of `metastore-acceptance-demo.sh` on the migrated clone

| AC label | Result | Observed detail from script output |
|---|---|---|
| `AC-1` | PASS | 0 outside hits (spec 4sd62s AC-1; `artifact_meta.py` internal=22; surviving hits only in `artifact_meta.py` and `migrations/m0001_*.py`) |
| `AC-1b` | PASS | 0 legacy bullet blocks across 5,363 tracked records (`meta_logs=3726`); `HEAD~1` has no `.aw/records/meta` |
| `AC-7` | PASS | `python3 -m agent_workflows check meta --agent` exited 0 with `total=0`, `checked=3726` |
| `AC-9` | PASS | No tracked or on-disk `INDEX.json`, `INDEX.md`, or `STATUS.md`; package hits only in migration cleanup modules |
| `AC-11` | PASS | `CURRENT_METADATA_SCHEMA=2` unpatched; `tests/test_migrations_chain.py` + `tests/test_install_migrate_prompt.py` and all 3 unpatched probe cases passed |
| `AC-30` | PASS | No `records/history.jsonl` in `git status --porcelain --ignored` or ignore templates |
| `AC-36` | PASS | `meta_logs=3726`, `queried_records=3726`, `with_short_description=3726`, `without_short_description=0` (`glm-4.7-flash-abliterated`: 3356, `uri/its_direct/pt1-glm-4.7-flash-us`: 62) |
| `AC-41` | PASS | 0 legacy names, 0 Set+order collisions, `show --history` displays current name |
| `AC-2` | PASS | Depth-1 `file://` clone `rev-list=1` and `show --history` succeeded |
| `AC-3` | PASS | Two-branch status changes merged cleanly without conflict |
| `AC-6` | PASS | `aw set` diff and `finalize` diff (with unset and scope fields) captured |
| `AC-16` | PASS | `attention --check` exited 0; raw executed transition and non-append log edit refused |
| `AC-31` | PASS | `rename` and `group` events logged (`has_from_path=False`); no `history.jsonl` sidecar created |
| `AC-34` | PASS | `artifact_paths` shows old path (`checkpoint`) then new path (`rename`) for `wvlk84` and old path resolves |
| `AC-13` | PASS | Measurements completed (no target value asserted): `cxxmyv` 31029 -> 26820 bytes; `aw find plans` cold 855.5 -> 5323.2 ms, warm 843.6 -> 5301.6 / 5271.8 ms; `aw attention` cold 6356.7 -> 13922.7 ms, warm 6517.7 -> 14097.3 / 13973.8 ms; typical executed plan log (`xzlu9b`) 4602 bytes (9 events), single append 835.85 ms; journal 3666/3666 ok, 0 failed |

## Proposed changes (ordered, validatable)

1. E-01: clone with both patches, sidecar and journal.
2. E-02: pre-migration test tiers and dry run verification on the switched tree.
3. E-03: migration apply with extra-path argument and single commit check.
4. E-04: post-migration test tiers and acceptance demonstration script execution.
5. E-05: clean up rehearsal clone and commit findings.

```mermaid
flowchart TD
    A["E-01: Clone repository to tmp/cxxmyv-rehearsal<br/>Apply docs & code cutover patches<br/>Copy sidecar and description journal"] --> B["E-02: Run pre-migration core gate & test-all<br/>Verify census & dry-run aw migrate metadata"]
    B --> C["E-03: Execute aw migrate metadata --apply<br/>with extra-path argument in clone<br/>Verify single cutover commit"]
    C --> D["E-04: Run post-migration test tiers<br/>Execute metastore-acceptance-demo.sh<br/>Record per-criterion findings"]
    D --> E["E-05: Clean up rehearsal & demo clones<br/>Verify repository integrity sha256sum<br/>Commit findings in this plan"]
```

## Deferred / out of scope (with reason)

- The real migration and the one cutover commit in this checkout (spec 5.2, C10a).
  - Carrier: cxxmyv

## Scope check

- Over-scope: none.
- Under-scope: none. `cxxmyv` E-17 maps to E-01, E-03, E-04 and E-05; E-02 adds an early rehearsal of `cxxmyv` E-09, which `cxxmyv` still runs for real.

## Required tests / validation

- Both tiers twice in the clone, the migration apply, the demo script (V-02 to V-04).

## Spec / documentation sync

No spec change. If F-02 shows the spec 5.2 step 7 text (amended by `clors0` E-19) is incomplete, stop and report rather than amend.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste F-01, the clone command line, both `git apply` commands with exit 0, `git -C tmp/cxxmyv-rehearsal status --short | wc -l`, and `ls -l` of the copied sidecar and journal in the clone.
  - Observed evidence: F-01 (`git status --porcelain | sha256sum` on `.aw/worktrees/5qyba0` at `356d6d85e8ad1e5978179716da0ee05e75879553`): `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  -`. Clone command: `mkdir -p tmp/ && git clone --no-hardlinks . tmp/cxxmyv-rehearsal` (exit 0, `Updating files: 100% (7452/7452), done.`). Patches applied inside `tmp/cxxmyv-rehearsal`: `git apply .aw/system/cutover/metastore-docs.cutover.patch` (`DOCS_PATCH_EXIT=0`) and `git apply .aw/system/cutover/metastore-code.cutover.patch` (`CODE_PATCH_EXIT=0`). Removed `.aw/system/cutover/metastore-docs.cutover.patch`, `.aw/system/cutover/metastore-code.cutover.patch`, `tests/test_metastore_cutover_patch.py`, and `tests/test_metastore_cutover_code_patch.py`. `git -C tmp/cxxmyv-rehearsal status --short | wc -l` -> `479` (`git -C tmp/cxxmyv-rehearsal status --porcelain=v1 -uall | wc -l` -> `487`). Copied sidecar and journal (`ls -ln` equivalent sizes/timestamps in clone): `-rw-r--r-- 1 1000 1000  260322 Dec  3 09:30 tmp/cxxmyv-rehearsal/.aw/records/history.jsonl` (510 lines) and `-rw-r--r-- 1 1000 1000 1588115 Dec  3 09:30 tmp/cxxmyv-rehearsal/.aw/state/durable/migrations/m0001/descriptions.jsonl` (3,660 lines).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the core gate and `make test-all` summary lines in the clone with each failing node id listed beside its `x1mmdp` F-03 row, and the dry-run result line showing no census refusal.
  - Observed evidence: Pre-migration bare core gate (`(cd tmp/cxxmyv-rehearsal && python3 -m pytest)`): `3073 passed, 1 skipped, 11 warnings in 72.70s (0:01:12)` (0 test failures; exit 1 solely from 30.00s core wall-time budget under host load 4.96 on 12 CPUs; matches `x1mmdp` F-03 0 core failures). Pre-migration `make test-all` (`(cd tmp/cxxmyv-rehearsal && make test-all)`): `21 failed, 12082 passed, 6 skipped, 1 xpassed, 17 warnings in 519.68s (0:08:39)` — all 21 failing node ids are a strict subset of `x1mmdp` F-03 (0 unexpected failures; rows 16, 17, 22, 25 now pass): `tests/test_agent_record_guard.py::HonestyBoundSubprocessTests::test_attention_json_with_home_path_refuses` (F-03 #1), `tests/test_agent_surface_conformance.py::test_mutation_exemption_registry_contract` (F-03 #2), `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` (F-03 #3), `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift` (F-03 #4), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_all_closed_pipe` (F-03 #5), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_agent_closed_pipe` (F-03 #6), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_closed_pipe` (F-03 #7), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_json_control_closed_pipe` (F-03 #8), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_find_plans_paths_closed_pipe` (F-03 #9), `tests/test_broken_pipe_exit.py::TestBrokenPipeExit::test_search_plans_paths_shutdown_flush_closed_pipe` (F-03 #10), `tests/test_family_root_agent_conformance.py::test_family_root_agent_conformance[migrate]` (F-03 #11), `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_checker_rejects_stale_owner` (F-03 #12), `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd::test_e05_spec_5_5_table_owner_ids_resolve` (F-03 #13), `tests/test_ipd_dependency_check.py::FromSpecDanglingRuleTests::test_current_repo_has_no_from_spec_findings` (F-03 #14), `tests/test_ipd_dependency_check.py::GrandfatheringTests::test_current_repo_not_mass_failed` (F-03 #15), `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_a_no_op_invariants` (F-03 #18), `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_b_sensitivity_and_insensitivity` (F-03 #19), `tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus::test_corpus_group_c_identity_and_disjointness` (F-03 #20), `tests/test_orchestrator_retirement.py::MembershipReadsThePlansTree::test_membership_resolution_edge_cases_and_repo_corpus` (F-03 #21), `tests/test_research_unsafe_field.py::TestResearchUnsafeField::test_non_regression_live_research_tree_clean` (F-03 #23), `tests/test_term.py::ColorDepthEndToEndLadderTests::test_end_to_end_ladder_observable_ansi_rendering` (F-03 #24). Dry run (`aw migrate metadata --dry-run --describe-limit 0 --include-paths "${EXTRA_PATHS[@]}"`, 487 paths, exit 0): `AW Metadata Migration (m0001 - Dry Run)`; `INFO Status: dry_run`; `INFO Sidecar: present (510 records)`; `INFO Queued events: 506 across 343 record(s)`; `INFO Orphans: 4`; `INFO Renames: 34 entries (28 minted, 6 preserved)`; `INFO Citations: 1368 substituted, 0 ambiguity warnings`; `Field Census (3726 records, 1637 reviews): Distinct bullet names before first ##: 81; Unknown-field refusals: 0; Unparseable-value refusals: 0; Unclassifiable files (left untouched): 0`; `INFO Descriptions: generated=0, reused=3412, failed=0, could-not-ask=0, total cost=0.000000, mean cost per call=0.000000, limit-skipped=6`; `OK round trip: pass (replayed=3726, reviews=1637, leak_fail=0, leak_warn=320)`; `INFO Dry run only; no files changed. Re-run without --dry-run to execute.`
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `aw migrate metadata --apply` output (no `--force`), the commit output with every hook result, `git show --stat` listing the migrated records and the patched paths in one commit, and F-02 as written.
  - Observed evidence: Pre-commit hooks installed in clone (`pre-commit install` -> `.git/hooks/pre-commit`, `.git/hooks/pre-merge-commit`, `.git/hooks/pre-push`). Apply command (F-02, no `--force`, no `--no-verify`, maintainer approved generating the 6 stale descriptions modified on 2026-12-02/03 after the journal's 2026-12-02 entries): `mapfile -t EXTRA_PATHS < <(git status --porcelain=v1 -uall | cut -c4-)` (487 paths) then `aw migrate metadata --apply --describe-host oc --describe-model uri/its_direct/pt1-glm-4.7-flash-us --include-paths "${EXTRA_PATHS[@]}"` (exit 0). Apply output: `AW Metadata Migration (m0001 - Apply)`; `INFO Status: applied`; `INFO Sidecar: present (510 records)`; `INFO Queued events: 506 across 343 record(s)`; `INFO Orphans: 4`; `INFO Renames: 34 entries (28 minted, 6 preserved)`; `INFO Citations: 1368 substituted, 0 ambiguity warnings`; `Field Census (3726 records, 1637 reviews): Unknown-field refusals: 0, Unparseable-value refusals: 0, Unclassifiable files: 0`; `INFO Descriptions: generated=6, reused=3412, failed=0, could-not-ask=0, total cost=0.014194, mean cost per call=0.002366`; `OK round trip: pass (replayed=3726, reviews=1637, leak_fail=0, leak_warn=320)`; `OK Applied 9177 file operation(s) (commit 071c604ae2b5c1a26c8adccfb92b365c463db82a).`. Commit/hook result recorded in `journal.json::commit_result`: `{"commit_sha": "071c604ae2b5c1a26c8adccfb92b365c463db82a", "detail": "committed 9635 path(s) as 071c604ae2b5c1a26c8adccfb92b365c463db82a (the pre-commit hooks fixed tests/test_ipd_lint.py, tests/test_ipd_templates.py, tests/test_scope_paths_status_agnostic.py, tests/test_v_item_evidence_durability.py and the commit succeeded on a single retry)", "status": "committed"}`; `steps.preflight`: `ok=true, lock_overridden=false, worktree_overridden=false, overridden=[]`. Explicit per-hook check (`pre-commit run --hook-stage pre-commit --from-ref 356d6d85e --to-ref HEAD`, exit 0): `trim trailing whitespace: Passed`, `fix end of files: Passed`, `check yaml: (no files to check)Skipped`, `check for added large files: Passed`, `Detect hardcoded secrets: Passed`, `ruff: Passed`, `ruff-format: Passed`, `no local leaks in tracked files: Passed`, `no raw plan->executed commit (use aw ipd finalize): Passed`, `no untooled plan status change (use aw set): Passed`, `static type gate on staged changes (new mypy errors vs HEAD): Passed`. `git log -n 2 --oneline`: `071c604ae chore(migrate): apply m0001 metadata-v2 migration` above `356d6d85e`; `git status --porcelain`: empty. `git show --stat HEAD` summary: `9602 files changed, 126690 insertions(+), 253620 deletions(-)` (breakdown: 3,726 `.aw/records/meta/*`, 5,374 `.aw/records/<other>`, 44 `.aw/system/*` including deleted `metastore-code.cutover.patch` and `metastore-docs.cutover.patch`, `.aw/config/project.json`, `.aw/.gitignore`, `.aw/AGENT_QUICKSTART.md`, `.aw/QUICKSTART.md`, `.aw/inbox/README.md`, `AGENTS.md`, `CHANGELOG.md`, `DECISIONS.md`, `TODO.md`, `.gitignore`, 70 `agent_workflows/*`, 4 `docs/*`, 371 `tests/*` including deleted `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py`, and 3 `tools/*`). Post-apply checks: `aw check meta` -> `0 metadata drift findings across 3726 record(s)` (exit 0); `aw sanitize --agent` -> `outcome: clean, exit: 0, checked: 11192, findings: 0`; repeat `aw migrate metadata --apply --describe-limit 0` -> `OK metadata_schema is 2; nothing to do` (exit 0). F-02 written as above.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the core gate and `make test-all` summary lines on the migrated clone with 0 failed, and F-03 with one row per AC label the script printed.
  - Observed evidence: Post-migration bare core gate (`(cd tmp/cxxmyv-rehearsal && python3 -m pytest)`): `3073 passed, 1 skipped, 11 warnings in 118.50s (0:01:58)` (exit 0, 0 failed). Post-migration `make test-all` (`(cd tmp/cxxmyv-rehearsal && make test-all)`): `12103 passed, 6 skipped, 1 xpassed, 17 warnings in 527.23s (0:08:47)` (exit 0, 0 failed). Acceptance demo script (`bash .aw/system/cutover/metastore-acceptance-demo.sh tmp/cxxmyv-rehearsal all --plan-id6 cxxmyv --before-plan-bytes 31029 --before-find-cold-ms 855.5 --before-find-warm-ms 843.6 --before-attention-cold-ms 6356.7 --before-attention-warm-ms 6517.7`, exit 0): `SUMMARY: passed=15 failed=0` (`AC-1`, `AC-1b`, `AC-7`, `AC-9`, `AC-11`, `AC-30`, `AC-36`, `AC-41`, `AC-2`, `AC-3`, `AC-6`, `AC-16`, `AC-31`, `AC-34`, `AC-13` all PASS, recorded row-by-row in `### F-03` above; `checkout status match: EQUAL`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `ls tmp/` showing no rehearsal or demo clone, the after `git status --porcelain | sha256sum` equal to F-01, and the `aw commit` output naming the commit hash.
  - Observed evidence: Deleted `tmp/cxxmyv-rehearsal` (plus the two temporary staged gitignored files `.aw/records/history.jsonl` and `.aw/state/durable/migrations/m0001/descriptions.jsonl` in `.aw/worktrees/5qyba0`; `metastore-acceptance-demo.sh` had already deleted `tmp/cxxmyv-demo`). `ls -A tmp/` -> empty (0 entries; no rehearsal or demo clone remains; empty `tmp/` removed). After cleanup, `git status --porcelain | sha256sum` -> `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  -` (equal to F-01). Path-scoped commit output: `aw commit: committed 1 path(s): 95bae2a0833d5a6268e5020dfcdd790cf4638809` (`aw sanitize --agent` clean: `exit: 0, checked: 7447, findings: 0`; never pushed).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`), with the maintainer present, in the main checkout that holds the history sidecar, and after every plan in `- Item-Dependencies:` is executed (`1ajqaa`, `87rvs2`, `90iqr1`, `aqc3m6`, `clors0`, `dcerjg`, `g5hpbb`, `iog3cw`, `rdg0qv`, `w13bkp`, `ya4ee4`, `zgyna1`, `tub3ir`, `0zylig`, `33vxoi`). The runner must not dispatch this plan unattended (`- Attended: required`).

Scope fence: the paths in `- Scope-Paths:` are a declaration; a needed file outside the fence is edited and then justified at finalize (`--scope-reason`), and a declared path left unmodified is acknowledged (`--scope-ack`). In this checkout, production code is untouched; all mutation, patching, and testing happen strictly within the clone `tmp/cxxmyv-rehearsal`.

Safety: if any prerequisite artifact (`.aw/system/cutover/metastore-docs.cutover.patch`, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-acceptance-demo.sh`, the history sidecar, or the `tub3ir` description journal) is absent, stop and report immediately: that is an unsafe condition, not a scope question.

Honesty rule: paste the ACTUAL output of every command named above (pre- and post-migration test tiers, dry run, migration apply, demo script results, and sha256 checksums); never claim a result you did not run. Never pass `--force` or `--no-verify`.

Commits: in this checkout, commit only through `aw commit 5qyba0 -- <this plan>`; never `git add -A`, a bare `git add`, or `git commit -a`; never push.

Lifecycle transition: the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; an attending hand executor runs `aw ipd finalize 5qyba0` itself.
