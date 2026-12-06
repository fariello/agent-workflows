---
id: 46yom-gus10
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/46yom-gus10.jsonl; use `aw show 46yom-gus10`; agents read .aw/AGENT_QUICKSTART.md -->
Found while investigating durablecapture 01 (`77fuj-dij49`) and named in its deferred section; filed here so it has a durable carrier rather than living only in that plan's prose.

THE GAP: every other tracked records tree keys a `TreePolicy` entry, and the `reviews` tree does not, so review records sit outside that typed policy surface. Note the adjacent asymmetry `77fuj-dij49`'s neighbours already document: `aw check reviews` is not a valid check type today either, which is why `check.review-decision-unescalated` fires while checking PLANS even though the artifact it reads is a REVIEW.

The `releases`-tree half of the same deferred row is separately carried by plan `23nez-zab52` (durablecapture 02), which is approved and pending; this item covers only the `reviews` half.

## Summary

The reviews tree has no TreePolicy entry, so its records are outside the attention contract's typed policy surface
