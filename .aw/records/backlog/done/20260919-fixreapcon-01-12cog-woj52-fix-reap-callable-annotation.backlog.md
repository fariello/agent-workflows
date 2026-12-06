---
id: 12cog-woj52
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/12cog-woj52.jsonl; use `aw show 12cog-woj52`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

bound_expiry_reaper's reap annotation Callable[[Any, Path], Any] contradicts its keyword call reaper(process, run_dir=run_dir), so a type checker errors on lane_containment.py:1208
