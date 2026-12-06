---
id: 28fod-toq58
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/28fod-toq58.jsonl; use `aw show 28fod-toq58`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add verb-first top-level CLI commands (review, exec, plan, approve) and Antigravity dispatch adapter

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Add native `as <profile>` and `runner_profiles.resolve` support to `agent_workflows/agy_runipd.py` (simplifying `agent_workflows/run_dispatch.py::_dispatch_agy` to match `_dispatch_opencode` so both `agy` and `oc` launch through `run_dispatch` with full model and verification profile resolution), expose natural verb-first top-level CLI commands (`aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`) wired to normalized selectors (`45qob-cuk24`) and per-state runner routing (`38xan-quv61`), enable `--action execute` in `agent_workflows/runner_shared.py`, update shell completions, command declarations, conformance exemptions, docs, and `CHANGELOG.md`, and perform whole-Set verification (spec `12com-duv52` R-12 through R-14, R-16, and AC-06; R-15 `aw validate` deferred to backlog `51yuf-boh78`).

## Scope

IN:
1. Add shared `runner_shared.extract_profile_clause` + `ProfileClauseError`, wire native positional `as <profile>` and `runner_profiles.resolve` (`model` and `validate`) into `agent_workflows/agy_runipd.py`, simplify existing `agent_workflows/run_dispatch.py::_dispatch_agy` to forward `list(argv)` directly to `agy_runipd.main` (matching `_dispatch_opencode`), and add behavioral tests in `tests/test_runner_profiles_verbs.py` and `tests/test_agy_runipd_cli.py`.
2. Enable `"execute"` in `agent_workflows/runner_shared.py::ACTION_IMPLEMENTED` (accepting derived `execute` and `orchestrate` in `enforce_requested_action`, updating `tests/test_oc_runipd.py`) and register top-level `review` (alias `rev`), `exec`, `plan` (aliases `grad`, `graduate`), and `approve` (TTY auto-attest vs non-TTY `--by-human --message`) in `agent_workflows/cli.py`, `agent_workflows/run_dispatch.py`, and `agent_workflows/status_set.py` while keeping `aw run`, `aw oc`, `aw agy`, and `aw set` unbroken.
3. Update `agent_workflows/completion.py` (`_attach_delegated_subtrees` and `_is_status_position`), `agent_workflows/command_surface.py`, `tests/conformance_matrix.py` (`MUTATION_EXEMPTION_REGISTRY`), `docs/cli-output-contract.md`, and `CHANGELOG.md`.
4. Add behavioral tests in `tests/test_cli_verbs.py`, extend `tests/test_completion.py`, and run whole-Set verification.

OUT:
- Standalone `--action validate` (`/verify-execution` on executed plans) and top-level `aw validate` (deferred to backlog `51yuf-boh78` per 2026-11-27 maintainer ruling on `OQ-01`).
- Removing `aw oc`, `aw agy`, `aw run`, or `aw set`.
- Relocating `aw reviews record` and retiring top-level `aw reviews` (`28jiz-mif11`).
- `aw show` and `reviews` `command_surface.py` parity (`15vom-fum68`).

## Goal

Give maintainers natural verb-first daily commands (`aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`) that launch on both Antigravity (`agy`) and OpenCode (`oc`) via normalized selectors (`45qob-cuk24`) and per-state runner profiles (`38xan-quv61`), update shell completions, command declarations, docs, and `CHANGELOG.md`, and verify the entire `cliverbs` Set end to end (with standalone `aw validate` / `--action validate` tracked separately in backlog `51yuf-boh78`).

```mermaid
flowchart LR
    CLI["cli._dispatch pre-parse interception (peels --host, --as; handles leading --help)"] --> REV["aw rev / review -> expand_host_review_argv (--action review)"]
    CLI --> EXE["aw exec -> --action execute (ACTION_IMPLEMENTED)"]
    CLI --> GRD["aw plan / grad / graduate -> --action plan"]
    REV --> DISP["run_dispatch.dispatch_for_state (38xan-quv61)"]
    EXE --> DISP
    GRD --> DISP
    DISP --> OC["oc_runipd.main (_dispatch_opencode + as profile)"]
    DISP --> AGY["agy_runipd.main (_dispatch_agy + native as profile)"]
    APP["aw approve (p_approve + dest_prefix=sel_)"] --> GATE["R-16 TTY auto-attest vs non-TTY --by-human + --message"]
    GATE --> SET["status_set.run_set_command (34pis-dup46 bulk-stale + 45tiw-wus51 unreviewed guards)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

Common rules for every E-item in this plan:
- Follow `agent_workflows/cli.py::_dispatch` (`aw run as`/`ipd` and `aw oc review` precedent): forwarded runner verbs register thin `add_help=False` + `argparse.REMAINDER` parsers on `sub` and intercept before `parse_args` in `_dispatch`, so they never declare `--agent` (which collides with OpenCode's `--agent <name>`) and never duplicate driver flags (`--model`, `--variant`, `--effort`, selector flags from `45qob-cuk24`).
- Never re-resolve `--model`, `--variant`, or `--effort` in `cli.py` or `run_dispatch.py`; leave them in the forwarded `tail` so the host driver applies them once (`agent_workflows/run_dispatch.py` rule `"RESOLUTION IS NOT DUPLICATED HERE"`, `38xan-quv61` E-05).
- Write behavioral tests only (drive `cli.main(...)`, `run_dispatch.dispatch_for_state(...)`, `agy_runipd.main(...)`, `completion.complete_query(...)`, or `status_set.run_set_command(...)` against temporary repositories; never inspect production source via `inspect`, `ast`, regex, or substring checks per `GUIDING_PRINCIPLES.md` P16). Mark every new test class `@pytest.mark.core`.
- Write zero em or en dashes in user-facing prose (`docs/`, `CHANGELOG.md`).

### Task group 1: Antigravity native `as <profile>` dispatch, `--action execute`, and top-level runner verbs (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`)

