---
id: n8akr5
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/n8akr5.jsonl; use `aw show n8akr5`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

migrate test_orchestrator_probe BothHostsActuallyRefuse fixtures to typed orchestrator row grammar

## Problem

`tests/test_orchestrator_probe.py::BothHostsActuallyRefuse` embeds synthetic fixtures `PARENT_ONLY_WORK` and `ORCHESTRATION_ONLY` with pre-orchtyped prose `E-*` rows (`- [ ] E-01 SEQUENCE THE CHILDREN IN ORDER...`). When `0xmk4e` wires `enforce_orchestrator_shape_gate` ahead of the probe gate in `initialize_run_core`, `initialize_run` correctly refuses those fixtures under `IPD-S407` before reaching the probe, causing `BothHostsActuallyRefuse` in `test_orchestrator_probe.py` (which asserts probe-level refusals and probe skip messages) to fail until its fixtures are migrated.

## Remediation

In child 04/05 migration or follow-up, migrate `BothHostsActuallyRefuse`'s embedded fixtures to use typed child-tracking rows (`CONFIRM <id6> REACHED <status>`) with bare indented continuation lines for the uncovered work case.
