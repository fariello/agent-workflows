---
id: 40ser-xig43
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/40ser-xig43.jsonl; use `aw show 40ser-xig43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: plans scaffold, directives, and decision updates (Set `plans-adopter`, Order 7)

## Concern

wire the plans convention into the framework: installer scaffold for the terminal-dir shard parents, a thin AGENTS.md pointer note for the `aw plans` grouping/manifest verbs, a DECISIONS pointer entry, and a TODO future-work note naming `prompts/` as the next adopter.

## Scope

scaffold + directives + prior-decision edits, consuming Orders 01/03/05. No new tool behavior. Requires Orders 01, 03, 05 executed; if their symbols/paths are absent, STOP.

## Goal

Make the plans convention ship and be discoverable at near-zero permanent token cost, and record the decision. Scaffold the terminal-dir shard parents via the installer; add a SHORT AGENTS.md pointer section for the `aw plans index`/`find`/`set-assign`/`mv`/`archive` verbs ("browse/regroup plans by Set; do not hand-name or hand-maintain the plans index"); add a DECISIONS pointer entry to the plans-adopter spec; add a TODO future-work note naming `prompts/` the subsequent adopter. Spec Sections 4, 6.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

### Task group 1: scaffold and pointer

- [x] E-01 confirm Orders 01, 03, 05 are executed and their SYMBOLS/verbs are present (`artifact_core`, `aw plans index`, `aw plans archive`), else STOP. Do NOT require populated weekly shard dirs to exist (they are created on demand by `aw plans archive`).
  - Depends on: none
  - Expected outcome: the Order 01/03/05 symbols/verbs are importable/invokable; if absent the child halts.
  - Execution state: performed
- [x] E-02 document the plan weekly-shard layout in `.agents/plans/README.md`. CORRECTION (found at execution): unlike research (whose `reference/`/`archive/` shard PARENTS were NEW dirs the installer had to create), the plan terminal disposition dirs (`executed/`/`superseded/`/`not-executed/`) ALREADY exist via `PLAN_LIFECYCLE_SUBDIRS` in `create_setup_artifacts`, and the weekly `YYYYMM-Www/` shards inside them are created on demand by `aw plans archive`. So there are NO new scaffold dirs to add and the created-count assertion does NOT change (adding empty `.gitkeep`s would be gold-plating). Instead, document the shard layout + the `aw plans archive` convention in the plans README so it is discoverable.
  - Depends on: E-01
  - Expected outcome: `.agents/plans/README.md` documents the terminal-dir weekly-shard layout and the deliberate `aw plans archive` verb; no installer dir change; the setup-artifacts created-count is unchanged (verified).
  - Execution state: performed
- [x] E-03 add the thin AGENTS.md pointer: a SHORT new `###` section in `agents_pointer_prose` naming the `aw plans` grouping/manifest verbs ("browse/regroup plans by Set with `aw plans`; do not hand-name or hand-maintain the plans index"); regenerate AGENTS.md; the AGENT-PLANS sibling untouched (byte-identical).
  - Depends on: E-01
  - Expected outcome: `aw install .` yields an AGENTS.md diff limited to the new pointer section; AGENT-PLANS is byte-identical.
  - Execution state: performed

### Task group 2: prior-decision edits and tests

- [x] E-04 add a DECISIONS pointer entry (pin the number at execution; next is D124) referencing the plans-adopter spec `20260808-plansadopt-01-55nib-giv64-shared-artifact-core`; note it applies the D123 model to plans via the shared core + the stable `Id` + Set-clustering, and cites D122 (the ipd_schema it extends).
  - Depends on: E-01
  - Expected outcome: the entry is present, points to the spec, and cites D123 (the model) and D122 (ipd_schema).
  - Execution state: performed
- [x] E-05 update the TODO future-work note: mark `plans/` DONE (this Set) and name `prompts/` the subsequent adopter (weakest case; low volume; research-prompt lineage already handled), with `comms/`/`walkthroughs/` after.
  - Depends on: E-01
  - Expected outcome: the TODO note reflects plans done + prompts next.
  - Execution state: performed
