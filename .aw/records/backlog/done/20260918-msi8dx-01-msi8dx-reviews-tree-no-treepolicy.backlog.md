---
id: msi8dx
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/msi8dx.jsonl; use `aw show msi8dx`; agents read .aw/AGENT_QUICKSTART.md -->
Found while investigating durablecapture 01 (`rnkqrc`) and named in its deferred section; filed here so it has a durable carrier rather than living only in that plan's prose.

THE GAP: every other tracked records tree keys a `TreePolicy` entry, and the `reviews` tree does not, so review records sit outside that typed policy surface. Note the adjacent asymmetry `rnkqrc`'s neighbours already document: `aw check reviews` is not a valid check type today either, which is why `check.review-decision-unescalated` fires while checking PLANS even though the artifact it reads is a REVIEW.

The `releases`-tree half of the same deferred row is separately carried by plan `m867ox` (durablecapture 02), which is approved and pending; this item covers only the `reviews` half.

## Summary

The reviews tree has no TreePolicy entry, so its records are outside the attention contract's typed policy surface
