---
id: 89ciw-nuq72
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/89ciw-nuq72.jsonl; use `aw show 89ciw-nuq72`; agents read .aw/AGENT_QUICKSTART.md -->
Found while executing 79zeq-zeq68 (Set 27heh-mit31): agent_workflows/backlog.py cmd_new slices core.kebab(...)[:50] without .strip('-') (unlike prompts.py:509 and artifact_naming.build_clustered_name) and hand-formats the filename, so any summary whose kebab form has a hyphen at index 49 writes a filename ending in -.backlog.md that immediately fails aw check backlog with check.name-nonconformant. Also check specs.py:1084, ipd_authoring.py:579, and set_records.py:349 for the same unstripped slice.

## Summary

Strip trailing hyphens after 50-char slug slice in backlog.cmd_new so aw backlog new never writes a check.name-nonconformant filename
