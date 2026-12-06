---
id: 83qep-soh61
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/83qep-soh61.jsonl; use `aw show 83qep-soh61`; agents read .aw/AGENT_QUICKSTART.md -->
Executed plan 43cud-sec96 resolved OQ-01 to option (b) on 2026-10-08 (decision record 13sex-rej27): driver runs keep state.json/events.jsonl and do not write a ledger. Its Spec / documentation sync section states that this creates a DIVERGENCE from approved spec 76hik-sih74, whose Scope is the aw oc run / aw agy run verb, whose Section 1.2 step 8 requires capturing evidence 'in a tamper-evident run ledger', and whose Section 5.1 lists 'the append-only, hash-chained run ledger' as admissible completion input, and that it must be closed by a FOLLOW-ON plan that either amends 76hik-sih74 to scope the ledger requirement to the aw run path or records an accepted dated divergence. Searched 2026-10-12 (backlog and pending plans for 76hik-sih74 plus ledger, 'divergence', 'step 8'): no such carrier exists. Plan 52buf-teg82 (from 58viz-tuv85) amends only Section 6.2's storage-location bullet and deliberately does not touch 1.2 or 5.1, because choosing between amendment and accepted divergence is a public-contract decision for the maintainer.

## Summary

Spec 76hik-sih74 1.2 step 8 and 5.1 still require a tamper-evident run ledger for driver runs, contradicting the 43cud-sec96 option (b) decision; no follow-on amendment exists
