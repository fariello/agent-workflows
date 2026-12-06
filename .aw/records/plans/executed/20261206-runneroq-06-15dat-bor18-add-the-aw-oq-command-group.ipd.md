---
id: 15dat-bor18
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/15dat-bor18.jsonl; use `aw show 15dat-bor18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add the aw oq command group

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the `aw oq` command-line interface (CLI) command group (specification `95cah-bic45` R-06, "Standardized structured open questions and runner prompt format") so humans and agents can create, revise, list, show, resolve, defer, and check structured open questions without hand-editing metadata logs. The seven leaves (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) live in a new module `agent_workflows/oq_cli.py`. Each is a thin layer over the library from child `95dor-gud91` (`agent_workflows/open_questions.py`, metadata-log open-question events), the SQLite rows from child `93gim-xeb44` (`agent_workflows/artifact_meta.py::open_question_rows`, SQLite open-questions index), and the box renderer from child `41yev-hew25` (`agent_workflows/question_render.py::render_question_box`, shared question box renderer). Each leaf supports human, `--json`, and `--agent` output, bare `aw oq` routes through the shared family-root handler, and all four mutating leaves follow the repository's `--yes` and `--commit`/`--no-commit` rules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Parser registration

- [x] E-01 Register the `aw oq` group and its seven leaves in `agent_workflows/cli.py`, declare each leaf in `agent_workflows/command_surface.py::COMMAND_INVENTORY`, wire bare `aw oq` through `agent_workflows/cli.py::_show_family_help`, verify `agent_workflows/completion.py::introspect_cli_tree` exposes them, and update the CLI conformance harness (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - `agent_workflows/cli.py::_DESCRIPTIONS` has entries for `oq` and each of the seven leaves (`oq add`, `oq revise`, `oq list`, `oq show`, `oq resolve`, `oq defer`, `oq check`). The `oq` parent parser and all seven leaf subparsers inherit `parents=[common]` (automatically providing `--agent`, `--json`, `--fields`, `--verbose`, `--color`/`--no-color`, `--interactive`/`--no-interactive`, `--bell`/`--no-bell`, and `--title-style` so `tests/test_fields_flag_reach.py` and `tests/test_verbose_flag_reach.py` pass). The `oq` subparsers action uses `dest="oq_command"` (avoiding dest collisions checked by `tests/test_cli_dest_shadowing.py`). Each leaf takes `--dir` (defaulting to the current directory) plus the positionals and flags listed in spec `95cah-bic45` R-06; the four mutating leaves (`add`, `revise`, `resolve`, `defer`) also take `--yes` and the shared `--commit`/`--no-commit` group from `agent_workflows/cli.py::_add_commit_flags`.
    - Bare `aw oq` (when `oq_command` is absent) dispatches to `agent_workflows/cli.py::_show_family_help(..., "oq", "aw oq list", ...)` so human mode prints help with a next action and `aw oq --agent` emits a schema-valid `cannot-run` `aw.agent/v1` error record with exit 2 (passing `tests/test_family_root_agent_conformance.py`).
    - Each of the seven leaves (and NOT the bare `oq` family root, matching `agent_workflows/command_surface.py` `upgrade-test` precedent) has a `command_surface.CommandDeclaration`: `oq add`, `oq revise`, `oq resolve`, and `oq defer` use `command_class="mutation"`, `human_recipe="status"`, `agent_record_kind="result"`, `mutation_gate="confirmation"`, `empty_error_renderer="renderer_boundary"`, `exit_contract=(0, 2)`; `oq list` uses `command_class="read"`, `human_recipe="table"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="shared_empty_result"`, `exit_contract=(0, 2)`; `oq show` uses `command_class="read"`, `human_recipe="detail"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="shared_empty_result"`, `exit_contract=(0, 2)`; `oq check` uses `command_class="check"`, `human_recipe="check"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="renderer_boundary"`, `exit_contract=(0, 1, 2)`. Each declaration lists its leaf flags plus `"--dir"`, `"--json"`, `"--agent"` in `legacy_flags`.
    - Dispatch calls functions in `agent_workflows/oq_cli.py`; `agent_workflows/cli.py` holds only parser setup, bare-family routing, and one-line handlers. `agent_workflows/completion.py::introspect_cli_tree` auto-discovers `oq` and its seven leaves from `cli._build_parser()` (edit `completion.py` only if needed; otherwise acknowledge at finalize with `--scope-ack`).
    - Conformance harness updates: `tests/test_usage_refusal_agent_record.py` increments the `REQUIRED_LEAVES` assertion by `+5` for the five required-argument leaves (`oq add`, `oq revise`, `oq show`, `oq resolve`, `oq defer`, re-derived from the live count at execution time; `86` at review time) with a comment naming this plan; `tests/conformance_matrix.py` registers `oq add`, `oq revise`, `oq resolve`, and `oq defer` in `MUTATION_EXEMPTION_REGISTRY` (`reason_kind="arg_fixture_needed"`) and adds `"oq show": ["non-existent"]` in `RUNNABLE_ARGV` (while `oq list` and `oq check` run live in `test_agent_surface_conformance` with zero extra args); and `tests/test_command_surface_declarations.py` passes with zero undeclared or unreachable leaves.
  - Execution state: performed

### Task group 2: Leaf behavior

- [x] E-02 Implement `oq add` and `oq revise` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-01
  - Expected outcome:
    - The module starts with `from __future__ import annotations` (Python 3.9+ compatibility) and builds project context through `agent_workflows/meta_cli.py::meta_context(repo_root)` (honoring `--dir` and all records backends). Outside an `agent-workflows` project, every leaf exits 2 (`cannot-run` `aw.agent/v1` record in `--agent`/`--json` mode) with no traceback and no absolute paths in stdout.
    - `aw oq add <artifact-id> --from-json <file|-> [--qid OQ-NN] [--yes] [--commit|--no-commit]` reads the JavaScript Object Notation (JSON) payload from `<file>` or `sys.stdin` (`-`), failing closed with exit 2 (no traceback) on missing/unreadable files, non-UTF-8 bytes, invalid JSON, or non-mapping JSON. It resolves `<artifact-id>` through `agent_workflows/artifact_meta.py` (exiting 2 if not found), fills `qid` from `--qid` or `agent_workflows/open_questions.py::next_qid(repo, artifact_id, project_context=ctx)` when absent, fills `artifact_id` and `set_id` from the artifact's metadata when absent (without fabricating a missing `schema`), validates through `agent_workflows/question_schema.py::validate_question_v2(payload, scope="artifact")` BEFORE any confirmation prompt, and calls `agent_workflows/open_questions.py::add_question(repo, artifact_id, clean_payload, actor=actor, project_context=ctx)`. Any refusal (validation, duplicate question identifier (QID), terminal artifact, unsafe text, leak/path rejection) exits 2 with every violation listed and writes nothing.
    - `aw oq revise <artifact-id> <qid> --from-json <file|-> [--blocking-change-reason <text>] [--yes] [--commit|--no-commit]` loads and validates the revised payload through `validate_question_v2(payload, scope="artifact")` before confirmation and calls `agent_workflows/open_questions.py::revise_question(repo, artifact_id, qid, clean_payload, actor=actor, blocking_change_reason=args.blocking_change_reason, project_context=ctx)` (which resolves `previous_seq` from the active event internally per child `95dor-gud91` E-05); a missing/non-open `qid`, terminal artifact, or `blocking` downgrade without `--blocking-change-reason` exits 2 and writes nothing.
    - Confirmation and commit contract: without `--yes`, an interactive terminal (TTY) renders the candidate question box (`question_render.render_question_box`) and prompts for confirmation, while `--agent`, `--json`, `--no-interactive`, or a non-TTY stream exits 2 (with a `next` hint naming `--yes` in machine modes) and writes nothing. With `--yes` in `--agent`/`--json` mode, the log is updated without committing unless `--commit` is passed (`no_commit=not args.commit`, `interactive=False`, `assume_yes=bool(args.commit)`). When committing, `agent_workflows/git_commit_helper.py::offer_commit` receives only the single repo-relative metadata log path (never the `.md` body or unrelated files). All emitted paths in `--agent`/`--json` records pass through `agent_workflows/agent_schema.py::normalize_repo_path`.
  - Execution state: performed
- [x] E-03 Implement `oq resolve` and `oq defer` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner] [--yes] [--commit|--no-commit]` defaults `--by` to `"user"` and `--source` to `"cli"`, calls `agent_workflows/open_questions.py::resolve_question(repo, artifact_id, qid, answer=args.answer, reason=args.reason or "", resolved_by=args.by, resolution_source=args.source, actor=actor, project_context=ctx)`, records `"No reason was given."` when `--by user` has no `--reason`, and exits 2 (writing nothing) when `--by evidence` has an omitted, blank, or `"No reason was given."` reason, when `--answer` is empty or contains disallowed control characters, when `<artifact-id>` or `<qid>` is missing/already resolved, or when the artifact is terminal.
    - `aw oq defer <artifact-id> <qid> --trigger <text> [--carrier <id>...] [--carrier-evidence <path>] [--carrier-declined <reason>] [--yes] [--commit|--no-commit]` accepts repeatable `--carrier` (`action="append"`), calls `agent_workflows/open_questions.py::defer_question(repo, artifact_id, qid, trigger=args.trigger, carrier=args.carrier, carrier_evidence=args.carrier_evidence, carrier_declined=args.carrier_declined, actor=actor, project_context=ctx)`, and exits 2 (writing nothing) when the question is `blocking: true`, already resolved/deferred, `--trigger` is empty, carrier validation fails, or the artifact is terminal.
    - Both leaves follow the exact `--yes` (interactive prompt vs non-interactive/machine exit 2 with `next` hint naming `--yes`), `--commit`/`--no-commit` (`offer_commit` on the log path only), and `aw.agent/v1` path-sanitization rules of E-02.
  - Execution state: performed
