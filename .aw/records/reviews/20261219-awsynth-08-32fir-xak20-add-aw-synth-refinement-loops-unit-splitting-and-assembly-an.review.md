---
subject: 32fir-xak20
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/32fir-xak20.jsonl; use `aw show 32fir-xak20`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 32fir-xak20

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03` items 1-5, `F-01`, `F-02`, `E-04`, `V-03` | Left blind-packet zero-leak pre-dispatch verification, neutral filenames, private `blind_map` scoping, `synth_state.publish_research_record` matrix/assessment publishing, `R-29a` isolation labels, Section 7.3 `deduplicated` and `target-missing` checks, fenced-code-ignoring H2 scanning, defect aggregation in `provenance-invalid`, and single-run `verify` enforcement implicit | Required neutral blind filenames, zero-leak verification before synthesis and verify dispatches, private `<run_dir>` label map, `synth_state.publish_research_record` for matrices (`<C>/matrix.md`) and assessments with `R-29a` isolation labels, full Section 7.3/`R-43` defect aggregation and `check_matrix_targets_after_revise`, and at-most-once `verify` enforcement | Prevents blind-label leakage (`R-41`/`AC-78`), preserves owner-verb/lock/leak-scan invariants (`38cay-zon70`), and closes `R-42`/`R-43`/`R-48` edge cases (`PR-001`) |
| `E-01` items 1-6, `F-03`, `E-04`, `V-01` | Omitted `refine_cap == 0` -> `skipped`, deterministic check failure blocking `R-34` convergence, atomic `<C>/findings.json` (`synth_schema: 1`) persistence, Section 6.4.3 exact `! CAPPED` block wording, and explicit spec-working-document-only guard on `reviews.record_review` (`R-131`) | Added `cap == 0` -> `skipped`, open material finding on `R-34 (c)` failure, atomic `<C>/findings.json` conforming to `80kev-sec91`, Section 6.4.3 `! CAPPED` details, per-section SHA-256 oscillation, and explicit `R-131` guard calling `reviews.record_review` (with custom `actor`) strictly on spec working documents and never on candidates or research subjects | Prevents false convergence, prevents `reviews.record_review` crashes on research subjects (`32wis-suh39`), and aligns `<C>/findings.json` with `80kev-sec91` (`PR-002`) |
| `E-02` items 1-4, `E-04`, `V-02` | Left `unit-index.json` `synth_schema: 1` conformance, dependency-cycle/single-obligation overflow handling, duplicate-obligation `assembly-failed`, author-faceted `synth_state.publish_research_record` delegation, and `refine_cap == 0`/`N == 1` revise budget decrement implicit | Specified `unit-index.json` schema conformance (`80kev-sec91`), topological ordering with overflow/cycle guards, missing (`unit-missing`) vs duplicate (`assembly-failed`) coverage checks, `synth_state.publish_research_record` for integration assessments, and shared dispatch-counter decrement on post-integration revise | Makes `R-52`/`R-53`/`R-54` unit splitting and integration review unambiguous and schema-aligned (`PR-003`) |
| `E-04`, `## Deferred`, `V-02`, `V-03` | `V-02 (b)` demanded `R-93` bound 25 without matching `E-04` test, `V-03 (a)` demanded `R-60` spec creation from generate (owned by `18piz-mus56`), and `V-03` omitted `target-missing` and single-run `verify` checks | Aligned `E-04` and `V-02 (b)` on `synth_budget`'s `R-93` bound (`25` for `N=3`), bounded `V-03 (a)` (`AC-26`) and `V-03 (e)` (`AC-30`) to Order-08 vs Order-10 (`18piz-mus56`) seams, and added `target-missing` and single-run `verify` proofs to `E-04`/`V-03` | Fixes `E-04`/`V-02` drift and eliminates unreachable `R-60` runtime demand in `V-03 (a)` (`PR-004`) |
| `## Goal`, `Step 0`, Mermaid, `## Spec / documentation sync`, `## Approval and execution gate` | Left `MS`/`ACE`/`SHA-256` unexpanded, used informal `mod.func` citations, omitted `R-15`/`R-29`/`R-29a`/`R-131` traceability, omitted `capped-open` verify branch in Mermaid, and omitted transitive prerequisites and `--scope-reason`/`--scope-ack` wording | Expanded first-use abbreviations, normalized citations to Section 11.1 `path::Symbol`, added qualified `37jip-mej96 R-15`/`R-29`/`R-29a`/`R-131` citations, synced Mermaid diagram, and updated gate with transitive prerequisites and `--scope-reason`/`--scope-ack` | Satisfies Technical Writing Requirements 1, 4, 12(d)-(e), `p-proofread.md` Section 11.1, and `s7-finalize.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Defines `agent_workflows/synth_loops.py` and `agent_workflows/synth_synthesis.py` contracts: bounded refinement loop outcomes (`converged`, `accepted`, `capped-unverified`, `capped-open`, `oscillating`, `skipped`), `<C>/findings.json` and `<C>/units/<id6>-index.json` companion files, blind synthesis/verify packets, deterministic `R-43` provenance checks, `X-<n>` conflicts, and `verify` dispatch semantics consumed by `18piz-mus56` (Order 10) and `95wan-xax29` (Order 11).
2. No. Modifies none of the listed private-data, commit, worktree, merge, or sandbox guard modules directly; delegates record publishing and leak scanning to `agent_workflows/synth_state.py::publish_research_record` and process termination to `agent_workflows/runner_shared.py::terminate_process`, while enforcing `R-41` blind-packet stripping before synthesis and verify dispatches.
3. No. Four execution items across four task groups touching three new files (`agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, `tests/test_synth_loops_and_synthesis.py`), situated inside the 13-child Set `awsynth` with strict upstream and downstream interfaces.
4. Yes. `scope_paths` declares `agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, and `tests/test_synth_loops_and_synthesis.py`.
5. Yes. Calling `reviews.record_review` on research subjects fails at runtime; blind-packet leaks defeat `R-41`/`AC-78`; incomplete `R-43` provenance checks or missing `R-34 (c)` checks allow unverified, hallucinated, or non-convergent documents into finalize.

AW-TIER: complex

### Step R1

- Checked: `37jip-mej96` Sections 4.5-4.7, 6.4.3, 7.2-7.4, 7.6, and Section 9 (`AC-12`, `AC-19`..`AC-24`, `AC-26`..`AC-28`, `AC-30`, `AC-31`, `AC-33`, `AC-34`, `AC-65`, `AC-78`, `AC-82`, `AC-97`); `agent_workflows/production_checks.py::parse_spec_requirement_ids` (line 854); `agent_workflows/reviews.py::record_review` and `build_review_event` (lines 550, 674); and sibling plans `46mam-kog69` (Order 00), `32wis-suh39` (Order 03), `28quq-num96` (Order 04), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `46cap-zar80` (Order 09), and `18piz-mus56` (Order 10).
- Verified `production_checks.parse_spec_requirement_ids(spec_text)` and `reviews.record_review` (which `32wis-suh39` extends with optional `actor` and refuses on research subjects), confirming `PR-002`.
- Normalized all code citations to Section 11.1 `path::Symbol` anchors and added missing qualified `R-15`/`R-29`/`R-29a`/`R-131` citations (`PR-005`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), declared `scope_paths`, `item_dependencies` (`executed:80kev-sec91, executed:99bog-fut54`), qualified `37jip-mej96` spec citations, runtime-demonstration reachability, absence of hardcoded mutable counts or code-pinning assertions (P16), absence of disguised human preconditions (`IPD-Q502`), and execution-contract completeness.
- Resolved `V-03 (a)` unreachable `R-60` spec-creation demand (bounded to `R-40` with `18piz-mus56` cited for `R-60`), aligned `E-04` with `V-02 (b)` (`R-93` bound `25` via `synth_budget`), and added missing `target-missing` and single-run `verify` proofs (`PR-004`).
- Updated Scope-fence wording to canonical `--scope-reason`/`--scope-ack` and named transitive prerequisites (`PR-005`).
- `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` both returned `outcome: clean`, exit 0, 0 findings.

### Step R3

- Checked (full form):
  - Blind-packet isolation (`R-41`, `AC-78`): neutral filenames (`candidate-A.md`), YAML front-matter and identity stripping, deterministic pre-dispatch zero-leak verification on both synthesis and verify input directories, and keeping the private label map strictly inside `<run_dir>` (`PR-001`).
  - Owner-verb and leak-scan confinement (`R-70`, `R-88`): delegating assessment and matrix publication to `agent_workflows/synth_state.py::publish_research_record` preserves `leak_sanitizer.scan_text`, `artifact_allocation_lock`, and Section 6.10 MS metadata (`PR-001`, `PR-003`).
  - Gate and provenance integrity (`R-34`, `R-39`, `R-43`): deterministic `R-43` defect aggregation, `R-34 (c)` checks preventing false convergence, and `R-131` spec-working-doc-only refinement events (`readiness=None`, never satisfying gate attestation) (`PR-001`, `PR-002`).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: atomic `<C>/findings.json` and `<C>/units/<id6>-index.json` conforming to `80kev-sec91` schemas; per-section SHA-256 oscillation and double-reopen detection; `refine_cap == 0` -> `skipped`; topological unit ordering with overflow/cycle guards; fenced-code-ignoring H2 scan; `deduplicated` quote retention; `target-missing` tracking across `synth-refine`; at-most-once `verify` guard (`PR-001`, `PR-002`, `PR-003`).
  - Architecture and operability: reuses `production_checks.parse_spec_requirement_ids`, `reviews.record_review`, `synth_state.publish_research_record`, `synth_outcome.validate_companion_files`, `synth_budget`, `synth_dispatch.format_independence_label`, and `runner_shared.terminate_process`.
  - Anti-regression and domain invariants: preserves candidate non-use of `aw specs check`, preserves `R-62` non-mutation of `reviews/`, and never substitutes summaries on `context-overflow` (`R-54`).
  - Testing and verification: comprehensive behavioral tests in `tests/test_synth_loops_and_synthesis.py` (`E-04`, `V-01`..`V-04`), zero code-pinning assertions (P16).
  - KISS and right-sizing: 4 E-items across 3 work `scope_paths`; `## Spec / documentation sync` accurately names every implemented `37jip-mej96` requirement.

