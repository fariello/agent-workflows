---
subject: 48coz-jup57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/48coz-jup57.jsonl; use aw show 48coz-jup57; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 48coz-jup57

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-331-48coz-jup57-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; `Set: metastore` orchestrator `49hok-bak49` (`E-240`, `V-240`, `E-179`, `E-13`), prerequisite `55div-hav77`, and successor `63jiq-tiq16`; and all 16 Batch U01 test modules in the post-patch tree via a read-only temporary git index. It found two `MEDIUM` and one `LOW` finding (`PR-001` through `PR-003`), all `Overall:Low` remediation risk and all fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 16 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/48coz-jup57/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 16 cohesive alphabetical test modules (134 class-(b) nodes).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, or regressing `@pytest.mark.core` tests inside mixed-tier modules (`tests/test_artifact_refs_rewrite.py`, `tests/test_artifact_rename.py`) would break downstream batches U02 through U10 and `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 16 Batch U01 test modules in the post-patch tree via a read-only temporary git index: research report `23paf-ner63` (Sections 1, 3, and 4 rows 1-2, 5-18); spec `45xew-rij49` Sections 4.1 through 4.4; orchestrator `49hok-bak49` (`E-240`, `V-240`, `E-179`, `E-13`), prerequisite `55div-hav77` (Order 330), and successor `63jiq-tiq16` (Order 332, `- Item-Dependencies: executed:48coz-jup57`); and all 16 test modules (`tests/test_action_table_runner_parity.py` through `tests/test_backlog_already_complete.py`), including inspecting `tests/test_artifact_adopt.py:633-650` (`validate_frontmatter` class-(b) assumption) and confirming mixed-tier `@pytest.mark.core` markers in `tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py`.
- Found: all 16 module paths exist and match `23paf-ner63` Section 4 (41 E-02 + 93 E-03 = 134 class-(b) nodes), plus 2 `REPO_ROOT` schema-1 refusal nodes listed in `23paf-ner63` Section 1 that were not named explicitly in `E-03`/`E-04`/`V-03`/`V-04` (`PR-001`), and mixed-tier core modules `test_artifact_refs_rewrite.py` and `test_artifact_rename.py` were not flagged in `E-02` (`PR-002`). All fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:55div-hav77`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `63jiq-tiq16`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `V-03` and `V-04` did not require pasting the `FAILED` lines proving the only remaining failures are the 2 exact allowed `REPO_ROOT` schema-1 refusal nodes (`PR-001`), and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/48coz-jup57/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently (stop-and-report guardrail for any newly verified production bug).
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including mixed-tier `@pytest.mark.core` modules `test_artifact_refs_rewrite.py` and `test_artifact_rename.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (8 modules in `E-02`, 8 modules in `E-03`), and `## Spec / documentation sync`.
- Found: unnamed `REPO_ROOT` refusal nodes and missing `FAILED`-line verification in `V-03`/`V-04` (`PR-001`); unflagged mixed-tier core modules in `E-02` and incomplete finalize scope-fence wording in gate (`PR-002`); prose polish and missing `F-05` static-audit anchor (`PR-003`). All fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). All three findings (`PR-001` through `PR-003`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, post-patch test modules, `s7-finalize.md`, and `technical-writing.md`). Two reversible review decisions are recorded in `### Decisions` (`D-1`, `D-2`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / Unnamed `REPO_ROOT` refusal nodes and missing `FAILED`-line verification in `E-03`, `E-04`, `V-03`, `V-04` | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:60-61`; `.aw/records/plans/pending/20261128-metastore-331-48coz-jup57-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md:6,69,73,163,167` | `48coz-jup57` referenced 2 allowed `REPO_ROOT` schema-1 refusal nodes without naming them, and `V-03`/`V-04` required only summary lines without pasting `FAILED` node IDs to prove the only remaining failures are those exact 2 nodes from `23paf-ner63` Section 1. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `tests/test_attention.py::NameGrammarAgreesWithTheNamingAuthorityTests::test_name_grammar_agrees_with_naming_authority` and `tests/test_attention_blind_spot.py::AttentionExemptionsAndNonRegressionsTests::test_live_repository_no_tree_drift` in `Scope`, `E-03`, `E-04`, `Project conventions`, `V-03`, and `V-04`, and required pasting `FAILED` lines in `V-03`/`V-04` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged mixed-tier core modules in `E-02` and incomplete finalize scope-fence wording in gate | Post-patch `tests/test_artifact_refs_rewrite.py`, `tests/test_artifact_rename.py` (`pytest.mark.core`); `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-331-48coz-jup57-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md:46-57,171,180` | Two E-02 modules (`tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py`) contain `@pytest.mark.core` tests alongside unmarked tests but were not flagged in `E-02`/`Project conventions`; `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording; and `V-05` did not explicitly state all collected guard tests passing with 0 failures. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged both mixed-tier core modules in `Scope`, `E-02`, and `Project conventions`, tightened `V-05` guard-test pass wording, and completed `--scope-reason`/`--scope-ack` finalize scope-fence wording in `## Approval and execution gate` (`D-2`). Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | P / Technical writing clarity, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-331-48coz-jup57-convert-unmarked-test-batch-u01-16-modules-action-table-runn.ipd.md:5-6,95-103` | `Concern` and `Scope` packed unexplained internal IDs into long sentences, and `## Findings` lacked a static-audit row (`F-05`) verifying all 16 module paths and post-patch fixture patterns. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern` and `Scope` with plain-language first-use explanations and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `E-02` through `E-04`, `Project conventions`, `V-03` through `V-05`, `## Findings`, `## Approval and execution gate` | Unnamed 2 live-repo refusal nodes; unflagged mixed-tier core modules; missing `FAILED`-line verification in `V-03`/`V-04`; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Named exact 2 `REPO_ROOT` refusal nodes and required `FAILED`-line verification in `V-03`/`V-04`; flagged mixed-tier core modules `test_artifact_refs_rewrite.py` and `test_artifact_rename.py`; clarified prose and first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `V-03` and `V-04` explicitly name the 2 allowed `REPO_ROOT` schema-1 refusal nodes from `23paf-ner63` Section 1 and require pasting `FAILED` lines? | Yes; name both exact node IDs (`test_name_grammar_agrees_with_naming_authority` and `test_live_repository_no_tree_drift`) and require pasting `FAILED` lines beside the summary line in `V-03`/`V-04`. | Leave only summary-line count checking (rejected: a bare `2 failed` summary cannot prove the 2 failures are the allowed live-repo nodes rather than unconverted class-(b) regressions). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:60-61`; `48coz-jup57:6,69,73,163,167`. | yes |
| D-2 | Should `E-02` and `Project conventions` call out the two mixed-tier `@pytest.mark.core` modules in Batch U01? | Yes; flag `tests/test_artifact_refs_rewrite.py` and `tests/test_artifact_rename.py` so the executor preserves passing core tests during unmarked fixture conversion. | Leave them unflagged until `E-04` runs bare `python3 -m pytest` (rejected: early awareness avoids rework during `E-02`). | Post-patch `tests/test_artifact_refs_rewrite.py`, `tests/test_artifact_rename.py`. | yes |
