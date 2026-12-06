---
id: 49joz-mup55
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/49joz-mup55.jsonl; use `aw show 49joz-mup55`; agents read .aw/AGENT_QUICKSTART.md -->
Problem: only backlog carries `- Priority:` today (vocab `high|medium|low`, backlog.py:53); research, plans/IPDs, and specs have none, so they cannot be prioritized on the attention board. Decision: adopt a UNIFORM 3-level scale `low | medium | high` across research/plans/specs, matching backlog exactly (zero migration for backlog; reliably distinguishable by humans+agents, unlike a 7-level scale which produces inconsistent assignment + a noisier board). The 'urgent/drop-everything' case is already covered orthogonally by `Blocks-Release`, so no 4th tier.

Scope: add a recognized-but-optional `Priority` field (reuse backlog's `PRIORITIES = {high,medium,low}` vocab + `_PRIORITY_RE`) to the research frontmatter contract, the IPD schema (`META_RECOGNIZED`, recognized-but-optional like Scope-Paths/Blocks-Release), and the spec contract; add/extend the setters (`aw research set-*`/`new`, `aw ipd set`/`scaffold`, `aw specs set`) to write/validate it; validate the enum in `aw check`. `attention.py` ALREADY reads + renders `Priority` (backlog path) - extend the per-type record builders to populate `Item.priority` for the new types so the board sorts/labels them. Default when absent: unset (do not force a value; treat as unprioritized), or `medium` - decide at spec/impl.

Origin: user - "research, plans, specs, more or less everything need a priority." Related: the uniform `Summary` field decision (25der-mom25) - same 'uniform recognized-but-optional field across all types + attention renders it' pattern.

## Summary

Add a uniform Priority field (low|medium|high) to research/plans/specs (backlog already has it); attention already reads Priority - extend the field + setters + checks + board rendering across types
