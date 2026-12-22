---
id: 12boz-zix68
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/12boz-zix68.jsonl; use `aw show 12boz-zix68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire aw synth CLI subcommands, aw.agent/v1 machine protocol, command declarations, epilogs, and completion

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_cli.py` and integrate the complete `aw synth` Command-Line Interface (CLI) command family into `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `agent_workflows/completion.py`, ensuring every leaf adheres to approved specification `37jip-mej96` and the `aw.agent/v1` machine protocol (exits `0`, `1`, `2` only; single redacted `result` or `error` record on stdout; human or JSON Lines (JSONL) progress on stderr), declares a reachable `CommandDeclaration`, adds cross-noun help epilogs, and supports fast dynamic `<run>` completion.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: `aw synth` CLI adapter and `aw.agent/v1` machine protocol

- [x] E-01 Create `agent_workflows/synth_cli.py` implementing handlers for every `aw synth` leaf, human rendering, interactive terminal (TTY) confirmation guard, and `aw.agent/v1` output formatting (`37jip-mej96 R-09`, `37jip-mej96 R-19a`, `37jip-mej96 R-88`, `37jip-mej96 R-100`, `37jip-mej96 R-101`, `37jip-mej96 R-102`, `37jip-mej96 R-103`).
  1. Implement dispatchers for all nineteen leaves of the `37jip-mej96` Section 3.2 canonical grammar: `spec`, `research`, `import` (dual mode: `--kind`/`--brief`/`--candidate` vs `<run> --returns <manifest.json>`, refusing ambiguous or missing combinations with exit 2), `status` (`--plan`, `--explicit`, `--export-config`, defaulting `<run>` to `last`), `list`, `findings`, `resume`, `accept`, `reject`, `decide` (triple mode: `--choose`, `--recover-result`, or `--abandon-attempt`, enforcing mutual exclusivity with exit 2), `cancel`, `finalize`, `config` (`show`, `init`, `set`, `unset`, `roster set`, `roster rm`), and `prune`.
  2. Enforce exit codes `0`, `1`, `2` only (`R-100`), carrying finer run states in `state`, and mapping outcomes per `R-102` and `agent_workflows/agent_schema.py::validate_agent_record` (`preview` -> `kind: result`, `outcome: preview`, `applied: False`, `verified: True`, `complete: False`, exit 0; clean `ready-to-finalize` or `finalized-clean` -> `kind: result`, `outcome: ok`, `verified: True`, `complete: True`, exit 0; warning/limitation `ready-to-finalize` or `finalized-with-limitations` -> `kind: result`, `outcome: findings`, `verified: True`, `complete: True`, exit 1; `waiting-for-human`/`capped`/`interrupted`/`prepared`/`cancelled`/`superseded` -> `kind: result`, `outcome: partial`, `verified: True`, `complete: False`, exit 1; `failed` -> `kind: error`, `outcome: error`, `complete: False`, exit 2; refusal -> `kind: error`, `outcome: cannot-run`, `complete: False`, exit 2; preserving `data.engine_exit` when mapping reused run-family errors). Ensure empty-state read leaves (`list`, `status` with no runs, `config show` without a preferences file) emit schema-valid `aw.agent/v1` records with exit-code parity for `tests/test_agent_surface_conformance.py`.
  3. Under `--agent` (`R-101`), emit exactly one `aw.agent/v1` `result` or `error` JavaScript Object Notation (JSON) line to stdout after redacting through `agent_workflows/project_context.py::redact_public_context` and `agent_workflows/agent_schema.py::redact_home_paths`, applying `--fields` via `agent_workflows/agent_schema.py::filter_record_fields`, and validating via `agent_workflows/agent_schema.py::validate_agent_record` (zero ANSI escape codes or home paths), writing nothing else to stdout. Support `--json` for structured JSON output. Route stage transitions to stderr (`human` lines by default; validated `aw.agent/v1` `item` JSONL records with `schema`, `kind`, `cmd`, `run`, `stage`, `doc`, `participant`, and `event` under `--progress jsonl`).
  4. Include `next` and `next_actions` on every result (`R-103`), follow house human render order (title, outcome banner, findings with `Fix:`, changes, evidence, `Next`, honoring `--no-color`/`NO_COLOR`/non-TTY and always naming states as words without color-only signals), and on an interactive TTY start with `--apply` when `W > 40` (and none of `--yes`, `--no-interactive`, `--agent`, or `--json` is set) ask `Start run with up to <W> dispatches? [y/N]` (aborting cleanly without creating a run or launching dispatches when declined).
  5. Keep `status` and `list` read-only over the event log and manifest within the warm-cache 300 ms latency target for 50-dispatch runs, and ensure `status --explicit` and `status --export-config` reproduce identical frozen request digests when fed back into a new `--prepare-only --apply` start (`R-09`, `R-19a`).
  - Depends on: none
  - Expected outcome: `agent_workflows/synth_cli.py` handles all nineteen `aw synth` leaves with validated, redacted `aw.agent/v1` output, `--fields`/`--json` support, exact exit/outcome mapping, interactive `W > 40` guard, and accessible human output.
  - Execution state: performed

### Task group 2: Parser wiring, `CommandDeclaration` entries, epilogs, and completion

- [x] E-02 Wire the `aw synth` parser tree into `agent_workflows/cli.py`, register all nineteen leaf declarations in `agent_workflows/command_surface.py`, and add active synth `<run>` dynamic completion in `agent_workflows/completion.py` (`37jip-mej96 R-104`).
  1. Add the `synth` top-level subparser and all nineteen leaf subparsers (including nested `config` and `config roster`) in `agent_workflows/cli.py` using `_AwArgumentParser` and `_AlphaHelpFormatter` (preserving strict `_handle_conflict_error`, never `conflict_handler="resolve"`): pass `parents=[common]` (which already inherits `presentation`, avoiding duplicate-option errors under `tests/test_cli_parser_conflict_policy.py`), assign distinct nested subparser `dest`s (`synth_command`, `synth_config_command`, `synth_roster_command`) to satisfy `tests/test_cli_dest_shadowing.py`, wire `synth` into `_build_parser_impl(_only_cmd)` and lazy-import `agent_workflows.synth_cli` inside dispatch to satisfy `tests/test_cli_lazy_startup.py`, accept optional `<brief>` (`nargs="?"`) alongside `--brief-text` and accept `--synthesizers` so `synth_config` returns `deferred-feature` (`R-45`), attach epilogs with `EXAMPLES`, `SAFETY & DEFAULTS`, and `OUTPUT & EXITS` to every leaf, and never spell an Agent Coding Environment (ACE) persona option as `--agent`.
  2. Add the exact epilog line `Multi-model drafting: aw synth spec|research --help` to `p_specs` (`aw specs --help`), `p_research` (`aw research --help`), and `p_run` (`aw run --help`) in `agent_workflows/cli.py` (`R-104`).
  3. Add all nineteen leaf `CommandDeclaration` entries to `agent_workflows/command_surface.py::COMMAND_INVENTORY` with exact `command_class`, `human_recipe`, `agent_record_kind`, `mutation_gate`, and `exit_contract` (subset of `(0, 1, 2)` containing `0` and `2`, never signal-derived codes `130`/`143`) so `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_exit_contract_conformance.py` report zero undeclared leaves, zero unreachable declarations, and zero conformance drift.
  4. Add `synth_active_run_candidates(repo_root)` in `agent_workflows/completion.py` (scanning synth `run-*` directories under `agent_workflows/runner_shared.py::state_root` with `driver.id == "synth"` and non-terminal state without building the full parser) and wire it into `agent_workflows/completion.py::complete_query` for `words[1] == "synth"` and `words[2]` in `("status", "findings", "resume", "accept", "reject", "decide", "cancel", "finalize", "import")` at `cword == 3` within the 50 ms completion budget.
  - Depends on: E-01
  - Expected outcome: `aw synth --help` lists all nineteen leaves, all CLI declaration, dest-shadowing, conflict-policy, lazy-startup, exit-contract, and agent-surface conformance gates pass, cross-noun epilogs appear on `specs`, `research`, and `run`, and completion lists active synth runs within 50 ms.
  - Execution state: performed

### Task group 3: Behavioral tests and verification

- [x] E-03 Add `tests/test_synth_cli_and_protocol.py`, run full verification, and commit path-scoped (`37jip-mej96 R-09`, `37jip-mej96 R-19a`, `37jip-mej96 R-88`, `37jip-mej96 R-100`, `37jip-mej96 R-101`, `37jip-mej96 R-102`, `37jip-mej96 R-103`, `37jip-mej96 R-104`).
  1. Create `tests/test_synth_cli_and_protocol.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `aw synth --help` lists every leaf of the canonical grammar, `command_surface.find_undeclared_leaves` reports zero undeclared leaves, and `aw specs --help`, `aw research --help`, and `aw run --help` each print `Multi-model drafting: aw synth spec|research --help`;
     - under `--agent`, stdout contains exactly one `result` or `error` line passing `agent_schema.validate_agent_record` (with zero ANSI escapes or home paths) across preview (`outcome: preview`, `applied: False`, exit 0), capped run (`outcome: partial`, `complete: false`, `exit: 1`, process exit 1), ready-to-finalize with limitations (`findings`, exit 1), finalized-clean (`ok`, exit 0), refusal (`cannot-run`, exit 2, including `--synthesizers` -> `deferred-feature` and `data.engine_exit` preservation on mapped run-family errors), and empty-state `list`/`status`/`config show`, while `--fields` projects keys cleanly, `--json` emits valid JSON, and `--progress jsonl` emits valid `aw.agent/v1` `item` records on stderr;
     - dual-mode `import`, triple-mode `decide`, and optional `<brief>` with `--brief-text` dispatch cleanly and refuse invalid mode combinations with exit 2;
     - TTY start with `--apply` and `W > 40` prompts `Start run with up to <W> dispatches? [y/N]` (declining creates no run), while `--yes`, `--no-interactive`, and `--agent` skip the prompt;
     - `aw synth status <run> --explicit` prints a start command whose `--prepare-only --apply` run yields the identical frozen request digest; `aw synth status <run> --export-config` piped to `--config` with `--prepare-only --apply` also yields the identical request digest including participant budgets; and every result carries `next` and `next_actions`;
     - warm-cache `aw synth status` and `aw synth list` on a 50-dispatch fixture run complete under 300 ms, and dynamic `<run>` completion returns active synth runs only (excluding non-synth and terminal runs) within the 50 ms budget.
  2. Run targeted pytest (`tests/test_synth_cli_and_protocol.py`, `tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_lazy_startup.py`, `tests/test_cli_parser_conflict_policy.py`, `tests/test_completion.py`), `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 12boz-zix68 -- <paths>`.
  - Depends on: E-02
  - Expected outcome: All targeted tests, CLI conformance and quality gates, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/command_surface.py::COMMAND_INVENTORY` and `find_undeclared_leaves` enforce a strict bijection between argparse parser leaves and `CommandDeclaration` rows, verified by `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`, and `tests/test_cli_quality_gates.py`.
- `agent_workflows/cli.py::_build_parser_impl` builds `common = _AwArgumentParser(add_help=False, parents=[presentation])`, so leaf subparsers pass `parents=[common]` only (avoiding duplicate-option `ArgumentError` under `tests/test_cli_parser_conflict_policy.py`), use distinct nested `dest` names (`tests/test_cli_dest_shadowing.py`), and lazy-load verb handlers inside dispatch (`tests/test_cli_lazy_startup.py`).
- `agent_workflows/agent_schema.py::validate_agent_record` validates every `aw.agent/v1` record (`result`, `summary`, `item`, `error`), enforces exit codes in `(0, 1, 2)`, requires boolean `verified`/`complete` on `result` and `complete != True` on `error`, and rejects ANSI escapes and unsanitized home paths recursively across all string values.
- `agent_workflows/project_context.py::redact_public_context` and `agent_workflows/agent_schema.py::redact_home_paths` / `filter_record_fields` handle redaction and `--fields` projection.
- `agent_workflows/completion.py::complete_query` serves dynamic completions without building the full CLI parser to stay within the 50 ms budget; existing `run_id_candidates` returns all `run-*` directories, so synth `<run>` completion adds `synth_active_run_candidates` filtered to non-terminal `driver.id == "synth"` runs.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/cli.py::_build_parser_impl`, `agent_workflows/command_surface.py::COMMAND_INVENTORY`, and `tests/test_command_surface_declarations.py` | All nineteen leaf parsers under `aw synth` (including `config show|init|set|unset` and `config roster set|rm`) must pass `parents=[common]` only, use distinct nested `dest` names, lazy-load `synth_cli`, carry epilogs (`EXAMPLES`, `SAFETY & DEFAULTS`, `OUTPUT & EXITS`), and register matching `CommandDeclaration` rows to keep all CLI conformance gates green. |
| F-02 | `37jip-mej96` `R-101` and `agent_workflows/agent_schema.py::validate_agent_record` | Keeping stdout strictly to one redacted, schema-validated JSON line under `--agent` while sending validated `--progress jsonl` `item` records to stderr allows callers to parse the final outcome without filtering streaming progress lines. |
| F-03 | `agent_workflows/completion.py::run_id_candidates` and `complete_query` | `run_id_candidates` lists every `run-*` directory (including non-synth and terminal runs), so adding `synth_active_run_candidates` filtered to active `driver.id == "synth"` runs satisfies `37jip-mej96` Section 3.6 within the 50 ms budget. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_cli.py` for all nineteen `aw synth` leaf handlers, `aw.agent/v1` validation/redaction/`--fields`/`--json`, outcome/exit mapping, TTY `W > 40` guard, and accessible human rendering.
2. `E-02`: Wire `synth` subparsers (`parents=[common]`, distinct `dest`s, lazy dispatch) and cross-noun epilogs (`p_specs`, `p_research`, `p_run`) in `agent_workflows/cli.py`, register all nineteen `CommandDeclaration` rows in `agent_workflows/command_surface.py`, and add `synth_active_run_candidates` in `agent_workflows/completion.py`.
3. `E-03`: Add `tests/test_synth_cli_and_protocol.py`, run full verification across all CLI conformance and completion suites, and commit path-scoped.

```mermaid
flowchart LR
    CLI["cli.py (19 aw synth leaves), command_surface.py, completion.py"] --> Adapter["synth_cli.py (lazy import)"]
    Adapter --> Engine["synth_config, synth_engine, synth_finalize"]
    Engine --> Out{"--agent or --json?"}
    Out -->|"--agent"| Stdout["stdout: 1 redacted aw.agent/v1 result/error"]
    Out -->|"--agent"| Stderr["stderr: human or --progress jsonl items"]
    Out -->|"--json"| JsonOut["stdout: structured JSON"]
    Out -->|Human| Human["Human banner, findings, changes, Next (no color-only signals)"]
