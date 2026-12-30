---
id: 66cut-mow28
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/66cut-mow28.jsonl; use `aw show 66cut-mow28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw runs import-turns, clone-safe aw runs turns queries, and aw show --with-runs rendering

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose the standalone crash-import Command-Line Interface (CLI) command `aw runs import-turns <run-id>`, add the clone-safe `aw runs turns` query surface (answering "median tokens and cost per V-item" labelled `self-reported` with offline `.aw/config/` currency display conversion labelled `converted`), and enhance `aw show <id6> --with-runs` to render tracked `turns` and `turn_items` rows without regressing `aw runs analyze`. This delivers specification `11dih-koc76` goals `11dih-koc76 G1` and `11dih-koc76 G2` and requirements `11dih-koc76 R-02` (standalone crash-import CLI), `11dih-koc76 R-03` (`self-reported` labelling), `11dih-koc76 R-04` (offline display currency conversion and mixed-currency refusal), and `11dih-koc76 R-07` (clone-safe query surface and CLI `--help`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Crash-import CLI, clone-safe turns query CLI, and aw show --with-runs rendering

- [ ] E-01 Implement `agent_workflows/turn_cli.py` for `aw runs import-turns` and clone-safe `aw runs turns` with `self-reported` per-item medians/totals and offline `.aw/config/` currency conversion (`11dih-koc76 G1`, `11dih-koc76 G2`, `11dih-koc76 R-02`, `11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`).
  - Depends on: none
  - Expected outcome: `agent_workflows/turn_cli.py` exports `run_import_turns(args)` and `run_turns_query(args)` supporting human, `--json`, and `--agent` (`aw.agent/v1` JSON Lines (JSONL)) output modes. `run_import_turns` resolves `<run-id>` (by ID, substring, or path under the resolved runs root), invokes `import_turns_for_run(repo, run_dir, dry_run=args.dry_run)` in `agent_workflows/turn_recording.py`, exits `0` when missing turns are imported or already present (including clean `adhoc-prompt` skips), exits `1` on `LiveRunImportRefusedError` (refusing to race a live driver) or missing/corrupt run directory, and exits `2` on usage errors. `run_turns_query` reads `artifact_meta.query_turns` and `artifact_meta.query_turn_items` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` so it requires zero local `.aw/records/runs/` files and no pre-existing `.aw/state/index.db` (working on `git clone --depth 1`). It accepts `--id6`, `--role`, `--item-kind` (`all`, `E`, `V`, `unattributed`), and `--currency <ISO4217>`, computes exact median and total tokens (`input`, `output`, `cache_read`, `cache_write`, `reasoning`, `total`), `wall_seconds`, and exact `Decimal` cost per turn and per item, labels every per-item figure `self-reported` (in human text and structured JSON/agent fields `attribution: "self-reported"`), converts costs offline via `turn_telemetry.load_currency_exchange_rates` and `convert_money_amount` when `--currency` is passed (zero network calls, labelling every converted figure `converted` with `rate`, `source`, and `date`), and refuses missing exchange rates or mixed-currency sums without `--currency` at exit `1` (or `2` on malformed ISO 4217 currency code) with an actionable diagnostic.
  - Execution state: pending

- [ ] E-02 Register `aw runs import-turns` and `aw runs turns` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` with complete `--help` text (`11dih-koc76 R-02`, `11dih-koc76 R-07`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/cli.py` registers `_p_runs_import_turns` (`import-turns <run-id>`, `--dir`, `--dry-run`, plus common `--agent`/`--json` flags) and `_p_runs_turns` (`turns`, `--id6`, `--role`, `--item-kind`, `--currency`, `--dir`, plus common `--agent`/`--json` flags) directly on `runs_sub`, dispatches both to `agent_workflows/turn_cli.py`, and updates `cli._DESCRIPTIONS["runs"]` / `_RUNS_DESCRIPTION` so all mutating verbs under `runs` (including `import-turns`) are named accurately. `agent_workflows/command_surface.py` declares `CommandDeclaration(command="runs import-turns", command_class="mutation", ...)` and `CommandDeclaration(command="runs turns", command_class="read", ...)` matching every flag and `(0, 1, 2)` exit contract. Both `aw runs import-turns --help` and `aw runs turns --help` print clear descriptions, flags, examples, and exit codes.
  - Execution state: pending

