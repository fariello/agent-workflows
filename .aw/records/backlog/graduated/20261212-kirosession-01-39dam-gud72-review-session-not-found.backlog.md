---
id: 39dam-gud72
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/39dam-gud72.jsonl; use `aw show 39dam-gud72`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

# Investigate Kiro review session not found

In a 2026-12-12 comparison run at baseline `6489dfbc91daf706b7b7ddcc898481adcd4846e0`, Kiro CLI 3.10.2 with model `glm-5` completed the first of seven plan reviews. Four later attempts failed during Kiro initialization with a session-not-found error; two dependent reviews were skipped. The run used an isolated clone, and later attempts reused the first session in the same review worktree. The cause is unknown. The original run and logs are retained locally, not tracked; ask the operator for them if available.

## Investigation

Reproduce the failure with a controlled multi-review queue without disturbing the preserved comparison clone. Investigate session creation and resumption, worktree ownership, and `KIRO_HOME` isolation in `agent_workflows/runners/kiro.py` and the shared review-sweep driver. Determine whether the cause is in the driver, Kiro, or their interaction. Record the evidence and any limitations if live reproduction is unavailable. Correct behavior within this repository when the cause is actionable here; otherwise document the external cause and a safe recovery path.

## Acceptance

- A behavioral regression test covers a successful first review followed by session continuation, and an unavailable session without silently losing subsequent independent reviews or weakening isolation.
- A controlled multi-review run is verified when the required Kiro environment is available; otherwise the record explains why it could not be run.
- The investigation determines and tests the intended recovery behavior. It does not assume that a fresh session preserves prior review context.
