---
subject: 94nez-saz23
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/94nez-saz23.jsonl; use aw show 94nez-saz23; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 94nez-saz23

## Round 1

This review ran at HEAD `0c98667db` in an isolated non-interactive runner review-sweep lane worktree. The tracked plan `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md` was committed and unmodified, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (0 findings). Baseline unit tests passed on unmodified code: `python3 -m pytest -o addopts="" -m "" -p no:randomly -n 0 tests/test_executed_transition_gate.py tests/test_ipd_dependency_statement_gate.py` printed `29 passed in 1.67s`. After revisions and status progression, `aw ipd lint --phase review-finalize --agent` returned `clean` with 0 findings.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter | `- Status: to-review`, lacked `- Readiness:` and `- Review-Depth:` | Updated `- Status: reviewed`, added `- Readiness: go-pending-approval` and `- Review-Depth: complex` | MD-15, Section 7.2 |
| `## Workflow history` | Bullets from split and draft creation | Added newest-first review history entry with verdict and findings PR-001..PR-005 | MD-15, Section 7.2 |
| `E-01` & batch rule step 1 | Assumed `.aw/state/36koq-piq50/` exists before saving batch files | Added explicit `mkdir -p .aw/state/36koq-piq50/` and baseline capture instruction into E-01 and batch rule step 1 | PR-003 |
| `## Proposed changes` | Ordered list of 2 steps, no diagram | Ordered list plus Mermaid `flowchart TD` diagram | PR-002 (Requirement 12b) |
| `## Open questions` | OQ-01 had `- Owner: none` | Updated to `- Owner: plan author` | PR-004 |
| `## Approval and execution gate` | Lacked explicit conditional runner/executor finalize ownership and prerequisite safety stop | Added conditional runner/executor finalize ownership ("never a hand `git mv`"), clarified scope fence declaration, and added narrow safety stop if prerequisite builder/codemod symbols are absent | PR-001 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes. Converts test data across 7 test modules to use the shared record builder `tests/record_builder.py::RecordBuilder` via fixture codemod `tools/fixture_codemod.py` in preparation for phase B cutover (`45mih-hop53`, `45xew-rij49` section 6).
2. No. Standalone test fixture conversion; touches test files only.
3. Yes. Touches 7 test modules across lifecycle and transition gates; sized at 4 E-items (3 conversion batches and 1 finish).
4. Yes. `- Scope-Paths:` explicitly lists all 7 test module paths plus the plan itself.
5. Yes. If test fixtures are converted incorrectly or test outcomes drift, core transition gates (including executed transition gate and finalize refusal findings) could silently lose coverage or falsely pass/fail.

AW-TIER: complex

### Step R1

