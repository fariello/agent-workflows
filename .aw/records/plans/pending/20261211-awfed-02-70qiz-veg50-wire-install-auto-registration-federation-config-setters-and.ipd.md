---
id: 70qiz-veg50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/70qiz-veg50.jsonl; use `aw show 70qiz-veg50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire install auto-registration, federation config setters, and aw project list and peers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire automatic AW_HOME registry registration into `aw install`, expose federation configuration through `aw install --name` and `aw config` with backend guards, and add the `aw project list` and `aw project peers` command-line interface (CLI) commands for open backlog item `41gun-meg27` (requirements R1.2, R2.1 through R2.3, R3.1, R3.2, and decisions D4, D5, D8(b), D10, and D11). This Implementation Plan Document (IPD) is Order 02 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 01 (`43rup-tad23`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Install auto-registration and `--name` / `--no-register`

- [ ] E-01 Update `agent_workflows/engine.py` (`install_into_repo` / `_install_into_repo_impl`) and `agent_workflows/install_wizard.py` to: (a) accept optional `federation_name: Optional[str] = None` and `register: bool = True` parameters; (b) when `federation_name` is supplied (or explicitly chosen during interactive install, where the wizard may suggest the directory name but always writes the explicit value per D4), validate it via `project_schema.validate_federation_name` and refuse non-`repository` backends with `federation-unsupported-backend:<backend>` (D8(b)) before writing `federation.name` into tracked `project.json`; and (c) after every successful non-dry-run install or update when `register=True`, call `project_registry.register_or_update_project` idempotently with resolved `project_id`, `federation_name` (read from tracked `project.json` if present), `delivery_mode`, `records_backend`, and `enabled_hosts` (R2.1). Catch registry errors (such as unwritable `AW_HOME`), record a warning in the install result naming `aw project attach`, and never fail the install (R2.2).
  - Depends on: none
  - Expected outcome: A fresh `aw install` creates or updates an entry in `AW_HOME/config/registry.json` carrying `federation_name` when configured; `--no-register` skips registry writes; an unwritable `AW_HOME` emits a warning naming `aw project attach` while returning exit 0; and `--name` with `--preset public-target-private-companion` or `--records-backend home` fails closed with `federation-unsupported-backend:<backend>`.
  - Execution state: pending

- [ ] E-02 Add `--name NAME` and `--no-register` flags to the `install` subparser and `_run_install` handler in `agent_workflows/cli.py`, threading both options into `install_wizard` and `engine.install_into_repo` and surfacing any registration warning on stderr/output without turning a successful install non-zero.
  - Depends on: E-01
  - Expected outcome: `aw install --name alpha --yes` writes `federation.name = "alpha"` into tracked `.aw/config/project.json` and registers `alpha` in `registry.json`; `aw install --no-register --yes` installs without writing to `registry.json`.
  - Execution state: pending

### Task group 2: Project federation config setters

- [ ] E-03 Extend `agent_workflows/config.py` and the `aw config` handlers in `agent_workflows/cli.py` to support reading and writing project-scoped federation keys: tracked `.aw/config/project.json` keys `federation.name`, `federation.peers` (via `set`, `add`, `remove`, `get`, `show`), and `federation.ref`, plus machine-local `.aw/config/local.json` keys `federation.paths.<name>` (R1.2, R3.1, R3.2, D11). Enforce D4 (`federation.name` is required before or with `federation.peers`/`federation.ref`, never derived) and D8(b) (refuse writing any tracked `federation` key when `records_backend != "repository"` with `federation-unsupported-backend:<backend>`). When `federation.name` is updated on an installed project, refresh the matching AW_HOME registry entry's `federation_name` (warning-only on registry failure, per R2.2).
  - Depends on: E-01
  - Expected outcome: `aw config set federation.name alpha`, `aw config set federation.peers alpha,beta` (or `aw config add`), `aw config set federation.ref main`, and `aw config set federation.paths.alpha /path/to/alpha` write to the correct tracked (`project.json`) or machine-local (`local.json`) config file, reject invalid names or unsupported backends cleanly, and preserve existing user-level `aw config` keys unchanged.
  - Execution state: pending

### Task group 3: `aw project list` and `aw project peers` CLI verbs

- [ ] E-04 Add `aw project list [--prune]` and `aw project peers [--dir DIR] [--public]` subcommands in `agent_workflows/cli.py` and register both leaves in `agent_workflows/command_surface.py` (D10; no new `aw federation` noun). `aw project list` calls `project_registry.list_registered_projects` (and `prune_registry` only when `--prune` is explicitly passed, per D5) and prints every registered project with `federation_name`, `project_id`, `target_paths`, and per-path existence status in human, `--json`, and `--agent` modes. `aw project peers` calls `federation.resolve_all_peers` for the current project and prints each declared peer with `status` (`resolved` | `unavailable` | `ambiguous-peer`), `root_source` provenance, `ref_name`, `commit_hash`, and `reason` (omitting all absolute paths when `--public` is passed, per D10) in human, `--json`, and `--agent` modes.
  - Depends on: E-02, E-03
  - Expected outcome: `aw project list`, `aw project list --prune`, `aw project peers`, and `aw project peers --public` all work in human, `--json`, and `--agent` formats, omit absolute paths under `--public`, and pass `command_surface` registration checks.
  - Execution state: pending

### Task group 4: Behavioral tests and type check

- [ ] E-05 Author `tests/test_federation_install_and_project_cli.py` covering: fresh `aw install --name` registration into isolated `AW_HOME`; `aw install --no-register`; unwritable `AW_HOME` warning naming `aw project attach` with exit 0 (acceptance step 7); `aw install --name` and `aw config set federation.name` refusal on `--preset public-target-private-companion` and `--records-backend home` with `federation-unsupported-backend:<backend>` (acceptance step 16); `aw config` federation `name`/`peers`/`ref`/`paths` read/write; `aw project list` with existing and deleted paths plus `--prune` (D5); and `aw project peers` across local-binding, registry, sibling-dir, unavailable, and `--public` path-redaction cases (acceptance steps 1 and 8). Run `python3 -m pytest tests/test_federation_install_and_project_cli.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_install_and_project_cli.py` pass with 0 failures and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/engine.py::install_into_repo` is the single shared install pipeline driven by CLI `_run_install`, `_install_all`, and `setup` (D83); wiring registry registration here keeps all install entry points consistent.
- `agent_workflows/cli.py` already owns `aw project status`, `aw project attach`, and `aw project move` under `p_project`; D10 places `list` and `peers` under `aw project` rather than creating a new `aw federation` command family.
- `agent_workflows/command_surface.py` declares all public CLI leaves verified by `tests/tools/leaf_probe.py` and CLI surface tests; new `project list` and `project peers` subcommands must be registered there.
- `agent_workflows/config.py::CONFIG_SCHEMA` manages user-level `AW_CONFIG_DIR/config.json`; project-level `federation.*` keys must route to tracked `project_config_dir(repo) / "project.json"` and machine-local `local.json` via `project_schema.parse_portable_policy` / `parse_local_binding` without polluting user `config.json`.
- `conftest.py` isolates `AW_HOME` for tests; tests must also use isolated temporary directories and `AW_HOME` values so no real user registry is ever touched.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Reliability | `aw install` never calls `project_registry.register_or_update_project`; only `aw project attach` and `aw project move` do (`agent_workflows/cli.py::_run_project_attach`, `_run_project_move`), leaving `AW_HOME/config/registry.json` absent after fresh installs. |
| F-02 | Medium | Low | Usability | No CLI surface sets `federation.name`, `federation.peers`, `federation.ref`, or `federation.paths.<name>` or inspects registered projects and resolved peer status (`aw project list` and `aw project peers`). |
| F-03 | High | Low | Security / Correctness | Without install-time and config-time backend guards, a user could write a `federation` block into a `companion`, `home`, or `repository-untracked` project whose config is not tracked across clones (violating D4 and D8(b)). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: engine.install_into_repo & install_wizard registration + backend guard"] --> E2["E-02: cli.py install --name and --no-register"]
    E1 --> E3["E-03: config.py & cli.py project federation setters"]
    E2 --> E4["E-04: cli.py & command_surface.py aw project list [--prune] & peers [--public]"]
    E3 --> E4
    E4 --> E5["E-05: tests/test_federation_install_and_project_cli.py & mypy"]