```

## Deferred / out of scope (with reason)

- User documentation (`docs/synth.md`), `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, and whole-Set end-to-end validation are owned by sibling child `43fuv-pec81` (Order 13).
  - Carrier: 43fuv-pec81

## Scope check

- Over-scope: none. Only `agent_workflows/synth_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, and `tests/test_synth_cli_and_protocol.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_cli_and_protocol.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_cli_dest_shadowing.py tests/test_cli_lazy_startup.py tests/test_cli_parser_conflict_policy.py tests/test_completion.py` (`V-01` through `V-03`).
- `python3 -m mypy agent_workflows/synth_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py` (`V-03`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

- Implements specification `37jip-mej96` CLI, protocol, and completion requirements (`R-09` CLI export/explicit round-trip, `R-19a` CLI `--config` round-trip, `R-88` CLI output redaction, `R-100` through `R-104`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_cli_and_protocol.py` proving: (a) `--agent` stdout holds exactly one redacted `result` or `error` line passing `agent_schema.validate_agent_record` (including preview `applied: False`, capped run `outcome: partial`, `complete: false`, `exit: 1`, process exit 1, refusal `cannot-run` with `--synthesizers` -> `deferred-feature` and `data.engine_exit` preservation, and empty-state `list`/`status`/`config show`), `--fields` projects keys, `--json` emits valid JSON, and `--progress jsonl` emits valid `item` records on stderr (`37jip-mej96 AC-53`); (b) dual-mode `import`, triple-mode `decide`, optional `<brief>` with `--brief-text`, and TTY `W > 40` prompt (declining creates no run; `--yes`/`--no-interactive`/`--agent` skip it) behave as specified; and (c) `status --explicit` and `status --export-config` -> `--config` reproduce identical frozen request digests including participant budgets, every result carries `next` and `next_actions`, and warm-cache `status`/`list` on a 50-dispatch fixture complete under 300 ms (`37jip-mej96 AC-59`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_cli_and_protocol.py
    collected 8 items
    tests/test_synth_cli_and_protocol.py::test_dynamic_completion_active_synth_runs_only_within_50ms PASSED [ 12%]
    tests/test_synth_cli_and_protocol.py::test_warm_cache_status_and_list_under_300ms_for_50_dispatches PASSED [ 25%]
    tests/test_synth_cli_and_protocol.py::test_dual_mode_import_triple_mode_decide_and_brief_sources PASSED [ 37%]
    tests/test_synth_cli_and_protocol.py::test_status_explicit_and_export_config_reproduce_identical_request_digest PASSED [ 50%]
    tests/test_synth_cli_and_protocol.py::test_config_lifecycle_leaves_and_accessible_human_output PASSED [ 62%]
    tests/test_synth_cli_and_protocol.py::test_agent_protocol_outcomes_fields_json_progress_and_empty_reads PASSED [ 75%]
    tests/test_synth_cli_and_protocol.py::test_tty_high_dispatch_confirmation_guard PASSED [ 87%]
    tests/test_synth_cli_and_protocol.py::test_synth_help_grammar_declarations_and_cross_noun_epilogs PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    8 passed in 2.34s
    ```
    Note: Achieving AC-59 identical frozen request digests across concise `--roster`, `status --explicit`, and `status --export-config` -> `--config` (including participant budgets) required a small surgical bug fix in `agent_workflows/synth_freeze.py::_canonicalize_config_for_digest` and passing `budgets` from `agent_workflows/synth_engine.py::run_start` / `run_import_candidates` into `freeze_run`, justified via `aw commit 12boz-zix68 --scope-reason`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_cli_and_protocol.py`, `tests/test_cli_quality_gates.py`, `tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_agent_surface_conformance.py`, `tests/test_exit_contract_conformance.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_cli_lazy_startup.py`, `tests/test_cli_parser_conflict_policy.py`, and `tests/test_completion.py` proving `aw synth --help` lists all nineteen leaves, command-surface and conformance checks report zero undeclared or unreachable leaves, `aw specs --help`, `aw research --help`, and `aw run --help` each print `Multi-model drafting: aw synth spec|research --help` (`37jip-mej96 AC-107`), and dynamic `<run>` completion returns active synth runs only within the 50 ms budget.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_cli_and_protocol.py tests/test_cli_quality_gates.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_cli_dest_shadowing.py tests/test_cli_lazy_startup.py tests/test_cli_parser_conflict_policy.py tests/test_completion.py
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
       20.01s  tests/test_agent_surface_conformance.py::test_agent_surface_conformance_mutation[synth config init]
    281 passed in 27.60s

    $ python3 -m pytest -o addopts="" -m core -p tests.tools.leaf_probe tests/test_synth_cli_and_protocol.py
    Leaf probe: 19/273 declared leaves driven (7.0%)
    3 passed, 5 deselected in 0.70s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste final summary lines of the targeted pytest run (`tests/test_synth_cli_and_protocol.py` and the CLI conformance/completion suites), `python3 -m mypy agent_workflows/synth_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 12boz-zix68`.
  - Observed evidence:
    ```text
    # Targeted 10-suite pytest:
    281 passed in 27.60s

    # mypy:
    $ python3 -m mypy agent_workflows/synth_cli.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py
    Success: no issues found in 4 source files
    (and across all 6 touched modules including synth_freeze.py and synth_engine.py: Success: no issues found in 6 source files)

    # Bare pytest (core tier, enforcing 30.00s budget):
    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3998 passed, 1 skipped, 7 warnings in 29.52s
    (exit 0)

    # Leak sanitizer:
    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12561,"findings":0,"evidence":["leak-scan"],"next":null}

    # Pre-commit staged index check (before aw commit 12boz-zix68):
    $ git diff --cached --name-only
    (empty; clean index before tooled path-scoped aw commit)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `95wan-xax29` (which brings in transitive prerequisites `58xac-woj13`, `67ras-gic15`, `32wis-suh39`, `28quq-num96`, `38cay-zon70`, `80kev-sec91`, `99bog-fut54`, `32fir-xak20`, `46cap-zar80`, and `18piz-mus56`) reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 12boz-zix68`): `agent_workflows/synth_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_synth_cli_and_protocol.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 12boz-zix68 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 12boz-zix68 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
