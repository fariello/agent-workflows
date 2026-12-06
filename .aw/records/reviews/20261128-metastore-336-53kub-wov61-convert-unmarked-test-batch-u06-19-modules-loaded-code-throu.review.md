---
subject: 53kub-wov61
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/53kub-wov61.jsonl; use aw show 53kub-wov61; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 53kub-wov61

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-336-53kub-wov61-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed bootstrap plan `97mac-xac31` Step 0; `Set: metastore` orchestrator `49hok-bak49` (`E-245`, `V-245`, Order 336 table row), prerequisite `46zek-tiz93` (Order 335), and successor `74hep-xuw70` (Order 337); all 19 Batch U06 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch` (including detailed inspection of `tests/test_orchestrator_retirement.py`, `tests/test_orchestrator_shape_composed.py`, and `tests/test_oc_runipd.py`); and cross-module imports across `tests/`. It found two `MEDIUM` and one `LOW` finding (`PR-001` through `PR-003`), all `Overall:Low` remediation risk and all fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 19 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/53kub-wov61/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 19 cohesive alphabetical test modules (140 class-(b) nodes plus 2 allowed class-(a) live-repo refusal nodes in `tests/test_orchestrator_retirement.py`).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, or breaking high-fanout shared test helpers (`_CONFORMING_PLAN`, `_conforming_plan_text`, `_init_repo_with_conforming_plan` in `tests/test_oc_runipd.py` imported by 19 test modules; `_init_git_repo` and `_write_conforming_plan` in `tests/test_orchestrator_retirement.py` imported by `tests/test_finalize_refusal_findings.py` in Batch U04 `30dop-wot90`) would break earlier converted batches, downstream batches, or capstone `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 19 Batch U06 test modules plus cross-module imports across `tests/`: research report `23paf-ner63` (Sections 1, 3, and 4 rows 116-134); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed plans `97mac-xac31` Step 0 and `85zam-nus69` F-02; orchestrator `49hok-bak49` (`E-245`, `V-245`), prerequisite `46zek-tiz93` (Order 335), and successor `74hep-xuw70` (Order 337, `- Item-Dependencies: executed:53kub-wov61`); `tests/test_metastore_cutover_code_patch.py`; and all 19 test modules (`tests/test_loaded_code.py` through `tests/test_orchestrator_shape_gate.py`), confirming none carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`, confirming the exact 2 live-repo refusal nodes in `tests/test_orchestrator_retirement.py`, confirming `REPO_ROOT` in `tests/test_oc_runipd.py` is `PYTHONPATH` only, and confirming `tests/test_orchestrator_shape_composed.py` reads raw markdown text without calling `artifact_meta`.
- Found: high-fanout cross-module helper contracts in `tests/test_oc_runipd.py` (19 importers) and `tests/test_orchestrator_retirement.py` (`tests/test_finalize_refusal_findings.py`) were unflagged (`PR-002`), and `V-03`/`V-04` did not require pasting `FAILED` lines naming the 2 exact allowed `REPO_ROOT` refusal nodes (`PR-001`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:46zek-tiz93`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `74hep-xuw70`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `E-02`/`V-02` hedged with "0 non-live-repo failures" despite E-02 having zero live-repo refusals; `V-03`/`V-04` omitted pasting `FAILED` lines proving the only remaining failures are the 2 exact allowed `tests/test_orchestrator_retirement.py` nodes (`PR-001`); `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U06 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/53kub-wov61/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including high-fanout cross-module helpers in `tests/test_oc_runipd.py` and `tests/test_orchestrator_retirement.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (10 modules / 83 nodes in `E-02`, 9 modules / 57 class-(b) nodes in `E-03`), and `## Spec / documentation sync`.
- Found: missing `FAILED`-line verification for the 2 allowed live-repo refusal nodes and hedged E-02 bar (`PR-001`); unflagged high-fanout cross-module helpers, inaccurate mixed-tier core phrasing in `E-04`, and incomplete gate finalize scope-fence wording (`PR-002`); prose polish, singular/plural grammar on 1-failure bullets, and missing `F-05` static-audit anchor (`PR-003`). Fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). All three findings (`PR-001` through `PR-003`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, the 19 Batch U06 modules, cross-module importers in `tests/`, `s7-finalize.md`, and `technical-writing.md`). Two reversible review decisions are recorded in `### Decisions` (`D-1`, `D-2`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / Missing `FAILED`-line verification for the 2 allowed `REPO_ROOT` refusal nodes and hedged `E-02`/`V-02` bar | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:63-64`; `tests/test_orchestrator_retirement.py:496-542,1070-1086`; `.aw/records/plans/pending/20261128-metastore-336-53kub-wov61-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md:58,72,76-80,104,161-172` | `E-02` and `V-02` hedged with "0 non-live-repo failures" even though E-02 has zero live-repo refusal nodes; `E-03`, `E-04`, `V-03`, and `V-04` did not name the 2 exact allowed `tests/test_orchestrator_retirement.py` refusal nodes or require pasting `FAILED` lines beside the summary output to prove no class-(b) failures remain; and `F-03` read `(or none)` instead of stating the 2 expected nodes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02` and `V-02` to strict 0 failures (exit 0), named both exact allowed `tests/test_orchestrator_retirement.py` nodes in `E-03`, `E-04`, `F-03`, `V-03`, and `V-04`, and required pasting `FAILED` lines in `V-03`/`V-04` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged high-fanout cross-module helpers, inaccurate mixed-tier phrasing, and incomplete finalize scope-fence wording | `tests/test_oc_runipd.py:2989-2992`; `tests/test_orchestrator_retirement.py:2015-2027`; `tests/test_finalize_refusal_findings.py:19`; `tests/test_inlane_retirement_lands.py:23-26`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-336-53kub-wov61-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md:6,46-78,173-183` | `tests/test_oc_runipd.py` exports `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` imported by 19 test modules across earlier and later batches, and `tests/test_orchestrator_retirement.py` exports `_init_git_repo` and `_write_conforming_plan` imported by `tests/test_finalize_refusal_findings.py` (Batch U04 `30dop-wot90`), both unflagged; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U06 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged both cross-module helper contracts in `Scope`, `E-02`, `E-03`, `Project conventions`, and `F-05`, corrected `E-04` core-gate phrasing, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-2`). Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-336-53kub-wov61-convert-unmarked-test-batch-u06-19-modules-loaded-code-throu.ipd.md:5-6,47,63,98-106` | `Concern` and `Scope` packed unexplained internal IDs (`46zek-tiz93`, `55qer-tar83`, `m0001`, `F-02`, `F-03`) into dense parentheticals, two 1-failure module bullets (`E-02` #1 and `E-03` #2) read `1 class-(b) failures`, and `## Findings` lacked a static-audit row (`F-05`) verifying all 19 module paths, counts, markers, live-repo refusal nodes, and cross-module helper contracts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on both 1-failure bullets, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged `E-02`/`V-02` despite zero live-repo refusals in E-02; missing `FAILED`-line verification naming the 2 exact allowed `tests/test_orchestrator_retirement.py` nodes in `V-03`/`V-04`; unflagged high-fanout helpers in `tests/test_oc_runipd.py` and `tests/test_orchestrator_retirement.py`; inaccurate mixed-tier core phrasing in `E-04`; plural `1 class-(b) failures`; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Strict 0 failures (exit 0) for `E-02`/`V-02`; named exact 2 allowed `tests/test_orchestrator_retirement.py` refusal nodes and required pasting `FAILED` lines in `V-03`/`V-04`; flagged cross-module helpers in `tests/test_oc_runipd.py` and `tests/test_orchestrator_retirement.py`; corrected `E-04` core-gate phrasing and singular/plural grammar; clarified first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `E-02`/`V-02` enforce strict 0 failures (exit 0) while `V-03`/`V-04` explicitly name the 2 allowed `tests/test_orchestrator_retirement.py` refusal nodes and require pasting `FAILED` lines? | Yes; require exit 0 for E-02 (no live-repo refusals in E-02) and require pasting `FAILED` lines in `V-03`/`V-04` naming the exact 2 `tests/test_orchestrator_retirement.py` nodes from `23paf-ner63` Section 1. | Leave summary-only wording across E-02..E-04 (rejected: a bare `2 failed` count cannot prove the 2 failures are the allowed live-repo refusal nodes rather than unconverted class-(b) failures). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:63-64`; `tests/test_orchestrator_retirement.py:496-542,1070-1086`. | yes |
| D-2 | Should `Scope`, `E-02`, `E-03`, and `Project conventions` explicitly flag the shared helpers exported by `tests/test_oc_runipd.py` and `tests/test_orchestrator_retirement.py`? | Yes; flag `_CONFORMING_PLAN`, `_conforming_plan_text`, and `_init_repo_with_conforming_plan` (19 importers) and `_init_git_repo`/`_write_conforming_plan` (`tests/test_finalize_refusal_findings.py`) so Batch U06 preserves cross-batch compatibility. | Leave cross-module helper imports unmentioned (rejected: refactoring or renaming those helpers during U06 conversion would break already-converted batches U01..U05 and downstream suites). | `tests/test_oc_runipd.py:2989-2992`; `tests/test_orchestrator_retirement.py:2015-2027`; `tests/test_finalize_refusal_findings.py:19`; `tests/test_inlane_retirement_lands.py:23-26`. | yes |