- [ ] E-03 Enhance `agent_workflows/meta_cli.py::render_artifact_runs_human` to display tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` labels (`11dih-koc76 G2`, `11dih-koc76 R-03`, `11dih-koc76 R-07`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/meta_cli.py::render_artifact_runs_human` keeps the `Run history:` header (reporting `unknown` with zero local runs), `Tracked execution [source: tracked]:` header, and per-table `- <table>: <N> row(s) [source: tracked]` summary line (preserving compatibility with existing `tests/test_run_index_cli_and_coverage.py` assertions and `aw runs analyze` untouched). Under `turns`, it renders one indented detail line per row showing `seq`, `turn_role`, `turn_index`, `host`, optional `model`, `outcome`, `step_count`, optional `tokens_total`, optional `cost_amount` + `cost_currency` + `cost_source`, and optional `wall_seconds`. Under `turn_items`, it renders one indented detail line per row showing `turn_seq`, `item_id`, `step_count`, optional `tokens_total`, optional `cost_amount` + `cost_currency`, optional `wall_seconds`, and an explicit `[self-reported]` label. All lookups use defensive `.get(...)` defaults for partial synthetic rows and sanitize strings through `agent_workflows/meta_cli.py::_safe`.
  - Execution state: pending

- [ ] E-04 Add `tests/test_runs_import_turns_cli.py` covering `aw runs import-turns` crash import, idempotency, live-run refusal, `adhoc-prompt` skip, `--dry-run`, `--agent`/`--json`, and `--help` (`11dih-koc76 R-02`).
  - Depends on: E-02
  - Expected outcome: New behavioral test module `tests/test_runs_import_turns_cli.py` verifies `aw runs import-turns <run-id>` across human, `--json`, and `--agent` (validating every agent record via `agent_workflows/agent_schema.py::validate_agent_record`): imports missing cut-off and ended turns once after a simulated crash (`outcome: "interrupted"` if cut off), produces zero duplicates on repeat runs, previews with zero writes under `--dry-run`, skips `adhoc-prompt` runs cleanly at exit `0`, refuses a live run holding `driver.lock` at exit `1` without writing, and renders accurate `aw runs import-turns --help` output.
  - Execution state: pending

- [ ] E-05 Add `tests/test_runs_turns_query_cli.py` covering clone-safe `aw runs turns`, offline `EUR` conversion, mixed-currency and missing-rate refusals, `aw show --with-runs`, `--help`, and `aw runs analyze` non-regression (`11dih-koc76 R-03`, `11dih-koc76 R-04`, `11dih-koc76 R-07`).
  - Depends on: E-02, E-03
  - Expected outcome: New behavioral test module `tests/test_runs_turns_query_cli.py` verifies across human, `--json`, and `--agent` (`validate_agent_record`): (a) `aw runs turns --item-kind V` answers "median tokens and cost per V-item" from `.aw/records/meta/*.jsonl` with zero local `.aw/records/runs/` files and labels every per-item figure `self-reported`; (b) `--currency EUR` reads `.aw/config/project.json` `currency_exchange_rates` with zero network calls, names rate, source, and date, and labels converted figures `converted`; (c) requesting a currency with no configured rate is refused and summing mixed-currency turns/items without `--currency` is refused; (d) `aw show <id6> --with-runs` renders tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` (and keeps partial synthetic rows passing); (e) `aw runs turns --help` and `aw runs import-turns --help` describe all flags; and (f) `aw runs analyze` on a fixture run does not regress.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` registers all `aw runs <subcmd>` leaves directly on `runs_sub` (`list`, `analyze`, `query`, `export`, `submit`, `answer`, `watch`), and `agent_workflows/command_surface.py` requires a matching `CommandDeclaration` for every leaf (enforced by `tests/test_command_surface_declarations.py`).