- [x] E-06 Add native positional `as <profile>` and `runner_profiles.resolve` support in `agent_workflows/agy_runipd.py`, simplify `agent_workflows/run_dispatch.py::_dispatch_agy` to delegate `list(argv)` directly (matching `_dispatch_opencode`), and add tests in `tests/test_runner_profiles_verbs.py` and `tests/test_agy_runipd_cli.py` (2026-11-27 maintainer ruling on `OQ-02`, `12com-duv52` R-07 and R-12..R-14):
  1. In `agent_workflows/runner_shared.py`, add `ProfileClauseError(DriverError)` and `extract_profile_clause(argv: Sequence[str], *, host_cmd: str) -> tuple[list[str], str | None]` implementing the exact positional `as <profile>` grammar established by `agent_workflows/oc_runipd.py::extract_profile_clause` (accepting leading `as <profile>` or `start as <profile>`, supporting `--` literal escape, and raising `ProfileClauseError` with `host_cmd` in the usage text on missing, duplicate, or misplaced `as`).
  2. In `agent_workflows/agy_runipd.py`:
     - In `main()`, before the implicit-`start` shim, call `runner_shared.extract_profile_clause(argv, host_cmd="aw agy run")` whenever `argv` is non-empty and `argv[0] not in subcommands or argv[0] == "start"`; print any `ProfileClauseError` to stderr and return exit 2; prepend `"start"` when `not argv and profile_request is not None`; set `args.profile` on the parsed namespace; and refuse `as <profile>` on non-`start` subcommands (`resume`, `status`, `report`, `stop`, `integrate`, `audit`) with exit 2 (mirroring `oc_runipd.main`).
     - In `resolve_verification_decision(args)`, pass `profile=getattr(args, "profile", None)` instead of `profile=None` into `runner_shared.resolve_verification_decision(...)` and update its docstring accordingly.
     - In `initialize_run(args)`, resolve the Antigravity launch profile once before creating any run directory by calling `runner_profiles.load()` and `runner_profiles.resolve(cfg, runner="agy", profile=getattr(args, "profile", None), model=cli_model, validate=verification_flag_tristate(args))` (wrapping `RunnerProfileError` into `DriverError(f"runner profile: {exc}")`). Apply strict precedence `cli_model` (`effective_source = "cli-argument"`) > `resolved.model` (`effective_source = "runner-profile"`) > `agy_models.resolve_agy_default_model()` (`effective_source = model_source`), so CLI `--model` always overrides a profile's model, and set `"no_verify": not bool(resolved.validate)`. Do NOT add a `"launch_profile"` key to `agy_runipd`'s `host_options` dict so `tests/test_runner_shared.py::test_verification_tristate_and_provenance_recording` (`assertNotIn("launch_profile", ...)`) stays passing unchanged.
  3. In `agent_workflows/run_dispatch.py`, simplify the existing `_dispatch_agy(argv: Sequence[str]) -> int` (already registered as `"agy": _dispatch_agy` in `RUNNER_ADAPTERS` since commit `0bac20376`) to forward `list(argv)` directly to `agy_runipd.main(list(argv))` (mirroring `_dispatch_opencode` and removing the interim model-only `as <profile>` shim now that `agy_runipd.main` handles `as <profile>` natively for both `model` and `validate`), keeping `tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter` passing.
  4. In `tests/test_runner_profiles_verbs.py` (created by prerequisite Order 01 `38xan-quv61`), add a test verifying `run_dispatch.dispatch_for_state` and `run_dispatch.dispatch("as", [<agy-profile>, ..., "--prepare-only"])` route through the real `_dispatch_agy` adapter into `agy_runipd.main` preserving both `model` and `no_verify` from the profile (while keeping `38xan-quv61` E-04(d)'s patched-`RUNNER_ADAPTERS` tests intact). In `tests/test_agy_runipd_cli.py`, add a `@pytest.mark.core` test class verifying `agy_runipd.main(["as", <profile>, ..., "--prepare-only"])` freezes the profile's `model` and `no_verify`, CLI `--model` overrides the profile's model, unknown/wrong-runner/misplaced `as` exits 2 before creating a run directory, and `as <profile>` on `resume` exits 2.
  - Depends on: none
  - Expected outcome: `_dispatch_agy` delegates `as <profile>` natively to `agy_runipd.main`, `aw agy run as <profile>` and `aw run as <agy-profile>` / `dispatch_for_state` resolve and freeze both `model` and `validate` on Antigravity, and `tests/test_agy_runipd_cli.py`, `tests/test_runner_profiles_verbs.py`, `tests/test_review_perf_and_agy_defaults.py`, and `tests/test_runner_shared.py` pass cleanly.
  - Execution state: performed

- [x] E-01 Enable `--action execute` in `agent_workflows/runner_shared.py` and register top-level forwarded runner verbs `review` (alias `rev`), `exec`, and `plan` (aliases `grad`, `graduate`) in `agent_workflows/cli.py` and `agent_workflows/run_dispatch.py` (`12com-duv52` R-12 through R-14; `aw validate` omitted and deferred to backlog `51yuf-boh78`):
  1. In `agent_workflows/runner_shared.py`, add `"execute"` to `ACTION_IMPLEMENTED` (`frozenset(("review", "plan", "execute"))`) and update the `illegal` comprehension in `enforce_requested_action` (which currently checks `derived != action` before the `ACTION_IMPLEMENTED` check) so `action == "execute"` accepts `derived in ("execute", "orchestrate")` (allowing `aw exec <set-id>` when an Order-00 orchestrator is in the Set) while refusing `draft`, `to-review`, and non-IPD items with exit 2 before any run directory is created. Update `tests/test_oc_runipd.py::test_action_choices_and_enforcement` to assert the updated `ACTION_IMPLEMENTED` set and legality behavior.
  2. In `agent_workflows/cli.py::_build_parser_impl`, register thin `add_help=False` + `argparse.REMAINDER` top-level parsers for `review` (alias `rev`), `exec`, and `plan` (aliases `grad`, `graduate`) (matching `aw run as`/`ipd` and `aw oc review`, with concise `help=` strings visible in `aw --help` and entries in `agent_workflows/cli.py::_DESCRIPTIONS`). Do NOT register `validate` (deferred to backlog `51yuf-boh78`). Keep all existing `aw run` subcommands (`as`, `ipd`, `init`, `start`, `record`, `verify`, `cancel`, `finalize`) and `aw oc`/`aw agy` commands unchanged.
  3. In `agent_workflows/cli.py::_dispatch` (in the pre-`parse_args` fast-path block beside `aw run` and `aw <host> review`) and a small router helper in `agent_workflows/run_dispatch.py`, intercept `review`/`rev`, `exec`, and `plan`/`grad`/`graduate`:
     - If the tail starts with `-h` or `--help`, print the verb's route help (showing usage, state name, `--host`, `--as`, and pointing to `aw oc run --help` / `aw agy run --help` for full driver and selector flags) and exit 0 without requiring `default_runner` to be configured (matching `run_dispatch._wants_route_help`).
     - Peel ONLY router-owned `--host <val>`/`--host=<val>` and `--as <profile>`/`--as=<profile>` tokens from the tail (refusing missing option values with exit 2); keep all remaining tokens verbatim (selectors, `--model`, `--variant`, `--effort`, `--full-auto`, `--yes`, `--prepare-only`, etc.) so `45qob-cuk24`'s driver `start` parsers receive them untouched.
     - Expand each verb's canonical driver argv before calling `run_dispatch.dispatch_for_state(state, forwarded, host=host, profile=profile)` (`38xan-quv61` E-05): `review`/`rev` calls `expand_host_review_argv(tail)` (state `"review"`, defaulting to `"reviews"` when no positional selector precedes flags and preserving `run_selection_policy.decide_rereview_admission`); `exec` forwards `[*tail, "--action", "execute"]` verbatim (state `"execute"`, requiring an explicit selector rather than synthesizing `"all"`, which would collide with `to-review` plans in `"all"` or risk unintended whole-repo execution); `plan`/`grad`/`graduate` forwards `[*tail, "--action", "plan"]` verbatim (state `"graduate"`, requiring an explicit backlog/spec selector).
  - Depends on: E-06
  - Expected outcome: `aw review`/`rev`, `aw exec`, and `aw plan`/`grad`/`graduate` resolve host/profile via `run_dispatch.dispatch_for_state` across both `agy` and `oc`, forward normalized selector flags and `--model`/`--variant`/`--effort` verbatim without colliding with driver flags, honor `--action execute` without `"not implemented"` errors, print route help on leading `--help`, and leave `aw run`, `aw oc`, and `aw agy` unaffected.
  - Execution state: performed

### Task group 2: Top-level `aw approve` with TTY-vs-agent attestation

- [x] E-02 Register top-level `aw approve` in `agent_workflows/cli.py` and wire it through `agent_workflows/status_set.py` (`12com-duv52` R-16):
  1. In `agent_workflows/cli.py::_build_parser_impl`, register `p_approve` (`parents=[common]`, plus its entry in `agent_workflows/cli.py::_DESCRIPTIONS`) accepting optional positional `targets` (`nargs="*"`), `selectors.add_selector_args(p_approve, dest_prefix="sel_", allow_set_alias=False)` (per `13nor-yaz62` E-09 so selector dests never collide with write dests), `--by-human`, `--message`/`-m`, `--dry-run`, `--yes`/`-y`, `--accept-stale` (`34pis-dup46` E-06), `--allow-open-questions`, `--allow-unreviewed` (`45tiw-wus51` E-02), `--skip-refused`, `--commit`/`--no-commit` (`_add_commit_flags`), and `--dir`.
  2. Enforce `12com-duv52` R-16 attestation BEFORE any write:
     - Determine interactivity via `term.stdin_is_interactive() and not ctx.is_agent and not ctx.is_json`.
     - On an interactive TTY: automatically set `args.by_human = True` (never bypassing `plan_readiness.approval_refusals`, `34pis-dup46` bulk-stale confirmation guard, or `45tiw-wus51` unreviewed-plan gate).
     - On a non-interactive caller or `--agent`/`--json`: require BOTH `args.by_human` AND a non-empty `args.message` (`(args.message or "").strip()`); if either is missing, refuse with exit 2 (emitting a structured `CommandResult(command="approve", status="cannot-run", exit_code=2, ...)` in `--json`/`--agent` mode or a clear stderr message naming `--by-human --message "..."` in human mode) and write zero files.
  3. Target resolution:
     - If neither positional `targets` nor any active selector flag (`selectors.parse_selector_namespace(args, dest_prefix="sel_")`) is given, refuse with exit 2 naming `aw approve <id6|setid> ...` or selector flags (and map invalid selector date/time expressions from `ValueError` to exit 2 naming the offending token per `12com-duv52` R-03).
     - If positional `targets` is empty and a non-empty `SelectorSpec` is given (such as `aw approve -s reviewed --sid <set>`), resolve candidate records across `plans` and `specs` via `selectors`, filter with `selectors.filter_records`, and pass the resolved paths/ids into `status_set.run_set_command(["approved", *resolved_targets], args=args, term=term)` (emitting a clean empty result at exit 0 if zero records match the filter).
     - When positional `targets` are supplied, delegate directly to `status_set.run_set_command(["approved", *args.targets], args=args, term=term)` (which already narrows by `sel_*` per `13nor-yaz62` E-09, supports plans and specs, re-affirms stale plans per `34pis-dup46`, and refuses non-plan/non-spec records such as backlog items with exit 2).
  - Depends on: E-01
  - Expected outcome: Humans can run `aw approve <id6>` or `aw approve -s reviewed --sid <set>` on a TTY to approve or re-affirm plans and specs without typing `--by-human`, while non-interactive/`--agent`/`--json` callers are refused with exit 2 unless both `--by-human` and `--message` are provided; all `status_set` approval, stale, and unreviewed guards stay intact.
  - Execution state: performed

### Task group 3: Completions, declarations, docs, tests, and whole-Set verification

- [x] E-03 Update `agent_workflows/completion.py`, `agent_workflows/command_surface.py`, `tests/conformance_matrix.py`, `docs/cli-output-contract.md`, and `CHANGELOG.md` (`12com-duv52` R-12 through R-14, R-16, and AC-06):
  1. In `agent_workflows/command_surface.py`, add `CommandDeclaration` entries for the four new top-level canonical commands (`review`, `exec`, `plan`, `approve`): the three forwarded runner verbs declare `command_class="mutation"`, `legacy_flags=()`, `exit_contract=(0, 1, 2)` (matching `run as` and `run ipd`); `approve` declares `command_class="mutation"`, `mutation_gate="auth_floor"`, `exit_contract=(0, 1, 2)` (matching `set` / `34pis-dup46` bulk-stale exit 1) with its `legacy_flags`. Do NOT register `validate` (deferred to `51yuf-boh78`) and do NOT duplicate `show` view or `reviews decisions` `command_surface.py` edits already owned by `15vom-fum68` E-03. Note that `tests/test_usage_refusal_agent_record.py::REQUIRED_LEAVES` count does NOT change because `review`/`exec`/`plan` use `argparse.REMAINDER` and `approve` uses optional `targets` (`nargs="*"`).
  2. In `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, add `arg_fixture_needed` exemptions for `review`, `exec`, `plan`, and `approve` matching `run as`, `run ipd`, and `set` so `tests/test_agent_surface_conformance.py` and `tests/test_command_surface_declarations.py` pass cleanly.
  3. In `agent_workflows/completion.py`:
     - Extend `agent_workflows/completion.py::_attach_delegated_subtrees` (alongside the `("run", "as"), ("run", "ipd")` loop) to attach `_get_oc_tree()` and `_get_agy_tree()` (including their `start` subcommand flags, which already carry `45qob-cuk24`'s normalized selectors without any `selectors.SELECTOR_FLAG_SPELLINGS` constant) plus router-owned `--host` and `--as` flags onto `("review",)`, `("exec",)`, and `("plan",)` (aliases `rev`, `grad`, `graduate` share those parser nodes).
     - Extend `agent_workflows/completion.py::_is_status_position` so `review`, `rev`, `exec`, `plan`, `grad`, `graduate`, and `approve` return `"all"` (completing status values after `-s`, `-S`, `--status`, `--status-not`, and `--not-status`).
     - Keep `CompleteQueryLatencyTests` (< 250ms), `DelegatedAndFlagCompletionTests`, and `CompletionSurfaceParityTests` passing, and verify `aw profile` and all seven `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, `artifact`) appear in completions (with `reviews decisions` absent and `reviews record` intact).
  4. Update `docs/cli-output-contract.md` and `CHANGELOG.md` (`## 2.0.0 (pending)`) to document `aw review`/`rev`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`, `aw profile`, `agy` native `as <profile>` dispatch parity (`aw agy run as <profile>`, `aw run as`/`ipd`), and the `aw show` views, noting `aw validate` is deferred to backlog `51yuf-boh78`, `aw reviews record` remains intact until `28jiz-mif11`, and writing zero em or en dashes in user-facing prose.
  - Depends on: E-01, E-02
  - Expected outcome: Shell completions, command declarations, conformance matrix, CLI docs, and `CHANGELOG.md` reflect the verb-first CLI surface (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`), `agy` dispatch parity, `aw profile`, and `aw show` views with zero undeclared leaves, zero unreachable declarations, and zero em or en dashes.
  - Execution state: performed

