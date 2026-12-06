---
subject: 15xim-gim51
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15xim-gim51.jsonl; use aw show 15xim-gim51; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 15xim-gim51

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-339-15xim-gim51-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed plans `97mac-xac31` (Step 0) and `85zam-nus69` (`F-02`); `Set: metastore` orchestrator `49hok-bak49` (`E-248`, `V-248`, Order 339 table row), prerequisite `10hod-wij11` (Order 338), successor `61ruf-bax31` (Order 340), and capstone `70pav-qiq66`; all 22 Batch U09 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch` (including detailed inspection of `tests/test_runner_resume_clears_stop.py`, `tests/test_runner_backlog_close_behavior.py`, and `tests/test_spec_production.py`); and cross-module imports across `tests/`. It found two `MEDIUM` and one `LOW` finding (`PR-001` through `PR-003`), all `Overall:Low` remediation risk and all fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 22 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/15xim-gim51/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 22 cohesive alphabetical test modules (141 class-(b) nodes, 0 unmarked class-(a) live-repo refusals).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, or breaking cross-module shared helpers (`_write_conforming_plan` and `_write_spec` in `tests/test_spec_production.py` imported by already-converted Batch U07 `74hep-xuw70` module `tests/test_production_baseline_same_commit.py`) would break earlier converted suites, downstream Batch U10 (`61ruf-bax31`), or capstone `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 22 Batch U09 test modules plus cross-module imports across `tests/`: research report `23paf-ner63` (Sections 1, 3, and 4 rows 185-206); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed plans `97mac-xac31` Step 0 and `85zam-nus69` F-02; orchestrator `49hok-bak49` (`E-248`, `V-248`), prerequisite `10hod-wij11` (Order 338), successor `61ruf-bax31` (Order 340, `- Item-Dependencies: executed:15xim-gim51`), and capstone `70pav-qiq66` (`- Item-Dependencies:` includes `executed:15xim-gim51`); `tests/test_metastore_cutover_code_patch.py`; and all 22 test modules (`tests/test_runner_active_conflict.py` through `tests/test_spec_production.py`), confirming 0 class-(a) unmarked live-repo refusals (`REPO_ROOT` in `tests/test_runner_backlog_close_behavior.py` is passed only to `_SIGNAL_SCRIPT`), confirming 0 `@pytest.mark.core`/`slow`/`livecorpus` markers across all 22 modules, confirming 7 `env_manual` setups in `tests/test_runner_resume_clears_stop.py`, and confirming `tests/test_production_baseline_same_commit.py` imports `_write_conforming_plan` and `_write_spec` from `tests/test_spec_production.py`.
- Found: hedged "0 non-live-repo failures" pass bar despite 0 unmarked live-repo refusals (`PR-001`); unflagged cross-module shared helper contract in `tests/test_spec_production.py`, `env_manual` multi-site detail in `tests/test_runner_resume_clears_stop.py`, and inaccurate mixed-tier core phrasing in `E-04` (`PR-002`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:10hod-wij11`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `61ruf-bax31`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `E-02`/`E-03`/`E-04`/`V-02`/`V-03`/`V-04` hedged with "0 non-live-repo failures" instead of strict 0 failures (exit 0) (`PR-001`); `E-04` referenced mixed-tier `@pytest.mark.core` modules when U09 has zero, `V-05` omitted "all collected guard tests passing with 0 failures", and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/15xim-gim51/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including cross-module shared helpers in `tests/test_spec_production.py` and runner-env hermeticity across all 7 `env_manual` setups in `tests/test_runner_resume_clears_stop.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (11 modules / 64 class-(b) nodes in `E-02`, 11 modules / 77 class-(b) nodes in `E-03`), and `## Spec / documentation sync`.
- Found: hedged unmarked pass bar (`PR-001`); unflagged cross-module helpers, multi-site `env_manual` detail, inaccurate mixed-tier core phrasing, and incomplete `V-05`/gate finalize scope-fence wording (`PR-002`); prose polish, singular/plural grammar on six 1-failure bullets, degenerate `Orders 340 through 340` range in `## Deferred / out of scope`, and missing `F-05` static-audit anchor (`PR-003`). Fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). All three findings (`PR-001` through `PR-003`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, the 22 Batch U09 modules, cross-module importers in `tests/`, `s7-finalize.md`, and `technical-writing.md`). Two reversible review decisions are recorded in `### Decisions` (`D-1`, `D-2`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / Hedged unmarked pass bar despite 0 live-repo refusals in Batch U09 | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-66,296-317`; `tests/test_runner_backlog_close_behavior.py:98,1136-1140`; `.aw/records/plans/pending/20261128-metastore-339-15xim-gim51-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md:6,31,59,75,79,83,107,165,169,173` | `23paf-ner63` Section 1 and Section 4 list 0 class-(a) live-repository schema-1 refusals across all 22 Batch U09 modules in the unmarked tier, yet `Scope`, `Goal`, `E-02` through `E-04`, and `V-02` through `V-04` hedged with "0 non-live-repo failures" and allowed unspecified `REPO_ROOT` failures instead of enforcing strict 0 failures (exit 0). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `Scope`, `Goal`, `E-02` through `E-04`, and `V-02` through `V-04` to require strict 0 failures (exit 0) across all unmarked Batch U09 runs and clarified `F-03` expects `none` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged cross-module helpers, multi-site `env_manual` detail, inaccurate mixed-tier core phrasing, and incomplete `V-05`/gate finalize wording | `tests/test_production_baseline_same_commit.py:34-37`; `tests/test_runner_resume_clears_stop.py:267,337,421,569,665,722,777`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-339-15xim-gim51-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md:6,46-80,97,177,186` | `tests/test_spec_production.py` exports `_write_conforming_plan` and `_write_spec` imported by already-converted Batch U07 (`74hep-xuw70`) module `tests/test_production_baseline_same_commit.py`, unflagged; `tests/test_runner_resume_clears_stop.py` constructs `env_manual` in 7 test methods (not one setup) and was not surfaced in `E-02`; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U09 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged `_write_conforming_plan`/`_write_spec` in `Scope`, `E-03`, `Project conventions`, and `F-05`, specified all 7 `env_manual` setups in `Scope`, `E-02`, and `Project conventions`, corrected `E-04` core-gate phrasing, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-2`). Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, degenerate deferred range, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-339-15xim-gim51-convert-unmarked-test-batch-u09-22-modules-runner-active-con.ipd.md:5-6,47,64-65,68-70,101-109,133` | `Concern` and `Scope` packed unexplained internal IDs (`10hod-wij11`, `55qer-tar83`, `m0001`, `F-02`) into dense parentheticals; six 1-failure module bullets (`E-02` #1 and `E-03` #2, #3, #6, #7, #8) read `1 class-(b) failures`; `## Deferred / out of scope` read `Orders 340 through 340 (61ruf-bax31 through 61ruf-bax31)`; and `## Findings` lacked a static-audit row (`F-05`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on all six 1-failure bullets, fixed the `## Deferred / out of scope` line to `Order 340 (61ruf-bax31)`, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `## Deferred / out of scope`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged "0 non-live-repo failures" bar despite 0 unmarked live-repo refusals; unflagged `_write_conforming_plan`/`_write_spec` in `tests/test_spec_production.py`; single-setup phrasing for `env_manual` in `tests/test_runner_resume_clears_stop.py`; inaccurate mixed-tier core phrasing in `E-04`; plural `1 class-(b) failures` on 6 bullets; degenerate `Orders 340 through 340 (61ruf-bax31 through 61ruf-bax31)` range; no `F-05` static-audit row; `V-05` and gate omitted strict guard-test and `--scope-reason`/`--scope-ack` wording | Strict 0 failures (exit 0) for `E-02` through `E-04` and `V-02` through `V-04` with `F-03` expecting `none`; flagged `_write_conforming_plan`/`_write_spec` and all 7 `env_manual` setups; corrected `E-04` core-gate phrasing, singular/plural grammar, first-use ID explanations, and `## Deferred / out of scope` wording; added `F-05`; tightened `V-05` and gate finalize scope-fence wording | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `E-02`, `E-03`, `E-04`, and `V-02` through `V-04` enforce strict 0 failures (exit 0) and expect `F-03` to be `none`? | Yes; require strict 0 failures (exit 0) across all unmarked Batch U09 runs because `23paf-ner63` Section 1 lists 0 unmarked live-repo refusals in Batch U09. | Keep hedged "0 non-live-repo failures" wording (rejected: a loose bar allows unconverted class-(b) failures to slip past without proving why any failure remains). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-66,296-317`; `tests/test_runner_backlog_close_behavior.py:98,1136-1140`. | yes |
| D-2 | Should `Scope`, `E-02`, `E-03`, and `Project conventions` explicitly flag `_write_conforming_plan`/`_write_spec` in `tests/test_spec_production.py` and all 7 `env_manual` setups in `tests/test_runner_resume_clears_stop.py`? | Yes; name the exported helpers imported by Batch U07 `tests/test_production_baseline_same_commit.py` and specify all 7 `env_manual` constructions in `tests/test_runner_resume_clears_stop.py` so Batch U09 preserves cross-batch compatibility and full lane hermeticity. | Leave helper imports and multi-site `env_manual` detail unmentioned (rejected: refactoring `tests/test_spec_production.py` would regress Batch U07, and fixing only one `env_manual` dict would leave other lane-sensitive tests flaky). | `tests/test_production_baseline_same_commit.py:34-37`; `tests/test_runner_resume_clears_stop.py:267,337,421,569,665,722,777`. | yes |
