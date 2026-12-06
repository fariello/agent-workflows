---
id: 57ten-nub34
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/57ten-nub34.jsonl; use `aw show 57ten-nub34`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 66zar-wuj71: Land prerequisite fix plan(s) for 26nav-kun35 (allow explicitly

## Agent Proposal from 66zar-wuj71

- Run-Id: run-20261130T043438Z-3007337
- Proposing-Item: 66zar-wuj71
- Lane-Branch: aw/lane/66zar-wuj71
- Blocked-By: m0001 UNCOMMITTED preflight and --include-paths refuse the 9 .aw/records/ files from metastore-docs.cutover.patch (5 READMEs have 0 ops and cannot be staged even with --force); see 26nav-kun35, 89nog-bis84, 27det-rop15, 56wix-zuh24, 24mus-yud73, 61yor-giy46
- Size: material

### Why
Plan 66zar-wuj71 E-03 and Spec/documentation sync explicitly prohibit writing a new m0001 mechanism or amending spec 45xew-rij49 section 5.2 step 7 during the rehearsal, and Scope-Paths covers only the 66zar-wuj71 plan file.

### Proposed Change
Land prerequisite fix plan(s) for 26nav-kun35 (allow explicitly included non-record/cutover .aw/records/ paths in m0001 preflight, --include-paths, and spec 45xew-rij49 5.2 step 7), 89nog-bis84 (preserve inline Short-Description in m0001_convert and support cached-only journal reuse), 27det-rop15 (honor terminal_commit_marker in ipd-status-untooled-gate, format metastore-code.cutover.patch, preserve file mode on rollback), 56wix-zuh24 (clear 21 post-migration aw check meta findings), 24mus-yud73 and 45buw-six18 (clear AC-1/AC-1b/AC-9/AC-41 failures), and 61yor-giy46 (avoid worktree isolation for main-checkout Attended plans); top up descriptions.jsonl for post-43vap-cog92 records, then retry 66zar-wuj71.

### Affected Paths
- agent_workflows/migrations/m0001_preflight.py
- agent_workflows/migrations/m0001_metadata_v2.py
- agent_workflows/migrations/m0001_convert.py
- agent_workflows/migrations/m0001_describe.py
- agent_workflows/hooks/status_untooled_gate.py
- agent_workflows/meta_cli.py
- .aw/system/cutover/metastore-code.cutover.patch
- .aw/system/cutover/metastore-acceptance-demo.sh
- .aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md
