---
id: 81xaj-det22
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/81xaj-det22.jsonl; use `aw show 81xaj-det22`; agents read .aw/AGENT_QUICKSTART.md -->
The ipdrunner IPD driver writes per-run durable state under .aw/records/runs/<run-id>/ (queue state.json, session JSONL logs, prompts, outcomes, driver.lock). This is box-local, ephemeral working material and must never be committed. It was manually added to .aw/.gitignore in this repo, but a fresh install must guarantee the same. Requirement: 'aw install' (the per-repo installer/bootstrap that lays down the framework-owned .aw/ tree, including .aw/.gitignore) MUST ensure 'records/runs/' is present in .aw/.gitignore, idempotently (add it if missing, do not duplicate if already there), alongside the existing ignored lanes (records/*/untracked/, setup-repo-needed.md, records/history.jsonl). Consider covering it the same way those other ignore entries are guaranteed by install, and add/extend an install test asserting a fresh install produces a .aw/.gitignore that ignores records/runs/. Origin: ipdrunner run dirs were showing up as untracked noise; user asked that the ignore be part of aw install so no repo has to add it by hand.

## Summary

aw install must ensure .aw/records/runs/ is gitignored (ipdrunner durable run state must never be committed)
