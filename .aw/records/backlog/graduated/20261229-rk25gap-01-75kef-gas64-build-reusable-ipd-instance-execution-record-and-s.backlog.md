---
id: 75kef-gas64
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/75kef-gas64.jsonl; use `aw show 75kef-gas64`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Specification 76hik-sih74 Section 4.7 defines three finding codes for executing reusable Implementation Plan Documents (IPDs) under .aw/records/plans/reusable/: IPD-REUSE-SOURCE-STABLE (standing source remains in reusable/ with status reusable and unchanged bytes), IPD-REUSE-INSTANCE (separate frozen instance record keyed by run ID with frozen plan digest, passing V results, evidence bindings, scope delta, and commits), and IPD-REUSE-NO-TERMINAL-MOVE (no move to executed/ and no executed status transition). None of this reusable-IPD instance machinery ships today, and zero reusable plans exist under .aw/records/plans/reusable/. This post-2.0.0 feature item owns building the reusable-IPD instance execution record, source-stability verification, and terminal-move guard, and binding all three codes in agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES.
