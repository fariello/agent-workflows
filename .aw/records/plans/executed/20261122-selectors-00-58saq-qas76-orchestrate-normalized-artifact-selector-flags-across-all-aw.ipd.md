---
id: 58saq-qas76
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/58saq-qas76.jsonl; use `aw show 58saq-qas76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Orchestrate normalized artifact selector flags across all aw commands

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Normalize and aggregate all artifact selector flags across every artifact-selecting `aw` command per spec `12com-duv52` Section 1 (`46pir-taf44`).

## Scope

Coordinate Orders 01 through 03 of Set `selectors` (this orchestrator performs no code edits itself):

- **Order 01 (`97dup-pot89`)** builds the shared selector spec, flag builder (`include_types`), range/date/time expression parser, companion-aware rename-following git/history timestamp engine, and aligned `agent_workflows/attention.py` mtime/ctime sorting.
- **Order 02 (`13nor-yaz62`)** extends the builder with `dest_prefix` and `metadata_schema: 2`-aware `agent_workflows/selectors.py::selector_records`, wires normalized selectors into query and mutation CLI commands (`att`/`next`, `find`, `search`, `partition`, `show`, `set`, `group`, `rename`, `archive`, `index`, `ipd board`), resolves short-flag and mutation-date collisions (`--details`/`--desc`, `--paths`, `--short`, `--new-date`, `--history-date` with schema-2 refusal, hiding `--arcive-state`), migrates moved-flag tests (including `tests/test_cutover_log_cli_creators_and_find.py` and `tests/test_record_builder_slow.py`), and amends spec `12com-duv52` R-05/R-06/AC-03 via `aw specs note`.
- **Order 03 (`45qob-cuk24`)** adds the queue-filter seam (freezing JSON-serializable `options["selector_filter"]`) in `agent_workflows/runner_shared.py`, wires normalized selectors (`include_types=False`, keeping the runner `--type` of spec `76hik-sih74` Section 2.1) into `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`, moves `aw agy exec -p` to `--prompt`, extends `agent_workflows/completion.py::_is_status_position` (relying on already-shipped `_attach_delegated_subtrees` for delegated runner flags), updates `agent_workflows/command_surface.py` `legacy_flags`, amends spec `12com-duv52` R-06/AC-03 via `aw specs note`, updates `docs/cli-output-contract.md` Section 16 and `CHANGELOG.md`, and runs whole-Set parity verification.

## Goal

Deliver one uniform artifact-selector CLI grammar and predicate engine across every artifact-selecting `aw` command by sequencing Orders 01 (`97dup-pot89`), 02 (`13nor-yaz62`), and 03 (`45qob-cuk24`) and retiring this orchestrator once all three children reach `executed`.

```mermaid
flowchart LR
    B01["Order 01: 97dup-pot89 (SelectorSpec + parser + git/stat timestamps + attention sort)"] --> B02["Order 02: 13nor-yaz62 (dest_prefix + selector_records + query/mutation CLIs + flag/date renames)"]
    B02 --> B03["Order 03: 45qob-cuk24 (runner_shared seam + drivers + agy exec --prompt + _is_status_position + docs + Set verification)"]
    B03 --> O00["Order 00: 58saq-qas76 (orchestrator retirement)"]
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child completion tracking

- [ ] E-01 CONFIRM 97dup-pot89 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `97dup-pot89` (Order 01) has landed in `.aw/records/plans/executed/` with `status: executed`, implementing `agent_workflows/selectors.py::SelectorSpec`, `agent_workflows/selectors.py::add_selector_args`, `agent_workflows/selectors.py::parse_selector_namespace` (`include_types`), `agent_workflows/selectors.py::parse_date_expr`, `agent_workflows/selectors.py::parse_time_expr`, companion-aware `agent_workflows/selectors.py::batched_artifact_timestamps`, and `agent_workflows/selectors.py::filter_records`, aligning `agent_workflows/attention.py::sort_items_with_notices` mtime/ctime sorting, and updating `agent_workflows/attention_contract.py::ORDER_KEYS` comments (`12com-duv52` R-01 through R-04, `12com-duv52` AC-01, `12com-duv52` AC-02).
  - Execution state: pending

- [ ] E-02 CONFIRM 13nor-yaz62 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `13nor-yaz62` (Order 02) has landed in `.aw/records/plans/executed/` with `status: executed`, adding `dest_prefix` and `metadata_schema: 2`-aware `agent_workflows/selectors.py::selector_records`, wiring normalized selectors across `att`/`next`, `find`, `search`, `partition` (no `-T`), `show`, `set`, `group`, `rename`, `archive`, `index` (accepted and ignored with notice), and `ipd board` (no `-t/-T`), moving conflicting flags (`--details`/`--desc`, `--paths` on `find` and `search`, `--short` on `search`, `--new-date` on `group`/`rename`, `--history-date` on `specs set` and `set` with schema-2 refusal, hiding `--arcive-state`), migrating moved-flag tests (including `tests/test_cutover_log_cli_creators_and_find.py` and `tests/test_record_builder_slow.py`), and amending `12com-duv52` R-05, R-06, and AC-03 via `aw specs note` (`12com-duv52` R-02, R-05, R-06, `12com-duv52` AC-03).
  - Execution state: pending

