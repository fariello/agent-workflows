---
id: 93cak-vah64
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/93cak-vah64.jsonl; use `aw show 93cak-vah64`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

When an operator retires a rejected plan by hand (`aw ipd set superseded` or `aw ipd set not-executed`) instead of through the automatic split, two obligations can disappear without any check reporting them. Both were measured on 2026-12-13 in throwaway repositories built with `tests/record_builder.py` while authoring plan `50zuw-hom86`:

1. A plan that carries `blocks_release` but no `from_backlog` leaves the release-blocker list as soon as it is superseded. `attention.release_blockers` skips the `parked` class on purpose, because a superseded plan cannot gate a release. No replacement inherits the gate, and `aw check all` reports CONFORMS.
2. A pending plan whose `item_dependencies` contains `executed:<retired id6>` can never run. `runner_shared.dependency_status` returns `(False, ['executed:<id6>'])` because the prerequisite will never reach `executed`. No `aw check` rule reports the dangling edge before a run tries the plan.

When the retired plan also carries `from_backlog`, the existing close gate (`check_engine.evaluate_blocking_close`) already refuses to close the backlog item. That case is not part of this item.

Only the automatic split (`review_split.apply_split_graph_and_retire`) moves `from_backlog`, `from_spec`, and `blocks_release` to the replacement and rewrites dependent edges. A manual replacement has no equivalent tool. The artifact field `supersedes` exists in `artifact_meta.REGISTRY`, but no setter flag writes it and no check reads it.

## Outcome

Make a hand retirement as safe as the automatic split for these two obligations. Options include an advisory or error `aw check` rule for a retired plan whose release gate has no live successor, and for a live plan whose `executed:` edge targets a retired plan. Another option is a setter or transfer verb that records `supersedes` and moves the links in one step. Choose the shape in a spec or plan. Coordinate with Set `splitcov` (backlog `27nik-res48`) and plan `54rus-hug83`, which change the automatic split and the shared lifecycle performer.

## Acceptance

- A behavioral test shows that superseding a plan that carries only `blocks_release` produces a finding (or a refusal) naming the plan and the dropped gate, unless a live successor carries the gate.
- A behavioral test shows that a live plan with an `executed:` edge to a superseded or not-executed plan produces a finding before any run.
- `docs/` or the recovery procedure written by plan `50zuw-hom86` is updated to move these items from proposed to implemented behavior.
