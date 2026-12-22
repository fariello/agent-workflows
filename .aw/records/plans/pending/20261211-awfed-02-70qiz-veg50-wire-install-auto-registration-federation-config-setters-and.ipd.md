---
id: 70qiz-veg50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/70qiz-veg50.jsonl; use `aw show 70qiz-veg50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire install auto-registration, federation config setters, and aw project list and peers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire automatic `AW_HOME` (the agent-workflows user home directory) registry registration into `aw install`, expose federation configuration through `aw install --name` and `aw config` with backend guards, and add the `aw project list` and `aw project peers` command-line interface (CLI) commands for backlog item `41gun-meg27` (requirements R1.2, R2.1 through R2.3, R3.1, R3.2, and decisions D4, D5, D8(b), D10, and D11). This Implementation Plan Document (IPD) is Order 02 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 01 (`43rup-tad23`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Install auto-registration and `--name` / `--no-register`

- [x] E-01 Update `agent_workflows/install_wizard.py` (`ProjectPolicy`, `collect_policy_interactive`, `persist_project_policy`) and `agent_workflows/engine.py` (`install_into_repo` / `_install_into_repo_impl`) to wire federation naming and idempotent registry registration: (a) add `federation_name: Optional[str] = None` to `ProjectPolicy` and `explicit_federation_name: Optional[str] = None` to `collect_policy_interactive`; when `explicit_federation_name` is supplied (or entered during an interactive install prompt where the wizard may suggest a kebab-cased directory name and defaults to blank if skipped, never auto-deriving a name under `--yes` per D4), validate it via `project_schema.validate_federation_name` and call `project_schema.check_federation_backend_supported(policy.records_backend)` BEFORE writing any files, failing closed with `InvalidPolicyError("federation-unsupported-backend:<backend> ...")` for any backend other than `repository` (D8(b)); in `persist_project_policy`, write `federation.name` into tracked `project.json` when supplied while preserving any existing `federation` block (from Order 01); (b) add `federation_name: Optional[str] = None` and `register: bool = True` keyword arguments to `engine.install_into_repo` and `_install_into_repo_impl` (handling direct library callers by validating and persisting `federation_name` under the same D4/D8(b) guards if not already written), and add a `"warnings": list[str]` field to the returned result dictionary; and (c) after every successful non-dry-run install or update when `register=True`, resolve the project via `project_context.resolve_project_context(repo_root)` (reading `federation.name` from the resolved `config_project` `project.json` if present) and call `project_registry.register_or_update_project` idempotently with `project_id`, `effective_aw_home`, `federation_name`, `delivery_mode`, `records_backend`, and `enabled_hosts` (R2.1). Catch `ProjectRegistryError` and `OSError` (such as an unwritable `AW_HOME`), append a warning naming `aw project attach` to `result["warnings"]`, and never fail the install (R2.2).
  - Depends on: none
  - Expected outcome: A fresh `aw install` (without `--name`) creates or updates an entry in `AW_HOME/config/registry.json` without auto-deriving `federation.name`; `aw install --name alpha` persists `federation.name = "alpha"` in tracked `project.json` and registers `alpha`; `--no-register` skips registry writes; an unwritable `AW_HOME` records a warning naming `aw project attach` in `result["warnings"]` while returning exit 0; and `--name` with `--preset public-target-private-companion`, `--records-backend home`, or `--records-backend repository-untracked` fails closed before writing files with `federation-unsupported-backend:<backend>`.
  - Execution state: performed

- [x] E-02 Add `--name NAME` and `--no-register` flags to `p_install` in `agent_workflows/cli.py`, add `("name", "--name")` and `("no_register", "--no-register")` to `_INSTALL_MORE_DISALLOWED_FLAGS`, reject `--name` when targeting `install all` or multiple repositories (since D4 requires unique federation names per repository), pass `explicit_federation_name=getattr(args, "name", None)` into `collect_policy_interactive`, and update `_install_one` to forward `federation_name=getattr(args, "name", None)` and `register=not getattr(args, "no_register", False)` to `engine.install_into_repo` and emit every entry in `result.get("warnings", [])` via `term.status("warn", ...)` without turning a successful install non-zero.
  - Depends on: E-01
  - Expected outcome: `aw install --name alpha --yes` writes `federation.name = "alpha"` into tracked `.aw/config/project.json` and registers `alpha` in `registry.json`; `aw install --no-register --yes` installs without writing to `registry.json`; `aw install more --name alpha` and `aw install all --name alpha` fail cleanly; and registration warnings from an unwritable `AW_HOME` print visibly while exiting 0.
  - Execution state: performed

### Task group 2: Project federation config setters

- [x] E-03 Extend `agent_workflows/config.py` and the `aw config` subparsers and handlers (`_run_config_show`, `_run_config_get`, `_run_config_set`, `_run_config_unset`, `_run_config_add`, `_run_config_remove`, `_run_config_is`) in `agent_workflows/cli.py` to support project-scoped federation keys alongside an optional `--dir DIR` flag on those `config` subcommands (resolved via `project_context.resolve_verb_repo_root`): tracked `project.json` keys `federation.name`, `federation.peers` (`set`, `add`, `remove`, `unset`, `is`, `get`, `show`), and `federation.ref` (`set`, `unset`, `get`, `show`), plus machine-local `local.json` keys `federation.paths.<name>` (`set`, `unset`, `get`, `show`) (R1.2, R3.1, R3.2, D11). Add `is_project_federation_key` in `config.py` and recognize it alongside `CONFIG_SCHEMA` in `parse_add_args`, `parse_remove_args`, and `parse_is_args` so both value-first and key-first forms parse cleanly without polluting user `CONFIG_SCHEMA` or bare `aw config show`. Locate `project.json` and `local.json` through `project_context.resolve_project_context` (`physical_classes[CONFIG_PROJECT]` and `physical_classes[CONFIG_LOCAL]`, per D8(a)), enforce D4 (`federation.name` is required before writing `federation.peers` or `federation.ref` and is never derived), validate values via `project_schema.validate_federation_name`, `validate_federation_ref`, and `..`-traversal rejection, and enforce D8(b) via `project_schema.check_federation_backend_supported(ctx.records_backend)` (refusing writes to tracked `federation.*` keys on non-`repository` backends with `federation-unsupported-backend:<backend>`). When `federation.name` is updated on an installed project, refresh the matching `AW_HOME` registry entry's `federation_name` (warning-only on registry failure, per R2.2).
  - Depends on: E-01
  - Expected outcome: `aw config set federation.name alpha`, `aw config set federation.peers alpha,beta`, `aw config add gamma to federation.peers`, `aw config remove gamma from federation.peers`, `aw config is beta in federation.peers`, `aw config set federation.ref main`, `aw config set federation.paths.alpha /path/to/alpha`, and `aw config unset federation.paths.alpha` (with or without `--dir`) write atomically to tracked `project.json` or machine-local `local.json`, reject invalid names, unsafe refs, missing `federation.name`, or unsupported backends cleanly, and preserve existing user-level `aw config` keys and bare `aw config show` output unchanged.
  - Execution state: performed

### Task group 3: `aw project list` and `aw project peers` CLI verbs

- [x] E-04 Add `aw project list [--prune]` and `aw project peers [--dir DIR | --repo DIR] [--public]` subcommands under `p_project` (updating `p_project` epilog and `args.command == "project"` dispatch) in `agent_workflows/cli.py`, and register both leaves (`project list` and `project peers`) as `CommandDeclaration` entries in `agent_workflows/command_surface.py` (D10; no new `aw federation` noun). `aw project list` calls `project_registry.list_registered_projects` (and `prune_registry` only when `--prune` is explicitly passed, per D5) and prints every registered project with `federation_name`, `project_id`, `target_paths`, and per-path existence status in human, `--json`, and `--agent` modes. `aw project peers` resolves the target repo via `project_context.resolve_verb_repo_root` (failing with `no_project_message` and exit 2 outside an AW project), calls `federation.resolve_all_peers`, and prints each declared peer with `name`, `status` (`resolved` | `unavailable` | `ambiguous-peer`), `root_source` provenance, `ref_name`, `commit_hash`, `local_ahead_hint`, and `reason` in human, `--json`, and `--agent` modes. When `--public` is passed, scrub ALL absolute filesystem paths from output: omit `peer_root`, redact raw paths in `candidates`, and sanitize any local absolute path inside `reason` across human, `--json`, and `--agent` modes (D10).
  - Depends on: E-02, E-03
  - Expected outcome: `aw project list`, `aw project list --prune`, `aw project peers`, and `aw project peers --public` all work in human, `--json`, and `--agent` formats, emit zero absolute paths anywhere in `--public` output (including `candidates` and `reason`), and pass `command_surface` declaration and `leaf_probe` checks.
  - Execution state: performed

### Task group 4: Behavioral tests and type check

- [x] E-05 Author `tests/test_federation_install_and_project_cli.py` covering: fresh `aw install --name` registration into isolated `AW_HOME` and fresh `aw install --yes` without `--name` confirming no auto-derived `federation.name` (D4); `aw install --no-register`; `aw install more --name` and `aw install all --name` refusal; unwritable `AW_HOME` warning naming `aw project attach` with exit 0 (acceptance step 7); `aw install --name` and `aw config set federation.name` refusal on `--preset public-target-private-companion` and `--records-backend home` with `federation-unsupported-backend:<backend>` (acceptance step 16); `aw config` federation `name`/`peers`/`ref`/`paths` read/write (`set`, `get`, `show`, `add`, `remove`, `is`, `unset`, `--dir`) plus D4 missing-name refusal and registry sync; `aw project list` with existing and deleted paths plus `--prune` (D5); and `aw project peers` across local-binding, registry, sibling-dir, unavailable, `ambiguous-peer`, `local_ahead_hint`, and `--public` path-redaction (confirming zero absolute paths across `peer_root`, `candidates`, and `reason`) in human, `--json`, and `--agent` modes (acceptance steps 1 and 8). Run `python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_install_and_project_cli.py` and `tests/test_command_surface_declarations.py` pass with 0 failures and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/cli.py::_run_install` collects and persists policy via `install_wizard.collect_policy_interactive` and `install_wizard.persist_project_policy` BEFORE calling `_install_one` -> `agent_workflows/engine.py::install_into_repo` (the shared install pipeline driven by `_install_one`, `_install_all`, `setup`, and `engine.run()`, D83); `install_wizard.py` must validate D4/D8(b) and write `federation.name` before disk writes, while `engine.install_into_repo` handles idempotent `register_or_update_project` and returns a `"warnings"` list surfaced by `_install_one`.
- `agent_workflows/cli.py` already owns `aw project status`, `aw project attach`, and `aw project move` under `p_project` (with `--repo` on `status`/`attach` and dispatch at `args.command == "project"`); D10 places `list` and `peers` under `aw project` rather than creating a new `aw federation` command family.
- `agent_workflows/command_surface.py` declares all public CLI leaves as `CommandDeclaration` entries verified by `tests/test_command_surface_declarations.py` and `tests/tools/leaf_probe.py`; new `project list` and `project peers` subcommands must be registered there.
- `agent_workflows/config.py::CONFIG_SCHEMA` manages user-level `AW_CONFIG_DIR/config.json`, and `parse_add_args` / `parse_remove_args` inspect `CONFIG_SCHEMA` to distinguish value-first from key-first syntax; project-level `federation.*` keys must be recognized via `is_project_federation_key` and routed to `resolve_project_context`'s `physical_classes[CONFIG_PROJECT]` (`project.json`) and `physical_classes[CONFIG_LOCAL]` (`local.json`) via `project_schema.parse_portable_policy` / `parse_local_binding` without polluting user `config.json`.
- `conftest.py` isolates `AW_HOME` for tests; tests must also use isolated temporary directories and `AW_HOME` values so no real user registry is ever touched.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability | `aw install` never calls `project_registry.register_or_update_project`; only `aw project attach` and `aw project move` do (`agent_workflows/cli.py::_run_project_attach`, `_run_project_move`), leaving `AW_HOME/config/registry.json` absent after fresh installs. |
| F-02 | Medium | Low | Usability | No CLI surface sets `federation.name`, `federation.peers`, `federation.ref`, or `federation.paths.<name>` (including `--dir` targeting and `add`/`remove`/`is`/`unset`) or inspects registered projects and resolved peer status (`aw project list` and `aw project peers`). |
| F-03 | High | Low | Security / Correctness | Without install-time and config-time backend guards, a user could write a `federation` block into a `companion`, `home`, or `repository-untracked` project whose config is not tracked across clones (violating D4 and D8(b)), and `aw project peers --public` must redact local paths across `peer_root`, `candidates`, and `reason`. |

