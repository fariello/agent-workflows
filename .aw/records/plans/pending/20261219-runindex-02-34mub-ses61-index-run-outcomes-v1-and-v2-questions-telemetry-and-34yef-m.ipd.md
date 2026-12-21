---
id: 34mub-ses61
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/34mub-ses61.jsonl; use `aw show 34mub-ses61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Index run outcomes, v1 and v2 questions, telemetry, and 34yef-mak44-parity turn steps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete the remaining four table extractors in `agent_workflows/run_index.py` (`run_outcomes`, `run_questions`, `run_telemetry`, and `turn_steps`) on top of child `87nuf-yiz96`'s schema and privacy filter, so all nine run tables of specification `54kat-nex28` populate from local run directories using the runner's and analytics package's existing readers. Pair the extractors with behavioral tests for every table and a direct Structured Query Language (SQL) plus raw-byte privacy-canary audit of `.aw/state/index.db` proving zero sensitive values escape into any column, `extra_json`, or `payload_json`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Outcome, question, and telemetry table extractors

- [x] E-01 Implement `run_outcomes` and `run_questions` extractors in `agent_workflows/run_index.py` and wire them into `refresh_run_index` (`54kat-nex28 R-02`, `54kat-nex28 R-05`, `54kat-nex28 R-07`, `54kat-nex28 R-09`).
  1. Implement `_extract_run_outcomes(run_dir, run_id, state, repo_root, runs_root)`:
     - Read execute and verify outcome JSON files via `run_analytics_sources.read_outcomes(run_dir)` (`outcomes/<NN>-<id6>.json` and `outcomes/<NN>-<id6>-verification.json`), plus any attempt-scoped outcome files when present (`outcomes/<NN>-<id6>-attempt-<N>.json` and `outcomes/<NN>-<id6>-attempt-<N>-verification.json` or submission outcome paths recorded on an attempt). If `read_outcomes` returns non-empty `warnings` (such as `"outcome-unreadable"` or `"outcome-not-an-object"`) or an attempt-scoped outcome file is unreadable/malformed JSON, raise the per-run isolation error so the run lands in `incomplete_runs` (`54kat-nex28 R-05`).
     - Determine `item_position` from the filename `<NN>` prefix (matching owning `state["queue"]`) and `attempt_no` from the attempt-scoped filename/path when present; for legacy flat outcome files without an attempt number, use the owning queue item's highest attempt number at index time (or `1` when the item has no recorded attempts).
     - Compute `summary_digest` as the lowercase 64-character Secure Hash Algorithm 256-bit (SHA-256) hex digest of the `summary` string when present (`NULL` when absent or empty; never store summary prose anywhere in the row or `extra_json`).
     - Populate `outcome_role` (`"verify"` when the stem ends with `"-verification"`, else `"execute"`), `disposition`, `files_changed_json` (paths relativized/filtered), `tests_json`, `commits_json`, `starting_head`, `ending_head`, `pushed` (`1` if truthy, else `0`), `verdict` (`VERIFIED`, `BLOCKED`, `CORRECTION_REQUIRED`, or `NULL`), `corrections_made`, and recursively filtered remaining structured fields in `extra_json`.
  2. Implement `_extract_run_questions(run_dir, run_id, repo_root, runs_root)`:
     - Verify non-hidden `*.json` files under `questions/` and `answers/` parse as JSON dicts (isolating unreadable or malformed files into `incomplete_runs` because `question_inbox.read_questions` and `read_answers` silently skip exceptions), then read question and answer records through `question_inbox.read_questions(run_dir)` and `question_inbox.read_answers(run_dir)`, supporting both `aw.question/v1` and `aw.question/v2` schemas.
     - Validate `status` against `question_inbox.VALID_QUESTION_STATUSES` (`open`, `answered`, `stale`); derive `answered` when a matching answer file exists if the question record still reads `open` or preserve its recorded status when already valid; record `answered_at` from the matching answer file (`NULL` while open).
     - Populate `question_id`, `item_position` (from question `position` or parsed from `question_id` prefix), `id6` (from source key `artifact_id6`), `oq_id`, `action`, `created_at`, `answered_at`, `status`, `gates_verdict` as integer boolean `1 if bool(q.get("blocking", q.get("gates_verdict", True))) else 0` (handling both `v2` `blocking` and `v1` `gates_verdict` per `question_schema.py`), `fingerprint`, `artifact_hash`, and recursively filtered remaining structured fields in `extra_json`.
     - Strip all question and answer prose and identity keys (`text`, `subject_and_purpose`, `options` including every option `label` and `description`, `option_details`, `recommendation`, `recommendation_absence_reason`, `uncertainty`, `evidence`, `evidence_none_reason`, `artifact_summary`, `answer`, `previous_answer`, `sender`) and relativize or drop `artifact_path` through the recursive privacy filter so zero prose, identity handles, or external paths enter `run_questions`.
  - Depends on: none
  - Expected outcome: `refresh_run_index` populates `run_outcomes` and `run_questions` across flat/attempt-scoped outcomes and `aw.question/v1`/`v2` records with accurate `gates_verdict` mapping, corrupt-file isolation, and zero prose or path leakage.
  - Execution state: performed

- [x] E-02 Implement `_extract_run_telemetry(run_dir, run_id, repo_root, runs_root)` in `agent_workflows/run_index.py` and wire it into `refresh_run_index` (`54kat-nex28 R-02`, `54kat-nex28 R-03`, `54kat-nex28 R-05`, `54kat-nex28 R-07`).
  1. Read telemetry events through `run_analytics_sources.read_telemetry_events(run_dir)` (covering both `telemetry/*.jsonl` and top-level `telemetry.jsonl`). If `warnings` is non-empty (such as `"telemetry-line-unparseable"`), raise the per-run isolation error so the run lands in `incomplete_runs` (`54kat-nex28 R-05`).
  2. Restrict kept top-level keys strictly to `run_analytics_telemetry.ALLOWED_FIELDS`, nested `resources` keys strictly to `run_analytics_telemetry.ALLOWED_RESOURCE_FIELDS`, and nested `accelerators[]` entries strictly to `run_analytics_telemetry.ALLOWED_ACCELERATOR_FIELDS` (plus recursive privacy filtering) so unknown or sensitive keys can never enter `run_telemetry`.
  3. Filter to `event_kind in ("start", "end")` (skipping periodic `"sample"` telemetry records from `run_analytics_telemetry.EVENT_KINDS` so multiple samples never collide on primary key `(run_id, execution_id, event_kind)` per `54kat-nex28` Section 5.1) and index `start` and `end` records with `phase` (`"execute"` or `"validate"`), `item_position` (from `position`), `attempt_no` (from `attempt`), `at` (from `wall_timestamp`), `duration_seconds`, `cpu_seconds` (`resources.process_cpu_seconds`), `rss_bytes` (`resources.process_rss_bytes`), `load_1m` (`resources.load_average_1m`), `memory_available_bytes` (`resources.memory_available_bytes`), `probe_error_count`, and remaining allowlisted fields in `extra_json`.
  - Depends on: E-01
  - Expected outcome: `refresh_run_index` populates `run_telemetry` using `run_analytics_sources.read_telemetry_events` and all three `run_analytics_telemetry` allowlists without crashing on `"sample"` records.
  - Execution state: performed

### Task group 2: `turn_steps` extractor with `34yef-mak44` parity

- [x] E-03 Implement `_extract_turn_steps(run_dir, run_id, state, repo_root, runs_root)` in `agent_workflows/run_index.py` matching `34yef-mak44` parity rules and wire it into `refresh_run_index` (`54kat-nex28 G1`, `54kat-nex28 G3`, `54kat-nex28 R-02`, `54kat-nex28 R-08`).
  1. Reuse `run_dashboard.session_event_host`, `run_dashboard.tool_call_from_event`, and `run_dashboard._SESSION_NAME_RE` to discover and parse OpenCode (`oc`), Antigravity (`agy`), and Codex (`codex`) session JSONL logs (`sessions/*.jsonl`) without duplicating host-detection logic; when `session_event_host` returns `""` (for Kiro (`kiro`) or future registered hosts), fall back to a generic structured step/usage reader supporting standard `step_type`/`type`, `tool_name`, `duration_seconds`, `usage`/`tokens`, and `cost` fields rather than dropping those host logs.
  2. Define the closed `TURN_ROLES` tuple matching `34yef-mak44` R-03: `("execute", "verify", "correction", "carrier-verification", "gate-answer", "merge-conflict", "defect-reask", "questions-reask", "combined-red", "spec-anchor", "hook-refusal", "audit", "review", "review-step", "produce")`. Map session `log_suffix` (both `_SESSION_NAME_RE` `vpre == "verify"` and `role` groups) and queue-item `action` deterministically to `turn_role`: `review-orchestrator-correction-N`, `set-correction-N`, `conformance-correction-N`, and correction-packet suffixes map to `"correction"`; `review-step-NN-<label>` (including `-reask` and S6 pass `p02+`) maps to `"review-step"`; `questions-reask` maps to `"questions-reask"`; verify logs (`vpre == "verify"` or `role == "verify"`) map to `"verify"`; primary attempt logs map from item `action` (`"execute"`, `"review"`, `"produce"`, `"audit"`).
  3. Implement `34var-nim29` Prompt 1 deduplication: when both `<NN>-<id6>-attempt-<N>.jsonl` and `<NN>-<id6>-attempt-<N>-review-step-01-<label>.jsonl` exist for the same `(item_position, attempt_no)`, index that Prompt 1 turn once (preferring the `review-step-01` role when paired) rather than emitting duplicate rows. Assign 1-based dispatch-order `turn_index` among turns sharing `(run_id, item_position, attempt_no, turn_role)` and 1-based monotonic `step_index` per turn session.
  4. Parse standalone `AW-ITEM: <E-nn|V-nn>` lines outside fenced code blocks in assistant text events across host formats (without colliding with `AW-REVIEW:` or `AW-TIER:` last-line markers) to track the active `item_id` for subsequent steps; charge steps before the first marker or after an invalid item id to `"unattributed"`. Never store the assistant message text or any tool input/output in any column or `extra_json`.
  5. Map host token fields accurately, storing SQL `NULL` (never `0`) whenever a component was not reported by the host: OpenCode `cache.read`/`cache.write` to `tokens_cache_read`/`tokens_cache_write`; single `cache` or Antigravity `cache_read_tokens` or Codex `cached_input_tokens` to `tokens_cache_read` (subtracting `cached_input_tokens` from Codex `input_tokens` to avoid double counting); Antigravity `thinking_tokens` and OpenCode/Codex `reasoning`/`reasoning_tokens` to `tokens_reasoning`; per `34yef-mak44` R-03, record Antigravity host `output_tokens` unchanged in `tokens_output` while deriving fallback `tokens_total` on Antigravity as `input_tokens + output_tokens` (without adding `thinking_tokens` a second time, because Antigravity `output_tokens` already includes `thinking_tokens`); store `tokens_total` only when reported or derivable from reported components.
  6. Implement exact canonical base-10 decimal formatting (`format_canonical_decimal(value)`) using `decimal.Decimal(repr(value))` formatted without scientific notation (`^(0|[1-9][0-9]*)(\.[0-9]+)?$`, stripping redundant trailing fractional zeros so `5e-05` becomes `"0.00005"` and `1.50` becomes `"1.5"`). Store `cost_amount` and 3-letter uppercase International Organization for Standardization (ISO) 4217 `cost_currency` (`"USD"` for host-recorded bare numbers; both `NULL` when no cost was recorded).
  7. Populate PK `(run_id, item_position, attempt_no, turn_role, turn_index, step_index)` with `at`, `step_type`, `tool_name` (name only, zero arguments/output), `duration_seconds`, token columns, `cost_amount`, `cost_currency`, `item_id`, and filtered non-text structured metadata in `extra_json`. Keep `turn_steps.attempt_no` compatible with `34yef-mak44` `turns.attempt` join semantics.
  - Depends on: E-02
  - Expected outcome: `turn_steps` indexes deduplicated per-step rows across `oc`, `agy`, `codex`, and `kiro`/generic hosts with exact `34yef-mak44` parity and zero message text or tool I/O copied.
  - Execution state: performed

### Task group 3: Table parity tests and seeded privacy-canary audit

- [x] E-04 Add `tests/test_run_index_tables.py` and `tests/test_run_index_privacy.py` covering all nine tables, `turn_steps` parity, and seeded privacy-canary verification (`54kat-nex28 R-07`, `54kat-nex28 R-08`, `54kat-nex28 R-09`).
  1. Create `tests/test_run_index_tables.py` (marked `pytestmark = pytest.mark.core`) proving:
     - All nine run tables populate from a comprehensive multi-host fixture run and every non-excluded structured field exposed by `runner_shared.load_state` (run, item, attempt) and `collections/` appears either in a named column or in `extra_json`.
     - Every valid `events.jsonl` line produces one `run_events` row.
     - `run_outcomes` records SHA-256 `summary_digest` (never summary prose) and resolves `attempt_no` from attempt-scoped paths when present and from the item's last attempt for flat legacy files.
     - `run_questions` indexes both `aw.question/v1` (`gates_verdict`) and `aw.question/v2` (`blocking` -> `gates_verdict`) records with `status` in `VALID_QUESTION_STATUSES`, integer `0`/`1` `gates_verdict`, and `answered_at` (`NULL` when open).
     - `run_telemetry` indexes allowlisted `start`/`end` records, skips `"sample"` records without PK collision, and drops unallowlisted top-level, `resources`, and `accelerators` keys.
     - `run_files` records every uncopied text file (`prompts/`, `sessions/`, `execution-report.md`, `decisions-and-questions.md`, lane reports) with relative path, `file_role`, byte size, and SHA-256 `content_digest`, excluding `driver.lock`, `analytics/`, and structured inputs already indexed into the other eight tables.
     - `turn_steps` parity: fixture session logs covering OpenCode, Antigravity (confirming `output_tokens` unchanged and `tokens_total` without double-counting `thinking_tokens`), Kiro (generic fallback), and Codex, `34var-nim29` Prompt 1 pair (`attempt-1.jsonl` + `attempt-1-review-step-01-plan.jsonl`) indexed once, both verify log forms (`verify-attempt-1.jsonl` and `attempt-1-verify.jsonl`), multiple turns of the same role getting 1-based `turn_index` 1 and 2, unfenced `AW-ITEM: E-01` / `AW-ITEM: V-01` attribution (ignoring fenced code block `AW-ITEM: E-99` and `AW-REVIEW: DONE`) with pre-marker steps in `unattributed`, unreported tokens stored as SQL `NULL` (never `0`), and `cost = 5e-05` stored as `"0.00005"` with `cost_currency = "USD"`.
  2. Create `tests/test_run_index_privacy.py` (marked `pytestmark = pytest.mark.core`) with distinct seeded canary strings across a fixture run for every excluded class: `session_id`, `verify_session_id`, `set_sessions`, `session_turn_counts`, `argv`, `carrier_verification_prompt`, `defect_reask_prompt`, prompt file body, session assistant message text, tool input and tool output, `aw.question/v1` and `aw.question/v2` question and answer prose and identity fields (`text`, `subject_and_purpose`, `options` label/description, `option_details`, `recommendation`, `uncertainty`, `evidence`, `artifact_summary`, `answer`, `previous_answer`, `sender`), current OS username, bare local hostname (`socket.gethostname()`), and external absolute paths (in `repo`, `driver.path`, `worktree`, `log`, `verify_log`, `lane_root`, `lane_submission_root`, `artifact_path`, and nested event payloads).
     - Include a control assertion proving every seeded canary is present in the raw fixture files on disk before indexing.
     - After indexing into a real on-disk SQLite `.aw/state/index.db`, assert via BOTH (a) direct SQLite scan of every column of every row across all nine run tables AND (b) raw-byte scan of the SQLite `.aw/state/index.db` file bytes (`index_db.read_bytes()`) that zero seeded canary strings appear anywhere in the database (avoiding sole reliance on `aw sanitize`, which treats bare hostnames as `WARN` per `54kat-nex28` Section 9).
  - Depends on: E-03
  - Expected outcome: both test modules pass, proving complete nine-table coverage, `turn_steps` parity, and zero canary leakage in SQLite rows or raw database bytes.
  - Execution state: performed

- [x] E-05 Run targeted tests, type checks, bare core suite, leak sanitizer, and commit path-scoped.
  1. Run `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py`.
  2. Run `python3 -m mypy agent_workflows/run_index.py`.
  3. Run bare `python3 -m pytest` and `aw sanitize --agent`.
  4. Verify `git diff --cached --name-only` and commit only this plan's declared scope paths plus this plan through `aw commit 34mub-ses61 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: all listed suites, mypy, and the sanitizer pass, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `question_inbox.read_questions` and `question_inbox.read_answers` read `questions/*.json` and `answers/*.json` across both `aw.question/v1` and `aw.question/v2`; `question_inbox.VALID_QUESTION_STATUSES` is `frozenset(("open", "answered", "stale"))`.
- `run_analytics_sources.read_outcomes` reads `outcomes/*.json`, and `run_analytics_sources.read_telemetry_events` reads both `telemetry/*.jsonl` and `telemetry.jsonl`.
- `run_dashboard.session_event_host`, `run_dashboard.tool_call_from_event`, and `run_dashboard._SESSION_NAME_RE` handle OpenCode (`oc`), Antigravity (`agy`), and Codex (`codex`) session logs (`session_event_host` returns `""` for Kiro and future hosts, so `turn_steps` uses a generic structured-event fallback when it returns `""`).
- `run_analytics_telemetry.ALLOWED_FIELDS`, `ALLOWED_RESOURCE_FIELDS`, and `ALLOWED_ACCELERATOR_FIELDS` define the strict telemetry allowlists, `EVENT_KINDS` includes `"sample"` alongside `"start"` and `"end"`, and `run_analytics_telemetry.py` documents that `aw sanitize` treats bare hostnames as `WARN` rather than `fail`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `question_schema.py` and `question_inbox.py` | `aw.question/v2` uses `blocking` instead of `gates_verdict` and introduces prose/identity keys (`subject_and_purpose`, `options[].label`/`description`, `recommendation.reason`, `recommendation_absence_reason`, `evidence_none_reason`, `artifact_summary`, plus `previous_answer` and `sender` on answers) beyond v1. `gates_verdict` must read `q.get("blocking", q.get("gates_verdict", True))` and all v1/v2 prose and identity keys must be stripped before writing `run_questions`. |
| F-02 | `run_dashboard._agy_line`, `run_dashboard._codex_line`, and `34yef-mak44` R-03 | Antigravity includes `thinking_tokens` inside `output_tokens` (and `34yef-mak44` R-03 records host `output` unchanged while mapping `thinking_tokens` to `tokens_reasoning`, so fallback `tokens_total` sums `input_tokens + output_tokens` without adding `thinking_tokens` twice); Codex includes `cached_input_tokens` inside `input_tokens` (subtracted to avoid double counting). Unreported components must store SQL `NULL`, never `0`. |
| F-03 | `runner_shared.py` Prompt 1 review session naming | Multi-step review runs (`34var-nim29`) write both `attempt-N.jsonl` and `attempt-N-review-step-01-<label>.jsonl` for Prompt 1; deduplicating them prevents double-counting every Prompt 1 step in `turn_steps`. |
| F-04 | `run_analytics_telemetry.py` module docstring and `54kat-nex28` Section 9 | Default `aw sanitize` emits `WARN` (not `fail`) for bare hostnames, so `tests/test_run_index_privacy.py` must assert directly against SQLite rows and raw `index.db` bytes using seeded canaries paired with a raw-fixture control assertion. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `run_outcomes` and `run_questions` (v1/v2) extractors to `agent_workflows/run_index.py`.
2. `E-02`: Add `run_telemetry` extractor enforcing `run_analytics_telemetry` allowlists to `agent_workflows/run_index.py`.
3. `E-03`: Add `turn_steps` extractor with `34yef-mak44` parity (`turn_role`, `turn_index`, Prompt 1 dedup, `AW-ITEM`, `NULL` unreported tokens, canonical decimal `cost_amount` + ISO 4217 `cost_currency`) to `agent_workflows/run_index.py`.
4. `E-04`: Create `tests/test_run_index_tables.py` and `tests/test_run_index_privacy.py`.
5. `E-05`: Verify and commit path-scoped.

```mermaid
erDiagram
    RUNS ||--o{ RUN_ITEMS : "queued"
    RUN_ITEMS ||--o{ ATTEMPTS : "tried"
    ATTEMPTS ||--o{ TURN_STEPS : "took steps"
    ATTEMPTS ||--o{ RUN_OUTCOMES : "reported"
    RUNS ||--o{ RUN_EVENTS : "logged"
    RUNS ||--o{ RUN_QUESTIONS : "asked"
    RUNS ||--o{ RUN_TELEMETRY : "measured"
    RUNS ||--o{ RUN_FILES : "kept text in"
```

```mermaid
flowchart TD
    Scan["Discover sessions/*.jsonl via run_dashboard._SESSION_NAME_RE"] --> Dedup{"34var-nim29 Prompt 1 pair present?"}
    Dedup -->|Yes| One["Deduplicate attempt-N and review-step-01 into one turn"]
    Dedup -->|No| Role["Map vpre/role suffix and item action to closed TURN_ROLES"]
    One --> Role
    Role --> Host{"session_event_host returns oc, agy, or codex?"}
    Host -->|Yes| ParseHost["Parse host step, tool_name, tokens, and cost"]
    Host -->|No| ParseGen["Use generic structured-event fallback (kiro/future)"]
    ParseHost --> Marker["Track unfenced AW-ITEM marker; default unattributed"]
    ParseGen --> Marker
    Marker --> Norm["Apply NULL-unreported tokens and canonical decimal cost_amount + ISO 4217 currency"]
    Norm --> Privacy["Strip message text and tool I/O; insert turn_steps row"]
```

## Deferred / out of scope (with reason)

- The artifact-to-run query API, CLI `--with-runs` integration, and `runs_indexed == 0` -> `unknown` coverage disclosure are assigned to sibling child `57faf-dun31` (Order 03).
  - Carrier: 57faf-dun31
- Migrating `aw runs analyze` onto the SQLite run tables is assigned to sibling child `79yus-tak74` (Order 04).
  - Carrier: 79yus-tak74
- Documentation updates, cold/warm benchmark measurement, and whole-Set validation are assigned to sibling child `28sut-fag42` (Order 05).
  - Carrier: 28sut-fag42

## Scope check

- Over-scope: none. Only `agent_workflows/run_index.py` and its two new dedicated test modules are touched.
- Under-scope: none. All four remaining tables (`run_outcomes`, `run_questions`, `run_telemetry`, `turn_steps`) and the full privacy-canary audit are delivered here.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/run_index.py` (`V-05`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `54kat-nex28` requirements `R-07`, `R-08`, and `R-09` (plus `G1`, `G3`, `R-02`) and proves `AC-01`, `AC-05`, `AC-06`, and `AC-07`. Documentation sync is performed by sibling child `28sut-fag42`.

## Open questions

None open on this plan. Every schema column, `turn_role` token, `AW-ITEM` rule, decimal format, and excluded privacy class is specified directly by `54kat-nex28` Sections 4, 5, and 6 and `34yef-mak44` R-03/R-05/R-06.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_run_index_tables.py` showing `run_outcomes` (flat legacy fallback to last attempt, attempt-scoped path precedence, SHA-256 `summary_digest` with zero summary prose) and `run_questions` (`aw.question/v1` and `aw.question/v2`, `status` in `VALID_QUESTION_STATUSES`, integer `0`/`1` `gates_verdict`, `answered_at` populated or `NULL`) passing (`54kat-nex28 AC-01`, `54kat-nex28 AC-05`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_run_index_tables.py tests/test_run_index_privacy.py`:
      `tests/test_run_index_tables.py::test_run_outcomes_flat_fallback_attempt_scoped_precedence_and_summary_digest PASSED [100%]`
      `tests/test_run_index_tables.py::test_run_questions_v1_and_v2_statuses_gates_verdict_and_isolation PASSED [ 42%]`
      `7 passed in 0.64s`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_run_index_tables.py` showing `run_telemetry` indexing `start` and `end` records across `execute` and `validate` phases, skipping `"sample"` records without PK collision, and dropping unallowlisted top-level, `resources`, and `accelerators` fields (`54kat-nex28 AC-01`, `54kat-nex28 AC-05`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_run_index_tables.py tests/test_run_index_privacy.py`:
      `tests/test_run_index_tables.py::test_run_telemetry_allowlists_phases_sample_skip_and_isolation PASSED [ 71%]`
      `7 passed in 0.64s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_run_index_tables.py` proving `turn_steps` parity: `34var-nim29` Prompt 1 deduplication (`attempt-N.jsonl` + `attempt-N-review-step-01-<label>.jsonl` indexed once), closed `turn_role` mapping (including both verify log filename forms), 1-based `turn_index` and `step_index`, unfenced `AW-ITEM` attribution (`item_id` vs `unattributed`), Antigravity unchanged `output_tokens` without double-counting `thinking_tokens`, generic Kiro fallback, SQL `NULL` for unreported tokens (never `0`), and canonical non-scientific base-10 decimal `cost_amount` (`"0.00005"` for `5e-05`) with ISO 4217 `cost_currency` (`54kat-nex28 AC-06`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_run_index_tables.py tests/test_run_index_privacy.py`:
      `tests/test_run_index_tables.py::test_turn_steps_parity_across_hosts_dedup_roles_aw_item_tokens_and_cost PASSED [ 57%]`
      `7 passed in 0.64s`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pytest output from `tests/test_run_index_tables.py` (all nine tables populated, all non-excluded `load_state` and `collections/` fields present, all `events.jsonl` lines indexed, all uncopied text files in `run_files` excluding `driver.lock`, `analytics/`, and structured inputs) (`54kat-nex28 AC-05`) AND from `tests/test_run_index_privacy.py` proving the raw-fixture control assertion passed and zero seeded canaries (`session_id`, `verify_session_id`, `set_sessions`, `session_turn_counts`, `argv`, `carrier_verification_prompt`, `defect_reask_prompt`, session text, tool I/O, v1/v2 question/answer prose and identity fields including `options`, `artifact_summary`, `previous_answer`, `sender`, username, bare hostname, external absolute paths) appeared in any SQLite column, `extra_json`, `payload_json`, or raw `index.db` bytes (`54kat-nex28 AC-07`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_run_index_tables.py tests/test_run_index_privacy.py`:
      `tests/test_run_index_tables.py::test_all_nine_tables_populated_load_state_coverage_events_and_run_files PASSED [ 85%]`
      `tests/test_run_index_privacy.py::test_seeded_privacy_canaries_zero_leak_in_sqlite_rows_and_raw_db_bytes PASSED [ 14%]`
      `tests/test_run_index_privacy.py::test_real_os_username_and_bare_hostname_never_leak_into_index_db PASSED [ 28%]`
      `7 passed in 0.64s`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste final summary lines of the targeted pytest run, `python3 -m mypy agent_workflows/run_index.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 34mub-ses61`.
  - Observed evidence:
    - Targeted pytest (`python3 -m pytest -o addopts="" -q -n auto tests/test_run_index_core.py tests/test_run_index_tables.py tests/test_run_index_privacy.py`): `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `13 passed in 4.75s` (exit 0).
    - `python3 -m mypy agent_workflows/run_index.py`: `Success: no issues found in 1 source file` (exit 0).
    - Bare `python3 -m pytest`: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `3679 passed, 1 skipped, 7 warnings in 23.70s` (exit 0; core tier under 30.00s budget).
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12367,"findings":0,"evidence":["leak-scan"],"next":null}` (exit 0).
    - `git diff --cached --name-only`: `(empty index before aw commit)` — committed path-scoped via `aw commit 34mub-ses61 -- agent_workflows/run_index.py tests/test_run_index_tables.py tests/test_run_index_privacy.py .aw/records/plans/pending/20261219-runindex-02-34mub-ses61-index-run-outcomes-v1-and-v2-questions-telemetry-and-34yef-m.ipd.md`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `87nuf-yiz96` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 34mub-ses61`): `agent_workflows/run_index.py`, `tests/test_run_index_tables.py`, `tests/test_run_index_privacy.py`, plus this plan; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` in the two-way scope reconciliation at finalize. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 34mub-ses61 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 34mub-ses61 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
