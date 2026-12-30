---
id: 87fux-now67
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/87fux-now67.jsonl; use `aw show 87fux-now67`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add clone-safe changed_paths and plan_items CLI queries, update docs, and verify Set execrecord

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete approved specification `34yef-mak44` requirement `34yef-mak44 R-11` and acceptance criteria `34yef-mak44 AC-03` (parts a and c), `34yef-mak44 AC-08` (`aw runs analyze` non-regression), and `34yef-mak44 AC-10` on combined `HEAD` after children `78han-nah62`, `34piy-cog36` (or its maintainer-approved replacement Set `execenforce`), and `40nex-vig96` execute. Expose clone-safe `changed_paths` and `plan_items` queries on `aw find` via Command-Line Interface (CLI) flags `--changed-path`, `--item-decision`, and `--verifier-verdict`, refine `aw show <id6> --with-runs` tracked-execution rendering, update CLI `--help` and repository documentation, add shallow-clone (`git clone --depth 1`) end-to-end tests, and run whole-Set verification across all Set `execrecord` deliverables.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Clone-safe CLI queries, documentation sync, and whole-Set verification

- [x] E-01 Add clone-safe `--changed-path`, `--item-decision`, and `--verifier-verdict` query flags to `aw find` in `agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`34yef-mak44 R-11`).
  - Depends on: none
  - Expected outcome: `aw find` (registered under `if _verb == "find":` in `agent_workflows/cli.py` and declared under `command="find"` in `agent_workflows/command_surface.py`) accepts `--changed-path <repo-relative-path>`, `--item-decision <verified|refused|accepted-with-override>`, and `--verifier-verdict <agrees|disagrees|not-checked|unrecognized>`. `agent_workflows/cli.py::_run_find_impl` normalizes `--changed-path` to repository-relative POSIX form (converting `\` to `/` and stripping leading `./`) and refuses empty, whitespace-only, absolute, Windows-drive, `..`-traversal, or control-character values at exit `2` (`cannot-run`) across human, `--json`, `--agent`, and `--paths` modes. When any execution-record filter is active, `_run_find_impl` defaults `norm` and `types` to `plans` if no explicit artifact type or `--type` selector was provided (returning zero matches at exit `0` when the caller restricts `types` to non-plan types), sets `need_structured_items = True`, and queries SQLite directly via `artifact_meta.query_changed_paths` and `artifact_meta.query_plan_items` using `project_context=batch_ctx` inside the existing `scan_once()` and `ephemeral_if_uninitialized()` context (requiring zero local `.aw/records/runs/` files, so queries work on `git clone --depth 1`). Multiple active execution-record flags intersect by normalized plan `id6` (passing both `decision` and `verifier_verdict` together into `query_plan_items`). Filtered `all_lines`, `all_paths`, and `all_items` stay strictly index-aligned (`len(all_lines) == len(all_paths) == len(all_items)`) so `--paths`, `--limit`, `--with-runs`, and `count` remain consistent. Each matched item in `--agent` and `--json` (`json_data["items"]`) carries `matched_changed_paths` (`path`, `change`, `from_path`, `in_scope`, `scope_reason`, `finalize_seq`) and/or `matched_plan_items` (`item_id`, `item_kind`, `result`, `verifier_verdict`, `decided_by`, `decision`, `evidence_present`, `source`, `finalize_seq`) with `scope_reason` sanitized via `agent_workflows/agent_schema.py::redact_home_paths`, and `--json` `data` also exposes `changed_paths_matches` and `plan_items_matches`. Human output prints each matched plan line followed by its matched changed-path details (`change`, `from_path` on rename, `in_scope`) and/or matched `item_id` details (`decision`, `verifier_verdict`) without adding extra entries to `all_lines`. `agent_workflows/cli.py::_build_find_continuation_parts`, `filters_dict`, and `has_narrowing_filters` include all three active flags. `aw find --help` lists `--changed-path`, `--item-decision`, and `--verifier-verdict` with their accepted values and clone-safe query descriptions.
  - Execution state: performed

- [x] E-02 Enhance `agent_workflows/meta_cli.py::render_artifact_runs_human` to display tracked `changed_paths` and `plan_items` details in `aw show <id6> --with-runs` (`34yef-mak44 R-11`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/meta_cli.py::render_artifact_runs_human` keeps the `Run history:` header (reporting `unknown` with zero local runs rather than claiming "never ran"), the `Tracked execution [source: tracked]:` header, and the per-table `- <table>: <N> row(s) [source: tracked]` summary line for every table in `runs_dict["tracked_execution"]` (preserving existing `tests/test_run_index_cli_and_coverage.py` assertions and `aw runs analyze` untouched). Under `changed_paths`, it renders one indented detail line per row showing `path`, `change`, optional `from_path` when renamed, `in_scope`/`out-of-scope`, optional `scope_reason`, and optional `finalize_seq`. Under `plan_items`, it renders one indented detail line per row showing `item_id`, `item_kind`, `execution_state` or `result`, optional `decision`, `verifier_verdict`, `decided_by`, and `record_source` (or `source`). All row lookups use defensive `.get(...)` defaults for partial synthetic rows, and every rendered string passes through `agent_workflows/meta_cli.py::_safe`.
  - Execution state: performed

