---
id: 20zur-yer96
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/20zur-yer96.jsonl; use `aw show 20zur-yer96`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Read unified open questions in lint, approval, and carrier gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make every repository gate that reads open questions see both formats (specification `95cah-bic45` R-06, "Standardized structured open questions and runner prompt format"): structured `v2` questions in the artifact's metadata log (child `95dor-gud91`, metadata-log open-question events) and grandfathered `legacy` Markdown `## Open questions` entries. Today each gate parses Markdown only, so a blocking `v2` question would not stop an approval, a `v2` escalation would not satisfy `check.review-finding-unescalated`, and a `v2` deferral would not be checked for a carrier. This child implementation plan document (IPD) adds one adapter that returns both formats in the shape the gates already consume, and moves each gate onto it: `agent_workflows/ipd_lint.py` (`check_open_questions`, `check_checkpoint`, `_merge_review_escalation`, `_merge_durable_carrier`), `agent_workflows/plan_readiness.py::approval_refusals` (which gates `aw ipd set approved` and `aw specs set approved`), `agent_workflows/plan_readiness.py::is_plan_review_approved`, `agent_workflows/plan_readiness.py::recheck_conditions`, `aw specs check`, `check.review-finding-unescalated`, `check.ipd-uncarried-obligation` (plus `check.ipd-carrier-finished-unverified` and `find_obligations_carried_by`), and `aw ipd recheck-readiness --stale-findings`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: The adapter

