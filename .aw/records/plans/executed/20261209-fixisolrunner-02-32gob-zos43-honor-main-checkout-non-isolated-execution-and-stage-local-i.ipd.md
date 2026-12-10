---
id: 32gob-zos43
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/32gob-zos43.jsonl; use `aw show 32gob-zos43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Honor main_checkout non-isolated execution and stage local_inputs in runners and aw work begin

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 2 of graduated backlog item `61yor-giy46` (`.aw/records/backlog/graduated/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) so `aw agy run`, `aw oc run` (through the shared `agent_workflows/runner_shared.py` queue and execution core), and `aw work begin` honor `main_checkout: required` by running directly in the main checkout without worktree isolation, and honor `local_inputs` by staging declared gitignored main-checkout files safely into isolated lane worktrees before worker launch.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Local-input lane staging and manifest accounting

- [x] E-01 Add `LOCAL_INPUTS_MANIFEST_REL`, `LocalInputsStagingResult`, `validate_local_inputs_sources` (proposed), `stage_local_inputs` (proposed), and `read_local_inputs_manifest` (proposed) in `agent_workflows/lane_containment.py`, and update `agent_workflows/lane_containment.py::driver_written_lane_paths` to account for the manifest and digest-verified untouched staged local inputs.
  - Depends on: none
  - Expected outcome: `stage_local_inputs(lane_root, repo, local_inputs)` runs in two phases so zero files are written to `lane_root` when any entry is missing or invalid: Phase 1 validates every entry with `agent_workflows/ipd_schema.py::validate_local_input_path`, enforces containment and no-symlink checks on both `repo` and `lane_root`, checks that each source exists as a non-symlink regular file, and refuses to overwrite any git-tracked or unexplained pre-existing file in `lane_root` (while preserving any worker-modified file whose SHA-256 differs from a prior staging manifest); Phase 2 copies all files atomically (`_atomic_write_bytes`, never hardlink or symlink, mode `0444`) and writes `.aw/state/local-inputs-staged.json` with per-path SHA-256 digests. `driver_written_lane_paths` includes the manifest and only digest-verified untouched copies so `inventory_lane` teardown stays clean while preserving any worker-modified file.
  - Execution state: performed

### Task group 2: Shared runner isolation decision, preflight guards, and local-input wiring

- [x] E-02 Extend `agent_workflows/runner_shared.py::hold_attended_plan`, `remark_attended_on_requeue`, and queue-freeze recording with `MAIN_CHECKOUT_KEY` and `LOCAL_INPUTS_KEY`, add `effective_item_isolation` (proposed), and wire `main_checkout: required` non-isolated execution plus fail-closed preflight guards into `agent_workflows/runner_shared.py::execute_item_core` and `run_attended_turn`.
  - Depends on: E-01
  - Expected outcome: `hold_attended_plan` records `local_inputs: [...]` on both attended and unattended execute entries before its `not requires_attended` early return, and records `main_checkout: True` on both interactive and held attended entries (never stripped by `hold_attended_if_unattended`, so `remark_attended_on_requeue` preserves it on resume). In `execute_item_core`, `effective_item_isolation` returns `False` for an attended execute item carrying `main_checkout: required` (checked at both `action_is_isolated` and `isolate`, with defense-in-depth metadata lookup), so no worktree is allocated, `build_prompt` runs with `lane_root=None` (omitting `## Work here` isolation prohibitions), `evaluate_clean_base_for_launch(..., shared_tree=True)` enforces tracked cleanliness (even when `self_finalize=False`) while allowing gitignored files, `driver_begin(..., isolated=False)` records a non-isolated receipt, and `run_attended_turn` launches in the main checkout with an explicit main-checkout banner and `events.jsonl` metadata (`isolated: False`, `main_checkout: True`). Before launch, `execute_item_core` fails closed (`fail-gate`, recording a typed refusal via `record_refusal`) if `options.get("execution_profile") == "hardened"` (`main-checkout-hardened-conflict`) or if `peer_drivers(repo, exclude_run_dir=run_dir)` finds any live or unprobeable peer driver (`main-checkout-peer-driver-active`). Ordinary `attended: required` plans without `main_checkout: required` remain isolated.
  - Execution state: performed

- [x] E-03 Wire `agent_workflows/lane_containment.py::stage_local_inputs` into the isolated execute-lane preparation block of `agent_workflows/runner_shared.py::execute_item_core` before `build_prompt` and `materialize_lane_inputs`, add optional keyword-only `staged_local_inputs` to `agent_workflows/runner_shared.py::build_prompt` to emit a `## Staged local inputs` notice, and fail closed before launch when any declared local input is missing or invalid.
  - Depends on: E-01, E-02
  - Expected outcome: For any isolated execute turn (non-review, non-production, non-prompt-execution) whose plan declares `local_inputs`, `execute_item_core` calls `stage_local_inputs` before `build_prompt`, `write_prompt`, and `materialize_lane_inputs`, records `attempt["lane_local_inputs"]` and event `lane-local-inputs-staged`, passes `staged_local_inputs=res.staged` into `runner_shared.build_prompt` (backward-compatible default `None`) to include a concise `## Staged local inputs` block listing each lane-relative path, and on missing/invalid inputs tears down the clean empty worktree via `lane_containment.teardown_lane_if_classified` (succeeding because Phase 1 wrote zero files), records refusal code `local-input-missing` via `record_refusal` and event `lane-local-inputs-missing` naming the missing/invalid paths, sets `fail-gate`, and returns without launching a session.
  - Execution state: performed

### Task group 3: `aw work begin` parity

