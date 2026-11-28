# Review findings: ipd 8ath4d

- Subject-Id: 8ath4d
- Subject-Type: ipd
- Reviewed-At: 2026-11-28
- Reviewer: antigravity/gemini
- Verdict: APPROVE WITH REVISIONS APPLIED

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `6wh98r` (Sections 1, 3, and 4); spec `4sd62s` Sections 4.1 through 4.4; backlogs `dx2zh7` and `ldfefd`; executed plans `2k5t16` (Step 0) and `89mtbl` (`F-02`); `Set: metastore` orchestrator `63ib9r` (`E-249`, `V-249`, Order 340 table row), prerequisite `0udx0g` (Order 339), and capstone `x1mmdp` (Order 257); all 25 Batch U10 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch` (including detailed inspection of `tests/test_specs_recursive_read.py`, `tests/test_specs_releases_descriptive_safety.py`, `tests/test_subtest_row_verdicts.py`, `tests/test_typed_queue_entries.py`, and `tests/test_usage_refusal_agent_record.py`); and cross-module imports across `tests/`. It found two `MEDIUM` and one `LOW` finding (`PR-001` through `PR-003`), all `Overall:Low` remediation risk and all fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 25 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/8ath4d/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 25 cohesive alphabetical test modules (109 class-(b) nodes, 0 unmarked class-(a) live-repo refusals).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, dropping the existing `g45vyv` patch hunk in `tests/test_specs_recursive_read.py`, or breaking cross-module shared helpers (`_build_queue_for_selector`/`_make_test_repo`/`_write_plan` in `tests/test_typed_queue_entries.py` imported by already-passing `tests/test_failed_safely_live_writers.py` and `tests/test_manifest_entry_selectable.py`; `REQUIRED_LEAVES`/`_capture_cli` in `tests/test_usage_refusal_agent_record.py` imported by Batch U09 `0udx0g` module `tests/test_shared_flag_honored.py`) would break earlier converted suites or capstone `x1mmdp`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 25 Batch U10 test modules plus cross-module imports across `tests/`: research report `6wh98r` (Sections 1, 3, and 4 rows 207-233 excl. class-(c) `test_staged_illegal_backlog_transition_gate.py` and class-(a) `test_term.py`); spec `4sd62s` Sections 4.1 through 4.4; backlogs `dx2zh7` and `ldfefd`; executed plans `2k5t16` Step 0 and `89mtbl` F-02; orchestrator `63ib9r` (`E-249`, `V-249`), prerequisite `0udx0g` (Order 339), and capstone `x1mmdp` (`- Item-Dependencies:` includes `executed:8ath4d`); `tests/test_metastore_cutover_code_patch.py`; and all 25 test modules (`tests/test_spec_review_attestation.py` through `tests/test_work_gate_severity.py`), confirming 0 class-(a) unmarked live-repo refusals, 0 `REPO_ROOT` references, and 0 `@pytest.mark.core`/`slow`/`livecorpus` markers across all 25 modules, confirming `tests/test_specs_releases_descriptive_safety.py` calls removed Phase-B `specs._render_new_spec`, confirming `tests/test_subtest_row_verdicts.py` drives 5 tests from `tests/test_executed_transition_gate_e2e.py`, confirming `tests/test_specs_recursive_read.py` already carries a `g45vyv` hunk in `.aw/system/cutover/metastore-code.cutover.patch`, and confirming cross-module helper imports in `tests/test_failed_safely_live_writers.py`, `tests/test_manifest_entry_selectable.py`, and `tests/test_shared_flag_honored.py`.
- Found: hedged "0 non-live-repo failures" pass bar despite 0 unmarked live-repo refusals (`PR-001`); unflagged cross-module shared helpers, existing `g45vyv` patch hunk in `tests/test_specs_recursive_read.py`, and inaccurate mixed-tier core phrasing in `E-04` (`PR-002`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:0udx0g`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`3ekfua`, `m5z8h9`, `x1mmdp`), and `## Approval and execution gate` execution contract.
- Found: `E-02`/`E-03`/`E-04`/`V-02`/`V-03`/`V-04` hedged with "0 non-live-repo failures" instead of strict 0 failures (exit 0) (`PR-001`); `E-04` referenced mixed-tier `@pytest.mark.core` modules when U10 has zero, `V-05` omitted "all collected guard tests passing with 0 failures", and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/8ath4d/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including cross-module shared helpers in `tests/test_typed_queue_entries.py` and `tests/test_usage_refusal_agent_record.py` and the existing `g45vyv` patch hunk in `tests/test_specs_recursive_read.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (13 modules / 63 class-(b) nodes in `E-02`, 12 modules / 46 class-(b) nodes in `E-03`), and `## Spec / documentation sync`.
- Found: hedged unmarked pass bar (`PR-001`); unflagged cross-module helpers, existing `g45vyv` hunk, inaccurate mixed-tier core phrasing, and incomplete `V-05`/gate finalize scope-fence wording (`PR-002`); prose polish, singular/plural grammar on four 1-failure bullets, and missing `F-05` static-audit anchor (`PR-003`). Fixed in place.
- Spec and documentation sync check: verified spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). All three findings (`PR-001` through `PR-003`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`6wh98r`, the 25 Batch U10 modules, `.aw/system/cutover/metastore-code.cutover.patch`, cross-module importers in `tests/`, `s7-finalize.md`, and `technical-writing.md`). Two reversible review decisions are recorded in `### Decisions` (`D-1`, `D-2`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / Hedged unmarked pass bar despite 0 live-repo refusals in Batch U10 | `.aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md:52-66,318-344`; `.aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md:6,31,61,78,82,86,110,166,170,174` | `6wh98r` Section 1 and Section 4 list 0 class-(a) live-repository schema-1 refusals (and 0 `REPO_ROOT` references) across all 25 Batch U10 modules, yet `Scope`, `Goal`, `E-02` through `E-04`, and `V-02` through `V-04` hedged with "0 non-live-repo failures" and allowed unspecified `REPO_ROOT` failures instead of enforcing strict 0 failures (exit 0). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `Scope`, `Goal`, `E-02` through `E-04`, and `V-02` through `V-04` to require strict 0 failures (exit 0) across all unmarked Batch U10 runs and clarified `F-03` expects `none` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged cross-module helpers, existing `g45vyv` patch hunk, inaccurate mixed-tier core phrasing, and incomplete `V-05`/gate finalize wording | `tests/test_failed_safely_live_writers.py:25-29`; `tests/test_manifest_entry_selectable.py:19-23`; `tests/test_shared_flag_honored.py:48`; `.aw/system/cutover/metastore-code.cutover.patch` (`tests/test_specs_recursive_read.py`); `tests/test_subtest_row_verdicts.py:19,140-290`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md:6,46-83,100,178,187` | `tests/test_typed_queue_entries.py` exports `_build_queue_for_selector`, `_make_test_repo`, and `_write_plan` imported by already-passing `tests/test_failed_safely_live_writers.py` and `tests/test_manifest_entry_selectable.py`, and `tests/test_usage_refusal_agent_record.py` exports `REQUIRED_LEAVES` and `_capture_cli` imported by Batch U09 (`0udx0g`) `tests/test_shared_flag_honored.py`, both unflagged; `tests/test_specs_recursive_read.py` already carries a `g45vyv` retirement hunk in `.aw/system/cutover/metastore-code.cutover.patch`; `tests/test_subtest_row_verdicts.py` was not surfaced in `E-03`; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U10 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged both shared helper contracts, the `tests/test_specs_recursive_read.py` `g45vyv` hunk, and `tests/test_subtest_row_verdicts.py` in `Scope`, `E-02`, `E-03`, `Project conventions`, and `F-05`, corrected `E-04` core-gate phrasing, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-2`). Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-340-8ath4d-convert-unmarked-test-batch-u10-25-modules-spec-review-attes.ipd.md:5-6,52,70,71,73,104-112` | `Concern` and `Scope` packed unexplained internal IDs (`0udx0g`, `ldfefd`, `m0001`, `F-02`) into dense parentheticals; four 1-failure module bullets (`E-02` #6 and `E-03` #6, #7, #9) read `1 class-(b) failures`; and `## Findings` lacked a static-audit row (`F-05`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on all four 1-failure bullets, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged "0 non-live-repo failures" bar despite 0 unmarked live-repo refusals; unflagged shared helpers (`test_typed_queue_entries`, `test_usage_refusal_agent_record`) and existing `g45vyv` hunk in `tests/test_specs_recursive_read.py`; inaccurate mixed-tier core phrasing in `E-04`; plural `1 class-(b) failures` on 4 bullets; no `F-05` static-audit row; `V-05` and gate omitted strict guard-test and `--scope-reason`/`--scope-ack` wording | Strict 0 failures (exit 0) for `E-02` through `E-04` and `V-02` through `V-04` with `F-03` expecting `none`; flagged both cross-module helper contracts, the `g45vyv` patch hunk, and `tests/test_subtest_row_verdicts.py` in `E-03`; corrected `E-04` core-gate phrasing, singular/plural grammar, and first-use ID explanations; added `F-05`; tightened `V-05` and gate finalize scope-fence wording | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `E-02`, `E-03`, `E-04`, and `V-02` through `V-04` enforce strict 0 failures (exit 0) and expect `F-03` to be `none`? | Yes; require strict 0 failures (exit 0) across all unmarked Batch U10 runs because `6wh98r` Section 1 lists 0 unmarked live-repo refusals in Batch U10 and none of the 25 modules reference `REPO_ROOT`. | Keep hedged "0 non-live-repo failures" wording (rejected: a loose bar allows unconverted class-(b) failures to slip past without proving why any failure remains). | `.aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md:52-66,318-344`. | yes |
| D-2 | Should `Scope`, `E-02`, `E-03`, and `Project conventions` explicitly flag shared helpers (`test_typed_queue_entries`, `test_usage_refusal_agent_record`) and the existing `g45vyv` patch hunk in `tests/test_specs_recursive_read.py`? | Yes; name both exported helper contracts and the existing `g45vyv` patch hunk so Batch U10 preserves already-passing suites (`tests/test_failed_safely_live_writers.py`, `tests/test_manifest_entry_selectable.py`), Batch U09 (`tests/test_shared_flag_honored.py`), and prior `g45vyv` cutover edits. | Leave shared helper imports and existing patch hunks unmentioned (rejected: refactoring those helpers or overwriting the hunk during U10 would regress already-passing suites or earlier cutover edits). | `tests/test_failed_safely_live_writers.py:25-29`; `tests/test_manifest_entry_selectable.py:19-23`; `tests/test_shared_flag_honored.py:48`; `.aw/system/cutover/metastore-code.cutover.patch` (`tests/test_specs_recursive_read.py`). | yes |