- Checked: governing spec `.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (section 6 and section 7 step 6); parent plan `80xet-xak94` (Order 38); predecessor builder `60yas-fez88` and codemod `71jup-kup65`; and the 7 test modules in `tests/`.
- Verified that all cited test modules exist and F-40 line counts match the Concern statement (24 in G4a-94nez-saz23-1, 87 in G4b-94nez-saz23-2, 39 in G4b-94nez-saz23-3; total 150 legacy lines).

### Step R2

- Checked: 1:1 bijection between E-01..E-04 and V-01..V-04; `- Scope-Paths:` completeness; `- Item-Dependencies:` resolution (`executed:71jup-kup65, executed:60yas-fez88, executed:80xut-tec30, executed:96jav-hug94, executed:22mik-mep48`); and verification reachability.
- Verified that V-01..V-04 demand verifiable evidence (empty diffs between before/after outcome lists, codemod reports, hand-conversion count <= 25, helper censuses, union diff, and git show stat).

### Step R3

- Checked: Security and privacy lens. Test fixture conversion to shared builder does not touch trust boundaries, secrets, or sandboxes. Verified refusal count threshold (at most 25 hand conversions before stop) and invalid-input testing via `raw_fields=`.

### Step R4

- Checked: Engineering rubric, right-sizing, anti-regression, and conceptual density.
- Sized cleanly (4 items, 2 task groups, 7 work paths). Batch rule ensures strict preservation of test coverage and behavior across all converted test modules.

### Step R5

- Checked: QA/QC (deterministic outcome list diffs before and after), Architect (shared record builder decoupling test data from storage layout changes), Software Engineer (codemod automation with static refusal classification), and Modest Executor (bounded batch items of at most 4 modules each).

### Step R6

- Checked: 4 E-items across 7 work Scope-Paths (`- Size assessment: standard`; split from `80xet-xak94` on 2026-11-09 per `22weq-nix66`). No further split is required.

### Step R7

- Checked: `- Item-Dependencies: executed:71jup-kup65, executed:60yas-fez88, executed:80xut-tec30, executed:96jav-hug94, executed:22mik-mep48` (all verified in `metastore`), split parent `80xet-xak94`, and cutover plan `45mih-hop53`. All contracts align cleanly.

### Step S5

- Checked: Open questions. OQ-01 resolved. Review decisions (D-1..D-5) recorded and verified (`Reversible: yes`). No blocking questions remain.

### Pass 2

- Re-read all revised sections of `94nez-saz23`. Confirmed exact 1:1 E/V mapping, valid Mermaid diagram, zero em or en dashes, and verified `aw ipd lint --phase review-finalize --agent` returned clean (0 findings).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | Gate / Lifecycle | `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md:183-195`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46` | The execution gate in `## Approval and execution gate` lacked explicit conditional runner/executor finalize ownership ("never a hand `git mv`") and lacked a narrow safety stop if prerequisite builder/codemod symbols from `60yas-fez88` or `71jup-kup65` are absent. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added conditional runner/executor finalize ownership and narrow safety stop if prerequisite builder/codemod symbols are absent (strong). |
| PR-002 | MEDIUM | IN-SCOPE | Proofreading / Technical Writing | `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md:102-109`; `.aw/system/workflows/technical-writing/technical-writing.md:40-46` | `Proposed changes` lacked a Mermaid flowchart diagram required by Technical Writing Standard Requirement 12b for multi-step processes. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added Mermaid `flowchart TD` diagram to `Proposed changes` illustrating the batch conversion of test data and final verification (strong). |
| PR-003 | LOW | IN-SCOPE | Executability / Environment | `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md:35-39` | The checklist preamble instructed saving the batch file list to `.aw/state/36koq-piq50/<batch>-files.txt` before editing, but the directory `.aw/state/36koq-piq50/` does not exist by default, which would cause shell redirection to fail; also E-01 did not explicitly mention capturing this baseline before editing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `mkdir -p .aw/state/36koq-piq50/` and baseline capture instruction into E-01 and batch rule step 1 (strong). |
| PR-004 | LOW | IN-SCOPE | Proofreading / Conventions | `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md:149-155` | OQ-01 had `- Owner: none` despite being marked `- Status: resolved`, which contradicts Check S5 owner attribution rules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated OQ-01 to `- Owner: plan author` (strong). |
| PR-005 | LOW | IN-SCOPE | S7 / Front matter | `.aw/records/plans/pending/20261109-metastore-187-94nez-saz23-move-spec-plan-lifecycle-and-orchestration-test-data-chunk-6.ipd.md:9` | Plan front matter omitted `- Readiness: go-pending-approval` and `- Review-Depth: complex`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Readiness: go-pending-approval` and `- Review-Depth: complex` to front matter (very strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Can Chunk 6 execute in any order relative to other chunk plans? | Yes. Module sets are disjoint, each chunk depends on builder and codemod, and none edits `tests/support.py` (which runs in `36koq-piq50` E-09). | Impose strict serial ordering across all chunk plans (rejected: unnecessary serialization of independent test files). | OQ-01, research `22weq-nix66` | yes |
| D-2 | How are private test helpers handled in target modules? | Delete private record-building helpers (`tests/test_executed_transition_gate_e2e.py`: `_write_plan`, `_write_plan_at`) when all internal callers move to the record builder; list any surviving helper with justification. | Keep dead helper functions (rejected: leaves redundant untested code paths); delete without caller check (rejected: risk of breaking unmigrated tests). | `94nez-saz23` E-01, E-02 | yes |
| D-3 | What is the threshold for halting hand conversions? | Stop after codemod step 3 if hand conversion count exceeds 25, commit proved codemod rewrites, and report subset for re-splitting. | Attempt unbounded manual conversions (rejected: high risk of agent mistakes and drift). | `94nez-saz23` Batch rule step 4, research `22weq-nix66` | yes |
| D-4 | How should test fixtures with deliberately invalid values be constructed? | Use `RecordBuilder` with `raw_fields=` to inject invalid metadata bullets while maintaining structured generation. | Use raw markdown string literals or heredocs (rejected: bypasses builder pattern established for phase B). | `94nez-saz23` Batch rule step 4, spec `45xew-rij49` section 6 | yes |
| D-5 | How is `.aw/state/36koq-piq50/` initialized across lane worktrees? | Create `.aw/state/36koq-piq50/` via `mkdir -p .aw/state/36koq-piq50` at step 1 before recording test outcome lists in each lane worktree. | Rely on preexisting state directory (fails in isolated git worktrees where `.aw/state/` is gitignored and not shared). | `94nez-saz23` Batch rule step 1, isolated lane environment | yes |
