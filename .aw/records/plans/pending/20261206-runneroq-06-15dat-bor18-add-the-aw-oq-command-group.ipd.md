---
id: 15dat-bor18
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/15dat-bor18.jsonl; use `aw show 15dat-bor18`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add the aw oq command group

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add the `aw oq` command group (spec `95cah-bic45` R-06) so humans and agents can create, revise, list, show, resolve, defer, and check structured open questions without hand-editing metadata logs. The seven leaves (`add`, `revise`, `list`, `show`, `resolve`, `defer`, `check`) live in a new module `agent_workflows/oq_cli.py`. Each is a thin layer over the library from child `95dor-gud91` (`open_questions.py`), the SQLite rows from child `93gim-xeb44` (`artifact_meta.open_question_rows`), and the box renderer from child `41yev-hew25` (`question_render.render_question_box`). Each leaf supports human, `--json`, and `--agent` output, and every mutating leaf follows the repository's `--yes` and `--commit`/`--no-commit` rules.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Parser registration

- [ ] E-01 Register the `aw oq` group and its seven leaves in `agent_workflows/cli.py`, declare each leaf in `command_surface.COMMAND_INVENTORY`, and make sure `completion.introspect_cli_tree` exposes them (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - `cli._DESCRIPTIONS` has entries for `oq` and each of the seven leaves. Each leaf takes the positionals and flags listed in spec `95cah-bic45` R-06, plus the shared `--agent`, `--json`, and `--dir` flags; the five mutating leaves also take `--yes` and the shared `--commit`/`--no-commit` group from `cli._add_commit_flags`.
    - Each leaf has a `command_surface.CommandDeclaration`: `add`, `revise`, `resolve`, and `defer` use `command_class="mutation"`, `mutation_gate="confirmation"`, `exit_contract=(0, 2)`; `list` and `show` use `command_class="read"` with `exit_contract=(0, 2)`; `check` uses `command_class="check"` with `exit_contract=(0, 1, 2)`.
    - Dispatch calls functions in `agent_workflows/oq_cli.py`; `cli.py` holds only parser setup and one-line handlers.
    - `tests/test_usage_refusal_agent_record.py` (the `REQUIRED_LEAVES` count, with a comment naming this plan), `tests/conformance_matrix.py` (rows or `Exemption`s for leaves needing fixtures), and `tests/test_command_surface_declarations.py` are updated so the parser-reach and declaration tests pass.
  - Execution state: pending

### Task group 2: Leaf behavior

- [ ] E-02 Implement `oq add` and `oq revise` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-01
  - Expected outcome:
    - `aw oq add <artifact-id> --from-json <file|->` reads the payload, fills `qid` from `--qid` or `open_questions.next_qid`, fills `artifact_id` and `set_id` from the artifact's metadata when absent, validates through `question_schema.validate_question_v2(scope="artifact")`, and calls `open_questions.add_question`. A refusal (validation, duplicate `qid`, terminal artifact, unsafe text) exits 2 with every violation listed and writes nothing.
    - `aw oq revise <artifact-id> <qid> --from-json <file|-> [--blocking-change-reason <text>]` calls `open_questions.revise_question` with `previous_seq` taken from the current active event; a `blocking` downgrade without the flag exits 2.
    - Without `--yes`, an interactive terminal shows the rendered box and asks for confirmation; `--agent`/`--json` without `--yes` exits 2 with a `next` hint naming `--yes`. With `--yes` in `--agent`/`--json` mode the change is written but not committed unless `--commit` is passed. `--commit` commits only the log path through `git_commit_helper.offer_commit`.
  - Execution state: pending
- [ ] E-03 Implement `oq resolve` and `oq defer` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - `aw oq resolve <artifact-id> <qid> --answer <text> [--reason <text>] [--by user|evidence] [--source cli|askme|runner]` defaults `--by` to `user` and `--source` to `cli`, records `"No reason was given."` when `--by user` has no `--reason`, and exits 2 when `--by evidence` has an empty `--reason`.
    - `aw oq defer <artifact-id> <qid> --trigger <text> [--carrier <id>...] [--carrier-evidence <path>] [--carrier-declined <reason>]` exits 2 when the question is blocking or `--trigger` is empty.
    - Both follow the same `--yes` and `--commit` rules as E-02.
  - Execution state: pending
- [ ] E-04 Implement `oq list`, `oq show`, and `oq check` in `agent_workflows/oq_cli.py` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - `aw oq list [--set <set-id>] [--id <artifact-id>] [--status open|resolved|deferred|all] [--blocking] [--format v2|legacy|all]` reads only `artifact_meta.open_question_rows` (no Markdown scan) and prints a table with columns `ID`, `QID`, `Status`, `Blocking`, `Format`, `Summary`; `--json`/`--agent` emit one item per row with the `open_questions` columns. Defaults: `--status open`, `--format all`.
    - `aw oq show <artifact-id> [<qid>] [--all]` loads each `v2` payload with `open_questions.load_question` and renders it with `question_render.render_question_box`, numbering `Question <k> of <n>`; a `legacy` row prints its Markdown heading and fields as plain text. Without `<qid>` it shows open questions; `--all` includes resolved and deferred ones. `--json` emits the full v2 payloads.
    - `aw oq check [<artifact-id>]` replays every log (or one) and re-validates each active `v2` payload and resolution through `question_schema`; it exits 1 and lists each violation (artifact, `qid`, field) when any is found, and exits 0 otherwise.
  - Execution state: pending
- [ ] E-05 Add behavioral tests in `tests/test_oq_cli.py` covering all seven leaves in human, `--json`, and `--agent` modes (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - Tests run the real CLI (`cli.main` or a subprocess) against a temporary repository with a plan, a spec, a backlog item, and a research record, and assert exit codes, stdout, and the resulting metadata log events.
    - Every `--agent` record validates against the `aw.agent/v1` schema used by the existing conformance tests. Mutations without `--yes` in `--agent` mode exit 2 and write nothing. `--yes` without `--commit` writes and does not commit (assert `git status` shows the log as modified). `--commit` creates one commit containing only the log path.
  - Execution state: pending

## Project conventions discovered (Step 0)

- A new leaf touches `cli._DESCRIPTIONS`, a `command_surface.CommandDeclaration`, `tests/conformance_matrix.py` (a row or an `Exemption` such as the one commit `a43438a59` added for `describe`), and the `REQUIRED_LEAVES` count in `tests/test_usage_refusal_agent_record.py`, which is 78 today with one comment line per change.
- `cli._add_commit_flags(parser)` registers the shared `--commit`/`--no-commit` group. Non-interactive runs without `--commit` do not commit.
- `git_commit_helper.offer_commit(repo_root, paths, *, message, assume_yes, no_commit, interactive, ...)` is the path-scoped commit helper.
- `command_surface.CommandDeclaration` fields include `command_class`, `human_recipe`, `agent_record_kind`, `mutation_gate` (`none`, `dry_run_default`, `confirmation`, `auth_floor`, `policy`), `legacy_flags`, and `exit_contract`.
- Existing CLI modules split out of `cli.py` include `meta_cli.py`, `lanes_cli.py`, and `run_cli.py`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `cli.py` is very large, and recent command groups put logic in their own module. | All leaf logic goes in `oq_cli.py`. |
| F-2 | Conformance tests require every parser leaf to be declared and covered or exempted. | E-01 updates the inventory and the test harness in the same step as the parser. |
| F-3 | Spec `95cah-bic45` R-06 requires `--yes` without auto-commit in machine modes. | Writing and committing are separate decisions in E-02 and E-03. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    CLI["cli.py: aw oq parser + dispatch"] --> OQ["oq_cli.py"]
    OQ -->|add, revise, resolve, defer| LIB["open_questions.py (child 95dor-gud91)"]
    LIB --> AM["artifact_meta.append -> meta/<id>.jsonl"]
    OQ -->|list| ROWS["artifact_meta.open_question_rows (child 93gim-xeb44)"]
    OQ -->|show| LOAD["open_questions.load_question"]
    LOAD --> BOX["question_render.render_question_box (child 41yev-hew25)"]
    OQ -->|check| QS["question_schema validators (child 26mew-ziv99)"]
    OQ -->|--commit| GC["git_commit_helper.offer_commit (log path only)"]
```

1. Register the parser, declarations, and test harness rows (E-01).
2. Implement `add` and `revise` (E-02).
3. Implement `resolve` and `defer` (E-03).
4. Implement `list`, `show`, and `check` (E-04).
5. Add the CLI tests (E-05).

## Deferred / out of scope (with reason)

- Gate integration (`aw ipd lint`, approval, carrier, and escalation checks) is owned by child `20zur-yer96`.
  - Carrier: 20zur-yer96
- User documentation for `aw oq` is owned by child `84tic-jej38`.
  - Carrier: 84tic-jej38

## Scope check

- Over-scope: none.
- Under-scope: none. All seven leaves, their flags, output modes, and confirmation rules from spec `95cah-bic45` R-06 are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py`
- `python3 -m pytest -o addopts="" -q tests/test_agent_surface_conformance.py tests/test_exit_contract_conformance.py tests/test_conformance_matrix_structure.py`
- `python3 -m mypy agent_workflows/oq_cli.py agent_workflows/cli.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-06 as written. Documentation is owned by child `84tic-jej38`.

## Open questions

### OQ-01: What does `aw oq list` show by default?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Open questions of both formats (`--status open --format all`). Spec `95cah-bic45` R-06 lists the filters but no defaults; the common need is "what is still open", and legacy questions must stay visible until migrated. RESOLVED 2026-12-06 by evidence: spec `95cah-bic45` R-04 (legacy rows are indexed so they stay visible) and R-06 (the filter list).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (`aw oq` registration). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_usage_refusal_agent_record.py tests/test_command_surface_declarations.py tests/test_completion.py tests/test_conformance_matrix_structure.py` output with its `N passed` line, and paste `aw oq --help` output listing the seven leaves.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (`add`, `revise`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that `aw oq add` appends one `oq_open` to each of a plan, spec, backlog item, and research record; that an invalid payload exits 2 listing every violation and leaves the log unchanged; that `--agent` without `--yes` exits 2 with a `next` hint naming `--yes`; that `--yes` without `--commit` leaves the log modified and uncommitted; that `--commit` creates one commit whose only path is the log; and that `aw oq revise` downgrading `blocking` without `--blocking-change-reason` exits 2.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (`resolve`, `defer`, `"No reason was given."`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that `aw oq resolve --by user` without `--reason` records `reason: "No reason was given."`; that `--by evidence` with no reason exits 2; that `aw oq defer` on a blocking question exits 2; and that `aw oq defer --trigger ...` on a non-blocking question records `defer_trigger` and the carrier fields.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (`list`, `show`, `check`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_oq_cli.py` output showing passing tests that `aw oq list` returns the expected rows for each filter and reads no `.md` file (assert with a patched `open` that no record body is opened); that `aw oq show` prints the box header `Question 1 of` and `QID:` for a `v2` question and plain text for a `legacy` one; and that `aw oq check` exits 1 naming the artifact, `qid`, and field for a log carrying a hand-appended invalid payload, and exits 0 on a clean repository.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (whole child). Paste the actual output of both Required tests pytest commands with their `N passed` lines, naming the passing tests per leaf group (E-02 `add`/`revise`, E-03 `resolve`/`defer`, E-04 `list`/`show`/`check`) and the `aw.agent/v1` schema checks for every leaf. Paste `python3 -m mypy agent_workflows/oq_cli.py agent_workflows/cli.py` exiting 0 and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `95dor-gud91`, `93gim-xeb44`, and `41yev-hew25` reach `executed` (`item_dependencies: executed:95dor-gud91, executed:93gim-xeb44, executed:41yev-hew25`). Scope fence (declared in `.aw/records/meta/15dat-bor18.jsonl`): `agent_workflows/oq_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_oq_cli.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_command_surface_declarations.py`, `tests/conformance_matrix.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 15dat-bor18 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 15dat-bor18 --actor <agent/model> --message <summary> --apply` after every validation item passes.
