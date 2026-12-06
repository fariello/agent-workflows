---
subject: 25zuw-vic93
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25zuw-vic93.jsonl; use aw show 25zuw-vic93; agents read .aw/AGENT_QUICKSTART.md -->
# Review: Shared containment predicates and their fail-loud discipline

## Round 1

Reviewed at HEAD `08ae65cb`; the plan was committed and unchanged before review. Author-phase IPD lint
returned clean and verified. The single-definition and fail-loud goals are sound, as are the required
AST/import-graph checks and the instruction not to create product callers for predicates reserved to a
later phase.

The plan is not executable as written because it never names the predicates this Set owns, and its
machine-readable prerequisite omits one producer that its own prose requires.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | UNDER-SCOPE | G. Plan executability / C. Clarity | Scope and E-02 `25zuw-vic93:5-6,35-42`; current predicate ownership in `agent_workflows/wtiso_gate.py:93-102,115-131,159-168` | The executor is told to implement predicates “this Set owns” after reading docstrings, but the plan names none and the current docstrings identify older owners rather than `lanectn` or a child id. The instruction cannot determine which bodies to implement, which to leave raising, or which old ownership labels have been superseded. | C:Medium; U:Low; S:Medium; F:High; Overall:Medium | FIXED | FIXED 2026-09-01. The instruction was genuinely unfollowable: the docstring labels name `83soz-xef26`, `49tov-xit60`, and `86juy-git27`, and NONE names `lanectn` or a child of it. Added a measured PREDICATE OWNERSHIP TABLE enumerating all nine by symbol with current label, disposition (four implement, five leave raising), and whether to wire a caller, plus the near-miss note that `classify_retention` must be left raising even though `92vuf-rav62` implements retention classification. E-02 and E-04 now cite the table instead of the docstrings, and E-04 must update each stale label. |
| PR-002 | HIGH | IN-SCOPE | B. Sequencing | Metadata `25zuw-vic93:8`; workflow history `:20`; execution gate `:145`; orchestrator child table `10rub-kiy41:62-64` | `Item-Dependencies` names only `63tes-sec10`, while the plan's prose and orchestrator require both `63tes-sec10` and `39ror-suw71`. A scheduler that reads metadata can start before permission and deadline rules exist, invalidating the consolidation audit. | C:Low; U:Low; S:Medium; F:High; Overall:Medium | FIXED | FIXED 2026-09-01. Added `executed:39ror-suw71` via `aw ipd dependencies set`; prose and metadata now match. |
| PR-003 | MEDIUM | IN-SCOPE | E. Testing and regression | Required tests `25zuw-vic93:92-102`; baseline commit `59e68d5a`; later test changes in `8ced15ce` | The exact suite count is stale, and the plan's central “one definition” proof must report actual symbols and consumers rather than rely on a historical total. | C:Low; U:Low; S:Low; F:Medium; Overall:Low | FIXED | FIXED 2026-09-01. Baseline replaced with measure-at-execution-time, and V-01 already requires the AST or import-graph inventory of every definition and consumer rather than a historical total. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should the executor infer this Set's predicate ownership from existing docstrings? | No. Require an explicit ownership table in the plan before execution. | Infer that every currently stubbed predicate belongs to this Set, or infer ownership from whichever child first needs a rule. Rejected because current docstrings deliberately assign other phases and E-03 requires unowned predicates to remain fail-loud. | `25zuw-vic93:35-52`; `agent_workflows/wtiso_gate.py:93-168` | yes |

## Round 2

Disclosed self-review by the original author at HEAD `868106a4`. The finding below is fixed in the current plan and spec.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| SR-002 | HIGH | IN-SCOPE | C. Architecture / G. Plan executability | Plan `Scope-Paths` versus host-neutral instructions | Shared predicate work had no declared host-neutral module, making the remediation incompatible with the scope fence. | C:Medium; U:Low; S:Low; F:High; Overall:Medium | FIXED | Added spec R2.6/A5c and declared `agent_workflows/lane_containment.py`; the predicate ownership table remains the authority for implemented and fail-loud bodies. |