## Proposed changes (ordered, validatable)

### Install, config, and project CLI entities and flow

```mermaid
erDiagram
    INSTALL_CLI ||--|| INSTALL_WIZARD : collects_policy
    INSTALL_WIZARD ||--|| PROJECT_POLICY_FILE : writes_federation_name
    INSTALL_CLI ||--|| ENGINE_INSTALL : runs_shared_pipeline
    ENGINE_INSTALL ||--o| AW_HOME_REGISTRY : registers_project
    CONFIG_CLI ||--|| PROJECT_POLICY_FILE : edits_tracked_keys
    CONFIG_CLI ||--|| LOCAL_BINDING_FILE : edits_local_paths
    CONFIG_CLI ||--o| AW_HOME_REGISTRY : syncs_federation_name
    PROJECT_CLI ||--|| AW_HOME_REGISTRY : lists_or_prunes
    PROJECT_CLI ||--|| FEDERATION_RESOLVER : resolves_peers
```

```mermaid
flowchart TD
    E1["E-01: install_wizard D4/D8(b) policy + engine.install_into_repo registration & warnings"] --> E2["E-02: cli.py install --name, --no-register, _install_one warnings"]
    E1 --> E3["E-03: config.py & cli.py project federation setters (--dir, D4/D8(b), registry sync)"]
    E2 --> E4["E-04: cli.py & command_surface.py aw project list [--prune] & peers [--public]"]
    E3 --> E4
    E4 --> E5["E-05: tests/test_federation_install_and_project_cli.py, command_surface, & mypy"]
```

