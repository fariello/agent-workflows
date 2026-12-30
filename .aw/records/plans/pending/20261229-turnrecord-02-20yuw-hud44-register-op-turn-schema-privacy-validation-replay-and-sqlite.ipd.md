---
id: 20yuw-hud44
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/20yuw-hud44.jsonl; use `aw show 20yuw-hud44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register op: turn schema, privacy validation, replay, and SQLite turns cache tables

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Register the tracked `op: turn` metadata log operation in `agent_workflows/artifact_meta.py` to implement specification `11dih-koc76` goals `11dih-koc76 G1` and `11dih-koc76 G2`. This delivers five mandatory requirements: `11dih-koc76 R-01` (op registration, supported artifact types, actor rule, and duplicate turn-identity refusal), `11dih-koc76 R-03` (`items`, `attribution`, and `attribution_errors` payload invariants), `11dih-koc76 R-04` (stored `{amount, currency}`, `cost_source`, and `price_rate_set` invariants), `11dih-koc76 R-05` (`turns` and `turn_items` SQLite cache tables, `LOADER_VERSION` bump from `"log_v11"` to `"log_v12"`, unique turn-identity index, cross-log collision defect reporting, and SQLite read helpers), and `11dih-koc76 R-08` (writer and deterministic cross-machine replay security and privacy validation). Update the seven existing registry and cache-table-count test modules so the test suite remains green immediately on merge.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: op: turn registration, validation, replay, SQLite cache tables, and tests

- [x] E-01 Move `"turn"` from `RESERVED_OPS` to `COVERED_OPS`, register `OP_PAYLOAD_SCHEMAS["turn"]`, and enforce artifact-type and `actor` rules in `agent_workflows/artifact_meta.py` (`11dih-koc76 G1`, `11dih-koc76 R-01`).
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::RESERVED_OPS` becomes `()` and `"turn"` joins `COVERED_OPS`. Widen `OP_PAYLOAD_SCHEMAS`'s type annotation to `Dict[str, Dict[str, Tuple[Union[type, Tuple[type, ...]], bool]]]` (formatting tuple type names safely rather than calling `req_type.__name__` directly so `mypy` stays clean) and register `OP_PAYLOAD_SCHEMAS["turn"]` with required keys `run_id` (`str`), `item_position` (`int`), `attempt` (`int`), `turn_role` (`str`), `turn_index` (`int`), `host` (`str`), `started_at` (`str`), `step_count` (`int`), `outcome` (`str`), `items` (`list`), `attribution` (`str`), and `attribution_errors` (`int`), plus optional keys `model` (`str`), `requested_model` (`str`), `variant` (`str`), `ended_at` (`str`), `wall_seconds` (`(int, float)`), `tokens` (`dict`), `cost` (`dict`), `cost_source` (`str`), and `price_rate_set` (`str`). Export closed constants `TURN_ARTIFACT_TYPES = frozenset(("ipd", "spec", "backlog", "prompt", "research"))`, `TURN_OUTCOMES = frozenset(("succeeded", "failed", "refused", "stalled", "interrupted"))`, `TURN_COST_SOURCES = frozenset(("host-recorded", "priced"))`, and `TURN_TOKEN_KEYS = frozenset(("input", "output", "cache_read", "cache_write", "reasoning", "total"))`, importing `TURN_ROLES`, `CANONICAL_DECIMAL_RE`, and `ISO_4217_RE` from `agent_workflows/turn_telemetry.py`. Both writer and replay enforce that `op: turn` appears only on `TURN_ARTIFACT_TYPES` (refusing unknown types and non-queueable types) and that `actor.tool` is a non-empty driver/importer identifier while `actor.model` is strictly absent.
  - Execution state: performed

