---
id: 66cut-mow28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/66cut-mow28.jsonl; use `aw show 66cut-mow28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw runs import-turns, clone-safe aw runs turns queries, and aw show --with-runs rendering

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose the standalone crash-import Command-Line Interface (CLI) command `aw runs import-turns <run-id>`, add the clone-safe `aw runs turns` query surface (answering "median tokens and cost per V-item" labelled `self-reported` with offline `.aw/config/` currency display conversion labelled `converted`), and enhance `aw show <id6> --with-runs` to render tracked `turns` and `turn_items` rows without regressing `aw runs analyze`. This delivers specification `11dih-koc76` goals `11dih-koc76 G1` and `11dih-koc76 G2` and requirements `11dih-koc76 R-02` (standalone crash-import CLI), `11dih-koc76 R-03` (`self-reported` labelling), `11dih-koc76 R-04` (offline display currency conversion and mixed-currency refusal), and `11dih-koc76 R-07` (clone-safe query surface and CLI `--help`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Crash-import CLI, clone-safe turns query CLI, and aw show --with-runs rendering

- [x] E-01 Implement `agent_workflows/turn_cli.py` (proposed) for `aw runs import-turns` and clone-safe `aw runs turns` with `self-reported` per-item medians/totals and offline `.aw/config/` currency conversion (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`).
  - Depends on: none
  - Expected outcome: `agent_workflows/turn_cli.py` (proposed) exports `run_import_turns(args)` and `run_turns_query(args)` supporting human, `--json`, and `--agent` (`aw.agent/v1` JSON Lines (JSONL), with `cmd: "runs import-turns"` and `cmd: "runs turns"`) output modes, resolving `repo_root` via `agent_workflows/cli.py::resolve_verb_repo_root(getattr(args, "dir", None))`:
    1. **`run_import_turns(args)`:** exits `2` (emitting a valid `--agent` / `--json` error record when requested) if `<run-id>` is omitted; resolves `<run-id>` via `agent_workflows/runs_watch.py::resolve_run_dir` (refusing ambiguous substring matches or missing/corrupt run directories cleanly at exit `1` without picking an arbitrary run); invokes `import_turns_for_run(repo_root, run_dir, dry_run=bool(getattr(args, "dry_run", False)))` in `agent_workflows/turn_recording.py` (proposed, from Order 03 `49puh-cin85`); exits `0` when missing turns are imported, already present, or skipped cleanly (`adhoc-prompt`); and exits `1` on `LiveRunImportRefusedError` (refusing to race a live driver).
    2. **`run_turns_query(args)`:** reads `artifact_meta.query_turns` and `artifact_meta.query_turn_items` (from Order 02 `20yuw-hud44`, passing `project_context=meta_cli.meta_context(repo_root)`) inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` so it requires zero local `.aw/records/runs/` files and no pre-existing `.aw/state/index.db` (working on `git clone --depth 1`). Accepts `--id6` / `--ipd` (reading `getattr(args, "ipd", None)`), `--role` (validating against `turn_telemetry.TURN_ROLES` and exiting `2` on unknown roles), `--item-kind` (`all` -> unfiltered, `E` -> `item_prefix="E-"`, `V` -> `item_prefix="V-"`, `unattributed` -> `item_id="unattributed"`), and `--currency <ISO4217>` (validating against `turn_telemetry.ISO_4217_RE` and exiting `2` on malformed codes).
    3. **Aggregations, `self-reported` labels, and offline currency conversion:** computes exact median and total tokens (`input`, `output`, `cache_read`, `cache_write`, `reasoning`, `total`), `wall_seconds`, and exact `Decimal` cost per turn and per item, skipping SQLite `NULL` values (never coercing `NULL` to `0`, and returning `None`/`-` when zero non-`NULL` samples exist). Labels every per-item figure `self-reported` (in human text and structured JSON/agent fields `attribution: "self-reported"`). When `--currency` is supplied, loads rates offline via `turn_telemetry.load_currency_exchange_rates(repo_root)` and converts via `convert_money_amount` (zero network calls), labelling converted figures (`converted: True`) as `converted` with `rate`, `source`, and `date` while keeping same-currency figures (`converted: False`) unlabelled as converted. Refuses missing exchange rates and refuses BOTH mixed-currency totals AND mixed-currency medians without `--currency` at exit `1` with an actionable diagnostic.
  - Execution state: performed

- [x] E-02 Register `aw runs import-turns` and `aw runs turns` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` with complete `--help` text and synchronized `runs` mutating-verb tests (`11dih-koc76 R-02`, `11dih-koc76 R-07`).
  - Depends on: E-01
  - Expected outcome:
    1. **Subparsers and `destshadow` parity (`agent_workflows/cli.py`):** register `_p_runs_import_turns` (`import-turns`, optional positional `run_id` with `nargs="?"`, `default=None`, `--dir`/`--repo` with `dest="dir", default=argparse.SUPPRESS`, `--dry-run`, and `parents=[common]`) and `_p_runs_turns` (`turns`, `--id6`/`--ipd` with `dest="ipd", default=argparse.SUPPRESS`, `--role`, `--item-kind`, `--currency`, `--dir`/`--repo` with `dest="dir", default=argparse.SUPPRESS`, and `parents=[common]`) directly on `runs_sub`, matching `tests/test_runs_flag_position_parity.py`. Intercept `runs_cmd == "import-turns"` and `runs_cmd == "turns"` in `if args.command == "runs":` BEFORE `if runs_cmd and runs_cmd != "list": return run_cli.run_cli(args)` and dispatch lazily to `agent_workflows/turn_cli.py` (proposed).
    2. **Family help descriptions and synchronized tests:** update both `cli._DESCRIPTIONS["runs"]` (naming `'turns'` among the read leaves and `'import-turns'` in single quotes among the `"SIX exceptions"`) and `cli._RUNS_DESCRIPTION` (naming `` `aw runs turns` `` and `` `aw runs import-turns` `` under `"with SIX exceptions"`), and update the hardcoded `"FIVE exceptions"` / 5-verb assertions in `tests/test_run_analytics_cli.py` (`["analyze", "answer", "export", "import-turns", "repair", "submit"]` and `"SIX exceptions"`) and `tests/test_runs_answer.py` (`"with SIX exceptions"`).
    3. **Command surface declarations (`agent_workflows/command_surface.py`):** declare `CommandDeclaration(command="runs import-turns", command_class="mutation", human_recipe="status", agent_record_kind="result", mutation_gate="none", legacy_flags=("--dir", "--repo", "--dry-run", "--agent", "--json"), exit_contract=(0, 1, 2))` and `CommandDeclaration(command="runs turns", command_class="read", human_recipe="detail", agent_record_kind="result", mutation_gate="none", legacy_flags=("--id6", "--ipd", "--role", "--item-kind", "--currency", "--dir", "--repo", "--agent", "--json"), exit_contract=(0, 1, 2))`. Both `aw runs import-turns --help` and `aw runs turns --help` print clear descriptions, flags, examples, and exit codes.
  - Execution state: performed