1. **`agent_workflows/install_wizard.py` and `agent_workflows/engine.py` (Remediation Risk: Low):** Validate and persist explicit `federation.name` under D4/D8(b) guards before writing files, register the project idempotently in `AW_HOME/config/registry.json` on every successful non-dry-run install/update, and return non-fatal registry warnings naming `aw project attach` in `result["warnings"]`.
2. **`agent_workflows/cli.py` (`install`) (Remediation Risk: Low):** Add `--name` and `--no-register` flags, add both to `_INSTALL_MORE_DISALLOWED_FLAGS`, reject `--name` on `install all`/multi-repo, thread both through `collect_policy_interactive` and `_install_one`, and emit `result["warnings"]`.
3. **`agent_workflows/config.py` and `agent_workflows/cli.py` (`config`) (Remediation Risk: Low):** Add `--dir` and `is_project_federation_key` routing `federation.name`, `federation.peers`, `federation.ref` to tracked `project.json` (with D4/D8(b) enforcement and registry sync) and `federation.paths.<name>` to machine-local `local.json`.
4. **`agent_workflows/cli.py` (`project`) and `agent_workflows/command_surface.py` (Remediation Risk: Low):** Add `aw project list [--prune]` and `aw project peers [--dir DIR | --repo DIR] [--public]` with human, `--json`, and `--agent` output and full `--public` path redaction across `peer_root`, `candidates`, and `reason`.
5. **`tests/test_federation_install_and_project_cli.py` (Remediation Risk: Low):** Add behavioral CLI and install tests covering acceptance steps 1, 7, 8, and 16.

