---
id: 99rup-tof18
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/99rup-tof18.jsonl; use `aw show 99rup-tof18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Expose review context for plans in attention

> Write and proofread this plan per `.aw/system/workflows/technical-writing/technical-writing.md`.

## Goal

Let an operator see why a plan with review readiness `no-go` needs attention without changing its status or the meaning of `ready`. Add the same opt-in review context to human, JSON, and agent attention views when `--details` (or its `--desc`/`-desc` aliases) is requested.

## Detailed Implementation Checklist (TODO)

Execution state is `pending` until the action is performed; validation is separate.

### Task group 1: Read and render review context

- [ ] E-01 Add opt-in review context enrichment to `agent_workflows/attention.py` and update the `--details` help text in `agent_workflows/cli.py` (with zero em or en dashes in user-facing CLI text).
  - Depends on: none
  - Expected outcome: After selection, enrich only applicable plans (`tree == "plans"` and `readiness == "no-go"`) that are visible on the active surface (`_is_item_visible` for human board/table views; selected `items` for JSON and agent views), and only when `--details` (or `--desc`/`-desc`) is present. Resolve each plan's on-disk path through the active `meta_ctx` / records root already used by `agent_workflows/attention.py` (falling back to `repo_root / item.path` only for local storage) so companion and external records layouts work identically. Reuse `agent_workflows/plan_readiness.py::recheck_conditions` and `agent_workflows/plan_readiness.py::_read_readiness_and_review`; do not write records. Capture the newest verdict token or `null`, the three stable condition codes and their `holds` values and reasons, and recheck refusals. A missing typed review, a disabled findings gate, and a failed review lookup are not evidence that findings were resolved: `agent_workflows/review_findings.py::subject_gating_blocks` can return an empty tuple for all three. Check `agent_workflows/config.py::findings_gate_threshold` (`"off"` -> `disabled`) and `agent_workflows/review_findings.py::subject_review_records` (missing review or lookup exception -> `unknown`) independently so those situations present `disabled` or `unknown`, never `clear`. If lookup cannot distinguish cases without changing a predicate contract, conservatively report `unknown` instead of asserting clearance. If any source cannot be read or interpreted, report `unknown` and a reason. Include the existing `review_stale` reasons (`Item.review_stale`) and a conservative read-only inspection command, `aw ipd recheck-readiness <id6>`, when an id exists on a non-terminal plan (`null` when no id exists or when a terminal-disposition refusal applies). For a negative verdict, state that revision or replacement and a new review are needed; never recommend applying a recheck as a substitute for review. Escape untrusted text, bound its rendered length, and use repository-relative paths.
  - Execution state: pending

- [ ] E-02 Render the review context consistently in detailed human, JSON, and agent output in `agent_workflows/attention.py`.
  - Depends on: E-01
  - Expected outcome: `--details` appends bounded review context beneath each applicable row in `agent_workflows/attention.py::render_table`, `agent_workflows/attention.py::render_board`, and `agent_workflows/attention.py::_render_item_row` (so `## release-blockers` rows in Markdown board mode also render review context). Both `--format json --details` and `--json --details` pass `details=True` into `agent_workflows/attention.py::render_json`, adding `review_context` to each item (`null` for non-applicable items and the versioned object defined below for applicable plans); increment `agent_workflows/attention.py::SCHEMA_VERSION` once from its execution-time value (currently `8` -> `9`) and leave `agent_workflows/attention.py::MAPPING_VERSION` (`1`) unchanged. Under `--agent --verbose --details`, include the selected per-plan `{"id": <id>, "review_context": <obj>}` objects as structured `Evidence` (omitted from the compact `Evidence` list so `agent_workflows/result_types.py::CommandResult.to_agent_record` does not emit redundant stripped tokens); under compact `--agent --details`, emit a scalar `Evidence` count of applicable selected plans and a safe `next` pointer to `aw attention --agent --verbose --details` (without overriding an existing error `next` or inventing diagnostic failures). Without `--details`, omit `review_context` and preserve existing fields and rendering apart from the `SCHEMA_VERSION` bump. Preserve selection, list-only modes (`-id`, `--paths`, `--filenames`), validity, exit codes, classification, and read-only behavior.
  - Execution state: pending

