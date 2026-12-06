---
id: 63did-nij88
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/63did-nij88.jsonl; use `aw show 63did-nij88`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Observed during IPD 99yem-pej42 unmarked triage in .aw/state/99yem-pej42/scratch (post-96rag-wec18 HEAD d5b5a0514 plus both cutover patches, tests/test_plan_transition_gate.py):
1. Running `aw ipd set approved <id6> --priority high --yes --no-commit` on an already-approved log-format plan without an approval field raises `ValueError: set of approval outside transition to approved append` in `agent_workflows/artifact_meta.py::replay` because `agent_workflows/status_set.py::_prepare_status_change` appends a set event for `approval` even when `is_same_status` is True and no transition event is emitted.
2. Running `aw ipd set draft <id6> --message ... --yes --no-commit` on a `to-review` log-format plan raises `ValueError: refuse unset of 'readiness' outside backward transition append` in `agent_workflows/artifact_meta.py::replay` because `status_set.py` appends `unset readiness` on `_is_backward_plan` while `artifact_meta.py::replay` computes `backward_to_draft_or_review` only for `from in ("reviewed", "approved", "executed")`, omitting `"to-review"`.

Fix: In `.aw/system/cutover/metastore-code.cutover.patch`, guard `approval` set in `agent_workflows/status_set.py::_prepare_status_change` to transitions entering `approved` (not same-status updates), and either omit `unset readiness` on `to-review -> draft` when `readiness` is absent or include `"to-review"` in `backward_to_draft_or_review` in `agent_workflows/artifact_meta.py::replay`.

## Summary

Fix status_set approval set on same-status approved updates and readiness unset on to-review to draft transitions in cutover patch
