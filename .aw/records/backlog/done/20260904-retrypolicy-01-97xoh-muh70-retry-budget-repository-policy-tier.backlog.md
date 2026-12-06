---
id: 97xoh-muh70
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/97xoh-muh70.jsonl; use `aw show 97xoh-muh70`; agents read .aw/AGENT_QUICKSTART.md -->
Spec `76hik-sih74` 2.1 fixes a THREE-tier precedence for the retry budget: "The CLI value overrides repository policy; repository policy overrides the default of 2." `runflags-01` (`59reh-rip26`) E-04 implements CLI-over-default and deliberately does NOT invent a config surface for the middle tier, recording it as under-scope instead. So two of three tiers ship and the middle one is unowned.

WHAT IS MISSING: a repository-level place to set a default retry budget, consulted when no CLI flag is passed and falling back to `DEFAULT_RETRY_LIMIT` (`run_recovery.py:62`, currently `2`) when unset.

WHY IT IS NOT URGENT: the two shipped tiers give correct behavior for every invocation that either passes the flag or wants the default, which is every invocation today. The missing tier only matters once a repository wants a standing override different from 2.

WHY IT IS GATED ON `59reh-rip26`: that plan introduces the flag and the precedence chain this tier slots into; building the config surface first would mean designing a consumer for a flag that does not exist.

DESIGN CAUTION, so whoever takes it does not guess: `.aw/config/project.json` is the obvious home, but adding a key there is a schema change with its own validation and defaulting rules. Do NOT add an ad-hoc config read; follow whatever the project-config schema authority requires at that time.

## Summary

Implement the repository-policy tier of --retry-budget precedence (CLI > repo policy > default 2)