- [x] E-04 Update `agent_workflows/work_cmd.py::run_work_begin` and `_open_work_session` so plans with `main_checkout: required` run directly in `repo_root` without allocating a worktree or lease (after checking clean tracked base and no active peer drivers) and plans with `local_inputs` validate source availability before allocating a worktree and stage their declared files into the allocated worktree (failing closed exit 2 if any input is missing or invalid).
  - Depends on: E-01, E-02
  - Expected outcome: `aw work begin <id6>` opens the interactive session (or prints the `cd <repo_root> && ...` command under `--no-session` / non-interactive) directly in `repo_root` when `main_checkout: required` and `attended: required` are set and the tracked tree is clean with no active peer drivers (resolving the current branch via `git rev-parse --abbrev-ref HEAD`, writing no worktree lease, and printing a main-checkout footer); refuses exit 1 when tracked files are dirty or peer drivers are active; and for isolated plans declaring `local_inputs`, validates all sources before allocating a worktree (exiting 2 with zero leaked worktrees or leases if any file is missing or invalid) and stages every declared file into the allocated worktree before opening the session.
  - Execution state: performed

### Task group 4: Behavioral regression tests across `oc`, `agy`, `lane_containment`, and `aw work begin`

- [x] E-05 Add behavioral tests in `tests/test_attended_session.py` (parametrized across both `oc` and `agy`) and `tests/test_lane_local_inputs.py` covering `main_checkout: required` non-isolated execution, ordinary `attended: required` default isolation preservation, hardened-profile and active-peer-driver refusals, `local_inputs` staging and missing-input fail-closed refusals, `inventory_lane` teardown with untouched vs modified staged local inputs, and `aw work begin` parity.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All new and existing tests in `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and the full bare `python3 -m pytest` suite pass.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Unified runner core (`agent_workflows/runner_shared.py`)**: The legacy filenames `agy_run.py` and `oc_runipd.py` cited in backlog `61yor-giy46` now live at `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py`. Both hosts delegate queue freeze (`initialize_run_core`) and item execution (`execute_item_core`) to `agent_workflows/runner_shared.py`, and both `_spawn_executor` callbacks already pass `work_dir=Path(work_dir) if work_dir is not None else None` directly into `runner_shared.run_attended_turn`. Fixing isolation and staging in `runner_shared.py` and `lane_containment.py` fixes both `aw agy run` and `aw oc run` without host-side duplication.
- **Existing non-isolated execute path (`agent_workflows/runner_shared.py::execute_item_core`)**: When `isolate` is `False` (`wt_handle is None`, `work_dir is None`), `execute_item_core` already builds the prompt with `lane_root=None` (omitting `lane_containment.isolation_notice`), checks tracked cleanliness via `evaluate_clean_base_for_launch(repo, shared_tree=True)` (which ignores untracked/gitignored files via `git status --porcelain --untracked-files=no`), calls `driver_begin(..., isolated=False)`, launches `run_attended_turn` with `cwd = Path(state["repo"])`, scores from driver-side outcomes, verifies with `plan_repo=repo`, and self-finalizes through the non-lane arm (`elif self_finalize and not work_dir and integration.earned:`).
- **Hardened profile incompatibility (`agent_workflows/runners/oc.py::_apply_execution_profile`)**: Under `execution_profile == "hardened"`, `oc.py` raises `SandboxProfileError` when `work_dir` is unset. Failing closed before dispatch in `execute_item_core` prevents running an interactive session only to crash the post-turn verifier.
- **Peer driver detection (`agent_workflows/runner_shared.py::peer_drivers`)**: `peer_drivers(repo, exclude_run_dir=run_dir)` probes other runs' `driver.lock` files in read-only mode to detect concurrent active drivers that would race with main-checkout edits.
- **Manifest-driven teardown (`agent_workflows/lane_containment.py::driver_written_lane_paths`)**: Per specification `50wuq-buw14` R5.5, `driver_written_lane_paths` accounts for driver-staged files strictly from manifest digests (as `COMPANION_STAGED_BASELINE_REL` does) and never from hardcoded paths, preserving any worker-modified file on teardown.
- **Preservation of `DECISIONS.md` D176 and `GEMINI.md` Rule 1**: Ordinary `attended: required` plans without `main_checkout: required` continue to execute in isolated lane worktrees so the primary checkout stays clean for concurrent validations and integrations.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Per-item isolation (`agent_workflows/runner_shared.py::execute_item_core`) | Computes `action_is_isolated` and `isolate` solely from `isolation_for_action(options, action)`, ignoring plan metadata. Every `attended: required` execute item under default policy allocates `.aw/worktrees/<id6>`, omits gitignored main-checkout files, and injects `## Work here` forbidding access to the main checkout. | Add `effective_item_isolation` consulting `MAIN_CHECKOUT_KEY` + `ATTENDED_KEY` (with metadata fallback) so `main_checkout: required` attended items run with `isolate=False`, guarded by hardened-profile, peer-driver, and clean-tracked-base checks. |
| Attended queue metadata and banner (`agent_workflows/runner_shared.py::hold_attended_plan`, `run_attended_turn`) | `hold_attended_plan` freezes only `ATTENDED_KEY`, and `run_attended_turn` prints a generic cwd banner without recording `isolated` or `main_checkout` in `attended-session-start`. | Freeze `MAIN_CHECKOUT_KEY` and `LOCAL_INPUTS_KEY` at queue build (and preserve on `remark_attended_on_requeue`), record `attempt["main_checkout_execution"]`, and log/print explicit main-checkout status in `run_attended_turn`. |
| Gitignored main-checkout inputs (`agent_workflows/lane_containment.py`) | `materialize_lane_inputs` copies only `plan_path` and `runbook_path`; no mechanism stages declared gitignored main-checkout files (such as `.aw/records/history.jsonl` or `.aw/state/durable/...`) into isolated lanes or accounts for them in `driver_written_lane_paths`. | Add `stage_local_inputs`, `.aw/state/local-inputs-staged.json`, and digest-verified accounting in `driver_written_lane_paths`; wire into `execute_item_core` with fail-closed `local-input-missing` refusal and prompt notice. |
| Interactive entry point (`agent_workflows/work_cmd.py::run_work_begin`) | Unconditionally allocates a worktree via `worktree_lease.allocate_worktree` for every plan, even when `main_checkout: required` is set, and never stages `local_inputs`. | Honor `main_checkout: required` (with clean-base and peer-driver guards) and stage `local_inputs` for isolated worktrees in `run_work_begin`. |

