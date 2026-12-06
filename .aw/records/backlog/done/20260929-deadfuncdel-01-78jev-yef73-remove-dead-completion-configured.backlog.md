---
id: 78jev-yef73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/78jev-yef73.jsonl; use `aw show 78jev-yef73`; agents read .aw/AGENT_QUICKSTART.md -->
FOUND while authoring plan 71bif-dov31 (Set 74qoc-wik17), whose F-08 measured it and whose Deferred section declines to delete it in scope.

MEASURED: `grep -rn "_completion_configured" --include="*.py" .` returns exactly three hits and NONE is a call: the definition in `agent_workflows/cli.py`, a docstring reference inside its successor `cli._completion_state`, and a docstring line in `tests/test_completion.py`. Plan 13pug-yov93 superseded it by widening the PRESENCE question into the three-state `absent`/`current`/`stale` classification, so `_completion_state` is the live predicate and this one is unreachable.

WHY IT WAS NOT DONE IN 71bif-dov31: deleting a function is a different concern from adding a reporting surface, and AGENTS.md forbids broadening scope opportunistically. That plan's E-06 corrects the actively MISLEADING part (the test docstring still describing `_completion_configured` as the composing predicate) and deliberately leaves the code alone.

SCOPE OF THE FIX: delete `cli._completion_configured`, drop the now-pointless back-reference from `cli._completion_state`'s docstring, and confirm the suite still passes. Low value, near-zero risk, and it should follow 71bif-dov31 rather than race it, since both touch the same neighborhood of `cli.py`.

## Summary

Remove the dead cli._completion_configured, which has had zero production callers since 13pug-yov93 replaced it with _completion_state
