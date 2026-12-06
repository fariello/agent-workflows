---
id: 83ses-xes29
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/83ses-xes29.jsonl; use `aw show 83ses-xes29`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Spec 45xew-rij49 sections 4.4 and 4.5a specify that artifact_meta.read_at joins rev_log_states with rev_mirrors so the returned State contains both the replayed log state and the mirrored status from the .md file at that revision, failing closed on mirror validation errors. Currently the v2 meta/<id6>.jsonl branch in agent_workflows/artifact_meta.py::read_at replays and caches rev_log_states without validating or joining the .md mirror blob at rev in rev_mirrors. Discovered during execution of metastore IPD 43joc-dup13.

## Summary

Join rev_mirrors with rev_log_states in artifact_meta.read_at for v2 log-backed records (spec 45xew-rij49 4.4 / 4.5a)
