---
id: 24qim-bev60
status: blocked
---
<!-- aw-managed: metadata lives in .aw/records/meta/24qim-bev60.jsonl; use `aw show 24qim-bev60`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 76hik-sih74 Section 3.5 makes a tracked `.prompt.md` a runnable work item with an optional `## Run contract` section (Scope-Paths, Change-Policy, Expected-Paths, Check-Recipes, Commit), the `run unverifiable` phrase, and `--allow-unverifiable`/`--unverifiable-ok` handling; Section 4.10 gives its verification checklist. Not built at HEAD 5db4791c1: `runner_shared.queue_artifact_path` raises for type `prompt`, spec 52zoy-zeg35 Section 7 excluded prompt dispatch, and no Run-contract parser exists. Depends on the check-recipe registry format (76hik-sih74 6.2), which is undecided.

## Summary

Build tracked .prompt.md dispatch and the Run contract parser from spec 76hik-sih74 3.5/4.10
