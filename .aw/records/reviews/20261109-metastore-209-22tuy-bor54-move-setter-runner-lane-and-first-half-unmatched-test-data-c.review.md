---
subject: 22tuy-bor54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/22tuy-bor54.jsonl; use aw show 22tuy-bor54; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 22tuy-bor54

## Round 1

This review ran in an isolated non-interactive runner review-sweep lane worktree. The tracked plan `.aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md` was committed and unmodified, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (0 findings). Baseline unit tests passed on unmodified code: `python3 -m pytest tests/test_cross_tree_session_refusal.py tests/test_defect_report.py tests/test_doctor.py tests/test_drift_detail_escaping.py tests/test_empty_result_convention_doc.py tests/test_explicit_dir_non_project.py tests/test_explicit_dir_subdir_resolution.py` printed `107 passed in 5.52s`. After revisions and status progression, `aw ipd lint --phase review-finalize --agent` returned `clean` with 0 findings.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter | `- Status: to-review`, lacked `- Readiness:` and `- Review-Depth:` | Updated `- Status: reviewed`, added `- Readiness: go-pending-approval` and `- Review-Depth: complex` | MD-15, Section 7.2 |
| Line 22, front matter | Scaffold blockquote instruction | Replaced scaffold line with technical writing standard compliance note | PR-001 |
| `## Workflow history` | Bullets from split and draft creation | Added newest-first review history entry with verdict and findings PR-001..PR-005 | MD-15, Section 7.2 |
| `E-01` & batch rule step 1 | Assumed `.aw/state/36koq-piq50/` exists before saving batch files | Added explicit `mkdir -p .aw/state/36koq-piq50/` instruction into E-01 and batch rule step 1 | PR-003 |
| `## Proposed changes` | Ordered list of 2 steps, no diagram | Ordered list plus Mermaid `flowchart TD` diagram and expanded descriptions | PR-002 (Requirement 12b) |
| `## Open questions` | OQ-01 had `- Owner: none` | Updated to `- Owner: plan author` | PR-004 |
| `## Approval and execution gate` | Lacked explicit conditional runner/executor finalize ownership and prerequisite safety stop | Added conditional runner/executor finalize ownership ("never a hand `git mv`"), clarified scope fence declaration, and added narrow safety stop if prerequisite builder/codemod symbols are absent | PR-005 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes. Converts test data across 7 test modules to use the shared record builder `tests/record_builder.py::RecordBuilder` via fixture codemod `tools/fixture_codemod.py` in preparation for phase B cutover (`45mih-hop53`, `45xew-rij49` section 6).
2. No. Standalone test fixture conversion; touches test files only.
3. Yes. Touches 7 test modules across setter, runner-lane, and unmatched tests; sized at 3 E-items (2 conversion batches and 1 finish).
4. Yes. `- Scope-Paths:` explicitly lists all 7 test module paths plus the plan itself.
5. Yes. If test fixtures are converted incorrectly or test outcomes drift, cross-tree session refusal, defect report, doctor, or drift detail escaping tests could silently lose coverage or falsely pass/fail.

AW-TIER: complex

### Step R1

