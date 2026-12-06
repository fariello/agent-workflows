---
id: 26mew-ziv99
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/26mew-ziv99.jsonl; use `aw show 26mew-ziv99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Define the aw.question/v2 schema validator and fingerprint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add one shared validator for the `aw.question/v2` open-question schema (specification `95cah-bic45` R-02, "Standardized structured open questions and runner prompt format") in a new leaf module `agent_workflows/question_schema.py`, plus a v1-to-v2 normalizer and a v2-aware question fingerprint (`question_fingerprint_v2`, exported from `agent_workflows/question_schema.py` and re-exported from `agent_workflows/question_inbox.py`). Every later child implementation plan document (IPD) in Set `runneroq` (metadata-log events, the SQLite index, the runner box renderer, the `aw oq` command group, preflight collection, and historical migration) validates questions through this one module, so the schema rules exist in exactly one place.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Schema module

- [ ] E-01 Create `agent_workflows/question_schema.py` with the `aw.question/v2` constants, run-scoped question identifier (QID) pattern, and `validate_question_v2(payload, *, scope)` function for the question payload fields of `95cah-bic45` R-02.
  - Depends on: none
  - Expected outcome:
    - The module starts with `from __future__ import annotations` (for Python 3.9+ compatibility per `pyproject.toml` `requires-python = ">=3.9"`). It defines `QUESTION_SCHEMA_V2 = "aw.question/v2"`, the closed enums `QUESTION_KINDS = frozenset({"choice", "free_text"})`, `RECOMMENDATION_STRENGTHS = frozenset({"very weak", "weak", "medium", "strong", "very strong"})` (plus `RECOMMENDATION_STRENGTH_NONE = "none"`), `QUESTION_STATUSES = frozenset({"open", "resolved", "deferred", "stale"})`, `RESOLVED_BY_VALUES = frozenset({"user", "evidence"})`, `RESOLUTION_SOURCES = frozenset({"runner", "askme", "cli", "migration"})`, `NO_REASON_GIVEN = "No reason was given."`, and every length and count limit from `95cah-bic45` R-02 as a named constant (`subject_and_purpose` 2000, `evidence` 1..12 items of 400, `options` 2..8 items, `options[].label` 140, `options[].description` 800, `recommendation.reason` 800, `recommendation_absence_reason` 800, `uncertainty` 600, `owner` 120, `carrier_declined` 400, `evidence_none_reason` 400, `answer` 4000, `defer_trigger` 400).
    - `validate_question_v2(payload, *, scope)` raises `ValueError` if `scope` is not in `{"artifact", "worker", "run"}`, and returns `QuestionVerdict(ok, violations, clean)` (a `NamedTuple` with `ok: bool`, `violations: tuple[str, ...]`, and `clean: dict[str, Any] | None`, where `clean` is `None` when `ok` is `False`). When `payload` is not a `Mapping`, it fails closed with `QuestionVerdict(ok=False, violations=("payload must be a mapping",), clean=None)` and never raises. Each violation string names the failing field path (for example `options[2].description`).
    - `validate_question_v2` requires `schema == QUESTION_SCHEMA_V2`, a non-empty `subject_and_purpose` string within 2000 characters, a `blocking` boolean (`isinstance(v, bool)`), a valid `artifact_id` (`agent_workflows/artifact_core.py::is_valid_artifact_id`), a `set_id` string (empty `""` when standalone, with ANSI escape sequences stripped and disallowed control characters rejected), and `allow_free_text` (boolean, defaulted to `True` when omitted). `clean` is a normalized copy with `question_kind` defaulted to `"choice"`, `allow_free_text` defaulted to `True`, and American National Standards Institute (ANSI) escape sequences removed from every text field by `agent_workflows/term.py::strip_ansi` BEFORE checking for disallowed control characters, emptiness, or length limits.
    - All three `qid` patterns compile with `\A...\Z` and `re.ASCII` (rejecting trailing newlines): `scope="artifact"` accepts `OQ-[0-9]{2,}` or `[A-Za-z0-9][A-Za-z0-9._-]{1,39}`; `scope="worker"` accepts `[A-Za-z0-9._-]{1,40}` (matching `agent_workflows/runner_shared.py::_QUESTION_ID_RE`, because a worker names its question locally and the runner builds the run-scoped ID); `scope="run"` accepts `RUN_QID_PATTERN` (moved from `agent_workflows/question_inbox.py::QID_PATTERN`, built from `agent_workflows/artifact_core.py::ARTIFACT_ID_PATTERN`, and re-exported by `agent_workflows/question_inbox.py::QID_PATTERN` to avoid a circular import and keep one source of truth).
    - Unknown keys do not fail validation and are omitted from `clean`, except that `scope="run"` preserves the run-envelope keys `question_id`, `run_id`, `artifact_path`, `artifact_hash`, `fingerprint`, `status`, `action`, `created_at`, `oq_id`, and `format` (used by `agent_workflows/question_inbox.py::write_question`, child `41vow-paz55`, and child `38mas-yip75`) when present.
    - The module exports `option_labels(record)`, which returns the label strings of a record's `options` whether they are v2 `{label, description}` objects or v1 strings (returning `[]` when `options` is absent or `None`). Child `41vow-paz55` (runner inbox v2 switch) uses it to update readers that expect a list of strings.
    - Package imports are strictly limited to `agent_workflows.term` and `agent_workflows.artifact_core` alongside standard-library modules (`__future__`, `datetime`, `hashlib`, `json`, `re`, `string`, `typing`, `unicodedata`), with zero imports of `runner_shared`, `question_inbox`, or `artifact_meta`, so later children can import `question_schema` at module level without an import cycle.
  - Execution state: pending
- [ ] E-02 Add the cross-field rules, optional governance rules, and control-character helpers of `95cah-bic45` R-02 to `agent_workflows/question_schema.py` and re-export the control-character predicate from `agent_workflows/question_inbox.py`.
  - Depends on: E-01
  - Expected outcome:
    - `question_kind == "choice"` requires `options` to be a list of `2..8` mappings, each with a non-empty `label` (`<= 140` chars) and non-empty `description` (`<= 800` chars). `question_kind == "free_text"` requires `options == []`, `recommendation is None`, `recommendation_strength == "none"`, and a non-empty `recommendation_absence_reason` (`<= 800` chars).
    - An object `recommendation` requires `option` to resolve to an entry in `options` (either a 1-based `int` with `not isinstance(option, bool)` and `1 <= option <= len(options)`, or a `str` matching one stripped `options[].label` exactly; booleans such as `True` are refused), a non-empty `reason` (`<= 800` chars), and a `strength` in `RECOMMENDATION_STRENGTHS` (the 5-point enum, excluding `"none"`). It refuses any non-null `recommendation_absence_reason` and refuses a top-level `recommendation_strength` that differs from `recommendation.strength`. When valid, `clean["recommendation_strength"]` is set to `recommendation["strength"]`.
    - A `null` `recommendation` requires `recommendation_strength == "none"` and a non-empty `recommendation_absence_reason` (`<= 800` chars).
    - `evidence` must be a list of `0..12` non-empty strings (each `<= 400` chars; non-list values such as a bare `str` and empty or non-string items are refused naming `evidence` or `evidence[i]`). An empty `evidence` list requires a non-empty `evidence_none_reason` (`<= 400` chars); a non-empty `evidence` list refuses any non-null `evidence_none_reason`.
    - `uncertainty` is optional and accepts a string (`<= 600` chars) or `None` (never required); blank whitespace-only strings normalize to `None` in `clean`, and non-string non-`None` values are refused naming `uncertainty`.
    - Governance fields are optional (omitted or `None` is accepted) and type-checked when present: `owner` (non-empty string `<= 120` chars), `finding_ids` (list of non-empty strings, allowing `[]`), `carrier` (list of canonical artifact IDs passing `agent_workflows/artifact_core.py::is_valid_artifact_id`, allowing `[]`), `carrier_evidence` (non-empty repo-relative POSIX path with no leading `/`, no `\`, no Windows drive prefix such as `C:`, no `..` path segment, and no control characters including `\n` or `\t`), and `carrier_declined` (non-empty string `<= 400` chars).
    - The module exports `has_disallowed_control_chars(text: str) -> bool` (allowing only `\n` and `\t`, refusing `ord(ch) < 32`, `ord(ch) == 127`, and Unicode category `Cc`; `agent_workflows/question_inbox.py::_has_disallowed_control_chars` re-exports it) and `strip_disallowed_control_chars(text: str) -> str` (removing every disallowed control character for renderer safety in child `41yev-hew25`). Every text field named in `95cah-bic45` R-02 runs `agent_workflows/term.py::strip_ansi` first and then rejects any remaining disallowed control characters (so valid ANSI SGR escapes are stripped cleanly while non-SGR escape sequences and raw control characters are refused naming the failing field).
  - Execution state: pending
- [ ] E-03 Add `validate_resolution_v2(payload)` to `agent_workflows/question_schema.py` for the resolution fields of `95cah-bic45` R-02.
  - Depends on: E-02
  - Expected outcome:
    - `validate_resolution_v2(payload)` returns `QuestionVerdict(ok, violations, clean)` and fails closed without raising when `payload` is not a `Mapping`. It requires `status` in `QUESTION_STATUSES` (`{"open", "resolved", "deferred", "stale"}`).
    - When `status == "resolved"`, it requires: non-empty `answer` (`<= 4000` chars), `resolved_by` in `{"user", "evidence"}`, `resolution_source` in `{"runner", "askme", "cli", "migration"}`, and `resolved_at` parsing as an International Organization for Standardization (ISO) 8601 Coordinated Universal Time (UTC) timestamp (normalizing a trailing `"Z"`/`"z"` to `"+00:00"` for Python 3.9/3.10 `datetime.fromisoformat` compatibility and verifying `tzinfo is not None` and `utcoffset() == timedelta(0)`, rejecting naive timestamps and non-UTC offsets).
    - When `status == "deferred"`, it requires a non-empty `defer_trigger` (`<= 400` chars); `answer`, `resolved_by`, `reason`, `resolved_at`, and `resolution_source` are optional (omitted or `None` is accepted so `oq_defer` events in children `95dor-gud91`, `15dat-bor18`, and `84qum-vin29` validate, and any supplied non-`None` value is validated against its rule). When `status` is `"open"` or `"stale"`, all resolution fields are optional and validated when present and non-`None`.
    - Every supplied `answer`, `reason`, and `defer_trigger` string has ANSI escapes stripped via `agent_workflows/term.py::strip_ansi` before control-character, emptiness, and length checks (matching `95cah-bic45` R-02).
    - When `resolved_by == "user"` and `reason` is omitted, `None`, or blank after stripping ANSI and whitespace, `clean["reason"]` normalizes to `NO_REASON_GIVEN` (`"No reason was given."`). When `resolved_by == "evidence"`, missing, `None`, blank, or literal `"No reason was given."` (after stripping ANSI and whitespace) is refused naming `reason`.
  - Execution state: pending

### Task group 2: Normalization and fingerprint

- [ ] E-04 Add `normalize_v1_question(raw)` and `question_fingerprint_v2(payload)` to `agent_workflows/question_schema.py`, and make `agent_workflows/question_inbox.py` v2-aware (`95cah-bic45` R-02 indexing, fingerprinting, and backward compatibility).
  - Depends on: E-02
  - Expected outcome:
    - `normalize_v1_question(raw)` maps an `aw.question/v1` run record (or returns a shallow copy if `raw.get("schema") == QUESTION_SCHEMA_V2`) to the in-memory v2 shape without truncating text fields (preserving lossless historical reads and fingerprint parity even when a v1 record exceeds tighter v2 length limits): sets `schema` to `QUESTION_SCHEMA_V2`, maps `text` to `subject_and_purpose`, `gates_verdict` (falling back to `blocking`, default `True`) to `blocking`, `question_id` (falling back to `qid`) to `qid`, `artifact_id6` (falling back to `artifact_id`) to `artifact_id`, `set_id` to `str(raw.get("set_id") or "")`, `allow_free_text` to `bool(raw.get("allow_free_text", True))`, and blank `uncertainty` to `None`.
    - Parallel `options` / `option_details` become `options[]` `{label, description}` objects (a missing or blank detail becomes the option's label text). A v1 record whose `options` is missing, `None`, or empty `[]` normalizes to `question_kind: "free_text"` and `options: []`.
    - For `recommendation`: when `question_kind == "choice"`, `recommendation` is a non-empty string whose stripped text matches one `options[].label` exactly, AND `recommendation_strength` (lowercased) is in the 5-point `RECOMMENDATION_STRENGTHS` enum, it becomes `{"option": matched_label, "reason": original_text, "strength": strength}` with top-level `recommendation_strength: strength` and no `recommendation_absence_reason`. In every other case (missing/`None`/blank recommendation, `free_text`, no matching option label, or missing/`"none"`/invalid strength), it normalizes to `recommendation: None`, `recommendation_strength: "none"`, and `recommendation_absence_reason` set to the original recommendation text if non-empty or `"Recorded under aw.question/v1; no recommendation was recorded."` otherwise.
    - An omitted or empty `evidence` list gets `evidence: []` and `evidence_none_reason: "Recorded under aw.question/v1; no evidence list was recorded."`; a non-empty `evidence` list omits `evidence_none_reason`.
    - `agent_workflows/question_schema.py::question_fingerprint_v2(payload)` computes the 16-hex-character SHA-256 fingerprint using the exact Unicode Normalization Form Compatibility Composition (NFKC), casefold, whitespace-collapse, trailing-punctuation-strip, sorted-option-label algorithm of `agent_workflows/runner_shared.py::question_fingerprint` over `(payload["subject_and_purpose"], option_labels(payload))` using stdlib only (no import of `runner_shared`), so child `38mas-yip75` and orchestrator `79xuv-toz41` can call `question_schema.question_fingerprint_v2` directly.
    - `agent_workflows/question_inbox.py::question_fingerprint_v2` re-exports `question_schema.question_fingerprint_v2` (for child `41vow-paz55`), and `agent_workflows/question_inbox.py::question_fingerprint(text, options=None)` keeps its current signature and delegates to `agent_workflows/runner_shared.py::question_fingerprint`, extracting labels via `question_schema.option_labels({"options": options})` whenever `options` contains v2 option dicts so both v1 string lists and v2 object lists produce identical fingerprints while preserving existing monkeypatch behavior in `tests/test_notify_groups.py`.
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_question_schema_v2.py` and extend `tests/test_question_inbox.py` for every rule in E-01..E-04 (`95cah-bic45` R-02).
  - Depends on: E-03, E-04
  - Expected outcome:
    - Tests call `validate_question_v2`, `validate_resolution_v2`, `normalize_v1_question`, `option_labels`, `has_disallowed_control_chars`, `strip_disallowed_control_chars`, `question_schema.question_fingerprint_v2`, `question_inbox.question_fingerprint_v2`, and `question_inbox.question_fingerprint` directly and assert exact verdicts, normalized payloads, and violation field paths. Data-driven rule clusters use table-driven tests with the accumulate pattern (`case`-first and trailing `why` column per `GUIDING_PRINCIPLES.md` P16).
    - Coverage includes: valid `choice` and `free_text` payloads; missing or wrong `schema`; every missing required field and non-mapping payload; invalid `scope`; all three `qid` scopes including trailing-newline rejection (`"OQ-01\n"`); bad `artifact_id`; `scope="run"` preserving `question_id` and `format` while dropping unknown keys; `choice` with 1 and 9 options; `free_text` with options or object recommendation; bad strength; conflicting `recommendation_strength` and `recommendation_absence_reason`; out-of-range integer, non-matching string, and boolean (`True`/`False`) `recommendation.option`; `recommendation: null` with `"none"`; `uncertainty: null` and whitespace-only normalization; `evidence` empty/over-12/non-string/pairing; all governance fields (valid, `None`, empty lists `[]`, invalid, and `carrier_evidence` traversal including `/`, `\`, `C:`, `..`, `\n`); ANSI SGR stripping before control-character checks vs non-SGR escape and raw control-character rejection across every R-02 text field; `strip_disallowed_control_chars`; resolution rules for `resolved`, `deferred` (without `answer`/`resolved_by`), `open`, and `stale`, UTC `"Z"` and `"+00:00"` accepted vs naive and `"+05:00"` rejected, user default reason vs evidence refusals, and ANSI/control chars in `answer`/`reason`/`defer_trigger`; v1 normalization (choice with/without details, `options: None` and `[]`, absent recommendation, matched recommendation with valid vs missing strength, unmatched recommendation with `"strong"` strength reset to `"none"`, oversized v1 lossless fingerprint parity, v2 idempotence); and `v1`/`v2` fingerprint equality across both `question_schema` and `question_inbox`.
    - No test reads source text, counts symbols, or pins docstrings (`GUIDING_PRINCIPLES.md` P16).
  - Execution state: pending

## Project conventions discovered (Step 0)

- The current worker validator is `agent_workflows/runner_shared.py::validate_questions`, which returns `QuestionsVerdict` and builds violation strings of the form `question entry at index {idx} ...`. Its constants (`QUESTION_REQUIRED_KEYS`, `QUESTION_OPTIONS_MIN_COUNT = 2`, `QUESTION_OPTIONS_MAX_COUNT = 8`, `QUESTION_RECOMMENDATION_STRENGTHS`) describe `aw.question/v1`. This child does not change that function; child `41vow-paz55` (runner inbox v2 switch) moves workers onto the new validator.
- `agent_workflows/question_inbox.py::QUESTION_SCHEMA = "aw.question/v1"` and `agent_workflows/question_inbox.py::QID_PATTERN` (built from `agent_workflows/artifact_core.py::ARTIFACT_ID_PATTERN`) define the run-scoped question ID. Moving `RUN_QID_PATTERN` into `agent_workflows/question_schema.py` and re-exporting it as `question_inbox.QID_PATTERN` avoids an import cycle while keeping one definition.
- `agent_workflows/question_inbox.py::question_fingerprint` delegates to `agent_workflows/runner_shared.py::question_fingerprint`, which NFKC-normalizes, casefolds, collapses whitespace, strips trailing punctuation, sorts option labels, and hashes with SHA-256 to 16 hex characters. `tests/test_notify_groups.py::test_apply_inbound_renumbered_split_answers_only_shown_question` monkeypatches `runner_shared.question_fingerprint`, so keeping `question_inbox.question_fingerprint` delegating to `runner_shared.question_fingerprint` preserves that test surface.
- `agent_workflows/question_inbox.py::_has_disallowed_control_chars` allows only `\n` and `\t` and refuses `ord(ch) < 32`, `ord(ch) == 127`, and Unicode category `Cc`.
- `agent_workflows/term.py::strip_ansi` is the shared ANSI stripper (`\033\[[0-9;]*m`). `agent_workflows/term.py` imports only stdlib plus `agent_workflows/lifecycle_style.py` (stdlib only), and `agent_workflows/artifact_core.py` imports only stdlib plus `agent_workflows/layout.py` and `agent_workflows/lifecycle_dirs.py` (stdlib only), so `agent_workflows/question_schema.py` is cycle-free.
- `pyproject.toml` declares `requires-python = ">=3.9"`; on Python 3.9 and 3.10, `datetime.fromisoformat` does not accept trailing `"Z"`, so UTC parsing must normalize trailing `"Z"`/`"z"` to `"+00:00"`.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `agent_workflows/runner_shared.py` is the largest module in the package, and `agent_workflows/question_inbox.py` already imports it lazily inside functions to avoid a cycle. | The v2 validator, `RUN_QID_PATTERN`, control-character helpers, normalizer, and `question_fingerprint_v2` live in a new leaf module `agent_workflows/question_schema.py`, so `agent_workflows/artifact_meta.py` (child `95dor-gud91`, metadata-log events) and `agent_workflows/question_inbox.py` can import it at module level without cycles. |
| F-2 | v1 stores `options` and `option_details` as parallel lists, `recommendation` as optional free text, and allows larger text lengths (up to 6000 chars) than v2 (2000 chars). | `normalize_v1_question` must pair lists by index, fall back cleanly to `recommendation: null` with `recommendation_strength: "none"` and a non-empty `recommendation_absence_reason` whenever no label matches or strength is absent/invalid, and preserve text without truncation so historical reads and fingerprints stay lossless. |
| F-3 | Spec `95cah-bic45` R-02 lists `answer`, `reason`, and `defer_trigger` among text fields requiring ANSI stripping and control-character refusal, and `\x1b` is itself a `Cc` control character. | Both `validate_question_v2` and `validate_resolution_v2` share the control-character helper and run `term.strip_ansi` BEFORE `has_disallowed_control_chars`, so valid SGR escapes are stripped while non-SGR escapes and other control characters are refused. |
| F-4 | Downstream children in Set `runneroq` call `question_schema.question_fingerprint_v2` (`38mas-yip75`), `question_inbox.question_fingerprint_v2` (`41vow-paz55`), `strip_disallowed_control_chars` (`41yev-hew25`), `validate_resolution_v2` on `oq_defer` without `answer` (`95dor-gud91`, `15dat-bor18`, `84qum-vin29`), and `scope="run"` preserving `question_id` and `format` (`41vow-paz55`, `38mas-yip75`). | `question_schema.py` exports all shared helpers, `validate_resolution_v2` scopes required fields by `status`, and `scope="run"` keeps `question_id` and `format` in `clean`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    V1["aw.question/v1 run record"] --> N["question_schema.normalize_v1_question"]
    N --> V2["in-memory aw.question/v2 dict"]
    A["aw.question/v2 payload (artifact, worker, or run)"] --> VAL["question_schema.validate_question_v2"]
    V2 --> VAL
    V2 --> FP["question_schema.question_fingerprint_v2 (re-exported by question_inbox)"]
    VAL -->|ok| CLEAN["clean payload"]
    VAL -->|violations| REF["refusal naming each failing field"]
    CLEAN --> FP
    R["resolution payload (resolved, deferred, open, or stale)"] --> VR["question_schema.validate_resolution_v2"]
```

1. Create `agent_workflows/question_schema.py` with constants, `RUN_QID_PATTERN`, `option_labels`, and `validate_question_v2` (E-01).
2. Add the cross-field rules, governance checks, and `has_disallowed_control_chars`/`strip_disallowed_control_chars` helpers, re-exporting `QID_PATTERN` and `_has_disallowed_control_chars` from `agent_workflows/question_inbox.py` (E-02).
3. Add status-aware `validate_resolution_v2` with Python 3.9+ UTC parsing (E-03).
4. Add `normalize_v1_question` and `question_fingerprint_v2` in `agent_workflows/question_schema.py`, re-export `question_fingerprint_v2` in `agent_workflows/question_inbox.py`, and make `question_inbox.question_fingerprint` accept v2 option dicts (E-04).
5. Add the behavioral tests in `tests/test_question_schema_v2.py` and `tests/test_question_inbox.py` (E-05).

## Deferred / out of scope (with reason)

- Switching the worker outcome schema, `agent_workflows/question_inbox.py::write_question`, and grouping to v2 is owned by child `41vow-paz55` (runner inbox v2 switch).
  - Carrier: 41vow-paz55
- Metadata-log storage of open questions (`oq_*` events) is owned by child `95dor-gud91` (metadata-log open-question events).
  - Carrier: 95dor-gud91
- Judging prose clarity is a non-goal of spec `95cah-bic45`; the validator checks presence, types, lengths, and closed enums only.
  - Carrier-Declined: spec `95cah-bic45` Section 3 non-goal "Automated judgment of prose quality".

## Scope check

- Over-scope: none. This child adds `agent_workflows/question_schema.py` and tests, and updates `agent_workflows/question_inbox.py` only to re-export shared symbols (`QID_PATTERN`, `_has_disallowed_control_chars`, `question_fingerprint_v2`) and extract v2 option labels in `question_fingerprint`.
- Under-scope: none. Every R-02 field rule, all three `qid` scopes, the status-aware resolution rules, control-character stripping, v1 normalization, and fingerprint parity across `question_schema` and `question_inbox` are covered by E-01..E-05.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py`
- `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-02 as written in internal library modules (`agent_workflows/question_schema.py` and `agent_workflows/question_inbox.py`). User documentation for `aw oq` and `.aw/system/workflows/askme/askme.md` alignment are owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).

## Open questions

### OQ-01: Where does the v2 validator live?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: In a new leaf module `agent_workflows/question_schema.py`. Evidence: `agent_workflows/question_inbox.py::question_fingerprint` imports `runner_shared` lazily inside functions to avoid an import cycle, and child `95dor-gud91` (metadata-log open-question events) needs the validator inside `agent_workflows/artifact_meta.py`. A leaf module importing only stdlib plus `agent_workflows/term.py` and `agent_workflows/artifact_core.py` avoids both problems. RESOLVED 2026-12-06 by evidence: repository import structure (`agent_workflows/question_inbox.py::question_fingerprint` lazy import of `runner_shared`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-01 (field presence, types, scopes, and envelope). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests for: a valid `choice` payload; missing or wrong `schema`; each missing required field (with the diagnostic naming that field); non-mapping payload failing closed without raising; invalid `scope` raising `ValueError`; all three `qid` scopes (`artifact`, `worker`, `run`) including trailing-newline rejection (`"OQ-01\n"`); a bad `artifact_id`; `scope="run"` preserving `question_id`, `format`, and the other run-envelope keys while omitting unknown keys; and `option_labels` on both v2 object lists and v1 string lists. Paste `python3 -m mypy agent_workflows/question_schema.py` exiting 0.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-01 (cross-field rules, governance, and control-character safety). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests for: a valid `free_text` payload; a `choice` payload with 1 and with 9 options refused; a `free_text` payload with options or object recommendation refused; a bad strength refused; `recommendation_strength` disagreeing with `recommendation.strength` refused; a non-null `recommendation_absence_reason` beside an object recommendation refused; an out-of-range integer, non-matching string, and boolean (`True`/`False`) `recommendation.option` refused; `recommendation: null` with `"none"` and a reason accepted; `uncertainty: null` accepted and whitespace-only normalized to `None`; empty `evidence` without `evidence_none_reason` refused, `evidence` over 12 items refused, and non-empty `evidence` with non-null `evidence_none_reason` refused; valid, `None`, empty-list `[]`, and invalid `owner`, `finding_ids`, `carrier`, `carrier_evidence` (including leading `/`, `\`, `C:`, `..`, and `\n` refused), and `carrier_declined`; valid ANSI SGR escapes stripped cleanly in `clean` while non-SGR escape sequences and raw control characters in each R-02 text field are refused naming that field; and `strip_disallowed_control_chars` removing disallowed control chars while keeping `\n` and `\t`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-01 (resolution fields). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py` output showing passing tests for: valid `status: "resolved"` with both `"Z"` and `"+00:00"` UTC timestamps; naive and non-UTC (`"+05:00"`) `resolved_at` refused; `resolved_by: "user"` with missing, `None`, or blank `reason` normalized to `"No reason was given."`; `resolved_by: "evidence"` with missing, blank, or `"No reason was given."` refused; `status: "deferred"` accepted with `defer_trigger` and no `answer`/`resolved_by` (and with `resolution_source: "migration"`), and refused without `defer_trigger` or over 400 chars; `status: "open"` and `"stale"` accepted without resolution fields; `answer` over 4000 chars refused; unknown `resolution_source` refused; non-ISO `resolved_at` refused; and ANSI stripping plus control-character refusal on `answer`, `reason`, and `defer_trigger`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-01 (v1 normalization and fingerprint parity across v1 and v2). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py` output showing passing tests that: a v1 record with `options` and `option_details` normalizes to valid v2 `options[]` objects (missing or blank detail falls back to label); v1 records with `options: None` and `options: []` normalize to `free_text`; a v1 record with no `recommendation` or an unmatched string recommendation (even with `recommendation_strength: "strong"`) normalizes to `recommendation: null`, `recommendation_strength: "none"`, and a non-empty `recommendation_absence_reason` that passes `validate_question_v2`; an already-v2 record is idempotent under `normalize_v1_question`; an oversized v1 record (`len(text) > 2000`) is normalized without truncation so `question_schema.question_fingerprint_v2(normalize_v1_question(r)) == question_inbox.question_fingerprint_v2(normalize_v1_question(r)) == question_inbox.question_fingerprint(r["text"], r["options"])`; `question_inbox.question_fingerprint(v2["subject_and_purpose"], v2["options"])` equals `question_schema.question_fingerprint_v2(v2)`; and all pre-existing `tests/test_question_inbox.py` tests still pass.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-01 (whole child). Paste the actual output of `python3 -m pytest -o addopts="" -q tests/test_question_schema_v2.py tests/test_question_inbox.py` with its `N passed` line, `python3 -m mypy agent_workflows/question_schema.py agent_workflows/question_inbox.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval. This child has no item dependencies (`item_dependencies: none`). Scope fence (declared in `.aw/records/meta/26mew-ziv99.jsonl`): `agent_workflows/question_schema.py`, `agent_workflows/question_inbox.py`, `tests/test_question_schema_v2.py`, `tests/test_question_inbox.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 26mew-ziv99 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 26mew-ziv99 --actor <agent/model> --message <summary> --apply` after every validation item passes.
