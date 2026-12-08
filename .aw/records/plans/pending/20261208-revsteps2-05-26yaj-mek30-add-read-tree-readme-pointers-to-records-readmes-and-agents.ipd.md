---
id: 26yaj-mek30
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/26yaj-mek30.jsonl; use `aw show 26yaj-mek30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add read-tree-README pointers to records READMEs and AGENTS.md managed block

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Stage 2 Order 08 of specification `34var-nim29` (Section 15): add an explicit "read a records tree's `README.md` before creating or editing an artifact in it" rule to `AGENTS.md` (via `agent_workflows/engine.py::agents_pointer_prose` and `tools/regen_agents_block.py`), to `.aw/records/README.md`, to every tracked records tree `README.md`, and to the installer README templates, including pointers to durable code-citation forms and the `aw check citations` resolver shipped in `79rov-coh11`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Generator, AGENTS.md, and records README updates

- [ ] E-01 Add a concise "Read a records tree's README before editing" instruction to `agent_workflows/engine.py::agents_pointer_prose` (for both `aw` and `legacy` target layouts), directing agents to read `.aw/records/README.md` and the target tree's own `README.md` before creating or editing any tracked record and citing the durable code-citation forms and `aw check citations` resolver (`34var-nim29 G5`, delivered by `79rov-coh11`). Run `python3 tools/regen_agents_block.py` to regenerate `AGENTS.md` and update `.aw/system/managed-sections.json` in lockstep.
  - Depends on: none
  - Expected outcome: `engine.agents_pointer_prose`, `AGENTS.md`, and `.aw/system/managed-sections.json` carry the read-tree-README rule and durable citation pointer, and `python3 tools/regen_agents_block.py --check` exits `0`.
  - Execution state: pending

- [ ] E-02 Update `.aw/records/README.md` and all eleven tracked tree READMEs under `.aw/records/*/README.md` (`backlog`, `comms`, `plans`, `prompt-library`, `prompts`, `releases`, `research`, `reviews`, `roadmaps`, `specs`, `walkthroughs`). In `.aw/records/README.md`, state explicitly at the top of `## The typed trees` that an agent must read a tree's `README.md` before creating or editing an artifact in that tree, and fix any outdated `INDEX.*` or `history.jsonl` phrasing that contradicts the shipped `45xew-rij49` metadata-log architecture. In each of the eleven tree READMEs, ensure the opening section clearly states the tree's authoring/editing rule (use the owning `aw` verb rather than hand-editing metadata logs) and points technical-artifact trees (`plans`, `specs`, `backlog`, `research`, `reviews`, `walkthroughs`, `prompts`, `roadmaps`) to durable code-citation anchors (`path::Symbol`, `path#Heading`, `` `path` "text" ``) and `aw check citations`.
  - Depends on: E-01
  - Expected outcome: `.aw/records/README.md` and every tree README consistently state the read-before-editing rule, current `45xew-rij49` metadata ownership, and durable citation conventions.
  - Execution state: pending

- [ ] E-03 Sync the corresponding installer templates under `.aw/system/workflows/templates/` (`plans-README.md`, `agents-docs-README.md`, `agents-docs-specs-README.md`, `agents-docs-research-README.md`, `agents-docs-walkthroughs-README.md`, `prompts-README.md`) so newly installed target repositories receive the same read-before-editing pointer and durable citation guidance.
  - Depends on: E-02
  - Expected outcome: Every updated template matches the read-before-editing and durable citation guidance of `.aw/records/` without introducing em or en dashes or legacy `/plan-review-long` references.
  - Execution state: pending

- [ ] E-04 Add behavioral tests in `tests/test_records_readme_pointers.py` verifying that: (a) `python3 tools/regen_agents_block.py --check` exits `0`; (b) `AGENTS.md` and `.aw/records/README.md` state the read-tree-README rule and reference `aw check citations`; (c) every tracked tree under `.aw/records/` has a `README.md` linked from `.aw/records/README.md` with no em/en dashes; and (d) installing into a scratch repository via `agent_workflows/engine.py::install_into_repo` emits the read-tree-README pointer in the generated `AGENTS.md` and templated READMEs.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_records_readme_pointers.py` and the full repository test suite pass with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Metadata storage format (spec `34var-nim29` Section 12)**: This plan targets the shipped `45xew-rij49` metadata format (`.aw/records/meta/<id6>.jsonl`, no generated `INDEX.*` files). `.aw/records/README.md` currently still mentions `records/plans/INDEX.*` and `records/research/INDEX.*` as generated views; `E-02` aligns that note with the current `aw index rebuild` local cache behavior already documented in `AGENTS.md`.
- **Single-source `AGENTS.md` generation**: `AGENTS.md`'s `<!-- aw:block -->` is generated by `agent_workflows/engine.py::agents_pointer_prose` and reconciled with `.aw/system/managed-sections.json` via `python3 tools/regen_agents_block.py`. Editing `AGENTS.md` without updating `engine.py` and running `regen_agents_block.py` causes manifest hash drift.
- **No em or en dashes**: All user-facing prose in `AGENTS.md`, READMEs, and templates must use plain hyphens (`-`), colons, or parentheses instead of em or en dashes (`technical-writing.md` and `GEMINI.md` Rule 3).
- **Dependency on Order 01 (`79rov-coh11`)**: Per spec `34var-nim29` Section 15 Order 08, this plan depends on Order 01 (`17wuj-buc76`) and Order 03 (`79rov-coh11`) so the `aw check citations` command it points to already exists when this plan executes.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| `AGENTS.md` / `engine.py` | `agent_workflows/engine.py::agents_pointer_prose` points to `plans/README.md` and `research/README.md` in passing, but has no general rule requiring agents to read a tree's `README.md` before editing an artifact in it, nor a pointer to `aw check citations`. | Add the read-tree-README rule and `aw check citations` pointer to `agents_pointer_prose` and run `tools/regen_agents_block.py`. |
| `.aw/records/README.md` | Mentions checking a tree's README "before moving anything" at the end, and still lists retired `records/plans/INDEX.*` / `records/research/INDEX.*` files. | Elevate the read-before-creating-or-editing rule to `## The typed trees` and remove stale `INDEX.*` claims. |
| Eleven tree READMEs | All 11 trees under `.aw/records/*/README.md` exist, but several (`comms`, `prompt-library`, `roadmaps`) lack a concise opening editing rule, and technical-artifact trees do not yet point to `aw check citations` and durable citation anchors. | Harmonize opening editing rules and add durable citation pointers across technical-artifact tree READMEs. |
| Installer templates | Six templates under `.aw/system/workflows/templates/` scaffold records READMEs in target repos and do not yet carry the read-before-editing rule or durable citation pointers. | Sync templates with the updated guidance. |

## Proposed changes (ordered, validatable)

### Pointer hierarchy across instructions, records READMEs, and templates

```mermaid
erDiagram
    ENGINE_POINTER_PROSE ||--|| AGENTS_MD : generates
    ENGINE_POINTER_PROSE ||--|| MANAGED_SECTIONS : hashes
    AGENTS_MD ||--|| RECORDS_FRONT_DOOR : directs_to
    RECORDS_FRONT_DOOR ||--|{ TREE_READMES : indexes
    SCAFFOLD_TEMPLATES ||--o{ TREE_READMES : seeds_in_target_repos
```

### Detailed changes

1. **`agent_workflows/engine.py::agents_pointer_prose`, `AGENTS.md`, `.aw/system/managed-sections.json` (`E-01`)**:
   - Add a short, direct paragraph (or bullet under `### Durable reference and walkthroughs documentation` / its own subsection `### Read a records tree's README before editing`) stating: before creating or editing any artifact under `.aw/records/<tree>/` (or legacy `.agents/...`), read `.aw/records/README.md` and that tree's `README.md` for naming, status, metadata-log ownership, and citation rules; use durable code anchors (`path::Symbol`, `path#Heading`, `` `path` "text" ``) and verify them with `aw check citations`.
   - Run `python3 tools/regen_agents_block.py` to synchronize `AGENTS.md` and `.aw/system/managed-sections.json`.
2. **`.aw/records/README.md` and `.aw/records/*/README.md` (`E-02`)**:
   - Place the read-before-editing rule prominently in `.aw/records/README.md` and correct the `INDEX.*` note to reflect the local metadata cache rebuilt by `aw index rebuild`.
   - Add or tighten a concise "Before creating or editing" note in each of the 11 tree READMEs (`backlog`, `comms`, `plans`, `prompt-library`, `prompts`, `releases`, `research`, `reviews`, `roadmaps`, `specs`, `walkthroughs`), ensuring technical-artifact trees point to durable citation forms and `aw check citations`.
3. **`.aw/system/workflows/templates/*-README.md` (`E-03`)**:
   - Propagate the same concise read-before-editing and durable citation guidance to `plans-README.md`, `agents-docs-README.md`, `agents-docs-specs-README.md`, `agents-docs-research-README.md`, `agents-docs-walkthroughs-README.md`, and `prompts-README.md`.
4. **`tests/test_records_readme_pointers.py` (`E-04`)**:
   - Assert `tools/regen_agents_block.py --check` returns `0`, verify pointer presence in `AGENTS.md`, `.aw/records/README.md`, and every tree README, verify no em/en dashes were introduced, and run `engine.install_into_repo` on a scratch repo to verify generated `AGENTS.md` carries the rule.

## Deferred / out of scope (with reason)

- Scaffolding `roadmaps/` automatically during `aw install`: deliberately omitted by `DECISIONS.md` D73.
  - Carrier-Declined: established repository decision D73.
- Modifying `.aw/records/meta/` schemas or adding new linter rules for README reading: this plan adds documentation pointers only per `34var-nim29` Section 15 Order 08.
  - Carrier-Declined: outside the scope of spec `34var-nim29` Section 15 Order 08.

## Scope check

- Over-scope: none. Every listed path is either the `AGENTS.md` generator and its manifest, a records README, a matching README template, or the new behavioral verification test.
- Under-scope: none. All eleven tracked trees under `.aw/records/` plus `.aw/records/README.md`, `AGENTS.md`, and the matching installer templates are covered.

## Required tests / validation

1. Run `python3 tools/regen_agents_block.py --check` and confirm exit code `0`.
2. Run `python3 -m pytest tests/test_records_readme_pointers.py tests/test_installer.py` and confirm all tests pass.
3. Run the full repository test suite with bare `python3 -m pytest` and `aw check all`.

## Spec / documentation sync

- Updates `AGENTS.md` (via `agent_workflows/engine.py` and `tools/regen_agents_block.py`), `.aw/records/README.md`, all 11 `.aw/records/*/README.md` files, and the 6 README templates under `.aw/system/workflows/templates/`.
- No spec amendments are required; implements `34var-nim29` Section 15 Order 08 directly.

## Open questions

### OQ-01: Should legacy-layout target installations also receive the read-tree-README pointer?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. `agent_workflows/engine.py::agents_pointer_prose` already parameterizes paths by `target_layout` (`aw` vs `legacy`), so adding the pointer once using the layout path variables keeps both layouts consistent at zero extra complexity. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 tools/regen_agents_block.py --check` output (exit `0`) and `git diff agent_workflows/engine.py AGENTS.md` showing the read-tree-README rule and `aw check citations` pointer in `agents_pointer_prose` and the regenerated `AGENTS.md` managed block.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff --stat .aw/records/` plus a check listing all 11 `.aw/records/*/README.md` files confirming each carries a clear opening editing rule and technical-artifact trees reference durable citation anchors and `aw check citations`, with zero em or en dashes introduced.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff .aw/system/workflows/templates/` confirming all 6 synced templates contain the read-before-editing pointer and durable citation guidance with zero em/en dashes and zero `/plan-review-long` references.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_records_readme_pointers.py tests/test_installer.py` output AND the pass summary of bare `python3 -m pytest` plus `aw check all`, confirming scratch-repo installation emits the read-tree-README pointer in `AGENTS.md` and zero regressions occur. Code path: `agent_workflows/engine.py::install_into_repo` invoked by `tests/test_records_readme_pointers.py` (added by E-04).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`). EXECUTION CONTRACT: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization. Commit all changes inside an isolated worktree using `aw commit 26yaj-mek30 -- <paths>` (never raw `git commit`, never push). At completion, run `aw ipd lint --phase pre-transition` and `aw ipd finalize 26yaj-mek30 --actor <agent/model> --message "<summary>" --apply` (unless the runner owns finalization for the turn).