- [x] E-02 Implement structural, numeric, currency, duplicate-identity, and `11dih-koc76 R-08` security and privacy validation for `op: turn` across `validate_event`, `validate_new_events`, and `replay` in `agent_workflows/artifact_meta.py` (`11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-08`).
  - Depends on: E-01
  - Expected outcome: `_validate_turn_event` enforces strict key allowlists at every nesting depth (top-level event payload, `tokens` subset of `TURN_TOKEN_KEYS` and non-empty when present, `cost` exact keys `("amount", "currency")`, each `items[]` dict required `("item_id", "step_count")` and optional `("tokens", "cost", "wall_seconds")`, `items[].tokens`, and `items[].cost`), rejecting any extra or forbidden key (`session_id`, `verify_session_id`, `argv`, prompt bodies, tool I/O, or unknown keys) and rejecting `None` or empty/untrimmed strings for required (`run_id`, `host`) or present optional (`model`, `requested_model`, `variant`, `price_rate_set`) metadata strings. Value invariants reject: booleans masquerading as integers or floats; non-finite (`NaN`/`Infinity`) or negative `wall_seconds` on turns or items; `item_position < 1`, `attempt < 1`, `turn_index < 1`, `step_count < 0`, `attribution_errors < 0`; invalid `turn_role` (outside `turn_telemetry.TURN_ROLES`) or `outcome` (outside `TURN_OUTCOMES`); malformed Coordinated Universal Time (UTC) ISO-8601 `started_at`/`ended_at` (`_RFC3339_RE`), `datetime.fromisoformat(ended_at) < datetime.fromisoformat(started_at)` (parsed UTC comparison, never raw lexicographic comparison), or `wall_seconds` present while `ended_at` is absent; non-integer or negative token components; invalid `{amount, currency}` (must match `CANONICAL_DECIMAL_RE` and `ISO_4217_RE`, never JSON float or scientific notation); `cost`/`cost_source`/`price_rate_set` mismatch (`cost` and `cost_source` must appear together; `price_rate_set` is required iff `cost_source == "priced"` and forbidden for `"host-recorded"`); empty `items` list, duplicate or invalid `item_id` (must be `E-*`, `V-*`, or `"unattributed"`), `attribution != "self-reported"`, `items[].tokens` key set differing from reported turn `tokens` keys (omitted iff turn `tokens` is absent), or `items` not summing to turn `step_count` (exact `int`), each reported `tokens` component (exact `int`), exact `Decimal` `cost` (with `items[].cost` required iff turn `cost` is present and in the same currency), or `wall_seconds` (required iff turn `wall_seconds` is present, reconciled within `math.isclose(..., rel_tol=0.0, abs_tol=1e-6)` / exact `Decimal(repr(...))` to avoid IEEE-754 float false refusals). Writer validation (`validate_new_events`, passing `ruleset` and `skip_leak_check=False`) enforces `_check_string_safety`, `_check_no_absolute_paths_in_text`, and `_check_leak_sanitizer` (full `_writer_ruleset`) on all metadata strings (`host`, `model`, `requested_model`, `variant`, `run_id`, `price_rate_set`, `items[].item_id`, `cost.currency`) and checks for duplicate `(run_id, item_position, attempt, turn_role, turn_index)` within the new event batch; deterministic cross-machine `replay()` calls `_validate_turn_event(..., ruleset=None, skip_leak_check=True)` so it enforces strict allowlists, forbids disallowed control/bidi characters, rejects absolute host path patterns (`find_absolute_path_in_text`), validates all invariants, and refuses duplicate `(run_id, item_position, attempt, turn_role, turn_index)` across the full log (which `append()` also invokes over `existing_lines + prepared_events` before writing) without running machine-local leak rulesets during replay.
  - Execution state: performed