- Existing `aw runs query <view>` requires `aw runs analyze` to have published local `analysis.json` / `attempts.jsonl`, so it cannot run on a fresh `git clone --depth 1` with zero local runs. Adding `aw runs turns` directly on `runs_sub` reading `.aw/state/index.db` via `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` makes per-turn and per-item queries strictly clone-safe while leaving `aw runs analyze` and `aw runs query` completely untouched.
- `agent_workflows/meta_cli.py::render_artifact_runs_human` already iterates `runs_dict.get("tracked_execution")` (populated by `agent_workflows/run_index.py::query_artifact_runs` from `turns`, `turn_items`, `changed_paths`, and `plan_items`) and prints `- <table>: <N> row(s) [source: tracked]`. Existing test `tests/test_run_index_cli_and_coverage.py` constructs minimal synthetic rows, so human rendering must use defensive `.get(...)` defaults.
- Specification `11dih-koc76` Section 8 delegated choices (1) and (4) are fixed here: standalone crash importer spelling `aw runs import-turns <run-id>`, and clone-safe query surface `aw runs turns [--id6 ...] [--role ...] [--item-kind E|V|unattributed|all] [--currency <ISO4217>]` alongside `aw show <id6> --with-runs`.
- Run tests bare with `python3 -m pytest` (never add extra `-q`, `-n0`, or `-p no:randomly`). Test observable behavior only; never inspect source code via `inspect` or `ast`.

## Findings

- Putting `run_import_turns` and `run_turns_query` in a dedicated `agent_workflows/turn_cli.py` module keeps `agent_workflows/cli.py` diffs minimal and avoids coupling `cli.py` directly to `turn_recording.py` or `turn_telemetry.py` until invocation time (preserving fast CLI startup via lazy imports).
- Computing medians over exact `Decimal` cost values (taking the exact midpoint `(a + b) / Decimal(2)` for even sample sizes and formatting through `turn_telemetry.format_canonical_decimal`) avoids introducing binary floats into reported median costs.
- This child's `scope_paths` are strictly disjoint from Order 04 (`41ziz-tup75`), enabling safe parallel execution after Order 03 (`49puh-cin85`) lands.

## Proposed changes (ordered, validatable)

### CLI query and crash-import data flow

```mermaid
flowchart LR
    ImportCmd["aw runs import-turns <run-id> [--dry-run]"] --> TurnCLI["agent_workflows/turn_cli.py"]
    TurnsCmd["aw runs turns [--item-kind V] [--currency EUR]"] --> TurnCLI
    ShowCmd["aw show <id6> --with-runs"] --> MetaCLI["agent_workflows/meta_cli.py::render_artifact_runs_human"]
    TurnCLI -->|"import"| Rec["turn_recording.import_turns_for_run"]
    TurnCLI -->|"query (clone-safe)"| AM["artifact_meta.query_turns + query_turn_items (ephemeral_if_uninitialized)"]
    TurnCLI -->|"--currency"| FX["turn_telemetry.load_currency_exchange_rates (.aw/config/) + convert_money_amount"]
    MetaCLI --> RI["run_index.query_artifact_runs (tracked_execution: turns, turn_items)"]
```

### Ordered changes

1. **CLI handlers (`agent_workflows/turn_cli.py`):**
   - Implement `run_import_turns(args)` and `run_turns_query(args)` with human, `--json`, and `--agent` output formatting, exact `Decimal` median/total computation, mandatory `self-reported` per-item labelling, offline `.aw/config/` currency conversion labelled `converted` with rate/source/date, and refusal on missing rates or mixed currencies without conversion.
