---
id: 12boz-zix68
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/12boz-zix68.jsonl; use `aw show 12boz-zix68`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire aw synth CLI subcommands, aw.agent/v1 machine protocol, command declarations, epilogs, and completion

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_cli.py` and integrate the complete `aw synth` command family into `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `agent_workflows/completion.py`, ensuring every leaf adheres to the `aw.agent/v1` machine protocol (exits `0`, `1`, `2` only; single `result` record on stdout; human or JSONL progress on stderr), declares a `CommandDeclaration`, adds cross-noun help epilogs, and supports fast dynamic `<run>` completion.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: `aw synth` CLI adapter and `aw.agent/v1` machine protocol

- [ ] E-01 Create `agent_workflows/synth_cli.py` implementing handlers for every `aw synth` leaf, human rendering, TTY confirmation guard, and `aw.agent/v1` output formatting (`37jip-mej96 R-100`, `37jip-mej96 R-101`, `37jip-mej96 R-102`, `37jip-mej96 R-103`).
  1. Implement dispatchers for every leaf of the canonical grammar: `spec`, `research`, `import` (candidates and `<run> --returns`), `status` (`--plan`, `--explicit`, `--export-config`), `list`, `findings`, `resume`, `accept`, `reject`, `decide` (`--choose`, `--recover-result`, `--abandon-attempt`), `cancel`, `finalize`, `config` (`show`, `init`, `set`, `unset`, `roster set`, `roster rm`), and `prune`.
  2. Enforce exit codes `0`, `1`, `2` only (`R-100`), carrying finer run states in `state`, and mapping outcomes per `R-102` (`preview` -> 0; clean `ready-to-finalize` or `finalized-clean` -> `ok`/`complete: true`/0; warning/limitation `ready-to-finalize` or `finalized-with-limitations` -> `findings`/1; `waiting-for-human`/`capped`/`interrupted`/`prepared`/`cancelled`/`superseded` -> `partial`/`complete: false`/1; `failed` -> `kind: error`/`error`/2; refusal -> `kind: error`/`cannot-run`/2; preserving `data.engine_exit` when mapping reused run-family errors).
  3. Under `--agent` (`R-101`), emit exactly one `aw.agent/v1` `result` (or `error`) JSON line to stdout validated via `agent_schema.validate_agent_record` and passed through `project_context.redact_public_context`, writing nothing else to stdout. Route stage transitions to stderr (`human` lines by default; `aw.agent/v1` `item` JSONL records with `run`, `stage`, `doc`, `participant`, `event` under `--progress jsonl`).
  4. Include `next` and `next_actions` on every result (`R-103`), follow house human render order (title, outcome banner, findings with `Fix:`, changes, evidence, `Next`, always naming states as words without color-only signals), and ask `Start run with up to <W> dispatches? [y/N]` on interactive TTY starts with `--apply` when `W > 40` unless `--yes` or `--no-interactive` is passed.
  5. Keep `status` and `list` read-only over the event log and manifest within the warm-cache 300 ms latency target for 50-dispatch runs, and ensure `status --explicit` and `status --export-config` reproduce identical frozen request digests when fed back into a new `--prepare-only --apply` start.
  - Depends on: none
  - Expected outcome: `synth_cli.py` handles every `aw synth` leaf with validated `aw.agent/v1` output, exact exit/outcome mapping, redacted machine output, and accessible human output.
  - Execution state: pending

### Task group 2: Parser wiring, `CommandDeclaration` entries, epilogs, and completion

- [ ] E-02 Wire the `aw synth` parser tree into `agent_workflows/cli.py`, register all declarations in `agent_workflows/command_surface.py`, and add `<run>` dynamic completion in `agent_workflows/completion.py` (`37jip-mej96 R-104`).
  1. Add the `synth` top-level subparser and all leaf subparsers (including nested `config` and `config roster`) in `agent_workflows/cli.py`, inheriting global `common` and presentation flags (`--agent`, `--json`, `--fields`, `--verbose`, `--[no-]color`, `--[no-]interactive`) and attaching epilogs with `EXAMPLES`, `SAFETY & DEFAULTS`, and `OUTPUT & EXITS` to every leaf. Never spell an ACE persona option as `--agent`.
  2. Add the exact epilog line `Multi-model drafting: aw synth spec|research --help` to `aw specs --help`, `aw research --help`, and `aw run --help` (`R-104`).
  3. Add one `CommandDeclaration` per `aw synth` leaf in `agent_workflows/command_surface.py` so the command-surface quality gate reports zero undeclared leaves and zero drift.
  4. Register dynamic `<run>` completion in `agent_workflows/completion.py` listing active runs from the runs root within the 50 ms completion budget.
  - Depends on: E-01
  - Expected outcome: `aw synth --help` lists every leaf, command-surface checks pass with zero undeclared leaves, cross-noun epilogs appear on `specs`, `research`, and `run`, and completion lists active runs quickly.
  - Execution state: pending

### Task group 3: Behavioral tests and verification

