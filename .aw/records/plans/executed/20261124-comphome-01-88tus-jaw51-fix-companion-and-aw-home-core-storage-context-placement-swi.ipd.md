---
id: 88tus-jaw51
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/88tus-jaw51.jsonl; use `aw show 88tus-jaw51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix companion and AW_HOME core storage context placement switch and git_mv bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Core context, storage, and placement-switch modules have 14 verified defects affecting companion repositories (`records_backend == "companion"`) and `~/.aw/` (`AW_HOME` / `records_backend == "home"` / `clean-delta`): split-brain `AW_HOME` resolution between `agent_workflows/project_context.py`, `agent_workflows/config.py`, and `agent_workflows/project_registry.py`; stale `local.json:companion_dir` overriding `storage.py::move_companion`/`detach_companion`/`reattach_companion`; missing security and non-nesting validation on explicit or `local.json` `companion_dir`; companion `.gitignore` omitting `records/runs/` and `records/*/untracked/` and skipping backfill on existing companions; unhashed machine-local path written to `.aw/companion_identity.json:git_common_dir_hash`; `placement_switch.py` rollback deleting pre-existing companion identity, attachment files, or tracked `.aw/.gitignore`, staging `repository-untracked` records, checking the wrong leftover root on `in-place` attach, dropping custom `project_id`, and dereferencing tracked symlinks; `record_placement.py::resolve_type_dir` falling back to `.agents/` before checking stored external placement; `artifact_core.py::git_mv` degrading to unstaged `shutil.move` on `home` local-git and custom companion repos while swallowing escape errors; `artifact_core.py::_is_verbatim_preserved` missing external research paths; `project_context.py` cache invalidation and `local-only` preset derivation bugs; `config.py::plan_cutovers_update` discarding `aw_home`; and `project_layout.py` dropping `companion_dir`/`preset`/`role` or hardcoding `.aw/system`.

## Scope

Fix all 14 core storage, context, and placement bugs in `agent_workflows/project_context.py`, `agent_workflows/config.py`, `agent_workflows/project_registry.py`, `agent_workflows/storage.py`, `agent_workflows/placement_switch.py`, `agent_workflows/record_placement.py`, `agent_workflows/artifact_core.py`, and `agent_workflows/project_layout.py`, with behavioral tests covering both companion and `~/.aw/` modes. Excludes installer (`79yok-goh99`), `status_set`/finalize (`15nar-jad44`), CLI record verbs (`80cix-juv94`), hooks (`16kuf-fet40`), and runner lanes (`75yov-gej68`).

## Goal

Make `AW_HOME` resolution, companion attachment/move/detach persistence, security containment, placement-switch rollback, external record placement, and `git_mv` reliable and leak-free across both companion and `~/.aw/` modes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Context, `AW_HOME` unification, and cache invalidation

- [x] E-01 Unify `AW_HOME` resolution across `agent_workflows/project_context.py`, `agent_workflows/config.py`, and `agent_workflows/project_registry.py`, and plumb `aw_home` and linked-worktree primary-checkout fallback into cutover resolution:
  1. Share one canonical `AW_HOME` resolver with precedence `--aw-home` flag > `AW_HOME` environment variable > `aw_home` in user `config.json` (preserving `user_config_dir` override and `XDG_CONFIG_HOME` / `AW_CONFIG_DIR` lookup for `config.json`) > built-in default `~/.aw` (per resolved `OQ-01`, ignoring `XDG_CONFIG_HOME` as a default `AW_HOME` root).
  2. Expand environment variables (`os.path.expandvars`) and `~` (`os.path.expanduser`) before canonicalizing, and enforce `_check_path_security` traversal (`..`) checks on both the raw and expanded path strings.
  3. When falling through to built-in default `~/.aw`, if `XDG_CONFIG_HOME` is set and `$XDG_CONFIG_HOME/agent-workflows/projects` is an existing non-empty directory whose canonical path differs from `~/.aw/projects`, emit a one-time-per-process-and-path warning to `sys.stderr` (never `stdout`, never mutating disk) explaining that `AW_HOME` defaults to `~/.aw` and how to set `AW_HOME` or migrate legacy data.
  4. Route `agent_workflows/config.py::get_aw_home`, `agent_workflows/project_context.py::get_default_aw_home`, `agent_workflows/project_context.py::_resolve_effective_aw_home`, and `agent_workflows/project_registry.py::find_project` through the canonical resolver, and include expanded `AW_HOME` in `project_context.py::resolve_project_context`'s cache key.
  5. Plumb optional `aw_home` into `agent_workflows/config.py::_find_install_history_cutover` and `agent_workflows/config.py::resolve_cutover_date`, stop discarding `aw_home` in `agent_workflows/config.py::plan_cutovers_update`, forward `aw_home` to `resolve_project_context`, and check the linked-worktree primary checkout's `.aw/state/durable/history/installs.jsonl` and `.aw/state/history/installs.jsonl` (via `checkout_main_root`) when `repo_root` is a linked worktree.
  - Depends on: none
  - Expected outcome: `config.py::get_aw_home()`, `project_context.py::_resolve_effective_aw_home()`, and `project_registry.py::find_project()` resolve the exact same `AW_HOME` under `XDG_CONFIG_HOME` and `$VAR` inputs, default to `~/.aw` with a bounded stderr warning when legacy XDG project data exists, and `plan_cutovers_update` honors explicit `aw_home` and linked worktrees.
  - Execution state: performed

- [x] E-02 Harden companion path security, `record_owner_root`, preset derivation, and cache invalidation in `agent_workflows/project_context.py`:
  1. Extract one shared companion-path validator enforcing `_check_path_security` and bidirectional `_is_safe_subpath` non-nesting against both `repo_abs` and `primary_abs` (when distinct for a linked worktree), and call it for explicit `companion_dir`, `merged_local_binding.get("companion_dir")`, and `_read_validated_companion_attachment`.
  2. Switch both fast-path checks in `agent_workflows/project_context.py::record_owner_root` from `Path(path).parts` to `canon_path.parts` so relative paths inside external `records/` trees resolve cleanly.
  3. Derive `DeliveryMode.CLEAN_DELTA` for `Preset.LOCAL_ONLY` alongside `Preset.COMPLETELY_CLEAN_TARGET` in `agent_workflows/project_context.py::_resolve_project_context_uncached` (with provenance naming the resolved preset).
  4. Extract a shared gitfile-aware index-path helper (reusing the `gitdir:` parsing already in `agent_workflows/project_context.py::_watched_context_paths:1907-1918`) so `agent_workflows/project_context.py::_git_index_stamp:98-110` resolves linked-worktree `.git` gitfiles (`gitdir: <path>` -> `<gitdir>/index`) rather than returning `()`.
  5. Update `agent_workflows/project_context.py::_watched_context_paths:1890-1954` (which returns `tuple[tuple[str, bool], ...]` of `(path, presence_only)` pairs, and already watches `(os.path.join(state_root, "actions", "open"), False)` at lines 1932-1934) to add `presence_only=False` entries for `<system_root>/VERSION`, `<system_root>/workflows/VERSION`, the active profile file (`<user_cfg_dir>/profiles/<selected_profile>.json` when active), and `<aw_home>/config/registry.json` (replacing the wrong `<aw_home>/registry.json` entry at line 1902), while preserving the existing `(state_root/actions/open, False)` entry.
  - Depends on: E-01
  - Expected outcome: nested or traversal `companion_dir` (explicit, `local.json`, or user binding) raises `PathSecurityError`; relative paths under external `records/` resolve in `record_owner_root`; `Preset.LOCAL_ONLY` derives `clean-delta`; linked-worktree staged policy violations and external `~/.aw/` file edits invalidate the context cache.
  - Execution state: performed

### Task group 2: Companion storage attachment, `.gitignore`, and portable identity

- [x] E-03 Fix companion storage persistence, portable identity hashing, and companion `.gitignore` in `agent_workflows/storage.py`:
  1. Resolve the target project's local binding file via `project_context.py::project_config_dir(target_repo, aw_home=aw_home) / "local.json"` (never creating `<target>/.aw/config/local.json` in `clean-delta` mode, and performing no writes when `dry_run=True`). Atomically set `"companion_dir"` (canonical path, preserving all other keys) in `attach_companion`, `move_companion`, and `reattach_companion` (which delegates to `attach_companion`) before returning `get_storage_status`, and atomically remove `"companion_dir"` in `detach_companion` only when `local.json` already exists.
  2. SHA-256 hash `comp_git_common` (`hashlib.sha256(comp_git_common.encode("utf-8")).hexdigest()` when non-empty, else `""`) before passing `git_common_dir_hash` to `create_companion_identity` in both `attach_companion` and `move_companion` so no raw machine-local path is ever written to `.aw/companion_identity.json`.
  3. Define one canonical list of explicit gitignore patterns in `agent_workflows/storage.py` aligned with post-`m0001` (`metadata_schema: 2`, spec `45xew-rij49`) `agent_workflows/placement_switch.py::COMPANION_RECORD_IGNORE_PATTERNS:63-66`: `COMPANION_RECORD_IGNORE_PATTERNS` containing `records/*/untracked/` and `records/runs/` (do NOT re-introduce retired `records/history.jsonl` or `records/{plans,research,prompts}/INDEX.{json,md}`, which `m0001` intentionally removed from `.aw/.gitignore` and `placement_switch.py`), plus `COMPANION_GITIGNORE_PATTERNS` adding `.aw/config/local.json` and `.aw/state/runtime/` (explicit lines, never shell brace expansion). Update `agent_workflows/storage.py::materialize_companion_storage:596-633` to append any missing pattern line-by-line (comparing stripped lines rather than gating on `".aw/state/runtime/" not in curr`) so both fresh and pre-existing companion repositories receive all rules idempotently.
  - Depends on: E-02
  - Expected outcome: after `move_companion` or `reattach_companion`, `resolve_project_context` immediately resolves the new companion target; after `detach_companion`, stale `local.json:companion_dir` no longer overrides resolution; `.aw/companion_identity.json` contains a SHA-256 hex digest with no raw local paths; companion `git status` ignores `.aw/config/local.json`, `.aw/state/runtime/`, `records/runs/`, and `records/*/untracked/` on both fresh and pre-existing companions without re-adding retired `m0001` index/sidecar patterns.
  - Execution state: performed

### Task group 3: Placement-switch rollback, leftovers, custom `project_id`, and symlinks

- [x] E-04 Fix `agent_workflows/placement_switch.py` transaction, rollback, custom `project_id`, and symlink defects:
  1. Reuse `storage.py::COMPANION_RECORD_IGNORE_PATTERNS` in `placement_switch.py::_ensure_companion_gitignore` (matching stripped lines rather than substrings) so companion ignore patterns have one source of truth.
  2. Record `journal["detach_started"] = True` before calling `storage.detach_companion` in `_run_transaction`, and guard `_perform_rollback` so `.aw/companion_identity.json` is restored or unlinked only when `journal.get("attach_started")` is truthy, and `.aw/state/durable/companion_attachment.json` is restored or unlinked only when `journal.get("attach_started") or journal.get("detach_started")` is truthy.
  3. In `_run_records_transaction`, check `gi_existed_before = aw_gi.is_file()` and snapshot `prior_aw_gitignore_bytes` before modifying `.aw/.gitignore`; call `engine.py::ensure_untracked_records_ignore(repo)` when `new_policy.records_backend == "repository-untracked"` (or `engine.py::_ensure_aw_gitignore(repo, include_companion_records_ignore=False)` for `"repository"`), set `created_aw_gitignore` only when `not gi_existed_before and gi_changed` and `modified_aw_gitignore` when `gi_changed`, stage `.aw/.gitignore`, and skip staging `.aw/records/**` when `new_policy.records_backend == "repository-untracked"`.
  4. Add optional `old_records_root: Optional[Path] = None` and `new_records_root: Optional[Path] = None` fields to `SwitchPlan` (backwards-compatible in `to_dict`/`from_dict` when absent in older journals); populate them from the resolved context/hit in `plan_placement_switch` and `plan_records_root_switch`; and consume them in `_run_transaction` (fixing `in-place` attach leftovers for both `repository` and `home` sources), `execute_records_root_switch`, and `_run_records_transaction` (fixing custom `project_id` switches).
  5. Add a helper `_resolve_link_path(p: Path) -> Path` returning `p.parent.resolve() / p.name` and use it instead of `p.resolve()` in `git_owner`, `is_tracked`, destination staging, source removal, and leftover checks across `plan_placement_switch`, `plan_records_root_switch`, `_run_transaction`, and `_run_records_transaction` so tracked symlinks targeting outside the repo migrate intact.
  - Depends on: E-03
  - Expected outcome: detach and records-switch rollbacks preserve pre-existing companion identity, attachment metadata, and tracked `.aw/.gitignore`; `home -> repository-untracked` leaves records ignored and unstaged; `in-place` attach leftover checks and custom `project_id` switches pass verification; tracked symlinks targeting outside the repo migrate intact.
  - Execution state: performed

### Task group 4: Record placement, `artifact_core.git_mv`, verbatim research, and `project_layout`

- [x] E-05 Fix external-records path, move, verbatim-preservation, and layout helpers in `agent_workflows/record_placement.py`, `agent_workflows/artifact_core.py`, and `agent_workflows/project_layout.py`:
  1. In `agent_workflows/record_placement.py::resolve_type_dir`, check `has_stored_records_placement(repo_root)` before the `<target>/.agents/` fallback so first-record creation in a companion or `~/.aw/` repo never falls back to target `.agents/`.
  2. In `agent_workflows/artifact_core.py::git_mv`, when both `resolved_src` and `resolved_dst` are outside `resolved_root`: resolve `owner = project_context.record_owner_root(resolved_src) or resolved_root` and `ctx = project_context.resolve_project_context(target_repo=str(owner))`; for `ctx.records_backend in ("companion", "home")`, redirect `actual_git_root` via `project_context.record_git_root(resolved_src)` when present (requiring `resolved_dst` strictly inside `actual_git_root`, else raising `MoveOutsideRepositoryError`), and when `record_git_root` is `None` (unversioned `home` or companion) skip `git -C resolved_root mv` and require `resolved_dst` to remain strictly inside `Path(ctx.logical_roots["records"]).resolve()` whenever `resolved_src` is inside it (else raising `MoveOutsideRepositoryError`, while preserving `test_case_c2_both_outside_repo_allowed` for arbitrary non-project external dirs). Explicitly re-raise `MoveOutsideRepositoryError` outside any `except Exception:` guard.
  3. Add `("records", "research")` and `("records", "docs", "research")` to `agent_workflows/artifact_core.py::_VERBATIM_PRESERVED_SEGMENTS`.
  4. Pass `companion_dir=policy.companion_dir`, `preset=policy.preset`, `role=policy.role`, and `aw_home=aw_home or policy.aw_home` in `agent_workflows/project_layout.py::materialize_project_layout`, pass `preset=policy.preset`, `role=role or policy.role`, and `companion_dir=policy.companion_dir` in `agent_workflows/project_layout.py::install_system_tree`, and update `agent_workflows/project_layout.py::uninstall_system_tree` to accept optional `aw_home: Optional[str | Path] = None` and resolve `system_root` via `project_context.py::project_system_dir(repo, aw_home=aw_home)`.
  - Depends on: E-02
  - Expected outcome: first-record creation in companion/`~/.aw/` repos never falls back to target `.agents/`; `git_mv` stages renames cleanly in both `home` local-git and custom companion repos while raising `MoveOutsideRepositoryError` on escapes and preserving `test_case_c2_both_outside_repo_allowed`; external research files preserve verbatim formatting; `project_layout` honors custom companion dirs and clean-delta system roots.
  - Execution state: performed

### Task group 5: Behavioral verification

- [x] E-06 Add behavioral tests covering all 14 fixes in `tests/test_companion_containment_and_storage.py`, `tests/test_home_isolation.py`, and `tests/test_placement_switch_companion_execute.py` (placing `E-01` and `E-02`/`E-05` `~/.aw/` tests in `tests/test_home_isolation.py` with isolated temporary `HOME` so default `~/.aw` tests never touch the developer home directory; placing `E-02`/`E-03`/`E-05` companion and `record_placement`/`git_mv`/`project_layout` tests in `tests/test_companion_containment_and_storage.py`; decorating the new fast test classes in those two files with `@pytest.mark.core` without adding module-level markers so the bare core merge gate runs them; placing `E-04` rollback/records-switch/custom-`project_id`/symlink tests in `tests/test_placement_switch_companion_execute.py`, which carries `pytestmark = pytest.mark.slow`), then run all five validation commands in `## Required tests / validation` (fast targeted suites, slow targeted suites with `-m ""` so `slow` tests execute, bare core-tier `python3 -m pytest`, `python3 -m mypy` on all 8 modified modules, and `aw sanitize --agent`).
  - Depends on: E-03, E-04, E-05
  - Expected outcome: all new and existing behavioral tests (including the three `slow`-marked switch suites under `-m ""` and the bare core-tier merge gate) pass with zero code-pinning source inspections, `mypy` reports zero errors on all 8 modified modules, and `aw sanitize --agent` reports clean.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Never write code-pinning source inspection tests (`inspect`, `ast`, regex over production source; `GUIDING_PRINCIPLES.md` P16).
- Run pytest bare (`python3 -m pytest <targets>` without `-n0`, `-q`, or `-p no:randomly`).
- `conftest.py` installs an `AW_HOME`/`XDG_CONFIG_HOME` test sandbox; tests exercising default `~/.aw` with `AW_HOME` unset must patch `HOME` to a temporary directory.
- Commit via `aw commit 88tus-jaw51 -- <paths>` inside an isolated worktree.

## Findings

All 14 bugs traced from `/assess-bugs` run `20261124-213000`:
- `BUG-01` (`agent_workflows/storage.py`): `move_companion`/`detach_companion`/`attach_companion`/`reattach_companion` leave stale `local.json:companion_dir`.
- `BUG-02` (`agent_workflows/project_context.py`, `agent_workflows/config.py`, `agent_workflows/project_registry.py`): split-brain `AW_HOME` under `XDG_CONFIG_HOME` and `$VAR`.
- `BUG-03` (`agent_workflows/placement_switch.py`): `_perform_rollback` deletes pre-existing `.aw/companion_identity.json` and `.aw/state/durable/companion_attachment.json`.
- `BUG-04` (`agent_workflows/placement_switch.py`): `_run_records_transaction` deletes tracked `.aw/.gitignore` on rollback and stages `repository-untracked` records.
- `BUG-05` (`agent_workflows/record_placement.py`): `resolve_type_dir` falls back to `<target>/.agents/` before `has_stored_records_placement`.
- `BUG-06` (`agent_workflows/artifact_core.py`): `git_mv` degrades to unstaged `shutil.move` on `home` local-git and custom `--dir` companions and swallows escape errors.
- `BUG-07` (`agent_workflows/project_context.py`): explicit/`local.json` `companion_dir` skips `_check_path_security` and bidirectional non-nesting checks.
- `BUG-08` (`agent_workflows/storage.py`): companion `.gitignore` omits `records/runs/` and `records/*/untracked/` (the active post-`m0001` patterns in `placement_switch.py::COMPANION_RECORD_IGNORE_PATTERNS:63-66`) and gates appending on `.aw/state/runtime/`.
- `BUG-09` (`agent_workflows/project_context.py`): `record_owner_root` checks raw `Path(path).parts` instead of `canon_path.parts`.
- `BUG-10` (`agent_workflows/placement_switch.py`): `in-place` companion attach checks wrong `old_records_root`; `execute_records_root_switch` ignores custom `project_id`; symlink dereference in `git_owner`/`is_tracked`/staging/removal/leftovers.
- `BUG-11` (`agent_workflows/artifact_core.py`): `_is_verbatim_preserved` misses external `records/research` and `records/docs/research`.
- `BUG-12` (`agent_workflows/project_context.py`): `_git_index_stamp` misses linked worktree gitfiles and `_watched_context_paths` (returning `(path, presence_only)` pairs; `(state_root/actions/open, False)` already present at lines 1932-1934) misses `<system_root>/VERSION`, `<system_root>/workflows/VERSION`, active profile file, and `<aw_home>/config/registry.json` (line 1902 watches `<aw_home>/registry.json`).
- `BUG-13` (`agent_workflows/project_context.py`): `Preset.LOCAL_ONLY` misses `DeliveryMode.CLEAN_DELTA`.
- `BUG-14` (`agent_workflows/project_layout.py`, `agent_workflows/config.py`): `materialize_project_layout` and `install_system_tree` drop `companion_dir`/`preset`/`role`, `uninstall_system_tree` hardcodes `.aw/system`, and `plan_cutovers_update` discards `aw_home`.

## Proposed changes (ordered, validatable)

1. Unify `AW_HOME` resolution and `config.py::plan_cutovers_update` (`E-01`).
2. Harden `project_context.py` companion security, `record_owner_root`, preset derivation, and cache invalidation (`E-02`).
3. Fix `storage.py` `local.json` sync, SHA-256 identity hash, and shared companion `.gitignore` patterns (`E-03`).
4. Fix `placement_switch.py` rollbacks, `repository-untracked`, `SwitchPlan` record roots for `in-place`/custom `project_id`, and tracked symlinks (`E-04`).
5. Fix `record_placement.py`, `artifact_core.py`, and `project_layout.py` (`E-05`).
6. Add behavioral tests and validate (`E-06`).

```mermaid
flowchart LR
  E01["E-01: AW_HOME & cutovers (project_context, config, project_registry)"]
  E02["E-02: Security, owner_root, preset, cache (project_context)"]
  E03["E-03: local.json sync, SHA-256 id, gitignore (storage)"]
  E04["E-04: Rollback, untracked, SwitchPlan roots, symlinks (placement_switch)"]
  E05["E-05: Placement, git_mv, verbatim, layout (record_placement, artifact_core, project_layout)"]
  E06["E-06: Behavioral tests, mypy, sanitize"]
  E01 --> E02
  E02 --> E03
  E03 --> E04
  E02 --> E05
  E03 --> E06
  E04 --> E06
  E05 --> E06