- [x] E-01 Add `open_questions.unified_open_questions(repo_root, artifact_path, text, *, artifact_id=None, project_context=None)` to `agent_workflows/open_questions.py` (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - It returns a list of dicts in the shape `agent_workflows/ipd_lint.py::parse(...).open_questions` produces today (`id`, `line`, `Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`, `Finding`, `Carrier`, `Carrier-Evidence`, `Carrier-Declined`), plus `format` (`"v2"` or `"legacy"`), `heading`, and (for `v2`) `source_path` (the repo-relative metadata log path `.aw/records/meta/<id>.jsonl`).
    - `legacy` entries come from `agent_workflows/ipd_lint.py::parse(text).open_questions` (adding `heading` from the parsed heading line and `format: "legacy"` so existing IPD fields and line numbers stay identical); when `ipd_lint.parse` returns no entries and the body is a spec or backlog item containing legacy Markdown open questions (for example numbered `## 10. Open questions` or `### RQ-`), it falls back to `agent_workflows/open_questions.py::parse_legacy_open_questions(text)` (child `93gim-xeb44`, SQLite open-questions index) mapped into the same dict shape with `format: "legacy"`.
    - `v2` entries resolve the artifact ID (from `artifact_id`, `artifact_meta.read_mirror_id6(text)`, or `artifact_meta.resolve`), discover `v2` question identifiers (QIDs) via `agent_workflows/artifact_meta.py::open_question_rows(artifact_id=art_id, fmt="v2", project_context=ctx)` (falling back to `artifact_meta.history` if the cache is unavailable, never relying on `artifact_meta.read(id6)` populating `State.open_questions`), and load each `(state_entry, active_payload, latest_resolution)` via `agent_workflows/open_questions.py::load_question_record(repo_root, art_id, qid, project_context=ctx)` (child `95dor-gud91` E-05). Each `v2` dict sets `Blocking` to `"yes"`/`"no"`, `Status` to `state_entry["status"]`, `Owner` to `active_payload.get("owner") or ""`, `Resolution or deferral rationale` to the non-empty resolution text (`answer`/`reason` when `resolved`, `defer_trigger` when `deferred`, `""` when `open`), `Finding` to `", ".join(active_payload.get("finding_ids") or ())` (preserving original case), `Carrier` to `", ".join(active_payload.get("carrier") or ())`, `Carrier-Evidence` to `active_payload.get("carrier_evidence") or ""`, `Carrier-Declined` to `active_payload.get("carrier_declined") or ""`, `heading` to the first non-empty line of `subject_and_purpose`, `source_path` to the repo-relative log path, and `line` to `"0"`.
    - A `v2` entry replaces a `legacy` entry with the same `qid`, matching the `open_questions` table rule (child `93gim-xeb44`).
    - When the artifact has no metadata log (a fixture or a pre-migration repository) or no `repo_root`, the function returns the legacy entries only and never raises.
  - Execution state: performed

### Task group 2: Move the gates

- [x] E-02 Move `agent_workflows/ipd_lint.py` (all open-question consumers in `lint_file`) and `aw specs check` (`agent_workflows/specs.py::run_check`) onto the adapter (`95cah-bic45` R-06).
  - Depends on: E-01
  - Expected outcome:
    - In `agent_workflows/ipd_lint.py::_lint_file_impl`, when a repository root is known, replace `doc.open_questions` with the list from `open_questions.unified_open_questions(repo_root, path, text, project_context=tracked_ctx)` BEFORE calling `lint_text` (while keeping pure `lint_text` I/O-free). This single wiring updates `check_open_questions`, `check_checkpoint` (`pre-execution` blocking-OQ gate), `_merge_review_escalation`, and `_merge_durable_carrier` together without drift.
    - `ipd_lint.check_open_questions` and `ipd_lint.check_checkpoint` report the same diagnostic code (`IPD-Q501` / `IPD-C701`) and message for a `v2` question lacking `owner` or an unresolved blocking `v2` question, and include the `qid` and `source_path` (the metadata log path) in the message when `format == "v2"` instead of relying on a Markdown line number.
    - `agent_workflows/specs.py::run_check` checks each spec for: (a) malformed `oq_*` metadata-log entries via `agent_workflows/artifact_meta.py::query(id6=spec_id, include_invalid=True)` (reporting `valid == 0` / `defect` as an error `core.Drift` using repo-relative `drift_location`); and (b) for `format == "v2"` open questions ONLY (leaving grandfathered legacy Markdown spec open questions untouched so existing specs produce zero new diagnostics), `question_schema.validate_question_v2` / `validate_resolution_v2` validity checks and the blocking/owner rules of `ipd_lint.check_open_questions`.
  - Execution state: performed
- [x] E-03 Move `agent_workflows/plan_readiness.py` onto the adapter: `approval_refusals`, `is_plan_review_approved`, and `recheck_conditions` (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - A new `agent_workflows/plan_readiness.py::unresolved_blocking_questions(repo_root, path, text)` returns a list of `(qid, heading)` tuples for every unresolved blocking question from the unified adapter: for `v2` entries, `Blocking == "yes"` and `Status != "resolved"`; for non-superseded `legacy` entries, preserving `has_unresolved_blocking_question`'s strict fail-closed semantics (`Blocking != "no"` or unparseable block, and `Status != "resolved"`), while allowing a `resolved` `v2` entry on the same `qid` to supersede and clear a legacy block. `has_unresolved_blocking_question(text)` keeps its text-only signature and fail-closed rule for callers without a repository.
    - `agent_workflows/plan_readiness.py::approval_refusals` refuses when `unresolved_blocking_questions(repo_root, path, plan_text)` returns any entry, names each `qid` and heading in the refusal message, and still skips this refusal when `allow_open_questions=True`, so `aw ipd set approved --allow-open-questions` and `aw specs set approved --allow-open-questions` behave as before.
    - `agent_workflows/plan_readiness.py::is_plan_review_approved` (deriving `repo_root` internally from `plan_path`) checks `unresolved_blocking_questions` before returning `True` on BOTH the attested log-readiness path and the fallback paths, so an unresolved blocking `v2` question added after review still blocks auto-approval; `agent_workflows/plan_readiness.py::recheck_conditions` uses the same function so blocking `v2` questions appear in Condition 1 of the recheck report.
  - Execution state: performed
- [x] E-04 Move the finding-escalation, carrier, and stale-finding gates onto the adapter: `agent_workflows/check_engine.py` (`evaluate_review_finding_escalation`, `evaluate_durable_carrier`, `find_obligations_carried_by`), `agent_workflows/review_findings.py` (`_resolved_escalated_questions`, `stale_escalated_findings`), and `agent_workflows/readiness_recheck.py::_run_stale_findings` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - `agent_workflows/check_engine.py::evaluate_review_finding_escalation` and `evaluate_durable_carrier` call `open_questions.unified_open_questions(repo_root, plan_path, plan_text)` whenever `open_questions is None` (while `ipd_lint` already passes the unified list via E-02). `check.review-finding-unescalated` treats a blocking `v2` question whose `finding_ids` include a finding ID as an escalation through unchanged `_blocking_escalated_finding_ids`; `check.ipd-uncarried-obligation` and `check.ipd-carrier-finished-unverified` read `Carrier`, `Carrier-Evidence`, and `Carrier-Declined` of open or deferred `v2` questions through unchanged `_question_obligations`.
    - `agent_workflows/check_engine.py::find_obligations_carried_by` (the second caller of `_question_obligations`) checks unified open questions without skipping a pending plan solely because `id6` does not appear in the `.md` body (`if id6 not in text:` would miss `v2` carriers stored only in `.aw/records/meta/<id>.jsonl`), so reverse carrier lookup finds `v2` carried obligations too.
    - `agent_workflows/review_findings.py::stale_escalated_findings(repo_root, subject_id6, plan_text, threshold=None, *, plan_path=None)` and `_resolved_escalated_questions(plan_text, *, repo_root=None, subject_id6=None, plan_path=None)` read the unified adapter when `repo_root` is supplied (using `artifact_id=subject_id6` when `plan_path` is `None`, and `readiness_recheck._run_stale_findings` forwards `plan_path=path`), preserving exact finding-ID case so `aw ipd recheck-readiness --stale-findings` reports a finding stale once its `v2` escalation question is resolved, and not before.
    - When an artifact holds only legacy questions, every gate's output is byte-identical to the output before this child (checked by running `aw check` and `aw specs check` over this repository before and after; see V-04).
  - Execution state: performed
- [x] E-05 Add behavioral tests in `tests/test_open_questions_gates.py` (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - Tests build temporary repositories, write and resolve `v2` questions with `agent_workflows/open_questions.py` (`add_question`, `resolve_question`, `defer_question`), and drive `aw ipd lint` (including `--phase pre-execution`, `--phase review-finalize`, and `--phase pre-transition`), `aw ipd set approved` (with and without `--allow-open-questions`), `aw specs set approved`, `aw specs check` (including a malformed hand-appended `v2` log and an ownerless blocking `v2` question), `plan_readiness.is_plan_review_approved`, `plan_readiness.recheck_conditions`, `aw check` (`check.review-finding-unescalated` and `check.ipd-uncarried-obligation`), `check_engine.find_obligations_carried_by`, and `aw ipd recheck-readiness --stale-findings` through the command-line interface (CLI) and public functions, asserting exit codes and diagnostic text.
    - Each gate is tested on a plan and on a spec where the gate applies to specs, and on a backlog item for the adapter itself. No test reads production source text or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lint.py::parse(text).open_questions` returns dicts keyed by the Markdown field names (`Blocking`, `Status`, `Owner`, `Resolution or deferral rationale`, `Finding`, `Carrier`, `Carrier-Evidence`, `Carrier-Declined`) plus `id` and `line`, matching exact `## Open questions` + `### OQ-NN:`. Inside `ipd_lint._lint_file_impl`, `doc.open_questions` feeds `check_open_questions`, `check_checkpoint` (`pre-execution`), `_merge_review_escalation`, and `_merge_durable_carrier`.
- `agent_workflows/ipd_schema.py::OQ_FIELDS` lists the recognized question fields, including `Finding`, `Carrier`, `Carrier-Evidence`, and `Carrier-Declined`, which gates match structurally and never from prose.
- `agent_workflows/artifact_meta.py::read(id6)` hydrates `State` from SQLite `artifacts` columns without replaying `State.open_questions`, and `artifact_meta.query` defaults `include_invalid=False`. Discovering `v2` questions via `artifact_meta.open_question_rows(fmt="v2")` (with `history` fallback) and loading payloads/resolutions via `open_questions.load_question_record` (child `95dor-gud91` E-05) avoids empty `State.open_questions` and keeps legacy-only scans fast.
- `agent_workflows/plan_readiness.py::has_unresolved_blocking_question(text)` is used by `is_plan_review_approved`, `approval_refusals`, `_blocking_question_ids`, and `recheck_conditions`. `approval_refusals` is the single approval predicate consumed by `agent_workflows/status_set.py::validate_transition_allowed` (for both plans and specs, since `specs.run_set` delegates to `status_set.run_set_command`).
- `agent_workflows/check_engine.py::evaluate_review_finding_escalation(..., open_questions=None, ...)` and `evaluate_durable_carrier(..., open_questions=None, ...)` accept an `open_questions` list and fall back to parsing Markdown when `None`; `find_obligations_carried_by` currently pre-filters with `if id6 not in text: continue`, which misses `v2` carriers stored only in metadata logs.
- `agent_workflows/review_findings.py::_resolved_escalated_questions(plan_text)` reuses `plan_readiness._open_question_blocks` and preserves finding-ID case; `agent_workflows/readiness_recheck.py::_run_stale_findings` calls `review_findings.stale_escalated_findings(repo_root, declared_id6, text)`.
- `agent_workflows/specs.py::run_check` calls `specs.validate_spec` per spec file and does not check open questions today.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `ipd_lint._lint_file_impl` shares `doc.open_questions` across `check_open_questions`, `check_checkpoint`, `_merge_review_escalation`, and `_merge_durable_carrier`, and `check_engine` gates accept `open_questions` or parse Markdown when `None`. | Populating `doc.open_questions` once in `_lint_file_impl` and calling the adapter in `check_engine` (including removing `find_obligations_carried_by`'s `.md`-only `id6` pre-filter) covers every lint and check gate consistently. |
| F-2 | `has_unresolved_blocking_question(text)` has text-only callers without a repository root, and `is_plan_review_approved` currently returns early on a log `readiness` field without checking open questions. | Keep `has_unresolved_blocking_question(text)` unchanged, add repository-aware `unresolved_blocking_questions` preserving fail-closed legacy semantics with `v2`-supersedes-`legacy` precedence, and check it in `approval_refusals`, `recheck_conditions`, and both paths of `is_plan_review_approved`. |
| F-3 | `aw specs check` does not check open questions today, while existing specs hold legacy Markdown OQs without IPD `- Owner:` bullets and corrupt `v2` logs flip `artifacts.valid = 0`. | E-02 scopes `specs.run_check` open-question checks to `format == "v2"` entries plus `artifact_meta.query(include_invalid=True)` defects, catching malformed/ownerless `v2` spec questions with zero regressions on legacy specs. |
| F-4 | `artifact_meta.read(id6)` does not replay `State.open_questions`, and `open_questions.load_question` omits resolution text (`open_questions.load_question_record` from child `95dor-gud91` E-05 supplies both). | `unified_open_questions` discovers `v2` `qid`s via `open_question_rows(fmt="v2")` (with `history` fallback) and loads full payloads + resolutions via `load_question_record`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    MD["artifact .md: legacy ## Open questions"] --> AD["open_questions.unified_open_questions"]
    LOG["meta/<id>.jsonl: open_question_rows + load_question_record"] --> AD
    AD --> L["ipd_lint._lint_file_impl -> check_open_questions + check_checkpoint"]
    AD --> SC["specs.run_check (v2 + include_invalid defects)"]
    AD --> PR["plan_readiness.approval_refusals / recheck_conditions / is_plan_review_approved"]
    AD --> RF["check.review-finding-unescalated"]
    AD --> CA["check.ipd-uncarried-obligation + find_obligations_carried_by"]
    AD --> ST["review_findings.stale_escalated_findings -> recheck-readiness --stale-findings"]
```

1. Add `open_questions.unified_open_questions` using `open_question_rows` + `load_question_record` + legacy fallback (E-01).
2. Populate `doc.open_questions` in `ipd_lint._lint_file_impl` and add `v2` + corrupt-log checks to `specs.run_check` (E-02).
3. Add `plan_readiness.unresolved_blocking_questions` and wire `approval_refusals`, `is_plan_review_approved`, and `recheck_conditions` (E-03).
4. Wire `check_engine` (`evaluate_review_finding_escalation`, `evaluate_durable_carrier`, `find_obligations_carried_by`), `review_findings.stale_escalated_findings`, and `readiness_recheck._run_stale_findings` (E-04).
5. Add behavioral gate tests in `tests/test_open_questions_gates.py` (E-05).

## Deferred / out of scope (with reason)

- Runner preflight reading `v2` questions is owned by child `38mas-yip75` (runner preflight v2).
  - Carrier: 38mas-yip75
- `aw check meta` validation of `oq_*` events is already provided by the loader changes of child `95dor-gud91` (metadata-log open-question events), because `aw check meta` replays every log through `artifact_meta.validate_event`.
  - Carrier: 95dor-gud91
  - Carrier-Evidence: .aw/records/plans/executed/20261206-runneroq-03-95dor-gud91-store-open-questions-as-oq-events-in-artifact-metadata-logs.ipd.md

## Scope check

- Over-scope: none.
- Under-scope: none. Every gate named in spec `95cah-bic45` R-06 (including `ipd_lint` checkpoints, `find_obligations_carried_by`, `is_plan_review_approved`, and `specs.run_check` corrupt-log detection) is covered; `aw check meta` is covered by child `95dor-gud91` as noted above.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_plan_readiness_recheck.py tests/test_ipd_lint.py tests/test_specs_set_gate_parity.py tests/test_carrier_reverse_lookup.py`
- `python3 -m mypy agent_workflows/open_questions.py agent_workflows/plan_readiness.py agent_workflows/ipd_lint.py agent_workflows/specs.py agent_workflows/check_engine.py agent_workflows/review_findings.py agent_workflows/readiness_recheck.py`
- `aw check` and `aw specs check` on this repository, before and after the change, with identical output
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-06 as written. User documentation and `.aw/system/workflows/askme/askme.md` alignment are owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).

## Open questions

### OQ-01: Should the text-only `has_unresolved_blocking_question` also read metadata logs?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. It has callers that hold only text, and reading a log needs a repository root and an artifact id. A separate repository-aware function keeps the old contract and lets every gate named by spec `95cah-bic45` R-06 move to the unified read. RESOLVED 2026-12-06 by evidence: `agent_workflows/plan_readiness.py::has_unresolved_blocking_question` signature and its callers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (unified read). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py` output showing passing adapter tests for a plan, a spec (including numbered `## 10. Open questions` legacy fallback), and a backlog item holding both formats: the expected entries and fields (including `Resolution or deferral rationale` populated from `load_question_record` for `resolved`/`deferred` `v2` questions and exact-case `Finding`), `v2` replacing `legacy` on a shared `qid`, and legacy-only output for an artifact with no metadata log.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py`: `15 passed in 1.82s` (0 unlisted slow tests). Passing E-01 adapter tests: `test_unified_adapter_plan_both_formats_and_v2_supersedes_legacy`, `test_unified_adapter_spec_numbered_legacy_fallback_and_v2`, `test_unified_adapter_backlog_both_formats_and_no_log_fallback`, and `test_unified_adapter_falls_back_to_history_when_cache_unavailable`. Verified `v2` fields (`Blocking`, `Status`, `Owner`, `Resolution or deferral rationale` for `resolved`/`deferred`/`open`, exact-case `Finding`, `Carrier`, `heading`, `source_path`, `line="0"`), `v2` replacing `legacy` on shared `OQ-01`, numbered `## 10. Open questions` + `### RQ-02` spec fallback, backlog both formats, legacy-only return with `repo_root=None` or no log, and `artifact_meta.history` fallback when `open_question_rows` fails.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (lint and specs check). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_ipd_lint.py` output showing passing tests that: `aw ipd lint` reports an ownerless `v2` question with the same diagnostic code as the Markdown form, naming the `qid` and metadata log path; an unresolved blocking `v2` question fails `aw ipd lint --phase pre-execution` (both `check_open_questions` and `check_checkpoint`); `aw ipd lint --phase review-finalize` sees `v2` escalations and `v2` uncarried obligations; and `aw specs check` reports both a hand-appended malformed `v2` log (`include_invalid=True`) and an ownerless blocking `v2` question on a spec while leaving legacy Markdown spec open questions clean.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_ipd_lint.py`: `92 passed in 37.48s` (0 unlisted slow tests). Passing E-02 tests: `test_ipd_lint_ownerless_v2_matches_markdown_code_and_names_log` (confirms identical `IPD-Q501` code/message naming `OQ-01` and `.aw/records/meta/pl0202.jsonl`), `test_ipd_lint_pre_execution_fails_on_unresolved_blocking_v2` (confirms both `IPD-Q501` and `IPD-S404` naming `OQ-01` and `.aw/records/meta/pl0203.jsonl`, clearing after `resolve_question`), `test_ipd_lint_review_finalize_and_pre_transition_see_v2_escalation_and_carrier`, and `test_specs_check_reports_malformed_v2_log_and_ownerless_blocking_v2_and_ignores_legacy` (confirms malformed `v2` log, ownerless blocking `v2`, and ownerless deferred `v2` each exit 1 while legacy `## 10. Open questions` spec exits 0).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (approval gate). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_specs_set_gate_parity.py tests/test_plan_readiness_recheck.py` output showing passing tests that: `aw ipd set approved` and `aw specs set approved` refuse with a message naming the blocking `v2` `qid` and heading; both succeed with `--allow-open-questions`; both succeed once the question is resolved with `open_questions.resolve_question`; a `resolved` `v2` question supersedes a legacy blocking block on the same `qid`; `is_plan_review_approved` returns `False` when an unresolved blocking `v2` question is present even with an attested `go-pending-approval` readiness; and `recheck_conditions` lists the blocking `v2` question in Condition 1.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_specs_set_gate_parity.py tests/test_plan_readiness_recheck.py`: `63 passed in 6.24s` (0 unlisted slow tests). Passing E-03 tests: `test_ipd_set_approved_and_specs_set_approved_gate_on_v2_questions` (confirms refusal naming `OQ-01` and heading, `--allow-open-questions` override, and clean approval after `resolve_question` for both plans and specs), `test_resolved_v2_supersedes_legacy_blocking_block`, and `test_is_plan_review_approved_and_recheck_conditions_see_blocking_v2` (confirms `is_plan_review_approved` returns `False` despite attested `go-pending-approval` readiness and `recheck_conditions` Condition 1 lists `OQ-01` and heading until resolved).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (escalation and carrier gates). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_carrier_reverse_lookup.py` output showing passing tests that: a blocking `v2` question with `finding_ids: ["F-3"]` satisfies `check.review-finding-unescalated` for `F-3`; a deferred `v2` question with no carrier fields raises `check.ipd-uncarried-obligation`; `check_engine.find_obligations_carried_by` finds a `v2` question whose `carrier` names a backlog ID absent from the `.md` body; and `aw ipd recheck-readiness --stale-findings` reports `F-3` stale only after the `v2` question is resolved. Also paste `aw check` and `aw specs check` output on this repository captured before and after the change, together with a `diff` of the two captures that prints nothing.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_carrier_reverse_lookup.py`: `29 passed in 4.27s` (0 unlisted slow tests). Passing E-04 tests: `test_check_review_finding_unescalated_satisfied_by_v2_blocking_question`, `test_check_ipd_uncarried_obligation_and_finished_carrier_on_v2`, `test_find_obligations_carried_by_finds_v2_carrier_absent_from_md_body`, and `test_recheck_readiness_stale_findings_on_v2_escalation`. Before/after repository checks: `aw specs check` exited 0 before and after (`aw specs check: 54 specs checked.` with 4 pre-existing `spec.prose-dash` info advisories) and `diff -u` printed nothing (`exit=0`); `aw check` exited 1 before and after with identical finding counts and findings (`51 finding(s) detected across 4127 all`: `errors 5`, `warnings 1`, `info 45`), with raw `diff -u` showing only elapsed `ms` (`14655 ms` vs `11608 ms`), the +27-line offset shift on the pre-existing `ipd_lint.py` comment-citation info finding (`ipd_lint.py:2776` -> `ipd_lint.py:2803` from our edits to `ipd_lint.py`), and non-deterministic `Next` hint line ordering.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (whole child). Paste the actual output of the Required tests pytest command with its `N passed` line, naming the passing tests for the adapter (E-01), lint and specs check (E-02), the approval gate (E-03), and the escalation, carrier, reverse-lookup, and stale-finding gates (E-04). Paste `python3 -m mypy agent_workflows/open_questions.py agent_workflows/plan_readiness.py agent_workflows/ipd_lint.py agent_workflows/specs.py agent_workflows/check_engine.py agent_workflows/review_findings.py agent_workflows/readiness_recheck.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence: Required tests (`python3 -m pytest -o addopts="" -q tests/test_open_questions_gates.py tests/test_review_findings_gate.py tests/test_plan_readiness_recheck.py tests/test_ipd_lint.py tests/test_specs_set_gate_parity.py tests/test_carrier_reverse_lookup.py`): `154 passed in 44.44s` (0 unlisted slow tests), covering all 15 tests in `tests/test_open_questions_gates.py` across E-01 (4 adapter tests), E-02 (4 lint and specs check tests), E-03 (3 approval/readiness/recheck tests), and E-04 (4 escalation/carrier/reverse-lookup/stale-finding tests). Type check (`python3 -m mypy agent_workflows/open_questions.py agent_workflows/plan_readiness.py agent_workflows/ipd_lint.py agent_workflows/specs.py agent_workflows/check_engine.py agent_workflows/review_findings.py agent_workflows/readiness_recheck.py`): exited 0 (`Success: no issues found in 7 source files`). Core-tier full suite (`aw suite`): exited 0 (`3877 passed, 1 skipped, 11 warnings in 78.96s (0:01:18)`). Also verified `aw oq check` (`OK: 0 structured open question(s) checked across 3791 artifacts; 0 findings.`) and `aw check meta` (`0 metadata drift findings across 3791 record(s)`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The gates share one adapter and must move together, or one approval surface would see `v2` questions while another would not.

Execute only after human approval and after child `93gim-xeb44` (SQLite `open_questions` table, which transitively depends on `95dor-gud91` and `26mew-ziv99`) reaches `executed` (`item_dependencies: executed:93gim-xeb44`). Scope fence (declared in `.aw/records/meta/20zur-yer96.jsonl`): `agent_workflows/open_questions.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/specs.py`, `agent_workflows/check_engine.py`, `agent_workflows/readiness_recheck.py`, `agent_workflows/review_findings.py`, `tests/test_open_questions_gates.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 20zur-yer96 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 20zur-yer96 --actor <agent/model> --message <summary> --apply` after every validation item passes.
