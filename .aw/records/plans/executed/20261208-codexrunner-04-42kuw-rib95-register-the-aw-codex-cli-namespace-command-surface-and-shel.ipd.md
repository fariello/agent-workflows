---
id: 42kuw-rib95
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/42kuw-rib95.jsonl; use `aw show 42kuw-rib95`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register the aw codex CLI namespace, command surface, and shell completion

## Goal

Expose the Codex runner on the `aw` command-line interface (CLI) through `aw codex` (`runipd`, `run`, `prompt`, `review`, `integrate`, and `profile`/`profiles`). Provide verbatim pre-parse list argument-vector (`argv`) forwarding, complete `agent_workflows/command_surface.py` declarations, lazy `agent_workflows/completion.py` wiring, and green CLI boundary and conformance guard tests at parity with `aw oc` and `aw agy`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

- [x] E-01 Register the `aw codex` (alias `openai-codex`) command group, pre-`parse_args` list-`argv` forwarding, post-`parse_args` dispatch, and shared profile-handler support in `agent_workflows/cli.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/cli.py::_build_parser_impl` adds the `codex` parser group (`aliases=["openai-codex"]`) with `runipd` (alias `run`), `prompt`, `review`, `integrate`, and `profile` (alias `profiles`, supporting `add`, `list`/`ls`, `show`, `remove`/`rm`, `default`, and `validate-default` with `--model`, `--effort`, `--validate`/`--no-validate`, `--replace`, `--dry-run`, `--yes`, and `--set-default`). Every new subparser carries a full description distinct from its help string (passing `tests/test_cli.py::SubcommandDescriptionTests.test_every_subparser_has_fuller_description`). Pre-`parse_args` dispatch forwards `runipd`/`run` and `prompt` `argv` verbatim to `agent_workflows/runners/codex.py::main` and `agent_workflows/runners/codex.py::main_prompt`, and rewrites `review` and `integrate` via `expand_host_review_argv` and `expand_host_integrate_argv` before calling `codex.main`. Post-`parse_args` dispatch handles `args.command in ("codex", "openai-codex")` across `runipd`/`run`, `prompt`, `review`, `integrate`, `profile`/`profiles`, and bare family help (`_show_family_help` for `codex` and `codex profile`, satisfying `tests/test_family_root_agent_conformance.py`). Shared profile handlers add `"codex": "Codex"` to `_RUNNER_DISPLAY`; enable interactive terminal (TTY) wizard launch in `_oc_profile_add` for `target_runner == "codex"` using `runner_profile_wizard.WizardIO(..., discover=wiz.discover_codex_models)` and `wiz.run_wizard(io, name, replace=replace, runner="codex")` (while refusing cleanly when non-interactive and printing `Saved. Use it with: aw codex run as <name>` on direct save rather than an inert-profile warning); render Codex empty-list guidance and an `EFFORT` table (`["NAME", "RUNNER", "MODEL", "EFFORT"]` for `runner == "codex"` and `entry["runner"] in ("kiro", "codex") or entry.get("effort")` for host-neutral `runner is None`) in `_oc_profile_list`; and resolve and report `"codex"` in `_profile_validate_default`. Host-neutral help text on `aw profile`, `aw profile add` (`--host`, `--effort`), `aw profile default-runner`, `aw research run`, and `aw prompt` lists `codex`.
  - Execution state: performed
- [x] E-02 Add all ten `codex` command-surface declarations to `agent_workflows/command_surface.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/command_surface.py::COMMAND_INVENTORY` declares `codex runipd` (`command_class="mutation"`, `exit_contract=(0, 1, 2, 3)`), `codex prompt` (`command_class="mutation"`, `exit_contract=(0, 1, 2)`), `codex review` and `codex integrate` (`command_class="alias"`, `empty_error_renderer="delegated"`, `canonical_command="codex runipd"`, `exit_contract=(0, 1, 2)`), and `codex profile {list,show,add,remove,default,validate-default}` matching `agy` and `kiro` declarations (with `codex profile add` declaring its actual `legacy_flags` including `--effort` and omitting `--kiro-agent` and `--variant`). `tests/test_command_surface_declarations.py` and `tests/test_family_root_agent_conformance.py` pass with zero undeclared or unreachable leaves.
  - Execution state: performed