- [x] E-03 Enhance `agent_workflows/meta_cli.py::render_artifact_runs_human` to display tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` labels (`11dih-koc76 G2`, `11dih-koc76 R-03`, `11dih-koc76 R-07`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/meta_cli.py::render_artifact_runs_human` keeps the `Run history:` header (reporting `unknown` with zero local runs), `Tracked execution [source: tracked]:` header, and per-table `- <table>: <N> row(s) [source: tracked]` summary line (preserving compatibility with `tests/test_run_index_cli_and_coverage.py`, leaving `changed_paths`/`plan_items` rendering and `aw runs analyze` untouched). Under `turns`, it renders one indented detail line per row showing `seq`, `turn_role`, `turn_index`, `outcome`, and omitting absent/`None` optional fields (never printing literal `None`) while rendering present `host`, `model`, `step_count`, `tokens_total`, `cost_amount` + `cost_currency` + `cost_source`, and `wall_seconds`. Under `turn_items`, it renders one indented detail line per row showing `turn_seq`, `item_id`, `step_count`, omitting absent/`None` optional fields while rendering present `tokens_total`, `cost_amount` + `cost_currency`, and `wall_seconds`, and always including an explicit `[self-reported]` label. All lookups use defensive `.get(...)` defaults for partial synthetic rows and sanitize strings through `agent_workflows/meta_cli.py::_safe`.
  - Execution state: performed

