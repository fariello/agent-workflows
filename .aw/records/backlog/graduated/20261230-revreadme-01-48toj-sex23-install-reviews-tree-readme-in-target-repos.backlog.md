---
id: 48toj-sex23
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/48toj-sex23.jsonl; use `aw show 48toj-sex23`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

### Problem

Target repositories installed via `aw install` do not receive `.aw/records/reviews/README.md`, causing reviewers to emit `AW_MISSING_INPUT:.aw/records/reviews/README.md` even though `agent_workflows/check_engine.py` directs users to 'see the reviews tree README' and `agent_workflows/selectors.py` cites `.aw/records/reviews/README.md`.

### Verified Gap

- `agent-workflows` itself has `.aw/records/reviews/README.md` (17 KB).
- `.aw/system/workflows/templates/` has no `reviews-README.md` template.
- `agent_workflows/engine.py` has no `ensure_reviews_readmes` step, so `aw install` never writes `.aw/records/reviews/README.md` into target repositories (nor tracks retired hashes for it).

### Proposed Fix

1. Add a target-neutral `.aw/system/workflows/templates/reviews-README.md` derived from `.aw/records/reviews/README.md`.
2. Wire `ensure_reviews_readmes` in `agent_workflows/engine.py` (alongside `ensure_plans_readmes`, `ensure_docs_readmes`, and `ensure_prompts_readmes`) and register it in `RETIRED_SCAFFOLD_README_HASHES` / retired-hash guard tests.
3. Add a regression test verifying `aw install` creates `.aw/records/reviews/README.md` in a fresh target repo and upgrades prior revisions without overwriting user-edited content.