- [x] E-04 Create `tests/test_cli_verbs.py` (`pytestmark = pytest.mark.core`) and extend `tests/test_completion.py` (`@pytest.mark.core` class) with behavioral tests (`12com-duv52` AC-06):
  1. In `tests/test_cli_verbs.py`, test: (a) `aw rev`/`review`, `aw exec`, and `aw plan`/`grad`/`graduate` routing through `run_dispatch.dispatch_for_state` to BOTH `oc` and `agy` adapters verifying per-state profiles, `--host`/`--as`/`--model`/`--variant`/`--effort` forwarding, leading `--help` exit 0 without `default_runner`, single-host `PATH` fallback for both `opencode`-only and `agy`-only, normalized selector forwarding, `--action execute` accepting approved IPDs + orchestrators while refusing `to-review`/`draft` plans, and bare `aw exec`/`aw plan` refusing without a selector rather than executing `"all"`; (b) `aw approve` interactive TTY auto-attestation for plans, specs, and selector-only `aw approve -s reviewed --sid <set>`, non-interactive/`--agent`/`--json` refusal with exit 2 when `--by-human` or `--message` is missing, approval succeeding with `--by-human --message`, bulk-stale guard (`34pis-dup46`), unreviewed-plan gate (`45tiw-wus51`), and exit-2 refusal on bare `aw approve` or non-plan/non-spec targets; and (c) existing `aw run`, `aw oc`, `aw agy`, and `aw set` backward compatibility (including `aw run as <agy-profile>` reaching `agy_runipd.main` with native profile `model` and `validate` resolution).
  2. In `tests/test_completion.py`, test `complete_query` and static script generation for `review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`, `profile`, and `show` views (including `--host`, `--as`, `--priority`, `--not-status`), while keeping `CompleteQueryLatencyTests`, `DelegatedAndFlagCompletionTests`, and `CompletionSurfaceParityTests` passing.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every new verb-first routing (`oc` and `agy`), attestation, selector, completion, and compatibility path is covered by passing `@pytest.mark.core` behavioral tests.
  - Execution state: performed