- [x] E-04 Implement `oq list`, `oq show`, and `oq check` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]` queries `agent_workflows/artifact_meta.py::open_question_rows(status=args.status, blocking=True if args.blocking else None, set_id=args.set_id, artifact_id=args.artifact_id, fmt=args.format, project_context=ctx)` (no Markdown scan). Defaults: `--status open`, `--format all`. Human mode prints a table with columns `ID`, `QID`, `Status`, `Blocking`, `Format`, `Summary` (sanitizing `Summary` with `agent_workflows/term.py::strip_ansi` and `agent_workflows/attention_contract.py::neutralize_control_characters`). `--agent` emits one schema-valid `kind="item"` `aw.agent/v1` record per row (carrying the `open_questions` columns with repo-relative `source_path`) followed by a terminal `kind="result"` record (`outcome="clean"`, `exit=0`); `--json` emits the structured JSON list/envelope.
    - `aw oq show <artifact-id> [<qid>] [--all]` resolves `<artifact-id>` (exiting 2 with `cannot-run` if unknown) and queries its questions (`status="open"` unless `--all` or an explicit `<qid>` is given; exiting 2 if an explicit `<qid>` does not exist on `<artifact-id>`). For each `v2` question, it loads the payload with `agent_workflows/open_questions.py::load_question(repo, artifact_id, qid, project_context=ctx)` and renders it in human mode via `agent_workflows/question_render.py::render_question_box(payload, position=idx, total=total, stream=sys.stdout)` (numbering `Question <k> of <n>`); for a `legacy` row, it prints its `qid`, `status`, `blocking`, `owner`, `summary`, and `source_path` as plain text (without failing when `load_question` returns `None`). `--json` emits the full v2 payloads (and legacy row dicts); `--agent` emits schema-valid `aw.agent/v1` record(s) with zero American National Standards Institute (ANSI) escapes and zero absolute paths.
    - `aw oq check [<artifact-id>]` resolves `<artifact-id>` when supplied (exiting 2 if unknown) and inspects all matching records using `agent_workflows/artifact_meta.py::query(include_invalid=True, ...)` so logs marked `valid = 0` after a hand-appended invalid `oq_*` event are NEVER silently skipped. For any invalid record (`valid == 0` / non-empty `defect`), it records a violation naming the artifact ID and defect (extracting `qid` and failing field); for every valid record carrying `v2` open questions, it loads each active payload and resolution via `agent_workflows/open_questions.py::load_question_record` and re-validates through `agent_workflows/question_schema.py::validate_question_v2(payload, scope="artifact")` and `validate_resolution_v2(resolution)`. When any violation is found, it exits 1 listing each `(artifact_id, qid, field/violation)` (in `--agent` mode: terminal `kind="result"`, `outcome="findings"`, `exit=1`, with diagnostics); when clean, it exits 0 (`outcome="clean"`, `exit=0`).
  - Execution state: performed
- [x] E-05 Add behavioral tests in `tests/test_oq_cli.py` covering bare `aw oq` and all seven leaves in human, `--json`, and `--agent` modes (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - Tests run the real CLI (`cli.main` or a subprocess) against a temporary repository containing a plan, a specification, a backlog item, and a research record, plus a non-project directory, and assert exit codes, stdout/stderr, and the resulting metadata log events (no production source inspection per `GUIDING_PRINCIPLES.md` P16).
    - Every `--agent` record (including bare `aw oq --agent`, `oq list`, `oq show`, `oq check` clean and findings, and all four mutating leaves both refused and applied) passes `agent_workflows/agent_schema.py::validate_agent_record(rec) == []`, matches exit code parity, and leaks no absolute paths.
    - Coverage includes: `add` on all four record types; invalid JSON / missing file / invalid v2 payload exiting 2 with zero log edits; `revise` linking `previous_seq` and refusing a `blocking` downgrade without `--blocking-change-reason`; `resolve` default `"No reason was given."` for `--by user` vs `--by evidence` refusal; `defer` blocking refusal vs non-blocking deferral with repeatable `--carrier`; missing `--yes` refused (exit 2, `next` naming `--yes`) in both `--agent`/`--json` and non-TTY human modes; `--yes` without `--commit` leaving the log modified and uncommitted (`git status`); `--commit` creating one commit containing only the log path; `oq list` filters and zero `.md` opens; `oq show` box rendering for `v2`, plain text for `legacy`, and unknown-artifact/unknown-`qid` exit 2; and `oq check` exiting 1 naming artifact, `qid`, and field on a log with a hand-appended invalid payload, and exiting 0 on a clean repository.
  - Execution state: performed

## Project conventions discovered (Step 0)

- A new leaf touches `agent_workflows/cli.py::_DESCRIPTIONS`, a `agent_workflows/command_surface.py::CommandDeclaration` (leaves only; bare family roots are excluded from `COMMAND_INVENTORY`), `tests/conformance_matrix.py` (`MUTATION_EXEMPTION_REGISTRY` for required-arg mutations and `RUNNABLE_ARGV` for required-arg reads), and the `REQUIRED_LEAVES` count in `tests/test_usage_refusal_agent_record.py`, which is `86` today (`assert len(REQUIRED_LEAVES) == 86`, with one comment line per change).
- A new family root (`oq`) is automatically discovered by `tests/test_family_root_agent_conformance.py` and must route bare invocation through `agent_workflows/cli.py::_show_family_help`.
- All `aw`-handled subparsers inherit `parents=[common]` (which provides `--agent`, `--json`, `--fields`, `--verbose`, `--color`/`--no-color`, `--interactive`/`--no-interactive`), passing `tests/test_fields_flag_reach.py` and `tests/test_verbose_flag_reach.py`; subparser actions use unique `dest` names (`dest="oq_command"`) to pass `tests/test_cli_dest_shadowing.py`.
- `agent_workflows/cli.py::_add_commit_flags(parser)` registers the shared `--commit`/`--no-commit` group. Non-interactive runs without `--commit` do not commit.
- `agent_workflows/git_commit_helper.py::offer_commit(repo_root, paths, *, message, assume_yes, no_commit, interactive, ...)` is the path-scoped commit helper.
- `agent_workflows/artifact_meta.py::query` defaults `include_invalid=False`; a log with a hand-appended invalid `oq_*` event is marked `valid = 0, defect = ...` during freshness sync, so validation tools must pass `include_invalid=True`.
- `agent_workflows/command_surface.py::CommandDeclaration` fields include `command_class`, `human_recipe`, `agent_record_kind`, `mutation_gate` (`none`, `dry_run_default`, `confirmation`, `auth_floor`, `policy`), `empty_error_renderer`, `legacy_flags`, and `exit_contract`.
- Existing CLI modules split out of `agent_workflows/cli.py` include `agent_workflows/meta_cli.py`, `agent_workflows/lanes_cli.py`, and `agent_workflows/run_cli.py`.
- Cite code by SYMBOL (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `agent_workflows/cli.py` is very large, and recent command groups put logic in their own module. | All leaf logic goes in `agent_workflows/oq_cli.py`. |
| F-2 | Whole-CLI conformance tests automatically sweep every new family root (`test_family_root_agent_conformance.py`), leaf declaration (`test_command_surface_declarations.py`), agent surface (`test_agent_surface_conformance.py`), required-arg leaf (`test_usage_refusal_agent_record.py`, currently `86`), and shared flag reach (`test_fields_flag_reach.py`, `test_verbose_flag_reach.py`, `test_cli_dest_shadowing.py`). | E-01 wires `parents=[common]`, `dest="oq_command"`, `_show_family_help`, the 7 `CommandDeclaration`s, `MUTATION_EXEMPTION_REGISTRY`/`RUNNABLE_ARGV`, and `REQUIRED_LEAVES` (+5) together. |
| F-3 | Spec `95cah-bic45` R-06 requires `--yes` without auto-commit in machine modes, and non-TTY human runs must also never hang or mutate silently. | Writing and committing are separate decisions in E-02 and E-03, and non-interactive runs without `--yes` exit 2. |
| F-4 | `artifact_meta.query` excludes `valid = 0` logs by default, and a hand-appended invalid `oq_*` event flips `valid = 0` during freshness sync; also `open_questions.revise_question` (child `95dor-gud91` E-05) computes `previous_seq` internally. | `aw oq check` queries `include_invalid=True` so invalid logs never pass silently, and `aw oq revise` calls `open_questions.revise_question` matching its exact signature. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    CLI["cli.py: aw oq parser (parents=common, dest=oq_command)"] -->|bare aw oq| HELP["cli._show_family_help"]
    CLI -->|7 leaves| OQ["oq_cli.py"]
    OQ -->|add, revise, resolve, defer| LIB["open_questions.py (child 95dor-gud91)"]
    LIB --> AM["artifact_meta.append -> meta/<id>.jsonl"]
    OQ -->|list| ROWS["artifact_meta.open_question_rows (child 93gim-xeb44)"]
    OQ -->|show| LOAD["open_questions.load_question"]
    LOAD --> BOX["question_render.render_question_box (child 41yev-hew25)"]
    OQ -->|check| QINV["artifact_meta.query(include_invalid=True) + load_question_record"]
    QINV --> QS["question_schema validators (child 26mew-ziv99)"]
    OQ -->|--commit| GC["git_commit_helper.offer_commit (log path only)"]
```

