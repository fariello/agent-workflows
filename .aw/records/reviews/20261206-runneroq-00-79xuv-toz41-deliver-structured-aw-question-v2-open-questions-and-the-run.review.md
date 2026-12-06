---
subject: 79xuv-toz41
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79xuv-toz41.jsonl; use `aw show 79xuv-toz41`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 79xuv-toz41

## Subject-Path

.aw/records/plans/pending/20261206-runneroq-00-79xuv-toz41-deliver-structured-aw-question-v2-open-questions-and-the-run.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Child IPDs, sequence, and dependencies` (prose), `## Cross-IPD validation`, `## Approval and execution gate` | unexpanded acronyms (`OQ`, `CLI`, `IPD`), stale spec status transition phrasing (`moves from approved to implementing`), unqualified code symbols in Cross-IPD validation, and missing `--scope-ack` guidance | expands acronyms on first use, states spec `95cah-bic45` remains at `implementing` while the Set runs, qualifies code citations as `path::Symbol`, and adds `--scope-ack` guidance | Check P Section 11.1 and technical-writing Requirements 1, 4, and 5 |
| `## Cross-IPD validation` | stated `open_questions` table reads `State.open_questions` (contradicting hardened `93gim-xeb44` and `95dor-gud91`), omitted `migration_import=True` / `resolution_source: "migration"` / `open_question_rows(fmt="v2")` on `84qum-vin29`, and omitted `mypy`, `aw specs check`, `aw index rebuild`, `aw attention`, `aw migrate questions`, `aw sanitize`, and non-vacuous `_compute_spec_trace_coverage` on `84tic-jej38` | aligns all cross-IPD contracts with the ten reviewed children (`26mew-ziv99`..`84tic-jej38`) | Check R7 cross-plan consistency |
| `## Deferred / out of scope (with reason)` | used `Carrier-Declined:` prose naming open backlog `14maq-vav20` | switched to structured `- Carrier: 14maq-vav20` matching `84tic-jej38` | Checks R2 and R7 (durable carrier tracking) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/79xuv-toz41.jsonl` (`plan_role: orchestrator`, `order: 0`, `set: runneroq`, `from_spec: 95cah-bic45`). Check T skipped for Order-00 orchestrator per spec `34var-nim29` Section 5.1 (`--review-depth orchestrator`).

### Step R1

- Checked: `.aw/records/meta/79xuv-toz41.jsonl`, spec `95cah-bic45` (R-01..R-08, AC-01..AC-07, D-1..D-6, Section 11), all ten child metadata logs and hardened plans (`26mew-ziv99`, `41vow-paz55`, `95dor-gud91`, `93gim-xeb44`, `41yev-hew25`, `15dat-bor18`, `20zur-yer96`, `38mas-yip75`, `84qum-vin29`, `84tic-jej38`), open backlog items `14maq-vav20` and `41den-soc33`, `agent_workflows/production_checks.py::spec_uncited_trace_ids` and `_compute_spec_trace_coverage` (non-vacuous pass: `is_traceable=True`, `uncovered_reqs=set()`, `uncovered_acs=set()`, `unknown_refs=set()`), and `agent_workflows/runner_shared.py::probe_cache_digest`.
- Caught three cross-plan contract drifts in `## Cross-IPD validation` (`PR-001`), unstructured `Carrier-Declined` prose for live backlog `14maq-vav20` (`PR-002`), and stale spec-transition wording plus unqualified symbols (`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0; 2 info `IPD-C802`), `aw ipd lint --phase review-finalize --agent` (clean, exit 0; 2 info `IPD-C802`), `aw ipd coverage 79xuv-toz41 --no-commit` (`Orchestrator 79xuv-toz41 is ready for review.`, pass recorded on updated fingerprint), `IPD-S407` typed `CONFIRM <child> REACHED executed` rows (`E-01`..`E-10`), `IPD-S408` orchestrator coverage pass, E/V 1:1 bijection (`E-01`..`E-10` -> `V-01`..`V-10`), exact filename parity for all ten rows of `## Child IPDs, sequence, and dependencies`, qualified spec citations (`95cah-bic45` R-01..R-08 in E-items, `95cah-bic45` AC-01..AC-07 in V-items), `scope_paths` parity with `.aw/records/meta/79xuv-toz41.jsonl`, `item_dependencies: none`, and execution gate contract (including conditional runner retirement vs manual `aw ipd finalize`).

### Step R7

- Checked: end-to-end consistency across the entire 10-child Set `runneroq` (`01 26mew-ziv99` through `10 84tic-jej38`) and orchestrator `79xuv-toz41`.
- Verified all ten children are at status `reviewed`, every `from_spec` equals `95cah-bic45`, every `set` equals `runneroq`, every child's `item_dependencies` in `.aw/records/meta/<id>.jsonl` matches both `E-01`..`E-10` `Depends on:` and the `## Child IPDs` table (and the DAG in the Mermaid flowchart is topologically equivalent), every requirement `R-01`..`R-08` and acceptance criterion `AC-01`..`AC-07` is owned by a child, and `## Cross-IPD validation` matches every hardened child interface (`question_schema`, `read_question_v2`, `validate_event`, `projection_data["open_questions"]`, `open_question_rows`, `render_question_box`, `unified_open_questions`, `resolve_question`, `allow-terminal-oq-migration` + `resolution_source: "migration"` + `migration_import=True`, and `84tic-jej38`'s whole-Set validation).

