---
subject: 91qom-pef14
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91qom-pef14.jsonl; use `aw show 91qom-pef14`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91qom-pef14

## Subject-Path

.aw/records/plans/pending/20261209-revattest-01-91qom-pef14-classify-staged-companion-review-kind-via-review-kind-of-fil.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited source modules, helper functions, callers, specifications, backlog items, and regression test suites (`agent_workflows/runner_shared.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/review_findings.py`, spec `45xew-rij49` Section 4.4 / `SR-601`, backlog `29bir-vir73`, `tests/test_companion_runner_integration.py`, `tests/test_review_orch_readiness_companion.py`, and all five existing targeted test files) were verified directly from repository files. Two `LOW` findings (`PR-001` and `PR-002`, both `Low` Remediation Risk) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Called graduated backlog item `29bir-vir73` "open backlog item `29bir-vir73`" | States "graduated backlog item `29bir-vir73`" | Check P factual accuracy (`PR-001`) |
| `E-02` scenarios (a), (c), (d), `## Proposed changes` items 2.1, 2.3, 2.4 | Described `runner_shared.reconcile_disposition` as returning bare `"fail-gate"` / `"reviewed"` without noting its 2-tuple return or refusal reset on reuse | Specifies unpacking `disp, _ = runner_shared.reconcile_disposition(...)` and using a fresh `item` dict (or clearing `item["refusal"]`) before asserting `item.get("refusal") is None` in scenario (d) | Match actual `reconcile_disposition` return contract and side-effect behavior (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/91qom-pef14.jsonl` (`plan_role: child`, `order: 1`, `set: revattest`, `from_backlog: 29bir-vir73`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: medium`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 1 resolved non-blocking open question).

1. Yes - enforces spec `45xew-rij49` Section 4.4 (`SR-601`) gate-review attestation semantics in `runner_shared._review_attestation_missing_in_tree`, gating `reconcile_disposition` for both spec and IPD reviews in companion-records mode.
2. Yes - modifies `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree`, which gates companion-mode review disposition before merging review lane artifacts.
3. No - focused 3-item bug-fix plan across 3 task groups and 2 files (`agent_workflows/runner_shared.py`, `tests/test_companion_review_attestation_kind.py`).
4. Yes - `scope_paths` in `.aw/records/meta/91qom-pef14.jsonl` explicitly lists `agent_workflows/runner_shared.py` and `tests/test_companion_review_attestation_kind.py`.
5. Yes - a defect in `_review_attestation_missing_in_tree` could either reject valid companion-mode gate reviews or permit refinement-only reviews to pass gate attestation.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`_review_attestation_missing_in_tree`, `reconcile_disposition`, all four `_review_attestation_missing_in_tree` call sites, `SPEC_REVIEW_REFUSAL_CODE`, `IPD_REVIEW_ATTESTATION_REFUSAL_CODE`), `agent_workflows/artifact_meta.py` (`review_kind_of_file`, `SUPPORTED_TYPES`, `State`), `agent_workflows/review_findings.py` (`_cached_subject_review_files`, `_attestation_review_kinds`, `review_attestation_missing`), `git grep` confirming no other `record_type="review"` or `getattr(..., "review_kind", ...)` call site exists across `agent_workflows/` or `tests/`, spec `45xew-rij49` Section 4.4 (`SR-601`), backlog `.aw/records/backlog/graduated/20261209-revattest-01-29bir-vir73-review-attestation-refinement-kind.backlog.md`, `tests/test_companion_runner_integration.py` (2,895 lines and all five cited helpers `_provision_companion_repos`, `_add_lane_worktree`, `_patched_env`, `_transition_staged_record`, `_write_sample_plan`), `tests/test_review_orch_readiness_companion.py`, and all five existing targeted test files listed in `## Required tests / validation` (plus confirming `tests/test_companion_review_attestation_kind.py` does not yet exist). Found one stale backlog status label (`PR-001`) and one return-shape precision gap (`PR-002`); all other symbols and claims verified accurately.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` completeness (`agent_workflows/runner_shared.py`, `tests/test_companion_review_attestation_kind.py`), `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, zero hardcoded live-artifact counts or frozen collected test counts, reachability of every behavioral scenario (a) through (e) against `review_findings.review_attestation_missing` and `runner_shared.reconcile_disposition`, absence of disguised human preconditions (`IPD-Q502`), and complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence, pasted-output honesty rule, path-scoped `aw commit` without push, and conditional runner/standalone lifecycle finalization). Fixed `reconcile_disposition` tuple unpacking and refusal-reset wording (`PR-002`).

