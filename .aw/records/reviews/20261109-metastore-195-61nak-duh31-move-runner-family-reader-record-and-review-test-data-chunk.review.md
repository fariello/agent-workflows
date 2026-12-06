---
subject: 61nak-duh31
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/61nak-duh31.jsonl; use aw show 61nak-duh31; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 61nak-duh31

## Round 1

This review ran at HEAD `b556ce659` in a non-interactive runner review-sweep lane worktree. The tracked plan at `.aw/records/plans/pending/20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md` was committed and unmodified, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent --verbose` returned `clean` (`0` errors, `0` warnings, `0` info advisories). Live inspection against governing spec `45xew-rij49` section 6, parent plan `89vid-yez61`, the 8 target test modules in `tests/`, and the batch rule uncovered one `HIGH`, one `MEDIUM`, and one `LOW` finding (`PR-001..PR-003`), all fixed in place. Pass 2 re-checked `E-01..E-04` and `V-01..V-04`, and `aw ipd lint --phase review-finalize --agent --verbose` returned `clean` with `0` findings across all severities.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Approval and execution gate | Omitted Scope fence hand-mv restriction and conditional runner/executor finalize clause | Added explicit `never a hand git mv` and conditional runner/executor ownership clause ("When `aw oc run` or `aw agy run` executes the plan...") | PR-001. |
| Open questions (OQ-01) | `- Owner: none` recorded on resolved question | Updated to `- Owner: plan author` and recorded decision in `### Decisions` (D-1) | PR-002. |
| Proposed changes | Lacked Requirement 12 Mermaid diagram | Added Mermaid `flowchart TD` diagram to `Proposed changes` showing batch progression | Proofreading, PR-003. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. Yes. `61nak-duh31` converts 8 runner and attention test modules to use the shared record builder `tests/record_builder.py` via the Order-49 fixture codemod.
2. No. It converts test data fixtures in test modules, not execution runners, commit locks, or isolation boundaries.
3. No, it is right-sized at 4 E-items (3 batch items of at most 4 modules each and 1 finishing item) across 8 test files.
4. Yes. `- Scope-Paths:` explicitly lists all 8 test module paths plus the plan itself.
5. Yes. Test outcome preservation: per-test outcomes must remain identical before and after conversion.

AW-TIER: complex

### Step R1

- Checked: governing spec `.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (section 6 and section 7 step 6); parent plan `89vid-yez61` (Order 39); research `22weq-nix66` guidance; and the 8 test modules in `tests/`.
- Found owner violation in OQ-01 (`PR-002`): OQ-01 recorded `- Owner: none` on a resolved question. Fixed by setting `- Owner: plan author` and recording D-1 in `### Decisions`.

### Step R2

- Checked: `E-*`/`V-*` bijection (`4/4`: `E-01..E-04` <-> `V-01..V-04`, with `- Highest E allocated: 04` preserved), dependency chain (`E-01, E-02, E-03 -> E-04`), `- Scope-Paths:` completeness (all 8 target modules and the plan declared), and runtime reachability of all `V-*` checks.
- Found missing lifecycle finalize clause in Approval and execution gate (`PR-001`): gate lacked the explicit `never a hand git mv` guard and omitted the conditional runner/executor finalize clause required by `steps/s7-finalize.md`. Fixed in Gate.

### Step R3

- Checked: safety, test outcome invariance, refusal count threshold (at most 25 hand conversions before stop), and rollback semantics. Verified that outcome list diffs must be empty and that `raw_fields=` is used only for deliberate invalid-input tests.

### Step R4

- Checked: conformance with spec `45xew-rij49` section 6, batch rule structure, pytest determinism (`-p no:randomly -n 0`), right-sizing (`4` `E-*` items, `8` work Scope-Paths), and outcome-based testing (`AGENTS.md`).

### Step R5

- Checked: QA/QC (deterministic outcome list diffs before and after), Architect (shared record builder decoupling test data from storage layout changes), Software Engineer (codemod automation with static refusal classification), and Modest Executor (bounded batch items of at most 4 modules each).

### Step R6

- Checked: `4` `E-*` items in `2` task groups across `8` work `- Scope-Paths:` entries (`- Size assessment: standard`; split from `89vid-yez61` on 2026-11-09 per `22weq-nix66`). No further split is required.

### Step R7

- Checked: `- Item-Dependencies: executed:71jup-kup65, executed:60yas-fez88, executed:80xut-tec30, executed:96jav-hug94, executed:22mik-mep48` (all verified under `.aw/records/plans/`), split parent `89vid-yez61`, and cutover plan `45mih-hop53`. All contracts align cleanly.

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`), updated owner from `none` to `plan author`; recorded three engineering decisions (`D-1..D-3`) in `### Decisions`, all `Reversible: yes`. Zero human-owned questions remain.

### Pass 2

- Re-reviewed `E-01..E-04` and `V-01..V-04` per `steps/s6-rereview.md` rule 1 after adding gate clauses, Mermaid diagram, and formatting decisions.
- Verified 4-to-4 `E-*`/`V-*` bijection, `- Highest E allocated: 04`, valid `- Scope-Paths:` and `- Item-Dependencies:`, zero em/en dashes, and `0` findings across all severities from `aw ipd lint --phase review-finalize --agent --verbose` (`clean`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | IN-SCOPE | R2 / S7 / Approval and execution gate | .aw/records/plans/pending/20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md:178 | Approval and execution gate omitted the explicit hand-mv guard and conditional runner/executor finalize clause, required by steps/s7-finalize.md and rubric G. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added standard hand-mv restriction and conditional runner/executor ownership clause to Gate. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / S5 / OQ-01 | .aw/records/plans/pending/20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md:134 | OQ-01 recorded - Owner: none on a resolved question, violating the owner attestation standard in steps/s5-questions.md. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated - Owner: plan author in OQ-01 and recorded the decision in ### Decisions (D-1). Recommendation strength: strong. |
| PR-003 | LOW | IN-SCOPE | Proofreading / Technical writing standard Requirement 12 / R4 | .aw/records/plans/pending/20261109-metastore-195-61nak-duh31-move-runner-family-reader-record-and-review-test-data-chunk.ipd.md:101 | Proposed changes lacked a Mermaid diagram required by requirement 12(b). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added Mermaid flowchart TD diagram in Proposed changes showing batch flow. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Can Chunk 4 execute in any order relative to other chunk plans? | Yes. Module sets are disjoint, each chunk depends on builder and codemod, and none edits `tests/support.py` (which runs in `36koq-piq50` E-09). | Impose strict serial ordering across all 11 chunks (rejected: unnecessary serialization of independent test files). | OQ-01, research `22weq-nix66` | yes |
| D-2 | How are private test helpers handled in target modules? | Delete private record-building helpers (`tests/test_attention_output_safety.py`: `_make_item`; `tests/test_attention_priority_blocker.py`: `_mk_plan`; `tests/test_attention.py`: `_write_research`, `_mk_plan`) when all internal callers move to the record builder; list any surviving helper with justification. | Keep dead helper functions (rejected: leaves redundant untested code paths); delete without caller check (rejected: risk of breaking unmigrated tests). | `61nak-duh31` E-03 | yes |
| D-3 | What is the threshold for halting hand conversions? | Stop after codemod step 3 if hand conversion count exceeds 25, commit proved codemod rewrites, and report subset for re-splitting. | Attempt unbounded manual conversions (rejected: high risk of agent mistakes and drift). | `61nak-duh31` Batch rule step 4, research `22weq-nix66` | yes |