```

```mermaid
flowchart TD
  RB["placement_switch rollback triggered"] --> ATT{"attach_started?"}
  ATT -->|Yes| REST_ID["Restore or unlink companion_identity.json"]
  ATT -->|No| KEEP_ID["Leave pre-existing companion_identity.json untouched"]
  REST_ID --> DET{"attach_started or detach_started?"}
  KEEP_ID --> DET
  DET -->|Yes| REST_ATT["Restore or unlink companion_attachment.json"]
  DET -->|No| KEEP_ATT["Leave pre-existing companion_attachment.json untouched"]
  REST_ATT --> GI{"created_aw_gitignore?"}
  KEEP_ATT --> GI
  GI -->|Yes| RM_GI["Unstage and unlink newly created .aw/.gitignore"]
  GI -->|No| MOD_GI{"modified_aw_gitignore and prior_aw_gitignore_bytes?"}
  MOD_GI -->|Yes| REST_GI["Restore prior_aw_gitignore_bytes and reset index"]
  MOD_GI -->|No| KEEP_GI["Leave tracked .aw/.gitignore untouched"]
```

## Deferred / out of scope (with reason)

- Installer policy alignment and clean-delta hijack live in Order 02 (`79yok-goh99`).
  - Carrier: 79yok-goh99
- Metadata commit locking, selectors, and finalize live in Order 03 (`15nar-jad44`).
  - Carrier: 15nar-jad44
- CLI record verbs, `aw attention`, `aw partition`, and non-staged `check_engine` rules live in Order 04 (`80cix-juv94`).
  - Carrier: 80cix-juv94
- Companion pre-commit hooks, staged `check_engine` gates, monitors, and clean-delta inbox live in Order 05 (`16kuf-fet40`).
  - Carrier: 16kuf-fet40
- Runner execution, question inbox, backlog close, and `~/.aw/` lane containment live in Order 06 (`75yov-gej68`).
  - Carrier: 75yov-gej68
- Backend-agnostic `artifact_meta.check_freshness` `ReleaseResolution` attribute mismatch (cited in orchestrator `12fed-fuf45` `## Deferred / out of scope`) is outside the companion/`~/.aw/` scope and is carried by open backlog item `31bed-fub55` (`12fed-fuf45:127-128`), not by `88tus-jaw51` (`88tus-jaw51` does not touch `agent_workflows/artifact_meta.py`).
  - Carrier: 31bed-fub55