- [x] E-05 Execute the whole-Set verification sweep for Set `cliverbs` (`12com-duv52` AC-06, excluding deferred R-15 `aw validate`): run every command in `## Required tests / validation` after the final edit (targeted verb-first, show, profile, selector, completion, declaration, conformance, runner-shared, agy-defaults, and `reviews record` suites; bare core-tier `python3 -m pytest`; `mypy`; `aw attention --check`; and `aw sanitize --agent`) and paste the actual runner output into `V-01..V-06`.
  - Depends on: E-04
  - Expected outcome: Every targeted suite, bare `python3 -m pytest`, `mypy`, `aw attention --check`, and `aw sanitize --agent` pass with exit 0 and zero regressions across Set `cliverbs` and Set `selectors`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **`--action execute` status (`agent_workflows/runner_shared.py::ACTION_CHOICES`, `ACTION_IMPLEMENTED`, `enforce_requested_action`)**: `ACTION_CHOICES = ("review", "plan", "execute")` and `ACTION_IMPLEMENTED = frozenset(("review", "plan"))`; `enforce_requested_action` computes `illegal` with `derived != action` before checking `ACTION_IMPLEMENTED`, and `tests/test_oc_runipd.py::test_action_choices_and_enforcement` pins that `"execute"` currently raises `"not implemented"`. `E-01` enables `"execute"` in `ACTION_IMPLEMENTED`, updates the `illegal` comprehension to allow `derived in ("execute", "orchestrate")` when `action == "execute"`, and updates `tests/test_oc_runipd.py`.
