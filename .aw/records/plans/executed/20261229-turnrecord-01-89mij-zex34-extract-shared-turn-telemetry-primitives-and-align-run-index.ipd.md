---
id: 89mij-zex34
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89mij-zex34.jsonl; use `aw show 89mij-zex34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extract shared turn_telemetry primitives and align run_index turn_steps parity

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create one canonical module (`agent_workflows/turn_telemetry.py`, stdlib-only at module import time with lazy imports only inside optional pricing and config helpers) shared by `agent_workflows/artifact_meta.py`, `agent_workflows/run_index.py`, `agent_workflows/turn_recording.py`, and the Command-Line Interface (CLI) query layer, and rewire `agent_workflows/run_index.py` onto it. This delivers specification `11dih-koc76` goal `11dih-koc76 G3` (single-source parity with `run_index.py`) and goal `11dih-koc76 G2` (`AW-ITEM` marker parsing and per-item aggregation). It implements three mandatory requirements: `11dih-koc76 R-01` (closed 16-role `TURN_ROLES` registry, strict `log_suffix` and item-action mapper, and dispatch-order `turn_index` resolution across 0-step turns and `turn_correction_packet` retries), `11dih-koc76 R-03` (`AW-ITEM` parser with plan-checklist lookup, `attribution_errors`, non-negative residual-to-`unattributed` reconciliation, and priced per-item splits), and `11dih-koc76 R-04` (canonical base-10 decimal formatting, ISO 4217 currency amounts, and offline `.aw/config/` exchange-rate conversion).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Canonical turn_telemetry module and run_index parity

- [x] E-01 Implement the canonical `TURN_ROLES` registry, `log_suffix` and item-action role mapper, and dispatch-order `turn_index` resolver in `agent_workflows/turn_telemetry.py` (`11dih-koc76 G3`, `11dih-koc76 R-01`).
  - Depends on: none
  - Expected outcome: `agent_workflows/turn_telemetry.py` exports the closed 16-member `TURN_ROLES` tuple (adding `"nogo-answer-reask"` to the existing 15 roles), `REGISTERED_LOG_SUFFIX_PATTERNS`, `is_registered_log_suffix(suffix)`, `map_turn_role(vpre, role_suffix, item_action, *, is_turn_correction_retry=False, strict_suffix=False)`, `attempt_is_turn_correction_retry(state, item_position, attempt_no)`, and `resolve_dispatch_turn_indices(entries, *, state=None, events=None)`. Every runner suffix and item action maps through `map_turn_role` with explicit precedence: explicit non-primary prefixes/suffixes always keep their own role even when `is_turn_correction_retry=True` (`vpre == "verify"` or `role_suffix == "verify"` -> `"verify"`, `review-orchestrator-correction-N`, `set-correction-N`, `conformance-correction-N` -> `"correction"`, `review-step-NN-<label>` including `-reask`, `split`, and S6 pass `p02+` -> `"review-step"`, `questions-reask` -> `"questions-reask"`, `nogo-answer-reask` -> `"nogo-answer-reask"`, `defect-reask`, `gate-answer`, `merge-conflict`, `combined-red`, `carrier-verification`, `spec-anchor`, `hook-refusal`, `audit`); primary turns (`vpre is None` with `role_suffix` absent/`""`, Kiro `fresh-session`, or mid-run operator prompt injection `inject-<N>`) map to `"correction"` when `is_turn_correction_retry=True` (detected from the prior attempt's `turn_correction` record in `state.json`), else to the item's primary action role (with `item_action == "validate"` mapping to `"audit"` and `"plan"`/`"graduate"` mapping to `"produce"`); and `strict_suffix=True` raises `ValueError` on any unregistered `log_suffix`. `resolve_dispatch_turn_indices` assigns 1-based dispatch-order `turn_index` per `(item_position, attempt, turn_role)` from durable `state.json` `turn_dispatches` (falling back to `events.jsonl` `turn-dispatched` records and deterministic timestamp plus natural-sort ordering for legacy runs) while retaining 0-step turns in ordinal counting so `turns` and `turn_steps` never mis-align.
  - Execution state: performed

- [x] E-02 Implement canonical `AW-ITEM` marker parsing and per-item aggregation helpers in `agent_workflows/turn_telemetry.py` (`11dih-koc76 G2`, `11dih-koc76 R-03`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/turn_telemetry.py` exports `AwItemTracker(known_item_ids=None)` and `build_turn_items_split(steps, *, turn_tokens=None, turn_wall_seconds=None, turn_cost=None, cost_source=None, price_schedule=None, model=None, provider=None, started_at=None, known_item_ids=None, attribution_errors=None)`. `AwItemTracker` parses standalone `AW-ITEM: <id>` lines outside CommonMark fenced code blocks anywhere in a turn without colliding with final-line `AW-REVIEW: AGAIN|DONE` or `AW-TIER:` markers; when `known_item_ids` is provided (from plan checklist IDs), any `AW-ITEM:` marker naming an ID absent from `known_item_ids` (or syntactically invalid) routes subsequent steps to `"unattributed"` and increments `attribution_errors` once per bad marker (while steps before the first marker or on non-checklist artifacts route to `"unattributed"` without inventing IDs). `build_turn_items_split` returns `(items, attribution_errors)` (using explicit `attribution_errors` when passed from `AwItemTracker`, or counting unknown-ID transitions rather than per-step counts when omitted) where: a 0-step turn emits a single `"unattributed"` entry with `step_count: 0`; unreported token components (including `tokens.total`) are omitted rather than written as `0`; reported token components, `wall_seconds`, and exact decimal `cost` (`{amount, currency}`) remain non-negative and sum exactly across `items` to the turn totals by absorbing any discrepancy into `"unattributed"` when `unattributed_raw + residual >= 0`, or falling back to charging that metric's turn total to `"unattributed"` (with `0` on attributed items) if attributed items alone exceed the turn total so negative `"unattributed"` values can never be emitted; and when `cost_source == "priced"`, per-item costs sum per-step priced values via a lazy import of `agent_workflows/run_analytics_pricing.py` (with the same non-negative residual reconciliation) or charge the full turn cost to `"unattributed"` when per-step tokens are unavailable so no unmeasured per-item shares are invented.
  - Execution state: performed