- [ ] E-03 Add behavioral tests for the detailed views and safety boundaries in `tests/test_attention_review_context.py`, update hardcoded `schema_version` assertions affected by the `SCHEMA_VERSION` bump, and extend `tests/test_attention.py` as needed.
  - Depends on: E-01, E-02
  - Expected outcome: Real temporary records in `tests/test_attention_review_context.py` exercise: a reviewed negative verdict with a gating finding and blocking question; a neutral verdict with a resolved question; missing and malformed review data; disabled and failed findings lookups; terminal `no-go` and non-plan records; stale reviews; release-blocking `no-go` plans in Markdown board mode; unsafe control/Markdown characters and over-length text (300-char line bound and 20-entry list bound with explicit markers); selectors; table, Markdown board, `--format json --details`, `--json --details`, and verbose and compact `--agent --details` output; legacy and metadata-log review sources. Assert actual output, schema version, read-only file and metadata state, valid exit codes, and unchanged class mapping. Verify no detail reads occur on the ordinary non-detailed path through observable command behavior or a controlled fixture, not source inspection. Update hardcoded `schema_version == 8` assertions in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_discharged_gate_visibility_and_runner.py`, and `tests/test_review_staleness_advisory.py` to match `attention.SCHEMA_VERSION` (or the bumped version) so no existing test regresses.
  - Execution state: pending

- [ ] E-04 Amend specification `73wub-pof77`, record the spec amendment note, and update `docs/cli-output-contract.md`.
  - Depends on: E-01, E-02
  - Expected outcome: Amend `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md#8.3 Output contract (versioned API)` and `#8.8 Output safety and the agent trust boundary` to document the bumped `schema_version`, optional `review_context` schema, `unknown`/`disabled` condition states, bounded presentation truncation rule (distinct from Section 8.8's metadata-field validation rule, never failing `aw attention --check`), and unchanged pure classification (`mapping_version: 1`). Record the amendment in `.aw/records/meta/73wub-pof77.jsonl` via `aw specs note 73wub-pof77 --message "..."` (never hand-editing the metadata log). Update `docs/cli-output-contract.md` (with zero em or en dashes) to explain `ready` class versus review readiness and show how to inspect a `no-go` plan using `--details` and `aw ipd recheck-readiness <id6>`. The amendment is declared in `scope_paths` because it extends the published output contract; it does not change review or approval policy.
  - Execution state: pending

- [ ] E-05 Run targeted behavioral tests, static type checks, the repository core suite, record and leak checks, and commit path-scoped.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All named validation commands (`mypy` on `agent_workflows/attention.py` and `agent_workflows/cli.py`, targeted pytest suites including the three updated `schema_version` test files, bare `python3 -m pytest`, `aw check all --agent`, `aw check meta --agent`, `aw attention --check --agent`, `aw sanitize --agent`, and `aw ipd lint --phase pre-transition --agent` on `99rup-tof18`) complete with actual output and exit statuses captured, any pre-existing unrelated failure is identified rather than called a pass, and one path-scoped commit lands via `aw commit 99rup-tof18 -- <paths>` touching only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/99rup-tof18.jsonl`.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: Paste targeted behavioral test output for selected no-go plans showing verdict, three conditions, refusals, stale reasons, `unknown`/`disabled` and unreadable cases, safe inspection guidance (`null` on terminal plans), companion/local path resolution, CLI `--details` help text (zero em/en dashes), and no mutation. Code path: `attention` enrichment created by E-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste targeted test output and representative captured table, Markdown board (including `## release-blockers`), `--format json --details`, `--json --details`, and compact/verbose `--agent --details` results demonstrating consistent detailed context, `null` for non-applicable items, the `SCHEMA_VERSION` increment, unchanged `MAPPING_VERSION`, compact count + pointer without stripped structured tokens, and default and list-mode compatibility. Code path: renderers (`render_table`, `render_board`, `_render_item_row`, `render_json`) and agent `Evidence` builder updated by E-02.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste output from `python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py tests/test_attended_first_class_and_drain_fixes.py tests/test_discharged_gate_visibility_and_runner.py tests/test_review_staleness_advisory.py` showing 0 failures and identify the passing tests (re-derived at execution time) for each case listed in E-03. Paste representative captured output showing safe rendering and unchanged records. Code path: the tests written and updated by E-03.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff` of `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` and `docs/cli-output-contract.md` showing the versioned optional context, `unknown`/`disabled` behavior, bounded truncation rule, unchanged class mapping, operator explanation (with zero em/en dashes in `docs/cli-output-contract.md`), matching CLI `--details` help, and `aw show 73wub-pof77 --history` showing the amendment note.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual output and exit status for `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py` (0 issues); the targeted pytest run (0 failures); bare `python3 -m pytest` (pass summary with 0 failures); `aw check all --agent`; `aw check meta --agent`; `aw attention --check --agent`; `aw sanitize --agent` (`outcome: clean`, `findings: 0`); this plan's `aw ipd lint --phase pre-transition --agent`; `git status --short`; the `aw commit 99rup-tof18` commit hash; and `git show --stat HEAD` confirming only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/99rup-tof18.jsonl`. Identify any pre-existing unrelated failure rather than reporting it as a pass.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after review and human approval (`status: approved` in `aw show 99rup-tof18`) or an authorized automated clear (`status: auto-approved`). Open questions: none open. Note for unattended runner execution: this plan declares implemented specification `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` in `scope_paths` (`.aw/records/meta/99rup-tof18.jsonl`), so unattended execution requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 99rup-tof18`): the ten declared work files plus this plan (and, implicitly, `.aw/records/meta/99rup-tof18.jsonl`); justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste actual validation output for every `V-*` item; never claim that an unrun check passed. Commit only task-owned paths using `aw commit 99rup-tof18 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, fill `E-*` and `V-*`, commit, and stop so the runner runs `aw ipd finalize`; in a standalone session, use `aw ipd begin` and, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 99rup-tof18 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
