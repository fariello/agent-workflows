---
subject: 10hud-cic12
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/10hud-cic12.jsonl; use aw show 10hud-cic12; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 10hud-cic12

## Round 1

This review ran at HEAD `41535f596` in an isolated runner review-sweep lane worktree. Working tree was clean at turn start (`pre-review snapshot: skipped unchanged`). Pass 1 and Pass 2 verified the plan against governing spec `45xew-rij49` (C10a, AC-1b), orchestrator `49hok-bak49` (row 270), origin plan `24soc-jax42` (Order 60), prerequisite `69dud-voh88` (Order 44), helper origin `79xav-cud38` (Order 261), and deferred carrier `70pav-qiq66` (Order 257).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Line 20, front matter | Scaffold blockquote instruction; missing `Review-Depth:` and `Readiness:` | Removed scaffold line; added `- Review-Depth: standard` and `- Readiness: go-pending-approval` | PR-001. |
| Batch rule step 1 | Piped directly into `.aw/state/10hud-cic12/<batch>-before.txt` | Prepended `mkdir -p .aw/state/10hud-cic12 && ` to guarantee directory existence on fresh worktrees | PR-002. |
| `Proposed changes` | Numbered list without diagram | Added Requirement 12 `flowchart TD` Mermaid diagram | PR-003. |
| `Approval and execution gate` | Standard gate without explicit stop condition | Added explicit stop-and-report clause for unexpected failures or unresolvable conflicts | PR-004. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. No. The plan converts internal test assertions to the format-aware field helper; it does not touch the CLI surface, configuration options, file formats, or public SDK.
2. No. It changes no authorization gate, permission check, policy predicate, sandbox boundary, or lock protocol.
3. No. It has 3 `E-*` items in 1 task group.
4. No. It declares 6 work Scope-Paths (`tests/test_handoff_ready_gate.py`, `tests/test_implementing_spec_replan.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_oc_runipd.py`, `tests/test_orchestrator_retirement.py`, `tests/test_orchestrator_status_gate.py`).
5. No. It touches no secrets, trust boundaries, network settings, or production operational paths.

AW-TIER: standard

### Step R1

- Checked: All 6 test modules exist on disk with 25 candidate lines matching the Concern's F-28 pattern at HEAD (`tests/test_handoff_ready_gate.py`: 4, `tests/test_implementing_spec_replan.py`: 2, `tests/test_ipd_lifecycle_cli.py`: 4, `tests/test_oc_runipd.py`: 3, `tests/test_orchestrator_retirement.py`: 2, `tests/test_orchestrator_status_gate.py`: 10).
- Checked: All 7 dependencies in `- Item-Dependencies:` (`90pak-fox29`, `36koq-piq50`, `85jeh-ziv46`, `71xug-hej68`, `80xut-tec30`, `69dud-voh88`, `69wib-tex39`) resolve in `.aw/records/plans/` and match orchestrator `49hok-bak49` row 270.
- Checked: Prerequisite `69dud-voh88` explicitly carries `executed:79xav-cud38` and `executed:15tiy-dab45`, providing the format-aware helper added in `79xav-cud38` E-01 (`tests/record_builder.py`).
- Checked: All carriers in `Deferred / out of scope` (`24soc-jax42`, `70pav-qiq66`) resolve in `.aw/records/plans/` and match their split roles (`24soc-jax42` owns batches S09 and S10; `70pav-qiq66` owns the cutover switch to log format).

### Step R2

- Checked: E/V bijection is 3/3 (`E-01..E-03` to `V-01..V-03`), and `- Highest E allocated: 03` matches.
- Reachability: `V-01` verifies empty before/after diff of outcome lists under `.aw/state/10hud-cic12/S08a-{before,after}.txt`; `V-02` verifies empty before/after diff of outcome lists under `.aw/state/10hud-cic12/S08b-{before,after}.txt`; `V-03` verifies the union comparison, F-28/F-29 tables, clean sanitize output, and path-scoped commits.

### Step R3

- Checked: No production code is modified. Test helpers and test modules do not inspect production ASTs or source code. `aw sanitize --agent` runs before commit, and commits are strictly path-scoped.