- [x] E-03 Wire lazy Codex parser completion and host-aware completion hooks into `agent_workflows/completion.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/completion.py::_COMMAND_ALIASES` maps `"openai-codex": "codex"`. `agent_workflows/completion.py::_attach_delegated_subtrees` adds a lazy `_get_codex_tree` calling `agent_workflows/runners/codex.py::build_parser()`, attaches `("codex", "runipd")`, `("codex", "review")`, and `("codex", "integrate")` via `_attach_runner`, includes `_get_codex_tree` in the `("run", "as")`/`("run", "ipd")` and `("review",)`/`("exec",)`/`("plan",)` loops, adds `"codex"` to `verb_router_meta` (`flag_choices["--host"] == ["agy", "codex", "kiro", "oc"]` and `--host` help text), and attaches `("codex", "prompt")` in `simple_delegates` using `agent_workflows/runners/codex.py::build_prompt_parser()`. `_is_status_position` and `complete_query` step 2c (`integrate <lane>`) include `"codex"` and `"openai-codex"` alongside `oc`, `agy`, and `kiro`.
  - Execution state: performed
- [x] E-04 Update CLI boundary, conformance, and completion guard tests (`tests/conformance_matrix.py`, `tests/test_completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`) and add `tests/test_codex_cli_surface.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `tests/conformance_matrix.py` registers `"codex profile show": ["non-existent"]` in `RUNNABLE_ARGV` and adds `"codex runipd"`, `"codex prompt"`, `"codex profile remove"`, and `"codex profile validate-default"` to `MUTATION_EXEMPTION_REGISTRY` (matching `oc`, `agy`, and `kiro`). `tests/test_exit_vocabulary_boundary.py::OUT_OF_RANGE_DECLARATION_ALLOWLIST` adds `"codex runipd"`. `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES` adds `"codex runipd"`, `"codex prompt"`, `"codex review"`, and `"codex integrate"`. `tests/test_usage_refusal_agent_record.py::test_exclusion_set_size_and_members` increments its pinned `REQUIRED_LEAVES` count by `+3` for `codex profile {remove,show,validate-default}` (re-derived from the live parser at execution time; `93 -> 96` on the current tree). `tests/test_completion.py` updates its pinned verb-router `--host` choices expectation to `["agy", "codex", "kiro", "oc"]`. `tests/test_codex_cli_surface.py` verifies end-to-end `aw codex` (`runipd`, `run`, `prompt`, `review`, `integrate`, `profile`, and `openai-codex` alias) forwarding, `--help`, interactive wizard and non-TTY refusal on `aw codex profile add`, `aw codex profile list` `EFFORT` rendering, `aw codex profile validate-default`, bare `aw codex --agent` family-root output, and dynamic/static completion without importing `agent_workflows/runners/codex.py` during normal CLI startup.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py` forwards host-runner leaves (`oc`, `agy`, `kiro`) before `parse_args` with `add_help=False` and `argparse.REMAINDER` so CLI flag sets cannot drift from driver parsers, and mirrors them in post-`parse_args` dispatch alongside `_show_family_help` for bare family roots.
- `agent_workflows/cli.py` shared profile handlers (`_RUNNER_DISPLAY`, `_oc_profile_add`, `_oc_profile_list`, `_profile_validate_default`) govern per-runner display names, interactive wizard launch, save guidance, `EFFORT` table columns, and `validate-default` resolved output across all hosts.
- `tests/conformance_matrix.py`, `tests/test_agent_surface_conformance.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, `tests/test_family_root_agent_conformance.py`, `tests/test_cli.py`, and `tests/test_completion.py` pin CLI leaf declarations, forwarding exemptions, required-argument counts, full subparser descriptions, and `--host` completion choices.
- `agent_workflows/completion.py::_attach_delegated_subtrees` walks each runner's `build_parser()` and `build_prompt_parser()` lazily so normal CLI startup does not import large runner modules.

## Findings

During execution of `36gad-muc32`, adding the `kiro` CLI namespace required synchronized updates to `agent_workflows/cli.py` (including shared profile handlers `_RUNNER_DISPLAY`, `_oc_profile_add`, `_oc_profile_list`, and `_profile_validate_default`), `agent_workflows/command_surface.py` (all 10 leaves including `runipd` and `prompt`), `agent_workflows/completion.py` (including `_COMMAND_ALIASES`, `_attach_delegated_subtrees`, `verb_router_meta`, `_is_status_position`, and step 2c `integrate` completion), `tests/conformance_matrix.py`, `tests/test_completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, and `tests/test_usage_refusal_agent_record.py`. Scoping all of those files together in this child prevents guard-test regressions and keeps every CLI conformance suite green in one pass.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CLI["cli.py (aw codex group, forwarding, profile handlers)"] --> CS["command_surface.py (10 codex declarations)"]
    CLI --> COMP["completion.py (lazy _get_codex_tree + host hooks)"]
    CS --> GUARDS["conformance_matrix + boundary/completion guards + test_codex_cli_surface.py"]
    COMP --> GUARDS
