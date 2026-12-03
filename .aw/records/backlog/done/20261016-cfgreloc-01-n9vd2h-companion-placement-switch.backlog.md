---
id: n9vd2h
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/n9vd2h.jsonl; use `aw show n9vd2h`; agents read .aw/AGENT_QUICKSTART.md -->
Deferred from the cfgreloc Set (graduating ui1aln, 2026-10-16). The cfgreloc placement switch relocates config, durable state and records between the target (private-target) and AW_HOME (completely-clean-target, local-only). A switch into or out of public-target-private-companion also has to stage into or out of a second git repository (the companion) and attach or detach a companion identity (storage.attach_companion), which the cfgreloc executor does not do. Those switches keep refusing with InvalidPolicyError (they are safe, nothing is changed). This item owns adding them.

## Summary

Support aw install placement switches that involve the public-target-private-companion preset (companion-tracked config and records)
