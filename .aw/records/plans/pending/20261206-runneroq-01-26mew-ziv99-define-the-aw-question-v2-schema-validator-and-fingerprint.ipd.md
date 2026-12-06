---
id: 26mew-ziv99
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/26mew-ziv99.jsonl; use `aw show 26mew-ziv99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Define the aw.question/v2 schema validator and fingerprint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add one shared validator for the `aw.question/v2` open-question schema (spec `95cah-bic45` R-02) in a new leaf module `agent_workflows/question_schema.py`, plus a v1-to-v2 normalizer and a v2-aware `question_fingerprint`. Every later child in Set `runneroq` (metadata-log events, the SQLite index, the runner box renderer, the `aw oq` command group, and the migration) validates questions through this one module, so the schema rules exist in exactly one place.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Schema module

- [ ] E-01 Create `agent_workflows/question_schema.py` with the `aw.question/v2` constants and the `validate_question_v2(payload, *, scope)` function for the question payload fields of `95cah-bic45` R-02.
  - Depends on: none
  - Expected outcome:
    - The module defines `QUESTION_SCHEMA_V2 = "aw.question/v2"`, the closed enums `QUESTION_KINDS = {"choice", "free_text"}`, `RECOMMENDATION_STRENGTHS = {"very weak", "weak", "medium", "strong", "very strong"}` (plus the `"none"` sentinel), and every length limit from `95cah-bic45` R-02 as a named constant (`subject_and_purpose` 2000, `evidence` 1..12 items of 400, `options[].label` 140, `options[].description` 800, `recommendation.reason` 800, `recommendation_absence_reason` 800, `uncertainty` 600, `owner` 120, `carrier_declined` 400, `evidence_none_reason` 400).
    - `validate_question_v2` returns a `QuestionVerdict(ok, violations, clean)` named tuple. Each violation string names the failing field path (for example `options[2].description`). `clean` is a normalized copy with `question_kind` defaulted to `"choice"` and `allow_free_text` defaulted to `true`, and with ANSI escapes removed by `term.strip_ansi`.
    - `scope="artifact"` accepts `qid` matching `OQ-[0-9]{2,}` or `^[A-Za-z0-9][A-Za-z0-9._-]{1,39}$`. `scope="worker"` accepts the worker-local id pattern `^[A-Za-z0-9._-]{1,40}$` (the same pattern as `runner_shared._QUESTION_ID_RE`), because a worker names its question locally and the runner builds the run-scoped id. `scope="run"` accepts `question_inbox.QID_PATTERN`. `artifact_id` must match `artifact_core.ARTIFACT_ID_PATTERN`. `set_id` must be a string (empty when standalone). Unknown keys do not fail validation and are left out of `clean`, except that `scope="run"` keeps the run-envelope keys `run_id`, `artifact_path`, `artifact_hash`, `fingerprint`, `status`, `action`, `created_at`, and `oq_id` that `question_inbox.write_question` stores beside the question.
    - The module also exports `option_labels(record)`, which returns the label strings of a record's `options` whether they are v2 objects or v1 strings. Child `41vow-paz55` uses it to update readers that expect a list of strings.
    - The module imports only `re`, `typing`, `unicodedata`, `agent_workflows.term`, and `agent_workflows.artifact_core`, so later children can import it without an import cycle through `runner_shared`.
  - Execution state: pending
- [ ] E-02 Add the cross-field rules of `95cah-bic45` R-02 to `validate_question_v2`: `question_kind` against `options` count, the two legal `recommendation` forms, the `evidence` / `evidence_none_reason` pairing, the optional governance fields, and the control-character rule.
  - Depends on: E-01
  - Expected outcome:
    - `question_kind == "choice"` requires 2..8 option objects, each with a non-empty `label` and `description`. `question_kind == "free_text"` requires `options == []` and `recommendation == null`.
    - An object `recommendation` requires `option` to resolve (1-based integer in range, or an exact `options[].label` match), a non-empty `reason`, and a `strength` in the 5-point enum. It refuses a non-null `recommendation_absence_reason` and refuses a top-level `recommendation_strength` that differs from `recommendation.strength`.
    - A `null` `recommendation` requires `recommendation_strength == "none"` and a non-empty `recommendation_absence_reason`.
    - An empty `evidence` list requires a non-empty `evidence_none_reason`. A non-empty `evidence` list refuses a non-null `evidence_none_reason`.
    - `uncertainty` accepts a string or `null`, and the validator never requires it.
    - `owner`, `finding_ids` (list of non-empty strings), `carrier` (list of strings matching `artifact_core.ARTIFACT_ID_PATTERN`), `carrier_evidence` (repo-relative path, no leading `/`, no `..` segment), and `carrier_declined` are optional and type-checked when present.
    - Every text field named in `95cah-bic45` R-02 refuses control characters other than `\n` and `\t`, using the same rule as `question_inbox._has_disallowed_control_chars` (the helper moves into `question_schema.py` and `question_inbox.py` re-exports it under the old name).
  - Execution state: pending
- [ ] E-03 Add `validate_resolution_v2(payload)` to `agent_workflows/question_schema.py` for the resolution fields of `95cah-bic45` R-02.
  - Depends on: E-01
  - Expected outcome:
    - `status` is in `{"open", "resolved", "deferred", "stale"}`. `answer` is at most 4000 characters with no disallowed control characters. `resolved_by` is in `{"user", "evidence"}`. `resolution_source` is in `{"runner", "askme", "cli", "migration"}`. `resolved_at` parses as an ISO-8601 UTC timestamp.
    - `resolved_by == "user"` with an empty `reason` normalizes `reason` to the literal `"No reason was given."`.
    - `resolved_by == "evidence"` refuses an empty `reason` and refuses the literal `"No reason was given."`.
    - `status == "deferred"` requires a non-empty `defer_trigger` of at most 400 characters.
  - Execution state: pending

### Task group 2: Normalization and fingerprint

- [ ] E-04 Add `normalize_v1_question(raw)` to `agent_workflows/question_schema.py` and make `question_inbox.question_fingerprint` v2-aware (`95cah-bic45` R-02 indexing, fingerprinting, and backward compatibility).
  - Depends on: E-02
  - Expected outcome:
    - `normalize_v1_question` maps an `aw.question/v1` run record to the in-memory v2 shape: `text` becomes `subject_and_purpose`, parallel `options` / `option_details` become `options[]` objects (a missing detail becomes the label text), `gates_verdict` becomes `blocking`, `question_id` becomes `qid`, `artifact_id6` becomes `artifact_id`, a string `recommendation` plus `recommendation_strength` becomes an object whose `option` is resolved by exact label match or is `null` with `recommendation_absence_reason` set to the original text when no label matches, and an empty `evidence` list gets `evidence_none_reason: "Recorded under aw.question/v1; no evidence list was recorded."`.
    - A v1 record that lacks `options` normalizes to `question_kind: "free_text"`.
    - `question_inbox.question_fingerprint(text, options)` keeps its current signature and output for v1 callers. A new `question_inbox.question_fingerprint_v2(payload)` computes `runner_shared.question_fingerprint(payload["subject_and_purpose"], [opt["label"] for opt in payload["options"]])`, so a v1 record and its normalized v2 form produce the same fingerprint.
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_question_schema_v2.py` and extend `tests/test_question_inbox.py` for every rule in E-01..E-04 (`95cah-bic45` R-02).
  - Depends on: E-04
  - Expected outcome:
    - Tests call `validate_question_v2`, `validate_resolution_v2`, `normalize_v1_question`, and `question_fingerprint_v2` directly and assert exact verdicts and violation text. They cover a valid `choice` payload, a valid `free_text` payload, each missing required field, a bad strength, conflicting recommendation fields, an out-of-range `recommendation.option`, a control character in each text field, ANSI stripping, each governance field (valid and invalid), `uncertainty: null`, `recommendation: null` with `"none"`, all three `qid` scopes, the evidence pairing, all resolution rules, and v1/v2 fingerprint equality.
    - No test reads source text, counts symbols, or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: pending