### Step R4

- A (State & atomicity): Outcomes are verified before and after each conversion; commits are path-scoped to `Scope-Paths`.
- C (Helper contract): `assert_field` and `assert_no_field` assert through the active format (legacy in Phase B), reading both via `artifact_meta.read_text` and asserting the exact bullet line exists (or is absent), ensuring test assertions are never weakened.
- D & E (Regression & test safety): Deterministic pytest flags (`-o addopts="" -m "" -p no:randomly -n 0 -rA`) guarantee reproducible outcome lists; the empty diff invariant ensures zero behavioral regression across all test cases.
- Spec sync: Implements the test-data preparation half of `45xew-rij49` Section 6 and Section 7 Step 9 without altering on-disk formats before the cutover commit.

### Step R5

- Checked through review personas:
  - QA / Regression: Batch rule guarantees identical outcome lists.
  - Test Engineer: Format-aware assertion helpers cleanly decouple tests from on-disk metadata syntax, easing the Order 13 cutover.
  - Auditor: F-28 remaining-match classification records every non-convertible line (displayed-output, legacy-grammar subject, exact spelling) with its reason.

### Step R6

- Checked: Right-sizing is standard (3 E-items, 1 task group, 6 work Scope-Paths). Splitting batch S08 from `24soc-jax42` into `10hud-cic12` (S08a and S08b) followed research `22weq-nix66` guidance. No further decomposition is needed.

### Step R7

- Checked: `10hud-cic12` integrates with parent `24soc-jax42`, prerequisite `69dud-voh88`, helper origin `79xav-cud38`, and orchestrator `49hok-bak49`.
- Dependencies in `49hok-bak49` row 270 match `- Item-Dependencies:` exactly. `24soc-jax42` declares `executed:10hud-cic12`.

### Step S5

- Checked: OQ-01 is resolved and non-blocking. All 4 findings (`PR-001..PR-004`) are technical and procedural refinements resolved directly from repository evidence and standards. No human decision is required (`questions: []`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | Proofreading / P-Proofread | `10hud-cic12.ipd.md:20` (`> Write and proofread this plan...`); lines 1-19 | Unremoved authoring template prompt blockquote and missing front-matter metadata (`- Review-Depth: standard`, `- Readiness: go-pending-approval`). | Low | FIXED | Removed template line, added `- Review-Depth: standard` and `- Readiness: go-pending-approval`. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / R4 Batch Rule | `10hud-cic12.ipd.md:35` (`> .aw/state/10hud-cic12/<batch>-before.txt`) | Batch rule step 1 redirected output to `.aw/state/10hud-cic12/<batch>-before.txt` without creating the gitignored directory first, which fails on fresh lane worktrees. | Low | FIXED | Added `mkdir -p .aw/state/10hud-cic12 && ` to batch rule step 1 command. |
| PR-003 | LOW | IN-SCOPE | Technical Writing Requirement 12 | `10hud-cic12.ipd.md:72-76` (`Proposed changes`) | Proposed changes lacked a Mermaid diagram illustrating the execution sequence. | Low | FIXED | Added a `flowchart TD` Mermaid diagram showing `E01 & E02 --> E03`. |
| PR-004 | LOW | IN-SCOPE | S7 Contract / Safety | `10hud-cic12.ipd.md:126-130` (`Approval and execution gate`) | Approval gate lacked an explicit stop-and-report clause for unexpected test failures or unresolvable concurrent-edit conflicts. | Low | FIXED | Added standard stop-and-report safety clause to the approval gate. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-001 | How should directory creation be handled for `.aw/state/10hud-cic12/` in isolated worktrees? | Prepend `mkdir -p .aw/state/10hud-cic12 && ` to the batch rule step 1 command | Require a separate manual shell step | Ensures non-interactive and automated runners do not fail on an uncreated gitignored directory | yes |
| D-002 | Should the match on `proc.stdout` in `test_orchestrator_status_gate.py:569` be converted? | Exclude from conversion as a `displayed-output assertion` per batch rule item 2 | Convert to `assert_field` | Batch rule item 2 explicitly excludes assertions over command stdout/stderr from setter-byte conversion | yes |