## Proposed changes (ordered, validatable)

### Attended execute isolation and local-input staging flow

The flowchart below shows the dispatch, preflight, isolation, and local-input staging branches in `execute_item_core`. The detailed steps below and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["execute_item_core receives execute item"] --> B{"attended and main_checkout=required?"}
    B -->|Yes| C{"execution_profile=hardened or peer_drivers active?"}
    C -->|Yes| R1["Refuse fail-gate before launch"]
    C -->|No| D["Set isolate=False; check clean tracked base (shared_tree=True)"]
    D --> E{"Tracked tree clean or allow_dirty_base?"}
    E -->|No| R2["Refuse fail-gate (clean-base-refused)"]
    E -->|Yes| F["driver_begin(isolated=False); build_prompt(lane_root=None)"]
    F --> G["run_attended_turn in main checkout; verify and self-finalize on repo"]
    B -->|No| H["Resolve isolate via isolation_for_action"]
    H --> I{"isolate=True?"}
    I -->|No| F2["Run non-isolated turn on repo (attended or headless)"]
    I -->|Yes| J["Allocate lane worktree"]
    J --> K{"Plan declares local_inputs?"}
    K -->|No| M["build_prompt, materialize_lane_inputs, and launch worker"]
    K -->|Yes| L["Two-phase stage_local_inputs from repo into lane_root"]
    L --> N{"All declared local_inputs present and valid?"}
    N -->|No| R3["Teardown clean empty lane; refuse fail-gate (local-input-missing)"]
    N -->|Yes| O["Record lane-local-inputs-staged and pass staged_local_inputs to build_prompt"]
    O --> M
