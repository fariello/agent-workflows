---
id: 73mug-nav31
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/73mug-nav31.jsonl; use `aw show 73mug-nav31`; agents read .aw/AGENT_QUICKSTART.md -->
OBSERVED 2026-09-17 while executing rununify 05 (74gon-boh52); PRE-EXISTING and unrelated to that plan.

`aw backlog check` exits 1 with:

    20260901-hookretry-01-25tad-mum73-hook-rewrite-forces-commit-round-trip.backlog.md: backlog.id-duplicate: id 25tad-mum73 also in 20260901-hookretry-01-25tad-mum73-hook-rewrite-forces-commit-round-trip.backlog.md

The same filename is tracked in TWO status directories:

    .aw/records/backlog/done/20260901-hookretry-01-25tad-mum73-hook-rewrite-forces-commit-round-trip.backlog.md
    .aw/records/backlog/graduated/20260901-hookretry-01-25tad-mum73-hook-rewrite-forces-commit-round-trip.backlog.md

Both are tracked (not working-tree litter), so this is committed state and it makes the backlog contract check fail closed for every agent that runs it, on every branch. It most likely arose from a `graduated` -> `done` transition that copied rather than moved, or from a merge that resurrected the source path.

NOTE THE DIAGNOSTIC IS ALSO CONFUSING: the message names the same basename twice, so it reads as though a file duplicates itself. Reporting the two DIRECTORIES would make the fix obvious without a filesystem search.

FIX: decide which status is authoritative (the item's own `- Status:` line and history should say) and `git rm` the other copy. Not done here because the item belongs to the `hookretry` Set and is outside 74gon-boh52's declared Scope-Paths.

## Summary

Backlog item 25tad-mum73 exists in BOTH done/ and graduated/, so aw backlog check fails closed
