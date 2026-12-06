---
id: 53gap-von56
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/53gap-von56.jsonl; use `aw show 53gap-von56`; agents read .aw/AGENT_QUICKSTART.md -->
Carrier for a deliberately deferred obligation in plan 26fit-coj80 (migleftover Order 01).

WHAT IS DEFERRED
26fit-coj80 made a cleanup disposition REACHABLE from an install-driven migration (`aw install
--to-aw --leftovers {keep,remove,defer}`) but deliberately kept `defer` as the non-interactive
default, so nothing became destructive without an explicit choice. Flipping the default to
`remove` is a destructive-by-default change to a migration and is the maintainer's call.

WHY IT IS NOW A CHEAP DECISION
The plan's E-05 test (`tests/test_layout_migration.py::InstallMigrationResidueSweepTests`)
already pins the whole `remove` outcome, including that `.agents/skills` SURVIVES, so the flip
is a one-line change with regression cover already in place.

SEQUENCING
The maintainer's OQ-01 ruling was that a policy question like this should ASK, with the prompt
DEFAULTING TO THE ENCOURAGED ACTION, and that the answer must be SAVEABLE so users are not
nagged on every install. That persistence mechanism is backlog `55yut-sop52`. So the natural order is
`55yut-sop52` first (prompt + remember), and this item is then either satisfied by that prompt's
default or becomes the narrower question of what the NON-INTERACTIVE default should be.

## Summary

Decide whether aw install --to-aw should default --leftovers to remove now that the cleanup path is reachable and tested