- [x] E-04 Add `tests/test_runs_import_turns_cli.py` (proposed) covering `aw runs import-turns` crash import, idempotency, live-run refusal, `adhoc-prompt` skip, `--dry-run`, missing/ambiguous `<run-id>`, `--agent`/`--json`, and `--help` (`11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: New behavioral test module `tests/test_runs_import_turns_cli.py` (proposed) verifies `aw runs import-turns <run-id>` across human, `--json`, and `--agent` (validating every agent record via `agent_workflows/agent_schema.py::validate_agent_record` with `cmd == "runs import-turns"`): imports missing cut-off and ended turns once after a simulated crash (`outcome: "interrupted"` if cut off), produces zero duplicates on repeat runs, previews with zero writes under `--dry-run`, skips `adhoc-prompt` runs cleanly at exit `0`, refuses a live run holding `driver.lock` or an ambiguous/missing run ID at exit `1` without writing, exits `2` (with valid `--agent` record) when `<run-id>` is omitted, supports both `--dir` and `--repo` before or after the leaf, and renders accurate `aw runs import-turns --help` output.
  - Execution state: performed

- [x] E-05 Add `tests/test_runs_turns_query_cli.py` (proposed) covering clone-safe `aw runs turns`, offline `EUR` (Euro) conversion, same-currency identity, mixed-currency and missing-rate refusals, `NULL` skipping, `aw show --with-runs`, `--help`, and `aw runs analyze` non-regression (`11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`).
  - Depends on: E-02, E-03
  - Expected outcome: New behavioral test module `tests/test_runs_turns_query_cli.py` (proposed) verifies across human, `--json`, and `--agent` (`validate_agent_record` with `cmd == "runs turns"`): (a) `aw runs turns --item-kind V` answers "median tokens and cost per V-item" from `.aw/records/meta/*.jsonl` with zero local `.aw/records/runs/` files and no pre-existing `.aw/state/index.db`, skips `NULL` token/cost rows without coercing them to `0`, and labels every per-item figure `self-reported`; (b) `--currency EUR` reads `.aw/config/project.json` `currency_exchange_rates` with zero network calls, names rate, source, and date, and labels converted figures `converted` while keeping same-currency figures (`--currency USD` on USD data) unlabelled as converted (`converted: False`); (c) requesting a currency with no configured rate is refused at exit `1`, summing or taking a median over mixed-currency turns/items without `--currency` is refused at exit `1`, and invalid `--role` or malformed `--currency` exits `2`; (d) `aw show <id6> --with-runs` renders tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` (omitting absent/`None` optional fields on partial synthetic rows); (e) `aw runs turns --help` and `aw runs import-turns --help` describe all flags; and (f) `aw runs analyze` on a fixture run does not regress.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` registers all `aw runs <subcmd>` leaves directly on `runs_sub` (`list`, `analyze`, `query`, `export`, `submit`, `answer`, `watch`), intercepts non-ledger leaves before `if runs_cmd and runs_cmd != "list": return run_cli.run_cli(args)`, and `agent_workflows/command_surface.py` requires a matching `CommandDeclaration` for every leaf (enforced by `tests/test_command_surface_declarations.py`).
- Under `destshadow` (`52dav-mon25`, enforced by `tests/test_runs_flag_position_parity.py`), family parser `p_runs` already declares `--dir`/`--repo` (`dest="dir"`) and `--ipd`/`--id6` (`dest="ipd"`) with `default=argparse.SUPPRESS`; every leaf on `runs_sub` re-declaring those flags must use identical `dest` and `default=argparse.SUPPRESS`, and making `import-turns`'s positional `run_id` `nargs="?"` (default `None`, exiting `2` when omitted, matching `_p_runs_query`'s `view`) keeps `test_runs_flag_position_parity.py` green without modifying that test file.
- `tests/test_run_analytics_cli.py` (`expected_named == ["analyze", "answer", "export", "repair", "submit"]` and `"FIVE exceptions"`) and `tests/test_runs_answer.py` (`"with FIVE exceptions"`) directly assert the exact named mutating verb list and count rendered by `cli._DESCRIPTIONS["runs"]` and `cli._RUNS_DESCRIPTION`; adding `runs import-turns` as a `mutation` command requires updating both descriptions and both test files together.
- Existing `aw runs query <view>` requires `aw runs analyze` to have published local `analysis.json` / `attempts.jsonl`, so it cannot run on a fresh `git clone --depth 1` with zero local runs. Adding `aw runs turns` directly on `runs_sub` reading `.aw/state/index.db` via `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` makes per-turn and per-item queries strictly clone-safe while leaving `aw runs analyze` and `aw runs query` completely untouched.
- `agent_workflows/meta_cli.py::render_artifact_runs_human` already iterates `runs_dict.get("tracked_execution")` (populated by `agent_workflows/run_index.py::query_artifact_runs` via `meta_cli.query_runs_for_ids`, which already uses `ephemeral_if_uninitialized()` and `_maybe_check_freshness`) and prints `- <table>: <N> row(s) [source: tracked]`. Existing test `tests/test_run_index_cli_and_coverage.py` constructs minimal synthetic rows with only 8 columns on `turns` and 4 columns on `turn_items`, so human rendering must use defensive `.get(...)` defaults and omit absent/`None` optional fields.
- `agent_workflows/runs_watch.py::resolve_run_dir` already resolves a run ID, substring, or direct run directory path under the resolved runs root.
- Specification `11dih-koc76` Section 8 delegated choices (1) and (4) are fixed here: standalone crash importer spelling `aw runs import-turns <run-id>`, and clone-safe query surface `aw runs turns [--id6 ...] [--role ...] [--item-kind E|V|unattributed|all] [--currency <ISO4217>]` alongside `aw show <id6> --with-runs`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Putting `run_import_turns` and `run_turns_query` in a dedicated `agent_workflows/turn_cli.py` (proposed) module keeps `agent_workflows/cli.py` diffs minimal and avoids coupling `cli.py` directly to `turn_recording.py` or `turn_telemetry.py` until invocation time (preserving fast CLI startup via lazy imports).
- Computing medians over non-`NULL` exact `Decimal` cost values (taking the exact midpoint `(a + b) / Decimal(2)` for even sample sizes and formatting through `turn_telemetry.format_canonical_decimal`) avoids introducing binary floats into reported median costs and prevents `NULL` rows from skewing medians to `0`.
- Updating `tests/test_run_analytics_cli.py` and `tests/test_runs_answer.py` alongside `cli._DESCRIPTIONS["runs"]` and `cli._RUNS_DESCRIPTION`, and matching `p_runs`'s `dest="dir"` / `dest="ipd"` `argparse.SUPPRESS` convention, keeps the full existing `runs` CLI surface test suite green on merge.
- This child's `scope_paths` (8 paths) are strictly disjoint from Order 04 (`41ziz-tup75`), enabling safe parallel execution after Order 03 (`49puh-cin85`) lands.

## Proposed changes (ordered, validatable)

### CLI query and crash-import data flow

```mermaid
flowchart LR
    ImportCmd["aw runs import-turns [run-id] [--dry-run]"] --> TurnCLI["agent_workflows/turn_cli.py (proposed)"]
    TurnsCmd["aw runs turns [--item-kind V] [--currency EUR]"] --> TurnCLI
    ShowCmd["aw show <id6> --with-runs"] --> MetaCLI["agent_workflows/meta_cli.py::render_artifact_runs_human"]
    TurnCLI -->|"import (runs_watch.resolve_run_dir)"| Rec["turn_recording.import_turns_for_run"]
    TurnCLI -->|"query (clone-safe, NULL-skipping)"| AM["artifact_meta.query_turns + query_turn_items (ephemeral_if_uninitialized)"]
    TurnCLI -->|"--currency"| FX["turn_telemetry.load_currency_exchange_rates (.aw/config/) + convert_money_amount"]
    MetaCLI --> RI["run_index.query_artifact_runs (tracked_execution: turns, turn_items)"]
```

### Ordered changes

1. **CLI handlers (`agent_workflows/turn_cli.py` (proposed)):**
   - Implement `run_import_turns(args)` (validating missing `<run-id>` at exit `2`, resolving via `runs_watch.resolve_run_dir`, handling `LiveRunImportRefusedError` and ambiguous runs at exit `1`) and `run_turns_query(args)` (validating `--role` and `--currency` at exit `2`, mapping `--item-kind` to `item_prefix`/`item_id`, passing `project_context`, skipping `NULL` values, computing exact `Decimal` medians/totals, mandatory `self-reported` per-item labelling, offline `.aw/config/` currency conversion labelling only `converted: True` figures with rate/source/date, and refusing missing rates or mixed-currency totals and medians without `--currency` at exit `1`).
2. **Parser, command-surface registration, and synchronized `runs` help tests (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_run_analytics_cli.py`, `tests/test_runs_answer.py`):**
   - Register `_p_runs_import_turns` (`run_id` `nargs="?"`, `--dir`/`--repo` `default=argparse.SUPPRESS`, `--dry-run`) and `_p_runs_turns` (`--id6`/`--ipd` `dest="ipd", default=argparse.SUPPRESS`, `--role`, `--item-kind`, `--currency`, `--dir`/`--repo` `default=argparse.SUPPRESS`) on `runs_sub`, intercept both before `run_cli.run_cli`, declare both in `command_surface.py`, update `cli._DESCRIPTIONS["runs"]` and `cli._RUNS_DESCRIPTION` to `"SIX exceptions"`, and update `tests/test_run_analytics_cli.py` and `tests/test_runs_answer.py`.
3. **Tracked runs rendering (`agent_workflows/meta_cli.py`):**
   - Extend `render_artifact_runs_human` to print indented `turns` and `turn_items` (tagged `[self-reported]`) lines beneath their `[source: tracked]` counts with defensive `.get(...)` lookups, omitting absent/`None` optional fields, and `_safe` sanitization.
4. **Tests (`tests/test_runs_import_turns_cli.py` (proposed), `tests/test_runs_turns_query_cli.py` (proposed)):**
   - Verify all CLI behaviors, `--help` outputs, `destshadow` flag-position parity, agent JSONL schema conformance, offline `EUR` conversion and same-currency identity, `NULL` skipping, refusal paths (including mixed-currency medians and totals), and `aw runs analyze` non-regression.

## Deferred / out of scope (with reason)

- Wiring `runner_shared.py` and host drivers (`oc`, `agy`, `kiro`, `codex`) for live turn emission, `AW-ITEM` prompts, and `aw <host> run resume`: owned by parallel child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
  - Carrier-Evidence: .aw/records/plans/executed/20261229-turnrecord-04-41ziz-tup75-wire-runner-shared-and-host-drivers-for-aw-item-prompts-turn.ipd.md
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, real `git clone --depth 1` end-to-end tests, pilot `unattributed`/log-growth measurements, and whole-Set verification: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/turn_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, two new test modules, and two existing `runs` help test modules whose hardcoded `"FIVE exceptions"` assertions directly track `runs` mutating leaves (8 total `scope_paths`).
- Under-scope: none. Delivers the complete standalone crash-import CLI, clone-safe turn/item query CLI, offline currency display conversion, and `aw show --with-runs` rendering required by `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, and `11dih-koc76 R-07`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py tests/test_command_surface_declarations.py tests/test_runs_flag_position_parity.py tests/test_run_analytics_cli.py tests/test_runs_answer.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `implementing` (graduated from `approved`) and governs this plan; no spec amendment is needed.
- CLI `--help` outputs are updated in this plan (`11dih-koc76 AC-07`); Markdown docs (`docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, and `AGENTS.md`) are updated in child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` Section 8 delegated choices (1) and (4) are resolved here as `aw runs import-turns <run-id>` and clone-safe `aw runs turns` alongside `aw show <id6> --with-runs`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py` output confirming (`11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`) `run_import_turns` imports missing turns idempotently, refuses live runs and ambiguous runs at exit `1`, and exits `2` on omitted `<run-id>`, and `run_turns_query` answers "median tokens and cost per V-item" labelled `self-reported` with zero local runs while skipping `NULL` values, converts offline to `EUR` labelled `converted` (with rate, source, and date) from `.aw/config/project.json` without mislabelling same-currency values, refuses missing rates and un-converted mixed-currency totals and medians at exit `1`, and refuses invalid `--role` or malformed `--currency` at exit `2`.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py` exited 0: `tests/test_runs_turns_query_cli.py ..... [ 62%]`, `tests/test_runs_import_turns_cli.py ... [100%]`, `8 passed in 1.75s` (Using `--randomly-seed=2300995200`, 0 unlisted slow tests).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py tests/test_runs_flag_position_parity.py tests/test_run_analytics_cli.py tests/test_runs_answer.py` output plus pasted `aw runs import-turns --help` and `aw runs turns --help` outputs confirming (`11dih-koc76 AC-07`) both commands are registered on `runs_sub` and in `command_surface.py` with `destshadow` flag-position parity, updated `"SIX exceptions"` `runs` help text, and accurate flags and exit codes.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py tests/test_runs_flag_position_parity.py tests/test_run_analytics_cli.py tests/test_runs_answer.py` exited 0: `tests/test_runs_answer.py ............... [ 13%]`, `tests/test_command_surface_declarations.py .. [ 15%]`, `tests/test_run_analytics_cli.py ... (90 passed) [ 96%]`, `tests/test_runs_flag_position_parity.py .... [100%]`, `111 passed in 5.49s` (Using `--randomly-seed=967524537`). `aw runs import-turns --help` exited 0 documenting `[run-id]`, `--dir`/`--repo`, `--dry-run`, `--agent`, `--json`, examples, and `Exit codes: 0 imported, already present, dry-run preview, or adhoc-prompt skipped; 1 refused (live driver.lock, missing/ambiguous/corrupt run directory, or lock error); 2 usage error (missing <run-id> or conflicting output flags).` `aw runs turns --help` exited 0 documenting `--id6`/`--ipd`, `--role`, `--item-kind {all,E,V,unattributed}`, `--currency ISO4217`, `--dir`/`--repo`, `--agent`, `--json`, examples, and `Exit codes: 0 query succeeded; 1 refused (missing offline exchange rate, malformed currency config, or mixed currencies without --currency); 2 usage error (unknown --role, invalid --item-kind, malformed --currency, or conflicting output flags).`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_cli_and_coverage.py` output confirming (`11dih-koc76 AC-04`) `aw show <id6> --with-runs` renders tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` labels (including with zero local runs and partial synthetic rows, omitting absent/`None` optional fields).
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_cli_and_coverage.py` exited 0: `tests/test_run_index_cli_and_coverage.py ......... [ 64%]`, `tests/test_runs_turns_query_cli.py ..... [100%]`, `14 passed in 2.57s` (Using `--randomly-seed=3919978835`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py` output confirming (`11dih-koc76 AC-02`) human, `--json`, and `--agent` (`validate_agent_record`, `cmd == "runs import-turns"`) paths, `--dry-run`, simulated crash import, repeat-run idempotency, `adhoc-prompt` skip, omitted `<run-id>` exit `2`, and live-run/ambiguous-run refusal all pass.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py` exited 0: `tests/test_runs_import_turns_cli.py ... [100%]`, `3 passed in 0.82s` (Using `--randomly-seed=4140122238`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_analyze_migration.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`, and `aw check --agent` outputs confirming (`11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-07`) zero failures, zero type errors, and zero `aw runs analyze` regressions.
  - Observed evidence: (1) `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_analyze_migration.py` exited 0: `tests/test_run_index_analyze_migration.py ....... [ 58%]`, `tests/test_runs_turns_query_cli.py ..... [100%]`, `12 passed in 2.05s` (`--randomly-seed=1705387190`). (2) Bare `python3 -m pytest` exited 0: `4058 passed, 1 skipped, 7 warnings in 27.73s` (0 unlisted slow tests, within 30.00s core wall-time budget). (3) `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py` exited 0: `Success: no issues found in 4 source files`. (4) `aw check --agent` exited 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 66cut-mow28 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/turn_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, `tests/test_runs_import_turns_cli.py`, `tests/test_runs_turns_query_cli.py`, `tests/test_run_analytics_cli.py`, and `tests/test_runs_answer.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 66cut-mow28 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 66cut-mow28 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
