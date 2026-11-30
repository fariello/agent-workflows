- Id: dvuelk
- Status: done
- Set: dvuelk
- Work-Kind: bug
- Priority: high
- Summary: Rebase metastore docs and code cutover patches onto commit 05e11968a
- Short-Description: Rebase metastore docs and code cutover patches onto commit 05e11968a

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 done (aw set): Rebased both metastore cutover patches onto 05e11968a and reconciled switched-tree review tests in commit 75e31aee2
- 2026-11-29 created (aw backlog): Rebase metastore docs and code cutover patches onto commit 05e11968a

Observed during unmarked test Batch U05 (plan 5chdxb) on HEAD 8ebfea50f55c016bc1d9e3f3689e2422a594035d. Commit 05e11968a9dc14061d035904102df7e1952c6772 (fix(runner): fail closed on incomplete first-time IPD reviews and clarify AGENTS.md review carve-out) landed on main concurrently with Batch U04 (qh6a6q) and broke both cutover patches against HEAD: (1) .aw/system/cutover/metastore-docs.cutover.patch fails git apply --index on .aw/system/managed-sections.json (AGENTS.md#aw:pointer sha256 changed), AGENTS.md (Agent execution contract review carve-out), and agent_workflows/engine.py::agents_pointer_prose; (2) .aw/system/cutover/metastore-code.cutover.patch fails git apply on tests/test_rereview_reviewed_plan.py::TestRereviewExecutionTurn because 05e11968a added review_findings.write_review calls at overlapping context lines; (3) 05e11968a also added core-marked tests/test_first_review_reconcile_gate.py using RecordBuilder text_only=True fixtures and added legacy-text readers (_review_attestation_missing_in_tree and _read_text_with_loose in agent_workflows/runner_shared.py::reconcile_disposition) that must be verified and reconciled on the switched tree. On HEAD, both guard test modules fail (tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_applies_cleanly_to_head and tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::{test_code_patch_applies_after_docs_patch,test_check_refuses_a_patch_that_no_longer_applies}). Rebase both cutover patches onto HEAD so all guard tests and the bare core suite pass before continuing unmarked batches U05 through U10.
