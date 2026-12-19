---
id: 89sav-fox84
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/89sav-fox84.jsonl; use `aw show 89sav-fox84`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

In `agent_workflows/runner_shared.py::restart_on_new_code_if_needed`, the function handles `decision in ("none", "unavailable")` and `decision == "limit-reached"`, and then falls through unconditionally to the `# decision == "restart"` branch without checking `if decision != "restart":`.

If `agent_workflows/runner_shared.py::restart_decision` returns any unexpected value (for example `None` or `False`, observed during a `tools/mutation_probe.py --op return-none` run against `tests/test_runfresh_end_to_end.py` while executing IPD `88sug-qox37`), the driver enters an unbounded `os.execv` restart loop even when `AW_NO_DRIVER_RESTART=1` is set or the consecutive restart limit is exceeded.

## Expected behavior

`agent_workflows/runner_shared.py::restart_on_new_code_if_needed` must check `if decision != "restart":` explicitly and fail closed (raise a `ValueError` or refuse the restart without calling `replace`) instead of assuming that every unrecognized decision means `"restart"`.

## Acceptance criteria

- Passing an unrecognized return value from `restart_decision` into `restart_on_new_code_if_needed` does not invoke `replace` (`os.execv`) and fails closed deterministically.
- A behavioral unit test verifies that an unexpected decision value never triggers a restart.
