---
id: 99rup-tof18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99rup-tof18.jsonl; use `aw show 99rup-tof18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Expose review context for plans in attention

> Write and proofread this plan per `.aw/system/workflows/technical-writing/technical-writing.md`.

## Goal

Let an operator see why a plan with review readiness `no-go` needs attention without changing its status or the meaning of `ready`. Add the same opt-in review context to human, JSON, and agent attention views when `--details` (or its `--desc`/`-desc` aliases) is requested.

## Detailed Implementation Checklist (TODO)

Execution state is `pending` until the action is performed; validation is separate.

### Task group 1: Read and render review context

- [x] E-01 Add opt-in review context enrichment to `agent_workflows/attention.py` and update the `--details` help text in `agent_workflows/cli.py` (with zero em or en dashes in user-facing CLI text).
  - Depends on: none
  - Expected outcome: After selection, enrich only applicable plans (`tree == "plans"` and `readiness == "no-go"`) that are visible on the active surface (`_is_item_visible` for human board/table views; selected `items` for JSON and agent views), and only when `--details` (or `--desc`/`-desc`) is present. Resolve each plan's on-disk path through the active `meta_ctx` / records root already used by `agent_workflows/attention.py` (falling back to `repo_root / item.path` only for local storage) so companion and external records layouts work identically. Reuse `agent_workflows/plan_readiness.py::recheck_conditions` and `agent_workflows/plan_readiness.py::_read_readiness_and_review`; do not write records. Capture the newest verdict token or `null`, the three stable condition codes and their `holds` values and reasons, and recheck refusals. A missing typed review, a disabled findings gate, and a failed review lookup are not evidence that findings were resolved: `agent_workflows/review_findings.py::subject_gating_blocks` can return an empty tuple for all three. Check `agent_workflows/config.py::findings_gate_threshold` (`"off"` -> `disabled`) and `agent_workflows/review_findings.py::subject_review_records` (missing review or lookup exception -> `unknown`) independently so those situations present `disabled` or `unknown`, never `clear`. If lookup cannot distinguish cases without changing a predicate contract, conservatively report `unknown` instead of asserting clearance. If any source cannot be read or interpreted, report `unknown` and a reason. Include the existing `review_stale` reasons (`Item.review_stale`) and a conservative read-only inspection command, `aw ipd recheck-readiness <id6>`, when an id exists on a non-terminal plan (`null` when no id exists or when a terminal-disposition refusal applies). For a negative verdict, state that revision or replacement and a new review are needed; never recommend applying a recheck as a substitute for review. Escape untrusted text, bound its rendered length, and use repository-relative paths.
  - Execution state: performed

- [x] E-02 Render the review context consistently in detailed human, JSON, and agent output in `agent_workflows/attention.py`.
  - Depends on: E-01
  - Expected outcome: `--details` appends bounded review context beneath each applicable row in `agent_workflows/attention.py::render_table`, `agent_workflows/attention.py::render_board`, and `agent_workflows/attention.py::_render_item_row` (so `## release-blockers` rows in Markdown board mode also render review context). Both `--format json --details` and `--json --details` pass `details=True` into `agent_workflows/attention.py::render_json`, adding `review_context` to each item (`null` for non-applicable items and the versioned object defined below for applicable plans); increment `agent_workflows/attention.py::SCHEMA_VERSION` once from its execution-time value (currently `8` -> `9`) and leave `agent_workflows/attention.py::MAPPING_VERSION` (`1`) unchanged. Under `--agent --verbose --details`, include the selected per-plan `{"id": <id>, "review_context": <obj>}` objects as structured `Evidence` (omitted from the compact `Evidence` list so `agent_workflows/result_types.py::CommandResult.to_agent_record` does not emit redundant stripped tokens); under compact `--agent --details`, emit a scalar `Evidence` count of applicable selected plans and a safe `next` pointer to `aw attention --agent --verbose --details` (without overriding an existing error `next` or inventing diagnostic failures). Without `--details`, omit `review_context` and preserve existing fields and rendering apart from the `SCHEMA_VERSION` bump. Preserve selection, list-only modes (`-id`, `--paths`, `--filenames`), validity, exit codes, classification, and read-only behavior.
  - Execution state: performed

