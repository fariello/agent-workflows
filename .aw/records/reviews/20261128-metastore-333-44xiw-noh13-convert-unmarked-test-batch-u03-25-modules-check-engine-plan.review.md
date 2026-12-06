---
subject: 44xiw-noh13
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/44xiw-noh13.jsonl; use aw show 44xiw-noh13; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 44xiw-noh13

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-333-44xiw-noh13-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed bootstrap plan `97mac-xac31` Step 0; `Set: metastore` orchestrator `49hok-bak49` (`E-242`, `V-242`, Order 333 table row), prerequisite `63jiq-tiq16` (Order 332), and successor `30dop-wot90` (Order 334); all 25 Batch U03 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch`; and cross-module imports across `tests/` (including `tests/test_subtest_row_verdicts.py`, `tests/test_limit_reach_check_search.py`, `tests/test_run_proposal_channel.py`, and `tests/test_completion_stale_notice.py`). It found one `MEDIUM` and one `LOW` finding (`PR-001`, `PR-002`), both `Overall:Low` remediation risk and both fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 25 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/44xiw-noh13/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 25 cohesive alphabetical test modules (110 class-(b) nodes).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, or breaking cross-module test helpers and table contracts imported by downstream batches (`tests/test_executed_transition_gate_e2e.py` imported by `tests/test_subtest_row_verdicts.py` in U10 `61ruf-bax31`; `_create_minimal_repo` in `tests/test_check_engine_release_gate.py` imported by `tests/test_limit_reach_check_search.py` in U05 `46zek-tiz93`; `_git_head`, `_patched_env`, and `_provision_companion_repos` in `tests/test_companion_runner_integration.py` imported by `tests/test_run_proposal_channel.py` in U08 `10hod-wij11`; `_DropInFixture` in `tests/test_completion.py` imported by `tests/test_completion_stale_notice.py`) would break downstream batches or capstone `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 25 Batch U03 test modules plus cross-module imports across `tests/`: research report `23paf-ner63` (Sections 1, 3, and 4 rows 39-64 excluding row 44 `tests/test_check_severity_tally.py` owned by `55div-hav77`); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed plans `97mac-xac31` Step 0 and `85zam-nus69` F-02; orchestrator `49hok-bak49` (`E-242`, `V-242`), prerequisite `63jiq-tiq16` (Order 332), and successor `30dop-wot90` (Order 334, `- Item-Dependencies: executed:44xiw-noh13`); `tests/test_metastore_cutover_code_patch.py`; and all 25 test modules (`tests/test_check_engine_plan_date_filename.py` through `tests/test_explicit_dir_non_project.py`), confirming none carry `@pytest.mark.core`, only `tests/test_completion.py::CompletionInstallSubprocessTests` carries `@pytest.mark.slow`, `REPO_ROOT` in `tests/test_date_reader_clock_parity.py` and `tests/test_explicit_dir_non_project.py` is used strictly for `PYTHONPATH`, and all failures are class-(b) fixture or inline-assertion conversions.
- Found: all 25 module paths exist and match `23paf-ner63` Section 4 (70 E-02 + 40 E-03 = 110 class-(b) nodes, 0 live-repo refusals), and none are modified in `.aw/system/cutover/metastore-code.cutover.patch` yet; four cross-module test symbol/table contracts into Batch U03 modules were unflagged in `Scope`, `E-02`, `E-03`, and `Project conventions` (`PR-001`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:63jiq-tiq16`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `30dop-wot90`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures" / allowed live-repo refusal boilerplate despite Batch U03 having zero `REPO_ROOT` schema-1 refusals; `E-04` mentioned `@pytest.mark.core` tests "inside mixed-tier modules" even though none of the 25 U03 modules carry `@pytest.mark.core`; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-001`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/44xiw-noh13/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including cross-module test helpers and table contracts imported by downstream batches U05 `46zek-tiz93`, U08 `10hod-wij11`, U10 `61ruf-bax31`, and `tests/test_completion_stale_notice.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (13 modules / 70 nodes in `E-02`, 12 modules / 40 nodes in `E-03`), and `## Spec / documentation sync`.
- Found: unflagged cross-module test contracts, hedged non-live-repo wording on a zero-live-repo batch, inaccurate mixed-tier core phrasing in `E-04`, and incomplete gate finalize scope-fence wording (`PR-001`); prose polish, singular/plural grammar on 1-failure module bullets, and missing `F-05` static-audit anchor (`PR-002`). Fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). Both findings (`PR-001`, `PR-002`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, the 25 Batch U03 modules, cross-module importers in `tests/`, `s7-finalize.md`, and `technical-writing.md`). One reversible review decision is recorded in `### Decisions` (`D-1`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged cross-module test contracts, hedged live-repo failure bar, inaccurate mixed-tier phrasing, and incomplete finalize scope-fence wording | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67,106`; `tests/test_subtest_row_verdicts.py:19,142-286`; `tests/test_limit_reach_check_search.py:33`; `tests/test_run_proposal_channel.py:2223-2227`; `tests/test_completion_stale_notice.py:26`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-333-44xiw-noh13-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md:6,31,46-86,167-189` | Four cross-module test symbol/table contracts into Batch U03 modules (`tests/test_executed_transition_gate_e2e.py` driven by `tests/test_subtest_row_verdicts.py` in U10 `61ruf-bax31`; `tests/test_check_engine_release_gate.py::_create_minimal_repo`; `tests/test_companion_runner_integration.py` helpers; `tests/test_completion.py::_DropInFixture` and `@pytest.mark.slow` class) were unflagged; `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures" despite zero live-repo refusals in Batch U03; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U03 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged all four cross-module test symbol/table contracts in `Scope`, `E-02`, `E-03`, and `Project conventions`, tightened `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04` to strict 0 failures (exit 0) and `F-03` to expected `none`, corrected `E-04` core-gate phrasing, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-1`). Recommendation strength: very strong. |
| PR-002 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-333-44xiw-noh13-convert-unmarked-test-batch-u03-25-modules-check-engine-plan.ipd.md:5-6,49,55,66,70,72,76,104-112` | `Concern` and `Scope` packed unexplained internal IDs (`63jiq-tiq16`, `55qer-tar83`, `m0001`, `F-02`) into dense parentheticals, six 1-failure module bullets in `E-02` and `E-03` read `1 class-(b) failures`, and `## Findings` lacked a static-audit row (`F-05`) verifying all 25 module paths, failure counts, markers, and cross-module contracts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on the six 1-failure bullets, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged "0 non-live-repo failures" on a zero-live-repo batch; unflagged cross-module test symbol/table contracts; inaccurate mixed-tier core phrasing in `E-04`; plural `1 class-(b) failures`; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Strict 0 failures (exit 0) bar across `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04`; flagged all four cross-module test contracts (`tests/test_executed_transition_gate_e2e.py`, `tests/test_check_engine_release_gate.py`, `tests/test_companion_runner_integration.py`, `tests/test_completion.py`); corrected `E-04` core-gate phrasing and singular/plural grammar; clarified first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should Batch U03 enforce a strict 0-failures (exit 0) bar and explicitly flag the four cross-module test symbol/table contracts? | Yes; enforce 0 failures (exit 0) across all 25 modules (no live-repo refusals exist in U03 per `23paf-ner63` Section 1) and flag the four cross-module test contracts in `E-02`, `E-03`, `Project conventions`, and `F-05`. | Keep generic "0 non-live-repo failures" boilerplate and leave cross-module imports undocumented (rejected: weakens the acceptance bar on a zero-live-repo batch and risks breaking downstream batches U05, U08, and U10 during mechanical conversion). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67,106`; `tests/test_subtest_row_verdicts.py:19,142-286`; `tests/test_limit_reach_check_search.py:33`; `tests/test_run_proposal_channel.py:2223-2227`; `tests/test_completion_stale_notice.py:26`. | yes |