- [x] E-03 Update repository documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`) per `34yef-mak44 R-11` and `34yef-mak44 AC-10`.
  - Depends on: E-02
  - Expected outcome: All four documents describe `op: finalize` (including `changed_paths`, `items`, `turns`, and the `retire_orchestrator` rollup exception), the `changed_paths` and `plan_items` SQLite cache tables, `executed_transition_gate` enforcement, `aw check meta`'s `evidence-changed-after-finalize` check (in `docs/cli-output-contract.md` Section 15 and `docs/artifact-lifecycles.md`), and the clone-safe `aw find --changed-path` / `--item-decision` / `--verifier-verdict` query flags and `aw ipd finalize` verification flags (`--verifier-verdict`, `--decided-by`, `--decision`) in `docs/cli-human-guide.md` and `.aw/records/plans/README.md`. All updated user-facing prose in these four files contains zero Unicode em dashes (`U+2014`) or en dashes (`U+2013`), per `AGENTS.md`.
  - Execution state: performed

- [x] E-04 Add `tests/test_exec_record_queries_and_e2e.py` covering `34yef-mak44 R-07`, `34yef-mak44 R-08`, and `34yef-mak44 R-11` end-to-end (`34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-10`).
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_exec_record_queries_and_e2e.py` passes assertions covering four end-to-end scenarios. First, it creates a repository with finalized plans (including a renamed file and a plan finalized with a `refused` V-item decision and `disagrees` verifier verdict), performs a real `git clone --depth 1` into a fresh directory with zero local `.aw/records/runs/` and no pre-existing `.aw/state/index.db`, and verifies `aw find plans --changed-path <post-rename-path>` (including `change == "renamed"` and `from_path`), `aw find plans --item-decision refused`, `aw find plans --verifier-verdict disagrees`, combined filter intersection, omitted-type defaulting (`aw find --changed-path ...`), non-plan type empty exit `0`, invalid `--changed-path` exit `2`, `--paths`, and `--limit` continuation flag preservation across human, `--json`, and `--agent` (validating every JSON Lines (JSONL) record with `agent_workflows/agent_schema.py::validate_agent_record`), plus `aw show <id6> --with-runs` rendering tracked `changed_paths` and `plan_items` with `[source: tracked]`. Second, it verifies end-to-end reopen (`--allow-terminal-reopen`) and re-finalize retains both `finalize_seq` sets in `changed_paths` while updating `plan_items` and `scope_result` to the latest finalize, and post-finalize evidence tampering triggers `aw check meta` `evidence-changed-after-finalize` without rewriting the plan body. Third, it verifies `aw runs analyze` output on a fixture run matches expected output without regression. Fourth, it verifies `aw find --help` and `aw ipd finalize --help` document the new query and verification flags.
  - Execution state: performed

