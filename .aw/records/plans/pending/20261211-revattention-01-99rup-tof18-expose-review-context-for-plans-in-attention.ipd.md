---
id: 99rup-tof18
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99rup-tof18.jsonl; use `aw show 99rup-tof18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Expose review context for plans in attention

> Write and proofread this plan per `.aw/system/workflows/technical-writing/technical-writing.md`.

## Goal

Let an operator see why a plan with review readiness `no-go` needs attention without changing its status or the meaning of `ready`. Add the same opt-in context to human and machine-readable attention views.

## Detailed Implementation Checklist (TODO)

Execution state is `pending` until the action is performed; validation is separate.

### Task group 1: Read and render review context

- [ ] E-01 Add opt-in review context to `agent_workflows/attention.py` and expose it on the existing `--details` option in `agent_workflows/cli.py`.
  - Depends on: none
  - Expected outcome: After selection, enrich only visible plans whose readiness is `no-go`, and only when `--details` is present. Reuse `plan_readiness.recheck_conditions` and the log-aware `_read_readiness_and_review` reader; do not write records. Capture the newest verdict token or `null`, the three stable condition codes and their `holds` values and reasons, and recheck refusals. A missing typed review, a disabled findings gate, and a failed review lookup are not evidence that findings were resolved: `review_findings.subject_gating_blocks` can return an empty tuple for all three. Identify those situations independently and present `unknown` or `disabled`, not a cleared condition. If the lookup cannot distinguish the cases without changing its contract, conservatively report `unknown` instead of asserting clearance. If any source cannot be read or interpreted, report `unknown` and a reason. Include the existing stale-review reasons and a conservative read-only inspection command, `aw ipd recheck-readiness <id6>`, where an id exists. For a negative verdict, say that revision or replacement and a new review are needed; never recommend applying a recheck as a substitute for review. Escape untrusted text, bound its rendered length, and use repository-relative paths.
  - Execution state: pending

- [ ] E-02 Render the context consistently in detailed human, JSON, and agent output.
  - Depends on: E-01
  - Expected outcome: `--details` appends context beneath the selected row in both table and Markdown board. `--format json --details` adds `review_context` to each item, using `null` for non-applicable items and the versioned object defined below for applicable plans; increment the attention JSON schema version once from its execution-time value and leave `mapping_version` unchanged. `--agent --verbose --details` includes the same selected per-plan objects as structured evidence; compact `--agent --details` includes a scalar count and a safe pointer to verbose output, without inventing diagnostic failures. Without `--details`, preserve existing fields and rendering apart from the schema version bump. Preserve selection, list-only modes, validity, exit codes, classification, and read-only behavior.
  - Execution state: pending

- [ ] E-03 Add behavioral tests for the detailed views and safety boundaries in `tests/test_attention_review_context.py` and extend existing attention tests as needed.
  - Depends on: E-01, E-02
  - Expected outcome: Real temporary records exercise a reviewed negative verdict with a gating finding and blocking question; a neutral verdict with a resolved question; missing and malformed review data; disabled and failed findings lookups; terminal and non-plan records; stale reviews; unsafe and over-length text; selectors; table, Markdown, JSON, and verbose and compact agent output. Assert actual output, schema, read-only file and metadata state, valid exit codes, and unchanged class mapping. Exercise legacy and metadata-log review sources. Verify no detail reads occur on the ordinary non-detailed path through observable command behavior or a controlled fixture, not source inspection.
  - Execution state: pending

- [ ] E-04 Amend the attention specification and output documentation to describe the opt-in review context.
  - Depends on: E-01, E-02
  - Expected outcome: `.aw/records/specs/implemented/20260808-awattention-01-73wub-pof77-attention-registry-and-cross-tree-status.spec.md` describes the additive schema version, detailed surfaces, unknown values, and unchanged pure classification. `docs/cli-output-contract.md` explains `ready` versus readiness and shows how to inspect a no-go plan. Update CLI help for `--details` in E-01. The amendment is declared because it changes the published output contract; it does not change review or approval policy.
  - Execution state: pending

- [ ] E-05 Run targeted behavioral tests, the repository core suite, and record checks.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All named validation commands complete successfully, with their actual output captured. Any pre-existing failure is identified rather than called a pass.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `attention_contract._PLANS_MAP` maps `reviewed` to `ready`; this category is not execution authorization. The implemented attention specification `73wub-pof77` requires the class mapping to depend only on tree and native status.
- `attention.render_json` currently emits schema version 8; `attention.render_table` already has a Readiness column; `--details` currently shows a description. `result_types.CommandResult.to_agent_record` omits arbitrary data even in verbose mode, so agent context needs explicit evidence.
- `plan_readiness.recheck_conditions` checks questions, gating findings, and verdicts. It may refuse on missing data or terminal disposition. Its dry-run result is not an approval decision. Research `78vew-rik42` records the observed behavior and access limits.
- Behavioral tests must exercise outputs and side effects, not inspect source code. `aw ipd sync` owns execution and validation identifiers.

## Findings

| Finding | Evidence | Action |
|---|---|---|
| A ready-class plan can have `no-go` readiness. | `attention_contract._PLANS_MAP` and `attention._item_from_state` | Keep both concepts and expose review context on request. |
| Default details do not explain a rejection. | `attention.render_table`, `attention.render_board`, `attention.render_json` | Add a bounded detailed view, not a new lifecycle class. |
| A negative verdict cannot be cleared by rechecking alone. | `plan_readiness.recheck_conditions` | Recommend inspection and a fresh review, not an unsafe clearance. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Select[Select attention items] --> Details{Details requested?}
    Details -->|No| Existing[Render existing view]
    Details -->|Yes| Check{Plan has no-go readiness?}
    Check -->|No| Empty[Render without review context]
    Check -->|Yes| Read[Read verdict and recheck conditions]
    Read --> Render[Render bounded review context]
```

