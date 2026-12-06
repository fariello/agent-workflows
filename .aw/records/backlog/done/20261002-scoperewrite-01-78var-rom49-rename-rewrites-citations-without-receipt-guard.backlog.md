---
id: 78var-rom49
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/78var-rom49.jsonl; use `aw show 78var-rom49`; agents read .aw/AGENT_QUICKSTART.md -->
RAISED while authoring plan `10wac-hap97` (Set `scoperewrite`, graduating backlog `92jiq-kew30`) as that plan's F-06. It is filed separately rather than bundled because it changes a SECOND verb's contract and deserves its own review; plan `10wac-hap97` names this item as the durable carrier of its deferred row.

THE MECHANISM, MEASURED. `artifact_refs.plan_reference_rewrites` plus `apply_reference_rewrites` rewrite every citation of a renamed artifact across `artifact_core.REFERENCE_SCAN_ROOTS`, which includes `.aw/records/plans`. A citing plan's `- Scope-Paths:` entry is therefore rewritten. But a plan mid-execution has a begin receipt that FREEZES its `Scope-Paths`, and a rewritten entry invalidates it: driven on real pending plan `51qun-vot58`, simulating one frozen entry changing, `ipd_lifecycle.receipt_is_current` went `True -> False`, and `frozen_region_comparison` returned `removed=(<old entry>,)`, `added=(<new entry>,)`, `non_scope_identical=True`, `eligible=True`, `widening_is_acceptable=False`. The last value is the decisive one: rcptwiden `89tiv-pec73`'s additive-widening accept requires `not removed` (see `widening_is_acceptable`), and a RENAME is a removal plus an addition, so the accept does NOT apply and `finalize_precheck` refuses as STALE.

NO GUARD EXISTS TODAY. Measured: `grep -c 'receipt\|in_flight\|in-flight'` returns 0 for each of `agent_workflows/artifact_rename.py`, `plans_refs.py`, `research_refs.py` and `plans_archive.py`. The only three modules that call `ipd_lifecycle.read_receipt` / `receipt_path_for` are `check_engine.py`, `ipd_lifecycle.py` and `runner_shared.py`. So nothing on the rename path consults a receipt before editing a plan's frozen region.

THE COST CLASS IS MEASURED, not hypothetical. This is the same stranding `rcptwiden 89tiv-pec73` exists to prevent: run `run-20260917T023628Z-4108757` stranded three of twelve items (`83seh-wew76`, `10mey-yew84`, `27map-vos14`) on a stale frozen region, costing $95.71 and 3h10m and cascading into a `dependency-blocked` orchestrator.

THE FIX SHAPE IS ALREADY SPECIFIED ELSEWHERE, so this is small. `check_engine` already demonstrates the enumeration: walk plan files, read `- Id:`, call `read_receipt`, skip when absent ("no active execution -> nothing to reconcile"), and filter on `_receipt_is_live` ("spent authority ... not an in-flight scope"). Plan `10wac-hap97` E-04 builds exactly that predicate for the status setter; this item is to REUSE it on the rename path rather than define liveness a second time, which is why it is cheapest to do AFTER `10wac-hap97` lands.

WHY LOW PRIORITY DESPITE GATING THE RELEASE. The exposure needs a rename to coincide with a live begin receipt citing the renamed artifact, and receipts are short-lived (measured in this authoring worktree: `.aw/state/ipd-lifecycle/` does not exist, i.e. zero live receipts). It is a real latent defect rather than an active one. The automatic `- Blocks-Release: next` is the repository's every-live-bug-gates-the-release policy and is left in place deliberately; a maintainer who disagrees can de-gate it.

## Summary

aw rename rewrites citing Scope-Paths entries with no in-flight begin-receipt guard, so renaming an artifact can stale an executing plan's frozen contract and strand its lane at finalize