- **No standalone `--action validate` backend exists (deferred to `51yuf-boh78`)**: Neither `runner_shared.py`, `oc_runipd.py`, nor `agy_runipd.py` implements standalone AI `/verify-execution` dispatch on already-`executed` plans (existing `--validate`/`--verify-with` runs an audit step inside an execute run). Per the 2026-11-27 maintainer ruling on `OQ-01`, `aw validate` is omitted from `28fod-toq58` and deferred with `12com-duv52` R-15 to backlog `51yuf-boh78`.
- **Antigravity dispatch adapter (`agent_workflows/run_dispatch.py::_dispatch_agy`, `RUNNER_ADAPTERS`, `agent_workflows/agy_runipd.py::main`, `initialize_run`, `resolve_verification_decision`, `main_prompt`)**: Since commit `0bac20376`, `RUNNER_ADAPTERS` already registers `"agy": _dispatch_agy` (alongside `"oc": _dispatch_opencode`), pinned by `tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter`. However, `_dispatch_agy` currently strips `as <profile>` to pass only `--model` (omitting `validate`), because `agy_runipd.main` has no native `as <profile>` clause yet. Per the 2026-11-27 maintainer ruling on `OQ-02`, `E-06` adds native `as <profile>` + `runner_profiles.resolve` support in `agy_runipd.py` and simplifies `_dispatch_agy` to forward `list(argv)` directly while preserving `tests/test_runner_shared.py::test_verification_tristate_and_provenance_recording`'s assertion that `agy_runipd` `host_options` omits `"launch_profile"`.
- **Pre-`parse_args` forwarding convention (`agent_workflows/cli.py::_dispatch`, `expand_host_review_argv`)**: `aw run as`/`ipd` and `aw oc`/`agy review` register thin `add_help=False` + `argparse.REMAINDER` parsers and intercept in `_dispatch` before `parse_args`, avoiding `--agent` collisions and `REMAINDER` leading-option drops. `45qob-cuk24` registers normalized selectors on the driver `start` parsers, and `38xan-quv61` `run_dispatch.dispatch_for_state` resolves only runner + profile name without touching `--model`/`--variant`/`--effort`.
- **`expand_selectors` `"all"` behavior (`agent_workflows/runner_shared.py::expand_selectors`)**: `"all"` expands `manifest_entry_is_sweepable` (which includes `to-review` plans alongside `approved` plans) for `ipd` only, so `aw exec` and `aw plan`/`grad`/`graduate` must NOT synthesize `"all"` when no positional selector is given (only `aw review`/`rev` defaults to `"reviews"` via `expand_host_review_argv`).
- **`status_set.py` approval gates**: `agent_workflows/status_set.py` auto-attests on interactive TTY for specs only (not plans); `run_set_command` enforces `plan_readiness.approval_refusals`, `34pis-dup46` bulk-stale confirmation (`--accept-stale`, transitive via `15vom-fum68`), and `45tiw-wus51` (now `executed`) unreviewed-plan refusal (`--allow-unreviewed`), and requires at least one positional target unless `aw approve` expands selector-only flags into targets first.
- **Command surface, completion, and conformance tests**: `agent_workflows/completion.py::_attach_delegated_subtrees` (shipped in `d2e6a99cb`) already introspects `oc_runipd.build_parser()` and `agy_runipd.build_parser()` for delegated `REMAINDER` leaves (`45qob-cuk24` E-04 explicitly forbids creating a duplicate `selectors.SELECTOR_FLAG_SPELLINGS` constant); `tests/test_command_surface_declarations.py` asserts zero undeclared leaves and zero unreachable declarations; `tests/test_agent_surface_conformance.py` requires `arg_fixture_needed` exemptions in `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY` for mutation leaves; `tests/test_completion.py::CompleteQueryLatencyTests` bounds `complete_query` at 250ms; `15vom-fum68` E-03 already owns `show` and `reviews` `command_surface.py` parity.
- **Testing convention**: Run `python3 -m pytest` bare (never `-n0`, extra `-q`, or `-p no:randomly`); write behavioral tests only (no source inspection per `GUIDING_PRINCIPLES.md` P16).

## Findings

- `aw validate` (`/verify-execution` on executed plans) has no driver action or dispatch backend in `runner_shared.py`, `oc_runipd.py`, or `agy_runipd.py`; per the 2026-11-27 maintainer ruling (`OQ-01`), `aw validate` is omitted from `28fod-toq58` and deferred to backlog `51yuf-boh78` (`PR-001`, fixed in Round 2).
- Since commit `0bac20376`, `run_dispatch.RUNNER_ADAPTERS` already registers `"agy": _dispatch_agy` with a model-only `as <profile>` shim, while `agy_runipd.py` still lacks native `as <profile>` and `validate` profile resolution; per the 2026-11-27 maintainer ruling (`OQ-02`), `E-06` adds native `as <profile>` + `runner_profiles.resolve` in `agy_runipd.py` and simplifies `_dispatch_agy` to forward `list(argv)` directly (`PR-002`, `PR-011`).
- `--action execute` is currently excluded from `runner_shared.ACTION_IMPLEMENTED` and `enforce_requested_action` checks `derived != action` before `ACTION_IMPLEMENTED`, so `E-01` enables `"execute"` in `ACTION_IMPLEMENTED`, allows `derived in ("execute", "orchestrate")`, and updates `tests/test_oc_runipd.py` (`PR-003`, `PR-012`).
- Verb-first runner commands must use pre-`parse_args` interception + `REMAINDER` forwarding (peeling only `--host` and `--as`) rather than registering selectors or `--agent` in `cli.py` (`PR-004`), and `aw exec`/`aw plan` must not synthesize `"all"` when no positional selector is supplied (`PR-009`).
- `aw approve` needs explicit R-16 TTY-vs-non-TTY `--by-human --message` enforcement and selector-only target expansion before delegating to `status_set.run_set_command` (`PR-005`).
- New top-level commands require `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY` exemptions, `_attach_delegated_subtrees` + `_is_status_position` wiring in `completion.py` (not `selectors.SELECTOR_FLAG_SPELLINGS`, which `45qob-cuk24` E-04 explicitly forbids), and a 2.0.0 `CHANGELOG.md` entry (`PR-006`, `PR-010`, `PR-013`).

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the modules, routers, declarations, and test surfaces changed by this plan:

```mermaid
erDiagram
    CLI_DISPATCH ||--o{ RUN_DISPATCH : "peels --host/--as and calls dispatch_for_state"
    RUN_DISPATCH ||--o{ AGY_RUNIPD : "delegates as <profile> natively via _dispatch_agy"
    RUN_DISPATCH ||--o{ RUNNER_SHARED : "shares extract_profile_clause and ACTION_IMPLEMENTED"
    CLI_DISPATCH ||--o{ STATUS_SET : "enforces R-16 attestation then delegates aw approve"
    CLI_DISPATCH ||--o{ COMPLETION_AND_SURFACE : "attaches delegated subtrees and MUTATION_EXEMPTION_REGISTRY"
    VERB_TESTS ||--o{ CLI_DISPATCH : "verifies oc/agy routing, approve, completions, and Set parity"
```

1. Add shared `extract_profile_clause` in `runner_shared.py`, add native `as <profile>` + `runner_profiles.resolve` support in `agy_runipd.py`, simplify `run_dispatch._dispatch_agy` to forward `list(argv)` directly, and add tests in `tests/test_runner_profiles_verbs.py` and `tests/test_agy_runipd_cli.py` (`E-06`).
2. Enable `"execute"` in `runner_shared.ACTION_IMPLEMENTED` + `enforce_requested_action` (updating `tests/test_oc_runipd.py`) and register pre-`parse_args` forwarded `review`/`rev`, `exec`, and `plan`/`grad`/`graduate` in `cli.py` and `run_dispatch.py` (`E-01`).
3. Register `aw approve` with explicit R-16 TTY-vs-non-TTY `--by-human --message` attestation and selector-only target expansion over `status_set.run_set_command` (`E-02`).
4. Sync `command_surface.py`, `tests/conformance_matrix.py::MUTATION_EXEMPTION_REGISTRY`, `completion.py` (`_attach_delegated_subtrees` and `_is_status_position`), `docs/cli-output-contract.md`, and `CHANGELOG.md` (`E-03`).
5. Add behavioral tests in `tests/test_cli_verbs.py` and `tests/test_completion.py` (`E-04`).
6. Run whole-Set validation across Set `cliverbs` and Set `selectors` (`E-05`).

