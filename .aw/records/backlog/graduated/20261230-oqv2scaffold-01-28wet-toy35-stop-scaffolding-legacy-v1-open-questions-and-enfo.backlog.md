---
id: 28wet-toy35
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/28wet-toy35.jsonl; use `aw show 28wet-toy35`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

### Problem

Newly scaffolded IPDs emit legacy v1 Markdown `### OQ-01: TODO a question` stubs (4 bullets: Blocking, Status, Owner, Resolution or deferral rationale). When authors fill them in, `aw ipd lint`, `aw ipd coverage`, `aw ipd set to-review`, and `aw check meta` all pass, then runner preflight halts the human for `Blocking: no` / `Owner: executor` implementation notes rendered with no evidence list and no recommendation.

### Verified Root Causes

1. `agent_workflows/ipd_authoring.py` scaffolds `### OQ-01: TODO a question` with 4 legacy v1 bullets whenever `h == S.H_OPEN_QUESTIONS`.
2. Authoring surfaces (`AGENTS.md` managed block, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, `.aw/system/workflows/assess/assess.md`) never mention `aw oq` or `aw.question/v2`. Note: the real CLI verb is `aw oq add <id6> --from-json <FILE|->` (plus `revise`, `list`, `show`, `resolve`, `defer`), not `aw oq open`.
3. `agent_workflows/ipd_lint.py::check_open_questions_list` and `agent_workflows/status_set.py` do not refuse legacy Markdown `### OQ-*` blocks (or `Owner: executor` / `Owner: agent`) on post-cutover plans, so writing Markdown directly bypasses `agent_workflows/question_schema.py::validate_question_v2`.
4. `agent_workflows/runner_shared.py::collect_preflight_questions` prompts the human at preflight for `Blocking: no` (unless `--blocking-only`) and does not filter out non-human owners (`Owner != human`).

### Proposed Fixes

1. Scaffold `## Open questions` as `None.` plus an HTML comment pointing to `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`). Do not emit a `### OQ-01: TODO` stub.
2. Add a cutover key (e.g. `open_questions_v2`) in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and enforce `aw.question/v2` in `ipd_lint.check_open_questions_list` and `status_set.py` for post-cutover plans: refuse legacy Markdown `### OQ-*` blocks with a message pointing to `aw oq add <id6> --from-json <FILE|->`, and reject `Owner: executor` / `Owner: agent` items.
3. Document `aw oq add|revise|resolve|defer` (`aw.question/v2`, per `/aw-askme`) in `agent_workflows/engine.py` (keeping the `AGENTS.md` managed block under 8192 bytes), `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, and `.aw/system/workflows/assess/assess.md`.
4. Update `agent_workflows/runner_shared.py::collect_preflight_questions` / preflight prompting so it does not halt the human for non-human (`Owner != human`) or `Blocking: no` items by default (or fails preflight cleanly on unvalidated post-cutover v1 Markdown questions).

### Related

Reported alongside the `Item-Dependencies: unresolved` bug report (fixed separately on branch `fix/ipd-dep-unresolved-gates`).
