---
id: 2wkzf7
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/2wkzf7.jsonl; use `aw show 2wkzf7`; agents read .aw/AGENT_QUICKSTART.md -->
Maintainer decision 2026-10-08 (spec 89xjll OQ-08): a spec planned in stages stays implementing between stages. When the runner dispatches an implementing spec that declares a mandatory, non-[Deferred] TRACE id cited by no pooled From-Spec plan (89xjll 6.1), it should run a plan-writing turn checked by SPEC-PLAN-TRACE over the pooled set before dispatching child plans; otherwise dispatch children as today. Requires amending spec 25kzda's implementing dispatch rule (run_selection_policy._SPEC_ACTIONS comment: implementing dispatches its From-Spec children) and depends on rtvdak's requirement-id parser. Stopgap until shipped: human steps the spec implementing -> approved with --by-human. Grandfathered specs declare no TRACE ids, so their dispatch must be unchanged.

## Summary

Give an implementing spec with uncited non-deferred requirement ids a plan-writing turn before running its children