```

### Detailed changes

1. **`agent_workflows/lane_containment.py` (`E-01`)**:
   - Define `LOCAL_INPUTS_MANIFEST_REL = ".aw/state/local-inputs-staged.json"`.
   - Define `LocalInputsStagingResult` (`NamedTuple` or dataclass) carrying `staged: tuple[str, ...]`, `missing: tuple[str, ...]`, `invalid: tuple[str, ...]`, `manifest_path: Path | None`, and `digests: dict[str, str]`.
   - Implement `validate_local_inputs_sources(repo: Path, local_inputs: Sequence[str]) -> tuple[list[str], list[str], list[str]]` (proposed) returning `(valid_rels, missing_rels, invalid_rels)` using `agent_workflows/ipd_schema.py::validate_local_input_path` (from prerequisite `40yav-sod75`), `_assert_no_symlink_components(repo_res, Path(rel))`, `src.resolve().relative_to(repo_res)`, and verifying each `src` exists, is not a symlink, and is a regular file. Used by both `stage_local_inputs` Phase 1 and `work_cmd.py::run_work_begin` pre-allocation validation.
   - Implement `stage_local_inputs(lane_root: Path, repo: Path, local_inputs: Sequence[str]) -> LocalInputsStagingResult` (proposed) as a strict two-phase operation so partial failures leave zero files written in `lane_root`:
     - **Phase 1 (validate all before writing anything):** run `validate_local_inputs_sources(repo, local_inputs)`, load any existing manifest via `read_local_inputs_manifest(lane_root)`, and for each valid `rel` verify `_assert_no_symlink_components(lane_res, Path(rel))` and `dst.resolve().relative_to(lane_res)`. Refuse (append to `invalid`) any `rel` that is git-tracked in `lane_root` (or where `dst` already exists in `lane_root` and is not recorded in the existing manifest, preventing clobbering checked-out tracked files or unexplained worker files). If `dst` exists and IS in the existing manifest with a SHA-256 digest different from the recorded digest (meaning the worker modified it on a prior attempt), mark it to preserve untouched rather than overwriting worker edits. If `missing` or `invalid` is non-empty, return `LocalInputsStagingResult(staged=(), missing=tuple(missing), invalid=tuple(invalid), manifest_path=None, digests={})` without writing any files or manifest.
     - **Phase 2 (stage atomically):** for each entry not skipped as worker-modified, unseal `dst` if it already exists (`0o600`), copy bytes atomically via `_atomic_write_bytes`, seal `dst` mode `0444`, compute `_sha256_file(dst)`, and record `digests[rel] = digest` (keeping prior manifest digest for any preserved worker-modified entry so teardown still preserves it). Write `lane_root / LOCAL_INPUTS_MANIFEST_REL` atomically with `{"schema_version": 1, "inputs": {rel: digest, ...}}`.
   - Implement `read_local_inputs_manifest(lane_root: Path | str) -> dict[str, str]` (proposed) and update `agent_workflows/lane_containment.py::driver_written_lane_paths(lane_root)` to add `LOCAL_INPUTS_MANIFEST_REL` (after containment and no-symlink verification) plus each `rel` listed in the manifest whose file under `lane_root` is a non-symlink regular file staying within `lane_root.resolve()` with a matching SHA-256 digest.
2. **`agent_workflows/runner_shared.py` (`E-02`, `E-03`)**:
   - Define `MAIN_CHECKOUT_KEY = "main_checkout"`, `LOCAL_INPUTS_KEY = "local_inputs"`, `MAIN_CHECKOUT_HARDENED_CODE = "main-checkout-hardened-conflict"`, `MAIN_CHECKOUT_PEER_ACTIVE_CODE = "main-checkout-peer-driver-active"`, and `LOCAL_INPUT_MISSING_CODE = "local-input-missing"`.
   - In `agent_workflows/runner_shared.py::hold_attended_plan`: read `main_checkout` and `local_inputs` from `st.fields` (falling back to `agent_workflows/ipd_schema.py::plan_requires_main_checkout` / `parse_local_inputs` on `raw_text` when needed). Record `q_entry[LOCAL_INPUTS_KEY] = list(local_inputs)` BEFORE the `if not requires_attended: return False` early return (so both unattended and attended execute items freeze their `local_inputs`), and record `q_entry[MAIN_CHECKOUT_KEY] = True` when `main_checkout == "required"` on both the interactive and held paths (and do not pop `MAIN_CHECKOUT_KEY` in `hold_attended_if_unattended`, so `remark_attended_on_requeue` preserves it automatically on `--retry-incomplete`).
   - Add `_item_requires_main_checkout(item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> bool` (proposed) and `effective_item_isolation(options: Mapping[str, Any] | None, action: str, item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> bool` (proposed):
     - Call `base = isolation_for_action(options, action)`.
     - If `not base` or `action != "execute"` or not isinstance(item, Mapping): return `base`.
     - If `bool(item.get(ATTENDED_KEY))` and `_item_requires_main_checkout(item, repo=repo, plan_path=plan_path)` (checking `item.get(MAIN_CHECKOUT_KEY)` and falling back to metadata lookup on `(repo, plan_path)`): return `False`.
     - Otherwise return `base`.
   - In `agent_workflows/runner_shared.py::execute_item_core`:
     - Replace both `isolation_for_action(options, action)` (for `action_is_isolated`) and `isolation_for_action(options, ...)` (for `isolate`) with `effective_item_isolation(..., repo=repo, plan_path=plan_path)`.
     - Track `is_main_checkout_item = (action == "execute" and bool(item.get(ATTENDED_KEY)) and _item_requires_main_checkout(item, repo=repo, plan_path=plan_path))`.
     - When `is_main_checkout_item`:
       - If `str(options.get("execution_profile") or "").strip().lower() == "hardened"`, call `record_refusal(item, code=MAIN_CHECKOUT_HARDENED_CODE, ...)`, set `attempt["ended_at"] = utc_now()`, `attempt["disposition"] = "fail-gate"`, `item["status"] = "fail-gate"`, emit event `main-checkout-refused`, print a clear error, save state, and return before launch.
       - Check `peers = peer_drivers(repo, exclude_run_dir=run_dir)`; if `peers` is non-empty, call `record_refusal(item, code=MAIN_CHECKOUT_PEER_ACTIVE_CODE, ...)` naming the peer run ID(s)/PID(s), set `attempt["ended_at"] = utc_now()`, `attempt["disposition"] = "fail-gate"`, `item["status"] = "fail-gate"`, emit event `main-checkout-refused`, save state, and return before launch.
       - Record `attempt["main_checkout_execution"] = True`.
     - Ensure `evaluate_clean_base_for_launch(repo, shared_tree=not isolate)` runs whenever `(self_finalize or is_main_checkout_item) and not is_review and not is_production and not is_prompt_execution` so `main_checkout: required` never skips clean-tracked-base enforcement under `--no-self-finalize`.
     - In `agent_workflows/runner_shared.py::run_attended_turn`: record `"isolated": work_dir is not None` and `"main_checkout": bool(item.get(MAIN_CHECKOUT_KEY))` in `attended-session-start`, and print `(main checkout, non-isolated)` in the stderr pause banner when `work_dir is None` and `item.get(MAIN_CHECKOUT_KEY)` is true.
     - Add optional keyword-only `staged_local_inputs: Sequence[str] | None = None` to `agent_workflows/runner_shared.py::build_prompt` (default `None`, backward-compatible with all host wrappers and tests); when non-empty and `lane_root is not None`, append a concise `## Staged local inputs` block listing each lane-relative path copied from the main checkout.
     - At the top of the isolated execute-lane preparation block (`if work_dir and not is_review and not is_production and not is_prompt_execution:`, BEFORE `build_prompt`, `write_prompt`, and `materialize_lane_inputs`):
       - Resolve `local_inputs` from `item.get(LOCAL_INPUTS_KEY)` or plan metadata on `repo` / `plan_path`.
       - When non-empty, call `lane_containment.stage_local_inputs(lane_root, repo, local_inputs)`.
       - If `res.missing` or `res.invalid`: tear down `wt_handle` via `lane_containment.teardown_lane_if_classified` if freshly created (`getattr(wt_handle, "disposition", "created") == "created"`), call `record_refusal(item, code=LOCAL_INPUT_MISSING_CODE, ...)` naming every missing/invalid path and remedy, set `attempt["ended_at"] = utc_now()`, `attempt["disposition"] = "fail-gate"`, `item["status"] = "fail-gate"`, emit event `lane-local-inputs-missing`, save state, and return before writing the lane prompt or launching the worker.
       - Otherwise record `attempt["lane_local_inputs"] = list(res.staged)`, emit event `lane-local-inputs-staged`, and pass `staged_local_inputs=res.staged` into the `build_prompt` calls at `L55717` and `L55733`.
3. **`agent_workflows/work_cmd.py` (`E-04`)**:
   - In `agent_workflows/work_cmd.py::run_work_begin`: inspect `plan_state.fields` for `main_checkout`, `attended`, and `local_inputs`.
   - When `main_checkout == "required"` and `attended == "required"`:
     - Check `runner_shared.evaluate_clean_base_for_launch(repo_root, shared_tree=True)`; if not clean, print the refusal reason naming dirty tracked paths and return exit 1.
     - Check `runner_shared.peer_drivers(repo_root)`; if any live/unprobeable peer driver is active, print the peer details and return exit 1.
     - Resolve the current branch via `_git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])` (defaulting to `"main"` if empty/detached), skip `worktree_lease.allocate_worktree` and lease-file writing, print an explicit message that the plan runs directly in the main checkout (non-isolated), and call `_open_work_session(args, repo_root, plan_id, repo_root, branch_name, main_checkout=True)` (updating the post-session footer so `main_checkout=True` reports the main checkout and branch instead of claiming a worktree was created and kept).
   - Otherwise (isolated worktree path): when `local_inputs` is non-empty, validate source existence and path safety via `lane_containment.validate_local_inputs_sources(repo_root, local_inputs)` BEFORE calling `worktree_lease.allocate_worktree` (exiting 2 with zero leaked worktrees or leases if any entry is missing or invalid); after allocating the worktree, call `lane_containment.stage_local_inputs(Path(handle.path), repo_root, local_inputs)` and fail closed exit 2 if any missing/invalid error occurs before opening the session.
4. **`tests/test_attended_session.py` and `tests/test_lane_local_inputs.py` (`E-05`)**:
   - In `tests/test_attended_session.py`:
     - Parametrized over `["oc", "agy"]`:
       - Test that an `attended: required` + `main_checkout: required` plan executes with `self_finalize=True` and default `isolate_execute=True` directly in `repo` (cwd == `repo.resolve()`, no `.aw/worktrees/<id6>` directory created, prompt omits `## Work here` / `ISOLATED GIT WORKTREE`, gitignored main-checkout file is readable by the fake agent, `attempt["main_checkout_execution"] is True`, and `attended-session-start` records `isolated: False, main_checkout: True`).
       - Test that an ordinary `attended: required` plan WITHOUT `main_checkout: required` still runs inside `.aw/worktrees/<id6>` under `self_finalize=True` and default isolation (preserving D176).
       - Test fail-closed refusals before launch when `main_checkout: required` runs under `execution_profile="hardened"` (`main-checkout-hardened-conflict`) or when an active peer `driver.lock` exists (`main-checkout-peer-driver-active`), proving zero interactive session launches occur and typed refusals are recorded.
       - Test `aw work begin` for `main_checkout: required` (runs in `repo` without creating `.aw/worktrees/<id6>` or a worktree lease, refuses dirty tracked tree and active peer drivers with exit 1) and for isolated `local_inputs` (stages gitignored file into `.aw/worktrees/<id6>`, exits 2 with zero leaked worktrees when missing).
   - In `tests/test_lane_local_inputs.py`:
     - Test `stage_local_inputs` happy path (stages gitignored `.aw/records/history.jsonl` and `.aw/state/durable/migrations/m0001/descriptions.jsonl` into lane worktree as `0444` copies with `.aw/state/local-inputs-staged.json` SHA-256 digests), two-phase all-or-nothing refusal when one entry is missing (proving zero files written to `lane_root`), git-tracked/pre-existing-file refusal, symlink escape refusal, and directory / `.` / `..` / absolute / `C:foo` / `.git` / `.GIT` refusal.
     - Test `driver_written_lane_paths` and `inventory_lane` teardown: untouched staged local inputs allow clean teardown (`torn_down=True`), whereas a worker-modified staged file is preserved (`torn_down=False`) and is not clobbered on re-staging.
     - Test `execute_item` end-to-end across `oc` and `agy` for an isolated plan declaring `local_inputs`: fake agent reads staged gitignored files inside `.aw/worktrees/<id6>`, prompt includes `## Staged local inputs`, and missing input tears down the empty freshly allocated lane and fails closed with `local-input-missing` and zero agent turns.

## Deferred / out of scope (with reason)

- IPD metadata registry, schema, linter, and scaffold/set CLI flags for `main_checkout` and `local_inputs`: owned by prerequisite child `40yav-sod75` (Order 01).
  - Carrier: 40yav-sod75
  - Carrier-Evidence: .aw/records/plans/executed/20261209-fixisolrunner-01-40yav-sod75-register-main-checkout-and-local-inputs-ipd-metadata-fields.ipd.md
- Updating specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`: owned by child `76dar-zut26` (Order 03).
  - Carrier: 76dar-zut26
- Interactive attended session dispatch in `agent_workflows/runners/codex.py` and `agent_workflows/runners/kiro.py`: neither host currently wires `ATTENDED_KEY` to `run_attended_turn` (out of scope of backlog `61yor-giy46`, which targets `runner_shared`, `agy`, and `oc`; both hosts automatically inherit `effective_item_isolation` and `stage_local_inputs` through `runner_shared.execute_item_core`).
  - Carrier-Declined: out of scope for backlog 61yor-giy46; `codex.py` and `kiro.py` do not yet wire attended interactive sessions and inherit shared isolation and staging automatically via `runner_shared.py::execute_item_core`.

## Scope check

- Over-scope: none; edits stay within `lane_containment.py`, `runner_shared.py`, `work_cmd.py`, and the two targeted test files (`tests/test_attended_session.py` and `tests/test_lane_local_inputs.py`). Because `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` already delegate queue build and execution to `runner_shared.py` and forward `work_dir` to `run_attended_turn`, neither runner file needs duplicate isolation code, and both hosts are verified directly in `tests/test_attended_session.py`.
- Under-scope: none for runtime execution and staging. Schema/CLI registration is performed by prerequisite `40yav-sod75` and spec/docs sync by `76dar-zut26`.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_attended_session.py tests/test_lane_local_inputs.py tests/test_isolation_per_action.py tests/test_attended_first_class_and_drain_fixes.py tests/test_runner_shared.py`
2. `python3 -m pytest` (bare core suite)
3. `aw check meta` and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-02-32gob-zos43-honor-main-checkout-non-isolated-execution-and-stage-local-i.ipd.md`

## Spec / documentation sync

Deferred to child `76dar-zut26` (Order 03), which updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`.

## Open questions

None. Repository evidence in `DECISIONS.md` D176, `GEMINI.md` Rule 1, `agent_workflows/runner_shared.py::execute_item_core`, `agent_workflows/runners/oc.py::_apply_execution_profile`, and `agent_workflows/lane_containment.py::driver_written_lane_paths` settles the isolation rules, fail-closed guards, and manifest-backed teardown contract.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/lane_containment.py` hunks showing `LOCAL_INPUTS_MANIFEST_REL`, `validate_local_inputs_sources`, two-phase `stage_local_inputs`, `read_local_inputs_manifest`, and the `driver_written_lane_paths` update, plus passing pytest output for `tests/test_lane_local_inputs.py` proving atomic `0444` staging, all-or-nothing zero-write refusal on partial missing input, git-tracked/unexplained-file refusal, symlink/traversal refusal, clean teardown when untouched, and preservation (including no clobber on re-stage) when modified.
  - Observed evidence:
    `git diff -U1 -- agent_workflows/lane_containment.py` (key hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/lane_containment.py b/agent_workflows/lane_containment.py
    @@ -1309,2 +1309,260 @@ def stage_companion_scope_paths(
    +LOCAL_INPUTS_MANIFEST_REL = ".aw/state/local-inputs-staged.json"
    +class LocalInputsStagingResult(NamedTuple):
    +    staged: tuple[str, ...]
    +    missing: tuple[str, ...]
    +    invalid: tuple[str, ...]
    +    manifest_path: Path | None
    +    digests: dict[str, str]
    +def read_local_inputs_manifest(lane_root: Path | str) -> dict[str, str]: ...
    +def validate_local_inputs_sources(repo: Path, local_inputs: Sequence[str]) -> tuple[list[str], list[str], list[str]]: ...
    +def stage_local_inputs(lane_root: Path, repo: Path, local_inputs: Sequence[str]) -> LocalInputsStagingResult: ...
    @@ -4381,2 +4639,36 @@ def driver_written_lane_paths(lane_root: Path | str) -> set[str]:
    +    local_manifest_file = root / LOCAL_INPUTS_MANIFEST_REL
    +    if local_manifest_file.is_file() and not local_manifest_file.is_symlink():
    +        ...
    +        paths.add(LOCAL_INPUTS_MANIFEST_REL)
    +        for rel_posix, expected_sha in read_local_inputs_manifest(root).items():
    +            ...
    +            if _sha256_file(candidate_res) == expected_sha:
    +                paths.add(norm_rel)
    @@ -4681,2 +4973,3 @@ def inventory_lane(
    +    local_inputs_manifest_keys = set(read_local_inputs_manifest(lane))
    @@ -4740,3 +5034,6 @@ def inventory_lane(
    -        elif _is_driver_written_history_sidecar(path):
    +        elif (
    +            _is_driver_written_history_sidecar(path)
    +            and norm_path not in local_inputs_manifest_keys
    +        ):
    @@ -4769,3 +5066,6 @@ def inventory_lane(
    -        elif status == PORCELAIN_UNTRACKED:
    +        elif status == PORCELAIN_UNTRACKED or norm_path in local_inputs_manifest_keys:
    ```
    `python3 -m pytest -o addopts="" -v tests/test_lane_local_inputs.py tests/test_attended_session.py` (`test_lane_local_inputs.py` tests, exit 0):
    ```text
    tests/test_lane_local_inputs.py::test_inventory_lane_teardown_untouched_vs_modified_and_restage_preservation PASSED [ 80%]
    tests/test_lane_local_inputs.py::test_stage_local_inputs_happy_path_atomic_0444_and_manifest PASSED [ 85%]
    tests/test_lane_local_inputs.py::test_stage_local_inputs_refuses_symlinks_and_unsafe_paths PASSED [ 87%]
    tests/test_lane_local_inputs.py::test_stage_local_inputs_refuses_git_tracked_and_unexplained_existing_files PASSED [ 90%]
    tests/test_lane_local_inputs.py::test_stage_local_inputs_two_phase_writes_zero_files_on_partial_missing PASSED [ 95%]
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks for `hold_attended_plan`, `remark_attended_on_requeue`, `effective_item_isolation`, `execute_item_core` main-checkout guards (including `self_finalize=False` clean-base enforcement and `record_refusal`), and `run_attended_turn`, plus passing pytest output for `tests/test_attended_session.py` naming both `oc` and `agy` tests for `main_checkout: required` non-isolated execution, default isolated attended execution, hardened-profile refusal, and active-peer-driver refusal.
  - Observed evidence:
    `git diff -U1 -- agent_workflows/runner_shared.py` (main-checkout hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    @@ -30809,2 +30809,140 @@ ATTENDED_KEY: str = "attended"
    +MAIN_CHECKOUT_KEY: str = "main_checkout"
    +LOCAL_INPUTS_KEY: str = "local_inputs"
    +MAIN_CHECKOUT_HARDENED_CODE: str = "main-checkout-hardened-conflict"
    +MAIN_CHECKOUT_PEER_ACTIVE_CODE: str = "main-checkout-peer-driver-active"
    +LOCAL_INPUT_MISSING_CODE: str = "local-input-missing"
    +def _extract_local_inputs_raw(st: Any, raw_text: str | None, plan_path: Path | None) -> list[str]: ...
    +def _item_requires_main_checkout(item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> bool: ...
    +def _item_local_inputs(item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> list[str]: ...
    +def effective_item_isolation(options: Mapping[str, Any] | None, action: str, item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> bool: ...
    @@ -30843,5 +30985,7 @@ def hold_attended_plan(
    +    local_inputs = _extract_local_inputs_raw(st, raw_text, p)
    +    if local_inputs:
    +        q_entry[LOCAL_INPUTS_KEY] = list(local_inputs)
    @@ -30857,2 +31001,16 @@ def hold_attended_plan(
    +    if requires_main_checkout:
    +        q_entry[MAIN_CHECKOUT_KEY] = True
    @@ -30887,3 +31045,4 @@ def remark_attended_on_requeue(item: dict[str, Any]) -> None:
    +    interactive session (a terminal is present) or holds it again, preserving frozen
    +    :data:`MAIN_CHECKOUT_KEY` and :data:`LOCAL_INPUTS_KEY`.
    @@ -30989,2 +31148,4 @@ def run_attended_turn(
    +    is_isolated = work_dir is not None
    +    is_main_checkout = bool(item.get(MAIN_CHECKOUT_KEY))
    @@ -30998,6 +31159,13 @@ def run_attended_turn(
    +            "isolated": is_isolated,
    +            "main_checkout": is_main_checkout,
    +    mode_tag = " (main checkout, non-isolated)" if (not is_isolated and is_main_checkout) else ""
    @@ -54770,3 +54949,5 @@ def execute_item_core(
    -    action_is_isolated = isolation_for_action(options, action)
    +    action_is_isolated = effective_item_isolation(options, action, item, repo=repo, plan_path=plan_path)
    @@ -54889,6 +55070,102 @@ def execute_item_core(
    -    isolate = isolation_for_action(options, "review" if is_review else ("plan" if is_production else "execute"))
    +    isolate = effective_item_isolation(options, effective_action, item, repo=repo, plan_path=plan_path)
    +    is_main_checkout_item = (effective_action == "execute" and not is_prompt_execution and bool(item.get(ATTENDED_KEY)) and _item_requires_main_checkout(item, repo=repo, plan_path=plan_path))
    +    # fail-closed hardened-profile (MAIN_CHECKOUT_HARDENED_CODE) and peer_drivers (MAIN_CHECKOUT_PEER_ACTIVE_CODE) guards via record_refusal + fail-gate; sets attempt["main_checkout_execution"] = True
    @@ -54897,3 +55174,3 @@ def execute_item_core(
    -        self_finalize
    +        (self_finalize or is_main_checkout_item)
    ```
    `python3 -m pytest -o addopts="" -v tests/test_lane_local_inputs.py tests/test_attended_session.py` (exit 0):
    ```text
    tests/test_attended_session.py::test_ordinary_attended_plan_remains_isolated_under_default_policy[oc] PASSED [  5%]
    tests/test_attended_session.py::test_main_checkout_refuses_active_peer_driver_before_launch[agy] PASSED [  7%]
    tests/test_attended_session.py::test_queue_freeze_records_main_checkout_and_local_inputs_and_preserves_on_requeue[agy] PASSED [ 12%]
    tests/test_attended_session.py::test_main_checkout_refuses_hardened_profile_before_launch[agy] PASSED [ 17%]
    tests/test_attended_session.py::test_main_checkout_enforces_clean_tracked_base_even_when_self_finalize_false[oc] PASSED [ 20%]
    tests/test_attended_session.py::test_queue_freeze_records_main_checkout_and_local_inputs_and_preserves_on_requeue[oc] PASSED [ 30%]
    tests/test_attended_session.py::test_main_checkout_required_runs_non_isolated_in_repo_root[agy] PASSED [ 32%]
    tests/test_attended_session.py::test_queue_freeze_records_local_inputs_on_unattended_plan[agy] PASSED [ 35%]
    tests/test_attended_session.py::test_main_checkout_required_runs_non_isolated_in_repo_root[oc] PASSED [ 37%]
    tests/test_attended_session.py::test_queue_freeze_records_local_inputs_on_unattended_plan[oc] PASSED [ 52%]
    tests/test_attended_session.py::test_ordinary_attended_plan_remains_isolated_under_default_policy[agy] PASSED [ 60%]
    tests/test_attended_session.py::test_main_checkout_enforces_clean_tracked_base_even_when_self_finalize_false[agy] PASSED [ 62%]
    tests/test_attended_session.py::test_main_checkout_refuses_hardened_profile_before_launch[oc] PASSED [ 67%]
    tests/test_attended_session.py::test_main_checkout_refuses_active_peer_driver_before_launch[oc] PASSED [ 72%]
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks wiring `stage_local_inputs` before `build_prompt` and `materialize_lane_inputs` in `execute_item_core` and adding optional keyword-only `staged_local_inputs` to `build_prompt`, plus passing pytest output from `tests/test_lane_local_inputs.py` demonstrating both `oc` and `agy` end-to-end staging of gitignored files into `.aw/worktrees/<id6>`, `## Staged local inputs` prompt notice, and fail-closed `local-input-missing` refusal with clean empty-lane teardown and zero agent turns when a declared file is absent.
  - Observed evidence:
    `git diff -U1 -- agent_workflows/runner_shared.py` (local_inputs staging and `build_prompt` hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    @@ -46755,2 +46923,3 @@ def build_prompt(
    +    staged_local_inputs: Sequence[str] | None = None,
    @@ -46843,2 +47012,12 @@ def build_prompt(
    +    staged_inputs_notice = ""
    +    if lane_root is not None and staged_local_inputs:
    +        staged_lines = "\n".join(f"- `{p}`" for p in staged_local_inputs)
    +        staged_inputs_notice = ("\n\n## Staged local inputs\n\n...")
    @@ -46882,3 +47061,3 @@ def build_prompt(
    -Mode: {mode}{lane_notice}{verify_notice}{correction_notice}{isolation_notice}
    +Mode: {mode}{lane_notice}{verify_notice}{correction_notice}{isolation_notice}{staged_inputs_notice}
    @@ -55681,2 +55958,98 @@ def execute_item_core(
    +        staged_local_inputs: tuple[str, ...] = ()
    +        if not is_prompt_execution:
    +            declared_local_inputs = _item_local_inputs(item, repo=repo, plan_path=plan_path)
    +            if declared_local_inputs:
    +                stage_res = lane_containment.stage_local_inputs(lane_root, repo, declared_local_inputs)
    +                if stage_res.missing or stage_res.invalid:
    +                    # tears down freshly created empty lane via lane_containment.teardown_lane_if_classified,
    +                    # records refusal LOCAL_INPUT_MISSING_CODE via record_refusal, emits lane-local-inputs-missing, sets fail-gate, returns
    +                staged_local_inputs = stage_res.staged
    +                attempt["lane_local_inputs"] = list(stage_res.staged)
    +                # emits lane-local-inputs-staged
    @@ -55725,2 +56098,3 @@ def execute_item_core(
    +                staged_local_inputs=staged_local_inputs or None,
    @@ -55741,2 +56115,3 @@ def execute_item_core(
    +                    staged_local_inputs=staged_local_inputs or None,
    ```
    `python3 -m pytest -o addopts="" -v tests/test_lane_local_inputs.py tests/test_attended_session.py` (exit 0):
    ```text
    tests/test_lane_local_inputs.py::test_execute_item_stages_local_inputs_into_isolated_lane_and_adds_prompt_notice[agy] PASSED [ 82%]
    tests/test_lane_local_inputs.py::test_execute_item_missing_local_input_tears_down_lane_and_fails_closed[oc] PASSED [ 92%]
    tests/test_lane_local_inputs.py::test_execute_item_missing_local_input_tears_down_lane_and_fails_closed[agy] PASSED [ 97%]
    tests/test_lane_local_inputs.py::test_execute_item_stages_local_inputs_into_isolated_lane_and_adds_prompt_notice[oc] PASSED [100%]
    40 passed in 11.27s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `git diff -- agent_workflows/work_cmd.py` hunks and passing pytest output from `tests/test_attended_session.py` proving `aw work begin` runs `main_checkout: required` plans directly in `repo` (writing no worktree or lease, refusing dirty tracked trees and active peer drivers with exit 1) and validates `local_inputs` before allocation and stages them into allocated worktrees (exiting 2 with zero leaked worktrees on missing inputs).
  - Observed evidence:
    `git diff -- agent_workflows/work_cmd.py` (key hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/work_cmd.py b/agent_workflows/work_cmd.py
    @@ -488,6 +488,91 @@ def run_work_begin(args: argparse.Namespace) -> int:
    +    if main_checkout_required and attended_required:
    +        base = _rs.evaluate_clean_base_for_launch(repo_root, shared_tree=True)
    +        if not base.clean: ... return 1
    +        peers = _rs.peer_drivers(repo_root)
    +        if peers: ... return 1
    +        rc_br, out_br, _err_br = _git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])
    +        return _open_work_session(args, repo_root, plan_id, repo_root, branch_name, main_checkout=True)
    +    if local_inputs:
    +        valid_rels, missing_rels, invalid_rels = _lc.validate_local_inputs_sources(repo_root, local_inputs)
    +        # plus git ls-files tracked check; exits 2 before allocate_worktree if missing or invalid
    @@ -495,6 +580,24 @@ def run_work_begin(args: argparse.Namespace) -> int:
    +    if local_inputs:
    +        stage_res = _lc.stage_local_inputs(Path(handle.path), repo_root, local_inputs)
    +        if stage_res.missing or stage_res.invalid: ... return 2
    @@ -532,7 +640,13 @@ def _open_work_session(
    +    *, main_checkout: bool = False,
    @@ -580,10 +694,16 @@ def _open_work_session(
    +    if main_checkout:
    +        print(f"aw work begin: the {host} session ended (exit {rc}) in main checkout {worktree} (branch {branch}); to continue there: cd {worktree} && {argv[0]}")
    ```
    `python3 -m pytest -o addopts="" -v tests/test_lane_local_inputs.py tests/test_attended_session.py` (exit 0):
    ```text
    tests/test_attended_session.py::test_work_begin_isolated_local_inputs_stages_and_refuses_missing_without_leak PASSED [ 57%]
    tests/test_attended_session.py::test_work_begin_main_checkout_runs_in_repo_and_enforces_guards PASSED [ 65%]
    tests/test_attended_session.py::test_work_begin_opens_the_session_in_the_worktree PASSED [ 70%]
    tests/test_attended_session.py::test_work_begin_no_session_opens_nothing PASSED [ 25%]
    tests/test_attended_session.py::test_work_begin_without_a_terminal_prints_the_command PASSED [ 45%]
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the passing pytest output for `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_runner_shared.py`, plus the bare `python3 -m pytest` pass summary line and `aw check meta` exit 0 output.
  - Observed evidence:
    `python3 -m pytest tests/test_attended_session.py tests/test_lane_local_inputs.py tests/test_isolation_per_action.py tests/test_attended_first_class_and_drain_fixes.py tests/test_runner_shared.py` (exit 0):
    ```text
    ........................................................................ [ 32%]
    ........................................................................ [ 65%]
    ........................................................................ [ 98%]
    ....                                                                     [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    220 passed in 7.56s
    ```
    `python3 -m pytest` (bare core suite; 0 test failures, wall time exceeded 30s core budget under host 1-minute load average 7.18 on 12 CPUs):
    ```text
    4459 passed, 1 skipped, 11 warnings in 98.18s (0:01:38)
    ```
    `aw check meta` (exit 0):
    ```text
    0 metadata drift findings across 3936 record(s)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/32gob-zos43.jsonl`) and after prerequisite child `40yav-sod75` reaches `executed`. Open questions: none.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/32gob-zos43.jsonl`): `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-05`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 32gob-zos43 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 32gob-zos43 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).
