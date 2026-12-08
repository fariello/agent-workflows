---
id: 42kuw-rib95
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/42kuw-rib95.jsonl; use `aw show 42kuw-rib95`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register the aw codex CLI namespace, command surface, and shell completion

## Goal

Expose the Codex runner on the `aw` command-line interface (`aw codex runipd`, `run`, `prompt`, `review`, `integrate`, `profile`/`profiles`) with verbatim pre-parse list-argv forwarding, complete `command_surface.py` declarations, lazy `completion.py` wiring, and passing CLI boundary guard tests at parity with `aw oc` and `aw agy`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [ ] E-01 Register the `aw codex` (alias `openai-codex`) command group and pre-`parse_args` list-argv forwarding in `agent_workflows/cli.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/cli.py` adds the `codex` parser group (`runipd` with alias `run`, `prompt`, `review`, `integrate`, and `profile` with alias `profiles` supporting `add`, `list`, `show`, `remove`, `default`, and `validate-default` including `--effort`), gives every subparser a full help and description string (passing `test_cli.py::test_every_subparser_has_fuller_description`), forwards `runipd`/`run`/`prompt`/`review`/`integrate` argv verbatim to `agent_workflows.runners.codex` (`main`/`main_prompt`) before `parse_args`, and mentions `codex` in host-neutral `aw research run` and `aw prompt` help descriptions.
  - Execution state: pending
- [ ] E-02 Add `codex` command-surface declarations to `agent_workflows/command_surface.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/command_surface.py` declares `codex review`, `codex integrate`, and `codex profile {list,show,add,remove,default,validate-default}` matching the `agy` and `kiro` declaration structure so `tests/test_command_surface_declarations.py` and `tests/test_family_root_agent_conformance.py` pass without drift.
  - Execution state: pending
- [ ] E-03 Wire lazy Codex parser completion into `agent_workflows/completion.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/completion.py` maps `"openai-codex": "codex"` in host alias normalization and lazily walks `agent_workflows.runners.codex.build_parser()` and `build_prompt_parser()` via `_attach_runner` for `("codex", "runipd")`, `("codex", "review")`, `("codex", "integrate")`, and `("codex", "prompt")` so shell completion exposes all Codex subcommands and flags dynamically.
  - Execution state: pending
- [ ] E-04 Update CLI boundary guard tests (`tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`) and add `tests/test_codex_cli_surface.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py` (including isolating `codex` on `PATH` where host binaries are masked), and `tests/test_usage_refusal_agent_record.py` register the new `codex` forwarded driver leaves and `codex profile` leaves. `tests/test_codex_cli_surface.py` verifies end-to-end `aw codex runipd`/`run`/`prompt`/`review`/`integrate`/`profile` forwarding, `--help` behavior, and dynamic completion output.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` forwards host-runner leaves (`oc`, `agy`, `kiro`) before `parse_args` with `add_help=False` and `argparse.REMAINDER` so CLI flag sets cannot drift from driver parsers.
- `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_family_root_agent_conformance.py`, and `tests/test_cli.py` pin CLI leaf inventories, forwarding exemptions, and full subparser descriptions.
- `agent_workflows/completion.py::_attach_runner` walks each runner's `build_parser()` lazily to avoid importing large runner modules during normal CLI startup.

## Findings

During execution of `36gad-muc32`, adding the `kiro` CLI namespace required synchronized updates to `command_surface.py`, `completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, and `tests/test_usage_refusal_agent_record.py`. Scoping all of those files together in this child prevents guard-test regressions and keeps every CLI conformance test green in one pass.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CLI["cli.py (aw codex group + pre-parse forwarding)"] --> CS["command_surface.py (codex declarations)"]
    CLI --> COMP["completion.py (lazy _attach_runner)"]
    CS --> GUARDS["CLI guard suites + tests/test_codex_cli_surface.py"]
    COMP --> GUARDS
```

1. **In `agent_workflows/cli.py` (E-01):**
   - Register the `codex` (alias `openai-codex`) parser tree and pre-parse list-argv forwarding to `agent_workflows.runners.codex` (`main`/`main_prompt`) plus `aw codex profile` subverbs.
2. **In `agent_workflows/command_surface.py` and `agent_workflows/completion.py` (E-02, E-03):**
   - Declare all `codex` commands and attach lazy completion trees for `codex.build_parser()` and `codex.build_prompt_parser()`.
3. **In `tests/test_codex_cli_surface.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, and `tests/test_usage_refusal_agent_record.py` (E-04):**
   - Update CLI boundary guard inventories and add behavioral CLI forwarding and completion tests.

## Deferred / out of scope (with reason)

- Wiring `aw prompt --host codex`, `aw research run --with codex:...`, and attended sessions belongs to child `27viy-qeb81`.
  - Carrier: 27viy-qeb81
- Updating `README.md`, `docs/runner-profiles.md`, and `CHANGELOG.md` belongs to child `24sit-mit41`.
  - Carrier: 24sit-mit41

## Scope check

- Over-scope: no changes to `runners/codex.py`, `runner_profiles.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 7 work files plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_cli_surface.py tests/test_completion.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py tests/test_exit_vocabulary_boundary.py tests/test_shared_flag_honored.py tests/test_cli.py tests/test_usage_refusal_agent_record.py`
- `python3 -m mypy agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`

## Spec / documentation sync

N/A for user-facing documentation in this child; documentation updates are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Does `aw codex` need dedicated `sessions` or `view` subcommands like `aw agy`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `aw agy sessions` and `aw agy view` wrap legacy Antigravity-specific session storage tools that OpenCode (`aw oc`) does not have either; Codex CLI natively provides `codex agents` and `aw runs view` (`run_viewer.py`, updated in child `44zay-yeh26`) renders every Codex run log in the repository's unified viewer. Matching `aw oc`/`aw agy`'s shared runner verb set (`runipd`/`run`, `prompt`, `review`, `integrate`, `profile`/`profiles`) gives clean cross-host CLI parity without redundant wrappers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_cli_surface.py tests/test_cli.py` output confirming `aw codex runipd`, `aw codex run`, `aw codex prompt`, `aw codex review`, `aw codex integrate`, and `aw codex profile {add,list,show,remove,default,validate-default}` dispatch cleanly with verbatim list-argv forwarding and full subparser descriptions.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py` output passing with 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_completion.py tests/test_codex_cli_surface.py` output confirming completion surfaces `codex` subcommands and dynamically discovered flags from `agent_workflows.runners.codex.build_parser()` and `build_prompt_parser()`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_exit_vocabulary_boundary.py tests/test_shared_flag_honored.py tests/test_usage_refusal_agent_record.py` passing with 0 failures, and (2) `python3 -m mypy agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py` exiting `0`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The `aw codex` CLI group, command-surface declarations, completion wiring, and CLI guard tests must land together so CLI conformance suites stay green.

Execute only after human approval and after child `14yif-qoj11` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/42kuw-rib95.jsonl`): `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/test_codex_cli_surface.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`, and `.aw/records/plans/pending/20261208-codexrunner-04-42kuw-rib95-register-the-aw-codex-cli-namespace-command-surface-and-shel.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 42kuw-rib95 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 42kuw-rib95 --actor <agent/model> --message <summary> --apply` after every validation item passes.