- [x] E-03 Add behavioral tests for the detailed views and safety boundaries in `tests/test_attention_review_context.py`, update hardcoded `schema_version` assertions affected by the `SCHEMA_VERSION` bump, and extend `tests/test_attention.py` as needed.
  - Depends on: E-01, E-02
  - Expected outcome: Real temporary records in `tests/test_attention_review_context.py` exercise: a reviewed negative verdict with a gating finding and blocking question; a neutral verdict with a resolved question; missing and malformed review data; disabled and failed findings lookups; terminal `no-go` and non-plan records; stale reviews; release-blocking `no-go` plans in Markdown board mode; unsafe control/Markdown characters and over-length text (300-char line bound and 20-entry list bound with explicit markers); selectors; table, Markdown board, `--format json --details`, `--json --details`, and verbose and compact `--agent --details` output; legacy and metadata-log review sources. Assert actual output, schema version, read-only file and metadata state, valid exit codes, and unchanged class mapping. Verify no detail reads occur on the ordinary non-detailed path through observable command behavior or a controlled fixture, not source inspection. Update hardcoded `schema_version == 8` assertions in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_review_staleness_advisory.py` to match `attention.SCHEMA_VERSION` (or the bumped version) so no existing test regresses.
  - Execution state: performed

- [x] E-04 Amend specification `73wub-pof77`, record the spec amendment note, and update `docs/cli-output-contract.md`.
  - Depends on: E-01, E-02
  - Expected outcome: Amend `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md#8.3 Output contract (versioned API)` and `#8.8 Output safety and the agent trust boundary` to document the bumped `schema_version`, optional `review_context` schema, `unknown`/`disabled` condition states, bounded presentation truncation rule (distinct from Section 8.8's metadata-field validation rule, never failing `aw attention --check`), and unchanged pure classification (`mapping_version: 1`). Record the amendment in `.aw/records/meta/73wub-pof77.jsonl` via `aw specs note 73wub-pof77 --message "..."` (never hand-editing the metadata log). Update `docs/cli-output-contract.md` (with zero em or en dashes) to explain `ready` class versus review readiness and show how to inspect a `no-go` plan using `--details` and `aw ipd recheck-readiness <id6>`. The amendment is declared in `scope_paths` because it extends the published output contract; it does not change review or approval policy.
  - Execution state: performed

- [x] E-05 Run targeted behavioral tests, static type checks, the repository core suite, record and leak checks, and commit path-scoped.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All named validation commands (`mypy` on `agent_workflows/attention.py` and `agent_workflows/cli.py`, targeted pytest suites including the three updated `schema_version` test files, bare `python3 -m pytest`, `aw check all --agent`, `aw check meta --agent`, `aw attention --check --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition --agent` on `99rup-tof18`) complete with actual output and exit statuses captured, any pre-existing unrelated failure is identified rather than called a pass, and one path-scoped commit lands via `aw commit 99rup-tof18 -- <paths>` touching only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/99rup-tof18.jsonl`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/attention_contract.py::_PLANS_MAP` maps `reviewed` to `ready`; this category is not execution authorization. Implemented specification `73wub-pof77` requires the class mapping to depend only on tree and native status.
- `agent_workflows/attention.py::SCHEMA_VERSION` is currently `8` (`MAPPING_VERSION = 1`); `agent_workflows/attention.py::render_table` already has a Readiness column; `--details` (`--desc`, `-desc` in `agent_workflows/cli.py`) currently shows a description; `agent_workflows/attention.py::_render_item_row` renders both board items and `## release-blockers`. `agent_workflows/result_types.py::CommandResult.to_agent_record` omits arbitrary `data` even in verbose mode and runs `sanitize_evidence_item` on `evidence` in compact mode, so agent review context needs explicit `Evidence` entries.
- `agent_workflows/plan_readiness.py::recheck_conditions` checks blocking questions, gating findings, and verdicts, and returns refusals on missing data or terminal disposition; its dry-run result is not an approval decision. `agent_workflows/config.py::findings_gate_threshold` and `agent_workflows/review_findings.py::subject_review_records` allow distinguishing a disabled gate (`"off"`) or absent review file from an empty gating-blocks tuple. Research `78vew-rik42` records the observed behavior and access limits.
- Three existing test files outside `tests/test_attention.py` currently hardcode `schema_version == 8`: `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_review_staleness_advisory.py`.
- User-facing prose in `docs/cli-output-contract.md` and CLI `--help` text must carry zero em or en dashes (`AGENTS.md`). Behavioral tests must exercise outputs and side effects, not inspect source code (GUIDING_PRINCIPLES P16).

