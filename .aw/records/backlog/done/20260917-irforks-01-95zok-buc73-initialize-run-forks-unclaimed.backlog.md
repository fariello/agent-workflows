---
id: 95zok-buc73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/95zok-buc73.jsonl; use `aw show 95zok-buc73`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

Two of initialize_run's seven forks are claimed by no rununify child, so the Set cannot reach 100% de-duplication for it

## What is wrong

The maintainer's 2026-09-16 directive for the `rununify` Set is that "at the end of the SET, there
should be one code base shared by the two runners that contains 100% of the otherwise redundant code
that currently is duplicated between the two runners". `initialize_run` (`rununify` Order 09, plan
`86zix-vig62`) cannot reach that with the children the Set currently declares.

Measured at HEAD `87682a3b`, `initialize_run` closes over **SEVEN still-double-defined symbols**, each
of which a shared core would have to receive as an injected parameter. Per-symbol accounting:

| Symbol | Owning sibling | Does that sibling lift it? |
|---|---|---|
| `write_report` | `10mey-yew84` (04) E-04 | **YES**, and it repairs a live `run_viewer` defect on the way |
| `enforce_requested_action` | `10mey-yew84` (04) E-02 | **YES**, named among its five host-string-only symbols |
| `parse_plan_file` | `27map-vos14` (06) | **PARTLY.** That plan unifies the record type and its two readers, so the fork's CAUSE is addressed; whether the function itself becomes one object is that plan's business, not stated here as settled |
| `build_dynamic_manifest` | none | **NO** |
| `expand_selectors` | none (see below) | **NO** |
| `set_plan_approved` | none | **NO** |
| `enforce_dependency_preflight` | none | **NO** |

So **four are claimed by NO plan in the Set**, and a fifth (`expand_selectors`) is a known dependent:
sibling `83seh-wew76`'s own review recorded `discover_plans`/`expand_selectors` as blocked on `27map-vos14`'s
`parse_plan_file`, and `83seh-wew76` was re-scoped at review from 48 symbols to 9 which do NOT include it.

## The actionable half

After `10mey-yew84` lands, the fork count for this function drops from seven to five WITHOUT
`initialize_run` moving at all. The remaining four unclaimed forks are individually liftable acts, each
small enough for its own behavioral pin, and none requires the 409-line function to relocate. That is
the cheapest real progress available for this function and no plan currently claims it.

## Why this is filed rather than folded into a plan

Two reasons. First, plan `86zix-vig62` is a MEASURE-AND-GUARD plan by its 2026-09-16 re-scope and performs
no lift, so it has no authority to claim these symbols. Second, the same shape has now been measured
for THREE of the four split children (`27non-yej59` found nine of eleven forks unclaimed, `14cuf-wip63` the same,
this plan four to five of seven), which suggests the Set's child decomposition systematically
under-covers the closures rather than missing one symbol in one place. Backlog `81hog-wuc51` records the
`run_queue` half; this is the `initialize_run` half.

## Where

`agent_workflows/oc_runipd.py:3397` and `agent_workflows/agy_runipd.py:2126` (the two definitions);
the closure classification and the per-symbol table are in
`.aw/records/walkthroughs/20260917-irclosure-01-70fab-viy67-initialize-run-the-line-count-that-hides-the-divergence.walkthrough.md`
and asserted mechanically in `tests/test_rununify_initialize_run.py`.
