---
subject: 46zek-tiz93
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/46zek-tiz93.jsonl; use aw show 46zek-tiz93; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 46zek-tiz93

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-335-46zek-tiz93-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed bootstrap plan `97mac-xac31` Step 0; `Set: metastore` orchestrator `49hok-bak49` (`E-244`, `V-244`, Order 335 table row), prerequisite `30dop-wot90` (Order 334), and successor `53kub-wov61` (Order 336); all 25 Batch U05 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch` (including detailed inspection of `tests/test_history_order.py`, `tests/test_installer_scaffold_preview_parity.py`, and all four `REPO_ROOT`-referencing modules); and cross-module imports across `tests/` (including `tests/test_loaded_code.py`). It found one `MEDIUM` and one `LOW` finding (`PR-001`, `PR-002`), both `Overall:Low` remediation risk and both fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 25 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/46zek-tiz93/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 25 cohesive alphabetical test modules (146 class-(b) nodes).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, regressing `@pytest.mark.core` class `ArtifactMetaHistoryMigrationTests` in mixed-tier module `tests/test_history_order.py`, or breaking `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` (imported by `tests/test_loaded_code.py` in Batch U06 `53kub-wov61`) would break downstream batches or capstone `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 25 Batch U05 test modules plus cross-module imports across `tests/`: research report `23paf-ner63` (Sections 1, 3, and 4 rows 89-115 excluding rows 104 `tests/test_install_inbox_lane.py` and 109 `tests/test_ipd_templates.py` owned by `55div-hav77`); spec `45xew-rij49` Sections 4.1 through 4.4; backlogs `49yar-win94` and `55qer-tar83`; executed plans `97mac-xac31` Step 0 and `85zam-nus69` F-02; orchestrator `49hok-bak49` (`E-244`, `V-244`), prerequisite `30dop-wot90` (Order 334), and successor `53kub-wov61` (Order 336, `- Item-Dependencies: executed:46zek-tiz93`); `tests/test_metastore_cutover_code_patch.py`; and all 25 test modules (`tests/test_history_date_clock.py` through `tests/test_limit_reach_check_search.py`), confirming `REPO_ROOT` in `tests/test_history_date_clock_residual.py`, `tests/test_index_check_agent_records.py`, `tests/test_index_write_agent_records.py`, and `tests/test_ipdrunner_runagy_shim.py` is used strictly for `PYTHONPATH` or shim script path, confirming `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present` is a rule-3 legacy-record fixture subject, and confirming four modules already carry hunks in `.aw/system/cutover/metastore-code.cutover.patch`.
- Found: mixed-tier `@pytest.mark.core` module `tests/test_history_order.py` (`ArtifactMetaHistoryMigrationTests`) and cross-module constant `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` (imported by `tests/test_loaded_code.py:246` in Batch U06 `53kub-wov61`) were unflagged (`PR-001`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:30dop-wot90`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `53kub-wov61`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures" / allowed-refusal boilerplate despite Batch U05 having zero `REPO_ROOT` schema-1 refusals; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-001`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/46zek-tiz93/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including mixed-tier `@pytest.mark.core` module `tests/test_history_order.py`, cross-module constant `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`, and rule-3 legacy fixture subject in `tests/test_installer_scaffold_preview_parity.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (13 modules / 43 nodes in `E-02`, 12 modules / 103 nodes in `E-03`), and `## Spec / documentation sync`.
- Found: unflagged mixed-tier core module and cross-module constant, hedged non-live-repo wording on a zero-live-repo batch, and incomplete gate finalize scope-fence wording (`PR-001`); prose polish, singular/plural grammar on 1-failure bullets, and missing `F-05` static-audit anchor (`PR-002`). Fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). Both findings (`PR-001`, `PR-002`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, the 25 Batch U05 modules, `tests/test_loaded_code.py`, `s7-finalize.md`, and `technical-writing.md`). One reversible review decision is recorded in `### Decisions` (`D-1`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged mixed-tier core module and cross-module constant, hedged live-repo failure bar, and incomplete finalize scope-fence wording | `tests/test_history_order.py:340-341`; `tests/test_loaded_code.py:246`; `tests/test_installer_scaffold_preview_parity.py:238-263`; `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-335-46zek-tiz93-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md:6,31,46-87,167-189` | Mixed-tier `@pytest.mark.core` module `tests/test_history_order.py` (`ArtifactMetaHistoryMigrationTests`) and cross-module constant `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS` (imported by `tests/test_loaded_code.py` in Batch U06 `53kub-wov61`) were unflagged; `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures" despite zero live-repo refusals in Batch U05; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged `tests/test_history_order.py`, `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`, and rule-3 legacy fixture subject in `tests/test_installer_scaffold_preview_parity.py` across `Scope`, `E-02`..`E-04`, and `Project conventions`, tightened `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04` to strict 0 failures (exit 0) and `F-03` to expected `none`, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-1`). Recommendation strength: very strong. |
| PR-002 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-335-46zek-tiz93-convert-unmarked-test-batch-u05-25-modules-history-date-cloc.ipd.md:5-6,50,56,59,67,71-72,104-112` | `Concern` and `Scope` packed unexplained internal IDs (`30dop-wot90`, `55qer-tar83`, `m0001`, `F-02`) into dense parentheticals, six 1-failure module bullets in `E-02` and `E-03` read `1 class-(b) failures`, and `## Findings` lacked a static-audit row (`F-05`) verifying all 25 module paths, counts, markers, already-patched modules, and cross-module contracts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on the six 1-failure bullets, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged "0 non-live-repo failures" on a zero-live-repo batch; unflagged mixed-tier core module `tests/test_history_order.py` and cross-module constant `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`; plural `1 class-(b) failures`; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Strict 0 failures (exit 0) bar across `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04`; flagged mixed-tier core module `tests/test_history_order.py`, cross-module constant `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`, and rule-3 legacy subject in `tests/test_installer_scaffold_preview_parity.py`; fixed singular/plural grammar; clarified first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should Batch U05 enforce a strict 0-failures (exit 0) bar and explicitly flag mixed-tier core module `tests/test_history_order.py` and `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`? | Yes; enforce 0 failures (exit 0) across all 25 modules (no live-repo refusals exist in U05 per `23paf-ner63` Section 1) and flag `tests/test_history_order.py`, `tests/test_hostdedup_third_host.py::SCRIPTED_HOST_LABELS`, and `tests/test_installer_scaffold_preview_parity.py` rule-3 legacy subject in `Scope`, `E-02`..`E-04`, `Project conventions`, and `F-05`. | Keep generic "0 non-live-repo failures" boilerplate and leave mixed-tier/cross-module constraints undocumented (rejected: weakens the acceptance bar on a zero-live-repo batch and risks breaking the core gate or Batch U06 `53kub-wov61`). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67`; `tests/test_history_order.py:340-341`; `tests/test_loaded_code.py:246`; `tests/test_installer_scaffold_preview_parity.py:238-263`. | yes |
