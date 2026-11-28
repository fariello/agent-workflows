- Id: mquirg
- Status: done
- Graduated-To: 3ekfua
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Fix status_set approval set on same-status approved updates and readiness unset on to-review to draft transitions in cutover patch
- Short-Description: Fix status_set approval set on same-status approved updates and readiness unset on to-review to draft transitions in cutover patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-28 done (aw backlog): closed by aw agy run: IPD 3ekfua executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md); evidence .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- 2026-11-28 graduated (aw set): Graduated to Order 329 (3ekfua) by goesob E-05 (research 6wh98r)
- 2026-11-28 created (aw backlog): Fix status_set approval set on same-status approved updates and readiness unset on to-review to draft transitions in cutover patch

Observed during IPD goesob unmarked triage in .aw/state/goesob/scratch (post-rvwuqc HEAD d5b5a0514 plus both cutover patches, tests/test_plan_transition_gate.py):
1. Running `aw ipd set approved <id6> --priority high --yes --no-commit` on an already-approved log-format plan without an approval field raises `ValueError: set of approval outside transition to approved append` in `agent_workflows/artifact_meta.py::replay` because `agent_workflows/status_set.py::_prepare_status_change` appends a set event for `approval` even when `is_same_status` is True and no transition event is emitted.
2. Running `aw ipd set draft <id6> --message ... --yes --no-commit` on a `to-review` log-format plan raises `ValueError: refuse unset of 'readiness' outside backward transition append` in `agent_workflows/artifact_meta.py::replay` because `status_set.py` appends `unset readiness` on `_is_backward_plan` while `artifact_meta.py::replay` computes `backward_to_draft_or_review` only for `from in ("reviewed", "approved", "executed")`, omitting `"to-review"`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, guard `approval` set in `agent_workflows/status_set.py::_prepare_status_change` to transitions entering `approved` (not same-status updates), and either omit `unset readiness` on `to-review -> draft` when `readiness` is absent or include `"to-review"` in `backward_to_draft_or_review` in `agent_workflows/artifact_meta.py::replay`.
