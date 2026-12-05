---
id: lgh4yc
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/lgh4yc.jsonl; use `aw show lgh4yc`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add opt-in artifact ID enablement preflight, mixed-format rehearsal, and docs/spec sync

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Enabling the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1) issuance on an existing repository (the repository policy key `artifact_ids.issuance_mode` names the two modes: `"id6"` mints legacy six-character base36 IDs and `"id10"` mints the current format) needs an explicit, fail-closed preflight and pause flow, an end-to-end mixed-format rehearsal proving zero damage to legacy records and append-only logs, and synchronized naming/metadata specs and CLI documentation (spec `2aqq1c` R6).

## Scope

Implement the opt-in enablement preflight, stale-preview refusal, explicit apply, and pause-issuance path in `agent_workflows/migrations/artifact_ids.py` and `agent_workflows/cli.py` (keeping `agent_workflows/migrations/chain.py`'s mandatory `MIGRATIONS` chain untouched or adding at most a separate read-only opt-in helper); rehearse the full mixed-format transition in an isolated repository fixture in `tests/test_artifact_id_transition.py`; and synchronize `agent_workflows/cli.py` help text/`_COMMAND_SUMMARY`, `.aw/QUICKSTART.md` (NOT `.aw/system/workflows/migrate/migrate.md`, which is the unrelated `/migrate` migration-planning workflow), `.aw/records/specs/implemented/20260817-6pw6h5-01-6pw6h5-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`, and `.aw/records/specs/implemented/20260730-oho30q-01-oho30q-agents-artifact-organization.spec.md` with spec `2aqq1c` (8 work files). Replaces superseded `1k9mzr` with clean `scope_paths` and `executed:s2hrcv` dependency. EXCLUDES core readers (`k4c3jb`), dual-format checks/lint/runners/consumer modules (`a7amz0`..`2rijnq`), allocator/config/mnemonic helpers (`ffuujj`), spec/backlog/plan creators (`rk33e8`), and remaining minters/`check.setid-mnemonic` (`s2hrcv`).

## Goal

Provide an explicit, fail-closed opt-in enablement and pause flow for `MNCuVCu-CuVCuMN` issuance without altering bare `aw migrate`, prove mixed-format compatibility end-to-end in an isolated repository rehearsal, and align all affected `agent-workflows` specifications and CLI documentation with spec `2aqq1c` (spec `2aqq1c` R6, AC-6).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Opt-in enablement, mixed-format rehearsal, and docs sync

- [ ] E-01 Implement `agent_workflows/migrations/artifact_ids.py` and wire `aw migrate artifact-ids` into `agent_workflows/cli.py` (keeping `agent_workflows/migrations/chain.py`'s mandatory `MIGRATIONS` and `CURRENT_METADATA_SCHEMA` untouched) (spec `2aqq1c` R6.1-R6.4, AC-6):
  - Keep bare `aw migrate` (`cli.py::_run_migrate_bare`) strictly non-destructive and backwards-compatible: NEVER add `artifact-ids` to `chain.MIGRATIONS` or bump `CURRENT_METADATA_SCHEMA` (so `chain.require_current_schema` never refuses non-opted-in repos, bare `aw migrate` never silently flips `artifact_ids.issuance_mode` to `"id10"`, and `tests/test_migrate_cli.py` `"nothing to migrate"` assertions stay green). Leave `chain.py` unmodified (acknowledged with `--scope-ack` at finalize) unless a separate read-only opt-in helper outside `MIGRATIONS` is needed.
  - Provide `aw migrate artifact-ids` defaulting to preview/dry-run (`--preview` / `--dry-run`), with explicit `--apply` to enable `.aw/config/project.json` `artifact_ids.issuance_mode = "id10"` and `--pause` to revert `artifact_ids.issuance_mode = "id6"` (preserving dual-format reads of already-issued `MNCuVCu-CuVCuMN` artifacts), supporting human, `--agent`, and `--json` output. Put `--preview`/`--dry-run`, `--apply`, and `--pause` in one mutually exclusive group on the `artifact-ids` subparser with their OWN `dest` names, and read only those dests: the group-level `--dry-run`/`--apply` on `p_migrate_group` (`cli.py` ~6050-6066, dests `migrate_dry_run`/`migrate_apply`) must never enable issuance, so `aw migrate --apply artifact-ids` stays a preview. Add the `artifact-ids` choice to the `migrate_sub` subparsers (`cli.py` ~6080) and a `mig_sub == "artifact-ids"` branch to the `args.command == "migrate"` dispatch (`cli.py` ~23106-23113). Register the shared `--commit`/`--no-commit` flags (`cli.py::_add_commit_flags`) and, on a successful `--apply`/`--pause` that changed the file, offer a path-scoped commit of `.aw/config/project.json` only (non-interactive no-op unless `--commit`), matching the other records-mutating verbs.
  - Declare the new leaf (CONTRIBUTING.md "Adding a CLI command" step 3): add a `CommandDeclaration(command="migrate artifact-ids", command_class="mutation", human_recipe="preview", agent_record_kind="result", mutation_gate="confirmation", empty_error_renderer="renderer_boundary", legacy_flags=(...every flag the leaf accepts...), exit_contract=(0, 1, 2))` to `COMMAND_INVENTORY` in `agent_workflows/command_surface.py`, modeled on the `migrate metadata` entry (~line 866). Without it `tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves` fails. `agent_workflows/command_surface.py` is outside the logged `scope_paths`; justify it at commit/finalize with `--scope-reason agent_workflows/command_surface.py=<why>`. Route output through `select_output(args)` and `get_renderer(context)` with a populated `CommandResult` (never bare `print`), the same as `_run_migrate_metadata`. Exit 0 on a clean preview or a performed or idempotent `--apply`/`--pause`, 1 on a prerequisite or stale-token refusal, and 2 on usage errors (for example `--apply` without `--preview-token`).
  - Read and validate the mode only through the Order 13 (`ffuujj`) helpers `config.ARTIFACT_IDS_POLICY_KEY`, `config.ARTIFACT_ID_ISSUANCE_MODES`, and `config.get_artifact_id_issuance_mode` (do not re-parse the key). When the stored value is malformed, the preview reports both the raw value and the effective mode `id6` that the helper falls back to, `--apply` replaces it with `"id10"`, and `--pause` replaces it with `"id6"`.
  - Check prerequisites fail-closed in preflight. These gate `--apply` and the preview report; `--pause` checks only (4) and (5), because reverting to `id6` is the safe direction and must stay available when readiness checks fail. (1) Dual-format reader and allocator readiness, checked BEHAVIORALLY rather than by `hasattr`, so the check fails when a reader is broken: `artifact_core.is_valid_artifact_id("43bim-tox82")` returns `True`, `artifact_naming.identity_parts` resolves the id from a sample current-format filename such as `20261204-gamma-01-43bim-tox82-x.ipd.md`, and `callable(artifact_core.allocate_and_create)` and `callable(artifact_naming.validate_mnemonic_set_id)` hold (all defined by Orders 01 `k4c3jb` and 13 `ffuujj`). Tests inject a failure with `monkeypatch`. (2) No pending legacy `.agents/` layout (`m0001_discover._compute_layout_stage_needed` / `engine.detect_split_brain_layout`). (3) `chain.read_metadata_schema` at `>= CURRENT_METADATA_SCHEMA` with no pending `m0001` (`chain.pending_migrations` empty). (4) `.aw/config/project.json` (resolved the way `chain._resolve_project_json` resolves it) is readable, parses as a JSON object, and is writable; a missing file counts as an empty object and is created on apply. (5) Worktree and lock safety: reuse the same-package condition helpers `m0001_preflight._check_worktree` (refuses a linked worktree, so the committed policy is changed from the main checkout) and `m0001_preflight._check_integration_lock` (refuses while a publish to `main` holds `integration.lock`), always with `force=False`/`force_worktree=False`. Do NOT call the whole `check_preflight`: its UNCOMMITTED and LANES conditions guard a record rewrite that this toggle does not perform (dual-format readers make a lane's pre-enable `id6` records safe), and they would refuse routinely in a checkout with active runner lanes. Because those helpers' failure strings advise `--force`/`--force-worktree`, which this leaf does not accept, report the condition name and detail with this leaf's own remedy text.
  - Compute a deterministic preview fingerprint/token (`--preview-token <digest>`) over preflight inputs (`metadata_schema`, current raw `artifact_ids.issuance_mode`, `project.json` SHA-256, layout state, reader readiness) so `--apply --preview-token <stale>` refuses fail-closed without modifying `.aw/config/project.json` if repo state drifted after preview. `--apply` REQUIRES `--preview-token` (usage error, exit 2, when absent): without it there is no previewed state to compare against, and spec `2aqq1c` R6.3 requires refusal when state changed after preview. `--pause` takes no token.
  - Close the check-then-write race: acquire the Order 13 allocation lock `artifact_core.artifact_allocation_lock(repo_root)` (bounded non-blocking poll; never `blocking=True`) BEFORE recomputing the token and re-running prerequisites for `--apply`, and hold it through the write, so a concurrent `--apply`/`--pause` or a concurrent `allocate_and_create` never sees a half-applied mode. A lock-wait timeout (`artifact_core.ArtifactIdAllocationError`) is a refusal (exit 1) that leaves `project.json` unchanged.
  - Write `.aw/config/project.json` atomically following `chain.write_metadata_schema` (`chain.py:166-198`: `tempfile.mkstemp` in the same directory, `fsync`, `os.replace`), changing only `artifact_ids.issuance_mode` and preserving every other top-level key, nested key under `artifact_ids`, and key order. Make repeat `--apply` / `--pause` idempotent no-ops that write nothing (byte-identical `project.json`) and say so, and explicitly report in preflight that zero legacy records or append-only history logs will be rewritten.
  - Depends on: none
  - Expected outcome: Repositories can preview with a verifiable fingerprint, fail closed on unmet prerequisites or stale preview tokens, explicitly enable `id10`, idempotently re-run, and safely pause back to `id6` while bare `aw migrate` never enables `id10`.
  - Execution state: pending

- [ ] E-02 Add end-to-end mixed-format rehearsal tests in `tests/test_artifact_id_transition.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering spec `2aqq1c` R6.1-R6.4, AC-6, and whole-Set cross-IPD verification:
  - Drive every command in-process (the `tests/test_migrate_cli.py::_run_cli_inproc` pattern, with an isolated `AW_HOME`/`HOME`), seed fixtures with the existing helpers (`tests/test_migrate_cli.py::_init_git_repo`, `_seed_legacy_aw_repo`, `_seed_legacy_agents_repo`, `_tree_sha256`, or `tests/record_builder.py`) and real `aw ... new --apply` creator commands rather than hand-written metadata logs, and keep the module inside the core-tier budget (one shared seeded repository copied per test with `shutil.copytree`, no per-test `aw install`).
  - Seed an isolated git repository containing legacy six-character plans, specs, backlog items, reviews, releases, prompts, research reports, dependencies, and append-only `meta/<id6>.jsonl` logs, recording SHA-256 digests of every legacy file and log with `_tree_sha256` (which ignores `.git/` and `.aw/state/`, so the `.aw/state/index.db` cache that `aw index rebuild` rewrites is not compared).
  - Verify preflight refuses enablement, exits 1, and leaves `project.json` byte-identical for EACH prerequisite separately: `metadata_schema < 2` (or a pending `m0001`), a legacy `.agents/` layout, a `project.json` that is not a JSON object, an unwritable `project.json` (skip on root or Windows), a reader readiness check made to fail through `monkeypatch`, running from a linked worktree (`git worktree add`), a held `integration.lock`, a missing `--preview-token` (usage error, exit 2), and a stale `--preview-token` (edit `project.json` after the preview). Confirm bare `aw migrate` and `aw migrate --apply artifact-ids` (group-level `--apply`) leave `artifact_ids.issuance_mode` unchanged and mutate zero files.
  - Verify the malformed-value fallback (AC-6): with `artifact_ids.issuance_mode` set to an unknown string, a new artifact still mints a six-character id, a warning is printed, and the preview reports the effective mode `id6`.
  - Verify preview/abort before any `id10` issuance leaves the repository SHA-256 byte-identical.
  - Explicitly enable `id10` via `aw migrate artifact-ids --apply --preview-token <token from the preview>` and verify that other `project.json` keys survive unchanged and that a repeat `--apply` is a byte-identical no-op. Then create new `MNCuVCu-CuVCuMN` artifacts with the real creators (`aw specs new` with a mnemonic `--set`, `aw ipd scaffold`, `aw backlog new`, `aw releases new`, `aw prompts new`, `aw research new`, each with `--apply`), assert each minted id matches `artifact_core.is_valid_id10`, and verify `aw find <id>`, `aw show <id>`, `aw check`, `aw attention`, and `aw index rebuild` all exit 0 and name the new ids, while every legacy record and `meta/<id6>.jsonl` log remains SHA-256 byte-identical.
  - Pause issuance back to `id6` via `aw migrate artifact-ids --pause` and verify a repeat `--pause` is a no-op. Create another artifact and confirm it gets a six-character id. Confirm every already-issued `MNCuVCu-CuVCuMN` artifact remains readable, checkable, and resolvable across `aw find`, `aw show`, `aw check`, `aw attention`, and `aw index rebuild`, and that a non-mnemonic `--set` (for example an id-shaped one) is still refused after the pause (spec `2aqq1c` R6.4: mnemonic `<setid>` enforcement stays active).
  - Cover the new CLI leaf: `aw migrate artifact-ids --agent` and `--json` emit a terminal `result` record whose `exit` matches the process exit code, and `aw migrate --help` lists `artifact-ids`.
  - Depends on: E-01
  - Expected outcome: Full mixed-format transition, prerequisite/stale-preview refusal, bare-migrate non-enablement, byte-identical legacy preservation, rebuild, and pause safety are proven deterministically in `tests/test_artifact_id_transition.py`.
  - Execution state: pending

- [ ] E-03 Synchronize CLI help, quickstart docs, and standing specifications with spec `2aqq1c` (keeping all user-facing prose and help text free of em/en dashes per `AGENTS.md`) (spec `2aqq1c` R6, AC-6):
  - Update `agent_workflows/cli.py` (`_COMMAND_SUMMARY["migrate"]`, `_COMMAND_SUMMARY["migrate artifact-ids"]`, the `p_migrate_group` help string at ~6050 that currently lists only `metadata` and `layout`, and `aw migrate artifact-ids --help`) and `.aw/QUICKSTART.md` to explain opt-in `MNCuVCu-CuVCuMN` enablement, prerequisite checks, stale-preview refusal, and pausing issuance. Do NOT edit `.aw/system/workflows/migrate/migrate.md` (that file is the unrelated generic `/migrate` migration-planning workflow).
  - `.aw/QUICKSTART.md` is an installer-emitted copy of `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` (byte-identical today; `engine.collect_scaffold_members` ~7721 emits it and `placement_switch.py` ~1523 removes the file on uninstall only when its bytes equal the template). Make the same text change in `_QUICKSTART_TEMPLATE` so the two stay byte-identical and newly installed repositories get the documentation. `agent_workflows/engine.py` is outside the logged `scope_paths`; justify it with `--scope-reason agent_workflows/engine.py=<why>`. Do not edit `_AGENT_QUICKSTART_TEMPLATE` or `.aw/AGENT_QUICKSTART.md`: their "six-character identifier" wording stays accurate until issuance is enabled, which this plan does not do.
  - Update `.aw/records/specs/implemented/20260817-6pw6h5-01-6pw6h5-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`, and `.aw/records/specs/implemented/20260730-oho30q-01-oho30q-agents-artifact-organization.spec.md` with aligned cross-references to spec `2aqq1c` for dual-format artifact IDs and mnemonic `<setid>` rules. Follow each spec's existing dated-amendment convention (`AMENDED YYYY-MM-DD (IPD lgh4yc): ...`) and do not rewrite or delete superseded text, so the historical contract stays readable. At minimum amend these passages, which state the six-character-only rule today:
    - `6pw6h5`: the `<id6>` filename-slot definition (~line 55, "the stable 6-char base36 id") and the standalone-singleton `<setid>` rule (~lines 40-42, "the item's own `<id6>` is the setid"), which spec `2aqq1c` replaces for post-cutover artifacts.
    - `4sd62s`: the `id6` glossary row (~line 30) and the path-validation rule that every path calculation full-matches `artifact_core.ID6_RE` (~line 548), which becomes the dual-format `is_valid_artifact_id` full match with the same `\A...\Z` traversal protection.
    - `oho30q`: `OQ5` (~line 252, "`<id6>` length/alphabet final choice").
  - Spec `2lcqno` (`.aw/records/specs/implemented/20260910-2lcqno-01-2lcqno-setid-shared-topic-label-and-type-scoped-resolution.spec.md`, which spec `2aqq1c` also "Extends") states at ~lines 189-193 that `aw specs new` "takes no `--set` at all" and that a standalone spec's setid is its own id6; Order 14 (`rk33e8`) makes both false. Add the same kind of dated amendment there. This path is outside the logged `scope_paths`; justify it with `--scope-reason` (see the execution contract).
  - Depends on: E-02
  - Expected outcome: CLI help, `.aw/QUICKSTART.md` (byte-identical to `engine._QUICKSTART_TEMPLATE`), and the four standing naming/organization/metadata/setid specs (`6pw6h5`, `4sd62s`, `oho30q`, `2lcqno`) accurately match the implemented behavior with zero em/en dashes in user-facing text.
  - Execution state: pending

- [ ] E-04 Re-derive and run all Set `artifact-ids` test suites (every `tests/test_artifact_id*.py`, which by then holds the per-child modules authored by Orders 01 and 05-16, `tests/test_mnemonic_setids.py`, `tests/test_migrate_cli.py`, and `tests/test_migrations_chain.py`) plus the regression modules this plan's own edits can break (`tests/test_command_surface_declarations.py`, `tests/test_exit_contract_conformance.py`, `tests/test_agent_surface_conformance.py -k migrate`, `tests/test_cutover_log_defects_four.py`, `tests/test_installer_scaffold_preview_parity.py`, and `tests/test_config.py`), and run `aw check`, confirming zero drift on the live repository (spec `2aqq1c` AC-6). List the re-derived modules with `ls tests/test_artifact_id*.py` and compare against the 13 child plans' `scope_paths` so a missing module is noticed rather than silently skipped by the glob.
  - Depends on: E-03
  - Expected outcome: Every Set `artifact-ids` and migration test module and live `aw check` pass cleanly with zero regressions.
  - Execution state: pending

- [ ] E-05 Run static, leak, hook, and full core-suite verification across all modified and new files: scoped `ruff check` and `ruff format --check` on the Python files in `scope_paths` plus `agent_workflows/command_surface.py` and `agent_workflows/engine.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, `pre-commit run --files ...`, and bare `python3 -m pytest` (spec `2aqq1c` AC-6).
  - Depends on: E-04
  - Expected outcome: All static checks, leak checks, pre-commit hooks, and the core pytest suite pass cleanly within budget.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Bare `aw migrate` (`agent_workflows/cli.py::_run_migrate_bare`) runs pending layout and `chain.pending_migrations` upgrades by default and prints `"nothing to migrate"` when v2 is stamped (`tests/test_migrate_cli.py::test_bare_migrate_case5_migrated_repo_prints_nothing_to_migrate`); opt-in `artifact-ids` MUST stay outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA`.
- `agent_workflows/migrations/chain.py` owns `CURRENT_METADATA_SCHEMA = 2`, `read_metadata_schema`, `write_metadata_schema`, `require_current_schema`, `MIGRATIONS`, and `pending_migrations`; preflight and locking patterns live in `agent_workflows/migrations/m0001_preflight.py`, `agent_workflows/ipd_lifecycle.py::checkout_control_root`, and `agent_workflows/platform_lock.py`.
- `.aw/system/workflows/migrate/migrate.md` is the generic `/migrate` migration-planning workflow, NOT CLI documentation for `aw migrate`; user-facing `aw migrate` docs live in `agent_workflows/cli.py` and `.aw/QUICKSTART.md`.
- Spec `4sd62s` lives under `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`; modifying `.spec.md` files under a runner requires `--ack-spec-edits` (`tests/test_spec_edit_ack_gate.py`, spec `1g4i1t`).
- Every CLI parser leaf needs a `CommandDeclaration` in `agent_workflows/command_surface.py::COMMAND_INVENTORY` (CONTRIBUTING.md "Adding a CLI command"; guard `tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves`). The `migrate metadata` entry (~line 866) is the model for a previewed, confirmed mutation leaf.
- `.aw/QUICKSTART.md` is emitted from `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` and must stay byte-identical to it, because uninstall (`agent_workflows/placement_switch.py` ~1515-1535) deletes the file only on an exact byte match.
- Order 13 (`ffuujj`) supplies the policy reader `config.get_artifact_id_issuance_mode` (key `artifact_ids`, default and malformed-value fallback `id6`) and the cross-worktree allocation lock `artifact_core.artifact_allocation_lock`. It adds no setter, so this plan owns the only writer of `artifact_ids.issuance_mode`.
- User-facing prose and CLI help must contain zero em or en dashes (`AGENTS.md`).

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Bare `aw migrate` auto-applies `chain.MIGRATIONS` and prints `"nothing to migrate"` when v2 is stamped | `agent_workflows/cli.py::_run_migrate_bare`, `agent_workflows/migrations/chain.py::MIGRATIONS`, `tests/test_migrate_cli.py` | Keep `artifact-ids` strictly outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA`; require explicit `aw migrate artifact-ids --apply` |
| `.aw/system/workflows/migrate/migrate.md` is the generic `/migrate` planning skill, not `aw migrate` CLI docs | `.aw/system/workflows/migrate/migrate.md`, `.aw/QUICKSTART.md`, `agent_workflows/cli.py::_COMMAND_SUMMARY` | Do not edit `.aw/system/workflows/migrate/migrate.md`; document `aw migrate artifact-ids` in `cli.py` help/`_COMMAND_SUMMARY` and `.aw/QUICKSTART.md` |
| Spec `4sd62s` lives in `specs/implemented/` | `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` | Target the `implemented/` path directly in `scope_paths` and `E-03` |
| A new parser leaf without a declaration fails the undeclared-leaf guard | `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`migrate metadata` ~866), `tests/test_command_surface_declarations.py` | E-01 adds the `migrate artifact-ids` declaration; `command_surface.py` is justified via `--scope-reason` |
| `.aw/QUICKSTART.md` is an installer copy of `engine._QUICKSTART_TEMPLATE` | `agent_workflows/engine.py` ~6599 and ~7721, `agent_workflows/placement_switch.py` ~1515-1535 | E-03 edits both so new installs get the docs and uninstall still recognizes the file |
| Group-level `--apply`/`--dry-run` on `aw migrate` use dests `migrate_apply`/`migrate_dry_run` | `agent_workflows/cli.py` ~6050-6066 | The leaf reads only its own dests, so `aw migrate --apply artifact-ids` cannot enable issuance |
| Spec `2lcqno` says `aw specs new` takes no `--set` and a standalone spec's setid is its id6 | `.aw/records/specs/implemented/20260910-2lcqno-01-2lcqno-setid-shared-topic-label-and-type-scoped-resolution.spec.md` ~189-193 | Order 14 (`rk33e8`) makes this false; E-03 adds a dated amendment |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["migrations/artifact_ids.py + cli.py: preview token, preflight checks, explicit --apply, --pause"] --> B["tests/test_artifact_id_transition.py: mixed-format repo rehearsal + SHA-256 preservation + pause"]
    B --> C["cli.py help + .aw/QUICKSTART.md + 3 implemented specs: docs and contract sync"]
    C --> D["Whole-Set verification: all artifact-id/migration tests + aw check + mypy + ruff + leaks + core pytest"]
```

1. Implement `agent_workflows/migrations/artifact_ids.py` (preflight, stale-preview token refusal, atomic `.aw/config/project.json` toggle, idempotent apply/pause) and wire `aw migrate artifact-ids` into `agent_workflows/cli.py` without touching `chain.MIGRATIONS`.
2. Add end-to-end mixed-format rehearsal tests in `tests/test_artifact_id_transition.py`.
3. Synchronize `cli.py` help/`_COMMAND_SUMMARY`, `.aw/QUICKSTART.md` with `engine._QUICKSTART_TEMPLATE`, and the four `specs/implemented/` naming/organization/metadata/setid specs with spec `2aqq1c`.
4. Run whole-Set validation across all Set `artifact-ids` and migration test suites, `aw check`, `mypy`, `ruff`, `aw check-local-leaks`, `pre-commit`, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Core dual-format grammar and readers: owned by Order 01 (`k4c3jb`).
  - Carrier: k4c3jb
  - Carrier-Evidence: .aw/records/plans/executed/20261127-artifact-ids-01-k4c3jb-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md
- Dual-format checks, lint, runners, consumer modules, allocator, mnemonic set-ID enforcement, and remaining minters: owned by Orders 05-15 (`a7amz0`..`s2hrcv`).
  - Carrier: s2hrcv
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-15-s2hrcv-wire-remaining-artifact-minters-standalone-rename-mnemonics.ipd.md
- Enabling `id10` issuance on this repository itself: an explicit operator decision after Order 16 lands, not performed automatically during execution.
  - Carrier-Declined: intentional operator opt-in decision per spec `2aqq1c` R6

## Scope check

- Over-scope: none. Does not flip issuance on this repository automatically, does not rekey any legacy artifact, and does not touch `.aw/system/workflows/migrate/migrate.md`.
- Under-scope (fixed in review round 1): the 8 logged work `scope_paths` omit three paths the work requires: `agent_workflows/command_surface.py` (leaf declaration), `agent_workflows/engine.py` (`_QUICKSTART_TEMPLATE`), and the `2lcqno` spec (amendment). E-01 and E-03 now name them, and the execution contract's scope fence requires a `--scope-reason` for each. That brings the plan to 11 work files, above the ~8 guidance. The three extra edits are small and tied to E-01/E-03, so they are not split into another child. Replaces `1k9mzr`, with the `executed:s2hrcv` dependency.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id*.py tests/test_mnemonic_setids.py tests/test_migrate_cli.py tests/test_migrations_chain.py`
- `python3 -m pytest -v tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py tests/test_cutover_log_defects_four.py tests/test_installer_scaffold_preview_parity.py tests/test_config.py`
- `python3 -m pytest -v tests/test_agent_surface_conformance.py -k migrate`
- `ruff check` and `ruff format --check` on `agent_workflows/migrations/artifact_ids.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/engine.py`, and `tests/test_artifact_id_transition.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- `pre-commit run --files agent_workflows/migrations/artifact_ids.py agent_workflows/cli.py agent_workflows/command_surface.py agent_workflows/engine.py .aw/QUICKSTART.md .aw/records/specs/implemented/20260910-2lcqno-01-2lcqno-setid-shared-topic-label-and-type-scoped-resolution.spec.md .aw/records/specs/implemented/20260817-6pw6h5-01-6pw6h5-uniform-artifact-naming-grammar.spec.md .aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md .aw/records/specs/implemented/20260730-oho30q-01-oho30q-agents-artifact-organization.spec.md tests/test_artifact_id_transition.py`
- `aw check`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates `agent_workflows/cli.py` help text and `_COMMAND_SUMMARY`, `.aw/QUICKSTART.md` and its source `engine._QUICKSTART_TEMPLATE`, and four `specs/implemented/` specs (`6pw6h5`, `4sd62s`, `oho30q`, `2lcqno`). Does not modify `.aw/system/workflows/migrate/migrate.md`.
- Why the spec edits: these standing specs are the contracts other plans are reviewed against, and each still states that an artifact id is six base36 characters (and, in `6pw6h5`/`2lcqno`, that a standalone artifact's setid is its own id). Once Orders 01-15 land and this plan ships the opt-in, those statements are wrong for any repository that enables `id10`, so a reviewer citing them would reject correct code. The edits are dated amendments pointing at spec `2aqq1c`. They do not delete the six-character contract, which stays true for legacy records and for repositories that never opt in.

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste CLI and `tests/test_artifact_id_transition.py` output proving `aw migrate artifact-ids` preview (with preview token and zero-record-rewrite notice), prerequisite refusal, stale `--preview-token` refusal, explicit `--apply` (`artifact_ids.issuance_mode == "id10"`), idempotent repeat `--apply`, `--pause` (`"id6"`), `--agent`/`--json` output, and `tests/test_migrate_cli.py` confirming bare `aw migrate` never silently enables `id10` (spec `2aqq1c` R6.1-R6.4, AC-6). Also paste `python3 -m pytest -v tests/test_command_surface_declarations.py tests/test_exit_contract_conformance.py` passing (proves the `migrate artifact-ids` declaration exists and its exit contract holds), the `git diff` hunk adding the `migrate artifact-ids` `CommandDeclaration`, and the test node showing that `aw migrate --apply artifact-ids` (group-level flag) leaves `project.json` unchanged.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_transition.py` showing every test node PASSED (0 failed), including prerequisite/stale-preview refusal, bare-migrate non-enablement, rollback/abort before issuance leaving tree SHA-256 byte-identical, mixed-format creation across record types, `aw find`, `aw check`, `aw attention`, `aw index rebuild`, byte-identical legacy files and `meta/<id6>.jsonl` logs, `aw show` resolution of new ids, the malformed-mode fallback to `id6` with a warning, preserved non-`artifact_ids` keys in `project.json`, mnemonic `<setid>` enforcement still refusing after `--pause`, and reads surviving after `--pause`, plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_transition.py` returning exit 1 (spec `2aqq1c` R6.1-R6.4, AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff --stat` covering `agent_workflows/cli.py`, `agent_workflows/engine.py`, `.aw/QUICKSTART.md`, `.aw/records/specs/implemented/20260817-6pw6h5-01-6pw6h5-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`, `.aw/records/specs/implemented/20260730-oho30q-01-oho30q-agents-artifact-organization.spec.md`, and `.aw/records/specs/implemented/20260910-2lcqno-01-2lcqno-setid-shared-topic-label-and-type-scoped-resolution.spec.md` (confirming `.aw/system/workflows/migrate/migrate.md` is untouched); the output of `diff <(python3 -c "from agent_workflows import engine; print(engine._QUICKSTART_TEMPLATE, end='')") .aw/QUICKSTART.md` exiting 0; `python3 -m pytest -v tests/test_cutover_log_defects_four.py tests/test_installer_scaffold_preview_parity.py` passing; `aw migrate --help` listing `artifact-ids`; `grep -n "AMENDED"` on each of the four specs showing the new `lgh4yc` amendment lines; plus `aw migrate artifact-ids --help` and confirmation of zero em/en dashes (`U+2013`/`U+2014`) in added user-facing prose and CLI help lines (spec `2aqq1c` R6, AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the re-derived list of Set `artifact-ids` and migration test modules run (`ls tests/test_artifact_id*.py` output, `tests/test_mnemonic_setids.py`, `tests/test_migrate_cli.py`, `tests/test_migrations_chain.py`) with a note naming any child-plan test module missing from the glob, plus the regression modules named in E-04; `python3 -m pytest -v ...` passing with 0 failures; and `aw check` passing cleanly on the live repository (spec `2aqq1c` AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/migrations/artifact_ids.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `agent_workflows/engine.py`, and `tests/test_artifact_id_transition.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, `pre-commit run --files ...` on all modified/new files, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-6).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:s2hrcv` reached `executed` on disk. Execution under a runner also requires `--ack-spec-edits` (spec `1g4i1t`) because this plan updates four `.spec.md` files.
2. **Scope fence:** The declared `scope_paths` are recorded in `.aw/records/meta/lgh4yc.jsonl` (inspect with `aw show lgh4yc`). If `agent_workflows/migrations/chain.py` remains untouched, acknowledge it via `--scope-ack`. Three paths that this plan requires are NOT in the logged `scope_paths`: `agent_workflows/command_surface.py` (E-01 leaf declaration), `agent_workflows/engine.py` (E-03 `_QUICKSTART_TEMPLATE`), and `.aw/records/specs/implemented/20260910-2lcqno-01-2lcqno-setid-shared-topic-label-and-type-scoped-resolution.spec.md` (E-03 amendment). Unless the logged `scope_paths` has been widened before execution, justify each with `--scope-reason <path>=<why>` on `aw commit lgh4yc` and at finalize. The `2lcqno` edit is then an undeclared spec edit, which the runner reports at run end. Justify any other extra path or omitted declared path the same way.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit lgh4yc -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize lgh4yc --apply` (never raw `git mv`).
