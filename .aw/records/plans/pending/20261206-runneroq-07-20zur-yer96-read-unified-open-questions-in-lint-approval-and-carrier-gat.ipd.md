---
id: 20zur-yer96
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/20zur-yer96.jsonl; use `aw show 20zur-yer96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Read unified open questions in lint, approval, and carrier gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make every repository gate that reads open questions see both formats (spec `95cah-bic45` R-06): structured `v2` questions in the artifact's metadata log (child `95dor-gud91`) and grandfathered `legacy` Markdown `## Open questions` entries. Today each gate parses Markdown only, so a blocking `v2` question would not stop an approval, a `v2` escalation would not satisfy `check.review-finding-unescalated`, and a `v2` deferral would not be checked for a carrier. This child adds one adapter that returns both formats in the shape the gates already consume, and moves each gate onto it: `ipd_lint.check_open_questions`, `plan_readiness.approval_refusals` (which gates `aw ipd set approved` and `aw specs set approved`), `plan_readiness.recheck_conditions`, `aw specs check`, `check.review-finding-unescalated`, `check.ipd-uncarried-obligation`, and `aw ipd recheck-readiness --stale-findings`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The adapter

- [ ] E-01 Add `open_questions.unified_open_questions(repo_root, artifact_path, text, *, project_context=None)` to `agent_workflows/open_questions.py` (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - It returns a list of dicts in the shape `ipd_lint.parse(...).open_questions` produces today (`id`, `line`, `Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`, `Finding`, `Carrier`, `Carrier-Evidence`, `Carrier-Declined`), plus `format` (`"v2"` or `"legacy"`) and `heading`.
    - `legacy` entries come from the existing Markdown parse of `text`. `v2` entries come from the artifact's replayed `State.open_questions` and, for the fields the compact state does not hold (`owner`, `finding_ids`, `carrier*`, the last resolution text), from `open_questions.load_question`. `Blocking` is `yes`/`no`, `Status` is the `v2` status, `Finding` is `", ".join(finding_ids)`, `Carrier` is `", ".join(carrier)`, and `line` is `"0"`.
    - A `v2` entry replaces a `legacy` entry with the same `qid`, matching the `open_questions` table rule (child `93gim-xeb44`).
    - When the artifact has no metadata log (a fixture or a pre-migration repository), the function returns the legacy entries only and never raises.
  - Execution state: pending

### Task group 2: Move the gates

- [ ] E-02 Move `ipd_lint.check_open_questions` and `aw specs check` onto the adapter (`95cah-bic45` R-06).
  - Depends on: E-01
  - Expected outcome:
    - `ipd_lint.lint_file` passes the adapter's list to `check_open_questions` when a repository root is known, so a `v2` question lacking `owner`, or an unresolved blocking `v2` question at a checkpoint phase, yields the same diagnostic (code and message) as the Markdown form. Diagnostics for `v2` entries name the `qid` and the metadata log path instead of a line number.
    - `aw specs check` (`specs.run_check`) adds, for each spec, the `v2` validity diagnostics from `question_schema` (the same checks `aw oq check` runs) and the blocking-question rules `ipd_lint.check_open_questions` applies, so a malformed or ownerless blocking `v2` question on a spec is reported.
  - Execution state: pending
- [ ] E-03 Move `plan_readiness` onto the adapter: `plan_readiness.approval_refusals`, `plan_readiness.is_plan_review_approved`, and `plan_readiness.recheck_conditions` (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - A new `plan_readiness.unresolved_blocking_questions(repo_root, path, text)` returns the ids and headings of unresolved blocking questions from the adapter. `has_unresolved_blocking_question(text)` keeps its text-only signature and fail-closed rule for callers without a repository.
    - `approval_refusals` refuses when the new function returns any entry, names each `qid` and heading in the message, and still skips this refusal when `allow_open_questions=True`, so `aw ipd set approved --allow-open-questions` and `aw specs set approved --allow-open-questions` behave as before.
    - `is_plan_review_approved` and `recheck_conditions` use the same function, so a blocking `v2` question blocks auto-approval and appears in the recheck report.
  - Execution state: pending
- [ ] E-04 Move the finding-escalation and carrier gates onto the adapter: `check_engine.evaluate_review_finding_escalation`, the two `check_engine._question_obligations` callers, `review_findings.stale_escalated_findings`, and `readiness_recheck._run_stale_findings` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - `check.review-finding-unescalated` treats a blocking `v2` question whose `finding_ids` include a finding id as an escalation of that finding, through the unchanged `check_engine._blocking_escalated_finding_ids` (which reads `Finding`).
    - `check.ipd-uncarried-obligation` and `check.ipd-carrier-finished-unverified` read `Carrier`, `Carrier-Evidence`, and `Carrier-Declined` of open or deferred `v2` questions through the unchanged `_question_obligations`.
    - `review_findings._resolved_escalated_questions` reads the adapter when the caller supplies a repository root, so `aw ipd recheck-readiness --stale-findings` reports a finding as stale once its `v2` escalation question is resolved, and not before.
    - When an artifact holds only legacy questions, every gate's output is byte-identical to the output before this child (checked by running the gates over this repository before and after, see the V-item).
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_open_questions_gates.py` (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - Tests build temporary repositories, add `v2` questions with `open_questions.add_question`, and drive `aw ipd lint`, `aw ipd set approved` (with and without `--allow-open-questions`), `aw specs set approved`, `aw specs check`, `aw check` (the two rules), and `aw ipd recheck-readiness --stale-findings` through the CLI, asserting exit codes and diagnostic text.
    - Each gate is tested on a plan and on a spec where the gate applies to specs, and on a backlog item for the adapter itself.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `ipd_lint.parse(text).open_questions` returns dicts keyed by the Markdown field names (`Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`, `Finding`, `Carrier`, ...) plus `id` and `line`. `ipd_lint.check_open_questions(doc)` reads them through `ipd_schema.open_question_error`.
- `ipd_schema.OQ_FIELDS` lists the recognized question fields, including `Finding`, `Carrier`, `Carrier-Evidence`, and `Carrier-Declined`, which gates match structurally and never from prose.
- `plan_readiness.has_unresolved_blocking_question(text)` is used by `is_plan_review_approved`, `approval_refusals`, `_blocking_question_ids`, and `recheck_conditions`. `approval_refusals` is "THE ONE PREDICATE EVERY APPROVAL SURFACE CONSUMES" for `status_set.validate_transition_allowed` and `specs.run_set`.
- `check_engine.evaluate_review_finding_escalation(..., open_questions=None, ...)` and the carrier gate already accept an `open_questions` list and parse Markdown only when it is `None`; `check_engine._blocking_escalated_finding_ids` and `_question_obligations` read the dict shape above.
- `review_findings._resolved_escalated_questions(plan_text)` reuses `plan_readiness._open_question_blocks`. `readiness_recheck._run_stale_findings` calls `review_findings`.
- `specs.run_check` calls `specs.validate_spec` per spec file and does not check open questions today.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | Most gates already take an `open_questions` list and fall back to parsing Markdown. | An adapter that returns the same dict shape lets those gates change at the call site only. |
| F-2 | `has_unresolved_blocking_question(text)` has text-only callers that hold no repository root. | Keep it, and add a repository-aware function beside it rather than changing its signature. |
| F-3 | `aw specs check` does not check open questions at all today. | Spec `95cah-bic45` R-06 names it, so E-02 adds the check for specs. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    MD["artifact .md: legacy ## Open questions"] --> AD["open_questions.unified_open_questions"]
    LOG["meta/<id>.jsonl: oq_* events"] --> AD
    AD --> L["ipd_lint.check_open_questions"]
    AD --> SC["specs.run_check"]
    AD --> PR["plan_readiness.approval_refusals / recheck_conditions / is_plan_review_approved"]
    AD --> RF["check.review-finding-unescalated"]
    AD --> CA["check.ipd-uncarried-obligation"]
    AD --> ST["review_findings.stale_escalated_findings -> recheck-readiness --stale-findings"]
```

1. Add the adapter (E-01).
2. Move lint and specs check (E-02).
3. Move the readiness and approval gate (E-03).
4. Move the escalation and carrier gates (E-04).
5. Add the gate tests (E-05).

## Deferred / out of scope (with reason)

- Runner preflight reading `v2` questions is owned by child `38mas-yip75`.
  - Carrier: 38mas-yip75
- `aw check meta` validation of `oq_*` events is already provided by the loader changes of child `95dor-gud91`, because `aw check meta` replays every log through `artifact_meta.validate_event`.
  - Carrier: 95dor-gud91

## Scope check

- Over-scope: none.
- Under-scope: none. Every gate named in spec `95cah-bic45` R-06 is covered; `aw check meta` is covered by child `95dor-gud91` as noted above.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_plan_readiness_recheck.py tests/test_ipd_lint.py tests/test_specs_set_gate_parity.py`
- `python3 -m mypy agent_workflows/open_questions.py agent_workflows/plan_readiness.py agent_workflows/ipd_lint.py agent_workflows/specs.py agent_workflows/check_engine.py agent_workflows/review_findings.py agent_workflows/readiness_recheck.py`
- `aw check` and `aw specs check` on this repository, before and after the change, with identical output
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-06 as written.

## Open questions

### OQ-01: Should the text-only `has_unresolved_blocking_question` also read metadata logs?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. It has callers that hold only text, and reading a log needs a repository root and an artifact id. A separate repository-aware function keeps the old contract and lets every gate named by spec `95cah-bic45` R-06 move to the unified read. RESOLVED 2026-12-06 by evidence: `plan_readiness.has_unresolved_blocking_question` signature and its callers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (unified read). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py` output showing passing adapter tests for a plan, a spec, and a backlog item holding both formats: the expected entries and fields, `v2` replacing `legacy` on a shared `qid`, and legacy-only output for an artifact with no metadata log.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (lint and specs check). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_ipd_lint.py` output showing passing tests that `aw ipd lint` reports an ownerless `v2` question with the same diagnostic code as the Markdown form, naming the `qid` and the metadata log path; that an unresolved blocking `v2` question fails `aw ipd lint --phase pre-execution`; and that `aw specs check` reports a malformed and an ownerless blocking `v2` question on a spec.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (approval gate). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_specs_set_gate_parity.py tests/test_plan_readiness_recheck.py` output showing passing tests that `aw ipd set approved` and `aw specs set approved` refuse with a message naming the blocking `v2` `qid` and heading; that both succeed with `--allow-open-questions`; that both succeed once the question is resolved with `aw oq resolve` or `open_questions.resolve_question`; and that `recheck_conditions` lists the blocking `v2` question.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (escalation and carrier gates). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py` output showing passing tests that a blocking `v2` question with `finding_ids: ["F-3"]` satisfies `check.review-finding-unescalated` for F-3; that a deferred `v2` question with no carrier fields raises `check.ipd-uncarried-obligation`; and that `aw ipd recheck-readiness --stale-findings` reports F-3 stale only after the question is resolved. Also paste `aw check` and `aw specs check` output on this repository captured before and after the change, together with a `diff` of the two captures that prints nothing.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for the adapter (E-01), lint and specs check (E-02), the approval gate (E-03), and the escalation and carrier gates (E-04). Paste `python3 -m mypy` on `open_questions.py`, `plan_readiness.py`, `ipd_lint.py`, `specs.py`, `check_engine.py`, `review_findings.py`, and `readiness_recheck.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The gates share one adapter and must move together, or one approval surface would see `v2` questions while another would not.

Execute only after human approval and after child `93gim-xeb44` reaches `executed` (`item_dependencies: executed:93gim-xeb44`). Scope fence (declared in `.aw/records/meta/20zur-yer96.jsonl`): `agent_workflows/open_questions.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/specs.py`, `agent_workflows/check_engine.py`, `agent_workflows/readiness_recheck.py`, `agent_workflows/review_findings.py`, `tests/test_open_questions_gates.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 20zur-yer96 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 20zur-yer96 --actor <agent/model> --message <summary> --apply` after every validation item passes.
