---
id: 90qug-did78
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/90qug-did78.jsonl; use `aw show 90qug-did78`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 52put-kuc22 Sections 0 and 6 say a --type spec run refuses to queue specs, and that aw find specs --status is broken. Both are false at HEAD 5db4791c1: Set artdispatch (spec 52zoy-zeg35, implemented 2026-10-25) made QUEUEABLE_TYPES {ipd, spec, backlog} and dispatches to-review specs to /spec-review; backlog 47pen-moc94 fixed find --status. The user-facing refusal message at runner_shared.py ~15322 still says per-type DISPATCH is not built. Amend the spec text and the message; then 52put-kuc22 (all R-01..R-16 implemented) can move to implemented.

## Summary

Amend spec 52put-kuc22 sections 0/6 and the stale runner refusal message after artdispatch