## Deferred / out of scope (with reason)

- Standalone `--action validate` (`/verify-execution` on already-executed plans) across `runner_shared.py`, `run_selection_policy.py`, `oc_runipd.py`, and `agy_runipd.py` and top-level `aw validate` (spec `12com-duv52` R-15 and the `aw validate` portion of AC-06): omitted from `28fod-toq58` rather than shipping a fail-closed stub, per the 2026-11-27 maintainer ruling on `OQ-01`.
  - Carrier: 51yuf-boh78
- Removing legacy `aw oc ...`, `aw agy ...`, `aw run ...`, or `aw set ...` commands: explicitly out of scope per spec `12com-duv52` (retained as lower-level stable interfaces).
  - Carrier-Declined: explicitly out of scope per spec 12com-duv52 (legacy commands retained as lower-level stable interfaces)
- Relocating/renaming `aw reviews record` and removing top-level `aw reviews` completely before 2.0.0: tracked separately in follow-up backlog `28jiz-mif11` (blocking release `60zop-sep21`; its `45mih-hop53` gate has now executed).
  - Carrier: 28jiz-mif11

## Scope check

- Over-scope: none; covers only the four shipped verb-first commands (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`), native Antigravity `as <profile>` + `_dispatch_agy` parity requested by the maintainer on `OQ-02`, enabling `--action execute` in `runner_shared.py`, completions/declarations/conformance/docs/changelog sync, and whole-Set verification. `aw validate` (`12com-duv52` R-15) was cleanly deferred to backlog `51yuf-boh78`.
- Under-scope: none; all Round 1, Round 2, and Round 3 findings (`PR-001..PR-014`) are fixed in place, `OQ-01` and `OQ-02` are resolved by the maintainer, and every modified module and mirror test/doc/declaration is listed in `scope_paths` in `.aw/records/meta/28fod-toq58.jsonl` (15 work `scope_paths` across 6 focused E-items).

## Required tests / validation

- Targeted verb-first, agy-dispatch, show, profile, selector, completion, and parity suites: `python3 -m pytest tests/test_cli_verbs.py tests/test_show_views.py tests/test_runner_profiles_verbs.py tests/test_review_perf_and_agy_defaults.py tests/test_review_decisions.py tests/test_completion.py tests/test_normalized_selectors.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_shared.py tests/test_status_set.py tests/test_command_surface_declarations.py tests/test_agent_surface_conformance.py tests/test_usage_refusal_agent_record.py tests/test_group_verb_policy.py tests/test_reviews_record_walkthrough_new.py`
- Core tier merge gate (bare): `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/agy_runipd.py agent_workflows/cli.py agent_workflows/run_dispatch.py agent_workflows/runner_shared.py agent_workflows/status_set.py agent_workflows/completion.py agent_workflows/command_surface.py`
- Records and hygiene: `aw attention --check && aw sanitize --agent`

## Spec / documentation sync

- Updates `docs/cli-output-contract.md` and `CHANGELOG.md` (`E-03`) and completes spec `12com-duv52` Sections 2-4 (`R-12`..`R-14`, `R-16`, `AC-06`) across both `agy` and `oc`. Spec `12com-duv52` `R-15` (`aw validate`) and the `aw validate` portion of `AC-06` are deferred to follow-up backlog `51yuf-boh78` per the 2026-11-27 maintainer ruling on `OQ-01`; `docs/cli-output-contract.md` and `CHANGELOG.md` document only the shipped four verb-first commands (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`) and note that `aw validate` is tracked in `51yuf-boh78`. Spec `12com-duv52` (`to-review`) should note this deferral during its own `/spec-review`.

## Open questions

