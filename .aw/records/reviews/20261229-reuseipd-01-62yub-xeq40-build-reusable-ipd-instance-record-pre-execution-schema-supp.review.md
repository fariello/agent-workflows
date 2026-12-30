---
subject: 62yub-xeq40
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/62yub-xeq40.jsonl; use aw show 62yub-xeq40; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 62yub-xeq40

## Round 1

Reviewed `.aw/records/plans/pending/20261229-reuseipd-01-62yub-xeq40-build-reusable-ipd-instance-record-pre-execution-schema-supp.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 55 checks. Six findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `HIGH`, `PR-004` `MEDIUM`, `PR-005` `MEDIUM`, `PR-006` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `complex`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` item 2 | Dense paragraph; placed reusable refusal in `_finalize_precheck_impl` after step 1 without guarding `finalize(..., without_receipt=...)` against `derive_baseline() == None`, and cited `runner_shared.dependency_status_detailed` without its `(item, state)` contract or standalone `run_id=None` handling | Split `E-02` into four numbered items; specified direct reusable refusal in `finalize` before `finalize_precheck` (preserving `FINDING_RECEIPT_NEVER_ISSUED` in `_finalize_precheck_impl` when `receipt is None and without_receipt is None`), explicit two-step dependency check with synthetic execute item and empty-queue state, and `run_id` or `None` handling | Fixed execution/contract bugs and improved structure (`PR-001`, `PR-002`, `PR-004`, `PR-006`) |
| `E-03`, `E-05`, `## Findings`, `## Proposed changes` item 3 | Omitted `_staged_log_only_executed_transitions` (which silently skips `staged.kind != "ok"` logs) and misstated that `validate_transition_edge` did not block `reusable -> executed` at all | Added `_staged_log_only_executed_transitions` fail-closed coverage for staged corrupt/illegal `reusable -> executed` logs when HEAD is `reusable`, required `check()` to short-circuit before journal/merge-commit exemptions, and accurately noted `validate_transition_edge`'s current generic `missing predecessor` fall-through | Closed pre-commit hook bypass and fixed factual claim (`PR-003`, `PR-006`) |
| `E-04`, `E-05`, `## Proposed changes` item 4 | Used `frozen_plan_digest` in `E-05` vs `source_bytes_sha256` in `E-04`, left `verify_run_commit_contents` unqualified, omitted canonical instance JSON field list, and omitted `plan_id` traversal validation in `instance_record_path` and path-safety checks on `source_path` | Standardized on `source_bytes_sha256` + `frozen_region_digest`, qualified `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents`, enumerated canonical instance JSON keys shared with `43kim-mis86`, and required `artifact_core.is_valid_artifact_id(plan_id)` and repo-relative `source_path`/`scope_delta` validation | Fixed cross-plan contract, citation, and path-traversal gaps (`PR-004`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: changes `agent_workflows/ipd_schema.py::checkpoint_allows_status`, `agent_workflows/ipd_lifecycle.py::begin` receipt schema and `finalize` refusal contract, `agent_workflows/artifact_meta.py::validate_transition_edge`, `agent_workflows/hooks/executed_transition_gate.py`, and introduces the new `agent_workflows/reusable_ipd.py` module and JSON instance record schema consumed by siblings `43kim-mis86` (Order 02) and `92pig-ser24` (Order 03).
2. Yes: modifies commit-time guard `agent_workflows/hooks/executed_transition_gate.py`, lifecycle gate `agent_workflows/ipd_lifecycle.py`, metadata transition validator `agent_workflows/artifact_meta.py`, and adds leak-sanitizer / path-safety checks in `agent_workflows/reusable_ipd.py`.
3. Yes: 5 `E-*` items across 3 task groups touching 5 core/hook production modules and 2 test modules (7 `scope_paths`).
4. Yes: `scope_paths` explicitly declares all 7 files in `.aw/records/meta/62yub-xeq40.jsonl` (inspected via `aw show 62yub-xeq40`).
5. Yes: an error in `READY_TO_EXECUTE`, `finalize_precheck` receipt classification, `validate_transition_edge`, or `executed_transition_gate` can break existing one-off plan gates, regress `tests/test_finidem_reusable_not_finalized.py`, or weaken pre-commit terminalization protection.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `62yub-xeq40` (0 unresolved across 55 citations pre-edit), `.aw/records/meta/62yub-xeq40.jsonl` (`from_spec: 76hik-sih74`, `from_backlog: 75kef-gas64`, `item_dependencies: none`, 7 `scope_paths`), specification `76hik-sih74` Sections 4.7 and 6.2, backlog `75kef-gas64`, Set `reuseipd` orchestrator `99seg-xas31` and siblings `43kim-mis86` and `92pig-ser24`, `agent_workflows/ipd_schema.py` (`checkpoint_allows_status`, `READY_TO_EXECUTE`, `STANDING`, `bijection_errors`, `validate_meta`), `agent_workflows/ipd_lint.py` (`_is_terminal_dir`, `lint_text`, `_READINESS_GATED_STATUSES`, `_scope_paths_gate_applies`), `agent_workflows/ipd_lifecycle.py` (`begin`, `_finalize_precheck_impl`, `finalize`, `validate_transition`, `verify_run_commit_contents`), `agent_workflows/artifact_meta.py` (`validate_transition_edge`), `agent_workflows/hooks/executed_transition_gate.py` (`_staged_plan_executed_transitions`, `_staged_log_only_executed_transitions`, `_log_executed_append_verdict`, `check`), `agent_workflows/check_engine.py::evaluate_ipd_dependencies`, `agent_workflows/runner_shared.py` (`state_root`, `plan_bucket`, `dependency_status_detailed`, `edge_satisfied`), `tests/test_ipd_schema.py`, and `tests/test_finidem_reusable_not_finalized.py`.
- Found and fixed concrete reference and behavioral mismatches (`PR-001`..`PR-004`, `PR-006`): `finalize(..., without_receipt=...)` `derive_baseline()` fall-through, `dependency_status_detailed(item, state)` signature contract, `_staged_log_only_executed_transitions` `staged.kind != "ok"` skip, `frozen_plan_digest` vs `source_bytes_sha256`, unqualified `verify_run_commit_contents`, and `validate_transition_edge` current generic `missing predecessor` behavior.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-05` <-> `V-01..V-05`), `scope_paths` (7 files), `item_dependencies: none`, pre-cutover `from_spec: 76hik-sih74` (filename `20260826`, predates `20261001` spec-trace cutover), execution contract in `## Approval and execution gate` (all 5 elements conformant), `IPD-Q502` (zero disguised human preconditions), and concrete non-vacuous test demands in `V-01`..`V-05`.
- Verified `ipd_lint.lint_file(reusable_plan, checkpoint="pre-execution")` will genuinely evaluate (not short-circuit to `legacy`, since `_is_terminal_dir("reusable")` is `False`) and pass once E-01 admits `STANDING` at `pre-execution`.

### Step R3

- Checked: full security and privacy rubric against `DECISIONS.md` D92, specification `76hik-sih74` Section 6.2 bullet 1, and local pre-commit hook integrity.
- Closed two security gaps: (1) `_staged_log_only_executed_transitions` skipping corrupt/illegal staged `reusable -> executed` logs (`PR-003`), and (2) missing `artifact_core.is_valid_artifact_id(plan_id)` path-traversal validation in `instance_record_path` and repo-relative `source_path`/`scope_delta` validation in `write_reusable_instance_record` (`PR-005`).
- Confirmed recurring instance records remain under gitignored `<runs root>/<run-id>/instances/<id6>.json`, avoiding git-history bloat and local-leak exposure.

### Step R4

- Checked: engineering rubric (A correctness/atomicity, C architecture/reuse, D anti-regression/invariants, E testing/verification, F KISS/principles, right-sizing, and `## Spec / documentation sync`).
- Confirmed atomic writes (`_atomic_write_json` in `begin`, temp-file + `os.replace` in `write_reusable_instance_record`), preservation of `READY_TO_EXECUTE`, `pre-transition`, and `tests/test_finidem_reusable_not_finalized.py`, right-sizing (5 `E-*` items, 3 task groups, 7 `scope_paths`), and truthful `## Spec / documentation sync` (spec `76hik-sih74` and docs deferred to Order 03 `92pig-ser24` once runner wiring in Order 02 `43kim-mis86` also lands).

### Step R5

- Checked: all eight reviewer personas (`.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`).
  - QA / QC & Testing/regression: caught `finalize(..., without_receipt=...)` `derive_baseline()` edge case (`PR-001`), log-only hook bypass (`PR-003`), standalone `begin` with `run_id=None` (`PR-004`), and `source_bytes_sha256` naming consistency (`PR-004`).
  - Architect & Software engineer: verified `READY_TO_EXECUTE` isolation avoids ripple across `status_set`/`ipd_lint`/`lifecycle_policy`, `dependency_status_detailed` receives synthetic empty-queue state (`PR-002`), and `reusable_ipd.py` stays pure stdlib with clean separation from runner wiring.
  - Power user, Novice, UI/UX, Stakeholder: verified exact Section 4.7 failure messages carry actionable recovery commands, standalone `aw ipd begin` works without a runner `run_id`, and `tests/test_finidem_reusable_not_finalized.py` fail-open control stays intact.

### Step R6

- Checked: scope breadth, conceptual density per E-item, and Set `reuseipd` decomposition (`62yub-xeq40` Order 01 -> `43kim-mis86` Order 02 -> `92pig-ser24` Order 03).
- Confirmed `62yub-xeq40` is tightly bounded at 5 E-items, 3 task groups, and 7 `scope_paths` covering one coherent primitives/guards layer; runner wiring and registry/spec/docs binding are already split into Orders 02 and 03.
- Split-Recommended: no

### Step R7

- Checked: cross-plan consistency across Set `reuseipd` (`99seg-xas31` Order 00, `62yub-xeq40` Order 01, `43kim-mis86` Order 02, `92pig-ser24` Order 03).
- Verified `62yub-xeq40` exports every symbol consumed by `43kim-mis86` (`consume_begin_receipt`, `build_reusable_instance_record`, `write_reusable_instance_record`, `list_reusable_instance_records`, `verify_reusable_source_stable`, `verify_reusable_instance_record`, `verify_reusable_no_terminal_move`) and bound by `92pig-ser24` (`IPD_REUSE_FINDING_CODES`), with disjoint `scope_paths` across all three children and matching instance-record JSON keys (`PR-004`).
- Note for Order 03 (`92pig-ser24`, non-blocking for `62yub-xeq40`): `92pig-ser24` already flags verifying whether `hooks.executed_transition_gate.check` resolves through `agent_workflows.hooks` in `run_evidence._resolve_predicate_symbol` and carries a documented fallback to top-level predicates.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all six findings (`PR-001`..`PR-006`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), both deferred rows carry valid live pending carriers (`43kim-mis86` and `92pig-ser24`), and all six findings are `FIXED` in place with zero autonomous judgement calls needing a `### Decisions` section.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2/Executability & R4/Correctness | `agent_workflows/ipd_lifecycle.py::_finalize_precheck_impl:4580-4675`, `agent_workflows/ipd_lifecycle.py::finalize:7748-7756`, `tests/test_finidem_reusable_not_finalized.py:163-185` | Placing the reusable refusal in `_finalize_precheck_impl` only after step 1 causes `finalize(..., without_receipt=...)` on a standing `reusable` plan with no `approved` commit in git history to return `FINDING_RECEIPT_NEVER_ISSUED` (from `derive_baseline() is None`) instead of `IPD-REUSE-NO-TERMINAL-MOVE`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified checking reusable status/bucket directly in `finalize` before `finalize_precheck` (so `finalize` always returns `IPD-REUSE-NO-TERMINAL-MOVE`), while `_finalize_precheck_impl` keeps `FINDING_RECEIPT_NEVER_ISSUED` only when `receipt is None and without_receipt is None` and refuses with `IPD-REUSE-NO-TERMINAL-MOVE` whenever a receipt or `without_receipt` is present. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1/References & R2/Executability | `agent_workflows/runner_shared.py::dependency_status_detailed:75997-76115`, `agent_workflows/check_engine.py::evaluate_ipd_dependencies:11226-11245`, `agent_workflows/ipd_lifecycle.py::begin:2412-2700` | `E-02` instructed `ipd_lifecycle.begin` to call `runner_shared.dependency_status_detailed` without noting that it requires a queue `item` dict and runner `state` dict rather than raw paths, or separating syntax/cycle validation (`evaluate_ipd_dependencies`) from runtime edge satisfaction. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified the exact two-step check in `E-02`, `## Project conventions discovered`, and `## Proposed changes` item 2: `evaluate_ipd_dependencies(repo_root, phase="pre-execution", plans=[(plan_path, plan_text)])` followed by `dependency_status_detailed` with a synthetic execute item and empty-queue state (`{"repo": str(repo_root), "queue": []}`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R1/References & R3/Security | `agent_workflows/hooks/executed_transition_gate.py::_staged_plan_executed_transitions:183-295`, `_staged_log_only_executed_transitions:311-372`, `check:691-765` | `E-03` omitted `_staged_log_only_executed_transitions`, which skips any staged log with `staged.kind != "ok"` (L360). Once `validate_transition_edge` refuses `reusable -> executed`, a staged log-only `reusable -> executed` tamper would replay as `corrupt`, be skipped silently, and exit 0 from the pre-commit hook. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `E-05`, `## Findings`, and `## Proposed changes` item 3 to cover `_staged_log_only_executed_transitions` (failing closed with `IPD-REUSE-NO-TERMINAL-MOVE` when HEAD is `reusable` and the staged log is corrupt or enters `executed`) and short-circuiting `check()` before journal/merge-commit exemptions. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R1/References & R7/Cross-Plan | `.aw/records/plans/pending/20261229-reuseipd-01-62yub-xeq40-build-reusable-ipd-instance-record-pre-execution-schema-supp.ipd.md` `E-02`, `E-04`, `E-05`; `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents:3969`; `43kim-mis86` `E-03` | `E-05` named `frozen_plan_digest` while `E-04` and the ER diagram named `source_bytes_sha256`, `E-04` left `verify_run_commit_contents` unqualified, `E-04` did not enumerate the exact instance JSON keys consumed by `43kim-mis86`, and `E-02` did not specify standalone `run_id=None` handling in `begin`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized on `source_bytes_sha256` and `frozen_region_digest`, qualified `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents`, enumerated canonical instance JSON keys in `E-04`, and documented `run_id` or `None` handling in `E-02` and `E-05`. Recommendation strength: strong. |
| PR-005 | MEDIUM | IN-SCOPE | R3/Security | `.aw/records/plans/pending/20261229-reuseipd-01-62yub-xeq40-build-reusable-ipd-instance-record-pre-execution-schema-supp.ipd.md` `E-04` item 2, `E-05` | `instance_record_path(run_dir, plan_id)` did not explicitly validate `plan_id` with `artifact_core.is_valid_artifact_id` to prevent path traversal outside `<run_dir>/instances/`, and `write_reusable_instance_record` did not explicitly reject absolute/`..` `source_path` values. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `agent_workflows/artifact_core.py::is_valid_artifact_id(plan_id)` validation in `instance_record_path` and `write_reusable_instance_record`, repo-relative path validation on `source_path` and `scope_delta`, and matching negative tests in `E-05`. Recommendation strength: strong. |
| PR-006 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-reuseipd-01-62yub-xeq40-build-reusable-ipd-instance-record-pre-execution-schema-supp.ipd.md` `E-02`, `## Findings` item 3; `agent_workflows/artifact_meta.py::validate_transition_edge:800-828` | `E-02` was a single 195-word paragraph, and `## Findings` item 3 inaccurately implied `validate_transition_edge` allowed `reusable -> executed` instead of noting it currently falls through to generic `missing predecessor`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `E-02` into four numbered items and corrected `## Findings` item 3 to describe the current generic `missing predecessor` fall-through. Recommendation strength: medium. |