- [ ] E-03 CONFIRM 45qob-cuk24 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child plan `45qob-cuk24` (Order 03) has landed in `.aw/records/plans/executed/` with `status: executed`, adding the queue-filter seam (freezing JSON-serializable `options["selector_filter"]`) in `agent_workflows/runner_shared.py::_initialize_run_core_once`, wiring normalized selectors (`include_types=False`, keeping the runner `--type` of spec `76hik-sih74` Section 2.1) into `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py`, moving `aw agy exec -p` to `--prompt` in `agent_workflows/agy_run.py`, extending `agent_workflows/completion.py::_is_status_position` (relying on already-shipped `_attach_delegated_subtrees` for delegated runner flags), updating `agent_workflows/command_surface.py` `legacy_flags`, amending spec `12com-duv52` R-06/AC-03 via `aw specs note`, updating `docs/cli-output-contract.md` Section 16 and `CHANGELOG.md`, and completing whole-Set verification (`12com-duv52` R-05, R-06, `12com-duv52` AC-03).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `97dup-pot89` | `20261122-selectors-01-97dup-pot89-build-shared-normalized-selector-spec-parser-builder-and-dur.ipd.md` | Builds shared `SelectorSpec`, `add_selector_args`, `parse_selector_namespace` (`include_types`), `parse_date_expr`, `parse_time_expr`, companion-aware rename-following `batched_artifact_timestamps`, and `filter_records` in `agent_workflows/selectors.py`; moves `aw att` parsers/matchers behind delegates in `agent_workflows/attention.py`; aligns `attention.py` mtime/ctime sorting and `attention_contract.py::ORDER_KEYS` comments. | none |
| 02 | `13nor-yaz62` | `20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md` | Adds `dest_prefix` and `metadata_schema: 2`-aware `selectors.selector_records`; wires normalized selectors into `att`/`next`, `find`, `search`, `partition` (no `-T`), `show`, `set`, `group`, `rename`, `archive`, `index` (ignored with notice), and `ipd board` (no `-t/-T`); moves `-d` (`--details`) to `--details`/`--desc`/`-desc`, `find`/`search` `-p` to `--paths`, `search -S` to `--short`, `group`/`rename` `--date` to `--new-date`, and `specs set --date` to `--history-date` (also added to `set`, refused at `metadata_schema: 2`); hides `--arcive-state`; fixes `_reconstruct_apply_command`; migrates moved-flag tests (including `tests/test_cutover_log_cli_creators_and_find.py` and `tests/test_record_builder_slow.py`); amends spec `12com-duv52` R-05/R-06/AC-03 via `aw specs note`. | `executed:97dup-pot89` |
| 03 | `45qob-cuk24` | `20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md` | Adds the queue-filter seam (freezing JSON-serializable `options["selector_filter"]`) in `agent_workflows/runner_shared.py::_initialize_run_core_once`; registers selector flags (`include_types=False`) on `oc_runipd`/`agy_runipd` `start` parsers; moves `aw agy exec -p` to `--prompt` in `agent_workflows/agy_run.py` and `tools/README.md`; extends `agent_workflows/completion.py::_is_status_position` for `--not-status`, runner queue leaves (excluding `agy exec`), and `13nor-yaz62`'s selecting verbs (relying on already-shipped `_attach_delegated_subtrees` for delegated runner flags; `agent_workflows/selectors.py` left unmodified via `--scope-ack`); updates `agent_workflows/command_surface.py` `legacy_flags`; amends spec `12com-duv52` R-06/AC-03 via `aw specs note`; documents the grammar in `docs/cli-output-contract.md` Section 16 and `CHANGELOG.md`; runs whole-Set parity verification. | `executed:13nor-yaz62` |

## Completion criteria (the whole Set is done only when)

- Shared selector builder, date/time expression parser, rename-aware batched git/history timestamp engine, and aligned `attention.py` mtime/ctime sorting satisfy `12com-duv52` R-01 through R-04, `12com-duv52` AC-01, and `12com-duv52` AC-02. Owner: `97dup-pot89`.
- All query and mutation CLI commands adopt the normalized selector flags, resolve `-d`/`-p`/`-S`/`--date` collisions (including `--new-date` on `group`/`rename` and `--history-date` on `specs set`/`set`), and amend `12com-duv52` R-05, R-06, and AC-03. Owner: `13nor-yaz62`.
- Runner CLIs (`runner_shared.py`, `oc_runipd.py`, `agy_runipd.py` keeping `--type` per spec `76hik-sih74` Section 2.1), `aw agy exec --prompt`, shell completions, `command_surface.py` `legacy_flags`, `12com-duv52` R-06/AC-03, `docs/cli-output-contract.md` Section 16, and `CHANGELOG.md` reflect the normalized selector contract while keeping `aw runs`/`aw runners`/`pwatch` exempt per `12com-duv52` R-05, R-06, and AC-03. Owner: `45qob-cuk24`.