## Scope check

- Over-scope: none; strictly limited to core storage, context, and placement modules and their tests.
- Under-scope: none; covers every core storage, context, and placement finding from `/assess-bugs` run `20261124-213000`.

## Required tests / validation

- Fast targeted suites: `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py tests/test_project_context.py tests/test_config.py tests/test_storage.py tests/test_project_layout.py tests/test_record_placement.py tests/test_artifact_core_git_mv_containment.py`
- Slow targeted switch suites (`-m ""` required because these three files carry `pytestmark = pytest.mark.slow`, which `pyproject.toml` default `addopts` otherwise deselects): `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py tests/test_placement_switch_companion_plan.py tests/test_records_root_switch_cli.py`
- Bare core-tier merge gate: `python3 -m pytest`
- Static typecheck: `python3 -m mypy agent_workflows/project_context.py agent_workflows/config.py agent_workflows/project_registry.py agent_workflows/storage.py agent_workflows/placement_switch.py agent_workflows/record_placement.py agent_workflows/artifact_core.py agent_workflows/project_layout.py`
- Leak sanitizer: `aw sanitize --agent`

## Spec / documentation sync

No spec or user-doc edit is required. Checked `.aw/records/specs/` (`20260706-pipdistsetup-01-72des-gab97-pip-distribution-and-multi-repo-setup.spec.md`, `37jip-mej96`, `44hej-nac64`): those specs govern the user config file (`$XDG_CONFIG_HOME/agent-workflows/config.json`), which remains unchanged under `E-01`. Defaulting `AW_HOME` to `~/.aw` aligns `agent_workflows/project_context.py` with the already-documented behavior of `agent_workflows/config.py::get_aw_home` and `agent_workflows/project_registry.py::find_project` per resolved `OQ-01`.