1. Register the `aw oq` parser (`parents=[common]`, `dest="oq_command"`, `_show_family_help`), the seven `CommandDeclaration`s, and the conformance harness entries (E-01).
2. Implement `add` and `revise` with fail-closed JSON/validation, `--yes`, and log-scoped `--commit` (E-02).
3. Implement `resolve` and `defer` with exact `open_questions` signatures and `--yes`/`--commit` rules (E-03).
4. Implement `list`, `show`, and `check` (including `include_invalid=True` corrupt-log detection and `aw.agent/v1` terminal envelopes) (E-04).
5. Add the CLI behavioral tests across human, `--json`, and `--agent` modes (E-05).

## Deferred / out of scope (with reason)

- Gate integration (`aw ipd lint`, approval, carrier, and escalation checks) is owned by child `20zur-yer96` (unified gate adapter).
  - Carrier: 20zur-yer96
- User documentation for `aw oq` is owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).
  - Carrier: 84tic-jej38

## Scope check

- Over-scope: none.
- Under-scope: none. Bare `aw oq`, all seven leaves, their flags, output modes, confirmation/commit rules, corrupt-log checking, and whole-CLI conformance gates from spec `95cah-bic45` R-06 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_family_root_agent_conformance.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py`
- `python3 -m pytest -o addopts="" -q tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_conformance_matrix_structure.py`
- `python3 -m mypy agent_workflows/oq_cli.py agent_workflows/cli.py agent_workflows/command_surface.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-06 as written. User documentation for `aw oq` is owned by child `84tic-jej38` (askme alignment, documentation, and whole-Set validation).