- [x] E-05 Run whole-Set verification on combined `HEAD` across all Set `execrecord` deliverables (`34yef-mak44 R-01`, `34yef-mak44 R-02`, `34yef-mak44 R-07`, `34yef-mak44 R-08`, `34yef-mak44 R-09`, `34yef-mak44 R-10`, `34yef-mak44 R-11`, `34yef-mak44 R-12`).
  - Depends on: E-04
  - Expected outcome: All Set `execrecord` targeted test modules (`tests/test_artifact_meta_finalize.py`, `tests/test_ipd_finalize_record.py`, `tests/test_runner_finalize_verdicts.py`, `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_meta_log_append_gate.py`, `tests/test_check_meta.py`, and `tests/test_exec_record_queries_and_e2e.py`), bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` all exit `0` with zero errors on combined `HEAD`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` defines `aw find` flags under `if _verb == "find":` (including `--with-runs`), builds `--limit` continuation commands in `agent_workflows/cli.py::_build_find_continuation_parts`, and handles `aw find` dispatch in `agent_workflows/cli.py::_run_find` / `agent_workflows/cli.py::_run_find_impl` inside `agent_workflows/artifact_meta.py::scan_once` and `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized` (which open an in-memory SQLite cache when `.aw/state/index.db` is absent on a fresh clone). `agent_workflows/command_surface.py` registers `CommandDeclaration(command="find", ...)` with `legacy_flags`.
- `agent_workflows/cli.py::_run_find_impl` sets `need_structured_items = bool(ctx.is_agent or ctx.is_json or want_runs)` and emits `json_data["items"] = all_items` only when `want_runs` is true; both gates must include active execution-record filters, and `all_lines`, `all_paths`, and `all_items` must remain 1:1 aligned so `count`, `--limit`, `--paths`, and `--with-runs` stay consistent.
- `agent_workflows/run_index.py::query_artifact_runs` already queries `changed_paths` and `plan_items` from SQLite when those tables exist (`agent_workflows/run_index.py::_TRACKED_EXECUTION_QUERIES`), copying `plan_items.source` into `record_source` and setting `source = "tracked"`.
- `agent_workflows/meta_cli.py::query_runs_for_ids` refreshes freshness from `.aw/records/meta/*.jsonl` before calling `query_artifact_runs`, and `agent_workflows/meta_cli.py::render_artifact_runs_human` already iterates `runs_dict.get("tracked_execution")` and prints table row counts with `[source: tracked]`. Existing test `tests/test_run_index_cli_and_coverage.py::test_tracked_34yef_mak44_tables_labeled_tracked_alongside_local_runs` uses minimal 5-column synthetic rows, so human rendering must read optional fields defensively and pass rendered strings through `agent_workflows/meta_cli.py::_safe`.
- `AGENTS.md` forbids em dashes and en dashes in user-facing documentation (`docs/*.md`, `.aw/records/plans/README.md`).
- Specification `34yef-mak44` Section 8 delegated choice (2) assigns exact CLI query flag selection to this Set; `--changed-path`, `--item-decision`, and `--verifier-verdict` on `aw find` complement `aw find --with-runs` and `aw show --with-runs` without adding a new top-level leaf verb.

## Findings

- Existing `aw find` supports `--json`, `--agent`, `--paths`, and human output modes, and reads `.aw/records/meta/*.jsonl` via `artifact_meta` inside `scan_once()` and `ephemeral_if_uninitialized()`, making it clone-safe by construction on `git clone --depth 1` even before `.aw/state/index.db` exists on disk.
- Adding execution-record filter flags on `aw find` requires returning matched `item_id` details when `--item-decision` or `--verifier-verdict` is passed so operators and agents receive the exact refused V-item IDs rather than only plan IDs, while preserving 1:1 list alignment (`len(all_lines) == len(all_paths) == len(all_items)`), `--limit` continuation flags in `_build_find_continuation_parts`, `json_data["items"]` in `--json` mode, and `redact_home_paths` sanitization in `--agent` mode.