```

1. **`agent_workflows/engine.py` and `agent_workflows/install_wizard.py` (Remediation Risk: Low):** Persist explicit `federation.name` under D4/D8(b) guards and register the project in `AW_HOME/config/registry.json` on every successful install/update (warning-only on registry failure).
2. **`agent_workflows/cli.py` (`install`) (Remediation Risk: Low):** Add `--name` and `--no-register` flags and display registration warnings cleanly.
3. **`agent_workflows/config.py` and `agent_workflows/cli.py` (`config`) (Remediation Risk: Low):** Route `federation.name`, `federation.peers`, `federation.ref` to tracked `project.json` (with D4/D8(b) enforcement) and `federation.paths.<name>` to machine-local `local.json`.
4. **`agent_workflows/cli.py` (`project`) and `agent_workflows/command_surface.py` (Remediation Risk: Low):** Add `aw project list [--prune]` and `aw project peers [--public]` with human, `--json`, and `--agent` output.
5. **`tests/test_federation_install_and_project_cli.py` (Remediation Risk: Low):** Add behavioral CLI and install tests covering acceptance steps 1, 7, 8, and 16.

## Deferred / out of scope (with reason)

- Core federation schema, registry fields, peer resolver, and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
- Project-qualified `Item-Dependencies` grammar, checker, lint, and setter: owned by Order 03 (`88nir-mam44`).
  - Carrier: 88nir-mam44
- Orchestrator qualified rows, `aw attention --federation`, runner integration, and docs/spec sync: owned by Orders 04 through 07 (`92zed-meq66`, `46gay-suz87`, `71nib-dif59`, `99boc-jij54`).
  - Carrier: 92zed-meq66

## Scope check

- Over-scope: none. Declared `scope_paths` contain 6 concrete files (within the 8-path `IPD-Z603` bound) dedicated to install registration, federation config setters, and `aw project list|peers`.
- Under-scope: none. Every requirement of R1.2, R2.1 through R2.3, D5 (`--prune`, `--no-register`), D8(b) (install/config refusal), and D10 (`aw project list|peers`) is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_install_and_project_cli.py` with 0 failures.
- `python3 -m pytest -p tests.tools.leaf_probe tests/test_federation_install_and_project_cli.py` verifying declared command leaves `project list` and `project peers` are exercised.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Shell completions (`agent_workflows/completion.py`), `docs/cli-human-guide.md`, and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