## Open questions

### OQ-01: What does `aw oq list` show by default?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Open questions of both formats (`--status open --format all`). Spec `95cah-bic45` R-06 lists the filters but no defaults; the common need is "what is still open", and legacy questions must stay visible until migrated. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-04 (legacy rows are indexed so they stay visible) and R-06 (the filter list).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (`aw oq` registration and whole-CLI conformance). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py` output with its `N passed` line, and paste `aw oq --help` output listing the seven leaves.
  - Observed evidence:
    - Command `python3 -m pytest -o addopts="" -q tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py`:
      `308 passed, 1 skipped in 33.64s` (0 unlisted slow tests; exit 0).
    - Command `python3 -m agent_workflows.cli oq --help` (exit 0) lists all seven leaves:
      `{add,revise,list,show,resolve,defer,check}` (`add`, `check`, `defer`, `list`, `resolve`, `revise`, `show`) with shared `--agent`, `--json`, `--fields`, `--verbose`, `--color`/`--no-color`, `--interactive`/`--no-interactive`, `--bell`/`--no-bell`, and `--title-style` options.
    - `agent_workflows/completion.py` and `tests/test_command_surface_declarations.py` needed no edits (`completion.introspect_cli_tree` auto-discovers `oq` and all seven leaves, and `test_command_surface_declarations.py` passes with 0 undeclared/unreachable leaves; both remain for `--scope-ack` at finalize).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (`add`, `revise`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that: `aw oq add` appends one `oq_open` to each of a plan, spec, backlog item, and research record; an invalid JSON file, missing file, or invalid v2 payload exits 2 listing every violation and leaves the log unchanged; `--agent`, `--json`, and non-TTY human calls without `--yes` exit 2 (with a `next` hint naming `--yes` in machine modes) and write nothing; `--yes` without `--commit` leaves the log modified and uncommitted; `--commit` creates one commit whose only path is the log; and `aw oq revise` links `previous_seq` automatically and downgrading `blocking` without `--blocking-change-reason` exits 2.
  - Observed evidence:
    - Command `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py`: `17 passed in 2.83s` (exit 0).
    - Verbose run `python3 -m pytest -o addopts="" -v tests/test_oq_cli.py` (`17 passed in 1.99s`) confirmed passing tests: `test_oq_add_all_four_record_types_and_stdin`, `test_oq_add_refusals_leave_log_unchanged`, `test_oq_add_confirmation_and_log_only_commit`, and `test_oq_revise_links_previous_seq_and_guards_blocking_downgrade`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (`resolve`, `defer`, `"No reason was given."`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that: `aw oq resolve --by user` without `--reason` records `reason: "No reason was given."`; `--by evidence` with no reason or `"No reason was given."` exits 2; `aw oq defer` on a blocking question exits 2; `aw oq defer --trigger ...` on a non-blocking question records `defer_trigger` and repeatable `--carrier` / `--carrier-evidence` / `--carrier-declined` fields; and both leaves enforce `--yes` and log-scoped `--commit`.
  - Observed evidence:
    - Command `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py`: `17 passed in 2.83s` (exit 0).
    - Verbose run `python3 -m pytest -o addopts="" -v tests/test_oq_cli.py` (`17 passed in 1.99s`) confirmed passing tests: `test_oq_resolve_user_default_vs_evidence_and_commit` and `test_oq_defer_blocking_refusal_and_nonblocking_with_carriers`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (`list`, `show`, `check`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that: `aw oq list` returns the expected rows for each filter, emits valid `item` + terminal `result` `aw.agent/v1` records under `--agent`, and reads no `.md` file (assert with a patched `open` that no record body is opened); `aw oq show` prints the box header `Question 1 of` and `QID:` for a `v2` question, prints plain text for a `legacy` row, and exits 2 on an unknown `<artifact-id>` or `<qid>`; and `aw oq check` exits 1 naming the artifact, `qid`, and field for a log carrying a hand-appended invalid payload (caught via `include_invalid=True`), exits 2 on an unknown `<artifact-id>`, and exits 0 on a clean repository.
  - Observed evidence:
    - Command `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py`: `17 passed in 2.83s` (exit 0).
    - Verbose run `python3 -m pytest -o addopts="" -v tests/test_oq_cli.py` (`17 passed in 1.99s`) confirmed passing tests: `test_oq_list_filters_agent_items_and_zero_markdown_opens`, `test_oq_show_v2_box_legacy_plain_and_unknown_refusals`, and `test_oq_check_clean_and_hand_appended_corrupt_log`.
    - Live repo smoke check: `python3 -m agent_workflows.cli oq check --agent` exited 0 (`{"schema":"aw.agent/v1","kind":"result","cmd":"oq check","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":3791,"checked_questions":0,"findings":0,"next":null}`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (whole child). Paste the actual output of both Required tests pytest commands with their `N passed` lines, naming the passing tests per leaf group (bare `aw oq`, E-02 `add`/`revise`, E-03 `resolve`/`defer`, E-04 `list`/`show`/`check`), the `aw.agent/v1` schema (`validate_agent_record == []`) and path-sanitization checks for every leaf, and the non-project exit-2 check. Paste `python3 -m mypy agent_workflows/oq_cli.py agent_workflows/cli.py agent_workflows/command_surface.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
    - Required batch 1 (`python3 -m pytest -o addopts="" -q tests/test_oq_cli.py tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_cli_dest_shadowing.py tests/test_fields_flag_reach.py tests/test_verbose_flag_reach.py`): `325 passed, 1 skipped in 30.31s` (exit 0).
    - Required batch 2 (`python3 -m pytest -o addopts="" -q tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_conformance_matrix_structure.py`): `155 passed in 21.04s` (exit 0).
    - Passing tests in `tests/test_oq_cli.py` (17 passed; every `--agent` call verified with `agent_schema.validate_agent_record(rec) == []`, exit parity, zero ANSI escapes, and zero absolute paths): bare `aw oq` (`test_bare_oq_human_and_agent_and_completion`), E-02 (`test_oq_add_all_four_record_types_and_stdin`, `test_oq_add_refusals_leave_log_unchanged`, `test_oq_add_confirmation_and_log_only_commit`, `test_oq_revise_links_previous_seq_and_guards_blocking_downgrade`), E-03 (`test_oq_resolve_user_default_vs_evidence_and_commit`, `test_oq_defer_blocking_refusal_and_nonblocking_with_carriers`), E-04 (`test_oq_list_filters_agent_items_and_zero_markdown_opens`, `test_oq_show_v2_box_legacy_plain_and_unknown_refusals`, `test_oq_check_clean_and_hand_appended_corrupt_log`), and non-project exit-2 across all 7 leaves (`test_non_project_dir_exits_2_without_traceback_or_path_leak[oq add|revise|list|show|resolve|defer|check]`).
    - Type check (`python3 -m mypy agent_workflows/oq_cli.py agent_workflows/cli.py agent_workflows/command_surface.py`): `Success: no issues found in 3 source files` (exit 0).
    - Full core-tier suite (`python3 -m agent_workflows.cli suite`): `3862 passed, 1 skipped, 11 warnings in 85.38s (0:01:25)` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `95dor-gud91` (metadata-log `oq_*` events and `open_questions.py`), `93gim-xeb44` (SQLite `open_questions` table), and `41yev-hew25` (shared question box renderer) reach `executed` (`item_dependencies: executed:41yev-hew25, executed:93gim-xeb44, executed:95dor-gud91`). Scope fence (declared in `.aw/records/meta/15dat-bor18.jsonl`): `agent_workflows/oq_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_oq_cli.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_command_surface_declarations.py`, `tests/conformance_matrix.py`; justify any edit outside these paths with `--scope-reason` (and any declared-but-unmodified path, such as `agent_workflows/completion.py` if auto-discovery suffices, with `--scope-ack`) at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 15dat-bor18 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 15dat-bor18 --actor <agent/model> --message <summary> --apply` after every validation item passes.