## Open questions

### OQ-01: Default `AW_HOME` when `XDG_CONFIG_HOME` is set

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Confirm during `/plan-review` whether to standardize on `~/.aw` (with legacy XDG detection fallback) or honor `XDG_CONFIG_HOME` consistently across `project_context`, `config`, and `project_registry`. RESOLVED 2026-11-24 by the user via /askme: Always default AW_HOME to ~/.aw, ignoring XDG_CONFIG_HOME (detect and warn if legacy project data already exists under $XDG_CONFIG_HOME/agent-workflows). No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_home_isolation.py` output (with isolated temporary `HOME`) proving `config.py::get_aw_home`, `project_context.py::_resolve_effective_aw_home`, `project_context.py::get_default_aw_home`, and `project_registry.py::find_project` all default to `<HOME>/.aw` when `XDG_CONFIG_HOME` is set and `AW_HOME` is unset, emit a bounded stderr (not stdout) warning when legacy `$XDG_CONFIG_HOME/agent-workflows/projects` data exists, expand `$VAR` before `_check_path_security`, and prove `config.py::plan_cutovers_update` / `resolve_cutover_date` honor explicit `aw_home` and linked worktrees.
  - Observed evidence: `python3 -m pytest tests/test_home_isolation.py` exited 0: `14 passed in 2.36s` (0 unlisted slow tests), including `TestUnifiedAwHomeAndCutovers` (`test_default_aw_home_ignores_xdg_and_unifies_all_resolvers`, `test_legacy_xdg_projects_emits_bounded_stderr_warning_only`, `test_aw_home_env_var_expansion_traversal_and_cache_key`, `test_cutover_resolution_honors_explicit_aw_home_and_linked_worktree`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py` output proving `PathSecurityError` on nested or traversal explicit/`local.json` `companion_dir` (against both worktree and primary roots), relative-path `record_owner_root`, `Preset.LOCAL_ONLY` clean-delta derivation, linked-worktree `_git_index_stamp` invalidation on staged forbidden files, and `_watched_context_paths` invalidation (`presence_only=False`) on `<system_root>/VERSION`, `<system_root>/workflows/VERSION`, `<state_root>/actions/open` (preserved), active profile file, and `<aw_home>/config/registry.json`.
  - Observed evidence: `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py` exited 0: `26 passed in 8.30s` (0 unlisted slow tests), including `test_companion_dir_security_explicit_local_json_and_worktree`, `test_record_owner_root_resolves_relative_companion_record_path`, `test_record_owner_root_resolves_relative_home_record_path`, `test_local_only_preset_derives_clean_delta`, `test_linked_worktree_git_index_stamp_invalidates_policy_cache`, and `test_watched_context_paths_invalidate_version_profile_actions_and_registry`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_companion_containment_and_storage.py` output proving `attach_companion`/`move_companion`/`reattach_companion`/`detach_companion` sync `project_config_dir/local.json` atomically (respecting `dry_run=True`, preserving other keys, not creating `local.json` on detach when absent, and keeping `clean-delta` target repos clean), `attach_companion` and `move_companion` write a SHA-256 hex digest in `.aw/companion_identity.json:git_common_dir_hash` with no raw local path, and `materialize_companion_storage` ignores `.aw/config/local.json`, `.aw/state/runtime/`, `records/runs/`, and `records/*/untracked/` (explicit lines, verified with `git status` on both fresh and pre-existing companions, without re-adding retired `m0001` `history.jsonl` or `INDEX.{json,md}` patterns).
  - Observed evidence: `python3 -m pytest tests/test_companion_containment_and_storage.py` exited 0: `12 passed in 7.65s` (0 unlisted slow tests), including `test_attach_move_reattach_detach_local_json_sync_and_sha256_identity` and `test_materialize_companion_storage_gitignore_fresh_and_preexisting`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py` output proving `_perform_rollback` preserves pre-existing `companion_identity.json` and `companion_attachment.json` before `attach_started`/`detach_started`, `_perform_records_rollback` preserves tracked `.aw/.gitignore`, `home -> repository-untracked` adds `/records/` ignore and leaves `.aw/records/**` unstaged, `in-place` attach leftover checks (from both `repository` and `home` sources) and custom `project_id` records switches pass verification, and tracked symlinks targeting outside the repo migrate intact.
  - Observed evidence: `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py` exited 0: `17 passed in 30.76s`, including `TestPlacementSwitchCoreBugFixes` (`test_detach_and_attach_rollback_preserves_preexisting_identity_and_attachment`, `test_records_switch_rollback_preserves_tracked_aw_gitignore`, `test_records_switch_home_to_repository_untracked_ignores_and_does_not_stage`, `test_in_place_attach_leftovers_detected_for_repository_and_home_sources`, `test_records_root_switch_preserves_custom_project_id`, `test_tracked_symlink_targeting_outside_repo_migrates_intact`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py tests/test_artifact_core_git_mv_containment.py tests/test_record_placement.py tests/test_project_layout.py` output proving `record_placement.py::resolve_type_dir` skips `.agents/` when external placement is stored, `artifact_core.py::git_mv` stages moves in `home` local-git and custom companion repos while raising `MoveOutsideRepositoryError` on escapes and preserving `test_case_c2_both_outside_repo_allowed`, external `records/research` and `records/docs/research` stay verbatim, and `project_layout.py` (`materialize_project_layout`, `install_system_tree`, `uninstall_system_tree`) honors custom companion and clean-delta roots.
  - Observed evidence: `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py tests/test_artifact_core_git_mv_containment.py tests/test_record_placement.py tests/test_project_layout.py` exited 0: `57 passed in 6.57s` (0 unlisted slow tests), including `test_record_placement_skips_legacy_agents_when_external_placement_stored`, `test_git_mv_custom_companion_stages_rename_refuses_escape_and_verbatim_research`, `test_git_mv_home_local_git_and_unversioned_and_verbatim_research`, `test_case_c2_both_outside_repo_allowed`, `test_project_layout_honors_custom_companion_dir_and_preset`, and `test_project_layout_clean_delta_install_and_uninstall_system_tree`.
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: paste full output with `N passed` summary lines and exit codes from all five commands in `## Required tests / validation` (the 8 fast targeted suites, the 3 `slow`-marked switch suites with `-m ""`, the bare `python3 -m pytest` core-tier merge gate, `python3 -m mypy` zero-error output on all 8 modified modules, and `aw sanitize --agent` clean output).
  - Observed evidence: (1) Fast targeted suites (8 files): `python3 -m pytest tests/test_companion_containment_and_storage.py tests/test_home_isolation.py tests/test_project_context.py tests/test_config.py tests/test_storage.py tests/test_project_layout.py tests/test_record_placement.py tests/test_artifact_core_git_mv_containment.py` -> exit 0, `127 passed in 9.12s` (0 unlisted slow tests). (2) Slow targeted switch suites (3 files with `-m ""`): `python3 -m pytest -m "" tests/test_placement_switch_companion_execute.py tests/test_placement_switch_companion_plan.py tests/test_records_root_switch_cli.py` -> exit 0, `47 passed in 37.68s`. (3) Core-tier merge gate via `aw suite` (bare `python3 -m pytest` core tier): exit 0, `3238 passed, 1 skipped, 11 warnings in 134.84s (0:02:14)`. (4) Static typecheck: `python3 -m mypy agent_workflows/project_context.py agent_workflows/config.py agent_workflows/project_registry.py agent_workflows/storage.py agent_workflows/placement_switch.py agent_workflows/record_placement.py agent_workflows/artifact_core.py agent_workflows/project_layout.py` -> exit 0, `Success: no issues found in 8 source files`. (5) Leak sanitizer: `aw sanitize --agent` -> exit 0, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11300,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: These eight core context/storage/placement modules form the single foundational storage layer (`AW_HOME`, `resolve_project_context`, `storage`, `placement_switch`, `record_placement`, `artifact_core.git_mv`, `project_layout`) that Orders 02-06 depend on (`executed:88tus-jaw51`). `placement_switch.py` directly invokes `storage.attach_companion`/`detach_companion` and shares `COMPANION_RECORD_IGNORE_PATTERNS` with `storage.py`, and each of the 14 fixes is a bounded bug fix rather than new architecture; landing them in one Order-01 child guarantees a consistent foundation for all parallel downstream plans.

Execution contract:
- **Approval and open questions:** Execute only after human approval (`status: approved`, recorded with `aw set approved 88tus-jaw51 --by-human`). All open questions (`OQ-01`) are resolved; no blocking open question remains.
- **Scope fence:** `scope_paths` (recorded in `.aw/records/meta/88tus-jaw51.jsonl`, inspected with `aw show 88tus-jaw51`) declares the expected edit surface. If execution genuinely requires editing a file outside `scope_paths` or leaving a declared path unmodified, complete the work and supply `--scope-reason` / `--scope-ack` at finalize (do not abandon the turn over a scope declaration; stop only for an unsafe condition such as an unresolvable concurrent-edit conflict or absent prerequisite symbols).
- **Honesty rule (MUST):** Paste actual command output in `Observed evidence:` for every `V-*` item; never claim a test, `mypy`, or `aw sanitize --agent` run passed without executing it on the final code.
- **Commit and push:** Commit only path-scoped files you modified via `aw commit 88tus-jaw51 -- <paths>` inside an isolated worktree (never `git add -A`, `-a`, or bare `git add`); never push, tag, or release.
- **Lifecycle transition:** Finalize is mandatory once all `E-*` items are `performed` and all `V-*` items are `pass`. When executed by an automated runner (`aw oc run` / `aw agy run`), leave status transition and finalize to the runner; when executed standalone by an agent or human, run `aw ipd finalize 88tus-jaw51`. Never hand-roll `git mv` into `.aw/records/plans/executed/`.
