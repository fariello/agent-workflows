---
id: 69qij-jeg18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69qij-jeg18.jsonl; use `aw show 69qij-jeg18`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

### Problem

The host runner driver modules `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` still carry the legacy `runipd` suffix even though both drivers now handle backlog planning, spec review, plan review, ad-hoc prompts, and Set orchestration beyond IPDs. As additional host runners are added (including `kiro`, `codex`, `claude`, `hermes`, `cursor`, and `aw`), placing every driver at the top level of `agent_workflows/` crowds the flat package root.

### Desired Layout

Create the `agent_workflows/runners/` subpackage with one driver module per canonical runner ID (matching `runner_profiles.RUNNER_REGISTRY`, `run_dispatch.RUNNER_ADAPTERS`, and `aw <host> run`):

- `agent_workflows/runners/__init__.py`
- `agent_workflows/runners/oc.py` (migrated from `agent_workflows/oc_runipd.py`)
- `agent_workflows/runners/agy.py` (migrated from `agent_workflows/agy_runipd.py`)
- Future host drivers land directly at `agent_workflows/runners/{kiro,codex,claude,hermes,cursor,aw}.py`.

### Requirements

1. Move `oc_runipd.py` to `agent_workflows/runners/oc.py` and `agy_runipd.py` to `agent_workflows/runners/agy.py`, updating all internal imports across `agent_workflows/` and `tests/`.
2. Decide during planning whether thin compatibility re-export shims remain at `oc_runipd.py` and `agy_runipd.py` for one deprecation window or are removed immediately.
3. Clarify or fold `agent_workflows/agy_run.py` so it does not read as a duplicate of `agent_workflows/runners/agy.py`.
4. Verify `pyproject.toml` package discovery includes `agent_workflows.runners` and that the built wheel imports `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
5. Keep shared runner modules (`runner_shared.py`, `runner_profiles.py`, `runner_stop.py`, `runner_shutdown.py`, `runners_monitor.py`) either in place or migrated in a clear follow-up step so the driver move stays well-scoped.
6. Coordinate sequencing with the pending `kirorunner` plan Set (`12vif-had28`..`36gad-muc32`) so Kiro lands directly at `agent_workflows/runners/kiro.py` rather than being renamed after landing.
