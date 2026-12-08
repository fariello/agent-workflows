---
subject: 95sig-pib90
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95sig-pib90.jsonl; use `aw show 95sig-pib90`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95sig-pib90

## Subject-Path

.aw/records/plans/pending/20261208-fixipdlintloop-01-95sig-pib90-compare-sub-field-indentation-depth-in-ipd-lint-continuation.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, specifications, and records (`agent_workflows/ipd_lint.py`, `agent_workflows/specs.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `agent_workflows/runner_shared.py`, `tests/test_ipd_lint.py`, graduated backlog item `19saf-tez33`, executed plans `36yap-kag43`, `47rap-wit47`, `65day-wot35`, and `67vev-yaj13`, and specification `41tav-mey84` Section 5.3) were verified directly from repository files. Two findings (`PR-001` and `PR-002`) were identified, both with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Referred to `19saf-tez33` without its lifecycle status | Names `19saf-tez33` as a graduated backlog item | Check P accuracy (`PR-002`) |
| `## Deferred / out of scope`, `## Open questions` | Cited "the 2,171-plan corpus" without an authoring-time qualifier | Qualifies the count as "the tracked plan corpus (2,171 plans at authoring)" | Check P and R2 live-count framing (`PR-002`) |
| `## Spec / documentation sync` | Cited specification `41tav-mey84` by path without its descriptive title | Adds specification `41tav-mey84`'s id6 and descriptive title | Section 11.1 record citation form (`PR-002`) |
| `## Approval and execution gate` | Omitted the runner spec-edit acknowledgement requirement for amending `41tav-mey84` | Notes that amending implemented specification `41tav-mey84` requires `--ack-spec-edits '<why>'` for unattended runner dispatch under spec `76hik-sih74` Section 2.5c | Check R2 gate completeness (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/95sig-pib90.jsonl` (`plan_role: child`, `order: 1`, `set: fixipdlintloop`, `from_backlog: 19saf-tez33`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 4 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 0 open questions).

1. Yes - amends Section 5.3 of implemented specification `41tav-mey84` (`.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md`, declared in `scope_paths`) and updates the `_CONTINUATION_SUBFIELDS` parser contract in `agent_workflows/ipd_lint.py::parse` used by `aw ipd lint`, `aw check plans`, and runner gates.
2. No - does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No - focused 4-item plan modifying 1 production file (`agent_workflows/ipd_lint.py`), 1 test file (`tests/test_ipd_lint.py`), and 1 specification plus its metadata log (`41tav-mey84`).
4. Yes - `scope_paths` in `.aw/records/meta/95sig-pib90.jsonl` declares all 4 modified targets.
5. Yes - a regression in `ipd_lint.py::parse` continuation termination could misparse `Observed evidence`, `Execution note`, or sibling sub-fields across the tracked plan corpus and block runner `pre-transition` gates, though the change is easily reversible.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/ipd_lint.py` (`_FENCE_RE` L227, `_SUBFIELD_RE` L232, `_CONTINUATION_SUBFIELDS` L245, `_structural_lines` L461-519, `parse` L960-1195, `leaf_action_blocks` L1202-1235, `unattached_section_prose` L1238-1280, `lint_text` L3231), `agent_workflows/specs.py` (`run_note` L1480-1535, `_refuse_unsafe_descriptive` verified clean on `E-03` message), `agent_workflows/ipd_lifecycle.py` (`_is_plan_own_meta_log` L3620-3654, `_is_implicitly_allowed` L3657-3665), `agent_workflows/check_engine.py` (`stale_record_scope_paths` returns `[]` for `95sig-pib90`), `agent_workflows/runner_shared.py` (`enforce_spec_edit_ack_gate` L28292, `spec_impacts_for_queue` flags `41tav-mey84`), `tests/test_ipd_lint.py` (`_PlanFixture` L228-287, `_conforming_child_fixture` L290, `ContinuationSubfieldOutcomeTests` L4314-4590), graduated backlog item `19saf-tez33`, executed plans `36yap-kag43` (L282, L330), `47rap-wit47`, `65day-wot35`, and `67vev-yaj13`, and specification `41tav-mey84` Section 5.3 (L266-302). All citations resolve accurately; added authoring-time qualifiers and spec descriptive title (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (all 4 declared targets match planned edits including `.aw/records/meta/41tav-mey84.jsonl`, verified necessary because `ipd_lifecycle._is_implicitly_allowed` admits only the plan's own log), `stale_record_scope_paths` clean (`[]`), `item_dependencies: none`, `aw specs note` and `aw specs check` CLI invocations verified, `ContinuationSubfieldOutcomeTests` holds all 5 `livecorpus` neutrality tests and all new tests added by `E-02`, concrete behavioral evidence in every `V-*`, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both exit 0, 0 findings), and execution contract in `## Approval and execution gate` (added missing `--ack-spec-edits` runner gate note under `PR-001`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Pure local text-parsing change in `agent_workflows/ipd_lint.py` using stdlib `str.expandtabs(4)` and `str.lstrip()`. No regex widening or backtracking change (`_SUBFIELD_RE` unchanged), no subprocesses, no network calls, no secrets, and no privilege bypasses. The declared amendment to implemented specification `41tav-mey84` is explicitly listed in `Scope-Paths` and now explicitly notes the Section 2.5c `--ack-spec-edits` gate (`PR-001`). `E-04` runs `aw sanitize --agent` before commit.

### Step R4

- Checked: `_indent_width` mirrors `_structural_lines`'s 4-column tab convention with zero duplication; preserving the outer `struct` loop keeps executed plan `36yap-kag43` (3-space `   - Result: pass` at L330) and the tracked corpus verdict-neutral; `leaf_action_blocks` (`67vev-yaj13` begin-receipt digest) and `unattached_section_prose` remain untouched; behavioral tests in `E-02` follow `GUIDING_PRINCIPLES.md` P16 and cover 4-space nested bullets (positive `pre-transition` and negative `author` pending refusal), tab-indented nested bullets, `Execution note:` nested bullets, 1-space and 2-space sibling termination, and direct `L.parse` verification that a nested `    - Result: pass` does not terminate the block or overwrite sibling `  - Result: failed`; right-sizing is clean (4 cohesive E-items across 4 scope paths, no split needed); `## Spec / documentation sync` truthfully covers `41tav-mey84` Section 5.3 (`E-03`) with zero em/en dashes.

### Step S5

- Checked: Plan has zero pre-existing open questions (`## Open questions`: `None.`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero autonomous decisions on unresolved questions were needed, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R2 Executability and Runner Spec-Edit Gate | `.aw/records/meta/95sig-pib90.jsonl:1` (`scope_paths`), `agent_workflows/runner_shared.py:28292-28375` (`enforce_spec_edit_ack_gate`, `spec_impacts_for_queue`), plan `## Approval and execution gate` (`L174`) | `95sig-pib90` declares an edit to implemented specification `41tav-mey84` (`E-03`), which triggers `runner_shared.enforce_spec_edit_ack_gate` (spec `76hik-sih74` Section 2.5c) and refuses unattended dispatch unless `--ack-spec-edits '<why>'` is supplied. `## Approval and execution gate` omitted this dispatch requirement. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added an explicit note in `## Approval and execution gate` stating that amending specification `41tav-mey84` requires `--ack-spec-edits '<why>'` for unattended runner dispatch (or interactive TTY confirmation) under spec `76hik-sih74` Section 2.5c (recommendation strength: strong). |
| PR-002 | LOW | IN-SCOPE | Check P Technical Writing and Live-Count Framing | `.aw/records/backlog/graduated/20261122-fixipdlintloop-01-19saf-tez33-prevent-ipd-lint-continuation-loop-from-stopping-o.backlog.md:3`, plan `## Goal` (`L12`), `## Deferred / out of scope` (`L124`), `## Spec / documentation sync` (`L139`), `## Open questions` (`L143`), `.aw/system/workflows/plan-review/steps/p-proofread.md:25` | `## Goal` omitted `19saf-tez33`'s `graduated` status; `## Deferred / out of scope` and `## Open questions` cited "the 2,171-plan corpus" without an authoring-time qualifier (the tracked corpus already holds 2,173 plans); and `## Spec / documentation sync` omitted specification `41tav-mey84`'s descriptive title. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `19saf-tez33` as graduated in `## Goal`, qualified the 2,171-plan corpus count as "at authoring" in `## Deferred / out of scope` and `## Open questions`, and added specification `41tav-mey84`'s id6 and descriptive title to `## Spec / documentation sync` (recommendation strength: strong). |