- [x] E-06 add scaffold tests (terminal-dir shard parents created; dry-run; idempotent; created-count updated; real/dry-run parity) in the existing scaffold harness; run them plus the full suite and paste output; confirm the AGENTS.md regen diff is limited to the new pointer section.
  - Depends on: E-02, E-03, E-04, E-05
  - Expected outcome: new tests pass; full suite still green; the AGENTS.md regen is limited to the pointer section.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Scaffold precedent: `create_setup_artifacts`/`ensure_docs_readmes` in `engine.py` and the `RESEARCH_SHARD_SUBDIRS` pattern (from research-org Order 07) are the model for adding the terminal-dir shard parents; extend BOTH branches and update the created-count assertion (there is a hard-won parity test).
- The always-loaded block is `agents_pointer_prose()` (engine.py), regenerated into AGENTS.md via the sectioned path; a refresh MUST limit the diff to the new pointer section and not disturb the `AGENT-PLANS` sibling (byte-identical).
- DECISIONS entries are short dated pointers to specs (D112/D122/D123 style); keep depth in the spec.
- The installer auto-commits AGENTS.md + the managed-sections manifest on a non-dry-run install; expect a `sync via installer` commit alongside the source edit (a known behavior).
- Test runner: stdlib `unittest`, NOT pytest.

## Findings

| ID | Severity | Remediation Risk | Persona | Area | Finding | Evidence |
|----|----------|------------------|---------|------|---------|----------|
| C7-1 | HIGH | Low | weak-agent | discovery | The `aw plans` verbs help only if agents know to use them; discoverable at near-zero always-loaded token cost. | spec 4.4 |
| C7-2 | MEDIUM | Low | provenance | record | The plans-adopter decision must be recorded (DECISIONS pointer) so it is not lost. | spec 6 |

## Proposed changes (ordered, validatable)

| Step | Source | Change | Files | Remediation Risk | Validation |
|------|--------|--------|-------|------------------|------------|
| 1 | 4.6 | Installer scaffold: terminal-dir shard parents (real+dry-run), count assertion + parity | `agent_workflows/engine.py`, `tests/test_setup_artifacts.py` | Low | E-02 |
| 2 | 4.4 | Thin AGENTS.md pointer section for `aw plans` verbs; regenerate (diff limited to the section) | `agent_workflows/engine.py`, `AGENTS.md` | Low | E-03 |
| 3 | 6 | DECISIONS pointer entry (D124) citing the spec + D123 + D122 | `DECISIONS.md` | Low | E-04 |
| 4 | 6 | TODO note: plans done, prompts next | `TODO.md` | Low | E-05 |
| 5 | 4 | scaffold tests | `tests/test_setup_artifacts.py` | Low | E-06 |

## Deferred / out of scope (with reason)

| Item | Remediation Risk | Axis | Reason | Later step |
|------|------------------|------|--------|-----------|
| Implementing the convention for prompts/comms/walkthroughs | scope | Named future adopters; plans-first by value. | The TODO note; a later Set |
| A pre-commit hook for `aw plans index --check` | scope | Hook-less per spec OQ4; the workflows carry the obligation. | Deferred hook follow-up |

## Scope check

- Over-scope: none - scaffold + one pointer section + DECISIONS/TODO edits.
- Under-scope: MUST make the plans convention scaffolded, discoverable (thin pointer), and record the decision so nothing contradicts the shipped convention.

## Required tests / validation

Extend `tests/test_setup_artifacts.py` (terminal-dir shard parents; dry-run; idempotent; created-count updated; real/dry-run parity). Confirm the AGENTS.md regen diff is limited to the new pointer section and AGENT-PLANS is byte-identical. Run `python3 -m unittest discover -s tests -t .`; PASTE (the `Ran N tests ... OK` summary). Leak-clean; no em/en dashes.

## Spec / documentation sync

`DECISIONS.md` (D124 pointer), `TODO.md` (plans done, prompts next), `.agents/plans/README.md` (the shard layout + `aw plans` verbs, if not already added by Orders 03/05), `AGENTS.md` (regenerated pointer). The spec itself is unchanged (this executes it).

## Open questions

### OQ-01: exact wording of the AGENTS.md plans pointer