## Project conventions discovered (Step 0)

- The current worker validator is `runner_shared.validate_questions`, which returns `QuestionsVerdict` and builds violation strings of the form `question entry at index {idx} ...`. Its constants (`QUESTION_REQUIRED_KEYS`, `QUESTION_OPTIONS_MIN_COUNT = 2`, `QUESTION_OPTIONS_MAX_COUNT = 8`, `QUESTION_RECOMMENDATION_STRENGTHS`) describe `aw.question/v1`. This child does not change that function; child `41vow-paz55` moves workers onto the new validator.
- `question_inbox.QUESTION_SCHEMA = "aw.question/v1"` and `question_inbox.QID_PATTERN` (built from `artifact_core.ARTIFACT_ID_PATTERN`) define the run-scoped question id.
- `question_inbox.question_fingerprint` delegates to `runner_shared.question_fingerprint(text, options)`, which NFKC-normalizes, casefolds, sorts option labels, and hashes with SHA-256 to 16 hex characters.
- `question_inbox._has_disallowed_control_chars` allows only `\n` and `\t` and refuses Unicode category `Cc`.
- `term.strip_ansi` is the shared ANSI stripper. `term.py` imports nothing from the package that would create a cycle with a new leaf module.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `runner_shared.py` is the largest module in the package, and `question_inbox.py` already imports it lazily inside functions to avoid a cycle. | The v2 validator lives in a new leaf module, not in `runner_shared.py`, so `artifact_meta.py` (child `95dor-gud91`) can import it at module level. |
| F-2 | v1 stores `options` and `option_details` as two parallel lists, and `recommendation` as free text. | Normalization must pair the lists by index and must not invent a recommended option when no label matches. |
| F-3 | Spec `95cah-bic45` R-02 lists `answer`, `reason`, and `defer_trigger` among the text fields that refuse control characters. | Resolution validation shares the same control-character helper as question validation. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    V1["aw.question/v1 run record"] --> N["question_schema.normalize_v1_question"]
    N --> V2["in-memory aw.question/v2 dict"]
    A["aw.question/v2 payload (artifact or worker)"] --> VAL["question_schema.validate_question_v2"]
    V2 --> VAL
    VAL -->|ok| CLEAN["clean payload"]
    VAL -->|violations| REF["refusal naming each failing field"]
    CLEAN --> FP["question_inbox.question_fingerprint_v2"]
    R["resolution payload"] --> VR["question_schema.validate_resolution_v2"]