- [x] E-03 Add `turns` and `turn_items` SQLite tables, bump `LOADER_VERSION` to `"log_v12"`, project `op: turn` events with cross-log collision defect reporting, and add SQLite read helpers in `agent_workflows/artifact_meta.py` (`11dih-koc76 G2`, `11dih-koc76 R-05`).
  - Depends on: E-02
  - Expected outcome: `CACHE_TABLES_4_5A` adds `"turn_items"` and `"turns"` in alphabetical order (44 tables total) and `LOADER_VERSION` bumps from `"log_v11"` to `"log_v12"` so older `.aw/state/index.db` files rebuild automatically. `generate_schema` creates `turns` and `turn_items` matching the primary keys and columns in Section 5.2 of specification `11dih-koc76`, with `CREATE UNIQUE INDEX IF NOT EXISTS idx_turns_identity ON turns(run_id, item_position, attempt, turn_role, turn_index);` (and supporting index on `turn_items(item_id)` for fast V-item queries), storing absent optional metadata and unreported token components as SQLite `NULL` (never `0` or `""`). `_delete_artifact_projection` and `_load_sources` (including the `role == "removed"` log branch) delete `turns` and `turn_items` rows per `id6`. During `role == "log"` projection in `_load_sources`, wrap each log's projection in a SQLite `SAVEPOINT` and insert `turns` rows with plain `INSERT INTO turns` (NEVER `INSERT OR REPLACE`, which would silently evict an earlier artifact's conflicting row on `idx_turns_identity`); if two distinct artifact logs contain a conflicting `(run_id, item_position, attempt, turn_role, turn_index)`, roll back the colliding log's savepoint (leaving zero partial projection rows for the colliding artifact while keeping the earlier valid artifact's `turns` row intact), query the existing `(id6, seq)` for that identity to build a structured metadata defect message naming the conflicting identity and both artifact IDs, mark the colliding artifact invalid in `files` and `artifacts(valid=0, defect=...)`, and complete cache rebuild without raising an unhandled `sqlite3.IntegrityError`. Export clone-safe read helpers `query_turns(*, id6=None, run_id=None, turn_role=None, host=None, model=None, project_context=None)` (ordered by `(id6, seq)`) and `query_turn_items(*, id6=None, item_id=None, item_prefix=None, turn_role=None, project_context=None)` (joining `turns` when `turn_role` is supplied, ordered by `(id6, turn_seq, item_id)`), both using `_open_for_read` + `_maybe_check_freshness` so they honor `scan_once()` and `ephemeral_if_uninitialized()` and return decoded dictionaries matching Section 5.2 columns.
  - Execution state: performed

