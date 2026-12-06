---
id: 36zaf-bub46
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/36zaf-bub46.jsonl; use `aw show 36zaf-bub46`; agents read .aw/AGENT_QUICKSTART.md -->
Raised as OQ-01 in plan 41gay-kuv83. The runner pre-flight question sweep (aw oc run / aw agy run) writes the answer via runner_shared.record_oq_answer, which substitutes the whole '- Resolution or deferral rationale:' line (rationale_pattern.sub(..., count=1)), so any author text already there is lost. This is the same overwrite 41gay-kuv83 forbids for agents (its D-7). Fix: append 'RESOLVED <date> by <who> via <channel>: <answer>' to existing text; add a test proving pre-existing rationale text survives the write. The existing test_a40_durable_artifact_write_back fixture writes no prior rationale, so its assertion should still hold unchanged (checked 2026-10-23).

## Summary

runner_shared.record_oq_answer replaces an OQ's existing rationale text instead of appending the pre-flight answer