## Proposed changes (ordered, validatable)

### Clone-safe query flow

```mermaid
flowchart LR
    Clone["git clone --depth 1 (zero local runs/, no index.db)"] --> Cache["artifact_meta opens/rebuilds SQLite cache (in-memory or .aw/state/index.db) from .aw/records/meta/*.jsonl"]
    Cache --> Q1["aw find plans --changed-path X -> query_changed_paths (idx_changed_paths_path)"]
    Cache --> Q2["aw find plans --item-decision / --verifier-verdict -> query_plan_items (plan_items)"]
    Cache --> Q3["aw show <id6> --with-runs -> run_index.query_artifact_runs (tracked_execution)"]
    Q1 --> Out["Human / --json / --agent / --paths output with matched path & item details"]
    Q2 --> Out
    Q3 --> Out
```

### Ordered changes

1. **CLI query surface (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`):**
   - Add `--changed-path` (`metavar="PATH"`, default `None`), `--item-decision` (`choices=("verified", "refused", "accepted-with-override")`, default `None`), and `--verifier-verdict` (`choices=("agrees", "disagrees", "not-checked", "unrecognized")`, default `None`) to `aw find` under `if _verb == "find":` in `agent_workflows/cli.py` and register all three in `agent_workflows/command_surface.py`'s `command="find"` declaration (`legacy_flags`).
   - Validate and normalize `--changed-path` upfront in `_run_find_impl` (convert `\` to `/`, strip leading `./`, refuse empty/whitespace, leading `/`, Windows drive prefix, `..` path segments, or control characters with exit `2` `cannot-run` across all output modes).
   - In `_run_find_impl`: when any of these three flags is provided, default `norm = "plans"` and `types = ("plans",)` when no explicit artifact type or `--type` selector was given; set `need_structured_items = True`; query `artifact_meta.query_changed_paths(path=norm_changed_path, project_context=batch_ctx)` and/or `artifact_meta.query_plan_items(decision=item_decision, verifier_verdict=verifier_verdict, project_context=batch_ctx)` inside the existing `scan_once()`/`ephemeral_if_uninitialized()` block (producing an empty intersection when `"plans" not in types`); intersect matching normalized plan `id6`s across all active execution-record filters and keep `all_lines`, `all_paths`, and `all_items` strictly index-aligned.
   - Attach `matched_changed_paths` and/or `matched_plan_items` (sanitizing `scope_reason` through `agent_workflows/agent_schema.py::redact_home_paths`) onto each kept structured item in `all_items`, populate `json_data["items"] = all_items` plus `json_data["changed_paths_matches"]` / `json_data["plan_items_matches"]` in `--json` mode, include active filter keys in `filters_dict` and `has_narrowing_filters`, preserve all three flags in `agent_workflows/cli.py::_build_find_continuation_parts`, and print matched changed-path details (`change`, `from_path`, `in_scope`) and/or matched `item_id` details (`decision`, `verifier_verdict`) per matched plan in human output without inserting extra elements into `all_lines`.
2. **Tracked execution rendering (`agent_workflows/meta_cli.py`):**
   - Keep `agent_workflows/meta_cli.py::render_artifact_runs_human` backward-compatible with existing `run_index` tests (`Run history:` header, `Tracked execution [source: tracked]:` header, and `- <table>: <N> row(s) [source: tracked]` summary lines) while rendering indented detail lines for `changed_paths` and `plan_items` using defensive `.get(...)` lookups and `agent_workflows/meta_cli.py::_safe` sanitization.
3. **Documentation (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, `.aw/records/plans/README.md`):**
   - Document `op: finalize`, `changed_paths`, `plan_items`, `executed_transition_gate`, `evidence-changed-after-finalize` (`docs/cli-output-contract.md` Section 15 and `docs/artifact-lifecycles.md`), and the new `aw find` query flags and `aw ipd finalize` verification flags (`docs/cli-human-guide.md` and `.aw/records/plans/README.md`) using plain ASCII hyphens (zero em or en dashes).
4. **Shallow-clone end-to-end tests and whole-Set verification (`tests/test_exec_record_queries_and_e2e.py`):**
   - Exercise real `git clone --depth 1` queries (including renames, refused V-items, verifier verdicts, flag intersections, `--paths`, `--limit` continuations, empty non-plan results, invalid `--changed-path` exit `2`, and `validate_agent_record`), reopen plus re-finalize retention, `aw check meta` tamper detection, `aw runs analyze` non-regression, and `--help` output, followed by full suite, type-check, repository checks, citation checks, and leak-sanitizer verification on combined `HEAD`.

## Deferred / out of scope (with reason)

- Tracked `op: turn` events, `AW-ITEM` attribution, exact decimal currencies, and `turns`/`turn_items` queries: split into approved standalone specification `11dih-koc76` (`.aw/records/specs/approved/20261228-specturnrec-01-11dih-koc76-tracked-turn-events.spec.md`) on 2026-12-28 (`34yef-mak44 OQ-31`, non-goal `N2`).
  - Carrier-Declined: explicitly non-goal N2 of approved specification 34yef-mak44 per maintainer OQ-31 split on 2026-12-28; owned independently by approved specification 11dih-koc76.
- Promoting `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` in specification `76hik-sih74` finding-code registry (`SPEC_76HIK_FINDING_CODES`) to consume `op: finalize` records: separate follow-on work outside specification `34yef-mak44`'s scope (`34yef-mak44 R-01` through `R-12`).
  - Carrier-Declined: outside specification 34yef-mak44 requirements R-01 through R-12; specification 76hik-sih74 finding-code binding is tracked independently under Set findcodes.

## Scope check

- Over-scope: none. Touches only `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, the 4 documentation files, and 1 new end-to-end test file (8 total `scope_paths`).
- Under-scope: none. Completes `34yef-mak44 R-11`, `34yef-mak44 AC-03` (parts a and c), `34yef-mak44 AC-08` (`aw runs analyze`), `34yef-mak44 AC-10`, and whole-Set verification on combined `HEAD`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_cli_find.py tests/test_find_filters.py tests/test_command_surface_declarations.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py`
- Whole-Set gate on combined `HEAD`:
  - `python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py tests/test_ipd_finalize_record.py tests/test_runner_finalize_verdicts.py tests/test_writers_scope_fields.py tests/test_cutover_log_gates.py tests/test_meta_log_append_gate.py tests/test_check_meta.py tests/test_exec_record_queries_and_e2e.py`
  - `python3 -m pytest`
  - `python3 -m mypy agent_workflows`
  - `aw check --agent`
  - `aw check meta --agent`
  - `aw check citations`
  - `aw attention --check`
  - `aw sanitize --agent`

## Spec / documentation sync

- Updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md` (`34yef-mak44 R-11` / `34yef-mak44 AC-10`).
- Specification `34yef-mak44` requires no amendment; once all six children of Set `execrecord` (including any approved replacement Set for `34piy-cog36`) reach `executed`, the runner/autoclose workflow marks `34yef-mak44` and backlog `20pic-dex34` appropriately per repository lifecycle rules.

## Open questions

No open questions. Specification `34yef-mak44` Section 8 delegated choice (2) assigns CLI query flags to this Set, resolved here as `--changed-path`, `--item-decision`, and `--verifier-verdict` on `aw find`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_cli_find.py tests/test_find_filters.py tests/test_command_surface_declarations.py` output and `aw find --help` excerpt confirming (`34yef-mak44 AC-03`, `34yef-mak44 AC-10`) `--changed-path`, `--item-decision`, and `--verifier-verdict` work in human, `--json`, `--agent`, and `--paths` modes (including `--limit` continuations, flag intersection, non-plan empty exit `0`, invalid `--changed-path` exit `2`, and command-surface declaration parity).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_cli_find.py tests/test_find_filters.py tests/test_command_surface_declarations.py
    collected 44 items
    tests/test_cli_find.py ..............                                    [ 31%]
    tests/test_exec_record_queries_and_e2e.py ......                         [ 45%]
    tests/test_command_surface_declarations.py ..                            [ 50%]
    tests/test_find_filters.py ......................                        [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 44 passed in 5.53s ==============================

    $ aw find --help (excerpt)
      --changed-path PATH   Filter plans by a tracked finalized changed path
                            (repo-relative POSIX path; clone-safe query over
                            tracked changed_paths).
      --item-decision {verified,refused,accepted-with-override}
                            Filter plans by tracked plan_items decision (verified,
                            refused, accepted-with-override; clone-safe query).
      --verifier-verdict {agrees,disagrees,not-checked,unrecognized}
                            Filter plans by tracked plan_items verifier verdict
                            (agrees, disagrees, not-checked, unrecognized; clone-safe query).
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py` output confirming (`34yef-mak44 AC-03`, `34yef-mak44 AC-08`) `aw show <id6> --with-runs` renders tracked `changed_paths` and `plan_items` rows with `[source: tracked]` attribution (including with zero local runs), preserves partial-row compatibility, and does not regress `aw runs analyze`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py tests/test_run_index_cli_and_coverage.py tests/test_run_index_analyze_migration.py
    collected 22 items
    tests/test_exec_record_queries_and_e2e.py ......                         [ 27%]
    tests/test_run_index_cli_and_coverage.py .........                       [ 68%]
    tests/test_run_index_analyze_migration.py .......                        [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 22 passed in 4.69s ==============================
    ```
    Note: Updated pre-existing stale fixture DDL/INSERT in `tests/test_run_index_cli_and_coverage.py::test_tracked_34yef_mak44_tables_labeled_tracked_alongside_local_runs` to use `CREATE TABLE IF NOT EXISTS` and explicit column lists matching the `log_v11` `changed_paths`/`plan_items` schema added by `42buh-dik66`, preserving every assertion verbatim (recorded with `--scope-reason` via `aw commit 87fux-now67`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff --stat` covering `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, and `.aw/records/plans/README.md`, pasted `aw check citations` output confirming valid citations, and pasted output of a Python check (`python3 -c 'from pathlib import Path; bad=[p for p in ("docs/artifact-lifecycles.md","docs/cli-output-contract.md","docs/cli-human-guide.md",".aw/records/plans/README.md") if any(c in Path(p).read_text(encoding="utf-8") for c in ("\u2014","\u2013"))]; print("em_en_dash_files:", bad); assert not bad'`) confirming (`34yef-mak44 AC-10`) zero Unicode em or en dashes in all four documentation files.
  - Observed evidence:
    ```text
    $ git diff --stat e17b075a1c3cd6bdc4c5a7e4a1850c0ac73b2049..HEAD -- docs/artifact-lifecycles.md docs/cli-output-contract.md docs/cli-human-guide.md .aw/records/plans/README.md
     .aw/records/plans/README.md | 48 ++++++++++++++++++++++++++++---------------
     docs/artifact-lifecycles.md | 33 ++++++++++++++++++++++++------
     docs/cli-human-guide.md     | 50 +++++++++++++++++++++++++++++++++++++++++++++
     docs/cli-output-contract.md | 12 ++++++++++-
     4 files changed, 120 insertions(+), 23 deletions(-)

    $ aw check citations
    4 unresolved citation(s) across 19 file(s) (1869 checked; advisory only)
    (All 4 advisory findings are in unrelated pending plan 41jud-vog96; 0 unresolved citations in the 4 updated documentation files; exit 0.)

    $ python3 -c 'from pathlib import Path; bad=[p for p in ("docs/artifact-lifecycles.md","docs/cli-output-contract.md","docs/cli-human-guide.md",".aw/records/plans/README.md") if any(c in Path(p).read_text(encoding="utf-8") for c in ("\u2014","\u2013"))]; print("em_en_dash_files:", bad); assert not bad'
    em_en_dash_files: []
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py` output confirming (`34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-10`) real `git clone --depth 1` queries (`--changed-path` including rename `from_path`, `--item-decision refused`, `--verifier-verdict disagrees`, combined intersection, `--paths`, `--limit` continuation, invalid `--changed-path` exit `2`, and `validate_agent_record`), end-to-end reopen plus re-finalize retention, `aw check meta` tamper detection, `aw runs analyze` non-regression, and `--help` assertions all pass.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_exec_record_queries_and_e2e.py
    collected 6 items
    tests/test_exec_record_queries_and_e2e.py ......                         [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 2.80s ===============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted outputs on combined `HEAD` covering every Set `execrecord` deliverable unit (`tests/test_artifact_meta_finalize.py`, `tests/test_ipd_finalize_record.py`, `tests/test_runner_finalize_verdicts.py`, `tests/test_writers_scope_fields.py`, `tests/test_cutover_log_gates.py`, `tests/test_meta_log_append_gate.py`, `tests/test_check_meta.py`, and `tests/test_exec_record_queries_and_e2e.py`), plus bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check meta --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`, all passing with zero errors (`34yef-mak44 AC-01`, `34yef-mak44 AC-02`, `34yef-mak44 AC-03`, `34yef-mak44 AC-08`, `34yef-mak44 AC-09`, `34yef-mak44 AC-10`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_artifact_meta_finalize.py tests/test_ipd_finalize_record.py tests/test_runner_finalize_verdicts.py tests/test_writers_scope_fields.py tests/test_cutover_log_gates.py tests/test_meta_log_append_gate.py tests/test_check_meta.py tests/test_exec_record_queries_and_e2e.py
    collected 244 items
    tests/test_writers_scope_fields.py ..................................    [ 13%]
    tests/test_exec_record_queries_and_e2e.py ......                         [ 16%]
    tests/test_check_meta.py ..............................                  [ 28%]
    tests/test_artifact_meta_finalize.py ................................... [ 43%]
    ..............................                                           [ 55%]
    tests/test_meta_log_append_gate.py ...........................           [ 66%]
    tests/test_cutover_log_gates.py ......................                   [ 75%]
    tests/test_runner_finalize_verdicts.py ................................. [ 88%]
    ....                                                                     [ 90%]
    tests/test_ipd_finalize_record.py .......................                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 244 passed in 24.33s =============================

    $ python3 -m pytest
    NOTE: 12451 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3993 passed, 1 skipped, 7 warnings in 29.69s
    (exit 0, within 30.00s core tier budget)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 269 source files
    (exit 0)

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":50,"findings_by_severity":{"error":0,"warning":0,"info":50},"evidence":["inventory","rules"],...}
    (exit 0)

    $ aw check meta --agent
    {"schema":"aw.agent/v1","kind":"summary","cmd":"check meta","outcome":"clean","exit":0,"total":0,"emitted":0,"omitted":0,"complete":true,"checked":4288,"counts_by_rule":{},"not_applicable":[]}
    (exit 0)

    $ aw check citations
    4 unresolved citation(s) across 19 file(s) (1869 checked; advisory only; 0 in modified docs; exit 0)

    $ aw attention --check
    aw attention --check: the view is valid. 4249 items checked, 0 violations.
    (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13016,"findings":0,"evidence":["leak-scan"],"next":null}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 87fux-now67 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/meta_cli.py`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `tests/test_exec_record_queries_and_e2e.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 87fux-now67 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 87fux-now67 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
