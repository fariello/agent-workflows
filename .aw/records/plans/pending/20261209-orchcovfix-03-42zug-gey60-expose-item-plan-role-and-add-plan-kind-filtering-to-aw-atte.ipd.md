---
id: 42zug-gey60
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/42zug-gey60.jsonl; use `aw show 42zug-gey60`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Expose Item.plan_role and add plan-kind filtering to aw attention

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Deliver the third child Implementation Plan Document (IPD) of Set `orchcovfix` for backlog item `72keg-cuc75`, independent of Orders 01 and 02 (`78xey-pud52`, `56cuq-wur40`). Expose `plan_role` on `agent_workflows/attention.py::Item`, `render_json`, and `_item_dict`, bumping `attention.SCHEMA_VERSION` from `6` to `7`. Implement fail-closed `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` filtering on `aw next` / `aw attention` across the command-line interface (CLI), command-surface declarations, and `docs/cli-output-contract.md` Section `16.4`. Verify every output mode with behavioral tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core attention schema and plan-kind filtering

- [ ] E-01 In `agent_workflows/attention.py`, bump `SCHEMA_VERSION` from `6` to `7`, add trailing optional `plan_role: Optional[str] = None` to `Item`, emit `"plan_role"` in `render_json` (as well as `_item_dict`), add `_plan_role_from_fields` and `parse_plan_kind_filters`, and wire fail-closed `--kind`/`--not-kind` filtering into both `run` and `_run_with_scan_once`.
  - Depends on: none
  - Expected outcome: `attention.SCHEMA_VERSION == 7`. `Item` exposes trailing optional `plan_role: Optional[str] = None` populated in both `_item_from_state` and `_plans_record` via `_plan_role_from_fields` (`ipd_schema.KIND_CHILD` or `ipd_schema.KIND_ORCHESTRATOR` for `tree == "plans"`, falling back to `order == 0` -> `orchestrator` else `child` for legacy plans without `plan_role`; `None` for non-plan trees). Both `render_json` (explicit `"plan_role": it.plan_role` entry in each serialized item dict) and `_item_dict` (via `it._asdict()`) emit `"plan_role"`. `parse_plan_kind_filters` accepts repeatable comma-separated values from `ipd_schema.KINDS` (`child`, `orchestrator`) and raises `ValueError` on any unrecognized token or when a non-empty argument list contains no non-empty tokens (such as `--kind ""` or `--kind ","`). Both `run` and `_run_with_scan_once` catch `ValueError` and fail closed with exit code `2` (`EXIT_CANNOT_RUN`, stderr error and empty stdout in human/list modes; `CommandResult(command="attention", status="cannot-run", exit_code=2)` emitted via `get_renderer(ctx)` in `--agent` and `--json` modes). `is_unfiltered_full_json_audit` requires `not kind_filters and not not_kind_filters`, `early_need_terminal_fields` includes `bool(kind_filters or not_kind_filters)`, and filtering runs right after `attended_filter` (after `_annotate_attended_orchestrators` and `stranded_lane_drift`): `--kind` keeps only `it.tree == "plans" and it.plan_role in kind_filters`, `--not-kind` excludes `it.tree == "plans" and it.plan_role in not_kind_filters`, and active filters prune `drift` via `prune_drift_to_selection`. `python3 -m ruff check --select F agent_workflows/attention.py` and `python3 -m mypy agent_workflows/attention.py` exit `0`.
  - Execution state: pending

### Task group 2: CLI parser, help text, command surface, and output contract sync

- [ ] E-02 In `agent_workflows/cli.py`, register `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` on `p_attention` (`next`, aliases `attention`, `att`, `todo`) and update `_DESCRIPTIONS["next"]`.
  - Depends on: E-01
  - Expected outcome: `p_attention` registers repeatable `--kind`/`--plan-role` (`dest="plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`) and `--not-kind`/`--not-plan-role` (`dest="not_plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`). `_DESCRIPTIONS["next"]` documents `--kind child`, `--kind orchestrator`, `--not-kind orchestrator`, and the fail-closed exit-2 contract for unrecognized kinds. `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py` exit `0`.
  - Execution state: pending