- [x] E-04 Update the seven existing registry and cache-table-count test modules (`tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_finalize.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`) for `op: turn`, 44 cache tables, and `LOADER_VERSION = "log_v12"` (`11dih-koc76 R-01`, `11dih-koc76 R-05`).
  - Depends on: E-03
  - Expected outcome: `tests/test_artifact_meta_registry.py` and `tests/test_artifact_meta_finalize.py` verify `"turn"` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS` and `RESERVED_OPS == ()`, and all six cache-table-count test modules update `len(meta.CACHE_TABLES_4_5A)` from `42` to `44` (including `"turns"` and `"turn_items"`) and `"log_v12"`.
  - Execution state: performed

- [x] E-05 Add `tests/test_artifact_meta_turn.py` (proposed) covering `op: turn` schema, actor and type rules, `11dih-koc76 R-08` writer and replay security/privacy validation, SQLite `turns`/`turn_items` projection, `log_v11` rebuild, cross-log collision defect handling, and query helpers (`11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-05`, `11dih-koc76 R-08`).
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_artifact_meta_turn.py` passes all assertions for: valid `op: turn` on all five queueable types (`ipd`, `spec`, `backlog`, `prompt`, `research`) and refusal on unknown/non-queueable types; `actor.tool` required and `actor.model` forbidden; absent optional fields (`model`, `requested_model`, `variant`, cut-off `ended_at`/`wall_seconds`, unreported token components) omitted in JSONL and `NULL` in SQLite (and empty `""` optional strings or empty `tokens: {}` refused); `NaN`/`Infinity` `wall_seconds` refused, IEEE-754 multi-item `wall_seconds` splits (e.g. `0.1 + 0.2 = 0.3`) accepted, and mixed `Z` vs `+00:00` UTC timestamp comparisons handled accurately; exact canonical decimal and ISO 4217 cost validation (refusing floats, scientific notation, trailing fractional zeros, invalid currency codes, `price_rate_set` on `host-recorded`, or missing `price_rate_set` on `priced`); duplicate `(run_id, item_position, attempt, turn_role, turn_index)` refusal within a new batch and across existing log events via `append()` and `replay()`; writer refusal of leak-sanitizer hits, control characters, and absolute paths on metadata strings; writer and replay refusal of forbidden nested keys (`session_id`, `verify_session_id`, `argv`, prompt text, tool I/O), control characters, and absolute paths without running machine-local leak rulesets during replay; automatic rebuild of a pre-existing `log_v11` `index.db` to `log_v12` with `turns`, `turn_items`, and `idx_turns_identity`; cross-log turn-identity collision reported as a metadata defect naming both artifact IDs while keeping the earlier valid artifact's `turns` row intact and leaving zero partial `turns`/`turn_items` rows for the colliding artifact; log removal deleting `turns`/`turn_items`; and `query_turns` / `query_turn_items` filtering (including `turn_role` join and `ephemeral_if_uninitialized()`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_meta.py::RESERVED_OPS` currently holds `("turn",)`, `LOADER_VERSION` is `"log_v11"`, and `CACHE_TABLES_4_5A` lists 42 tables (established by executed plan `42buh-dik66` for specification `34yef-mak44`).
- Exactly seven existing test modules assert `RESERVED_OPS` containing `"turn"` or `len(meta.CACHE_TABLES_4_5A) == 42`: `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_finalize.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, and `tests/test_run_index_performance.py`.
- `agent_workflows/artifact_meta.py::_validate_finalize_event` (from `42buh-dik66`) establishes the exact pattern for pairing strict closed-key validation in `validate_event`, full writer leak-sanitizer validation in `validate_new_events`, and deterministic cross-machine validation in `replay()` without machine-local username or hostname false positives.
- `agent_workflows/run_index.py::_TRACKED_EXECUTION_QUERIES` already includes `("turns", "SELECT * FROM turns WHERE id6 = ?")` and `("turn_items", "SELECT * FROM turn_items WHERE id6 = ?")`, so adding both tables to `artifact_meta.py` immediately surfaces tracked rows through `query_artifact_runs`.
- `agent_workflows/ipd_lifecycle.py::_collect_prior_turn_seqs` already scans `.aw/records/meta/<id>.jsonl` for `op == "turn"` events and populates `op: finalize`'s `turns` sequence list automatically.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Unlike `op: finalize` (which is IPD-only and paired with `transition -> executed`), `op: turn` is valid on all five runner-queueable artifact types (`ipd`, `spec`, `backlog`, `prompt`, `research`), may appear in its own append group at any lifecycle state (including post-finalize on terminal logs), and forbids `actor.model` so the writing driver (`actor.tool`) stays distinct from the executed `model`.
- Because `turns` carries a unique index across the entire database on `(run_id, item_position, attempt, turn_role, turn_index)` while logs are loaded per artifact in `_load_sources`, a corrupt duplicate across two distinct artifact logs would raise `sqlite3.IntegrityError` unless `_load_sources` catches the collision and records a metadata defect on the colliding artifact record per `11dih-koc76 R-05`.

## Proposed changes (ordered, validatable)

### Entities and SQLite cache projection model

```mermaid
erDiagram
    ARTIFACTS ||--o{ TURNS : "worked on in"
    TURNS ||--|{ TURN_ITEMS : "split by item"
    PLAN_ITEMS |o--o{ TURN_ITEMS : "charged to"
    TURNS {
        text id6 PK
        int seq PK
        text run_id
        int item_position
        int attempt
        text turn_role
        int turn_index
        text host
        text model
        text requested_model
        text variant
        text started_at
        text ended_at
        real wall_seconds
        int step_count
        int tokens_input
        int tokens_output
        int tokens_cache_read
        int tokens_cache_write
        int tokens_reasoning
        int tokens_total
        text cost_amount
        text cost_currency
        text cost_source
        text price_rate_set
        text outcome
        int attribution_errors
    }
    TURN_ITEMS {
        text id6 PK
        int turn_seq PK
        text item_id PK
        int step_count
        int tokens_input
        int tokens_output
        int tokens_cache_read
        int tokens_cache_write
        int tokens_reasoning
        int tokens_total
        text cost_amount
        text cost_currency
        real wall_seconds
    }
```

### Validation and cache-load flow

```mermaid
flowchart TD
    Ev["op: turn event"] --> Val["validate_event + _validate_turn_event (closed keys, types, decimals, sums, no control chars, no abs paths)"]
    Val -->|"writer (validate_new_events)"| WLeak["Full _writer_ruleset leak check on metadata strings + per-log duplicate turn-identity check"]
    Val -->|"replay()"| RCheck["Deterministic cross-machine validation (no machine-local leak ruleset) + per-log duplicate turn-identity check"]
    WLeak --> Write["Append JSONL line to meta/<id6>.jsonl"]
    RCheck --> Load["_load_sources inserts turns + turn_items (idx_turns_identity)"]
    Load --> Coll{"Cross-log unique conflict on (run_id, item_position, attempt, turn_role, turn_index)?"}
    Coll -->|"no"| OK["Cache ready (LOADER_VERSION = log_v12)"]
    Coll -->|"yes"| Def["Record metadata defect on conflicting artifact; continue cache rebuild"]
```

### Ordered changes

1. **Op registration and constants (`agent_workflows/artifact_meta.py`):**
   - Set `RESERVED_OPS = ()`, add `"turn"` to `COVERED_OPS`, widen `OP_PAYLOAD_SCHEMAS`'s type annotation for tuple type specs, add `OP_PAYLOAD_SCHEMAS["turn"]`, and export `TURN_ARTIFACT_TYPES`, `TURN_OUTCOMES`, `TURN_COST_SOURCES`, and `TURN_TOKEN_KEYS`.
2. **Event validation and replay (`agent_workflows/artifact_meta.py`):**
   - Add `_validate_turn_event` and invoke it from `validate_event`, `validate_new_events` (with `_writer_ruleset` and `skip_leak_check=False`), and `replay()` (with `ruleset=None` and `skip_leak_check=True`).
   - Enforce `actor.tool` non-empty, `actor.model` absent, closed key allowlists at every nesting level (including 6-key `TURN_TOKEN_KEYS`, non-empty `tokens`, exact `items[].tokens` key match, and `E-*`/`V-*`/`unattributed` `items[].item_id`), parsed UTC ISO-8601 timestamp ordering (`started_at <= ended_at`), finite non-negative `wall_seconds` coupled to `ended_at`, non-negative integer tokens, canonical decimal `{amount, currency}`, `cost_source`/`price_rate_set` coupling, `items` reconciliation to turn totals (exact `int`/`Decimal` for steps/tokens/cost and float-safe tolerance for `wall_seconds`), intra-batch and per-log duplicate `(run_id, item_position, attempt, turn_role, turn_index)` refusal (via `validate_new_events` and `replay()`), writer `_check_leak_sanitizer` on metadata strings, and replay-safe control-character and absolute-path checks without machine-local leak rulesets.
   - Collect `turns_rows` and `turn_items_rows` during `replay()`.
3. **Cache schema, `LOADER_VERSION`, collision handling, and queries (`agent_workflows/artifact_meta.py`):**
   - Add `"turn_items"` and `"turns"` to `CACHE_TABLES_4_5A` (44 tables), bump `LOADER_VERSION = "log_v12"`, add DDL and `idx_turns_identity` plus `idx_turn_items_item_id` in `generate_schema`.
   - Update `_delete_artifact_projection` and `_load_sources` (including `role == "removed"`) to manage `turns` and `turn_items` rows, using per-log `SAVEPOINT` and plain `INSERT INTO turns` (never `INSERT OR REPLACE`) so cross-log `sqlite3.IntegrityError` on `idx_turns_identity` rolls back partial rows, leaves the earlier valid artifact's rows intact, and records a metadata defect naming both artifact IDs rather than aborting cache rebuild.
   - Add clone-safe `query_turns` and `query_turn_items` query helpers over `.aw/state/index.db` (using `_open_for_read` + `_maybe_check_freshness` and joining `turns` for `turn_role` filtering).
4. **Tests:**
   - Update the seven existing registry/table-count test modules and add `tests/test_artifact_meta_turn.py` (proposed).

## Deferred / out of scope (with reason)

- `meta_log_append_gate.py` comment cleanup and terminal-log `op: turn` verification, plus `turn_recording.py` extraction, single-copy routing, and crash importer: owned by child `49puh-cin85`.
  - Carrier: 49puh-cin85
- Runner prompt updates and driver turn-event emission across `oc`, `agy`, `kiro`, and `codex`: owned by child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
- CLI commands (`aw runs import-turns`, clone-safe `aw runs turns`), `aw show --with-runs` rendering, and documentation updates: owned by children `66cut-mow28` and `87xec-raz90`.
  - Carrier: 66cut-mow28

## Scope check

- Over-scope: none. Modifies only `agent_workflows/artifact_meta.py`, one new test module (`tests/test_artifact_meta_turn.py`), and the seven existing test modules whose assertions directly pin `RESERVED_OPS` or `len(CACHE_TABLES_4_5A) == 42`.
- Under-scope: none. Delivers every `artifact_meta.py` schema, privacy, replay, SQLite cache, and upgrade requirement of specification `11dih-koc76` (`R-01`, `R-03`, `R-04`, `R-05`, `R-08`).

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_artifact_meta_turn.py tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py tests/test_artifact_meta_replay.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/artifact_meta.py`
- Repository checks: `aw check --agent` and `aw check meta --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and governs this plan; no spec amendment is needed.
- Documentation updates are owned by child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` defines exact column names, primary keys, unique index keys, payload invariants, and writer-versus-replay security rules.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_turn.py` output confirming (`11dih-koc76 AC-01`) `"turn"` is in `COVERED_OPS` and `OP_PAYLOAD_SCHEMAS`, `RESERVED_OPS == ()`, all five queueable artifact types (`ipd`, `spec`, `backlog`, `prompt`, `research`) are accepted while unknown types are refused, and `actor.tool` is required while `actor.model` is refused.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_turn.py
    Using --randomly-seed=2951317064
    collected 76 items
    tests/test_artifact_meta_registry.py ................................... [ 46%]
    .                                                                        [ 47%]
    tests/test_artifact_meta_turn.py ....................................... [ 98%]
    .                                                                        [100%]
    ============================== 76 passed in 0.87s ==============================
    ```
    Covers `test_op_schema_finalize_and_turn_registered`, `test_turn_op_registration_constants_and_schema`, `test_turn_accepted_on_all_five_queueable_artifact_types`, `test_turn_refused_on_non_queueable_and_unknown_artifact_types`, `test_turn_actor_tool_required_and_actor_model_forbidden`, and `test_turn_accepts_every_canonical_turn_role`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_turn.py` output confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-06`) duplicate `(run_id, item_position, attempt, turn_role, turn_index)` is refused within a batch and across existing log events (`append` and `replay`), `NaN`/`Infinity` `wall_seconds` and empty optional strings or `tokens: {}` are refused while IEEE-754 float `wall_seconds` splits and mixed `Z`/`+00:00` UTC timestamps validate accurately, canonical decimal and ISO 4217 cost invariants enforce on both turn `cost` and `items[].cost` (`host-recorded` forbids `price_rate_set`, `priced` requires `price_rate_set`), writer validation refuses leak-sanitizer hits, control characters, and absolute paths on metadata strings, and both writer and deterministic replay refuse forbidden keys (`session_id`, `verify_session_id`, `argv`, prompt text, tool I/O) at every nesting depth, control characters, and absolute host paths without running machine-local leak rulesets during replay.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_turn.py
    Using --randomly-seed=1350558956
    collected 40 items
    tests/test_artifact_meta_turn.py ....................................... [ 97%]
    .                                                                        [100%]
    ============================== 40 passed in 0.66s ==============================
    ```
    Covers `test_turn_optional_fields_absent_vs_empty_or_null`, `test_turn_booleans_nan_infinity_and_wall_seconds_reconciliation`, `test_turn_utc_timestamp_comparison_handles_mixed_z_and_plus_zero`, `test_turn_canonical_decimal_currency_and_cost_source_invariants`, `test_turn_items_key_and_reconciliation_invariants`, `test_turn_duplicate_identity_refused_in_batch_append_and_replay`, and `test_turn_r08_security_and_privacy_writer_vs_deterministic_replay`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_turn.py` output confirming (`11dih-koc76 AC-04`, `11dih-koc76 AC-05`) 44 cache tables, `LOADER_VERSION == "log_v12"`, `turns` and `turn_items` projection with `NULL` (never `0`) for unreported tokens and optional metadata, log removal cleanup, automatic rebuild of a `log_v11` `index.db`, cross-log turn-identity collision reported as a metadata defect naming both artifact IDs while preserving the earlier valid artifact's `turns` rows and leaving zero partial rows for the colliding artifact, and clone-safe `query_turns` / `query_turn_items` filtering (including `turn_role` join and `ephemeral_if_uninitialized()`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_cache.py tests/test_artifact_meta_turn.py
    Using --randomly-seed=2431152453
    collected 67 items
    tests/test_artifact_meta_cache.py ...........................            [ 40%]
    tests/test_artifact_meta_turn.py ....................................... [ 98%]
    .                                                                        [100%]
    ============================== 67 passed in 1.44s ==============================
    ```
    Covers `test_schema_log_v12_tables_indexes_and_log_v11_rebuild`, `test_sqlite_projection_null_unreported_and_log_removal_cleanup`, `test_cross_log_turn_identity_collision_records_defect_and_preserves_valid_artifact`, and `test_query_turns_and_query_turn_items_filters_and_ephemeral_clone_safety`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py` output confirming (`11dih-koc76 AC-05`) zero failures across all seven updated test modules.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_registry.py tests/test_artifact_meta_finalize.py tests/test_artifact_meta_cache.py tests/test_artifact_meta_body_cache.py tests/test_artifact_meta_read.py tests/test_open_questions_index.py tests/test_run_index_performance.py
    Using --randomly-seed=4209613656
    collected 177 items
    tests/test_artifact_meta_body_cache.py .                                 [  0%]
    tests/test_run_index_performance.py ..                                   [  1%]
    tests/test_artifact_meta_cache.py ...........................            [ 16%]
    tests/test_open_questions_index.py ........                              [ 21%]
    tests/test_artifact_meta_finalize.py ................................... [ 41%]
    ..............................                                           [ 58%]
    tests/test_artifact_meta_registry.py ................................... [ 77%]
    .                                                                        [ 78%]
    tests/test_artifact_meta_body_cache.py ..........                        [ 84%]
    tests/test_artifact_meta_read.py ............................            [100%]
    ============================= 177 passed in 5.28s ==============================
    ```
    Also verified `tests/test_artifact_meta_replay.py` and `tests/test_run_index_cli_and_coverage.py` (`27 passed in 1.99s`) after updating positional `INSERT INTO turns` / `turn_items` statements to explicit column lists (reconciled via `--scope-reason`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/artifact_meta.py`, `aw check --agent`, and `aw check meta --agent` outputs confirming (`11dih-koc76 AC-03`, `11dih-koc76 AC-05`, `11dih-koc76 AC-06`) all pass with zero errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12510 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4036 passed, 1 skipped, 7 warnings in 28.09s

    $ python3 -m mypy agent_workflows/artifact_meta.py
    Success: no issues found in 1 source file

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The 9 declared `scope_paths` consist of one source module (`agent_workflows/artifact_meta.py`), one new test module (`tests/test_artifact_meta_turn.py`), and seven existing test modules requiring synchronized 1-line updates for `RESERVED_OPS` and `len(CACHE_TABLES_4_5A) == 44` so the core test suite stays green on merge.

Human review and explicit approval (`aw ipd set approved 20yuw-hud44 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/artifact_meta.py`, `tests/test_artifact_meta_registry.py`, `tests/test_artifact_meta_finalize.py`, `tests/test_artifact_meta_cache.py`, `tests/test_artifact_meta_body_cache.py`, `tests/test_artifact_meta_read.py`, `tests/test_open_questions_index.py`, `tests/test_run_index_performance.py`, and `tests/test_artifact_meta_turn.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 20yuw-hud44 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 20yuw-hud44 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
