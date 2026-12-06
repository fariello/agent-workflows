---
id: 92gus-mam51
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/92gus-mam51.jsonl; use `aw show 92gus-mam51`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-18 at HEAD `d188eaad`, in the maintainer's primary (non-lane) checkout:

    rows naming a worktree: 19, nonexistent: 19

Every one of the 19 stranded-lane rows prints `worktree .aw/worktrees/<id>`, and NOT ONE of those
directories exists on disk. Checked individually for all 12 distinct lanes (`79boq-raf31`, `86juy-git27`,
`55fey-kov10`, `46gir-foh77`, `37god-baq45`, `58vog-kom81`, `34mub-hud84`, `43qeb-fip42`, `83soz-xef26`, `47sav-zer94`, `49tov-xit60`, `56hip-xaj94`):
all absent. `.aw/worktrees/` at the time held only `85zop-yaj88`, `41yob-jav30`, `perf-opt` and a review-sweep
lane, none of which appear in the report.

## Summary

Every stranded-lane row prints a .aw/worktrees path that does not exist: lane_worktree_display reconstructs the string and never existence-checks it

## Root cause

`runner_shared.lane_worktree_display` (`runner_shared.py:1324-1353`) takes the worktree path RECORDED
in the run's `state.json`. The recorded value is an absolute path under the operator's home directory,
so `relative_to(root)` raises, and the except branch RECONSTRUCTS a plausible-looking repo-relative
string from the path's last two components (`runner_shared.py:1345-1350`):

```python
except (ValueError, OSError, RuntimeError):
    name = Path(str(worktree)).name
    parent = Path(str(worktree)).parent.name
    if parent == "worktrees" and name:
        # The canonical lane shape, reconstructed WITHOUT the absolute prefix.
        return ".aw/worktrees/{0}".format(name)
```

Nothing existence-checks the result. The reconstruction is doing its ACTUAL job correctly, which is
satisfying spec F8a (never print an absolute path, prefer omission over leaking) rather than reporting
liveness; the bug is that a path derived purely from a historical string is then presented as if it
were a current fact.

## Expected

A worktree that does not exist is OMITTED from the row rather than asserted. An existing one still
renders repository-relative, exactly as now.

## Fix sketch

1. Existence-check the resolved path before returning it; return None when absent.
2. Preserve F8a in the same fail-safe direction as today: never return an absolute path, and omit
   rather than leak. Omitting an absent worktree strictly reduces what is printed, so it cannot
   introduce a leak.
3. Consider stating in the row that no worktree remains, since "no worktree" is itself useful (it means
   only the branch holds the work, so recovery is a merge and not a tree inspection). Optional; the
   minimum fix is omission.
4. Regression test: a record whose worktree is absent renders no worktree segment; a record whose
   worktree exists renders the repo-relative path; neither ever renders an absolute path.

## Why this matters

The worktree path is the operator's handle for inspecting a lane, so a row asserting a directory that
is not there sends the reader to a dead end and implies a recoverable tree that no longer exists. It
also contradicts the report's own remediation, which tells the reader to go look at the lane.

## Deliberately NOT proposed

Do NOT fix this by deriving the verdict from a filesystem walk of `.aw/worktrees/`. Spec F3a forbids it
("THE VERDICT COMES FROM THE RUN RECORD, NEVER FROM A FILESYSTEM WALK ... A verdict derived from a live
filesystem audit reports a RECOVERED run clean and so rewrites history") and `SCAN_ROOTS` must not be
extended. This item changes only whether ONE already-derived display field is rendered, not where the
stranded verdict comes from.

## Not a duplicate of

`38qes-xay26` (lane teardown never reclaims a merged lane) is about worktrees that DO exist and should be
removed; this is about worktrees that do NOT exist and are printed anyway. Opposite direction, and
this one is read-only.