- [ ] E-03 Add `tests/test_synth_cli_and_protocol.py`, run full verification, and commit path-scoped (`37jip-mej96 R-100`, `37jip-mej96 R-101`, `37jip-mej96 R-102`, `37jip-mej96 R-103`, `37jip-mej96 R-104`).
  1. Create `tests/test_synth_cli_and_protocol.py` (marked `pytestmark = pytest.mark.core`) proving:
     - `aw synth --help` lists every leaf of the canonical grammar, command-surface verification reports zero undeclared leaves, and `aw specs --help`, `aw research --help`, and `aw run --help` each print `Multi-model drafting: aw synth spec|research --help`;
     - under `--agent`, stdout contains exactly one `result` (or `error`) line passing `agent_schema.validate_agent_record` across preview (exit 0), capped run (`outcome: partial`, `complete: false`, `exit: 1`, process exit 1), ready-to-finalize with limitations (`findings`, exit 1), finalized-clean (`ok`, exit 0), and refusal (`cannot-run`, exit 2), while `--progress jsonl` emits valid `aw.agent/v1` `item` records on stderr;
     - `aw synth status <run> --explicit` prints a start command whose `--prepare-only --apply` run yields the identical frozen request digest; `aw synth status <run> --export-config` piped to `--config` with `--prepare-only --apply` also yields the identical request digest including participant budgets; and every result carries `next` and `next_actions`;
     - warm-cache `aw synth status` and `aw synth list` on a 50-dispatch fixture run complete under 300 ms, and dynamic `<run>` completion returns active runs without exceeding the budget.
  2. Run targeted pytest (`tests/test_synth_cli_and_protocol.py`, `tests/test_cli_quality_gates.py`, `tests/test_command_surface*.py`), `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 12boz-zix68 -- <paths>`.
  - Depends on: E-02
  - Expected outcome: All targeted tests, CLI quality gates, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/command_surface.py` enforces a strict bijection between argparse parser leaves and `CommandDeclaration` rows, verified by `tests/test_cli_quality_gates.py`.
- `agent_workflows/agent_schema.py::validate_agent_record` validates every `aw.agent/v1` record (`result`, `summary`, `item`, `error`) and enforces exit codes in `{0, 1, 2}`.
- `agent_workflows/project_context.py::redact_public_context` redacts local paths, user names, and host names from machine output.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/cli.py` and `command_surface.py` | Every leaf parser under `aw synth` (including `config show|init|set|unset` and `config roster set|rm`) needs both an epilog (`EXAMPLES`, `SAFETY & DEFAULTS`, `OUTPUT & EXITS`) and a matching `CommandDeclaration` to keep `tests/test_cli_quality_gates.py` green. |
| F-02 | `37jip-mej96` `R-101` | Keeping stdout strictly to one JSON line under `--agent` while sending `--progress jsonl` `item` records to stderr allows callers to parse the final outcome without filtering streaming progress lines. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_cli.py` for all `aw synth` leaf handlers, `aw.agent/v1` encoding, outcome/exit mapping, and human rendering.
2. `E-02`: Wire `synth` subparsers and cross-noun epilogs in `cli.py`, register all declarations in `command_surface.py`, and add `<run>` completion in `completion.py`.
3. `E-03`: Add `tests/test_synth_cli_and_protocol.py`, run full verification including `tests/test_cli_quality_gates.py`, and commit path-scoped.

```mermaid
flowchart LR
    CLI["cli.py (aw synth ...), command_surface.py, completion.py"] --> Adapter["synth_cli.py"]
    Adapter --> Engine["synth_config, synth_engine, synth_finalize"]
    Engine --> Out{"--agent?"}
    Out -->|Yes| Stdout["stdout: 1 aw.agent/v1 result/error (redacted)"]
    Out -->|Yes| Stderr["stderr: human or --progress jsonl items"]
    Out -->|No| Human["Human banner, findings, changes, Next"]
```

## Deferred / out of scope (with reason)

- User documentation (`docs/synth.md`), `docs/runner-profiles.md`, `.aw/records/research/README.md`, `CHANGELOG.md`, and whole-Set end-to-end validation are owned by sibling child `43fuv-pec81` (Order 13).
  - Carrier: 43fuv-pec81

## Scope check

- Over-scope: none. Only `synth_cli.py`, `cli.py`, `command_surface.py`, `completion.py`, and the CLI protocol test file are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_cli_and_protocol.py tests/test_cli_quality_gates.py` (`V-01` through `V-03`).
- `python3 -m mypy agent_workflows/synth_cli.py agent_workflows/command_surface.py agent_workflows/completion.py` (`V-03`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-03`).

## Spec / documentation sync

- Implements specification `37jip-mej96` CLI and machine-protocol requirements (`R-100` through `R-104`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_cli_and_protocol.py` proving: (a) `--agent` stdout holds exactly one `result` line passing `agent_schema.validate_agent_record` (including capped run `outcome: partial`, `complete: false`, `exit: 1`, process exit 1) and `--progress jsonl` emits valid `item` records on stderr (`37jip-mej96 AC-53`); and (b) `status --explicit` and `status --export-config` -> `--config` reproduce identical frozen request digests including participant budgets, and every result carries `next` and `next_actions` (`37jip-mej96 AC-59`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_cli_and_protocol.py` and `tests/test_cli_quality_gates.py` proving `aw synth --help` lists every leaf, command-surface check reports zero undeclared leaves, and `aw specs --help`, `aw research --help`, and `aw run --help` each print `Multi-model drafting: aw synth spec|research --help` (`37jip-mej96 AC-107`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_cli_and_protocol.py tests/test_cli_quality_gates.py`, `python3 -m mypy`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 12boz-zix68`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite child `95wan-xax29` reaches `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 12boz-zix68`): `agent_workflows/synth_cli.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_synth_cli_and_protocol.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 12boz-zix68 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 12boz-zix68 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