- [ ] E-03 In `agent_workflows/command_surface.py` and `docs/cli-output-contract.md` (Section `16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions`), declare `--kind`/`--not-kind` on `next` (and `attention` alias parity) and document the flags, exit-2 behavior, and JSON `schema_version` `7` (`plan_role`).
  - Depends on: E-02
  - Expected outcome: `command_surface.py` adds `"--kind"` and `"--not-kind"` to `legacy_flags` on the `"next"` and `"attention"` `CommandDeclaration` entries. `docs/cli-output-contract.md` Section `16.4` documents `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` on `aw next` / `aw attention` (valid values `child`, `orchestrator`; exit code `2` on invalid token; JSON `schema_version` `7` adding `plan_role`). `python3 -m ruff check --select F agent_workflows/command_surface.py`, `python3 -m mypy agent_workflows/command_surface.py`, and `python3 -m pytest tests/test_command_surface_declarations.py` exit `0`.
  - Execution state: pending

### Task group 3: Behavioral tests, schema-version updates, and full validation

- [ ] E-04 In `tests/test_attention.py`, add behavioral CLI and unit tests for `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` across database (DB)-first and disk-scan paths and update existing `schema_version` assertions from `6` to `7`.
  - Depends on: E-01, E-02
  - Expected outcome: Behavioral tests in `tests/test_attention.py` create a temporary fixture repository containing an approved Order-0 orchestrator, two approved Order-01/02 child plans, and an approved spec, and verify seven cases: (a) `-s approved --kind child --id6-only` returns only the two child IDs; (b) `-s approved --kind orchestrator --id6-only` returns only the orchestrator ID; (c) `-s approved --not-kind orchestrator --id6-only` excludes the orchestrator while retaining the children and spec; (d) `--plan-role child` and `--not-plan-role orchestrator` match `--kind` and `--not-kind`; (e) `--format json`, `--json`, and `--all --format json --kind child` emit `schema_version == 7` with accurate `items[*]["plan_role"]` values (`"child"`, `"orchestrator"`, `None` for non-plans), while `--agent --verbose` emits `schema == "aw.agent/v1"` with accurate `data["items"][*]["plan_role"]` values; (f) `--kind bogus`, `--not-kind invalid`, and empty `--kind ""` exit `2` with empty `stdout` and diagnostic `stderr` in human/`--id6-only` mode, `outcome == "cannot-run"` / `exit == 2` in `--agent` mode, and `status == "cannot-run"` / `exit_code == 2` in `--json` mode (tested both via `run` and direct `_run_with_scan_once`); and (g) metadata-v2 DB-first and disk-scan (`scan()`) paths produce identical filtering and `plan_role` values. All existing `schema_version` assertions in `tests/test_attention.py` pass at `7`. `python3 -m pytest tests/test_attention.py` exits `0`.
  - Execution state: pending

