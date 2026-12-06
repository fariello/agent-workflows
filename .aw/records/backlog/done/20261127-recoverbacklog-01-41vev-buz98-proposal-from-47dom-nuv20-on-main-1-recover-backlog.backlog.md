---
id: 41vev-buz98
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/41vev-buz98.jsonl; use `aw show 41vev-buz98`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Proposal from 47dom-nuv20: On main: (1) recover backlog item 94cay-zoq41 from aw/lane/47dom-nuv20

## Agent Proposal from 47dom-nuv20

- Run-Id: run-20261127T045218Z-1963184
- Proposing-Item: 47dom-nuv20
- Lane-Branch: aw/lane/47dom-nuv20
- Blocked-By: 6 failing batch A tests blocked by Order 317 83pot-zov48 (SQLite reviews projection) and backlog 94cay-zoq41 (status_set.py and check_engine.py bare-repo resolve_project_context fallbacks). Maintainer selected Option 2 on 2026-11-27.
- Size: material

### Why
Per maintainer Option 2 decision (47dom-nuv20 OQ-02), 47dom-nuv20 stays strictly test-only and must execute after 53fon-jax57 -> ... -> 27teq-zak29 -> 47zan-peh36; sibling plans on main cannot be mutated from this blocked lane.

### Proposed Change
On main: (1) recover backlog item 94cay-zoq41 from aw/lane/47dom-nuv20 (commit 70c80a9dfd02cd8effc971805e8267cc804c674d); (2) expand Order 322 plan 47zan-peh36 with 94cay-zoq41 (add in_tree_records -> artifact_meta.legacy_context fallback across status_set.py and check_engine.py) and review/approve 47zan-peh36; (3) re-chain Item-Dependencies to 82gam-yox19 -> 53fon-jax57 -> 82nox-huv40 -> 83pot-zov48 -> 55jif-tuz28 -> 89jor-wif76 -> 61muy-buy37 -> 27teq-zak29 -> 47zan-peh36 -> 47dom-nuv20 -> 66fan-tew74 -> 86ras-sog38 -> 48sig-hib54 -> 87dix-vin91 -> 53rot-fuh82 -> 70pav-qiq66 (updating 53fon-jax57 -> executed:82gam-yox19, 47zan-peh36 -> executed:27teq-zak29, 47dom-nuv20 -> executed:47zan-peh36, 66fan-tew74 -> executed:47dom-nuv20, and orchestrator 49hok-bak49 child table); (4) re-apply 47dom-nuv20's preserved batch A test hunks from aw/lane/47dom-nuv20 (commit 42a03c71a7c30bfc5853f166ef3c956fe08b5ee7) once 47zan-peh36 executes.

### Affected Paths
- .aw/records/backlog/open/20261127-metastore-01-94cay-zoq41-cutover-status-set-check-engine-bare-repo-context.backlog.md
- .aw/records/plans/pending/20261125-metastore-315-53fon-jax57-make-specs-releases-spec-link-search-and-dep-gate-log-aware.ipd.md
- .aw/records/plans/pending/20261127-metastore-322-47zan-peh36-populate-cli-creator-log-fields-and-align-aw-find-bare-repo.ipd.md
- .aw/records/plans/pending/20261125-metastore-308-47dom-nuv20-convert-test-batch-a-artifact-meta-through-backlog-in-the-cu.ipd.md
- .aw/records/plans/pending/20261125-metastore-309-66fan-tew74-convert-test-batch-b-backlog-handoff-close-through-ipd-depen.ipd.md
- .aw/records/plans/pending/20261102-metastore-00-49hok-bak49-build-the-artifact-metadata-store-of-spec-45xew-rij49-orchestrato.ipd.md
