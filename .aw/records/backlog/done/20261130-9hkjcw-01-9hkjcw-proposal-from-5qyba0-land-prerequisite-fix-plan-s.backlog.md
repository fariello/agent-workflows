- Id: 9hkjcw
- Status: done
- Close-Evidence: .aw/records/plans/executed/20261130-metastore-345-3xpxrk-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md
- Set: 9hkjcw
- Work-Kind: feature
- Priority: high
- Summary: Proposal from 5qyba0: Land prerequisite fix plan(s) for blnx50 (allow explicitly
- Short-Description: Proposal from 5qyba0: Land prerequisite fix plan(s) for blnx50 (allow explicitly
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw set): Superseded and completed by executed Orders 341-345 (0p4b6x, wej4v0, n8c11t, i1gsan, 3xpxrk) and i7wzcf
- 2026-12-01 created (aw backlog): Proposal from 5qyba0: Land prerequisite fix plan(s) for blnx50 (allow explicitly

## Agent Proposal from 5qyba0

- Run-Id: run-20261130T043438Z-3007337
- Proposing-Item: 5qyba0
- Lane-Branch: aw/lane/5qyba0
- Blocked-By: m0001 UNCOMMITTED preflight and --include-paths refuse the 9 .aw/records/ files from metastore-docs.cutover.patch (5 READMEs have 0 ops and cannot be staged even with --force); see blnx50, xlensb, lhwdtb, w2g712, hei7g6, bf3fel
- Size: material

### Why
Plan 5qyba0 E-03 and Spec/documentation sync explicitly prohibit writing a new m0001 mechanism or amending spec 4sd62s section 5.2 step 7 during the rehearsal, and Scope-Paths covers only the 5qyba0 plan file.

### Proposed Change
Land prerequisite fix plan(s) for blnx50 (allow explicitly included non-record/cutover .aw/records/ paths in m0001 preflight, --include-paths, and spec 4sd62s 5.2 step 7), xlensb (preserve inline Short-Description in m0001_convert and support cached-only journal reuse), lhwdtb (honor terminal_commit_marker in ipd-status-untooled-gate, format metastore-code.cutover.patch, preserve file mode on rollback), w2g712 (clear 21 post-migration aw check meta findings), hei7g6 and o97nzp (clear AC-1/AC-1b/AC-9/AC-41 failures), and bf3fel (avoid worktree isolation for main-checkout Attended plans); top up descriptions.jsonl for post-tub3ir records, then retry 5qyba0.

### Affected Paths
- agent_workflows/migrations/m0001_preflight.py
- agent_workflows/migrations/m0001_metadata_v2.py
- agent_workflows/migrations/m0001_convert.py
- agent_workflows/migrations/m0001_describe.py
- agent_workflows/hooks/status_untooled_gate.py
- agent_workflows/meta_cli.py
- .aw/system/cutover/metastore-code.cutover.patch
- .aw/system/cutover/metastore-acceptance-demo.sh
- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md