```

1. **In `agent_workflows/cli.py` (E-01):**
   - Register the `codex` (alias `openai-codex`) parser tree, pre-`parse_args` list-`argv` forwarding, and post-`parse_args` dispatch to `agent_workflows/runners/codex.py::main` and `main_prompt`.
   - Update `_RUNNER_DISPLAY`, `_oc_profile_add` (Codex TTY wizard and `aw codex run as <name>` save message), `_oc_profile_list` (Codex empty-list hint and `EFFORT` column), `_profile_validate_default` (Codex posture), and host-neutral help text on `aw profile`, `aw research run`, and `aw prompt`.
2. **In `agent_workflows/command_surface.py` and `agent_workflows/completion.py` (E-02, E-03):**
   - Declare all ten `codex` commands (`runipd`, `prompt`, `review`, `integrate`, and `profile {list,show,add,remove,default,validate-default}`).
   - Attach lazy completion trees for `codex.build_parser()` and `codex.build_prompt_parser()`, add `"codex"` to `_COMMAND_ALIASES`, `verb_router_meta`, `("run", "as")`/`("run", "ipd")`, `("review",)`/`("exec",)`/`("plan",)`, `_is_status_position`, and step 2c `integrate` lane completion.
3. **In `tests/conformance_matrix.py`, `tests/test_completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_codex_cli_surface.py` (E-04):**
   - Update CLI boundary, conformance-matrix, required-arg, and completion guard inventories and add behavioral CLI forwarding, profile-handler, and completion tests.

## Deferred / out of scope (with reason)

- Wiring `aw prompt --host codex`, `aw research run --with codex:...`, attended sessions, and adding `"codex"` to the argparse `choices` on `aw work begin --host`, `aw partition --run`, and `aw ipd coverage --host` belongs to child `27viy-qeb81`.
  - Carrier: 27viy-qeb81
- Updating `README.md`, `docs/runner-profiles.md`, and `CHANGELOG.md` belongs to child `24sit-mit41`.
  - Carrier: 24sit-mit41

## Scope check

- Over-scope: no changes to `agent_workflows/runners/codex.py`, `agent_workflows/runner_profiles.py`, or observability modules.
- Under-scope: none. Declared `scope_paths` covers all 9 work files (`agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/conformance_matrix.py`, `tests/test_codex_cli_surface.py`, `tests/test_completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`) plus this plan file.

## Required tests / validation

- `python3 -m pytest tests/test_codex_cli_surface.py tests/test_completion.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py tests/test_conformance_matrix_structure.py tests/test_exit_vocabulary_boundary.py tests/test_shared_flag_honored.py tests/test_cli.py tests/test_usage_refusal_agent_record.py`
- `python3 -m mypy agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`

## Spec / documentation sync

No user-facing documentation changes are needed in this child. Documentation updates for `README.md`, `docs/runner-profiles.md`, and `CHANGELOG.md` are owned by child `24sit-mit41`.

## Open questions

### OQ-01: Does `aw codex` need dedicated `sessions` or `view` subcommands like `aw agy`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: `aw agy sessions` and `aw agy view` wrap legacy Antigravity-specific session storage tools (`agent_workflows/agy_sessions.py` and `agent_workflows/agy_view.py`) that OpenCode (`aw oc`) does not have either; Codex CLI natively provides `codex agents` and `aw runs view` (`agent_workflows/run_viewer.py`, updated in child `44zay-yeh26`) renders every Codex run log in the repository's unified viewer. Matching `aw oc`/`aw agy`'s shared runner verb set (`runipd`/`run`, `prompt`, `review`, `integrate`, `profile`/`profiles`) gives clean cross-host CLI parity without redundant wrappers.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_codex_cli_surface.py tests/test_cli.py` output confirming `aw codex` (and alias `openai-codex`) dispatches `runipd`, `run`, `prompt`, `review`, `integrate`, and `profile {add,list,show,remove,default,validate-default}` cleanly with verbatim list-`argv` forwarding, interactive TTY wizard launch and non-TTY refusal on `aw codex profile add`, `aw codex run as <name>` save guidance, `EFFORT` column rendering in `aw codex profile list`, `"codex"` posture reporting in `validate-default`, bare `aw codex --agent` family-root output, and full subparser descriptions.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_codex_cli_surface.py tests/test_cli.py
    ...................................                                      [100%]
    NOTE: 66 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    35 passed in 4.92s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py` output passing with 0 failures across all ten `codex` command-surface declarations (`runipd`, `prompt`, `review`, `integrate`, and `profile {list,show,add,remove,default,validate-default}`).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_family_root_agent_conformance.py
    ......................s.......................                           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    45 passed, 1 skipped in 5.25s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste `python3 -m pytest tests/test_completion.py tests/test_codex_cli_surface.py` output confirming completion resolves `"openai-codex"` -> `"codex"`, surfaces `codex` subcommands and dynamically discovered flags from `agent_workflows/runners/codex.py::build_parser()` and `build_prompt_parser()`, includes `"codex"` in verb-router `--host` choices (`["agy", "codex", "kiro", "oc"]`), completes status flags on `aw codex run`/`review`, completes lane targets on `aw codex integrate`, and avoids importing `agent_workflows/runners/codex.py` on unrelated commands.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_completion.py tests/test_codex_cli_surface.py
    ........................................................................ [ 90%]
    ........                                                                 [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    80 passed in 4.93s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste (1) `python3 -m pytest tests/test_agent_surface_conformance.py tests/test_conformance_matrix_structure.py tests/test_exit_vocabulary_boundary.py tests/test_shared_flag_honored.py tests/test_usage_refusal_agent_record.py` passing with 0 failures (including re-derived `REQUIRED_LEAVES` count covering `+3` `codex profile {remove,show,validate-default}` leaves), and (2) `python3 -m mypy agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py` exiting `0`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_agent_surface_conformance.py tests/test_conformance_matrix_structure.py tests/test_exit_vocabulary_boundary.py tests/test_shared_flag_honored.py tests/test_usage_refusal_agent_record.py
    ........................................................................ [ 10%]
    ........................................................................ [ 20%]
    ........................................................................ [ 30%]
    ......................................................................... [ 40%]
    ........................................................................ [ 50%]
    ........................................................................ [ 60%]
    ........................................................................ [ 70%]
    ........................................................................ [ 81%]
    ........................................................................ [ 91%]
    ..............................................................           [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    712 passed in 18.44s

    $ python3 -c "from tests import test_usage_refusal_agent_record as m; print('REQUIRED_LEAVES len:', len(m.REQUIRED_LEAVES)); print('codex leaves:', [x for x in m.REQUIRED_LEAVES if x.startswith('codex')])"
    REQUIRED_LEAVES len: 96
    codex leaves: ['codex profile remove', 'codex profile show', 'codex profile validate-default']
    (Note: commit 156d3ed11 replaced the hardcoded count in test_usage_refusal_agent_record.py with structural invariants, so live discovery automatically includes all 3 Codex leaves at 96 without a count edit.)

    $ python3 -m mypy agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py
    agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 3 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The `aw codex` CLI group, shared profile handlers, command-surface declarations, completion wiring, and CLI conformance and boundary guard tests must land together so every CLI conformance suite stays green.

Execute only after human approval and after child `14yif-qoj11` reaches `executed`. All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/42kuw-rib95.jsonl`): `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/completion.py`, `tests/conformance_matrix.py`, `tests/test_codex_cli_surface.py`, `tests/test_completion.py`, `tests/test_exit_vocabulary_boundary.py`, `tests/test_shared_flag_honored.py`, `tests/test_usage_refusal_agent_record.py`, and `.aw/records/plans/pending/20261208-codexrunner-04-42kuw-rib95-register-the-aw-codex-cli-namespace-command-surface-and-shel.ipd.md`. Hard-MUST honesty rule: paste the actual command output for every verification claimed in `V-01`..`V-04`. Commit only scoped changes with `aw commit 42kuw-rib95 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 42kuw-rib95 --actor <agent/model> --message <summary> --apply` after every validation item passes.