## Deferred / out of scope (with reason)

- Core federation schema, registry fields, peer resolver, and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
  - Carrier-Evidence: .aw/records/plans/executed/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md
- Project-qualified `Item-Dependencies` grammar, checker, lint, and setter: owned by Order 03 (`88nir-mam44`).
  - Carrier: 88nir-mam44
- Orchestrator qualified rows, `aw attention --federation`, runner integration, and docs/spec sync: owned by Orders 04 through 07 (`92zed-meq66`, `46gay-suz87`, `71nib-dif59`, `99boc-jij54`).
  - Carrier: 92zed-meq66

## Scope check

- Over-scope: none. Declared `scope_paths` contain 6 concrete files (within the 8-path `IPD-Z603` bound) dedicated to install registration, federation config setters, and `aw project list|peers`.
- Under-scope: none. Every requirement of R1.2, R2.1 through R2.3, D5 (`--prune`, `--no-register`), D8(b) (install/config refusal), and D10 (`aw project list|peers`) is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py` with 0 failures.
- `python3 -m pytest -p tests.tools.leaf_probe tests/test_federation_install_and_project_cli.py` verifying declared command leaves `project list` and `project peers` are exercised.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Shell completions (`agent_workflows/completion.py`), `docs/cli-human-guide.md`, and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No open questions. Backlog `41gun-meg27` requirements R1.2, R2.1 through R2.3, and decisions D4, D5, D8(b), D10, and D11 establish the exact CLI verbs (`aw project list [--prune]`, `aw project peers [--public]`), flags (`--name`, `--no-register`, `--public`), warning behavior on unwritable `AW_HOME`, and backend refusal codes.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_register or unwritable_home or unsupported_backend"` confirming fresh install writes `registry.json` with `federation_name` (and does NOT auto-derive `federation.name` under `--yes`), `--no-register` writes nothing to `registry.json`, unwritable `AW_HOME` succeeds with exit 0 and warning naming `aw project attach`, and unsupported backends (`public-target-private-companion`, `home`, `repository-untracked`) fail closed before writing files with `federation-unsupported-backend:<backend>`. Code path: `agent_workflows/install_wizard.py::collect_policy_interactive`, `persist_project_policy`, and `agent_workflows/engine.py::install_into_repo` (updated by E-01).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_register or unwritable_home or unsupported_backend"
    ....                                                                     [100%]
    NOTE: 5 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 3.61s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_cli_flags"` confirming `aw install --name alpha --yes` writes `federation.name` in `.aw/config/project.json` and registers `alpha`, `aw install --no-register --yes` skips registration, `aw install more --name alpha` and `aw install all --name alpha` fail cleanly, and `_install_one` surfaces registration warnings without failing the install. Code path: `agent_workflows/cli.py::p_install`, `_INSTALL_MORE_DISALLOWED_FLAGS`, `_run_install`, and `_install_one` (updated by E-02).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_cli_flags"
    ..                                                                       [100%]
    NOTE: 7 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed in 3.38s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "config_federation"` confirming `aw config set/get/show/add/remove/is/unset` (with and without `--dir`) for `federation.name`, `federation.peers`, `federation.ref`, and `federation.paths.<name>` write to `project.json` and `local.json` respectively, refuse missing `federation.name` (D4) and unsupported backends (D8(b)), keep registry `federation_name` synced, and leave user-level `config.json` and bare `aw config show` untouched. Code path: `agent_workflows/config.py` and `agent_workflows/cli.py::_run_config_*` (updated by E-03).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_install_and_project_cli.py -k "config_federation"
    .                                                                        [100%]
    NOTE: 8 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1 passed in 4.20s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py -k "project_list or project_peers or command_surface"` (and `python3 -m pytest -p tests.tools.leaf_probe tests/test_federation_install_and_project_cli.py`) confirming `aw project list`, `aw project list --prune`, `aw project peers`, and `aw project peers --public` (with zero absolute paths anywhere in `--public` human/JSON/agent output including `peer_root`, `candidates`, and `reason`, plus `local_ahead_hint`) pass across human, `--json`, and `--agent` modes. Code path: `agent_workflows/cli.py` (`project list`, `project peers`) and `agent_workflows/command_surface.py` (updated by E-04).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py -k "project_list or project_peers or command_surface"
    ....                                                                     [100%]
    NOTE: 7 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 3.17s

    $ python3 -m pytest -p tests.tools.leaf_probe tests/test_federation_install_and_project_cli.py
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ================================== Leaf probe ==================================
    Leaf probe: 10/254 declared leaves driven (3.9%)
    Missing leaves (244): __complete, adopt, agy clean-sessions, agy integrate, agy profile add, agy profile default, agy profile list, agy profile remove, agy profile show, agy profile validate-default, agy prompt, agy review, agy runipd, agy sessions, agy view ... (+229 more)
    9 passed in 3.34s
    ```
    Confirmed driven leaves from `--leaf-probe-out` include both `project list` and `project peers` (`['config add', 'config get', 'config is', 'config remove', 'config set', 'config show', 'config unset', 'install', 'project list', 'project peers']`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_install_and_project_cli.py` (created by E-05).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_install_and_project_cli.py tests/test_command_surface_declarations.py
    ...........                                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 3.44s

    $ python3 -m mypy agent_workflows
    agent_workflows/cli.py:1382: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1484: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1508: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1514: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1574: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 252 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 70qiz-veg50 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/config.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, and `tests/test_federation_install_and_project_cli.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 70qiz-veg50 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 70qiz-veg50 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