## Findings

| Id | Finding | Evidence | Action |
|---|---|---|---|
| F-01 | A `ready`-class plan can have `no-go` readiness. | `agent_workflows/attention_contract.py::_PLANS_MAP` and `agent_workflows/attention.py::_item_from_state` | Keep both concepts and expose review context on request via `--details`. |
| F-02 | Default `--details` output does not explain a review rejection. | `agent_workflows/attention.py::render_table`, `render_board`, `_render_item_row`, `render_json` | Add a bounded detailed review-context view, not a new lifecycle class. |
| F-03 | A negative verdict cannot be cleared by rechecking alone, and `subject_gating_blocks` returns empty for missing review, disabled gate, and lookup errors alike. | `agent_workflows/plan_readiness.py::recheck_conditions`, `agent_workflows/review_findings.py::subject_gating_blocks` | Recommend read-only inspection and fresh review, and distinguish `unknown`/`disabled` via `findings_gate_threshold` and `subject_review_records`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Select[Select attention items] --> Details{Details requested?}
    Details -->|No| Existing[Render existing view]
    Details -->|Yes| Check{Visible plan has no-go readiness?}
    Check -->|No| Empty[Render without review context]
    Check -->|Yes| Read[Read verdict, conditions, gate status]
    Read --> Render[Render bounded review context]
```

Run enrichment after filtering so unrelated artifacts do not require review-record reads. Use one context representation across surfaces. A recheck refusal is evidence about the recheck, not a verdict that the plan is approved or executable.

For `--format json --details` and `--json --details`, the `review_context` object has `version: 1`, `verdict` (string or null), `conditions` (the three recheck codes in their existing order), `refusals` (a list of strings), `stale_reasons` (a list of strings), and `inspection_command` (string or null; `null` when no id exists or a terminal-disposition refusal applies). Each condition has `code`, `state` (`holding`, `clear`, `unknown`, or `disabled`), and `reason`. A condition is `clear` only when its source was successfully evaluated; the findings condition is `unknown` when the review is absent, lookup fails, or successful lookup cannot be established, and `disabled` when `findings_gate_threshold` returns `"off"`. A malformed typed review is `unknown`, with its parse problem in the reason. If the entire plan is unreadable, provide all three codes with `unknown` and an explanation. The verbose agent evidence includes the artifact id and this object. The compact count is the number of applicable selected plans.

Treat extracted review text as untrusted. For each new reason and refusal, produce one line of at most 300 characters after neutralizing control characters; include an explicit truncation marker if it exceeds that bound. Limit each list to 20 entries and include an omitted-count marker when needed. Escape Markdown at human rendering and JSON-encode structured output. Do not expose absolute local paths. The specification amendment (`73wub-pof77` `#8.8 Output safety and the agent trust boundary`) must explicitly define this bounded presentation rule for review context, which differs from its existing metadata-field validation rule; do not turn a display truncation into an `aw attention --check` failure or silently truncate.

## Deferred / out of scope (with reason)

- Automated redesign, replacement, and retirement: this plan is read-only.
  - Carrier: 89xag-dey90
- Original-to-replacement split coverage: this plan does not change split behavior.
  - Carrier: 27nik-res48
- A general interactive remediation wizard is not needed to expose the existing evidence.
  - Carrier-Declined: The requested view only reports existing review evidence; no wizard is required for this scope.

## Scope check

- Over-scope: none. Changes are limited to the attention read path, CLI `--details` help text, the new and updated attention/schema-version tests, `docs/cli-output-contract.md`, and the declared specification `73wub-pof77` amendment (with its `aw specs note` log entry).
- Under-scope: none for displaying existing review evidence; semantic plan repair is separate.

## Required tests / validation

Run `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py`, then `python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py tests/test_attended_first_class_and_drain_fixes.py tests/test_discharged_gate_visibility_and_runner.py tests/test_review_staleness_advisory.py`, then bare `python3 -m pytest`. Run `aw check all --agent`, `aw check meta --agent`, `aw attention --check --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition --agent` on this plan. Paste actual output and exit status.