- [ ] E-05 Update pinned `schema_version` assertions from `6` to `7` in `tests/test_attended_first_class_and_drain_fixes.py` and `tests/test_review_staleness_advisory.py`, and run static checks, targeted tests, bare full test suite, and repository integrity gates.
  - Depends on: E-03, E-04
  - Expected outcome: `tests/test_attended_first_class_and_drain_fixes.py` and `tests/test_review_staleness_advisory.py` assert `schema_version == 7`. `ruff check --select F`, `mypy`, targeted `pytest` (`tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`, `tests/test_command_surface_declarations.py`), bare `python3 -m pytest`, `aw check meta`, and `aw sanitize --agent` all exit `0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Additive `attention.SCHEMA_VERSION` bump precedent**: `agent_workflows/attention.py::SCHEMA_VERSION` is currently `6` and was bumped additively for versions `3`, `4`, `5`, and `6` whenever `Item` or the JSON payload gained a field so machine consumers can distinguish `null` from older payloads. Across `tests/`, pinned `schema_version == 6` assertions exist only in `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_review_staleness_advisory.py`.
- **Fail-closed flag validation pattern in `attention.py`**: Executed plan `52peq-maz16` established `validate_status_tokens` inside `try ... except ValueError` blocks in both `attention.py::run` and `attention.py::_run_with_scan_once` (emitting exit code `2` / `EXIT_CANNOT_RUN` on stderr in human/list modes and `CommandResult(command="attention", status="cannot-run", exit_code=2, ...)` in `--agent`/`--json` modes). `parse_plan_kind_filters` follows this exact pattern.
- **Canonical plan-role vocabulary**: `agent_workflows/ipd_schema.py` defines `KIND_CHILD = "child"`, `KIND_ORCHESTRATOR = "orchestrator"`, and `KINDS: FrozenSet[str] = frozenset((KIND_CHILD, KIND_ORCHESTRATOR))`, and `aw ipd scaffold` already exposes `--plan-role` with `--kind` as its alias.
- **DB-first field loading and full-JSON audit shortcut**: In `attention.py::_run_with_scan_once`, `is_unfiltered_full_json_audit` bypasses DB-first when `--all --format json` has no active filters, and `_scan_db_first` reads `fields` eagerly when `early_need_terminal_fields` is `True`. Both must account for `kind_filters` and `not_kind_filters`.
- **Behavioral testing rule**: Tests assert on observable CLI and function outcomes (exit codes, `stdout`, `stderr`, parsed JSON payloads, `Item` attributes) and never inspect source code via `inspect`, `ast`, regex, or line counting.

## Findings

| ID | Location | Observation | Impact |
|---|---|---|---|
| F-01 | `agent_workflows/attention.py::Item`, `_item_from_state`, `_plans_record`, `render_json`, `_item_dict` | `attention.Item` and `render_json` do not expose `plan_role`, so neither human filter logic nor machine consumers (`--format json`, `--json`, `--agent --verbose`) can distinguish `orchestrator` plans from executable `child` plans. | Operators piping `aw attention -s approved --id6-only` into a runner cannot exclude Order-0 orchestrators or select only executable children without manual inspection. |
| F-02 | `agent_workflows/cli.py` (`p_attention`, `_DESCRIPTIONS["next"]`), `agent_workflows/command_surface.py` (`next`, `attention`), `docs/cli-output-contract.md` Section `16.4` | `aw next` / `aw attention` exposes no `--kind`/`--plan-role` or `--not-kind`/`--not-plan-role` filter flags, and the command-surface declaration and CLI output contract have no record of plan-role filtering or JSON schema version `7`. | No documented, fail-closed CLI selector exists to separate executable child plans from Order-0 orchestrators. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram shows the components updated in this plan, and the flowchart specifies plan-kind validation and filtering in `agent_workflows/attention.py`.

```mermaid
erDiagram
    CLI_PARSER ||--|| ATTENTION_RUNNER : "passes plan_kind and not_plan_kind"
    ATTENTION_RUNNER ||--o{ ATTENTION_ITEM : "filters by plan_role"
    COMMAND_SURFACE ||--|| CLI_PARSER : "declares legacy_flags for"
    CLI_OUTPUT_CONTRACT ||--|| ATTENTION_RUNNER : "documents schema_version 7 for"
```

```mermaid
flowchart TD
    A["aw next / aw attention receives --kind and --not-kind"] --> B["parse_plan_kind_filters validates tokens against ipd_schema.KINDS"]
    B --> C{"All tokens valid?"}
    C -->|No| D["Fail closed: exit 2 (stderr in human/list, cannot-run in --agent/--json)"]
    C -->|Yes| E["Load Items via DB-first (with early_need_terminal_fields) or disk scan"]
    E --> F["Populate Item.plan_role for plans (orchestrator/child) and None for non-plans"]
    F --> G["Apply kind_filters and not_kind_filters; prune drift to selection"]
    G --> H["Emit board, list (--id6-only/--paths/--filenames), render_json (schema_version 7, plan_role), or --agent (aw.agent/v1, _item_dict)"]
```

### 1. Schema version 7, `Item.plan_role`, and plan-kind filtering in `agent_workflows/attention.py` (`E-01`)

1. Bump `SCHEMA_VERSION` from `6` to `7` and add a concise version comment matching versions `3` through `6`:
   `# 7 (orchcovfix): items gained plan_role ("child" or "orchestrator" for plans, null for non-plans). BUMPED on the same additive precedent.`
2. Append trailing optional field `plan_role: Optional[str] = None` to `Item(NamedTuple)` (after `attended_waiting_on`) so existing positional `Item(...)` constructions remain valid. Add `"plan_role": it.plan_role` to the serialized item dict inside `render_json` (which builds item dicts explicitly rather than calling `_item_dict`); `_item_dict` automatically emits `"plan_role"` via `it._asdict()` for `--agent` (`--agent --verbose`).
3. Add proposed helper `_plan_role_from_fields(fields: Optional[Mapping[str, Any]], rel: str) -> str`:
   - If `fields` is non-empty, read `raw = fields.get("plan_role")` and normalize `norm = str(raw).strip().lower()` when `raw is not None`.
   - If `norm in _schema.KINDS`, return `norm`.
   - Fallback for legacy plans lacking `plan_role`: extract `(_, order_int) = _plan_set_and_order(rel)` and return `_schema.KIND_ORCHESTRATOR` if `order_int == 0` else `_schema.KIND_CHILD`.
4. Pass `plan_role=_plan_role_from_fields(fields, rel)` in `_item_from_state` (inside `if tree == "plans":`) and `plan_role=_plan_role_from_fields(state.fields, rel)` in `_plans_record`. Leave non-plan trees at default `plan_role=None`.
5. Add proposed public helper `parse_plan_kind_filters(raw_values: Optional[Sequence[str]], *, flag: str = "--kind") -> FrozenSet[str]`:
   - If `raw_values` is `None` or empty (`not raw_values`), return `frozenset()`.
   - Flatten repeatable values (accepting a bare `str` or sequence of strings) and split each on `","`, stripping whitespace and lowercasing.
   - Collect non-empty tokens; if any token is not in `_schema.KINDS`, raise `ValueError(f"{flag}: unrecognized plan kind {tok!r}. Valid kinds: child, orchestrator.")`.
   - If `raw_values` was non-empty but yielded zero non-empty tokens (for example `--kind ""` or `--kind ","`), raise `ValueError(f"{flag}: empty plan kind value. Valid kinds: child, orchestrator.")` so empty inputs fail closed instead of silently disabling filtering.
   - Return `frozenset` of normalized tokens.
6. Wire fail-closed validation and filtering in both `run` and `_run_with_scan_once`:
   - In `run` (inside the existing `try ... except ValueError` block alongside `validate_status_tokens`), call `parse_plan_kind_filters(getattr(args, "plan_kind", None), flag="--kind")` and `parse_plan_kind_filters(getattr(args, "not_plan_kind", None), flag="--not-kind")`.
   - In `_run_with_scan_once`, parse `kind_filters = parse_plan_kind_filters(getattr(args, "plan_kind", None), flag="--kind")` and `not_kind_filters = parse_plan_kind_filters(getattr(args, "not_plan_kind", None), flag="--not-kind")` inside a `try ... except ValueError` block unconditionally (not gated on `selector_spec is None`) so direct callers of `_run_with_scan_once` also fail closed with exit code `2` / `cannot-run`.
   - Require `and not kind_filters and not not_kind_filters` in `is_unfiltered_full_json_audit` so `--all --format json --kind ...` stays on the filtered path.
   - Include `or bool(kind_filters or not_kind_filters)` in `early_need_terminal_fields` so `_scan_db_first` fetches `fields["plan_role"]` even under selector pushdown or `--all`.
   - Apply filtering immediately after `attended_filter` (after `_annotate_attended_orchestrators` and `stranded_lane_drift`, and before `sort_items_with_notices`):
     - If `kind_filters`: `items = [it for it in items if it.tree == "plans" and it.plan_role in kind_filters]`.
     - If `not_kind_filters`: `items = [it for it in items if not (it.tree == "plans" and it.plan_role in not_kind_filters)]`.
     - When `(kind_filters or not_kind_filters)` and `drift` is non-empty, prune `drift` via `prune_drift_to_selection(drift, items, repo_root, selected_trees=type_filters or None)`.

### 2. CLI parser and help text in `agent_workflows/cli.py` (`E-02`)

1. On `p_attention` (`next`, aliases `attention`, `att`, `todo`), add:
   - `--kind`, `--plan-role` (`dest="plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`, help: `"Show only plans matching plan kind/role ('child' or 'orchestrator'; repeatable or comma-separated; excludes non-plan trees)."`).
   - `--not-kind`, `--not-plan-role` (`dest="not_plan_kind"`, `action="append"`, `default=[]`, `metavar="KIND"`, help: `"Exclude plans matching plan kind/role ('child' or 'orchestrator'; repeatable or comma-separated)."`).
2. Update `_DESCRIPTIONS["next"]` to document `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` (including isolating executable child plans via `aw attention -s approved --kind child --id6-only` and fail-closed exit `2` on invalid tokens).

### 3. Command surface and CLI output contract sync (`E-03`)

1. In `agent_workflows/command_surface.py`, add `"--kind"` and `"--not-kind"` to `legacy_flags` on the `"next"` `CommandDeclaration` and the `"attention"` alias `CommandDeclaration`.
2. In `docs/cli-output-contract.md` under Section `16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions`, document `--kind`/`--plan-role` and `--not-kind`/`--not-plan-role` on `aw next` / `aw attention` (valid values `child`, `orchestrator`; exit code `2` on invalid token; JSON `schema_version` `7` adding `plan_role`).

### 4. Behavioral tests and `schema_version` updates (`E-04`, `E-05`)

1. **`tests/test_attention.py`**:
   - Add behavioral tests against a temporary fixture repository containing an approved Order-0 orchestrator (`plan_role: orchestrator`), two approved Order-01/02 child plans (`plan_role: child`), and an approved spec:
     - `aw attention -s approved --kind child --id6-only` returns only the two child IDs.
     - `aw attention -s approved --kind orchestrator --id6-only` returns only the orchestrator ID.
     - `aw attention -s approved --not-kind orchestrator --id6-only` excludes the orchestrator while retaining the children and spec.
     - `--plan-role child` and `--not-plan-role orchestrator` behave identically to `--kind` and `--not-kind`.
     - `--format json`, `--json`, and `--all --format json --kind child` emit `schema_version == 7` and `items[*]["plan_role"]` (`"child"`, `"orchestrator"`, `None` for spec), while `--agent --verbose` emits `schema == "aw.agent/v1"` and `data["items"][*]["plan_role"]`.
     - `--kind bogus`, `--not-kind invalid`, and empty `--kind ""` exit `2` with empty `stdout` and diagnostic text on `stderr` in human/`--id6-only` mode, `outcome == "cannot-run"` / `exit == 2` in `--agent` mode, and `status == "cannot-run"` / `exit_code == 2` in `--json` mode (testing both `run()` and direct `_run_with_scan_once()`).
     - Both metadata-v2 DB-first and disk-scan (`scan()`) paths produce identical `plan_role` values and filtering results, including legacy fallback by filename order (`00` -> `orchestrator`, `>= 01` -> `child`).
   - Update existing pinned `schema_version == 6` assertions in `tests/test_attention.py` to `7`.
2. **`tests/test_attended_first_class_and_drain_fixes.py`** and **`tests/test_review_staleness_advisory.py`**:
   - Update existing pinned `schema_version == 6` assertions (and comments) to `7`.

## Deferred / out of scope (with reason)

- Stale-coverage diagnostic helpers in `agent_workflows/orchestrator_readiness.py` and unfinished-set deferral in `runner_shared.py::enforce_freeze_time_refusal`: owned by independent sibling Order 01 (`78xey-pud52`).
  - Carrier: 78xey-pud52
  - Carrier-Evidence: .aw/records/plans/executed/20261209-orchcovfix-01-78xey-pud52-add-stale-coverage-diagnostic-helpers-and-defer-code-coverag.ipd.md
- Post-review-sweep orchestrator coverage reconciliation in `runner_shared.py` and summary block in `render_stream.py`: owned by independent sibling Order 02 (`56cuq-wur40`).
  - Carrier: 56cuq-wur40

## Scope check

- Over-scope: none. Every path in `Scope-Paths` (`agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`) directly implements, documents, or verifies `Item.plan_role`, `SCHEMA_VERSION = 7`, and `--kind`/`--not-kind` filtering.
- Under-scope: none. All three test files across `tests/` that pin `attention.SCHEMA_VERSION == 6` are included in `Scope-Paths`, and `tests/test_command_surface_declarations.py` is run in validation to verify CLI/declaration parity.

## Required tests / validation

- Static lint on all modified Python files:
  `python3 -m ruff check --select F agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py tests/test_attention.py tests/test_attended_first_class_and_drain_fixes.py tests/test_review_staleness_advisory.py` (expect exit `0`, `All checks passed!`).
- Static type check on all modified source modules:
  `python3 -m mypy agent_workflows/attention.py agent_workflows/cli.py agent_workflows/command_surface.py` (expect exit `0`, `Success: no issues found in 3 source files`).
- Targeted behavioral test suites:
  `python3 -m pytest tests/test_attention.py tests/test_attended_first_class_and_drain_fixes.py tests/test_review_staleness_advisory.py tests/test_command_surface_declarations.py` (expect exit `0`).
- Full repository test suite (bare invocation):
  `python3 -m pytest` (expect exit `0`; if exit `1` occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit `0` and paste both summaries).
- Repository integrity gates:
  `aw check meta` (expect exit `0`) and `aw sanitize --agent` (expect exit `0`, `findings: 0`).

## Spec / documentation sync

- Update `docs/cli-output-contract.md` Section `16.4 Command Coverage, Exceptions, Renamed Flags, and Exemptions`, `agent_workflows/cli.py::_DESCRIPTIONS["next"]`, and `agent_workflows/command_surface.py` (`next` and `attention` declarations) to document `--kind`/`--plan-role`, `--not-kind`/`--not-plan-role`, fail-closed exit `2`, and JSON `schema_version` `7` (`plan_role`).

## Open questions

### OQ-01: Which flag names and JSON schema contract should `aw attention` use for plan-kind filtering?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add `--kind` (alias `--plan-role`) and `--not-kind` (alias `--not-plan-role`) on `aw next` / `aw attention`. Accept repeatable comma-separated values from `ipd_schema.KINDS` (`child`, `orchestrator`), fail closed with exit `2` on invalid or empty values, and expose `plan_role` on `attention.Item`, `render_json`, and `_item_dict` with an additive bump of `attention.SCHEMA_VERSION` from `6` to `7`. This matches the existing `--plan-role` / `--kind` pairing on `aw ipd scaffold`, mirrors the fail-closed `validate_status_tokens` pattern in `attention.py`, and follows the additive `SCHEMA_VERSION` bump precedent in `agent_workflows/attention.py` (versions `3` through `6`) so machine consumers can distinguish `plan_role: null` from older payloads.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/attention.py` showing `SCHEMA_VERSION = 7`, `Item.plan_role`, `"plan_role": it.plan_role` in `render_json`, `_plan_role_from_fields`, `parse_plan_kind_filters`, fail-closed `ValueError` handling in both `run` and `_run_with_scan_once`, `is_unfiltered_full_json_audit`, `early_need_terminal_fields`, and `kind_filters`/`not_kind_filters` filtering after `attended_filter`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/attention.py` and `python3 -m mypy agent_workflows/attention.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/cli.py` showing `--kind`/`--plan-role`, `--not-kind`/`--not-plan-role`, and `_DESCRIPTIONS["next"]`, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/cli.py` and `python3 -m mypy agent_workflows/cli.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/command_surface.py docs/cli-output-contract.md` showing `legacy_flags` updates on `next`/`attention` and Section `16.4` documentation sync, together with passing outputs (exit `0`) of `python3 -m ruff check --select F agent_workflows/command_surface.py`, `python3 -m mypy agent_workflows/command_surface.py`, and `python3 -m pytest tests/test_command_surface_declarations.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the names of all added test functions in `tests/test_attention.py`, the exit `0` output of `python3 -m pytest tests/test_attention.py`, and pasted CLI output run against a temporary fixture repository containing approved child and orchestrator plans (via `--dir <tmp-repo>` or captured from the behavioral CLI test in `E-04`) demonstrating exit `0` for `aw attention -s approved --kind child --id6-only`, `aw attention -s approved --kind orchestrator --id6-only`, and `aw attention -s approved --not-kind orchestrator --id6-only`, and exit `2` with empty stdout for `aw attention --kind bogus`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git diff tests/test_attended_first_class_and_drain_fixes.py tests/test_review_staleness_advisory.py` showing `schema_version` updated to `7`, together with the exit code and summary output of every command in `## Required tests / validation`: (1) `ruff check --select F` over all 6 modified Python files; (2) `mypy` over all 3 modified source modules; (3) targeted `pytest` over all 4 test modules; (4) bare `python3 -m pytest` (plus `aw suite` if core-tier wall-time triggers under host load); (5) `aw check meta`; and (6) `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`). EXECUTION CONTRACT:
1. Open questions: `OQ-01` is resolved and non-blocking.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, `tests/test_attention.py`, `tests/test_attended_first_class_and_drain_fixes.py`, `tests/test_review_staleness_advisory.py`). Do not expand scope casually; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack` at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 42zug-gey60 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run`, `aw agy run`, `aw codex run`, or `aw kiro run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 42zug-gey60 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 42zug-gey60 --actor <agent/model> --message "<summary>" --apply` on completion.
