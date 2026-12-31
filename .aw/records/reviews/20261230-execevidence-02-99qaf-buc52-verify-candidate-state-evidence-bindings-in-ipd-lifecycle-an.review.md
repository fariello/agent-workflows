---
subject: 99qaf-buc52
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99qaf-buc52.jsonl; use aw show 99qaf-buc52; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 99qaf-buc52

## Round 1

Reviewed `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 40 checked. Five findings (`PR-001` `BLOCKER`, `PR-002` `HIGH`, `PR-003` `HIGH`, `PR-004` `MEDIUM`, `PR-005` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place (including adding two missing synced files to `scope_paths` via `aw ipd scope add`, followed by Pass 2 re-verification), leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-02`, `E-04`, `## Project conventions discovered (Step 0)`, `## Proposed changes`, `## Deferred / out of scope (with reason)`, `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `V-02`, `V-04`, `## Approval and execution gate` | Edited `ipd_authoring._exec_placeholder_leaf` without updating `.aw/system/workflows/assess/templates/ipd.md` (deferred to `25moy-rex59`) or `tests/fixtures/record_builder/ready_plan_text_golden.json`, and omitted template/golden/log-format test suites | Added `.aw/system/workflows/assess/templates/ipd.md` and `tests/fixtures/record_builder/ready_plan_text_golden.json` to `scope_paths` via `aw ipd scope add`, required regenerating both in `E-02`, and added `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, and `tests/test_ipd_log_format.py` to `E-04`, `Required tests / validation`, `V-02`, and `V-04` | Prevented guaranteed failures in `tests/test_ipd_templates.py` and `tests/test_record_builder.py` (64 golden cases) on Order 02 (`PR-001`) |
| `E-02` item 2, `E-04` item 1, `V-02` | Claimed `run_sync` treats a populated `Action receipt:` as non-empty manual content ("never auto-removing its matching `V-*` row") | Described actual `compute_sync` / `run_sync` behavior (verbatim preservation on `pending` leaves without execution-begun refusal) and kept `  - Action receipt:` out of `_AUTHORING_PLACEHOLDERS` so `authoring_placeholders_resolved` stays `True` on filled child drafts | Corrected false premise about `compute_sync` and guarded `authoring_placeholders_resolved` (`PR-002`) |
| `E-01` items 1 & 5, `E-03` item 5, `## Proposed changes`, `V-01` | Re-implemented cutover/orchestrator gating ("post-cutover (or undated)") and omitted exact `"IPD-S409 <id>: ..."` / `"IPD-S410 <id>: ..."` finding prefix and `evidence` preservation | Delegated cutover/orchestrator gating to `ipd_lint.exec_evidence_applies` (matching hardened `81poq-zav89`, suppressing undated fixtures), specified exact `"IPD-S409 <leaf.ident>: ..."` / `"IPD-S410 <leaf.ident>: ..."` prefixes, and kept `evidence["scope_audit"]` / `evidence["commit_contents"]` populated | Eliminated cross-plan cutover drift (P8) and ensured `finalize_refusal_is_retryable` parses findings reliably (`PR-003`) |
| `E-01` items 3 & 4, `E-03` items 1-3, `V-01`, `V-03` | Omitted hex-only validation / `--quiet` before `git rev-parse`, repo-root symlink containment check, trailing line-number anchor stripping, and `V-*` `("path", relpath)` verification | Added defensive hex check (`[0-9a-fA-F]{7,40}`), repo-root `is_relative_to` containment check rejecting symlink escapes, `::Symbol`/`#Heading`/`:line` anchor stripping, and symmetric `V-*` path verification emitting `IPD-S410` | Closed security containment, subprocess safety, and `V-*` path-check gaps (`PR-004`) |
| `## Proposed changes` Mermaid flowchart | Flowchart lacked `exec_evidence_applies` branch and checked `E-item` paths only | Added `ipd_lint.exec_evidence_applies` decision node and updated `PathCheck` to cover both `E-*` and `V-*` paths with repo containment | Aligned diagram with normative text per Technical Writing Standard Requirement 12(d)/(e) (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: exports `verify_candidate_evidence_bindings` in `agent_workflows/ipd_lifecycle.py` (consumed by Order 03 `25moy-rex59` in `run_evidence.py`), adds candidate-state gating inside `finalize_precheck`, and updates the child IPD scaffold skeleton, template, and golden fixture.
2. No: declared `scope_paths` contain none of the seven guarded privacy/commit/isolation/sandbox modules.
3. No: 4 `E-*` items across 2 task groups and 7 tightly coupled paths (including template and golden fixture).
4. Yes: all 7 paths are explicitly declared in `scope_paths` in `.aw/records/meta/99qaf-buc52.jsonl`.
5. Yes: an error in `ipd_lifecycle.finalize_precheck` could wrongly refuse valid plans or corrupt `evidence` structure, and changing `ipd_authoring._exec_placeholder_leaf` without updating the synced template and golden fixture breaks `tests/test_ipd_templates.py` and `tests/test_record_builder.py`. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `99qaf-buc52` (0 unresolved across 40 checked pre-edit), `.aw/records/meta/99qaf-buc52.jsonl` (`from_backlog: 98vek-hot86`, `item_dependencies: executed:81poq-zav89`, 5 original `scope_paths`, updated to 7 via `aw ipd scope add`), hardened sibling `81poq-zav89` (Order 01), sibling `25moy-rex59` (Order 03), `agent_workflows/ipd_lifecycle.py` (`finalize_precheck`, `_finalize_precheck_impl`, `frozen_region_digest`, `receipt_is_current`, `_compute_finalize_changed_paths`), `agent_workflows/ipd_authoring.py` (`_exec_placeholder_leaf`, `_AUTHORING_PLACEHOLDERS`, `authoring_placeholders_resolved`, `build_skeleton`, `compute_sync`, `run_sync`), `agent_workflows/run_evidence.py::prove_predicate_reachability`, `tests/test_ipd_authoring.py`, `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, `tests/fixtures/record_builder/ready_plan_text_golden.json`, `tests/test_ipd_log_format.py`, and `tests/test_ipd_lifecycle_cli.py`.
- Verified `PR-001`: `tests/test_ipd_templates.py::TemplateParityTests.test_child_template_matches_generator` asserts byte-for-byte parity between `.aw/system/workflows/assess/templates/ipd.md` and `render_in_file_mirror + build_skeleton`, and `tests/test_record_builder.py::RecordBuilderGoldenTests.test_golden_ready_plan_text` asserts byte-for-byte parity across 64 golden cases in `tests/fixtures/record_builder/ready_plan_text_golden.json` built via `build_skeleton`.
- Verified `PR-002`: `agent_workflows/ipd_authoring.py::compute_sync` never auto-removes `V-*` rows; it copies non-`E-NEW` lines verbatim and refuses sync only on `approved`/`auto-approved` or non-pending `E-*`/`V-*` rows.
- Note for sibling Order 03 `25moy-rex59`: `.aw/system/workflows/assess/templates/ipd.md` is now regenerated in lockstep in `99qaf-buc52`, so `25moy-rex59` does not need to re-edit it (only verify parity if retained, or remove it from `25moy-rex59`'s edit scope during `25moy-rex59`'s review).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` alignment (now 7 declared paths matching `## Scope check` and `## Approval and execution gate`), `item_dependencies: executed:81poq-zav89`, concrete non-tautological evidence in every `V-*`, runtime-demonstration reachability (all V-items demand pytest outputs reachable by construction), durable carrier in `## Deferred / out of scope (with reason)` (`25moy-rex59` pending), `## Approval and execution gate` (all 5 execution contract clauses, non-stopping scope-fence wording, conditional finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Fixed `PR-001` (added missing template and golden fixture to `scope_paths` and `E-02`/`E-04`/`V-02`/`V-04`) and `PR-003` (aligned cutover predicate with `81poq-zav89` and pinned exact `IPD-S409`/`IPD-S410` finding prefixes).

### Step R3

- Checked: full security and privacy rubric (subprocess argument safety, path traversal and symlink containment, trust-boundary input validation, P15 honest-mistake alignment).
- Caught and fixed `PR-004`: required defensive hex-only validation (`[0-9a-fA-F]{7,40}`) and `shell=False` / `--quiet` / bounded timeout before calling `git rev-parse --verify <sha>^{commit}`, required repo-root containment (`is_relative_to(repo_root.resolve())`) before `.exists()` so symlinks cannot escape `repo_root`, and required symmetric candidate-state path verification on `V-*` `Evidence binding:` fields as well as `E-*` `Action receipt:` fields.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (4 `E-*` items across 2 task groups, 7 `scope_paths`, 1 focused concern per item), and `## Spec / documentation sync` (truthfully splits `.aw/system/workflows/assess/templates/ipd.md` here in lockstep with `ipd_authoring.py` and defers specs `76hik-sih74`/`41tav-mey84` and remaining docs to `25moy-rex59`).
- Verified `agent_workflows/run_evidence.py::prove_predicate_reachability` computes name-keyed transitive reachability from `runners.oc`, `runners.agy`, and `runner_shared`, so calling `verify_candidate_evidence_bindings` directly inside `finalize_precheck` makes it statically `reachable` for `25moy-rex59`.
- Verified `tests/test_ipd_authoring.py` (`SyncTests._add_unassigned`) and `tests/test_ipd_log_format.py` (`test_run_scaffold_apply_lint_and_sync_apply`) both anchor on `"  - Execution state: pending\n"`, so emitting `"  - Action receipt:\n"` immediately before it keeps both intact.

### Step S5

- Checked: `## Open questions` (`No open questions.`), all 5 findings (`PR-001`..`PR-005`), and the askme three-way sort.
- All 5 findings had `Overall:Low` Remediation Risk and were fixed in place from authoritative repository evidence; zero unfixed findings remain and zero human decisions are required.
- Recorded one reversible reviewer decision (`D-1`) in `### Decisions` below.

### Step S6

- Pass 1 changed `scope_paths` (added `.aw/system/workflows/assess/templates/ipd.md` and `tests/fixtures/record_builder/ready_plan_text_golden.json` via `aw ipd scope add`), which triggers a Pass 2 re-review check per `steps/s6-rereview.md`.

### Pass 2

- Re-checked: R1 (all citations in `99qaf-buc52` and its review record via `aw check citations`), R2 (`scope_paths` parity between `.aw/records/meta/99qaf-buc52.jsonl`, `## Scope check`, and `## Approval and execution gate`; `E-01`..`E-04` and `V-01`..`V-04` consistency; `aw ipd lint --phase review-finalize --agent`), R3 (containment and subprocess guards in `E-01` items 3-4), R4 (template/golden lockstep and `81poq-zav89` cross-plan alignment), and Check P (Mermaid diagram and prose parity).
- Result: zero new findings, zero structural ambiguities, zero remaining changes needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | UNDER-SCOPE | R2 / R4 (Anti-regression & Scope Completeness) | `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`E-02`, `E-04`, `## Scope check`); `tests/test_ipd_templates.py::TemplateParityTests.test_child_template_matches_generator`; `tests/test_record_builder.py::RecordBuilderGoldenTests.test_golden_ready_plan_text` | Editing `agent_workflows/ipd_authoring.py::_exec_placeholder_leaf` changes `build_skeleton(kind="child", ...)`, which immediately breaks both `tests/test_ipd_templates.py` (byte-parity against `.aw/system/workflows/assess/templates/ipd.md`, which was deferred to `25moy-rex59`) and `tests/test_record_builder.py` (byte-parity against 64 cases in `tests/fixtures/record_builder/ready_plan_text_golden.json`, absent from both plans). Neither file was in `scope_paths`, and neither test suite was in `E-04`/`V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `.aw/system/workflows/assess/templates/ipd.md` and `tests/fixtures/record_builder/ready_plan_text_golden.json` to `scope_paths` via `aw ipd scope add`, required regenerating both in `E-02`, updated `Goal`/`Scope check`/`Spec sync`/`Approval gate`, and added `tests/test_ipd_templates.py`, `tests/test_record_builder.py`, and `tests/test_ipd_log_format.py` to `E-04`/`Required tests`/`V-02`/`V-04`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 (Factual Accuracy of `compute_sync`) | `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`E-02` item 2); `agent_workflows/ipd_authoring.py::compute_sync`, `agent_workflows/ipd_authoring.py::_AUTHORING_PLACEHOLDERS` | `E-02` item 2 claimed `run_sync` "treats a leaf carrying a populated `Action receipt:` as non-empty manual content (never auto-removing its matching `V-*` row)", but `compute_sync` never auto-removes `V-*` rows at all. Meanwhile `E-02` omitted the actual invariant that `  - Action receipt:` must stay out of `_AUTHORING_PLACEHOLDERS` so completed child drafts with an empty execution-time `Action receipt:` still pass `authoring_placeholders_resolved`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-02` item 2 (and `E-04`/`V-02`) to verify verbatim preservation of populated receipt/binding sub-fields on `pending` leaves through `compute_sync`/`run_sync` and to keep `  - Action receipt:` out of `_AUTHORING_PLACEHOLDERS`. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R2 / R4 (Cross-Plan Cutover Alignment & Finding Format) | `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`E-01` items 1 & 5); `.aw/records/plans/pending/20261230-execevidence-01-81poq-zav89-enforce-e-item-action-receipts-and-concrete-v-evidence-in-ip.ipd.md` (`E-02`); `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl`; `agent_workflows/runner_shared.py::finalize_refusal_is_retryable` | `E-01` duplicated cutover/orchestrator checks ("post-cutover (or undated)"), diverging from hardened `81poq-zav89`'s canonical `ipd_lint.exec_evidence_applies` predicate (which suppresses undated fixtures), omitted the exact `"IPD-S409 <leaf.ident>: ..."` / `"IPD-S410 <leaf.ident>: ..."` prefix required by `finalize_refusal_is_retryable`, and did not specify preserving `evidence["scope_audit"]` / `evidence["commit_contents"]` on refusal. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 1 and 5 (plus `E-03`, `Proposed changes`, and `V-01`) to delegate gating to `ipd_lint.exec_evidence_applies`, emit `"IPD-S409 <leaf.ident>: ..."` / `"IPD-S410 <leaf.ident>: ..."` strings, and keep `evidence["scope_audit"]` and `evidence["commit_contents"]` populated on `EXIT_FINDINGS`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R3 / R4 (Security Containment & `V-*` Path Symmetry) | `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`E-01` items 3 & 4, `E-03` items 1-3) | `E-01` items 3 and 4 omitted defensive hex-only validation before `git rev-parse`, omitted repo-root symlink containment (`is_relative_to`) before `.exists()`, omitted trailing `:\d+(?:-\d+)?` line-hint stripping on anchored paths, and checked `("path", relpath)` only on `E-*` leaves while skipping `V-*` `Evidence binding:` path tokens. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added hex validation (`[0-9a-fA-F]{7,40}`), `shell=False` / `--quiet` / timeout, repo-root `is_relative_to` containment check, `::Symbol`/`#Heading`/`:line` stripping, and symmetric `V-*` path verification (`IPD-S410`) to `E-01`, `E-03`, `V-01`, and `V-03`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P (Technical Writing Standard Req 12) | `.aw/records/plans/pending/20261230-execevidence-02-99qaf-buc52-verify-candidate-state-evidence-bindings-in-ipd-lifecycle-an.ipd.md` (`## Proposed changes` Mermaid flowchart) | The Mermaid flowchart lacked the `exec_evidence_applies` gate and described `PathCheck` for `E-item` paths only, diverging from the updated `E-01` text. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `ipd_lint.exec_evidence_applies` decision node and updated `PathCheck` to cover contained `E`/`V` paths. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `.aw/system/workflows/assess/templates/ipd.md` and `tests/fixtures/record_builder/ready_plan_text_golden.json` be regenerated in Order 02 (`99qaf-buc52`) alongside `ipd_authoring.py` or left for Order 03 (`25moy-rex59`)? | Regenerate both in Order 02 (`99qaf-buc52`) in lockstep with `ipd_authoring._exec_placeholder_leaf` | Leave `.aw/system/workflows/assess/templates/ipd.md` in Order 03 (`25moy-rex59`) (rejected: causes Order 02's integration suite check to fail immediately on `tests/test_ipd_templates.py` and `tests/test_record_builder.py`) | `tests/test_ipd_templates.py::TemplateParityTests.test_child_template_matches_generator`, `tests/test_record_builder.py::RecordBuilderGoldenTests.test_golden_ready_plan_text` | yes |
