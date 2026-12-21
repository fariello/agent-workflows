---
id: 18wan-tow45
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/18wan-tow45.jsonl; use `aw show 18wan-tow45`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Measured at commit 3f19e967f during plan 70xoh-mug42 E-01, live aw check exited 1 with one error-severity finding:

  Issue: check.scope-path-target-stale [ERROR]
  - .aw/records/plans/pending
    1. 20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md [ERROR]
    Fix: target exists at .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md; retire the plan (aw ipd set superseded|not-executed ...) or correct its Scope-Paths to .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md and re-review

Cause: commit 768502bed transitioned specification 72zaw-gop28 from approved to implemented, moving its file from .aw/records/specs/approved/ to .aw/records/specs/implemented/, while pending plan 68jot-noy13 (status reviewed) still declares the old approved/ path in scope_paths.

Expected outcome: either update 68jot-noy13 scope_paths to .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md and re-review 68jot-noy13, or retire 68jot-noy13 as superseded or not-executed so aw check no longer reports check.scope-path-target-stale on 68jot-noy13.