No open questions. Backlog `41gun-meg27` requirements R1.2, R2.1 through R2.3, and decisions D4, D5, D8(b), D10, and D11 establish the exact CLI verbs (`aw project list [--prune]`, `aw project peers [--public]`), flags (`--name`, `--no-register`, `--public`), warning behavior on unwritable `AW_HOME`, and backend refusal codes.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_register or unwritable_home or unsupported_backend"` confirming fresh install writes `registry.json` with `federation_name`, `--no-register` writes nothing to `registry.json`, unwritable `AW_HOME` succeeds with exit 0 and warning naming `aw project attach`, and unsupported backends (`public-target-private-companion`, `home`) refuse with `federation-unsupported-backend:<backend>`. Code path: `agent_workflows/engine.py::install_into_repo` and `agent_workflows/install_wizard.py` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "install_cli_flags"` confirming `aw install --name alpha --yes` writes `federation.name` in `.aw/config/project.json` and registers `alpha`, while `aw install --no-register --yes` skips registration. Code path: `agent_workflows/cli.py::_run_install` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "config_federation"` confirming `aw config set/get/add/remove` for `federation.name`, `federation.peers`, `federation.ref`, and `federation.paths.<name>` write to `project.json` and `local.json` respectively, refuse unsupported backends, and keep registry `federation_name` synced. Code path: `agent_workflows/config.py` and `agent_workflows/cli.py::_run_config_set` (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_install_and_project_cli.py -k "project_list or project_peers"` confirming `aw project list`, `aw project list --prune`, `aw project peers`, and `aw project peers --public` (with zero absolute paths in `--public` JSON/text output) pass across human, `--json`, and `--agent` modes. Code path: `agent_workflows/cli.py` (`project list`, `project peers`) and `agent_workflows/command_surface.py` (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_install_and_project_cli.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_install_and_project_cli.py` (created by E-05).
  - Observed evidence:
  - Result: pending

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
