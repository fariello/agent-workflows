- Id: lehth3
- Status: open
- Set: lehth3
- Work-Kind: bug
- Priority: high
- Summary: Load metadata state in runner_shared.enforce_orchestrator_shape_gate before orchestrator_row_conformance
- Short-Description: Load metadata state in runner_shared.enforce_orchestrator_shape_gate before orchestrator_row_conformance
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-30 created (aw backlog): Load metadata state in runner_shared.enforce_orchestrator_shape_gate before orchestrator_row_conformance

Observed during unmarked test Batch U06 (`73tx2x`) inside `.aw/system/cutover/metastore-code.cutover.patch`. `agent_workflows/runner_shared.py::enforce_orchestrator_shape_gate` resolves queued orchestrators via `queued_orchestrator_targets(state, repo=Path(repo))` and then calls `ipd_lint.orchestrator_row_conformance(target.text)` without loading metadata state or passing `doc=`. Inside `agent_workflows/ipd_lint.py::orchestrator_row_conformance`, when `doc` is `None`, the function parses `target.text` alone (`doc = parse(text)`) and immediately checks `doc.meta_fields.get("Kind") != S.KIND_ORCHESTRATOR`, returning `OrchestratorRowResult(applies=False, conforming=True, rows=(), table_reason="", declared_orders=())`. Under metadata schema 2 (log format, spec `4sd62s`), `- Kind: orchestrator` is no longer written into the markdown file (the file's YAML mirror contains only `id` and `status`, while `plan_role: "orchestrator"` lives in `.aw/records/meta/<id6>.jsonl`). As a result, `enforce_orchestrator_shape_gate` treats every schema-2 orchestrator as non-applicable and silently bypasses the `IPD-S407` checklist shape gate.

Both sibling production callers already pass a state-backed parsed document: `agent_workflows/ipd_lifecycle.py` calls `_lint.orchestrator_row_conformance(plan_text, doc=_lint.parse(plan_text, state=plan_state, path=plan_path))`, and `agent_workflows/orchestrator_readiness.py` calls `_ipd_lint.orchestrator_row_conformance(text, doc=doc)`.

Minimal schema-2 reproduction: creating a single approved schema-2 orchestrator with `RecordBuilder(repo).plan(id6="bad001", set="fixbad", order=0, plan_role="orchestrator", status="approved", ...)` containing an untyped prose deliverable (`- [ ] E-01 Untyped prose deliverable`) and calling `runner_shared.enforce_orchestrator_shape_gate(state, repo=repo)` returns `OrchestratorRowResult(applies=False, conforming=True, ...)` instead of raising `DriverError` with `IPD-S407`.

Proposed fix in `agent_workflows/runner_shared.py::enforce_orchestrator_shape_gate`: load `st, _raw = _read_state_for_path(Path(repo), target.path, record_type="ipd", id6=target.id6)` for each `target`, parse `doc = _lint.parse(target.text, state=st, path=target.path)`, and call `_lint.orchestrator_row_conformance(target.text, doc=doc)`.

Blocks two Batch U06 (`73tx2x`) test nodes: `tests/test_orchestrator_shape_gate.py::TheGateReportsEveryFindingAcrossEveryQueuedOrchestrator::test_queue_with_three_non_conforming_orchestrators_reports_all_findings_in_one_exit` and `tests/test_orchestrator_shape_composed.py::TestDistinguishableRefusalsAndMixedQueueOrdering::test_mixed_queue_shape_refusal_short_circuits_with_zero_probe_calls`.