2. **Parser and command-surface registration (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`):**
   - Register `import-turns` and `turns` subparsers on `runs_sub` with full `--help` text and declare both in `command_surface.py`.
3. **Tracked runs rendering (`agent_workflows/meta_cli.py`):**
   - Extend `render_artifact_runs_human` to print indented `turns` and `turn_items` (tagged `[self-reported]`) lines beneath their `[source: tracked]` counts with defensive `.get(...)` lookups and `_safe` sanitization.
4. **Tests (`tests/test_runs_import_turns_cli.py`, `tests/test_runs_turns_query_cli.py`):**
   - Verify all CLI behaviors, `--help` outputs, agent JSONL schema conformance, offline `EUR` conversion, refusal paths, and `aw runs analyze` non-regression.

## Deferred / out of scope (with reason)

- Wiring `runner_shared.py` and host drivers (`oc`, `agy`, `kiro`, `codex`) for live turn emission, `AW-ITEM` prompts, and `aw <host> run resume`: owned by parallel child `41ziz-tup75`.
  - Carrier: 41ziz-tup75
- Updating `AGENTS.md` managed block, `docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, real `git clone --depth 1` end-to-end tests, pilot `unattributed`/log-growth measurements, and whole-Set verification: owned by child `87xec-raz90`.
  - Carrier: 87xec-raz90

## Scope check

- Over-scope: none. Touches only `agent_workflows/turn_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, and two new test modules (6 total `scope_paths`).
- Under-scope: none. Delivers the complete standalone crash-import CLI, clone-safe turn/item query CLI, offline currency display conversion, and `aw show --with-runs` rendering required by `11dih-koc76 R-02`, `R-03`, `R-04`, and `R-07`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py tests/test_command_surface_declarations.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `11dih-koc76` is `approved` and governs this plan; no spec amendment is needed.
- CLI `--help` outputs are updated in this plan (`11dih-koc76 AC-07`); Markdown docs (`docs/run-analytics.md`, `docs/cli-human-guide.md`, `docs/cli-output-contract.md`, and `AGENTS.md`) are updated in child `87xec-raz90`.

## Open questions

No open questions. Specification `11dih-koc76` Section 8 delegated choices (1) and (4) are resolved here as `aw runs import-turns <run-id>` and clone-safe `aw runs turns` alongside `aw show <id6> --with-runs`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py tests/test_runs_turns_query_cli.py` output confirming (`11dih-koc76 AC-02`, `11dih-koc76 AC-03`, `11dih-koc76 AC-04`) `run_import_turns` imports missing turns idempotently and refuses live runs, and `run_turns_query` answers "median tokens and cost per V-item" labelled `self-reported` with zero local runs, converts offline to `EUR` labelled `converted` (with rate, source, and date) from `.aw/config/project.json`, and refuses missing rates and un-converted mixed currencies.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_command_surface_declarations.py` output plus pasted `aw runs import-turns --help` and `aw runs turns --help` outputs confirming (`11dih-koc76 AC-07`) both commands are registered in `cli.py` and `command_surface.py` with accurate help text, flags, and exit codes.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_cli_and_coverage.py` output confirming (`11dih-koc76 AC-04`) `aw show <id6> --with-runs` renders tracked `turns` and `turn_items` rows with `[source: tracked]` and `[self-reported]` labels (including with zero local runs and partial synthetic rows).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_import_turns_cli.py` output confirming (`11dih-koc76 AC-02`) human, `--json`, and `--agent` (`validate_agent_record`) paths, `--dry-run`, simulated crash import, repeat-run idempotency, `adhoc-prompt` skip, and live-run refusal all pass.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runs_turns_query_cli.py tests/test_run_index_analyze_migration.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/turn_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/meta_cli.py`, and `aw check --agent` outputs confirming (`11dih-koc76 AC-03`, `11dih-koc76 AC-04`, `11dih-koc76 AC-05`, `11dih-koc76 AC-07`) zero failures, zero type errors, and zero `aw runs analyze` regressions.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 66cut-mow28 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/turn_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, `tests/test_runs_import_turns_cli.py`, and `tests/test_runs_turns_query_cli.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 66cut-mow28 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 66cut-mow28 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