### Step R5

- Checked (eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. QA / QC: Caught missing `R-131` spec-only guard (which would crash on research subjects), `refine_cap == 0` -> `skipped` gap, `R-34 (c)` failure-to-finding handling, missing `target-missing` test, and `verify` at-most-once guard.
  2. Testing and regression: Fixed `V-03 (a)` unreachable `R-60` demand, synced `E-04` with `V-02 (b)` (`AC-82`), and added negative tests for duplicate-obligation assembly, `target-missing`, cap-0 `skipped`, and double-reopen oscillation.
  3. UI / UX: Pinned the exact Section 6.4.3 `! CAPPED` human warning block and `fixes-unverified` diagnostics for `capped-open` and `capped-unverified`.
  4. Architect: Connected `synth_loops.py` and `synth_synthesis.py` directly to `synth_state.publish_research_record`, `reviews.record_review` (with custom `actor`), `synth_outcome.validate_companion_files`, `synth_budget`, and `synth_dispatch.format_independence_label`.
  5. Software engineer: Specified per-section SHA-256 hashing, fenced-code-ignoring H2 extraction, atomic `<C>/findings.json`/`<C>/units/<id6>-index.json` writes, and deterministic pre-dispatch blind-leak verification.
  6. Power user: Preserved `--review self`, `--role refine`, `--max-seconds`, and `task_size: small` unit-splitting controls cleanly.
  7. Novice: Expanded `MS`, `ACE`, and `SHA-256` on first use and updated the Mermaid diagram to show `capped-open` on verify cap exhaustion and `R-131` recording.
  8. Stakeholder: Confirmed complete coverage of `37jip-mej96` refinement, splitting, blind synthesis, conflict, and verify requirements (`R-15`/`R-29`/`R-29a`/`R-131` limbs, `R-30`, `R-31`, `R-34`..`R-37a`, `R-40`..`R-43`, `R-46`..`R-48`, `R-52`..`R-54`).

### Step R6

- Checked: Conceptual density across `E-01`..`E-04` and 3 work `scope_paths` (`agent_workflows/synth_loops.py`, `agent_workflows/synth_synthesis.py`, and one test file). Well within the standard size envelope (`IPD-Z603` clean, 0 findings).
- Split-Recommended: no

### Step R7

- Checked: Set `awsynth` Order 00 orchestrator `46mam-kog69` and sibling plans `32wis-suh39` (Order 03), `28quq-num96` (Order 04), `38cay-zon70` (Order 05), `80kev-sec91` (Order 06), `99bog-fut54` (Order 07), `46cap-zar80` (Order 09), and `18piz-mus56` (Order 10).
- Interface and file-partition alignment:
  - `item_dependencies: executed:80kev-sec91, executed:99bog-fut54` matches `46mam-kog69` row 08 and transitively guarantees `58xac-woj13`, `32wis-suh39`, `28quq-num96`, and `38cay-zon70` are `executed`.
  - Zero file overlap with every other child in Set `awsynth`.
  - Consumes `reviews.record_review` (`32wis-suh39`), `synth_budget` (`28quq-num96`), `synth_state.publish_research_record` (`38cay-zon70`), `unit-index.json`/`findings.json` schemas (`80kev-sec91`), and `synth_dispatch.format_independence_label` (`99bog-fut54`); supplies loops, splitting/assembly, blind synthesis, conflicts, and verify to `18piz-mus56` (Order 10).

### Step S5

- Checked: `## Open questions` (`None`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place directly from approved specification `37jip-mej96` and verified repository/sibling contracts. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, and left zero unresolved ambiguities or new findings; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Blind-packet zero-leak guard, `synth_state.publish_research_record` delegation, full `R-42`/`R-43`/Section 7.3 provenance checks, and single-run `verify` guard (`R-15`/`R-29`/`R-29a`/`R-41`..`R-43`/`R-48`, R1/R3/R4/R7) | `.aw/records/plans/pending/20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md:45-58`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:582-603,1341-1363` | `E-03` omitted deterministic pre-dispatch zero-leak checking and neutral filenames on synthesis and verify input directories, omitted delegating matrix (`<C>/matrix.md`) and assessment publication to `synth_state.publish_research_record` with `R-29a` isolation labels, left Section 7.3 `deduplicated` quote checks, fenced-code-ignoring H2 scans, defect aggregation, and `check_matrix_targets_after_revise` implicit, and did not guard `verify` against running twice. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Hardened `E-03` items 1-5, `F-01`, `F-02`, `E-04`, and `V-03` with neutral blind filenames, zero-leak pre-dispatch verification, `synth_state.publish_research_record` delegation with `R-29a` isolation labels, full Section 7.3/`R-43` defect aggregation and `check_matrix_targets_after_revise`, and an explicit at-most-once `verify` guard. |
| PR-002 | BLOCKER | IN-SCOPE | Refinement loop edge cases: `R-131` spec-only guard, `cap == 0` -> `skipped`, `R-34 (c)` failure blocking convergence, exact Section 6.4.3 `! CAPPED` block, and atomic `<C>/findings.json` (`R-30`/`R-34`/`R-35`/`R-36`/`R-131`, R1/R3/R4/R7) | `agent_workflows/reviews.py:550,674`; `.aw/records/plans/pending/20261219-awsynth-03-32wis-suh39-amend-metadata-store-spec-45xew-rij49-and-registry-for-synth.ipd.md:46`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:562-571,760,1098-1108` | `E-01` omitted guarding `reviews.record_review` strictly to spec working documents (with `actor={"tool": "aw synth", "run_id": ...}`; calling it on research subjects fails per `32wis-suh39` and violates `R-131`), omitted `cap == 0` -> `skipped`, left `R-34 (c)` failure behavior unstated, omitted atomic `<C>/findings.json` (`synth_schema: 1`) persistence, and omitted Section 6.4.3 `! CAPPED` details. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 1-6, `F-03`, `E-04`, and `V-01` with `cap == 0` -> `skipped`, open material finding on `R-34 (c)` failure, atomic `<C>/findings.json` conforming to `80kev-sec91`, exact Section 6.4.3 `! CAPPED` block, per-section SHA-256 oscillation, and explicit spec-working-doc-only `R-131` guard. |
| PR-003 | HIGH | IN-SCOPE | Unit splitting/assembly manifest schema, dependency/overflow guards, duplicate-obligation rejection, and author-faceted assessment delegation (`R-52`/`R-53`/`R-54`, R2/R4/R7) | `.aw/records/plans/pending/20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md:35-42`; `.aw/records/specs/implementing/20261024-specflow-30-37jip-mej96-synth-merged.spec.md:612-621` | `E-02` omitted `80kev-sec91` `unit-index.json` (`synth_schema: 1`) conformance, single-obligation overflow / dependency-cycle handling, explicit duplicate-obligation `assembly-failed` coverage, `synth_state.publish_research_record` delegation for integration assessments, and shared dispatch-counter decrement on post-integration revise. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` items 1-4, `E-04`, and `V-02` with `unit-index.json` schema conformance, topological ordering and overflow/cycle handling, duplicate-obligation `assembly-failed` testing, `synth_state.publish_research_record` delegation, and dispatch-counter decrement. |
| PR-004 | HIGH | IN-SCOPE | `V-03 (a)` unreachable `R-60` spec-creation demand, `E-04`/`V-02 (b)` `AC-82` mismatch, and missing `target-missing`/`verify` proofs (R2/R4) | `.aw/records/plans/pending/20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md:64-78,139-151`; `.aw/records/plans/pending/20261219-awsynth-10-18piz-mus56-add-aw-synth-run-engine-stage-gates-resume-cancel-reject-acc.ipd.md:24` | `V-03 (a)` demanded working-spec creation from generate (`R-60`/`AC-26`), which is owned by sibling `18piz-mus56` (Order 10); `V-02 (b)` demanded `R-93` bound `25` (`AC-82`, implemented in `28quq-num96`) without a matching `E-04` test bullet; and `V-03` omitted `target-missing` and single-run `verify` checks. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Bounded `V-03 (a)` (`AC-26`) and `V-03 (e)` (`AC-30`) to Order-08 vs Order-10 (`18piz-mus56`) seams in `## Deferred` and `V-03`, synced `E-04` and `V-02 (b)` on `synth_budget` `R-93` = `25`, and added `target-missing` and single-run `verify` proofs to `E-04`/`V-03`. |
| PR-005 | MEDIUM | IN-SCOPE | Technical writing abbreviations, Section 11.1 code citations, `R-15`/`R-29`/`R-29a`/`R-131` traceability, Mermaid sync, and Scope-fence wording (P/R1/R2/S7) | `.aw/records/plans/pending/20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.ipd.md:10,80-120,165`; `.aw/system/workflows/technical-writing/technical-writing.md`; `.aw/system/workflows/plan-review/steps/s7-finalize.md` | Left `MS`/`ACE`/`SHA-256` unexpanded, used informal `mod.func` citations, omitted qualified `R-15`/`R-29`/`R-29a`/`R-131` traceability, omitted the `verify` cap-0 `capped-open` branch in Mermaid, and omitted transitive prerequisites and `--scope-reason`/`--scope-ack` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded abbreviations on first use, normalized citations to Section 11.1 `path::Symbol`, added qualified `R-15`/`R-29`/`R-29a`/`R-131` traceability, synced Mermaid diagram, and updated `## Approval and execution gate` with transitive prerequisites and `--scope-reason`/`--scope-ack` wording. |
