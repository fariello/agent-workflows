---
id: 85qun-kog51
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/85qun-kog51.jsonl; use `aw show 85qun-kog51`; agents read .aw/AGENT_QUICKSTART.md -->
BUG: 'aw rename plans <id6> --order <NN>' without an explicit --slug corrupts the slug. Observed 2026-08-23 renumbering the ipdgates Set: 'aw rename plans 63mic-roq75 --order 07' proposed '20260823-ipdgates-07-63mic-roq75-ipdgates-06-remove-raw-...ipd.md' - it injected the OLD cluster segment ('ipdgates-06-') into the new slug instead of changing only the NN facet. REPRO: aw rename plans <id6> --order <newNN>  (no --slug) on a clustered plan name; the dry-run shows the mangled target. WORKAROUND: always pass --slug <existing-slug> explicitly, which produces the correct name. IMPACT: silent filename corruption on a common regroup/renumber operation; high false-name risk for agents/humans who omit --slug. LIKELY ROOT CAUSE: the rename name-builder re-derives the slug from the current filename without stripping the existing YYYYMMDD-<setid>-NN- cluster prefix when only --order changes. RELATION: this is exactly the class of naming-tool defect the unifyfileio Set (canonical naming authority, Order 01 48foh-kop83; unified rename engine) is meant to eliminate - fix here or fold into that Set's naming authority. Add a regression test: rename --order alone preserves the slug.

## Summary

aw rename --order mangles the slug when --slug is omitted (injects the old cluster segment into the new slug)
