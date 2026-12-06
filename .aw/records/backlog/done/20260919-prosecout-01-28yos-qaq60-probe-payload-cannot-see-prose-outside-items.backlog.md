---
id: 28yos-qaq60
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/28yos-qaq60.jsonl; use `aw show 28yos-qaq60`; agents read .aw/AGENT_QUICKSTART.md -->
The coverage gate landed by orchprobe-03 (53heq-pic48) sends the orchestrator's checklist item action text plus its child table's row cells, and NOTHING else, because its E-03 requires the payload be EXACTLY the inputs probe_cache_digest keys on. That identity is load-bearing: a payload the key does not cover means editing that thing serves a STALE verdict under apparent authority, which is the one way the cache can be actively wrong rather than merely useless.

THE RESIDUAL GAP, stated plainly rather than hidden. The plan's stated reason for using a MODEL rather than a pattern match is that the dangerous case is PROSE. Prose inside an ITEM'S action text IS sent (and that is the shape the live corpus actually contains, measured at execution: 25fuk-xir76 E-01/E-02/E-03, 13sik-geg15 E-02/E-03/E-04, 78cor-rem47 E-01 and 64nen-kop13 E-01 all state their parent-only work inside item action text). Prose in a section OUTSIDE the checklist - a Goal or Concern paragraph saying 'before any child runs, someone must migrate the database' - is NOT sent, so the probe cannot see it.

WHY IT WAS NOT WIDENED IN THAT PLAN. Widening the payload without widening the digest breaks the identity above; widening BOTH changes a shipped cache's key shape, which is 69qiw-huk95's artifact and outside 53heq-pic48's Scope-Paths. The narrow-but-honest behavior was chosen over a wider-but-stale-serving one. The limit is PINNED by tests/test_orchestrator_probe.py::TheExcerptHasAKnownLIMIT, which fails loudly if someone widens the payload alone, and that test names the required simultaneous change.

WHAT CLOSING THIS LOOKS LIKE: extend probe_cache_payload (and therefore probe_cache_digest) to include the prose sections a coverage question can turn on, keeping the payload and key identical by construction, and re-prove the five 91dud-zak19 no-op invariants in tests/test_orchestrator_probe_cache.py (a checkbox tick, a filled Observed evidence, an appended history line, and a prose edit OUTSIDE the newly-included sections must all still leave the digest unchanged). Note the tension to resolve: including prose sections deliberately re-introduces prose sensitivity that frozen_region_digest excludes on purpose, so the widening must be scoped to the sections that can carry the hazard rather than to the whole file, and the choice must be recorded.

## Summary

the orchestrator coverage probe cannot see hazard prose stated OUTSIDE a checklist item, because payload and cache key must stay identical