Run enrichment after filtering so unrelated artifacts do not require review-record reads. Use one context representation across surfaces. A recheck refusal is evidence about the recheck, not a verdict that the plan is approved or executable.

For `--format json --details`, the `review_context` object has `version: 1`, `verdict` (string or null), `conditions` (the three recheck codes in their existing order), `refusals` (a list of strings), `stale_reasons` (a list of strings), and `inspection_command` (string or null). Each condition has `code`, `state` (`holding`, `clear`, `unknown`, or `disabled`), and `reason`. A condition is `clear` only when its source was successfully evaluated; the findings condition is `unknown` when the review is absent, lookup fails, or successful lookup cannot be established, and `disabled` when the gate is off. A malformed typed review is `unknown`, with its parse problem in the reason. If the entire plan is unreadable, provide all three codes with `unknown` and an explanation. The verbose agent evidence includes the artifact id and this object. The compact count is the number of applicable selected plans.

Treat extracted review text as untrusted. For each new reason and refusal, produce one line of at most 300 characters after neutralizing control characters; include an explicit truncation marker if it exceeds that bound. Limit each list to 20 entries and include an omitted-count marker when needed. Escape Markdown at human rendering and JSON-encode structured output. Do not expose absolute local paths. The specification amendment must explicitly define this bounded presentation rule for review context, which differs from its existing metadata-field validation rule; do not turn a display truncation into an `aw attention --check` failure or silently truncate.

## Deferred / out of scope (with reason)

- Automated redesign, replacement, and retirement: this plan is read-only.
  - Carrier: 89xag-dey90
- Original-to-replacement split coverage: this plan does not change split behavior.
  - Carrier: 27nik-res48
- A general interactive remediation wizard is not needed to expose the existing evidence.
  - Carrier-Declined: The requested view only reports existing review evidence; no wizard is required for this scope.

## Scope check

- Over-scope: none. Changes are limited to the attention read path, its tests, the CLI help, documentation, and the declared specification amendment.
- Under-scope: none for displaying existing review evidence; semantic plan repair is separate.

## Required tests / validation

Run `python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py`, then bare `python3 -m pytest`. Run `aw check all`, `aw check meta`, `aw attention --check`, and `aw ipd lint --phase pre-transition` on this plan. Paste actual output and exit status.

## Spec / documentation sync

Amend implemented specification `73wub-pof77` because the optional JSON and human output contract changes. Preserve its pure status mapping and safety rules. Update `docs/cli-output-contract.md` and CLI help to match the actual implementation.

## Open questions

- None. The detailed view is deliberately advisory and does not choose a recovery design.

## Validation and cross-check (verify before reporting done)

Validation states are `pending`, `pass`, `failed`, or `blocked`; mark pass only from observed evidence.

- [ ] V-01 validates E-01
  - Required evidence: Paste targeted behavioral test output for selected no-go plans showing verdict, three conditions, refusals, stale reasons, unknown and unreadable cases, safe inspection guidance, and no mutation. Code path: `attention` enrichment created by E-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste targeted test output and representative captured table, Markdown, JSON, and agent results demonstrating consistent detailed context, `null` for non-applicable items, the schema version increment, unchanged mapping version, compact pointer, and default and list-mode compatibility. Code path: renderers and agent evidence updated by E-02.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste output from `python3 -m pytest tests/test_attention_review_context.py tests/test_attention.py tests/test_attention_output_safety.py tests/test_attention_contract.py` and identify the tests for each case listed in E-03. Paste representative captured output showing safe rendering and unchanged records. Code path: the tests written by E-03.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the relevant specification and documentation diff showing the versioned optional context, unknown behavior, unchanged class mapping, operator explanation, and matching CLI help.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual output and exit status for `tests/test_attention_review_context.py`, `tests/test_attention.py`, `tests/test_attention_output_safety.py`, and `tests/test_attention_contract.py` in the targeted run; bare `python3 -m pytest`; `aw check all`; `aw check meta`; `aw attention --check`; and this plan's `aw ipd lint --phase pre-transition`. Identify any failure rather than reporting it as a pass.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after review and authorized approval. Stay within declared scope paths; justify any outside change through the lifecycle gate. Paste actual validation output. Commit only task-owned paths using `aw commit 99rup-tof18 -- <paths>`. Do not push. The runner owns begin and finalize in managed lanes; otherwise use `aw ipd begin` and the gated `aw ipd finalize` after all execution and validation items pass.
