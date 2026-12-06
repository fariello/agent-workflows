---
subject: 63jiq-tiq16
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/63jiq-tiq16.jsonl; use aw show 63jiq-tiq16; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 63jiq-tiq16

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-332-63jiq-tiq16-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `23paf-ner63` (Sections 1, 3, and 4); spec `45xew-rij49` Sections 4.1 through 4.4; `Set: metastore` orchestrator `49hok-bak49` (`E-241`, `V-241`, `E-179`, `E-13`), prerequisite `48coz-jup57`, and successor `44xiw-noh13`; and all 20 Batch U02 test modules in the post-patch tree via a read-only temporary git index (including detailed inspection of `tests/test_check_ci_local_parity.py` and `tests/test_check_engine_metadata_region.py`). It found one `MEDIUM` and one `LOW` finding (`PR-001`, `PR-002`), both `Overall:Low` remediation risk and both fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 20 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/63jiq-tiq16/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 20 cohesive alphabetical test modules (136 class-(b) nodes).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, or regressing `@pytest.mark.core` tests inside mixed-tier module `tests/test_backlog_metadata_duplicate_and_gate_summary.py` would break downstream batches U03 through U10 and `70pav-qiq66`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 20 Batch U02 test modules in the post-patch tree via a read-only temporary git index: research report `23paf-ner63` (Sections 1, 3, and 4 rows 19-38); spec `45xew-rij49` Sections 4.1 through 4.4; orchestrator `49hok-bak49` (`E-241`, `V-241`, `E-179`, `E-13`), prerequisite `48coz-jup57` (Order 331), and successor `44xiw-noh13` (Order 333, `- Item-Dependencies: executed:63jiq-tiq16`); and all 20 test modules (`tests/test_backlog_close_evidence_plan_disposition.py` through `tests/test_check_engine_metadata_region.py`), confirming mixed-tier `@pytest.mark.core` markers in `tests/test_backlog_metadata_duplicate_and_gate_summary.py` and confirming `tests/test_check_ci_local_parity.py` and `tests/test_check_engine_metadata_region.py` failures are class-(b) `text_only=True` / inline-text fixtures.
- Found: all 20 module paths exist and match `23paf-ner63` Section 4 (90 E-02 + 46 E-03 = 136 class-(b) nodes, 0 live-repo refusals); mixed-tier core module `tests/test_backlog_metadata_duplicate_and_gate_summary.py` was not flagged in `E-02` (`PR-001`). Fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:48coz-jup57`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`80vax-jod12`, `55div-hav77`, `44xiw-noh13`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `E-02`..`E-04` and `V-02`..`V-04` hedged with "0 non-live-repo failures" despite Batch U02 having zero `REPO_ROOT` schema-1 refusals, `V-05` did not specify all collected guard tests passing with 0 failures, and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-001`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/63jiq-tiq16/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including mixed-tier `@pytest.mark.core` module `tests/test_backlog_metadata_duplicate_and_gate_summary.py`), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (10 modules in `E-02`, 10 modules in `E-03`), and `## Spec / documentation sync`.
- Found: unflagged mixed-tier core module, hedged non-live-repo wording on a zero-live-repo batch, and incomplete gate finalize scope-fence wording (`PR-001`); prose polish and missing `F-05` static-audit anchor (`PR-002`). Fixed in place.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). Both findings (`PR-001`, `PR-002`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`23paf-ner63`, post-patch test modules, `s7-finalize.md`, and `technical-writing.md`). One reversible review decision is recorded in `### Decisions` (`D-1`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged mixed-tier core module, hedged live-repo failure bar, and incomplete finalize scope-fence wording | Post-patch `tests/test_backlog_metadata_duplicate_and_gate_summary.py` (`pytest.mark.core`); `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-332-63jiq-tiq16-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md:46-82,162-184` | Mixed-tier `@pytest.mark.core` module `tests/test_backlog_metadata_duplicate_and_gate_summary.py` was not flagged in `E-02`/`Project conventions`; `E-02`..`E-04` and `V-02`..`V-04` hedged with "0 non-live-repo failures" even though Batch U02 has zero `REPO_ROOT` schema-1 refusal nodes; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged `tests/test_backlog_metadata_duplicate_and_gate_summary.py` in `Scope`, `E-02`, `E-04`, and `Project conventions`, tightened `E-02`..`E-04` and `V-02`..`V-04` to strict 0 failures (exit 0), tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-1`). Recommendation strength: very strong. |
| PR-002 | LOW | IN-SCOPE | P / Technical writing clarity, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-332-63jiq-tiq16-convert-unmarked-test-batch-u02-20-modules-backlog-close-evi.ipd.md:5-6,99-107` | `Concern` and `Scope` packed unexplained internal IDs into dense sentences, and `## Findings` lacked a static-audit row (`F-05`) verifying all 20 module paths and post-patch fixture patterns. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Hedged "0 non-live-repo failures" on a zero-live-repo batch; unflagged mixed-tier core module; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Strict 0 failures (exit 0) bar across `Goal`, `E-02`..`E-04`, and `V-02`..`V-04`; flagged mixed-tier core module `tests/test_backlog_metadata_duplicate_and_gate_summary.py`; clarified prose and first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should Batch U02 enforce a strict 0-failures (exit 0) bar and flag mixed-tier core module `tests/test_backlog_metadata_duplicate_and_gate_summary.py`? | Yes; enforce 0 failures (exit 0) across all 20 modules (no live-repo refusals exist in U02 per `23paf-ner63` Section 1) and flag `tests/test_backlog_metadata_duplicate_and_gate_summary.py` in `E-02`/`Project conventions`. | Keep generic "0 non-live-repo failures" boilerplate (rejected: weakens the acceptance bar unnecessarily on a batch with zero allowed live-repo refusals). | `.aw/records/research/20261128-metastore-01-23paf-ner63-unmarked-cutover-failure-triage.research-report.md:52-67`; post-patch `tests/test_backlog_metadata_duplicate_and_gate_summary.py`. | yes |