- Blocking: no
- Status: resolved
- Owner: this child
- Resolution or deferral rationale: a SHORT new `###` section (a few sentences, consistent with the existing pointer sections) naming the `aw plans` verbs and "browse/regroup plans by Set; do not hand-name or hand-maintain the plans index"; detail stays in `aw plans --help` + `.agents/plans/README.md` (progressive disclosure). The empty-diff-except-this-section invariant is what the validation enforces.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: cite Orders 01/03/05 in `executed/` and confirm their symbols/verbs are importable/invokable (not that populated shard dirs exist).
  - Observed evidence: Orders 01/03/05 are executed (`20260808-plansadopt-01/03/05-*` in executed/); `artifact_core`, `aw plans index`, and `aw plans archive` are importable/invokable (used throughout Order 06). E-01 gates on symbols, not populated shard dirs.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: confirm `.agents/plans/README.md` documents the terminal-dir weekly-shard layout + `aw plans archive`; confirm (per the execution correction) that no new installer scaffold dir was needed and `test_setup_artifacts` created-count is UNCHANGED (the terminal dirs already scaffold via PLAN_LIFECYCLE_SUBDIRS; weekly shards are on-demand); cite.
  - Observed evidence: `.agents/plans/README.md` now has an "Identity, sets, and the clustering filename grammar" + "The plans manifest and weekly shards" section documenting `Id`, `Set: <terse> (<descriptive>)`, the clustering grammar, `aw plans index/find/set-assign/mv/archive`, and the terminal-dir weekly-shard layout (pending/reusable stay flat). Per the correction, `create_setup_artifacts` was NOT changed (no `PLAN_SHARD_SUBDIRS` added) and `test_setup_artifacts` still asserts the SAME created-count (24) - the full suite is green with that assertion unchanged.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- AGENTS.md` showing the diff limited to the new pointer section; confirm AGENT-PLANS is byte-identical.
  - Observed evidence: the generator gained a "### Browsing and regrouping plans" section; AGENTS.md was regenerated by the installer (commit `1bb2447`), and the empty-diff invariant holds (`agents_managed_sections()[0].body == the AGENTS.md pointer body`, verified True); `AGENT-PLANS:BEGIN` present and byte-identical (the sectioned refresh touches only the `aw:pointer` section).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: confirm the DECISIONS entry (D124) exists, points to the plans-adopter spec, and cites D123 + D122.
  - Observed evidence: `DECISIONS.md` D124 "The artifact-organization model is generalized to plans" points to spec `20260808-94sey-nek58-01` and cites D123 (the model it extends) and D122 (the `ipd_schema` it reuses).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: confirm the TODO note marks plans done and names prompts the next adopter.
  - Observed evidence: `TODO.md` now reads "Apply the artifact-organization model to `prompts/` (the next adopter after research and plans)", records research + plans DONE (D123/D124) sharing `artifact_core`, and names prompts the weakest next adopter with comms/walkthroughs after.
  - Result: pass
- [x] V-06 validates E-06
  - Required evidence: paste the full-suite `Ran N tests ... OK` summary; confirm leak-clean and no em/en dashes; confirm the AGENTS.md regen diff is limited to the pointer section.
  - Observed evidence: full suite `python3 -m unittest discover -s tests -t .` -> `Ran 673 tests in 154.534s / OK (skipped=1)`. `aw sanitize --agent` exit 0. No em/en dashes in the changed authored files. AGENTS.md regen limited to the new pointer section (empty-diff invariant holds; AGENT-PLANS byte-identical).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Proposal; human review + approval; not auto-executed. Requires Orders 01, 03, 05. Do NOT claim done or move to `executed/` until every `E-*` is performed+checked AND its matching `V-*` is pass+checked with concrete evidence (including the limited AGENTS.md diff and byte-identical AGENT-PLANS); else STOP and report.

Execution contract (per `.agents/plans/README.md` and `AGENTS.md`): commit ONLY this plan's files, path-scoped, never `git add -A`/`-a`, never push; `git add` new files first. Paste ACTUAL runner output; never claim a pass not run. No em or en dashes in authored Markdown. STOP and report if execution exceeds scope (scaffold/pointer/DECISIONS/TODO only; edit only the existing `agents_pointer_prose`; regenerate AGENTS.md, do not hand-edit). Terminal transition is a POST-gate transaction, not a checklist item. Never create or push a tag / Release / PyPI upload.
