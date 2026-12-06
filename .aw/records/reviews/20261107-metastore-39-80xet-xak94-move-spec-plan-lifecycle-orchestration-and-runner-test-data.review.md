---
subject: 80xet-xak94
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80xet-xak94.jsonl; use aw show 80xet-xak94; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 80xet-xak94

## Round 1

This review ran in an isolated runner review-sweep lane worktree. Working tree was clean at turn start (`pre-review snapshot: skipped unchanged`). Pass 1 and Pass 2 verified target plan `80xet-xak94` against governing spec `45xew-rij49` (Section 6, Section 7 Step 6), orchestrator `49hok-bak49` (row 39, leaf E-39), origin plan `36koq-piq50` (Order 10), and chunk plans `12qud-jez31`, `41fot-saw33`, `97gap-vin66`, `39bab-vod14`, `69miw-pas13`, `94nez-saz23`, `27zad-pax81`, `50fif-xay89`, `29hen-cew77`, `17vaw-bep60` (F-41).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Line 20, front matter | Scaffold blockquote instruction; missing `Review-Depth:` and `Readiness:` | Replaced scaffold line with compliance note; added `- Review-Depth: standard` and `- Readiness: go-pending-approval`; updated `- Status: reviewed` | PR-001. |
| Batch rule step 1 | Piped directly into `.aw/state/36koq-piq50/<batch>-files.txt` | Prepended `mkdir -p .aw/state/36koq-piq50` to guarantee directory existence on fresh worktrees | PR-002. |
| `Proposed changes` | Terse two-line list without diagram | Added Requirement 12 `flowchart TD` Mermaid diagram and expanded step descriptions | PR-003. |
| `Open questions` | Resolved `OQ-01` had `- Owner: none` | Changed to `- Owner: plan author` | PR-004. |
| `Approval and execution gate` | Standard gate without explicit stop conditions or runner ownership | Added explicit stop-and-report clause, shared-checkout safety, and conditional runner/executor `aw ipd finalize 80xet-xak94` ownership (`never a hand git mv`) | PR-005. |

#### Issues