- [x] E-03 Implement exact canonical decimal money formatting and offline `.aw/config/` currency exchange-rate loading and conversion in `agent_workflows/turn_telemetry.py` (`11dih-koc76 R-04`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/turn_telemetry.py` exports `ISO_4217_RE` (`^[A-Z]{3}$`), `CANONICAL_DECIMAL_RE` (`^(0|[1-9][0-9]*)(\.[0-9]*[1-9])?$`), `CURRENCY_RATES_CONFIG_KEY = "currency_exchange_rates"`, `ExchangeRate`, `CurrencyConversionError`, `format_canonical_decimal(value)`, `normalize_money_amount(value, currency="USD")`, `load_currency_exchange_rates(repo_root)`, `convert_money_amount(amount, target_currency, rates)`, and `sum_money_amounts(amounts, *, target_currency=None, rates=None)`. `format_canonical_decimal` preserves `None` / blank-string / `bool -> None` parity with `run_index.py` and converts `Decimal`, `int`, `float` (via `Decimal(repr(value))`), or decimal strings into exact non-negative base-10 strings without rounding, scientific notation, or trailing fractional zeros (`5e-05 -> "0.00005"`, `1.50 -> "1.5"`, `0.0 -> "0"`), while `normalize_money_amount` requires a valid non-null numeric value and uppercase ISO 4217 currency code. `load_currency_exchange_rates` resolves the config directory via a lazy import of `agent_workflows/project_context.py::project_config_dir` (supporting standard `.aw/config/` and clean-delta layouts), reads strictly from `project.json` under `currency_exchange_rates` (with optional `local.json` top-level or `runtime_overrides` override) with zero network calls, and fails closed with `CurrencyConversionError` unless every `FROM->TO` entry has uppercase ISO 4217 codes, an exact positive decimal string `rate` (rejecting floats, booleans, zero, or negative values), non-empty `source`, and valid calendar ISO `YYYY-MM-DD` `date`. `convert_money_amount` returns `{amount, currency, converted: False}` unchanged without needing a rate entry when `amount["currency"] == target_currency`, returns `{amount, currency, converted: True, rate, source, date}` using exact `Decimal` multiplication formatted through `format_canonical_decimal` when converting across currencies, and raises `CurrencyConversionError` when the required pair is absent. `sum_money_amounts` sums exact `Decimal` values in one currency or converts each entry first when `target_currency` and `rates` are supplied, raising `CurrencyConversionError` on mixed currencies without an explicit conversion.
  - Execution state: performed

- [x] E-04 Rewire `agent_workflows/run_index.py` onto `agent_workflows/turn_telemetry.py` for single-source parity across `TURN_ROLES`, role mapping, `AW-ITEM`, `format_canonical_decimal`, and dispatch-order `_extract_turn_steps` (`11dih-koc76 G3`, `11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `agent_workflows/run_index.py` imports and re-exports `TURN_ROLES`, `format_canonical_decimal`, `_map_turn_role` (delegating to `turn_telemetry.map_turn_role`), and `_AwItemTracker` (subclassing or aliasing `turn_telemetry.AwItemTracker`) with zero duplicated role, `AW-ITEM`, or decimal-formatting logic, and exposes `_parse_session_steps_with_attribution(session_path, ctx, *, known_item_ids=None) -> tuple[float | None, list[dict[str, Any]], int]` (keeping `_parse_session_steps(session_path, ctx)`'s 2-tuple return unchanged for existing callers) so Order 03 (`49puh-cin85`) obtains exact marker-level `attribution_errors`. `agent_workflows/run_index.py::_extract_turn_steps` preserves its existing positional signature while accepting an optional `events: Sequence[Mapping[str, Any]] | None = None` keyword parameter (reading `run_dir / "events.jsonl"` when `events is None`), detects unsuffixed `turn_correction_packet` retry attempts from `state.json` (via `attempt_is_turn_correction_retry` without overriding `verify` or explicit non-primary suffixes), retains 0-step sessions in dispatch-order `turn_index` assignment (via `resolve_dispatch_turn_indices`, reading `state.json` `turn_dispatches` and `events.jsonl` when present before falling back to timestamp plus natural-sort order) before emitting non-empty step rows so `turn_steps(run_id, item_position, attempt_no, turn_role, turn_index)` matches `turns(run_id, item_position, attempt, turn_role, turn_index)` even when an earlier turn of the same role had 0 steps, preserves `34var-nim29` Prompt 1 deduplication, and updates stale `34yef-mak44` comments on `TURN_ROLES`, `format_canonical_decimal`, `_extract_turn_steps`, and `_TRACKED_EXECUTION_QUERIES` to `11dih-koc76`.
  - Execution state: performed

- [x] E-05 Add behavioral test modules `tests/test_turn_telemetry_and_currencies.py` and `tests/test_run_index_turn_steps_parity.py` covering all role mappings, `AW-ITEM` splits, offline currency conversion, and 0-step / `turn_correction_packet` `turn_steps` parity (`11dih-koc76 R-01`, `11dih-koc76 R-03`, `11dih-koc76 R-04`).
  - Depends on: E-04
  - Expected outcome: `tests/test_turn_telemetry_and_currencies.py` verifies all 16 `TURN_ROLES`, every registered suffix and item-action rule (`conformance-correction-N`, `set-correction-N`, `review-orchestrator-correction-N`, unsuffixed `turn_correction_packet` retry vs `verify`/follow-up precedence on the same retry attempt, `review-step-NN-<label>` including `-reask`/`split`/`p02+`, `questions-reask`, `nogo-answer-reask`, `fresh-session`, `inject-<N>`, `validate -> audit`, and unregistered suffix refusal), `AwItemTracker` (outside fences, non-collision with `AW-REVIEW: DONE` / `AW-TIER:`, unknown or syntactically invalid item ID incrementing `attribution_errors` once per marker, pre-marker steps to `unattributed`), `build_turn_items_split` (0-step `unattributed` row, omitted unreported token components, positive and negative residual reconciliation keeping all item values non-negative and exact, `priced` per-step split vs turn-cost-to-`unattributed` fallback without inventing shares), `format_canonical_decimal` (`5e-05 -> "0.00005"`, `1.50 -> "1.5"`, `0.0 -> "0"`, `None -> None`), `.aw/config/project.json` `EUR` offline conversion (rate, source, date, `converted: True`, zero network calls), same-currency identity (`converted: False` without needing a rate entry), malformed/missing-rate refusal, and mixed-currency sum refusal. `tests/test_run_index_turn_steps_parity.py` verifies `agent_workflows/run_index.py::_extract_turn_steps` assigns matching dispatch-order `turn_index` when an earlier turn of the same role has 0 steps, maps unsuffixed `turn_correction_packet` retries to `"correction"` while keeping retry-attempt `verify` turns mapped to `"verify"`, exposes exact marker-level `attribution_errors` via `_parse_session_steps_with_attribution`, deduplicates Prompt 1 pairs, and preserves existing `run_index` tests.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/run_index.py::TURN_ROLES` currently declares 15 roles and omits `"nogo-answer-reask"`, and `agent_workflows/run_index.py::_map_turn_role` falls back to item action on unknown suffixes and lacks explicit rules for `nogo-answer-reask`, `fresh-session`, `inject-<N>`, `item_action == "validate"`, and unsuffixed `turn_correction_packet` retries.
- `agent_workflows/run_index.py::_extract_turn_steps` currently executes `if not steps: continue` before grouping and numbering `turn_index` (which shifts `turn_index` downward whenever an earlier turn of the same role has 0 steps) and sorts by `(first_epoch, filename)` rather than dispatch order from `state.json` / `events.jsonl`.
- `agent_workflows/run_index.py::_AwItemTracker` already parses `AW-ITEM:` outside CommonMark fenced code blocks but does not validate IDs against a plan's checklist items or count `attribution_errors`.
- `agent_workflows/run_index.py::format_canonical_decimal` already formats non-negative exact base-10 decimals without scientific notation or trailing zeros (`5e-05 -> "0.00005"`, `1.50 -> "1.5"`, `0.0 -> "0"`).
- `agent_workflows/run_analytics_config.py` establishes the repository convention for `.aw/config/project.json` keys (with optional `.aw/config/local.json` override) that round-trip safely through `agent_workflows/project_schema.py::parse_portable_policy` without adding entries to `agent_workflows/config.py`'s XDG user-config allowlist.
- `agent_workflows/run_analytics_pricing.py` provides `MEASURED_SCHEDULE`, `price_step`, `matching_rate_set`, and `PricingRefusal` for step-level pricing without guessing rates for unpriced models.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Putting canonical turn-telemetry primitives into a dedicated stdlib-only module (`agent_workflows/turn_telemetry.py`) eliminates circular dependencies between `agent_workflows/artifact_meta.py` (which cannot import `runner_shared.py`), `agent_workflows/run_index.py` (which imports `artifact_meta.py`), and `agent_workflows/turn_recording.py` (Order 03, which bridges `runner_shared.py`, `run_index.py`, and `artifact_meta.py`).
- Existing `agent_workflows/run_index.py` already handles per-host token extraction in `agent_workflows/run_index.py::_parse_session_steps` for OpenCode, Antigravity (recording `output_tokens` unchanged and deriving fallback `total` as `input + output` without double-counting `thinking_tokens`), Codex (`cached_input_tokens` subtracted from `input_tokens`), and Kiro/generic events. Keeping `_parse_session_steps` aligned with `turn_telemetry.AwItemTracker` avoids a second parser.
- Specification `11dih-koc76` Section 8 delegated choices (2) and (3) are fixed here: offline exchange rates live under top-level key `currency_exchange_rates` in `.aw/config/project.json` (with optional `.aw/config/local.json` override), and dispatch-order `turn_index` uses `state.json` `turn_dispatches` (mirrored in `events.jsonl` by Order 04) with deterministic fallback for pre-existing runs.

## Proposed changes (ordered, validatable)

### Module ownership and data flow

```mermaid
flowchart TD
    TT["agent_workflows/turn_telemetry.py (canonical primitives)"]
    TT --> Roles["TURN_ROLES + map_turn_role + REGISTERED_LOG_SUFFIX_PATTERNS + resolve_dispatch_turn_indices"]
    TT --> AwItem["AwItemTracker (known_item_ids, attribution_errors) + build_turn_items_split"]
    TT --> Money["format_canonical_decimal + load_currency_exchange_rates (.aw/config/) + convert_money_amount + sum_money_amounts"]
    Roles --> RI["agent_workflows/run_index.py (_extract_turn_steps, _map_turn_role, TURN_ROLES)"]
    AwItem --> RI
    Money --> RI
    TT --> AM["Order 02: agent_workflows/artifact_meta.py (op: turn schema and replay)"]
    TT --> TR["Order 03: agent_workflows/turn_recording.py (turn extraction and crash import)"]
    TT --> CLI["Order 05: agent_workflows/turn_cli.py (offline currency display conversion)"]
```

### Ordered changes

1. **Role registry, suffix mapper, and dispatch-order `turn_index` (`agent_workflows/turn_telemetry.py`):**
   - Define `TURN_ROLES` with all 16 closed roles from specification `11dih-koc76` `R-01` (adding `"nogo-answer-reask"`).
   - Define `REGISTERED_LOG_SUFFIX_PATTERNS` covering every runner suffix (`""`, `"verify"`, `"audit"`, `"fresh-session"`, `"inject-<N>"`, `"review-step-NN-<label>"`, `"review-orchestrator-correction-<N>"`, `"set-correction-<N>"`, `"conformance-correction-<N>"`, `"questions-reask"`, `"nogo-answer-reask"`, `"defect-reask"`, `"gate-answer"`, `"merge-conflict"`, `"combined-red"`, `"carrier-verification"`, `"spec-anchor"`, `"hook-refusal"`).
   - Implement `is_registered_log_suffix`, `map_turn_role` (with explicit non-primary suffixes taking precedence over `is_turn_correction_retry=True`, which overrides only primary turns), `attempt_is_turn_correction_retry`, and `resolve_dispatch_turn_indices` (consuming `state["queue"][...]["attempts"][...]["turn_dispatches"]` and `events.jsonl` `turn-dispatched` records, preserving 0-step turns in ordinal counting, with deterministic legacy fallback).
2. **`AW-ITEM` tracker and per-item aggregation (`agent_workflows/turn_telemetry.py`):**
   - Move and extend `AwItemTracker` to accept optional `known_item_ids: AbstractSet[str] | None`, tracking `attribution_errors: int` once per unknown or syntactically invalid `AW-ITEM:` marker when `known_item_ids is not None` and routing those steps to `"unattributed"` without colliding with `AW-REVIEW:` or `AW-TIER:` final-line markers.
   - Implement `build_turn_items_split` (accepting optional `attribution_errors: int | None = None`) to aggregate step counts, reported token components (omitting unreported components rather than writing `0`), `wall_seconds`, and exact `Decimal` `cost` per item, preserving non-negativity and exact sum equality across both positive and negative residuals (falling back to charging the metric's turn total to `"unattributed"` when attributed items alone exceed the turn total), handling 0-step turns with one `"unattributed"` row, and handling `cost_source == "priced"` via lazy-imported `run_analytics_pricing` or charging turn cost to `"unattributed"` when per-step tokens are unavailable.
3. **Exact decimal formatting and offline currency conversion (`agent_workflows/turn_telemetry.py`):**
   - Move `format_canonical_decimal` into `agent_workflows/turn_telemetry.py` (preserving `None` / blank-string / `bool -> None` parity) and add `normalize_money_amount`, `ExchangeRate`, `CurrencyConversionError`, `load_currency_exchange_rates`, `convert_money_amount` (with same-currency `converted: False` identity), and `sum_money_amounts`.
   - Resolve config files via lazy-imported `agent_workflows/project_context.py::project_config_dir` and read exchange rates strictly from `project.json` key `currency_exchange_rates` (with optional `local.json` override) with zero network calls; fail closed on invalid ISO 4217 pair syntax `FROM->TO`, non-string or non-positive `rate`, empty `source`, or invalid calendar `YYYY-MM-DD` `date`; refuse missing rates and un-converted mixed-currency sums.
4. **Rewire `agent_workflows/run_index.py`:**
   - Replace duplicate `TURN_ROLES`, `format_canonical_decimal`, `_map_turn_role`, and `_AwItemTracker` bodies with imports/delegation to `agent_workflows/turn_telemetry.py`, and add `_parse_session_steps_with_attribution` alongside `_parse_session_steps`.
   - Update `agent_workflows/run_index.py::_extract_turn_steps` (keeping its existing positional signature plus optional `events=None` reading `run_dir / "events.jsonl"` when absent) to consult `attempt_is_turn_correction_retry` and `resolve_dispatch_turn_indices` before filtering out 0-step turns, so `turn_steps.turn_index` matches `turns.turn_index` across 0-step turns and `turn_correction_packet` retries, and update stale `34yef-mak44` references to `11dih-koc76`.
5. **Tests (`tests/test_turn_telemetry_and_currencies.py`, `tests/test_run_index_turn_steps_parity.py`):**
   - Cover all role mappings, retry precedence, unregistered suffix rejection, `AW-ITEM` marker parsing and `attribution_errors`, 0-step, negative-residual, and priced splits, decimal formatting, offline `EUR` conversion and same-currency identity, malformed/missing-rate and mixed-currency refusals, and `run_index._extract_turn_steps` parity.

## Deferred / out of scope (with reason)

- Registering `op: turn` in `agent_workflows/artifact_meta.py`, writer/replay privacy validation, and `turns`/`turn_items` SQLite tables: owned by child `20yuw-hud44`.
  - Carrier: 20yuw-hud44
- Building `op: turn` events from host session logs, single-copy lane/parked/main routing, crash importer, and `meta_log_append_gate.py`: owned by child `49puh-cin85`.
  - Carrier: 49puh-cin85
- Wiring `runner_shared.py`, host drivers (`oc`, `agy`, `kiro`, `codex`), `AW-ITEM` prompts, and the live runner `log_suffix` census test: owned by child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
- CLI commands (`aw runs import-turns`, clone-safe `aw runs turns`), `aw show --with-runs` rendering, and documentation sync: owned by children `66cut-mow28` and `87xec-raz90`.
  - Carrier: 66cut-mow28

## Scope check

- Over-scope: none. Touches only `agent_workflows/turn_telemetry.py`, `agent_workflows/run_index.py`, and two dedicated test modules (4 total `scope_paths`).
- Under-scope: none. Establishes every canonical shared primitive and `run_index.py` parity requirement of specification `11dih-koc76` (`G3`, `R-01`, `R-03`, `R-04`) needed by downstream Set `turnrecord` children.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py tests/test_run_index_turn_steps_parity.py tests/test_run_index_tables.py tests/test_run_index_core.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/turn_telemetry.py agent_workflows/run_index.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and governs this plan; no spec amendment is needed.
- User-facing documentation updates (`docs/run-analytics.md`, `AGENTS.md`, CLI guides) are owned by child `87xec-raz90` after all code and CLI changes land.

## Open questions

No open questions. Specification `11dih-koc76` resolved `OQ-20`, `OQ-23`, and `OQ-31`, and this plan fixes delegated implementation choices (2) (`currency_exchange_rates` in `.aw/config/project.json`) and (3) (`state.json` `turn_dispatches` with `events.jsonl` and legacy fallback).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py` output confirming (`11dih-koc76 AC-01`) all 16 `TURN_ROLES`, every registered suffix and item-action mapping (`conformance-correction-N`, unsuffixed `turn_correction_packet` retry `-> correction` while explicit non-primary suffixes like `verify` keep their own role, `questions-reask`, `nogo-answer-reask`, Kiro `fresh-session -> item action`, `inject-<N> -> item action`, unsuffixed `validate -> audit`, `review-step-NN-<label>`), unregistered-suffix refusal under `strict_suffix=True`, and dispatch-order `turn_index` preservation across 0-step turns.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py
    Using --randomly-seed=2915703789
    collected 58 items
    tests/test_turn_telemetry_and_currencies.py ............................ [ 48%]
    ..............................                                           [100%]
    ============================== 58 passed in 0.59s ==============================
    ```
    Verified stdlib-only module import (`python3 -c "import sys; import agent_workflows.turn_telemetry; ..."` -> `['agent_workflows.turn_telemetry']`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py` output confirming (`11dih-koc76 AC-04`) `AwItemTracker` parses `AW-ITEM:` outside fenced code blocks without colliding with final-line `AW-REVIEW: DONE` or `AW-TIER:` markers, routes pre-marker and unknown/invalid-ID steps to `unattributed` while incrementing `attribution_errors` once per bad marker, emits one `unattributed` row for 0-step turns, omits unreported token components instead of writing `0`, reconciles both positive and negative residuals so all item values stay non-negative and sum exactly to turn totals, and handles `cost_source: "priced"` splits without inventing unmeasured per-item shares.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py
    Using --randomly-seed=2915703789
    collected 58 items
    tests/test_turn_telemetry_and_currencies.py ............................ [ 48%]
    ..............................                                           [100%]
    ============================== 58 passed in 0.59s ==============================
    ```
    Covers `test_aw_item_tracker_fences_markers_and_attribution_errors`, `test_aw_item_tracker_without_known_item_ids_accepts_valid_syntax`, `test_build_turn_items_split_zero_step_and_omitted_unreported_tokens`, `test_build_turn_items_split_reconciles_positive_and_negative_residuals`, and `test_build_turn_items_split_priced_cost_source_and_fallback`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py` output confirming (`11dih-koc76 AC-03`) exact canonical base-10 decimal formatting (`5e-05 -> "0.00005"`, `1.50 -> "1.5"`, `0.0 -> "0"`, `None -> None`), 3-letter ISO 4217 currency validation, offline `.aw/config/project.json` `currency_exchange_rates` conversion to `EUR` naming rate, source, and date with `converted: True` and zero network calls, same-currency identity returning `converted: False` without a rate lookup, fail-closed refusal on malformed or missing exchange rates, and refusal on mixed-currency sums without an explicit conversion.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_turn_telemetry_and_currencies.py
    Using --randomly-seed=2915703789
    collected 58 items
    tests/test_turn_telemetry_and_currencies.py ............................ [ 48%]
    ..............................                                           [100%]
    ============================== 58 passed in 0.59s ==============================
    ```
    Covers `test_format_canonical_decimal_and_normalize_money_amount`, `test_offline_currency_conversion_project_and_local_config_no_network`, and `test_offline_currency_refusals_missing_malformed_and_mixed_sum`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_run_index_turn_steps_parity.py tests/test_run_index_tables.py tests/test_run_index_core.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py` output confirming (`11dih-koc76 AC-01`) `agent_workflows/run_index.py::_extract_turn_steps` delegates to `turn_telemetry`, preserves dispatch-order `turn_index` when an earlier turn of the same role has 0 steps, maps unsuffixed `turn_correction_packet` retries to `"correction"` without overriding `verify` turns, exposes exact marker-level `attribution_errors` via `_parse_session_steps_with_attribution`, deduplicates Prompt 1 pairs, and passes existing `run_index` tests without regression.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_run_index_turn_steps_parity.py tests/test_run_index_tables.py tests/test_run_index_core.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py
    Using --randomly-seed=1279463157
    collected 33 items
    tests/test_run_index_core.py ........                                    [ 24%]
    tests/test_run_index_analyze_migration.py .......                        [ 45%]
    tests/test_run_index_tables.py .....                                     [ 60%]
    tests/test_run_index_turn_steps_parity.py ....                           [ 72%]
    tests/test_run_index_cli_and_coverage.py .........                       [100%]
    ============================== 33 passed in 4.49s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_telemetry.py agent_workflows/run_index.py`, and `aw check --agent` outputs confirming (`11dih-koc76 AC-01`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`) zero test failures, zero type errors, and zero check defects.
  - Observed evidence:
    ```text
    $ python3 -m pytest
    NOTE: 12510 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3996 passed, 1 skipped, 7 warnings in 27.24s

    $ python3 -m mypy agent_workflows/turn_telemetry.py agent_workflows/run_index.py
    Success: no issues found in 2 source files

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 89mij-zex34 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/turn_telemetry.py`, `agent_workflows/run_index.py`, `tests/test_turn_telemetry_and_currencies.py`, and `tests/test_run_index_turn_steps_parity.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 89mij-zex34 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 89mij-zex34 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
