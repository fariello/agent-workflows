- Id: w2g712
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Resolve 21 post-migration aw check meta findings blocking cxxmyv E-10 and AC-7
- Short-Description: Resolve 21 post-migration aw check meta findings blocking cxxmyv E-10 and AC-7
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-01 done (aw backlog): closed by aw agy run: IPD n8c11t executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261130-metastore-343-n8c11t-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md); evidence .aw/records/plans/executed/20261130-metastore-343-n8c11t-clear-21-post-migration-aw-check-meta-findings-across-m0001.ipd.md
- 2026-12-01 graduated (aw set): Graduated to metastore Order 343 (n8c11t)
- 2026-12-01 created (aw backlog): Resolve 21 post-migration aw check meta findings blocking cxxmyv E-10 and AC-7

Observed during 5qyba0 diagnostic probe on the migrated rehearsal clone (aw check meta --agent exited 1 with 21 error findings; cxxmyv E-10 and AC-7 require 0 findings): (1) meta.disposition-drift (9): 7 legacy executed plans (qhh6mb, px86eh, 4025ak, scowgo, 5by84z, g3wg0d, o7ilfm) have status 'done' in plans/executed/ while check meta expects 'pending'; 2 root research assessments (offdhr, 7ry5kv) have status 'reference' at research/<file> instead of research/reference/. (2) meta.invalid-record (6): 4 files under .aw/records/prompt-library/ (final-release-validation-executable.prompt.md, fix-bar.prompt.md, modular-release-review-instruction-set-generation-prompt.prompt.md, older-general-qaqc-prompt-library.prompt.md) and 2 excluded research templates (conformance-results-template.md, plan-review/20260712-0156-14-chatgpt-modular-report-template.md) are flagged as orphans with no id mirror or metadata log. (3) meta.review-rounds-drift (4): e.g. t0jyb2 ('review rounds [1, 1] disagree with logged review events [1]'). (4) meta.research-facet-drift (1): xjsc9k (model filename=None cached='claude-opus-5-5'). (5) meta.filename-set-drift (1): ayfyie (filename Set 'ayfyie' disagrees with cached set 'ocsync'). Fix each root cause across m0001 conversion, check meta exclusions/normalization, or the source records before cxxmyv.
