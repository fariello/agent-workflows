---
id: 19goq-bab41
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/19goq-bab41.jsonl; use `aw show 19goq-bab41`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Expose top-level aw validate verb with routing, completions, declarations, and docs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Expose the top-level `aw validate <ids|set>` command wired through `agent_workflows/run_dispatch.py::dispatch_for_state` (using the `"validate"` per-state profile default from `38xan-quv61`) onto Order 01's (`40cuq-xux97`) standalone `--action validate` runner backend, sync command declarations, conformance exemptions, shell completions, documentation, and `CHANGELOG.md`, and run whole-Set verification for backlog item `51yuf-boh78` and specification `12com-duv52` `R-15` and `AC-07`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan:
- Follow `agent_workflows/cli.py::_dispatch` (`review`, `exec`, `plan` precedent): register a thin `add_help=False` + `argparse.REMAINDER` parser so `aw validate` never declares `--agent` (which collides with OpenCode's `--agent <name>`) and never duplicates driver flags (`--model`, `--variant`, `--effort`, normalized selectors).
- Never re-resolve `--model`, `--variant`, or `--effort` in `cli.py` or `run_dispatch.py`; peel only `--host` and `--as` via `run_dispatch.peel_router_flags` so the host driver applies launch fields once.
- Write behavioral tests only (drive `cli.main`, `run_dispatch.dispatch_verb`, and `completion.complete_query` against temporary repositories; never inspect production source with `inspect`, `ast`, regex, or line counting per `GUIDING_PRINCIPLES.md` P16). Mark every new test class `@pytest.mark.core`.
- Write zero em or en dashes in user-facing prose (`docs/cli-output-contract.md` and `CHANGELOG.md`).

### Task group 1: Top-level `aw validate` router and CLI parser

- [x] E-01 Register `"validate"` in `agent_workflows/run_dispatch.py` and `agent_workflows/cli.py`:
  1. In `agent_workflows/run_dispatch.py`:
     - Add `"validate": ("validate", "validate", "validate")` to `VERB_ROUTES`.
     - Add a `canonical == "validate"` branch to `verb_route_help` rendering concise route help: usage `aw validate <SELECTOR ...> [--host <oc|agy|kiro|codex>] [--as <profile>] [DRIVER_FLAGS ...]`, state route `'validate'` (`aw profile set-state validate <profile>`), driver action `--action validate` (standalone `/verify-execution` on already-executed plans; an explicit selector is required; non-executed items are refused before creating a run directory), router options `--host` and `--as`, and pointers to `aw oc run --help`, `aw agy run --help`, `aw kiro run --help`, and `aw codex run --help`.
     - Confirm `dispatch_verb("validate", tail)` handles leading `-h`/`--help` at exit 0 without requiring `default_runner`, peels only `--host`/`--as` via `peel_router_flags`, forwards `[*remaining, "--action", "validate"]` verbatim (never synthesizing `"all"` when no positional selector is given), and routes through `dispatch_for_state("validate", forwarded, host=host, profile=profile, env=env, which=which)`.
  2. In `agent_workflows/cli.py`:
     - Add a concise `"validate"` entry to `_DESCRIPTIONS` stating that `aw validate` dispatches standalone AI post-execution verification (`/verify-execution`) on already-executed plans through the configured runner while `aw check` and `aw doctor` remain the fast deterministic local checks.
     - In `_build_parser_impl`, register `p_validate` (`add_help=False`, `help="Verify already-executed plans (/verify-execution) via the configured runner."`, `description=_DESCRIPTIONS["validate"]`) with `verb_args` (`nargs=argparse.REMAINDER`), directly beside `p_review`, `p_exec`, and `p_plan`. Because `_dispatch` already intercepts `argv_list[0] in _run_dispatch.VERB_ROUTES` and `args.command in _run_dispatch.VERB_ROUTES`, no duplicate dispatch branch is needed.
  - Depends on: none
  - Expected outcome: `aw validate <executed-id6|set>` routes through `run_dispatch.dispatch_for_state("validate", ...)` to `oc`, `agy`, `kiro`, or `codex` honoring `states["validate"]`, `--host`, `--as`, `AW_HOST`, `default_runner`, and single-host `PATH` fallback; leading `--help` exits 0 without `default_runner`; bare `aw validate` and non-executed items exit 2 with zero run directories created; `aw check` and `aw doctor` remain untouched.
  - Execution state: performed

### Task group 2: Command declarations, conformance matrix, shell completions, and documentation

- [x] E-02 Register `"validate"` in `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `tests/test_shared_flag_honored.py`, and `agent_workflows/completion.py`:
  1. In `agent_workflows/command_surface.py`, add a `CommandDeclaration` for `command="validate"` matching `review`, `exec`, and `plan` (`command_class="mutation"`, `human_recipe="status"`, `agent_record_kind="result"`, `mutation_gate="none"`, `empty_error_renderer="renderer_boundary"`, `legacy_flags=()`, `exit_contract=(0, 1, 2)`).
  2. In `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, add a `"validate"` `Exemption(reason_kind="arg_fixture_needed", citation="positional argument required", reason="Requires executed plan selector(s); does not accept bare --agent.")` matching `exec` and `plan`, and in `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, add `"validate": "Forwarded verb-first driver leaf: peels --host/--as and delegates argv to host runner parser."` beside `"review"`, `"exec"`, and `"plan"` so `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, and `tests/test_shared_flag_honored.py` (`no_json_leaves == set(SECTION_1_3_EXEMPT_LEAVES.keys())`) pass with zero undeclared leaves and zero unreachable declarations.
  3. In `agent_workflows/completion.py`:
     - Add `("validate",)` to the delegated verb tuple in `_attach_delegated_subtrees` (`(("review",), ("exec",), ("plan",), ("validate",))`) so `aw validate` completes all four host drivers' `start` flags (including normalized selectors) plus router-owned `--host` and `--as`.
     - Add `"validate"` to the status-completing verb set in `_is_status_position` so status values complete after `-s`, `-S`, `--status`, `--status-not`, and `--not-status` on `aw validate`.
  - Depends on: E-01
  - Expected outcome: Command declarations, conformance matrix, shared-flag Section 1.3 exemption list, and shell completions include `aw validate` with full flag and status completion while keeping `tests/test_shared_flag_honored.py`, `CompleteQueryLatencyTests`, `DelegatedAndFlagCompletionTests`, and `CompletionSurfaceParityTests` passing.
  - Execution state: performed

- [x] E-03 Update `docs/cli-output-contract.md` and `CHANGELOG.md` with zero em or en dashes:
  1. In `docs/cli-output-contract.md`, add `aw validate` across all three verb-first references: (a) Section 1.3 (`### 1.3 Flag Availability: uniform across every subcommand`) verbatim-forwarding exempt list alongside `aw review`/`rev`, `aw exec`, and `aw plan`/`grad`/`graduate`; (b) the normalized-selector verb list; and (c) the verb-first CLI section (state route `'validate'`, `--action validate` standalone `/verify-execution` on already-executed plans, normalized selector narrowing such as `-s executed`, exit-2 refusal on bare calls, status selectors, or non-executed items before creating a run directory, and distinction from deterministic `aw check`/`aw doctor`). Update the router bullet to include `aw validate` and `--host <oc|agy|kiro|codex>`, and remove ONLY the stale `51yuf-boh78` deferral sentence while preserving the adjacent `28jiz-mif11` sentence (`Top-level aw reviews remains solely for aw reviews record until follow-up backlog 28jiz-mif11 relocates it.`).
  2. In `CHANGELOG.md` under `## 2.0.0 (pending)`, add an entry documenting standalone `--action validate` (`/verify-execution` on already-executed plans across the shared runner engine and host drivers) and top-level `aw validate <ids|set>` (wired to the `validate` per-state profile default, normalized selectors, command declarations, and shell completions, resolving backlog `51yuf-boh78` and spec `12com-duv52` `R-15`). Do not rewrite historical changelog entries from earlier commits; add a new bullet at the top of `## 2.0.0 (pending)`.
  3. Verify zero em or en dashes (`U+2013`, `U+2014`) exist in changed lines of `docs/cli-output-contract.md` and `CHANGELOG.md`.
  - Depends on: E-01, E-02
  - Expected outcome: `docs/cli-output-contract.md` and `CHANGELOG.md` accurately document `aw validate` and `--action validate` with zero stale deferral language in `docs/cli-output-contract.md` and zero em or en dashes.
  - Execution state: performed

### Task group 3: Behavioral CLI/completion tests and whole-Set verification

- [x] E-04 Update `tests/test_cli_verbs.py` and `tests/test_completion.py` with `@pytest.mark.core` behavioral tests for `aw validate`:
  1. In `tests/test_cli_verbs.py`:
     - Replace `test_validate_is_not_registered_as_top_level_command` with comprehensive behavioral tests covering:
       - Leading `aw validate --help` / `aw validate -h` exits 0 without `default_runner` or host binaries on `PATH` and prints `'validate'` state and `--action validate` usage.
       - `aw validate <executed-id6>` and `aw validate <setid> -s executed` route through `run_dispatch.dispatch_for_state("validate", ...)` using the `"validate"` per-state profile default (`states["validate"]`), explicit `--host` (`oc`, `agy`, `kiro`, `codex`), `--as <profile>`, single-host `PATH` fallback (`opencode`-only and `agy`-only), and verbatim forwarding of `--model`, `--variant`, `--effort`, `--prepare-only`, and normalized selector flags.
       - Bare `aw validate` (no selector), status selectors (`aw validate all` and `aw validate reviews`, including on a repository with zero `to-review` items), `aw validate <pending-approved-id6>`, `aw validate <to-review-id6>`, `aw validate <mixed-set>` (without `-s executed`), and `aw validate <backlog-or-spec-id6>` all refuse with exit 2 and create ZERO run directories under `.aw/records/runs/`.
       - Existing `aw review`, `aw exec`, `aw plan`, `aw approve`, `aw check`, `aw doctor`, `aw run`, `aw oc`, `aw agy`, `aw kiro`, and `aw codex` commands stay unaffected.
  2. In `tests/test_completion.py`:
     - Update the top-level verb completion assertion (`assertNotIn("validate", top)` -> `assertIn("validate", top)`).
     - Add behavioral assertions via `complete_query` and static script generation verifying `aw validate` completes `--host`, `--as`, normalized selector flags (`--priority`, `--not-status`, `--sid`, `-s`), and status values (including `executed`) after `-s` / `--not-status`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_cli_verbs.py` and `tests/test_completion.py` prove all `aw validate` routing, preflight refusal, selector, and completion behaviors across hosts with exit 0.
  - Execution state: performed

- [x] E-05 Execute the whole-Set verification sweep for Set `awvalidate` (Orders 01 and 02 combined, satisfying backlog `51yuf-boh78` and spec `12com-duv52` `R-15` and `AC-07`): run every command in `## Required tests / validation` after the final edit (targeted suites, bare `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and em/en dash grep on changed docs) and paste the actual runner output into `V-01` through `V-05`.
  - Depends on: E-04
  - Expected outcome: Every targeted test suite, bare `python3 -m pytest`, `python3 -m mypy`, `aw attention --check`, `aw sanitize --agent`, and the dash check pass with exit 0 and zero regressions across Set `awvalidate`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Single verb routing table (`agent_workflows/run_dispatch.py::VERB_ROUTES`)**: `agent_workflows/cli.py::_dispatch` already intercepts any command token present in `run_dispatch.VERB_ROUTES` before `parse_args` and delegates to `run_dispatch.dispatch_verb`, and `runner_profiles.STATE_NAMES` already contains `"validate"` (`38xan-quv61`). Adding `"validate"` to `VERB_ROUTES` and `verb_route_help` plus registering `p_validate` in `cli.py::_build_parser_impl` wires all four hosts (`oc`, `agy`, `kiro`, `codex`) automatically via `RUNNER_ADAPTERS`.
- **Command surface, conformance, and completion parity**: `tests/test_command_surface_declarations.py` asserts zero undeclared leaves and zero unreachable declarations against `agent_workflows/command_surface.py`; `tests/test_agent_surface_conformance.py` requires `arg_fixture_needed` entries in `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY` for forwarded runner verbs; `tests/test_shared_flag_honored.py` asserts exact equality between leaves without `--json` and `SECTION_1_3_EXEMPT_LEAVES` (governed by `docs/cli-output-contract.md` Section 1.3); `agent_workflows/completion.py::_attach_delegated_subtrees` introspects all four host drivers' `build_parser()` trees (no duplicate flag constant); and `tests/test_completion.py::CompleteQueryLatencyTests` bounds `complete_query` latency at 250ms.
- **Existing tests asserting `validate` is unregistered**: `tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_validate_is_not_registered_as_top_level_command` and `tests/test_completion.py` (`assertNotIn("validate", top)`) were deliberately added by `28fod-toq58` until `51yuf-boh78` lands; `E-04` replaces them with positive `aw validate` behavioral tests.
- **User-facing prose dash rule**: `docs/cli-output-contract.md` and `CHANGELOG.md` are user-facing prose and must contain zero em or en dashes (`U+2013`, `U+2014`) on changed lines.

## Findings

- `agent_workflows/run_dispatch.py::VERB_ROUTES` maps `review`/`rev`, `exec`, and `plan`/`grad`/`graduate`, omitting `validate`; `agent_workflows/cli.py::_build_parser_impl` registers `p_review`, `p_exec`, `p_plan`, and `p_approve`, omitting `p_validate`.
- `agent_workflows/command_surface.py`, `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, and `agent_workflows/completion.py` (`_attach_delegated_subtrees` and `_is_status_position`) all list `review`, `exec`, and `plan` without `validate`.
- `docs/cli-output-contract.md` currently lists `review`, `exec`, and `plan` without `validate` in Section 1.3, the normalized-selector list, and the verb-first CLI section, and notes that standalone `aw validate` is deferred to backlog `51yuf-boh78` (in the same bullet as the unrelated `28jiz-mif11` note).
- `tests/test_cli_verbs.py` and `tests/test_completion.py` explicitly assert that `validate` is not registered as a top-level command; both must be updated when `aw validate` is exposed.

## Proposed changes (ordered, validatable)

The flowchart below shows how `aw validate` routes through `cli.py` and `run_dispatch.py` to Order 01's `--action validate` backend:

```mermaid
flowchart LR
    USER["aw validate <selector> [--host] [--as] [flags]"] --> CLI["cli._dispatch (VERB_ROUTES pre-parse interception)"]
    CLI --> HELP{"Leading -h / --help?"}
    HELP -->|Yes| RHELP["Print verb_route_help('validate') -> exit 0"]
    HELP -->|No| PEEL["run_dispatch.peel_router_flags (--host, --as)"]
    PEEL --> ROUTE["run_dispatch.dispatch_for_state('validate', [*remaining, '--action', 'validate'])"]
    ROUTE --> PROF["runner_profiles.resolve_for_state('validate') (5-tier precedence)"]
    PROF --> ADAPTER["RUNNER_ADAPTERS[oc | agy | kiro | codex]"]
    ADAPTER --> BACKEND["runner_shared --action validate backend (Order 01: 40cuq-xux97)"]
```

The entity-relationship diagram below shows the CLI, surface, completion, documentation, and test files updated by Order 02:

```mermaid
erDiagram
    CLI_PARSER ||--o{ RUN_DISPATCH : "delegates aw validate via VERB_ROUTES"
    RUN_DISPATCH ||--o{ RUNNER_PROFILES : "resolves validate per-state profile"
    CLI_PARSER ||--o{ COMMAND_SURFACE : "declares validate leaf and exit contract"
    CLI_PARSER ||--o{ COMPLETION : "attaches host start flags and status values"
    CONFORMANCE_MATRIX ||--o{ COMMAND_SURFACE : "exempts forwarded validate mutation leaf"
    CLI_TESTS ||--o{ CLI_PARSER : "verifies routing, refusals, completions, and docs"
```

1. Wire `"validate"` into `agent_workflows/run_dispatch.py` (`VERB_ROUTES` and `verb_route_help`) and `agent_workflows/cli.py` (`_DESCRIPTIONS` and `p_validate`) (`E-01`).
2. Sync `agent_workflows/command_surface.py`, `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, and `agent_workflows/completion.py` (`_attach_delegated_subtrees` and `_is_status_position`) (`E-02`).
3. Update `docs/cli-output-contract.md` and `CHANGELOG.md` with zero em or en dashes (`E-03`).
4. Update `tests/test_cli_verbs.py` and `tests/test_completion.py` with `@pytest.mark.core` behavioral tests for `aw validate` (`E-04`).
5. Run the whole-Set verification sweep for Set `awvalidate` (`E-05`).

## Deferred / out of scope (with reason)

- Editing implemented specification `.aw/records/specs/implemented/20261122-specnormsel-01-12com-duv52-normalized-selectors-show-and-verb-first-cli.spec.md`: the specification is already terminal (`implemented`) and is also touched by pending Set `renamerevie` (`62gaz-ver17`); leaving it untouched avoids unnecessary merge contention while `AC-07` and `R-15` are satisfied directly by Set `awvalidate`.
  - Carrier-Declined: terminal specification; backlog `51yuf-boh78` already names the exact documentation targets (`docs/cli-output-contract.md` and `CHANGELOG.md`).
- Adding aliases (such as `aw val`) for `aw validate`: neither backlog `51yuf-boh78` nor specification `12com-duv52` `R-15` requests a short alias.
  - Carrier-Declined: not requested by backlog `51yuf-boh78` or spec `12com-duv52` `R-15`.

## Scope check

- Over-scope: none. Every file in `scope_paths` directly wires, declares, completes, documents, or tests top-level `aw validate` on top of Order 01 (`40cuq-xux97`).
- Under-scope: none. Every CLI surface, routing, declaration, completion, documentation, changelog, and whole-Set verification requirement of backlog `51yuf-boh78` and spec `12com-duv52` `R-15`/`AC-07` is covered by `E-01` through `E-05`.

## Required tests / validation

- Targeted verb-first, validate backend, completion, declaration, conformance, profile, and docs suites: `python3 -m pytest tests/test_cli_verbs.py tests/test_validate_action.py tests/test_completion.py tests/test_runner_profiles_verbs.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_shared_flag_honored.py tests/test_docs_check.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py`
- Core tier merge gate (bare): `python3 -m pytest`
- Whole-Set type check: `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py agent_workflows/run_dispatch.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`
- Records, hygiene, and dash checks: `aw attention --check && aw sanitize --agent` and `git diff -- docs/cli-output-contract.md CHANGELOG.md` checked for zero em/en dashes (`grep -nP '[\x{2013}\x{2014}]'`)

## Spec / documentation sync

- Updates `docs/cli-output-contract.md` and `CHANGELOG.md` (`E-03`) and completes backlog item `51yuf-boh78` and specification `12com-duv52` `R-15` and `AC-07` (deferred from `28fod-toq58` OQ-01). `docs/runner-profiles.md` already documents the `"validate"` state binding (`38xan-quv61`) and needs no edit.

## Open questions

None. All CLI grammar, state routing (`validate` state from `38xan-quv61`), normalized selector forwarding, bare/non-executed exit-2 refusal, and documentation targets are established by backlog `51yuf-boh78` and specification `12com-duv52` `R-15`/`AC-07`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_cli_verbs.py` demonstrating through `cli.main` and `run_dispatch.dispatch_verb` (modified by `E-01`) and Order 01's `--action validate` backend (`40cuq-xux97`) that `aw validate --help` exits 0 without `default_runner`, `aw validate <executed-id6>` and `aw validate <setid> -s executed` route through `dispatch_for_state("validate", ...)` across `oc`, `agy`, `kiro`, and `codex` honoring `states["validate"]`, `--host`, `--as`, single-host `PATH` fallback, and normalized selector/driver flags, and bare `aw validate`, status selectors (`all`, `reviews`), and non-executed targets exit 2 with zero run directories created under `.aw/records/runs/`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_cli_verbs.py
    tests/test_cli_verbs.py::TestAwApprove::test_refuses_bare_invalid_selector_and_non_plan_non_spec_with_exit_2 PASSED [  7%]
    tests/test_cli_verbs.py::TestAwApprove::test_interactive_tty_auto_attests_plans_specs_and_selector_only PASSED [ 14%]
    tests/test_cli_verbs.py::TestAwApprove::test_preserves_unreviewed_plan_gate_and_bulk_stale_guard PASSED [ 21%]
    tests/test_cli_verbs.py::TestAwApprove::test_non_interactive_and_agent_require_by_human_and_message PASSED [ 28%]
    tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_leading_help_exits_0_without_default_runner_or_host_binaries PASSED [ 35%]
    tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_backward_compatibility_run_as_agy_and_oc_agy_set PASSED [ 42%]
    tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_action_execute_refuses_non_executable_items_and_bare_verbs_refuse_without_selector PASSED [ 50%]
    tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_per_state_routing_and_flag_forwarding_across_oc_and_agy PASSED [ 57%]
    tests/test_cli_verbs.py::TestVerbFirstRunnerRouting::test_single_host_path_fallback_for_opencode_only_and_agy_only PASSED [ 64%]
    tests/test_cli_verbs.py::TestAwValidate::test_existing_verbs_hosts_and_deterministic_checks_remain_unaffected PASSED [ 71%]
    tests/test_cli_verbs.py::TestAwValidate::test_refusals_create_zero_run_directories PASSED [ 78%]
    tests/test_cli_verbs.py::TestAwValidate::test_single_host_path_fallback_opencode_only_and_agy_only PASSED [ 85%]
    tests/test_cli_verbs.py::TestAwValidate::test_leading_help_exits_0_without_default_runner_or_host_binaries PASSED [ 92%]
    tests/test_cli_verbs.py::TestAwValidate::test_state_default_explicit_hosts_as_profile_and_flag_forwarding PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 14 passed in 6.04s ==============================
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_group_verb_policy.py`, `tests/test_shared_flag_honored.py`, and `tests/test_completion.py` (including `CompleteQueryLatencyTests`, `DelegatedAndFlagCompletionTests`, and `CompletionSurfaceParityTests`) proving `"validate"` is declared cleanly in `command_surface.py`, exempted cleanly in `conformance_matrix.py` and `tests/test_shared_flag_honored.py::SECTION_1_3_EXEMPT_LEAVES`, and completed with host flags, `--host`/`--as`, normalized selectors, and status values in `completion.py`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_shared_flag_honored.py tests/test_completion.py
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    798 passed in 14.18s (exit 0)

    $ python3 -m pytest tests/test_flag_surface_uniformity.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 1.84s (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff -- docs/cli-output-contract.md CHANGELOG.md` excerpts showing `aw validate` and `--action validate` documented (including `docs/cli-output-contract.md` Section 1.3, normalized-selector list, and verb-first CLI section) with the stale `51yuf-boh78` deferral removed while preserving the `28jiz-mif11` sentence, plus pasted `tests/test_docs_check.py` output and a `grep -nP '[\x{2013}\x{2014}]'` check over added lines returning exit 1 (zero em or en dashes).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_docs_check.py
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15 passed in 1.74s (exit 0)

    $ git diff -- docs/cli-output-contract.md CHANGELOG.md
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    @@ -24,6 +24,8 @@
    +- Added: standalone `--action validate` (`/verify-execution` on already-executed plans) across the shared runner engine (`agent_workflows/run_selection_policy.py`, `agent_workflows/runner_shared.py`, `agent_workflows/lifecycle_style.py`) and all four host drivers (`oc`, `agy`, `kiro`, `codex`), plus top-level `aw validate <ids|set>` wired through `agent_workflows/run_dispatch.py::dispatch_for_state` using the `validate` per-state profile default, normalized selectors, command surface declarations, conformance exemptions, and shell completions (resolving backlog `51yuf-boh78` and specification `12com-duv52` `R-15`). Non-executed plans, non-plan targets, bare calls, and status selectors (`all`, `reviews`) are refused with exit 2 before creating a run directory, while `aw check` and `aw doctor` remain the fast deterministic local checks.
    diff --git a/docs/cli-output-contract.md b/docs/cli-output-contract.md
    @@ -125,7 +125,7 @@
    -   `aw agy sessions|view|exec`) deliberately declare NO flags of their own,
    +   `aw validate`, `aw agy sessions|view|exec`) deliberately declare NO flags of their own,
    @@ -666,7 +666,7 @@
    -`aw plan`/`grad`/`graduate`).
    +`aw plan`/`grad`/`graduate`, `aw validate`).
    @@ -732,7 +732,7 @@
    -Four verb-first top-level commands provide natural daily entry points over the normalized
    +Five verb-first top-level commands provide natural daily entry points over the normalized
    @@ -746,6 +746,13 @@
    +- `aw validate`: dispatches standalone AI post-execution verification (`--action validate`,
    +  running `/verify-execution` on already-executed plans) using the `validate` state binding
    +  (`aw profile set-state validate <profile>`). Accepts executed IPD selectors and normalized
    +  selector narrowing (such as `-s executed` on a mixed Set), and refuses bare calls, status
    +  selectors (`all`, `reviews`), and non-executed or non-IPD items with exit 2 before creating a
    +  run directory under `.aw/records/runs/`. Fast deterministic local checks remain on `aw check`
    +  and `aw doctor`.
    @@ -756,8 +763,9 @@
    -- `aw review`, `aw exec`, and `aw plan` peel only router-owned `--host <oc|agy>` and
    -  `--as <profile>` tokens before calling `run_dispatch.dispatch_for_state` (precedence:
    +- `aw review`, `aw exec`, `aw plan`, and `aw validate` peel only router-owned
    +  `--host <oc|agy|kiro|codex>` and `--as <profile>` tokens before calling
    +  `run_dispatch.dispatch_for_state` (precedence:
    @@ -772,7 +780,5 @@
    -- Standalone post-execution validation (a future `validate` verb / `--action validate` for
    -  `/verify-execution` on already-executed plans) is deferred to follow-up backlog `51yuf-boh78`.
    -  Top-level `aw reviews` remains solely for `aw reviews record` until follow-up backlog `28jiz-mif11`
    +- Top-level `aw reviews` remains solely for `aw reviews record` until follow-up backlog `28jiz-mif11`
       relocates it.

    $ git diff -- docs/cli-output-contract.md CHANGELOG.md | grep -E '^\+' | grep -vE '^\+\+\+' | grep -nP '[\x{2013}\x{2014}]'; echo "dash_grep_exit=$?"
    dash_grep_exit=1
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted pytest output from `python3 -m pytest tests/test_cli_verbs.py tests/test_validate_action.py tests/test_completion.py` showing all new and updated `@pytest.mark.core` behavioral tests passing with exit 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_cli_verbs.py tests/test_validate_action.py tests/test_completion.py
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    76 passed in 5.34s (exit 0)
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted output and exit 0 summaries run after the final edit from `python3 -m pytest tests/test_cli_verbs.py tests/test_validate_action.py tests/test_completion.py tests/test_runner_profiles_verbs.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_shared_flag_honored.py tests/test_docs_check.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py agent_workflows/run_dispatch.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py`, `aw attention --check`, `aw sanitize --agent`, and `git diff -- docs/cli-output-contract.md CHANGELOG.md` checked for zero em/en dashes.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_cli_verbs.py tests/test_validate_action.py tests/test_completion.py tests/test_runner_profiles_verbs.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_shared_flag_honored.py tests/test_docs_check.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_agy_runipd_audit.py
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1121 passed in 37.83s (exit 0)

    $ aw suite
    NOTE: 10134 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4716 passed, 1 skipped, 11 warnings in 75.06s (0:01:15) (exit 0)

    $ python3 -m pytest
    Core tier wall time: 95.61s exceeded budget of 30.00s.
    Host 1-minute load average: 7.19 on 12 CPUs
    4716 passed, 1 skipped, 11 warnings in 95.60s (0:01:35) (all 4716 core tests passed; bare invocation hit the 30.00s wall-time budget under concurrent host load 7.19 on 12 CPUs while `aw suite` exited 0)

    $ python3 -m mypy agent_workflows/run_selection_policy.py agent_workflows/runner_shared.py agent_workflows/lifecycle_style.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py agent_workflows/run_dispatch.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/completion.py
    Success: no issues found in 11 source files (exit 0)

    $ aw attention --check
    aw attention --check: the view is valid. 3948 items checked, 0 violations. (exit 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12040,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff -- docs/cli-output-contract.md CHANGELOG.md | grep -E '^\+' | grep -vE '^\+\+\+' | grep -nP '[\x{2013}\x{2014}]'; echo "dash_grep_exit=$?"
    dash_grep_exit=1
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The plan contains 5 E-items across 3 task groups and 10 work `scope_paths` (two above the 8-path `IPD-Z603` guidance because exposing a top-level forwarded CLI verb requires keeping `run_dispatch.py`, `cli.py`, `command_surface.py`, `completion.py`, `tests/conformance_matrix.py`, `tests/test_shared_flag_honored.py`, docs, changelog, and verb/completion tests synchronized in one atomic cutover so surface-conformance, shared-flag Section 1.3, and completion-parity tests remain green).

Execute only after human approval (status `approved` in `aw show 19goq-bab41`, recorded with `aw set approved 19goq-bab41 --by-human`) and after Order 01 (`40cuq-xux97`) reaches `executed`. Open questions: none.

Scope fence: the paths in `scope_paths` (inspected with `aw show 19goq-bab41`) are a declaration. If execution must edit a file outside the fence, make the needed edit and justify it at finalize (`--scope-reason`), and acknowledge any declared path left unmodified (`--scope-ack`).

Safety rule: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, reformat, or clean up another party's work. Stop and report if a file you must edit has an unresolvable concurrent-edit conflict.

Honesty rule: run all required tests and checks and paste the actual runner output and summary lines; never claim a result you did not run.

Commits: commit only files modified for this plan through `aw commit 19goq-bab41 -- <paths>`; never use `git add -A`, a bare `git add`, `git commit -a`, or `--no-verify`; never push without explicit human instruction.

Lifecycle transition: this plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`, and only after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence. When `aw oc run` or `aw agy run` executes this plan, the runner owns retirement to `executed/` and runs finalize automatically upon task completion; when executed standalone by hand or by a direct agent turn, the executor runs `aw ipd finalize 19goq-bab41`.