```

1. Create `agent_workflows/question_schema.py` with constants and `validate_question_v2` (E-01).
2. Add the cross-field rules (E-02).
3. Add `validate_resolution_v2` (E-03).
4. Add `normalize_v1_question` and `question_inbox.question_fingerprint_v2` (E-04).
5. Add the behavioral tests (E-05).

## Deferred / out of scope (with reason)

- Switching the worker outcome schema, `question_inbox.write_question`, and grouping to v2 is owned by child `41vow-paz55`.
  - Carrier: 41vow-paz55
- Metadata-log storage of questions is owned by child `95dor-gud91`.
  - Carrier: 95dor-gud91
- Judging prose clarity is a non-goal of spec `95cah-bic45`; the validator checks presence, types, lengths, and closed enums only.
  - Carrier-Declined: spec `95cah-bic45` Section 3 non-goal "Automated judgment of prose quality".

## Scope check

- Over-scope: none. This child adds a module and tests and re-exports one helper from `question_inbox.py`.
- Under-scope: none. Every R-02 field rule, all three `qid` scopes, the resolution rules, v1 normalization, and fingerprint parity are covered by E-01..E-05.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py`
- `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-02 as written. User documentation for `aw oq` is owned by child `84tic-jej38`.

## Open questions

### OQ-01: Where does the v2 validator live?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: In a new leaf module `agent_workflows/question_schema.py`. Evidence: `question_inbox.py` imports `runner_shared` lazily inside functions to avoid an import cycle, and child `95dor-gud91` needs the validator inside `artifact_meta.py`. A leaf module avoids both problems. RESOLVED 2026-12-06 by evidence: repository import structure (`question_inbox.question_fingerprint` lazy import of `runner_shared`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-01 (field presence and types). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output, showing passing tests for a valid `choice` payload, each missing required field (with the diagnostic naming that field), all three `qid` scopes (`artifact`, `worker`, `run`), and a bad `artifact_id`. Paste `python3 -m mypy agent_workflows/question_schema.py` exiting 0.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-01 (cross-field rules). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests for: a valid `free_text` payload; a `choice` payload with 1 and with 9 options refused; a `free_text` payload with options refused; a bad strength refused; `recommendation_strength` disagreeing with `recommendation.strength` refused; a non-null `recommendation_absence_reason` beside an object recommendation refused; an out-of-range `recommendation.option` refused; `recommendation: null` with `"none"` and a reason accepted; `uncertainty: null` accepted; empty `evidence` without `evidence_none_reason` refused; valid and invalid `owner`, `finding_ids`, `carrier`, `carrier_evidence`, `carrier_declined`; and a control character in each text field refused with a diagnostic naming that field.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-01 (resolution fields). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests for: `resolved_by: user` with no reason normalized to `"No reason was given."`; `resolved_by: evidence` with an empty reason refused; `resolved_by: evidence` with `"No reason was given."` refused; `status: deferred` without `defer_trigger` refused; an `answer` over 4000 characters refused; an unknown `resolution_source` refused; a non-ISO `resolved_at` refused.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-01 (fingerprint normalization across v1 and v2). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py` output showing: a v1 record with `options` and `option_details` normalizes to v2 `options[]` objects; a v1 record without options normalizes to `free_text`; a v1 string recommendation with no matching label normalizes to `recommendation: null` with the original text as `recommendation_absence_reason`; `question_fingerprint_v2(normalize_v1_question(r))` equals `question_fingerprint(r["text"], r["options"])`; and the pre-existing `tests/test_question_inbox.py` tests still pass.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-01 (whole child). Paste the actual output of `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py` with its `N passed` line, `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval. This child has no item dependencies (`item_dependencies: none`). Scope fence (declared in `.aw/records/meta/26mew-ziv99.jsonl`): `agent_workflows/question_schema.py`, `agent_workflows/question_inbox.py`, `tests/test_question_schema_v2.py`, `tests/test_question_inbox.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 26mew-ziv99 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 26mew-ziv99 --actor <agent/model> --message <summary> --apply` after every validation item passes.