## Spec / documentation sync

- **Implemented spec edit (declared in `scope_paths` in `.aw/records/meta/99rup-tof18.jsonl`)**: amend `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` (`#8.3 Output contract (versioned API)` and `#8.8 Output safety and the agent trust boundary`) because the optional JSON and human output contract changes, and record the amendment via `aw specs note 73wub-pof77`. Preserve its pure status mapping (`mapping_version: 1`) and metadata-field validation rules.
- **Documentation sync**: update `docs/cli-output-contract.md` and `--details` CLI help text in `agent_workflows/cli.py` (zero em or en dashes) to match the actual implementation.

## Open questions

- None. The detailed view is deliberately advisory and does not choose a recovery design.

## Validation and cross-check (verify before reporting done)

Validation states are `pending`, `pass`, `failed`, or `blocked`; mark pass only from observed evidence.

- [x] V-01 validates E-01
  - Required evidence: Paste targeted behavioral test output for selected no-go plans showing verdict, three conditions, refusals, stale reasons, `unknown`/`disabled` and unreadable cases, safe inspection guidance (`null` on terminal plans), companion/local path resolution, CLI `--details` help text (zero em/en dashes), and no mutation. Code path: `attention` enrichment created by E-01.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_attention_review_context.py -vv --tb=short
    tests/test_attention_review_context.py::test_companion_external_records_layout_resolution_and_no_path_leak PASSED [ 10%]
    tests/test_attention_review_context.py::test_unsafe_characters_length_bounds_list_bounds_and_check_clean PASSED [ 20%]
    tests/test_attention_review_context.py::test_release_blocking_nogo_plan_in_markdown_board_and_stale_review PASSED [ 30%]
    tests/test_attention_review_context.py::test_negative_verdict_gating_finding_and_blocking_oq_all_surfaces_and_readonly PASSED [ 40%]
    tests/test_attention_review_context.py::test_selectors_list_modes_and_agent_compact_edge_cases PASSED [ 50%]
    tests/test_attention_review_context.py::test_cli_details_help_text_and_zero_em_en_dashes PASSED [ 60%]
    tests/test_attention_review_context.py::test_legacy_bullet_format_and_legacy_history_review_sources PASSED [ 70%]
    tests/test_attention_review_context.py::test_neutral_verdict_resolved_question_and_clean_typed_review PASSED [ 80%]
    tests/test_attention_review_context.py::test_terminal_nogo_plan_visibility_and_null_inspection_command PASSED [ 90%]
    tests/test_attention_review_context.py::test_missing_malformed_disabled_failed_lookup_and_unreadable_sources PASSED [100%]
    10 passed in 1.20s (exit 0)
    ```
    Verified in `agent_workflows/attention.py` (`_build_review_context`, `_collect_review_contexts`, `_resolve_plan_disk_path`) and `agent_workflows/cli.py` (`--details` help text, 0 em/en dashes): enriches only visible/selected `plans` with `readiness == "no-go"`, distinguishes `disabled` (`findings_gate_threshold == "off"`) and `unknown` (missing/malformed/failed lookup/unreadable), sets `inspection_command: null` on terminal or id-less plans, resolves companion/external records layouts without leaking external paths, and leaves all files byte-identical.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste targeted test output and representative captured table, Markdown board (including `## release-blockers`), `--format json --details`, `--json --details`, and compact/verbose `--agent --details` results demonstrating consistent detailed context, `null` for non-applicable items, the `SCHEMA_VERSION` increment, unchanged `MAPPING_VERSION`, compact count + pointer without stripped structured tokens, and default and list-mode compatibility. Code path: renderers (`render_table`, `render_board`, `_render_item_row`, `render_json`) and agent `Evidence` builder updated by E-02.
  - Observed evidence:
    ```text
    === TABLE (exit=0) ===
    Type     ID       Status   Readiness
    plan     neg001 ◑ reviewed no-go
          title: No-go plan
          review-verdict: REJECT - NEEDS REPLAN
          review-condition: unresolved-blocking-question (holding): an unresolved BLOCKING open question remains (OQ-01: Choose fallback); `unresolved_blocking_questions` -> 1
          review-condition: unresolved-gating-finding (holding): typed review records unresolved gating finding(s): neg001: review finding PR-001 is high/open and unresolved
          review-condition: negative-review-verdict (holding): newest review verdict is REJECT - NEEDS REPLAN; revise or replace the plan and run a new review (applying recheck-readiness cannot substitute for a new review)
          review-refusal: an unresolved BLOCKING open question remains (OQ-01: Choose fallback); `unresolved_blocking_questions` -> 1
          review-refusal: the typed review artifact records an unresolved gating finding: neg001: review finding PR-001 is high/open and unresolved
          review-refusal: the newest review record states a verdict that does not clear this plan; `newest_verdict` -> negative. Record: - 2026-12-11 /plan-review (record_builder): REJECT - NEEDS REPLAN; 1 finding(s)
          review-inspect: aw ipd recheck-readiness neg001
    releases rel001 ◕ planned  -
          summary: Demo release summary
    spec     spc001 ◕ approved -
          title: Demo spec
    3 artifacts shown

    === MARKDOWN BOARD (with release-blockers) (exit=0) ===
    ## release-blockers for 1.0.0 (rel001) (1)
    - [plans] .aw/records/plans/pending/20261211-demo-01-neg001-nogo.ipd.md (reviewed)
          title: No-go plan
          review-verdict: REJECT - NEEDS REPLAN
          review-condition: unresolved-blocking-question (holding): an unresolved BLOCKING open question remains (OQ-01: Choose fallback); `unresolved_blocking_questions` -> 1
          review-condition: unresolved-gating-finding (holding): typed review records unresolved gating finding(s): neg001: review finding PR-001 is high/open and unresolved
          review-condition: negative-review-verdict (holding): newest review verdict is REJECT - NEEDS REPLAN; revise or replace the plan and run a new review (applying recheck-readiness cannot substitute for a new review)
          review-refusal: ...
          review-inspect: aw ipd recheck-readiness neg001

    === JSON (--format json --details and --json --details, exit=0) ===
    "schema_version": 9, "mapping_version": 1, "valid": true
    neg001.review_context = {"version": 1, "verdict": "REJECT - NEEDS REPLAN", "conditions": [...], "refusals": [...], "stale_reasons": [], "inspection_command": "aw ipd recheck-readiness neg001"}
    rel001.review_context = null, spc001.review_context = null

    === AGENT COMPACT (--agent --details, exit=0) ===
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention","review-context-plans:1"],"next":"aw attention --agent --verbose --details"}

    === AGENT VERBOSE (--agent --verbose --details, exit=0) ===
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":[{"key":"attention","value":{"items":3,"drift":0},"status":"clean","detail":""},{"key":"review-context-plans","value":1,"status":"verified","detail":""},{"key":"review-context","value":{"id":"neg001","review_context":{"version":1,"verdict":"REJECT - NEEDS REPLAN",...}},"status":"verified","detail":""}],"next":null}
    ```
    Default (non-`--details`) JSON omits `review_context`, list modes (`-id`, `--paths`, `--filenames`) stay pure with zero review reads, and `SCHEMA_VERSION == 9`, `MAPPING_VERSION == 1`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste output from `python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py tests/test_attended_first_class_and_drain_fixes.py tests/test_discharged_gate_visibility_and_runner.py tests/test_review_staleness_advisory.py` showing 0 failures and identify the passing tests (re-derived at execution time) for each case listed in E-03. Paste representative captured output showing safe rendering and unchanged records. Code path: the tests written and updated by E-03.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py tests/test_attended_first_class_and_drain_fixes.py tests/test_discharged_gate_visibility_and_runner.py tests/test_review_staleness_advisory.py
    ........................................................................ [ 36%]
    ........................................................................ [ 73%]
    ...................................................                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    195 passed in 9.54s (exit 0)
    ```
    Case-to-test mapping in `tests/test_attention_review_context.py` (10 passed):
    - Negative verdict + gating finding + blocking OQ + all surfaces (`table`, Markdown board, `--format json --details`, `--json --details`, `--desc`/`-desc`, compact/verbose `--agent --details`) + no reads without `--details` + read-only snapshot equality: `test_negative_verdict_gating_finding_and_blocking_oq_all_surfaces_and_readonly`.
    - Neutral verdict + resolved question + clean typed review: `test_neutral_verdict_resolved_question_and_clean_typed_review`.
    - Missing review, malformed review, disabled gate (`"off"`), failed `subject_review_records`/`subject_gating_blocks` lookups, unreadable plan: `test_missing_malformed_disabled_failed_lookup_and_unreadable_sources`.
    - Terminal `no-go` plan (`inspection_command=null`, hidden when not visible) and non-plan/non-`no-go` records: `test_terminal_nogo_plan_visibility_and_null_inspection_command` and `test_negative_verdict_gating_finding_and_blocking_oq_all_surfaces_and_readonly`.
    - Stale reviews + release-blocking `no-go` plan under `## release-blockers` in Markdown board mode: `test_release_blocking_nogo_plan_in_markdown_board_and_stale_review`.
    - Unsafe control/Markdown characters, 300-char line bound (` ... [truncated]`), 20-entry list bound (`... (N more omitted)`), and clean `aw attention --check`: `test_unsafe_characters_length_bounds_list_bounds_and_check_clean`.
    - Selectors, list modes (`-id`, `--paths`, `--filenames`), compact agent 0-applicable and error-`next` preservation: `test_selectors_list_modes_and_agent_compact_edge_cases`.
    - Legacy bullet-format + migrated legacy-history review sources: `test_legacy_bullet_format_and_legacy_history_review_sources`.
    - Companion external records layout without external path leakage: `test_companion_external_records_layout_resolution_and_no_path_leak`.
    - CLI `--details` help text with zero em/en dashes: `test_cli_details_help_text_and_zero_em_en_dashes`.
    Updated `schema_version` assertions in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_review_staleness_advisory.py` to match `attention.SCHEMA_VERSION` (`9`).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git diff` of `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` and `docs/cli-output-contract.md` showing the versioned optional context, `unknown`/`disabled` behavior, bounded truncation rule, unchanged class mapping, operator explanation (with zero em/en dashes in `docs/cli-output-contract.md`), matching CLI `--details` help, and `aw show 73wub-pof77 --history` showing the amendment note.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md b/.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md
    @@ -184,6 +184,7 @@
     - Schema version 6 (AMENDED 2026-12-08): ...
    +- Schema version 9 (AMENDED 2026-12-21 by plan `99rup-tof18`; extends schema version 7 `plan_role` and schema version 8 `gate_discharged`): when `--details` (or `--desc` / `-desc`) is requested with `--format json` or `--json`, each item in `items` includes an optional `review_context` key. ... Pure attention-class mapping (`mapping_version: 1`) and read-only behavior are unchanged: a `reviewed` plan with `readiness: no-go` remains in class `ready`.
    @@ -237,6 +238,7 @@
    +- **Bounded presentation for opt-in review context (AMENDED 2026-12-21 by plan `99rup-tof18`).** ... bounded to at most 300 characters with an explicit truncation marker (` ... [truncated]`) ... bounded to at most 20 entries, replacing overflow beyond 19 entries with a 20th omitted-count marker (`... (<N> more omitted)`). Bounded presentation truncation in `review_context` is never silent and never turns into an `aw attention --check` failure.

    diff --git a/docs/cli-output-contract.md b/docs/cli-output-contract.md
    @@ -714,9 +714,34 @@
    +  and empty stdout in human and list modes). The attention JSON payload uses `schema_version` 9
    +  (preserving `mapping_version` 1, `plan_role` from schema version 7, and `gate_discharged` from
    +  schema version 8).
    +- **Attention class `ready` versus plan review readiness (`aw attention --details`)**: ...
    ```
    ```diff
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    -        help="Show summary, scope, or description details beneath each item.",
    +        help=(
    +            "Show summary, scope, or description details beneath each item, plus "
    +            "read-only review context (verdict, gating conditions, refusals, stale "
    +            "reasons, and inspection command) for visible no-go plans across human, "
    +            "JSON, and agent views."
    +        ),
    ```
    Em/en dash check: `docs/cli-output-contract.md: em=0 en=0`; `73wub-pof77`: `em=0 en=0`; `cli.py` `--details` help: `em=0 en=0`.
    `aw show 73wub-pof77 --history` tail:
    ```text
    11  2026-12-21T19:44:54.134787+00:00  note  aw specs  Amended Sections 8.3 and 8.8 per plan 99rup-tof18: bumped attention JSON schema_version to 9 with optional --details review_context (version 1, unknown/disabled condition states, bounded 300-char line and 20-entry list presentation rules separate from --check metadata validation, unchanged mapping_version 1).
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual output and exit status for `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py` (0 issues); the targeted pytest run (0 failures); bare `python3 -m pytest` (pass summary with 0 failures); `aw check all --agent`; `aw check meta --agent`; `aw attention --check --agent`; `aw sanitize --agent` (`outcome: clean`, `findings: 0`); this plan's `aw ipd lint --phase pre-transition --agent`; `git status --short`; the `aw commit 99rup-tof18` commit hash; and `git show --stat HEAD` confirming only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/99rup-tof18.jsonl`. Identify any pre-existing unrelated failure rather than reporting it as a pass.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py
    Success: no issues found in 2 source files (exit 0)

    $ python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py tests/test_attended_first_class_and_drain_fixes.py tests/test_discharged_gate_visibility_and_runner.py tests/test_review_staleness_advisory.py
    195 passed in 9.54s (exit 0)

    $ python3 -m pytest
    NOTE: 11768 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3791 passed, 1 skipped, 7 warnings in 23.86s (exit 0)

    $ aw check all --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":54,"findings_by_severity":{"error":0,"warning":1,"info":53},...,"diagnostics":[...,{"location":".aw/records/specs/deferred/20261101-specexecrec-01-34yef-mak44-execution-record.spec.md","rule":"check.gate-ref-discharged"}],"next":"unblock carrier or repoint Gate-Ref '54kat-nex28' to an active blocker; target is currently implemented (done)"}
    (exit 1: 0 errors, 53 info advisories, and 1 pre-existing unrelated warning `check.gate-ref-discharged` on deferred spec `34yef-mak44` whose gate target `54kat-nex28` is already implemented; NOT introduced by 99rup-tof18 and NOT reported as clean)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4139,"counts_by_rule":{},"not_applicable":[]} (exit 0)

    $ aw attention --check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null} (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12491,"findings":0,"evidence":["leak-scan"],"next":null} (exit 0)

    $ aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261211-revattention-01-99rup-tof18-expose-review-context-for-plans-in-attention.ipd.md
    {"schema":"aw.agent/v1","kind":"result","cmd":"ipd lint","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":2,"findings_by_severity":{"error":0,"warning":0,"info":2},"evidence":["plans-lint"],"diagnostics":[{"location":".aw/records/plans/pending/20261211-revattention-01-99rup-tof18-expose-review-context-for-plans-in-attention.ipd.md","rule":"IPD-Z603"},{"location":".aw/records/plans/pending/20261211-revattention-01-99rup-tof18-expose-review-context-for-plans-in-attention.ipd.md","rule":"check.ipd-carrier-finished-unverified"}],"next":null} (exit 0)

    $ git status --short (pre-commit; exact 10 declared scope_paths + this plan file)
     M .aw/records/meta/73wub-pof77.jsonl
     M .aw/records/plans/pending/20261211-revattention-01-99rup-tof18-expose-review-context-for-plans-in-attention.ipd.md
     M .aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md
     M agent_workflows/attention.py
     M agent_workflows/cli.py
     M docs/cli-output-contract.md
     M tests/test_attended_first_class_and_drain_fixes.py
     M tests/test_attention.py
     M tests/test_discharged_gate_visibility_and_runner.py
     M tests/test_review_staleness_advisory.py
    ?? tests/test_attention_review_context.py
    ```
    The resulting path-scoped `aw commit 99rup-tof18` commit hash and `git show --stat HEAD` are recorded in the execution report and JSON outcome because a single commit cannot contain its own SHA-1 hash.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after review and human approval (`status: approved` in `aw show 99rup-tof18`) or an authorized automated clear (`status: auto-approved`). Open questions: none open. Note for unattended runner execution: this plan declares implemented specification `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` in `scope_paths` (`.aw/records/meta/99rup-tof18.jsonl`), so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 99rup-tof18`): the ten declared work files plus this plan (and, implicitly, `.aw/records/meta/99rup-tof18.jsonl`); justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste actual validation output for every `V-*` item; never claim that an unrun check passed. Commit only task-owned paths using `aw commit 99rup-tof18 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, fill `E-*` and `V-*`, commit, and stop so the runner runs `aw ipd finalize`; in a standalone session, use `aw ipd begin` and, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 99rup-tof18 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