### Step R3

- Checked: fail-closed attestation security boundary in `_review_attestation_missing_in_tree` (eliminates the silent `except Exception: r_kind = "gate"` fail-open bug that allowed uncommitted refinement reviews to bypass gate attestation in companion-records mode, removes unnecessary file reads, and classifies on `rev_p.name` only so ancestor directory names cannot spoof or invert classification). No secrets, privilege bypasses, or egress changes are introduced.

### Step R4

- Checked: correctness and single source of truth (reusing `artifact_meta.review_kind_of_file(rev_p.name)` matches `review_findings._cached_subject_review_files` and `_attestation_review_kinds`, preserves `doc.subject_id` / `doc.subject_type` / `not doc.diagnostics` checks, and returns `missing` when no staged gate review exists); anti-regression and behavioral testing per `GUIDING_PRINCIPLES.md` P16 (zero source-inspection assertions, covers both baseline-present and baseline-absent companion paths, both spec and IPD subjects, refinement+gate coexistence, and ancestor-dir `"refinement"` non-misclassification, bare `python3 -m pytest` invocation); right-sizing (3 focused E-items); Technical Writing Standard Requirement 12 (Mermaid `flowchart TD` matches `_review_attestation_missing_in_tree` verbatim); and `## Spec / documentation sync` (`N/A`, accurately cites spec `45xew-rij49` Section 4.4 / `SR-601`).

### Step S5

- Checked: `OQ-01` is `- Blocking: no`, `- Status: resolved`, `- Owner: plan author`, reversible (`yes`), and backed by verified repository evidence (`agent_workflows/artifact_meta.py::review_kind_of_file`, `agent_workflows/review_findings.py::_cached_subject_review_files` and `_attestation_review_kinds`, and backlog `29bir-vir73`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261209-revattest-01-29bir-vir73-review-attestation-refinement-kind.backlog.md:3`, `.aw/records/plans/pending/20261209-revattest-01-91qom-pef14-classify-staged-companion-review-kind-via-review-kind-of-fil.ipd.md:12` | `## Goal` described backlog item `29bir-vir73` as "open backlog item `29bir-vir73`", whereas `29bir-vir73` is already `status: graduated` under `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "graduated backlog item `29bir-vir73`" (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check R2 / R4 Test Contract Precision | `agent_workflows/runner_shared.py::reconcile_disposition:51604-51610,51676,51700,51854`, `.aw/records/plans/pending/20261209-revattest-01-91qom-pef14-classify-staged-companion-review-kind-via-review-kind-of-fil.ipd.md:27,119,126,129` | `E-02` and `## Proposed changes` items 2.1, 2.3, and 2.4 described `runner_shared.reconcile_disposition` as returning bare `"fail-gate"` / `"reviewed"` without noting its 2-tuple return `(disp, _)` or that re-calling `reconcile_disposition` in scenario (d) requires a fresh `item` dict (or clearing `item["refusal"]`) because `reconcile_disposition` does not clear an earlier `item["refusal"]` on success. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `## Proposed changes` items 2.1, 2.3, and 2.4 to unpack `disp, _ = runner_shared.reconcile_disposition(...)` and use a fresh `item` dict (or `item.pop("refusal", None)`) before asserting `item.get("refusal") is None` in scenario (d) (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (1 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 91qom-pef14 --by-human`)