## Cross-IPD validation

- Whole-Set cross-command flag parity across `aw att`, `aw find plans`, `aw search`, `aw partition`, `aw show`, `aw ipd board`, and `oc_runipd` (comparing identical id6 sets for `-p`, `-P`, `--sid`, `--nsid`, and `-d`, plus verifying `aw runs -s/-S` and `aw runners -t` remain unchanged) is performed by `45qob-cuk24` (`E-05` / `V-05`) after `97dup-pot89` and `13nor-yaz62` execute.

## Deferred / out of scope (with reason)

- Verb-first top-level CLI commands (`aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`) and unified `aw show` views: governed by spec `12com-duv52` Sections 2-4 and implemented by sibling Set `cliverbs` (`17vin-nan46`, whose children `15vom-fum68` and `28fod-toq58` depend on `executed:45qob-cuk24`; standalone `aw validate` is tracked separately in backlog `51yuf-boh78`).
  - Carrier: 17vin-nan46, 51yuf-boh78

## Scope check

- Over-scope: none; this orchestrator owns only child completion tracking (`IPD-S407`) and delegates all code, spec amendments, tests, completions, and docs to `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24`.
- Under-scope: none; every requirement in spec `12com-duv52` Section 1 (`R-01`..`R-06`, `AC-01`..`AC-03`) is assigned to a child plan (`97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`). Note: spec `12com-duv52` is currently `to-review` and is amended by `13nor-yaz62` (`E-10`) and `45qob-cuk24` (`E-05`) via `aw specs note` to reflect measured parser constraints; children `13nor-yaz62` (10 E-items, 20 work `scope_paths`) and `45qob-cuk24` (5 E-items, 17 work `scope_paths`, leaving `agent_workflows/selectors.py` unmodified via `--scope-ack`) each record advisory `IPD-Z603` cohesion rationales.

## Required tests / validation

This orchestrator runs no tests directly. Whole-Set validation (targeted `pytest` suites, bare core-tier `python3 -m pytest`, `mypy`, `aw specs check`, `aw attention --check`, and `aw sanitize --agent`) is performed by `45qob-cuk24` (`E-05` / `V-05`) after Orders 01 and 02 have executed.

## Open questions

None open; all five open questions in backlog item `46pir-taf44` were resolved by the maintainer on 2026-11-22 and codified in spec `12com-duv52`, and `13nor-yaz62` `OQ-01` (renaming `aw group`/`aw rename` mutation `--date` to `--new-date`) was resolved by the maintainer on 2026-11-25.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-selectors-01-97dup-pot89-build-shared-normalized-selector-spec-parser-builder-and-dur.ipd.md` with `status: executed` (verified via `aw show 97dup-pot89` / front-matter mirror) and all V-items (`V-01..V-04`) `pass`, proving `12com-duv52` AC-01 and `12com-duv52` AC-02 at the library level.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-selectors-02-13nor-yaz62-wire-normalized-artifact-selectors-into-query-and-mutation-c.ipd.md` with `status: executed` (verified via `aw show 13nor-yaz62` / front-matter mirror) and all V-items (`V-01..V-10`) `pass`, proving query and mutation CLI selector wiring and the `12com-duv52` R-05/R-06/AC-03 amendment.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-selectors-03-45qob-cuk24-wire-normalized-artifact-selectors-into-runner-clis-shell-co.ipd.md` with `status: executed` (verified via `aw show 45qob-cuk24` / front-matter mirror) and all V-items (`V-01..V-05`) `pass`, including pasted whole-Set cross-command parity output and validation results (`12com-duv52` AC-03).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute/retire only after human approval (`status: approved`, recorded via `aw set approved 58saq-qas76 --by-human`) and after all three child plans (`97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`) reach `executed` on disk. Open questions: none open.

Scope fence: this orchestrator declares only its own plan file in `scope_paths` (recorded in `.aw/records/meta/58saq-qas76.jsonl`, inspected with `aw show 58saq-qas76`) and performs no code edits. If an out-of-scope edit ever proved necessary during manual retirement, justify it at finalize with `--scope-reason <path>`; acknowledge any declared path left unmodified with `--scope-ack <path>`.

Honesty rule: confirm each child plan's `executed/` path, `status: executed`, and passing `V-*` evidence directly from disk (`aw show <id6>` and plan file) before marking `V-01..V-03` `pass`; never claim verification from memory.

Commits and lifecycle: commit only the paths changed for this orchestrator through `aw commit 58saq-qas76 -- <paths>`; never `git add -A`, bare `git add`, `git commit -a`, or push without explicit human instruction. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when `aw oc run` or `aw agy run` drives Set `selectors`, the runner retires this orchestrator to `.aw/records/plans/executed/` automatically without spending an agent turn once `97dup-pot89`, `13nor-yaz62`, and `45qob-cuk24` are all `executed` on disk; when retiring standalone outside a managed runner, finalize with `aw ipd finalize 58saq-qas76 --actor <agent/model> --message "<summary>" --apply`.
