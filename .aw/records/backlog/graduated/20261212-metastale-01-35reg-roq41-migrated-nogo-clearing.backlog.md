---
id: 35reg-roq41
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/35reg-roq41.jsonl; use `aw show 35reg-roq41`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

After a successful metadata migration, the runner no-go clearing path reports a contract change for a pre-migration plan whose reviewed contract did not change. The path is `runner_shared` no-go clearing, which calls `plan_readiness.last_plan_review_baseline` and `review_rereview.evaluate_nogo_clearing`. The reviewed text at the `plan-review:` commit is legacy bullet text with an inline `- Scope-Paths:` line. The current text is a metadata-v2 plan whose Scope-Paths live only in `.aw/records/meta/<id6>.jsonl`. `ipd_lifecycle.frozen_region_digest(current_text)` is called without the log state, so the scope entries are missing from the current digest and the digests differ. `last_plan_review_baseline` also returns no reviewed Scope-Paths for a legacy baseline.

Measured 2026-12-12 in a synthetic repository (the reproduction of research `91kig-nuy66`, approval-only case): after `m0001_metadata_v2.run(repo, apply=True, commit=True)`, `evaluate_nogo_clearing(..., reply "AW-MATERIAL: no")` returned `action="targeted-rereview"` with `contract_changed=True`, although the plan contract was unchanged. The effect is an unnecessary targeted re-review turn. It is fail-safe: it never clears a plan that changed.

Done when the no-go clearing path compares a migrated plan with its log Scope-Paths, returns `clear` for an unchanged contract with `AW-MATERIAL: no`, and still returns `targeted-rereview` for a later substantive edit, shown by tests that use a real committed migration. Sibling item `42nik-xuq14` fixes the review-staleness advisory for the same cause.