- None remaining after revision; checked against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`. Zero em or en dashes appear in the plan or this review record (`IPD-C802`). Recommendation strength for remaining prose conformance: strong.

### Step T

1. No. The plan moves test fixtures in 8 test files onto `tests/record_builder.py`; it alters no public interfaces, CLI schemas, or contracts.
2. No. It changes no authorization gate, permission check, policy predicate, sandbox boundary, or lock protocol.
3. No. It has 3 `E-*` items across 2 task groups (`E-04`, `E-07`, `E-06`).
4. No. It declares 8 work Scope-Paths, all test modules under `tests/`.
5. No. Only test fixtures are converted, with identical per-test outcome lists required before and after.

AW-TIER: standard

### Step R1

- Checked: All 8 test modules in `- Scope-Paths:` exist on disk and pass under pytest (`109 passed in 16.30s` at HEAD).
- Checked: All 15 dependencies in `- Item-Dependencies:` (`71jup-kup65`, `60yas-fez88`, `80xut-tec30`, `96jav-hug94`, `22mik-mep48`, `12qud-jez31`, `41fot-saw33`, `97gap-vin66`, `39bab-vod14`, `69miw-pas13`, `94nez-saz23`, `27zad-pax81`, `50fif-xay89`, `29hen-cew77`, `17vaw-bep60`) resolve in `.aw/records/plans/` and match orchestrator `49hok-bak49` row 39.
- Checked: All carriers in `Deferred / out of scope` (`12qud-jez31`, `41fot-saw33`, `97gap-vin66`, `39bab-vod14`, `69miw-pas13`, `94nez-saz23`, `27zad-pax81`, `50fif-xay89`, `29hen-cew77`, `17vaw-bep60`, `20bit-taj59`, `71jup-kup65`, `60yas-fez88`, `36koq-piq50`, `45mih-hop53`) resolve in `.aw/records/plans/` and match their split roles.

### Step R2

- Checked: E/V bijection is 3/3 (`E-04` <-> `V-04`, `E-07` <-> `V-07`, `E-06` <-> `V-06`), and `- Highest E allocated: 07` matches.
- Reachability: `V-04` verifies empty diff of `G4c-80xet-xak94-04` outcome lists, remaining legacy string counts with reason classes, codemod reports, hand counts, and helper censuses; `V-07` verifies `G4c-80xet-xak94-07`; `V-06` verifies late module partition comparison, empty union diff against `80xet-xak94-union-after.txt`, clean core gate pytest, clean sanitize, and path-scoped commits.

### Step R3

- Checked: No production code is modified. Scope fence strictly limits edits to declared test paths. `aw sanitize --agent` runs before commit, and commits are strictly path-scoped.

### Step R4

- A (State & atomicity): Per-batch outcome lists are recorded before and after; codemod produces JSON reports; `diff` must be empty before committing.
- C (Helper contract): Converted test fixtures use `tests/record_builder.py` (from `60yas-fez88`) and the fixture codemod (from `71jup-kup65`).
- D & E (Regression & test safety): Pytest flags (`-o addopts="" -m "" -p no:randomly -n 0 -rA`) guarantee deterministic outcome lists before and after each conversion, ensuring zero behavioral regression across all 109 test cases in the eight modules.
- Spec sync: Implements the test fixture migration requirement of `45xew-rij49` Section 6 and Section 7 Step 6 without altering on-disk formats ahead of Phase C cutover.

### Step R5

- Checked through review personas:
  - QA / Regression: Batch rule guarantees identical outcome lists before and after.
  - Test Engineer: Decoupling test fixtures from legacy header syntax prepares the test suite for Order 13 format cutover without widespread failure.
  - Auditor: Systematic classification of remaining legacy strings and bounded hand conversions (at most 25) prevents unverified hand modifications.

### Step R6

- Checked: Right-sizing is standard (3 E-items, 2 task groups, 8 work Scope-Paths). Splitting parent `36koq-piq50` into chunk plans followed research `22weq-nix66` guidance. No further decomposition is needed.

### Step R7

- Checked: `80xet-xak94` integrates cleanly with orchestrator `49hok-bak49` row 39, its 15 prerequisite chunk/dependency plans, and downstream consumers (`82rep-tez77`, `71pug-bit14`, `60yan-mik96`, `42fun-zan21`, `36koq-piq50`).

### Step S5

- Checked: OQ-01 is resolved and non-blocking. All 5 findings (`PR-001..PR-005`) are technical, structural, and procedural refinements resolved directly from repository evidence and standards. No human decision is required (`questions: []`).

### Pass 2

- Re-read `.aw/records/plans/pending/20261107-metastore-39-80xet-xak94-move-spec-plan-lifecycle-orchestration-and-runner-test-data.ipd.md` top to bottom after applying revisions.
- Verified `mkdir -p` in batch rule step 1, Mermaid flowchart in `Proposed changes`, `OQ-01` owner, front matter fields, and gate safety clauses.
- Ran `aw ipd lint --phase review-finalize --agent --verbose`: `outcome: clean`, 0 errors, 0 warnings.
- Ran `aw sanitize --agent`: `outcome: clean`, 0 findings.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | Proofreading / Front Matter | `80xet-xak94.ipd.md:20` (`> Write and proofread this plan...`); lines 1-19 | Unremoved authoring template prompt blockquote and missing front-matter metadata (`- Review-Depth: standard`, `- Readiness: go-pending-approval`). | Low | FIXED | Replaced template line with compliance note; added `- Review-Depth: standard` and `- Readiness: go-pending-approval`; updated `- Status: reviewed`. |
| PR-002 | MEDIUM | IN-SCOPE | Batch Rule / State Dir | `80xet-xak94.ipd.md:43` (`> .aw/state/36koq-piq50/<batch>-files.txt`) | Step 1 redirected output to `.aw/state/36koq-piq50/<batch>-files.txt` without ensuring the directory exists, failing in fresh worktrees. | Low | FIXED | Added `mkdir -p .aw/state/36koq-piq50` to batch rule step 1 instruction. |
| PR-003 | LOW | IN-SCOPE | Technical Writing Requirement 12 | `80xet-xak94.ipd.md:121-125` (`Proposed changes`) | Proposed changes lacked a Mermaid diagram illustrating the execution sequence. | Low | FIXED | Added a `flowchart TD` Mermaid diagram showing batch items E-04 and E-07 converging into finish item E-06, and expanded step descriptions. |
| PR-004 | LOW | IN-SCOPE | Open Questions / Schema | `80xet-xak94.ipd.md:184` (`- Owner: none`) | Resolved OQ-01 had invalid owner placeholder `none`. | Low | FIXED | Updated `- Owner: plan author`. |
| PR-005 | LOW | IN-SCOPE | Approval and Execution Gate | `80xet-xak94.ipd.md:211-219` | Approval gate lacked explicit stop-and-report conditions, shared checkout safety, and conditional runner/executor finalize ownership. | Low | FIXED | Added explicit stop clause, shared checkout safety, and conditional runner/executor `aw ipd finalize 80xet-xak94` ownership (`never a hand git mv`). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-001 | How should directory creation be handled for `.aw/state/36koq-piq50/` in isolated worktrees? | Prepend `mkdir -p .aw/state/36koq-piq50` to batch rule step 1 | Assume directory is created manually or exists | Prevents shell redirection failure in fresh isolated worktrees where gitignored state directories do not exist | yes |
| D-002 | How should late partition modules be handled if discovered during E-06 execution? | Convert up to 8 late modules under batch rule `80xet-xak94-late`, and justify them at finalize (`--scope-reason`) | Exclude them or fail immediately | Guarantees exhaustive partition coverage across subsets G3b, G4a, G4b, and G4c as planned by the split | yes |