### OQ-01: How should `aw validate` dispatch AI post-execution verification (`/verify-execution`) given that neither `oc_runipd` nor `agy_runipd` currently has a standalone `--action validate` backend?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-001
- Context: Spec `12com-duv52` R-15 and Round 1 `28fod-toq58` E-01 required `aw validate <ids|set>` to dispatch AI post-execution verification (`/verify-execution`) on already-`executed` plans via `run_dispatch.dispatch_for_state`. In the codebase, `agent_workflows/runner_shared.py::ACTION_CHOICES` is `("review", "plan", "execute")` with zero `"validate"` or `"verify"` action; both drivers skip/refuse terminal `executed` plans in normal queue selection and have no standalone `/verify-execution` prompt-builder, session launcher, or evidence capture path.
- Options:
  1. Keep `28fod-toq58` as the thin CLI wrapper (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`), split standalone `--action validate` (`/verify-execution` on executed plans) into a dedicated follow-up plan/backlog item, and omit `aw validate` from `28fod-toq58` rather than shipping a fail-closed stub.
  2. Expand `28fod-toq58` to build full standalone `--action validate` inside `runner_shared.py`, `run_selection_policy.py`, `oc_runipd.py`, and `agy_runipd.py`.
  3. Wire `aw validate <id6>` to one-shot `aw oc prompt` / `aw agy prompt` invoking `/verify-execution <plan-path>`.
- Recommendation: Option 1. Recommendation strength: strong.
- Resolution or deferral rationale: Resolved by maintainer on 2026-11-27 (terminal channel, question `03-28fod-toq58-a1-q-validate-runner-backend`): chose Option 1, splitting standalone `--action validate` (`/verify-execution` on executed plans) and top-level `aw validate` into follow-up backlog `51yuf-boh78`, omitting `aw validate` from `28fod-toq58` rather than shipping a fail-closed stub, and noting the deferral of `12com-duv52` R-15 to `51yuf-boh78`.

### OQ-02: Should Set `cliverbs` add an Antigravity (`agy`) dispatch adapter before or inside `28fod-toq58`, or should `28fod-toq58` ship with OpenCode-only dispatch (refusing resolved `agy` with exit 2) and file a follow-up backlog carrier?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-002
- Context: At Round 1 review, `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS` registered OpenCode (`"oc"`) only, and `agent_workflows/agy_runipd.py` had no `as <profile>` clause (commit `0bac20376` later added a model-only `_dispatch_agy` shim, while `agy_runipd.py` still lacks native `as <profile>` and `validate` resolution). Order 01 `38xan-quv61` handed full native `agy` profile support to `28fod-toq58` (`38xan-quv61` Scope + `OQ-01`).
- Options:
  1. Add native Antigravity `as <profile>` / profile resolution in `agent_workflows/agy_runipd.py` and direct delegation in `agent_workflows/run_dispatch.py::_dispatch_agy` as a prerequisite child plan or expanded into `28fod-toq58`, so verb-first commands launch on both `agy` and `oc` with full profile parity.
  2. Keep `RUNNER_ADAPTERS` OpenCode-only in `28fod-toq58` and track the `agy` dispatch adapter in a follow-up backlog item.
- Recommendation: Option 1. Recommendation strength: strong.
- Resolution or deferral rationale: Resolved by maintainer on 2026-11-27 (terminal channel, question `03-28fod-toq58-a1-q-agy-dispatch-adapter-scope`): chose Option 1 ("Add a prerequisite child plan (or expand 28fod-toq58) for the `agy` dispatch adapter so both `agy` and `oc` work"). Expanded `28fod-toq58` with `E-06`/`V-06` (reusing `agy_runipd.py`'s existing `runner_profiles` import and shared `runner_shared.extract_profile_clause`, and simplifying `_dispatch_agy` to match `_dispatch_opencode`) so `agy` and `oc` ship with full parity without disturbing sibling plans in Set `cliverbs`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted pytest output from `tests/test_cli_verbs.py` and `tests/test_oc_runipd.py` proving `runner_shared.ACTION_IMPLEMENTED` includes `"execute"` (allowing approved IPDs and orchestrators while refusing `to-review`/`draft` plans), `aw rev`/`review`, `aw exec`, and `aw plan`/`grad`/`graduate` route through `run_dispatch.dispatch_for_state` to both `oc` and `agy` with per-state profiles, `--host`/`--as`/`--model`/`--variant`/`--effort`, leading `--help` (exit 0 without `default_runner`), and normalized selectors, bare `aw exec`/`aw plan` refuse without a selector rather than running `"all"`, `aw validate` is not registered, and existing `aw run`, `aw oc`, and `aw agy` commands stay unbroken (`12com-duv52` R-12..R-14, `12com-duv52` AC-06).
  - Observed evidence:
    - `tests/test_oc_runipd.py::ActionEnforcementTests::test_action_choices_and_enforcement` and `tests/test_agy_runipd_cli.py::AgyActionLegalityTests` (`4 passed in 3.25s`, also verified inside the 16-file sweep `996 passed in 35.39s`) confirm `ACTION_IMPLEMENTED == frozenset({"review", "plan", "execute"})`, `enforce_requested_action("execute", ...)` accepts `execute` and `orchestrate` while refusing `to-review`, `draft`, and `plan`, and both drivers' `--action` help text accurately describes all three actions.
    - `tests/test_cli_verbs.py::TestVerbFirstRunnerRouting` (`6 passed`): `test_leading_help_exits_0_without_default_runner_or_host_binaries`, `test_validate_is_not_registered_as_top_level_command`, `test_per_state_routing_and_flag_forwarding_across_oc_and_agy`, `test_single_host_path_fallback_for_opencode_only_and_agy_only`, `test_action_execute_refuses_non_executable_items_and_bare_verbs_refuse_without_selector`, `test_backward_compatibility_run_as_agy_and_oc_agy_set`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted pytest output from `tests/test_cli_verbs.py` and `tests/test_status_set.py` proving `aw approve` auto-attests on an interactive TTY for plans, specs, and selector-only `aw approve -s reviewed --sid <set>`, refuses with exit 2 and zero writes on non-interactive/`--agent`/`--json` calls unless both `--by-human` and non-empty `--message` are provided, refuses bare `aw approve` and non-plan/non-spec targets with exit 2, and preserves `34pis-dup46` bulk-stale and `45tiw-wus51` unreviewed-plan guards (`12com-duv52` R-16, `12com-duv52` AC-06).
  - Observed evidence:
    - `tests/test_cli_verbs.py::TestAwApprove` (`4 passed`): `test_interactive_tty_auto_attests_plans_specs_and_selector_only`, `test_non_interactive_and_agent_require_by_human_and_message`, `test_refuses_bare_invalid_selector_and_non_plan_non_spec_with_exit_2`, `test_preserves_unreviewed_plan_gate_and_bulk_stale_guard`.
    - `tests/test_status_set.py` passed inside the targeted 16-file sweep (`996 passed in 35.39s`, exit 0) and full `aw suite` (`3436 passed, 1 skipped in 57.31s`, exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_completion.py` (including `CompleteQueryLatencyTests`, `DelegatedAndFlagCompletionTests`, and `CompletionSurfaceParityTests`), `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, and `tests/test_group_verb_policy.py`, plus git diff excerpts for `docs/cli-output-contract.md` and `CHANGELOG.md` showing the four new top-level canonical verbs (`review`, `exec`, `plan`, `approve`), `agy` native `as <profile>` dispatch parity, `aw profile`, `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history`, `runs`, `artifact`), deferral of `aw validate` to `51yuf-boh78`, preservation of `aw reviews record` until `28jiz-mif11`, and zero em or en dashes (`12com-duv52` AC-06).
  - Observed evidence:
    - `tests/test_completion.py` (`CompleteQueryLatencyTests::test_representative_query_within_budget`, `DelegatedAndFlagCompletionTests`, `CompletionSurfaceParityTests`, `VerbFirstCompletionTests`), `tests/test_command_surface_declarations.py`, `tests/test_agent_surface_conformance.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_group_verb_policy.py`, `tests/test_shared_flag_honored.py` (`314 passed in 9.90s`), and `tests/test_docs_check.py` (`15 passed in 1.64s`) all exited 0 with zero undeclared leaves, zero unreachable declarations, and zero doc findings.
    - Dash check on git diffs: `docs/cli-output-contract.md: 0 em/en dashes in added lines`, `CHANGELOG.md: 0 em/en dashes in added lines`.
    - `docs/cli-output-contract.md` Section 1.3, Section 16.4, and Section 17 (`## 17. Verb-First Top-Level Commands and Host-Neutral Runner Routing`) and `CHANGELOG.md` (`## 2.0.0 (pending)`) document `aw review`/`rev`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`, `aw profile`, native `agy` `as <profile>` dispatch parity, all seven `aw show` views, deferral of standalone `validate` to `51yuf-boh78`, and preservation of `aw reviews record` until `28jiz-mif11`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted pytest output (with test names and `N passed` summary) from `tests/test_cli_verbs.py` and `tests/test_completion.py` showing all new `@pytest.mark.core` behavioral tests (covering both `oc` and `agy` dispatch) and `CompleteQueryLatencyTests` passing (`12com-duv52` AC-06).
  - Observed evidence:
    - `python3 -m pytest tests/test_cli_verbs.py tests/test_completion.py -v --no-header`: `51 passed in 3.77s` (0 unlisted slow tests).
    - Verbose selected run (`20 passed, 32 deselected in 4.62s`): `TestVerbFirstRunnerRouting::{test_validate_is_not_registered_as_top_level_command, test_backward_compatibility_run_as_agy_and_oc_agy_set, test_action_execute_refuses_non_executable_items_and_bare_verbs_refuse_without_selector, test_per_state_routing_and_flag_forwarding_across_oc_and_agy, test_single_host_path_fallback_for_opencode_only_and_agy_only, test_leading_help_exits_0_without_default_runner_or_host_binaries}`, `TestAwApprove::{test_preserves_unreviewed_plan_gate_and_bulk_stale_guard, test_interactive_tty_auto_attests_plans_specs_and_selector_only, test_refuses_bare_invalid_selector_and_non_plan_non_spec_with_exit_2, test_non_interactive_and_agent_require_by_human_and_message}`, `DelegatedAndFlagCompletionTests` (5 tests), `CompletionSurfaceParityTests::test_both_surfaces_return_the_same_static_candidates`, `VerbFirstCompletionTests::{test_verb_first_router_selector_and_status_completions, test_static_shell_scripts_include_new_verbs_and_views, test_top_level_verbs_profile_and_show_views_in_complete_query}`, and `CompleteQueryLatencyTests::test_representative_query_within_budget`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted runner output after the final edit from every command in `## Required tests / validation` (targeted pytest command, bare `python3 -m pytest`, `mypy`, `aw attention --check`, and `aw sanitize --agent`), all exiting 0 with zero regressions (`12com-duv52` AC-06).
  - Observed evidence:
    - Targeted 16-file pytest command: `996 passed in 35.39s` (0 unlisted slow tests, exit 0).
    - Full core-tier merge gate (`aw suite`): `3436 passed, 1 skipped, 11 warnings in 57.31s` (exit 0).
    - Type check (`python3 -m mypy agent_workflows/agy_runipd.py agent_workflows/cli.py agent_workflows/run_dispatch.py agent_workflows/runner_shared.py agent_workflows/status_set.py agent_workflows/completion.py agent_workflows/command_surface.py`): `Success: no issues found in 7 source files` (exit 0; also clean across all 8 files including `oc_runipd.py`).
    - Records and hygiene: `aw attention --check: the view is valid. 3734 items checked, 0 violations.` (exit 0); `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11328,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: Pasted pytest output from `tests/test_agy_runipd_cli.py`, `tests/test_runner_profiles_verbs.py`, `tests/test_review_perf_and_agy_defaults.py`, and `tests/test_runner_shared.py` proving `run_dispatch.RUNNER_ADAPTERS["agy"]` (`_dispatch_agy`) forwards `list(argv)` directly to `agy_runipd.main`, `agy_runipd.main(["as", <profile>, ..., "--prepare-only"])` freezes the profile's `model` and `no_verify`, CLI `--model` overrides the profile's model, unknown/wrong-runner/misplaced `as` and `as <profile>` on `resume` exit 2 without creating a run directory, and `tests/test_runner_shared.py::test_verification_tristate_and_provenance_recording` stays green (`12com-duv52` R-07, R-12..R-14).
  - Observed evidence:
    - Selected verbose run (`8 passed, 218 deselected in 2.52s`, exit 0): `tests/test_runner_shared.py::VerificationChainFrozenStateTests::test_verification_tristate_and_provenance_recording PASSED`, `tests/test_agy_runipd_cli.py::AgyNativeProfileClauseTests::test_unknown_wrong_runner_misplaced_and_resume_as_exit_2_without_run_dir PASSED`, `tests/test_agy_runipd_cli.py::AgyNativeProfileClauseTests::test_as_profile_freezes_model_and_no_verify_and_cli_model_overrides PASSED`, `tests/test_agy_runipd_cli.py::AgyActionLegalityTests::{test_action_enforcement_rules, test_action_and_type_help_reflect_implemented_capabilities, test_action_vocabulary_and_parser} PASSED`, `tests/test_review_perf_and_agy_defaults.py::test_run_dispatch_defaults_to_agy_and_routes_agy_adapter PASSED`, `tests/test_runner_profiles_verbs.py::TestAgyRealAdapterDispatch::test_dispatch_for_state_and_run_as_preserve_model_and_validate_on_agy PASSED`.
    - All four full test modules also passed inside the targeted 16-file sweep (`996 passed in 35.39s`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: 6 focused E-items across 3 task groups and 15 work `scope_paths` (above the 8-path `IPD-Z603` advisory guidance, well below the 18-item/5-group hard limit). Expanding `28fod-toq58` with `E-06` (native `agy_runipd.py` `as <profile>` + simplified `_dispatch_agy`, per the 2026-11-27 maintainer ruling on `OQ-02`) alongside the four thin CLI verbs and their mandatory command-surface, conformance, completion, test, and changelog mirrors delivers working `agy` + `oc` verb-first dispatch in one mergeable unit without disturbing sibling plans in Set `cliverbs`.

Execute only after human approval (`status: approved` in `.aw/records/meta/28fod-toq58.jsonl`, recorded with `aw set approved 28fod-toq58 --by-human` and inspected with `aw show 28fod-toq58`) is recorded. Prerequisites `executed:38xan-quv61`, `executed:15vom-fum68` (bringing transitive `34pis-dup46`), and `executed:45qob-cuk24` (bringing transitive `13nor-yaz62` and `97dup-pot89`) must have landed on disk; if `run_dispatch.dispatch_for_state` or `completion._attach_delegated_subtrees` are absent at execution time, STOP and report.

Resolved questions: `OQ-01` and `OQ-02` were resolved by the maintainer on 2026-11-27 (`OQ-01`: standalone `--action validate` and `aw validate` omitted and deferred to backlog `51yuf-boh78`; `OQ-02`: Antigravity native `as <profile>` + `_dispatch_agy` parity expanded into `28fod-toq58` as `E-06`/`V-06`); none open.

Scope fence: `.aw/records/meta/28fod-toq58.jsonl` (`scope_paths`, inspected with `aw show 28fod-toq58`) declares this plan's expected change set. If an out-of-scope edit proves necessary, make it and justify it at finalize with `--scope-reason <path>`; acknowledge any declared path left unmodified with `--scope-ack <path>`.

Honesty rule: paste the ACTUAL runner output of every required validation command after your final edit; never claim test, typecheck, or check results you did not run.

Commits and lifecycle: commit only the paths you changed for this plan using `aw commit 28fod-toq58 -- <paths>`; never `git add -A`, bare `git add`, or `git commit -a`, and never push. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when running inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave `aw ipd finalize` to the runner after verification and integration; when executing standalone outside a managed lane, finalize with `aw ipd finalize 28fod-toq58 --actor <agent/model> --message "<summary>" --apply` so the tool moves the plan to `executed/` and refreshes the plans index cleanly.