- Checked: governing spec `.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (section 6 and section 7 step 6); parent plan `20bit-taj59` (Order 50); orchestrator `49hok-bak49` (row 209, leaf E-133); predecessor builder `60yas-fez88` and codemod `71jup-kup65`; and the 7 test modules in `tests/`.
- Verified that all cited test modules exist on disk and F-40 line counts match the Concern statement (1 in `test_cross_tree_session_refusal`, 7 in `test_defect_report`, 3 in `test_doctor`, 32 in `test_drift_detail_escaping`, 2 in `test_empty_result_convention_doc`, 5 in `test_explicit_dir_non_project`, 5 in `test_explicit_dir_subdir_resolution`; total 55 legacy lines). All 107 tests pass under pytest at HEAD.

### Step R2

- Checked: 1:1 bijection between E-01..E-03 and V-01..V-03; `- Scope-Paths:` completeness; `- Item-Dependencies:` resolution (`executed:71jup-kup65, executed:60yas-fez88, executed:80xut-tec30, executed:96jav-hug94, executed:22mik-mep48`); and verification reachability.
- Verified that V-01..V-03 demand verifiable evidence (empty diffs between before/after outcome lists, codemod reports, hand-conversion count <= 25, helper censuses, union diff, and git show stat).

### Step R3

- Checked: Security and privacy lens. Test fixture conversion to shared builder does not touch trust boundaries, secrets, or sandboxes. Verified refusal count threshold (at most 25 hand conversions before stop) and invalid-input testing via `raw_fields=`.

### Step R4

- Checked: Engineering rubric, right-sizing, anti-regression, and conceptual density.
- Sized cleanly (3 items, 2 task groups, 7 work paths). Batch rule ensures strict preservation of test coverage and behavior across all converted test modules.

### Step R5

- Checked: QA/QC (deterministic outcome list diffs before and after), Architect (shared record builder decoupling test data from storage layout changes in phase B), Testing/Regression (identical per-test outcomes, raw_fields for invalid metadata values), and Software Engineer (clean batch rules with bounded hand conversions).

### Step R6

- Checked: Decomposition and right-sizing. Plan is already a right-sized child chunk (chunk 7 of 7) split from `20bit-taj59` following research `22weq-nix66` guidance. It contains 3 E-items, 2 task groups, and 7 work Scope-Paths (well within the <= 5 E-items / <= 8 work paths limit). No further split needed.

### Step R7

- Checked: Cross-plan consistency within Set `metastore`. Aligns with orchestrator `49hok-bak49` row 209 (leaf E-133), parent `20bit-taj59`, sibling chunks 1 through 6, and downstream cutover `45mih-hop53`.

### Step S5

- Checked: Pre-existing open questions and findings. OQ-01 was resolved; owner updated from `none` to `plan author`. Zero open questions remain. No human decisions required.

### Pass 2

- Verified `aw ipd lint --phase review-finalize --agent` returned clean (0 findings).
- Verified all 5 findings (PR-001..PR-005) fixed in place.
- Verified structural preservation: headings, E/V ids, and execution states preserved.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | S7 / Front matter | .aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md:8-10, 20 | Plan front matter omitted `- Readiness: go-pending-approval` and `- Review-Depth: complex`, retained unremoved template prompt blockquote, and `## Workflow history` omitted the review history entry. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Readiness: go-pending-approval` and `- Review-Depth: complex` to front matter, replaced template quote with compliance note, updated `- Status: reviewed`, and recorded review history entry in `## Workflow history` (very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Proofreading / Technical Writing | .aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md:98-101; .aw/system/workflows/technical-writing/technical-writing.md:40-46 | `Proposed changes` lacked a Mermaid flowchart diagram required by Technical Writing Standard Requirement 12b for multi-step processes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added Mermaid `flowchart TD` diagram to `Proposed changes` illustrating the batch conversion of test data and final verification, and expanded step descriptions (strong). |
| PR-003 | LOW | IN-SCOPE | Executability / Environment | .aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md:38, 48 | The checklist preamble instructed saving the batch file list to `.aw/state/36koq-piq50/<batch>-files.txt` before editing, but directory `.aw/state/36koq-piq50/` does not exist by default in fresh isolated lane worktrees, causing shell redirection to fail; also E-01 did not explicitly mention capturing this baseline before editing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `mkdir -p .aw/state/36koq-piq50/` instruction into E-01 and batch rule step 1 (strong). |
| PR-004 | LOW | IN-SCOPE | Proofreading / Conventions | .aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md:135 | OQ-01 had `- Owner: none` despite being marked `- Status: resolved`, which contradicts Check S5 owner attribution rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated OQ-01 to `- Owner: plan author` and recorded decision in `### Decisions` (D-1) (strong). |
| PR-005 | MEDIUM | IN-SCOPE | Gate / Lifecycle | .aw/records/plans/pending/20261109-metastore-209-22tuy-bor54-move-setter-runner-lane-and-first-half-unmatched-test-data-c.ipd.md:162-170; .aw/system/workflows/plan-review/steps/s7-finalize.md:31-46 | The execution gate in `## Approval and execution gate` lacked explicit conditional runner/executor finalize ownership ("never a hand `git mv`"), omitted the scope fence declaration clarification, and lacked a narrow safety stop if prerequisite builder/codemod symbols from `60yas-fez88` or `71jup-kup65` are absent. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added conditional runner/executor finalize ownership ("never a hand `git mv`"), scope fence declaration clarification, and narrow safety stop if prerequisite builder/codemod symbols are absent (strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Can Chunk 7 execute in any order relative to other chunk plans? | Yes. Module sets are disjoint, each chunk depends on builder and codemod, and none edits `tests/support.py` (which runs in `36koq-piq50` E-09). | Impose strict serial ordering across all chunk plans (rejected: unnecessary serialization of independent test files). | OQ-01, research `22weq-nix66` | yes |
| D-2 | How are private test helpers handled in target modules? | None were identified at split or review in this chunk's modules; if any uncalled helper is discovered at conversion time, delete it, or list surviving helper with justification. | Keep dead helper functions (rejected: leaves redundant untested code paths); delete without caller check (rejected: risk of breaking unmigrated tests). | `22tuy-bor54` E-01, E-02 | yes |
| D-3 | What is the threshold for halting hand conversions? | Stop after codemod step 3 if hand conversion count exceeds 25, commit proved codemod rewrites, and report subset for re-splitting. | Attempt unbounded manual conversions (rejected: high risk of agent mistakes and drift). | `22tuy-bor54` Batch rule step 4, research `22weq-nix66` | yes |
| D-4 | How should test fixtures with deliberately invalid values be constructed? | Use `RecordBuilder` with `raw_fields=` to inject invalid metadata bullets while maintaining structured generation. | Use raw markdown string literals or heredocs (rejected: bypasses builder pattern established for phase B). | `22tuy-bor54` Batch rule step 4, spec `45xew-rij49` section 6 | yes |
| D-5 | How is `.aw/state/36koq-piq50/` initialized across lane worktrees? | Create `.aw/state/36koq-piq50/` via `mkdir -p .aw/state/36koq-piq50` at step 1 before recording test outcome lists in each lane worktree. | Rely on preexisting state directory (fails in isolated git worktrees where `.aw/state/` is gitignored and not shared). | `22tuy-bor54` Batch rule step 1, isolated lane environment | yes |
