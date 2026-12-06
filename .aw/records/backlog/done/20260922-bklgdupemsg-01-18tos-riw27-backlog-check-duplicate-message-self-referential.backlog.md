---
id: 18tos-riw27
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/18tos-riw27.jsonl; use `aw show 18tos-riw27`; agents read .aw/AGENT_QUICKSTART.md -->
`aw backlog check` reports 20 violations at HEAD 64eb8406 and EVERY message is self-referential, e.g.

    20260830-gatejrnl-01-68yig-zar56-executed-transition-pre-commit-gate-false-positive.backlog.md: backlog.id-duplicate: id 68yig-zar56 also in 20260830-gatejrnl-01-68yig-zar56-executed-transition-pre-commit-gate-false-positive.backlog.md

The location and the claimed duplicate are the SAME string, so the message cannot lead an operator to the other copy and reads like a bug in the checker rather than a finding about the data.

CAUSE, at `agent_workflows/backlog.py:906-922` in `run_check`: both the `Drift` location and the remembered `seen_ids[pid]` are `f.name`, a BASENAME. All 20 duplicates are the same basename living in two different status directories (measured: every one is a `done`/`graduated` pair), so the two paths differ ONLY in the directory component that `f.name` discards.

FIX: remember and report the repo-relative path (`f.relative_to(repo_root)`) rather than `f.name`, so the message names the two distinct files.

SCOPE NOTE, so this is not mistaken for a duplicate of existing items. The underlying DUPLICATION is already filed as `71geh-zaf30` (which says eight items; it is now 20, worth updating there) and `73mug-nav31` (the `25tad-mum73` instance). This item is ONLY about the checker's message being unable to name the second location, which is a separate defect in the reporting and survives fixing the data.

USER-PERCEPTIBLE IMPACT, per the bug/chore test: an operator reading `aw backlog check` cannot act on any of the 20 findings without independently searching the tree, and is likely to conclude the checker is broken. That is a wrong-output defect, not merely an inefficiency.

## Summary

aw backlog check's id-duplicate message names the file as its own duplicate, so it cannot locate the other copy
