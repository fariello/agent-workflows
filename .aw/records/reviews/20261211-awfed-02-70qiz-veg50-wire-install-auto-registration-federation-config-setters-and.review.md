---
subject: 70qiz-veg50
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70qiz-veg50.jsonl; use `aw show 70qiz-veg50`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 70qiz-veg50

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Described backlog `41gun-meg27` as "open" and left `AW_HOME` unexplained on first use | Updated to "backlog item `41gun-meg27`" (status is `graduated`) and explained `AW_HOME` as the agent-workflows user home directory | Matches actual backlog status and Technical Writing Requirement 1 (`PR-004`) |
| `E-01`, `E-02`, `V-01`, `V-02`, `## Project conventions discovered`, `## Proposed changes` | Placed policy writing inside `engine.install_into_repo` and routed flags only through `_run_install` without naming `ProjectPolicy`, `collect_policy_interactive`, `persist_project_policy`, `_install_one`, `_INSTALL_MORE_DISALLOWED_FLAGS`, or `result["warnings"]` | Split policy validation/persistence into `install_wizard.py` (`ProjectPolicy`, `collect_policy_interactive`, `persist_project_policy` failing closed before disk writes) and idempotent registry registration + `"warnings"` list into `engine.install_into_repo`, wired `_install_one` warning output and `_INSTALL_MORE_DISALLOWED_FLAGS`, and refused `--name` on `install all` / multi-repo targets | Matches actual `_run_install -> persist_project_policy -> _install_one -> engine.install_into_repo` architecture (`PR-001`, `PR-005`) |
| `E-03`, `V-03`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Routed `aw config` federation keys without `--dir`, `is_project_federation_key` in `parse_add_args`/`parse_remove_args`/`parse_is_args`, `unset`/`is` handlers, or `resolve_project_context` `physical_classes` lookup | Added `--dir DIR` on `config` subcommands, `is_project_federation_key` recognized in `parse_add_args`/`parse_remove_args`/`parse_is_args`, `unset` and `is` support, `resolve_project_context` `physical_classes[CONFIG_PROJECT]`/`CONFIG_LOCAL` targeting, `validate_federation_ref`, and D4/D8(b) guards | Prevents `unrecognized arguments: --dir`, key-first `aw config add` misparsing, and D8(a) path drift (`PR-002`) |
| `E-04`, `V-04`, `E-05`, `## Findings`, `## Proposed changes`, `## Required tests / validation` | Omitted `--repo` compatibility, `no_project_message` refusal outside a project, `local_ahead_hint` display, full `--public` scrubbing of `candidates` and `reason`, and `tests/test_command_surface_declarations.py` verification | Specified `--dir DIR | --repo DIR`, exit-2 `no_project_message` outside an AW project, `local_ahead_hint` field, full `--public` path scrubbing across `peer_root`, `candidates`, and `reason`, and `tests/test_command_surface_declarations.py` validation | Prevents local absolute path leaks under `--public` and guarantees `command_surface` compliance (`PR-003`) |
| `## Proposed changes` | Included only a `flowchart TD` of E-01..E-05 without an entity-relationship diagram | Added a Mermaid `erDiagram` connecting `INSTALL_CLI`, `INSTALL_WIZARD`, `ENGINE_INSTALL`, `CONFIG_CLI`, `PROJECT_CLI`, `PROJECT_POLICY_FILE`, `LOCAL_BINDING_FILE`, `AW_HOME_REGISTRY`, and `FEDERATION_RESOLVER` | Satisfies Technical Writing Requirement 12(a) (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds public CLI flags (`aw install --name`, `--no-register`), project-scoped `aw config` `federation.*` keys and `--dir`, and two new public CLI leaves (`aw project list [--prune]` and `aw project peers [--public]`) registered in `agent_workflows/command_surface.py`.
2. Yes. Writes machine-local `.aw/config/local.json` bindings (`federation.paths.<name>`), mutates `AW_HOME/config/registry.json`, and implements `--public` path redaction preventing local home-path leaks across human, `--json`, and `--agent` outputs.
3. Yes. Five execution items across four task groups touching five core production modules (`engine.py`, `install_wizard.py`, `config.py`, `cli.py`, `command_surface.py`) plus a new CLI test suite inside the seven-child Set `awfed`.
4. Yes. `scope_paths` is declared in `.aw/records/meta/70qiz-veg50.jsonl` (6 concrete files, unchanged in Round 1).
5. Yes. Auto-deriving `federation.name` under `--yes` violates D4 and breaks existing install tests; failing install on unwritable `AW_HOME` violates R2.2; leaking paths inside `candidates`/`reason` under `--public` violates D10; and missing `command_surface` declarations or breaking `parse_add_args` breaks CLI quality gates.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: backlog `41gun-meg27` (`.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`, requirements R1.2, R2.1-R2.3, R3.1, R3.2, decisions D4, D5, D8(b), D10, D11, acceptance steps 1, 7, 8, 16), `agent_workflows/engine.py` (`install_into_repo` line 9471, `_install_into_repo_impl` lines 9520-9765, `run()` caller line 9979), `agent_workflows/install_wizard.py` (`ProjectPolicy`, `collect_policy_interactive` line 1015, `persist_project_policy` lines 1297-1553), `agent_workflows/cli.py` (`p_install` line 2307, `p_project` lines 5953-6015, `p_config` lines 6157-6330, `_install_one` lines 12790-12870, `_INSTALL_MORE_DISALLOWED_FLAGS` lines 13100-13116, `_run_install` lines 13421-13940, `_run_config_*` lines 16339-16790, `_run_project_*` lines 17906-18070, `project` dispatch lines 29729-29737), `agent_workflows/config.py` (`parse_set_args`/`parse_add_args`/`parse_remove_args` lines 225-310, `get_config_value`/`set_config_value`/`unset_config_value` lines 618-810), `agent_workflows/command_surface.py` (`project status`/`attach`/`move` lines 466-495), `tests/tools/leaf_probe.py` (exists), and `tests/test_command_surface_declarations.py` / `tests/test_cli_quality_gates.py`.
- Found `_run_install`/`persist_project_policy`/`_install_one`/`engine.install_into_repo` architecture split and missing `_INSTALL_MORE_DISALLOWED_FLAGS` + multi-repo `--name` refusal (`PR-001`), missing `aw config --dir` and `parse_add_args`/`parse_remove_args` `CONFIG_SCHEMA` trap (`PR-002`), incomplete `--public` redaction and `project peers` CLI/declaration details (`PR-003`), missing `erDiagram` and stale backlog status wording (`PR-004`), and ambiguous non-interactive `--yes` D4 wizard behavior (`PR-005`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (6 concrete paths in `.aw/records/meta/70qiz-veg50.jsonl`, within the 8-path `IPD-Z603` guideline), `item_dependencies: executed:43rup-tad23`, absence of hardcoded test counts or live-artifact counts, runtime-demonstration reachability of all `V-*` items, `## Deferred / out of scope` carrier subfields (`43rup-tad23`, `88nir-mam44`, `92zed-meq66`), `## Approval and execution gate` execution contract, absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 errors, 0 warnings (2 non-blocking `info` advisories: `IPD-Z602`, `IPD-Z603`).

### Step R3

- Checked (full form):
  - Privacy and local-path leak prevention: `aw project peers --public` scrubs ALL absolute filesystem paths across `peer_root`, `candidates`, and `reason` in human, `--json`, and `--agent` modes (`PR-003`).
  - Input and backend trust boundaries: `federation.name` validated via `validate_federation_name`, `federation.ref` via `validate_federation_ref`, `federation.paths.<name>` checked against `..` traversal, and non-`repository` backends refused before any write (`federation-unsupported-backend:<backend>`) in both `aw install --name` and `aw config set` (`PR-001`, `PR-002`).
  - Non-fatal registry hygiene: unwritable `AW_HOME` never fails `aw install` (R2.2) and never writes outside configured `AW_HOME`; `aw project list --prune` runs only on explicit `--prune` (D5).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: wired D4/D8(b) validation into `install_wizard.collect_policy_interactive`/`persist_project_policy` before any disk writes, wired idempotent `register_or_update_project` and `"warnings"` return into `engine.install_into_repo` surfaced by `_install_one` (`PR-001`), prevented `--yes` from auto-deriving `federation.name` (`PR-005`), and fixed `parse_add_args`/`parse_remove_args`/`parse_is_args` routing via `is_project_federation_key` (`PR-002`).
  - Architecture and operability: reuses Order 01's `project_schema`, `project_registry`, and `federation` primitives, locates `project.json` and `local.json` via `project_context.resolve_project_context` (`physical_classes`, D8(a)), and registers `project list` and `project peers` in `command_surface.py`.
  - Anti-regression and domain invariants: bare `aw config show` and existing user-level `CONFIG_SCHEMA` keys remain unchanged; `aw install --yes` without `--name` creates no `federation` block; `aw install more` rejects `--name` and `--no-register`.
  - Testing and verification: behavioral CLI tests in `tests/test_federation_install_and_project_cli.py`, `tests/test_command_surface_declarations.py`, `tests/tools/leaf_probe.py`, and `python3 -m mypy agent_workflows`.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 6 work `scope_paths`; shell completions, user guide, and normative spec sync are cleanly owned by Order 07 (`99boc-jij54`).

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught the `_run_install -> persist_project_policy -> _install_one -> engine.install_into_repo` split (`PR-001`), missing `aw config --dir` and `parse_add_args` `CONFIG_SCHEMA` bug (`PR-002`), and `candidates`/`reason` path leakage under `--public` (`PR-003`).
  2. **Testing & regression**: added test coverage for `aw install --yes` no-auto-derive (D4), `aw install more --name` / `aw install all --name` refusal, `aw config --dir` and `unset`/`is`, full `--public` redaction, and `tests/test_command_surface_declarations.py`.
  3. **UI / UX**: clear exit-2 `no_project_message` when `aw project peers` runs outside a project, `--dir` and `--repo` consistency on `project peers`, visible `local_ahead_hint`, and coherent `aw config` verb support (`set`/`get`/`show`/`add`/`remove`/`is`/`unset`).
  4. **Architect**: clean separation of policy persistence (`install_wizard.py`) from shared install/registration (`engine.py`) and user config (`CONFIG_SCHEMA`) from project-scoped federation config (`is_project_federation_key`).
  5. **Software engineer**: exact symbol contracts (`ProjectPolicy.federation_name`, `result["warnings"]`, `is_project_federation_key`, `CommandDeclaration`) eliminate guesswork during execution.
  6. **Power user**: `aw config ... --dir <repo>` enables scripted multi-repo federation setup without changing working directories; `aw install all --no-register` works while `aw install all --name` fails safely.
  7. **Novice**: explained `AW_HOME` on first use and added the Mermaid `erDiagram` showing how install, config, registry, and project verbs connect (`PR-004`).
  8. **Stakeholder**: faithfully delivers `41gun-meg27` R1.2, R2.1-R2.3, R3.1, R3.2, D4, D5, D8(b), D10, and D11.

### Step R6

- Checked: evaluated size, conceptual density, and file count (5 E-items across 4 task groups and 6 work `scope_paths`, within the 8-path `IPD-Z603` guideline). `70qiz-veg50` is already Order 02 of the 7-child Set `awfed` and groups the tightly coupled CLI install registration, federation config setters, and `aw project list|peers` inspection verbs. Splitting further would separate the writers from the CLI inspection verbs that test them together.
- Split-Recommended: no

### Step R7

- Checked: Set `awfed` orchestrator `18pup-fuc99` (Order 00), predecessor `43rup-tad23` (Order 01, reviewed in this sweep), and downstream siblings `88nir-mam44` (Order 03), `92zed-meq66` (Order 04), `46gay-suz87` (Order 05), `71nib-dif59` (Order 06), and `99boc-jij54` (Order 07).
- Cross-plan alignment:
  - Consumes `project_schema.validate_federation_name`, `validate_federation_ref`, `check_federation_backend_supported`, `project_registry.register_or_update_project` (with `federation_name`), `list_registered_projects`, `prune_registry`, and `federation.resolve_all_peers` (including `local_ahead_hint`) delivered by reviewed Order 01 (`43rup-tad23`).
  - Sequences cleanly after Order 01 (`item_dependencies: executed:43rup-tad23`) on `install_wizard.py` and ahead of Order 03 (`88nir-mam44`, which depends on `executed:43rup-tad23, executed:70qiz-veg50`) and Order 07 (`99boc-jij54`, which documents and exercises `aw install --name`, `aw config`, `aw project list`, and `aw project peers`).

### Step S5

- Checked: `## Open questions` (`No open questions`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place from verified repository evidence and approved backlog `41gun-meg27` decisions. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, introduced zero new findings or ambiguities, and passed `aw ipd lint --phase review-finalize --agent` (`outcome: clean`, exit 0, 0 errors, 0 warnings). No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | `_run_install -> persist_project_policy -> _install_one -> engine.install_into_repo` wiring, `_INSTALL_MORE_DISALLOWED_FLAGS`, and multi-repo `--name` refusal (R1/R4) | `.aw/records/plans/pending/20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` `E-01`, `E-02`; `agent_workflows/cli.py:12790-12870` (`_install_one`), `13100-13116` (`_INSTALL_MORE_DISALLOWED_FLAGS`), `13421-13940` (`_run_install`); `agent_workflows/install_wizard.py:1297` (`persist_project_policy`); `agent_workflows/engine.py:9471-9765` (`install_into_repo`) | `_run_install` persists `project.json` via `install_wizard.persist_project_policy` BEFORE calling `_install_one` -> `engine.install_into_repo`, and `engine.install_into_repo` currently returns a dict with no `"warnings"` field. `E-01`/`E-02` did not wire `ProjectPolicy.federation_name` into `collect_policy_interactive`/`persist_project_policy`, did not update `_install_one` to forward `register` and print `result["warnings"]`, did not add `--name`/`--no-register` to `_INSTALL_MORE_DISALLOWED_FLAGS`, and did not refuse `--name` on `install all` or multi-repo installs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `V-01`, `V-02`, `## Project conventions discovered`, and `## Proposed changes` to validate/persist `federation.name` in `install_wizard.py` before disk writes, register idempotently and return `result["warnings"]` in `engine.install_into_repo`, surface warnings and forward flags in `_install_one`, add both flags to `_INSTALL_MORE_DISALLOWED_FLAGS`, and reject `--name` on `install all`/multi-repo targets. |
| PR-002 | HIGH | IN-SCOPE | `aw config` missing `--dir`, `parse_add_args`/`parse_remove_args` `CONFIG_SCHEMA` trap, `unset`/`is` coverage, and D8(a) `physical_classes` lookup (R1/R4) | `.aw/records/plans/pending/20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` `E-03`; `agent_workflows/cli.py:6157-6330` (`p_config_*`), `16339-16790` (`_run_config_*`); `agent_workflows/config.py:225-310` (`parse_add_args`, `parse_remove_args`) | `aw config` subcommands lack `--dir`, `parse_add_args`/`parse_remove_args` check `in CONFIG_SCHEMA` (causing key-first `aw config add federation.peers beta` to swap value and variable name because `federation.*` is excluded from `CONFIG_SCHEMA`), `unset`/`is` were omitted for federation keys, and `E-03` used `project_config_dir(repo)` instead of `resolve_project_context`'s `physical_classes` (D8(a)). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `V-03`, `## Project conventions discovered`, and `## Proposed changes` to add `--dir DIR` on `config` subcommands, add `is_project_federation_key` recognized in `parse_add_args`/`parse_remove_args`/`parse_is_args`, support `unset` and `is` on federation keys, locate `project.json`/`local.json` via `resolve_project_context` `physical_classes`, and validate `federation.ref` via `validate_federation_ref`. |
| PR-003 | HIGH | IN-SCOPE | Incomplete `--public` path scrubbing (`candidates`, `reason`), missing `local_ahead_hint`, and `aw project peers` outside-project / `--repo` handling (R3/R4) | `.aw/records/plans/pending/20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` `E-04`, `V-04`; `agent_workflows/cli.py:5953-6015` (`p_project`), `29729-29737`; `agent_workflows/command_surface.py:466-495` | In `aw project peers --public`, dropping only `peer_root` leaves local absolute paths exposed inside `candidates` (on `ambiguous-peer`) and `reason` (e.g. `git -C /path/... fetch origin` or `PathSecurityError`). `E-04` also omitted `local_ahead_hint`, `--repo` compatibility beside `aw project status`, `no_project_message` refusal outside an AW project, and `tests/test_command_surface_declarations.py` verification. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `V-04`, `E-05`, `V-05`, `## Findings`, `## Proposed changes`, and `## Required tests / validation` to scrub absolute paths across `peer_root`, `candidates`, and `reason` under `--public`, surface `local_ahead_hint`, accept `--dir`/`--repo` with `no_project_message` exit 2 outside a project, update `p_project` epilog/dispatch, and run `tests/test_command_surface_declarations.py`. |
| PR-004 | MEDIUM | IN-SCOPE | Missing Mermaid `erDiagram` and stale backlog status / unexplained `AW_HOME` (P) | `.aw/records/plans/pending/20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` `## Goal`, `## Proposed changes`; `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 12(a); `.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md` | `## Proposed changes` connected more than three entities/components with only a `flowchart TD` (no `erDiagram`); `## Goal` called graduated backlog `41gun-meg27` "open" and did not explain `AW_HOME` on first use. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a Mermaid `erDiagram` in `## Proposed changes`, updated `## Goal` to "backlog item `41gun-meg27`", and explained `AW_HOME` on first use. |
| PR-005 | MEDIUM | IN-SCOPE | Unspecified non-interactive `--yes` D4 behavior in `install_wizard` (R2/R4) | `.aw/records/plans/pending/20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` `E-01`, `V-01`; `.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md` D4 | `E-01` mentioned interactive directory-name suggestion without explicitly prohibiting auto-deriving `federation.name` under non-interactive `--yes` when `--name` is omitted, risking a D4 violation and regressions in existing `aw install --yes` tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made explicit in `E-01`, `E-05`, and `V-01` that interactive install defaults to blank if skipped and non-interactive `--yes` without `--name` never auto-derives `federation.name`. |