### Step S5

- Checked: `OQ-01` (`Status: resolved`, `Blocking: no`, verified against `## Child IPDs, sequence, and dependencies`, `E-01`..`E-10` `CONFIRM` rows, and `aw ipd coverage 79xuv-toz41`), findings `PR-001`..`PR-003`, and `askme.md` three-way sort.
- No blocking open questions require human input: all 3 findings have Low Remediation Risk and were fixed in place from the hardened child plans and repository evidence, with no unresolved decisions.

### Pass 2

- Re-read revised `79xuv-toz41` in full after applying all edits (`PR-001`..`PR-003`). Confirmed Check P Section 6.1 structural preservation (front matter, all H2 headings and order, `E-01`..`E-10` and `V-01`..`V-10` IDs, checkbox states, `Execution state` and `Result` values, field names, and `OQ-01` unchanged), re-ran `aw ipd coverage 79xuv-toz41 --no-commit` (`Orchestrator 79xuv-toz41 is ready for review.`, fresh pass event recorded), `aw ipd lint --phase author --agent` clean (exit 0), and `aw ipd lint --phase review-finalize --agent` clean (exit 0). No new questions or findings emerged (`AW-REVIEW: DONE`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Cross-IPD Contract Drift After Child Hardening (Check R7) | `.aw/records/plans/pending/20261206-runneroq-00-79xuv-toz41-deliver-structured-aw-question-v2-open-questions-and-the-run.ipd.md:119,124,125`; `93gim-xeb44` `E-03`:40-44; `95dor-gud91` `E-02`..`E-05`:31,48,54-55,65-68; `84qum-vin29` `E-01`..`E-02`:25,35-38; `84tic-jej38` `E-05`:60-66 | `## Cross-IPD validation` stated the `open_questions` table reads `State.open_questions` (contradicting hardened `93gim-xeb44`/`95dor-gud91`, where `State.open_questions` is prose-free and `replay` emits `projection_data["open_questions"]`), omitted `migration_import=True`, `resolution_source: "migration"`, and `open_question_rows(fmt="v2")` on `84qum-vin29`, and omitted `mypy`, `aw specs check`, `aw index rebuild`, `aw attention`, `aw migrate questions`, `aw sanitize`, and non-vacuous `_compute_spec_trace_coverage` on `84tic-jej38`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Cross-IPD validation` rows for `93gim-xeb44`, `84qum-vin29`, and `84tic-jej38` to match the hardened children verbatim and re-ran `aw ipd coverage 79xuv-toz41 --no-commit` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Structured Backlog Carrier Tracking (Checks R2/R7) | `.aw/records/plans/pending/20261206-runneroq-00-79xuv-toz41-deliver-structured-aw-question-v2-open-questions-and-the-run.ipd.md:129-130`; `.aw/records/backlog/open/20261105-askmeclarify-01-14maq-vav20-runner-askme-questions-and-clarification-loop.backlog.md`; `84tic-jej38`:114-115 | `## Deferred / out of scope` used `Carrier-Declined:` prose for the deferred runner clarification re-ask loop even though open backlog item `14maq-vav20` tracks it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Switched the deferral carrier to structured `- Carrier: 14maq-vav20` so `check.ipd-carrier-finished-unverified` tracks it structurally and matches `84tic-jej38` (recommendation strength: strong). |
| PR-003 | LOW | IN-SCOPE | Technical Writing, Code Citations & Gate Completeness (Checks P/R2) | `.aw/records/plans/pending/20261206-runneroq-00-79xuv-toz41-deliver-structured-aw-question-v2-open-questions-and-the-run.ipd.md:12,79,117-125,202`; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 5 | Unexpanded acronyms on first use (`OQ`, `CLI`, `IPD`), stale spec status wording (`moves from approved to implementing`), unqualified code citations in `## Cross-IPD validation`, and missing `--scope-ack` guidance in `## Approval and execution gate`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms, corrected spec status wording, qualified code citations as `path::Symbol`, and added `--scope-ack` guidance in the gate (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should the deferred runner clarification re-ask item in `79xuv-toz41` use `- Carrier: 14maq-vav20` instead of `- Carrier-Declined:` prose? | Use `- Carrier: 14maq-vav20` so the open backlog item is structurally verified by `check.ipd-carrier-finished-unverified` and consistent with child `84tic-jej38`. | Keep `Carrier-Declined:` prose naming `14maq-vav20` (hides an active tracked carrier from structural verification). | `.aw/records/backlog/open/20261105-askmeclarify-01-14maq-vav20-runner-askme-questions-and-clarification-loop.backlog.md`; hardened `84tic-jej38` lines 114-115; `agent_workflows/ipd_schema.py::CARRIER_FIELD`. | yes |
