---
subject: 25moy-rex59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/25moy-rex59.jsonl; use aw show 25moy-rex59; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 25moy-rex59

## Round 1

Reviewed `.aw/records/plans/pending/20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 67 checked. Four findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place (including removing `.aw/system/workflows/assess/templates/ipd.md` from `scope_paths` via `aw ipd scope remove` because prerequisite `99qaf-buc52` now updates it in lockstep with `ipd_authoring.py`, followed by Pass 2 re-verification), leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-04` item 3, `F-04`, `## Proposed changes`, `## Scope check`, `## Spec / documentation sync`, `V-04`, `## Approval and execution gate` | Included `.aw/system/workflows/assess/templates/ipd.md` in `25moy-rex59`'s `scope_paths` and edit list even though prerequisite `99qaf-buc52` now regenerates it in lockstep with `ipd_authoring.py` | Removed `.aw/system/workflows/assess/templates/ipd.md` via `aw ipd scope remove`, noted prerequisite `99qaf-buc52` owns its regeneration, and verified parity via `tests/test_ipd_templates.py` in `E-05` | Prevented duplicate edit and unmodified declared `scope_paths` refusal at finalize (`PR-001`) |
| `E-02` item 1, `## Proposed changes` item 2, `V-02` | Instructed passing `when="2026-12-30"` to `RecordBuilder().plan(..., text_only=True)` written to `gibberish.ipd.md` | Required materializing the `2026-12-30` synthetic plan with a dated clustered filename (`20261230-...ipd.md`) or `RecordBuilder(Path(td)).plan(..., when="2026-12-30")` | Aligned with hardened `81poq-zav89`'s `exec_evidence_applies` so the fixture resolves `Date = "2026-12-30"` instead of undated `None` (`PR-002`) |
| `E-03` item 1, `E-04` item 1, `E-05` item 1, `## Required tests / validation`, `V-03`, `V-05` | Omitted the preamble's follow-on `"treat the 8 UNBOUND-BY-DEPENDENCY codes..."` sentence, omitted `exec_evidence_applies` from spec `41tav-mey84` Section 10 rule 23, and omitted template/golden/prompt tests from targeted Set verification | Required updating both the preamble bullet list and follow-on `"treat the 6 UNBOUND-BY-DEPENDENCY codes..."` sentence, added `exec_evidence_applies` to `41tav-mey84` rule 23, and added `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py` to `E-05`/`V-05` | Prevented stale preamble prose and aligned spec `41tav-mey84` and targeted verification with Orders 01 and 02 (`PR-003`) |
| `## Proposed changes` Mermaid `erDiagram` | Retained `CHILD_TEMPLATE` entity owned by `99qaf-buc52` | Removed `CHILD_TEMPLATE` relationship from Order 03's `erDiagram` | Kept diagram aligned with `E-04` scope per Technical Writing Standard Requirement 12(d)/(e) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: binds `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` and amends governing specifications `76hik-sih74` and `41tav-mey84` plus lifecycle documentation.
2. No: declared `scope_paths` contain none of the seven guarded privacy/commit/isolation/sandbox modules.
3. No: 5 `E-*` items across 2 task groups and 7 declared `scope_paths` (5 countable work paths excluding the 2 `.spec.md` files).
4. Yes: all 7 paths are explicitly declared in `scope_paths` in `.aw/records/meta/25moy-rex59.jsonl`.
5. Yes: an accidental Markdown table-cell edit in spec `76hik-sih74` breaks `tests/test_all_finding_codes_registry.py` and `tests/test_ipd_exec_finding_codes.py`, an unreachable predicate fails `validate_all_finding_tables()`, and leaving a path owned by `99qaf-buc52` in `scope_paths` triggers `in_scope_unmodified` at finalize. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `25moy-rex59` (0 unresolved across 67 checked pre-edit), `.aw/records/meta/25moy-rex59.jsonl` (`from_backlog: 98vek-hot86`, `item_dependencies: executed:81poq-zav89, executed:99qaf-buc52`, 8 original `scope_paths`, reduced to 7 via `aw ipd scope remove`), hardened siblings `81poq-zav89` (Order 01) and `99qaf-buc52` (Order 02), `agent_workflows/run_evidence.py` (`IPD_EXEC_FINDING_CODES`, `SPEC_76HIK_FINDING_CODES` — verified current partition `61` `BOUND`, `8` `UNBOUND-BY-DEPENDENCY`, `0` `UNBOUND-UNBUILT`), `tests/test_all_finding_codes_registry.py`, `tests/test_ipd_exec_finding_codes.py`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (preamble, Section 4.6, Section 6.2), `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` (Sections 5.2-5.4, 9.2, 10, 10.1 — verified item 22 is the last numbered rule so item 23 is next free), `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (`## Execute`, `## Checkpoint 2: pre-transition gate`), `docs/artifact-lifecycles.md` (`Execute`, `Finalize`), and live carrier backlog `24qim-bev60`.
- Verified `PR-001` (duplicate `.aw/system/workflows/assess/templates/ipd.md` edit now owned by `99qaf-buc52`), `PR-002` (log-format `text_only=True` `gibberish.ipd.md` parses with `Date: None` and would be suppressed by `81poq-zav89`'s `exec_evidence_applies`), and `PR-003` (stale `"treat the 8 UNBOUND-BY-DEPENDENCY codes..."` sentence in `76hik-sih74` preamble).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` alignment (now 7 declared paths matching `## Scope check` and `## Approval and execution gate`), `item_dependencies: executed:81poq-zav89, executed:99qaf-buc52`, concrete non-tautological evidence in every `V-*`, runtime-demonstration reachability, durable carriers in `## Deferred / out of scope (with reason)` (`24qim-bev60` live blocked backlog, valid `Carrier-Declined` for `templates/plans-README.md`), `## Approval and execution gate` (all 5 execution contract clauses, non-stopping scope-fence wording, conditional finalize ownership, explicit `- Action receipt:` reminder), and `IPD-Q502` (zero disguised prose preconditions).
- Verified `E-05`/`V-05` runs bare `python3 -m pytest` (honoring `GEMINI.md` / `AGENTS.md` without `-n0`, extra `-q`, or `-p no:randomly`), `aw check all`, `aw check citations`, and `aw sanitize --agent`.

### Step R3

- Checked: full security and privacy rubric (no new secrets, network calls, or privileged bypasses; preserves fail-closed `validate_all_finding_tables()` and `aw sanitize --agent` verification on combined `HEAD`).
- Verified zero Unicode em/en dashes requirement in `docs/artifact-lifecycles.md` (`E-04`/`V-04`, per `AGENTS.md` and `GUIDING_PRINCIPLES.md` P13).

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (5 `E-*` items across 2 task groups, 5 countable work paths, 1 focused concern per item), and `## Spec / documentation sync` (truthfully covers specs `76hik-sih74`, `41tav-mey84`, `ipd-lifecycle.md`, and `docs/artifact-lifecycles.md`, noting `assess/templates/ipd.md` is owned by `99qaf-buc52`).
- Confirmed all 7 predicates bound in `E-01` (`ipd_lint.check_checkpoint`, `ipd_schema.execution_row_error`, `ipd_schema.execution_receipt_error`, `ipd_schema.validation_row_error`, `ipd_schema.cross_state_error`, `ipd_schema.validation_evidence_error`, `ipd_lifecycle.verify_candidate_evidence_bindings`) match the exact names defined by `81poq-zav89` and `99qaf-buc52` and are reachable from runner entrypoints (`ipd_lint.check_checkpoint` via `lint_file`, `ipd_lifecycle.verify_candidate_evidence_bindings` via `finalize_precheck`, schema helpers via `check_checkpoint`/`check_states`).

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 4 findings (`PR-001`..`PR-004`), and the askme three-way sort.
- All 4 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.

### Step S6

- Pass 1 changed `scope_paths` (removed `.aw/system/workflows/assess/templates/ipd.md` via `aw ipd scope remove`), triggering a Pass 2 re-review check per `steps/s6-rereview.md`.

### Pass 2

- Re-checked: R1 (`aw check citations` on `25moy-rex59` and its review record), R2 (`scope_paths` parity between `.aw/records/meta/25moy-rex59.jsonl`, `## Scope check`, and `## Approval and execution gate`; `E-01`..`E-05` and `V-01`..`V-05` consistency; `aw ipd lint --phase review-finalize --agent`), R4 (cross-plan alignment with hardened `81poq-zav89` and `99qaf-buc52`), and Check P (Mermaid `erDiagram` and prose parity).
- Result: zero new findings, zero structural ambiguities, zero remaining changes needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | OVER-SCOPE | R2 / R4 (Cross-Plan Scope Partition) | `.aw/records/plans/pending/20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` (`E-04` item 3, `## Scope check`, `V-04`, `## Approval and execution gate`); `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`E-02` item 3) | `.aw/system/workflows/assess/templates/ipd.md` is now regenerated in lockstep with `ipd_authoring.py` in prerequisite `99qaf-buc52` so `tests/test_ipd_templates.py` stays green at Order 02 integration. Leaving it in `25moy-rex59`'s `scope_paths` and `E-04` duplicates Order 02's edit and leaves an unmodified declared scope path at Order 03 finalize. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `.aw/system/workflows/assess/templates/ipd.md` via `aw ipd scope remove` (leaving 7 `scope_paths` / 5 work paths), updated `E-04`, `F-04`, `Proposed changes`, `Scope check`, `Spec / documentation sync`, `V-04`, and `Approval and execution gate`, and added `tests/test_ipd_templates.py` to `E-05`/`V-05`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 / R4 (Cross-Plan Cutover Alignment) | `.aw/records/plans/pending/20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` (`E-02` item 1); `tests/test_ipd_exec_finding_codes.py::IpdExecFindingCodesTests.test_binding_honesty_e05`; `.aw/records/plans/pending/20261230-execevidence-01-81poq-zav89-enforce-e-item-action-receipts-and-concrete-v-evidence-in-ip.ipd.md` (`E-02` item 1) | Passing `when="2026-12-30"` to `RecordBuilder().plan(..., text_only=True)` written to `gibberish.ipd.md` still parses with `Date: None` in log format, which hardened `81poq-zav89`'s `exec_evidence_applies` suppresses, so `test_binding_honesty_e05` would fail to trigger `IPD-S409` and `IPD-S410`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 1 and `V-02` to require a dated clustered filename (`20261230-...ipd.md`) or `RecordBuilder(Path(td)).plan(..., when="2026-12-30")` so `exec_evidence_applies` resolves `Date = "2026-12-30"`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R4 (Spec Preamble & Verification Completeness) | `.aw/records/plans/pending/20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` (`E-03` item 1, `E-04` item 1, `E-05` item 1); `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` | Spec `76hik-sih74`'s preamble has a second paragraph immediately after the bullet list citing `"the 8 UNBOUND-BY-DEPENDENCY codes"`, `E-04` item 1 omitted `ipd_lint.exec_evidence_applies` from spec `41tav-mey84` Section 10 rule 23, and `E-05` omitted `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, `tests/test_driver_prompt_ascii.py`, and `tests/test_prompt_required_evidence.py` from its targeted Set pytest list. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`/`V-03` to sync both preamble paragraphs, added `exec_evidence_applies` to `E-04` item 1, and added the 4 test files to `E-05`, `Required tests / validation`, and `V-05`. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | Check P (Technical Writing Standard Req 12) | `.aw/records/plans/pending/20261230-execevidence-03-25moy-rex59-bind-ipd-exec-e-complete-and-ipd-exec-v-evidence-in-run-evid.ipd.md` (`## Proposed changes` Mermaid `erDiagram`) | The `erDiagram` still included `CHILD_TEMPLATE` (`assess/templates/ipd.md`) after `PR-001` moved that file to `99qaf-buc52`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `CHILD_TEMPLATE` from the Mermaid `erDiagram` so diagram and text agree. Recommendation strength: strong. |
