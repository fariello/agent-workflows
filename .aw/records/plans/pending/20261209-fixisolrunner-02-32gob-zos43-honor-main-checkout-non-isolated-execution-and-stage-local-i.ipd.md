---
id: 32gob-zos43
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/32gob-zos43.jsonl; use `aw show 32gob-zos43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Honor main_checkout non-isolated execution and stage local_inputs in runners and aw work begin

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Graduate part 2 of open backlog item `61yor-giy46` (`.aw/records/backlog/open/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) so `aw agy run`, `aw oc run` (through the shared `agent_workflows/runner_shared.py` queue and execution core), and `aw work begin` honor `main_checkout: required` by running directly in the main checkout without worktree isolation, and honor `local_inputs` by staging declared gitignored main-checkout files safely into isolated lane worktrees before worker launch.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Local-input lane staging and manifest accounting

- [ ] E-01 Add `LOCAL_INPUTS_MANIFEST_REL`, `LocalInputsStagingResult`, and `stage_local_inputs` (proposed) in `agent_workflows/lane_containment.py`, and update `agent_workflows/lane_containment.py::driver_written_lane_paths` to account for the manifest and digest-verified untouched staged local inputs.
  - Depends on: none
  - Expected outcome: `stage_local_inputs(lane_root, repo, local_inputs)` validates each path with `ipd_schema.validate_local_input_path`, enforces containment and no-symlink checks on both `repo` and `lane_root`, reports any missing or non-regular source files in `missing` without fabricating them, copies existing regular files atomically (`_atomic_write_bytes`, never hardlink or symlink, mode `0444`), writes `.aw/state/local-inputs-staged.json` with per-path SHA-256 digests, and `driver_written_lane_paths` includes the manifest and only digest-verified untouched copies so `inventory_lane` teardown stays clean while preserving any worker-modified file.
  - Execution state: pending

### Task group 2: Shared runner isolation decision, preflight guards, and local-input wiring

- [ ] E-02 Extend `agent_workflows/runner_shared.py::hold_attended_plan`, `remark_attended_on_requeue`, and queue-freeze recording with `MAIN_CHECKOUT_KEY` and `LOCAL_INPUTS_KEY`, add `effective_item_isolation` (proposed), and wire `main_checkout: required` non-isolated execution plus fail-closed preflight guards into `agent_workflows/runner_shared.py::execute_item_core` and `run_attended_turn`.
  - Depends on: E-01
  - Expected outcome: Queue entries record `main_checkout: True` when the plan declares `main_checkout: required` and `local_inputs: [...]` when declared. In `execute_item_core`, `effective_item_isolation` returns `False` for an attended execute item carrying `main_checkout: required` (checked at both `action_is_isolated` and `isolate`, with defense-in-depth metadata lookup), so no worktree is allocated, `build_prompt` runs with `lane_root=None` (omitting `## Work here` isolation prohibitions), `evaluate_clean_base_for_launch(..., shared_tree=True)` enforces tracked cleanliness while allowing gitignored files, `driver_begin(..., isolated=False)` records a non-isolated receipt, and `run_attended_turn` launches in the main checkout with an explicit main-checkout banner and `events.jsonl` metadata (`isolated: False`, `main_checkout: True`). Before launch, `execute_item_core` fails closed (`fail-gate`) if `options.get("execution_profile") == "hardened"` (`main-checkout-hardened-conflict`) or if `peer_drivers(repo, exclude_run_dir=run_dir)` finds any live or unprobeable peer driver (`main-checkout-peer-driver-active`). Ordinary `attended: required` plans without `main_checkout: required` remain isolated.
  - Execution state: pending

- [ ] E-03 Wire `agent_workflows/lane_containment.py::stage_local_inputs` into the isolated execute-lane preparation block of `agent_workflows/runner_shared.py::execute_item_core`, emit a local-inputs prompt notice in `build_prompt`, and fail closed before launch when any declared local input is missing or invalid.
  - Depends on: E-01, E-02
  - Expected outcome: For any isolated execute turn whose plan declares `local_inputs`, `execute_item_core` stages each file from `repo` into `lane_root` before launching the worker, records `attempt["lane_local_inputs"]` and event `lane-local-inputs-staged`, appends a concise notice in the worker prompt listing the staged lane-relative paths, and on missing/invalid inputs tears down the clean empty worktree (if freshly allocated and empty), records refusal code `local-input-missing` and event `lane-local-inputs-missing` naming the missing paths, sets `fail-gate`, and returns without launching a session.
  - Execution state: pending

### Task group 3: `aw work begin` parity

- [ ] E-04 Update `agent_workflows/work_cmd.py::run_work_begin` and `_open_work_session` so plans with `main_checkout: required` run directly in `repo_root` without allocating a worktree (after checking clean tracked base and no active peer drivers) and plans with `local_inputs` stage their declared files into the allocated worktree (failing closed exit 2 if any input is missing).
  - Depends on: E-01, E-02
  - Expected outcome: `aw work begin <id6>` opens the interactive session (or prints the `cd <repo_root> && ...` command under `--no-session` / non-interactive) directly in `repo_root` when `main_checkout: required` is set and the tracked tree is clean with no active peer drivers; refuses exit 1 or 2 when tracked files are dirty or peer drivers are active; and for isolated plans declaring `local_inputs`, stages every declared file into the allocated worktree before opening the session or exits 2 naming missing files.
  - Execution state: pending

### Task group 4: Behavioral regression tests across `oc`, `agy`, `lane_containment`, and `aw work begin`

- [ ] E-05 Add behavioral tests in `tests/test_attended_session.py` (parametrized across both `oc` and `agy`) and `tests/test_lane_local_inputs.py` covering `main_checkout: required` non-isolated execution, ordinary `attended: required` default isolation preservation, hardened-profile and active-peer-driver refusals, `local_inputs` staging and missing-input fail-closed refusals, `inventory_lane` teardown with untouched vs modified staged local inputs, and `aw work begin` parity.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All new and existing tests in `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and the full bare `python3 -m pytest` suite pass.
  - Execution state: pending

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
    I -->|No| F
    I -->|Yes| J["Allocate lane worktree; materialize_lane_inputs"]
    J --> K{"Plan declares local_inputs?"}
    K -->|No| M["Build lane prompt and launch worker"]
    K -->|Yes| L["stage_local_inputs from repo into lane_root"]
    L --> N{"All declared local_inputs present and valid?"}
    N -->|No| R3["Teardown clean empty lane; refuse fail-gate (local-input-missing)"]
    N -->|Yes| O["Record lane-local-inputs-staged and add prompt notice"]
    O --> M
```

### Detailed changes

1. **`agent_workflows/lane_containment.py` (`E-01`)**:
   - Define `LOCAL_INPUTS_MANIFEST_REL = ".aw/state/local-inputs-staged.json"`.
   - Define `LocalInputsStagingResult` (`NamedTuple` or dataclass) carrying `staged: tuple[str, ...]`, `missing: tuple[str, ...]`, `invalid: tuple[str, ...]`, `manifest_path: Path | None`, and `digests: dict[str, str]`.
   - Implement `stage_local_inputs(lane_root: Path, repo: Path, local_inputs: Sequence[str]) -> LocalInputsStagingResult` (proposed):
     - Validate each entry with `ipd_schema.validate_local_input_path`; record invalid entries in `invalid`.
     - For each valid normalized relative path `rel`:
       - Verify `_assert_no_symlink_components(repo_res, Path(rel))` and `_assert_no_symlink_components(lane_res, Path(rel))`, plus `src.resolve().relative_to(repo_res)` and `dst.resolve().relative_to(lane_res)`.
       - If `src` does not exist, is a symlink, or is not a regular file, append `rel` to `missing`.
       - Otherwise copy bytes atomically into `dst` (unsealing `dst` if it already exists from a prior attempt), seal `dst` mode `0444`, compute `_sha256_file(dst)`, and record `digests[rel] = digest`.
     - If `missing` or `invalid` is non-empty, do not write a misleading complete manifest; return the result so the caller fails closed.
     - Otherwise write `lane_root / LOCAL_INPUTS_MANIFEST_REL` atomically with `{"schema_version": 1, "inputs": {rel: digest, ...}}`.
   - Implement `read_local_inputs_manifest(lane_root: Path | str) -> dict[str, str]` (proposed) and update `driver_written_lane_paths(lane_root)` to add `LOCAL_INPUTS_MANIFEST_REL` (after containment and no-symlink verification) plus each `rel` listed in the manifest whose file under `lane_root` is a non-symlink regular file staying within `lane_root.resolve()` with a matching SHA-256 digest.
2. **`agent_workflows/runner_shared.py` (`E-02`, `E-03`)**:
   - Define `MAIN_CHECKOUT_KEY = "main_checkout"`, `LOCAL_INPUTS_KEY = "local_inputs"`, `MAIN_CHECKOUT_HARDENED_CODE = "main-checkout-hardened-conflict"`, `MAIN_CHECKOUT_PEER_ACTIVE_CODE = "main-checkout-peer-driver-active"`, and `LOCAL_INPUT_MISSING_CODE = "local-input-missing"`.
   - In `hold_attended_plan`: read `main_checkout` and `local_inputs` from the plan's metadata state `st.fields` (falling back to `ipd_schema.plan_requires_main_checkout` / `parse_local_inputs` on `raw_text` when needed). Always record `q_entry[LOCAL_INPUTS_KEY] = list(local_inputs)` when non-empty (applies to unattended and attended execute items alike), and record `q_entry[MAIN_CHECKOUT_KEY] = True` when `main_checkout == "required"` (when `interactive=True` and `attended` is set, or preserve on hold so `remark_attended_on_requeue` restores it).
   - Add `effective_item_isolation(options: Mapping[str, Any] | None, action: str, item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> bool` (proposed):
     - Call `base = isolation_for_action(options, action)`.
     - If `not base` or `action != "execute"` or not isinstance(item, Mapping): return `base`.
     - Check whether the item is attended (`bool(item.get(ATTENDED_KEY))`) and requires main checkout (`bool(item.get(MAIN_CHECKOUT_KEY))` or metadata lookup on `(repo, plan_path)` returns `main_checkout == "required"`). If both are true, return `False`.
     - Otherwise return `base`.
   - In `execute_item_core`:
     - Replace both `isolation_for_action(options, action)` (for `action_is_isolated`) and `isolation_for_action(options, ...)` (for `isolate`) with `effective_item_isolation(..., repo=repo, plan_path=plan_path)`.
     - Track `is_main_checkout_item = (action == "execute" and bool(item.get(ATTENDED_KEY)) and not isolate and isolation_for_action(options, "execute"))`.
     - When `is_main_checkout_item`:
       - If `str(options.get("execution_profile") or "").strip().lower() == "hardened"`, refuse `fail-gate` with code `MAIN_CHECKOUT_HARDENED_CODE`, emit event `main-checkout-refused`, print a clear error, save state, and return before launch.
       - Check `peers = peer_drivers(repo, exclude_run_dir=run_dir)`; if `peers` is non-empty, refuse `fail-gate` with code `MAIN_CHECKOUT_PEER_ACTIVE_CODE` naming the peer run ID(s)/PID(s), emit event `main-checkout-refused`, save state, and return before launch.
       - Record `attempt["main_checkout_execution"] = True`.
     - In `run_attended_turn`: record `"isolated": work_dir is not None` and `"main_checkout": bool(item.get(MAIN_CHECKOUT_KEY))` in `attended-session-start`, and print `(main checkout, non-isolated)` in the stderr pause banner when `work_dir is None` and `item.get(MAIN_CHECKOUT_KEY)` is true.
     - In the isolated execute-lane preparation block (`if work_dir and not is_review and not is_production:`):
       - Resolve `local_inputs` from `item.get(LOCAL_INPUTS_KEY)` or plan metadata on `repo` / `plan_path`.
       - When non-empty, call `lane_containment.stage_local_inputs(lane_root, repo, local_inputs)`.
       - If `res.missing` or `res.invalid`: tear down `wt_handle` via `lane_containment.teardown_lane_if_classified` if freshly created and empty, record `fail-gate` with refusal code `LOCAL_INPUT_MISSING_CODE` naming every missing/invalid path and remedy, emit event `lane-local-inputs-missing`, save state, and return before launching the worker.
       - Otherwise record `attempt["lane_local_inputs"] = list(res.staged)`, emit event `lane-local-inputs-staged`, and pass `staged_local_inputs=res.staged` into `build_prompt` so the prompt includes a concise `## Staged local inputs` block listing each lane-relative path copied from the main checkout.
3. **`agent_workflows/work_cmd.py` (`E-04`)**:
   - In `run_work_begin`: inspect `plan_state.fields` for `main_checkout` and `local_inputs`.
   - When `main_checkout == "required"` and `attended == "required"`:
     - Check `runner_shared.evaluate_clean_base_for_launch(repo_root, shared_tree=True)`; if not clean, print the refusal reason naming dirty tracked paths and return exit 1.
     - Check `runner_shared.peer_drivers(repo_root)`; if any live/unprobeable peer driver is active, print the peer details and return exit 1.
     - Skip `worktree_lease.allocate_worktree`, print an explicit message that the plan runs directly in the main checkout (non-isolated), and call `_open_work_session(args, repo_root, plan_id, repo_root, branch_name, main_checkout=True)` (updating the post-session footer so it does not claim a worktree branch was created).
   - Otherwise (isolated worktree allocated): when `local_inputs` is non-empty, call `lane_containment.stage_local_inputs(Path(handle.path), repo_root, local_inputs)`; if any paths are missing or invalid, print the exact missing/invalid paths and return exit 2 before opening the session.
4. **`tests/test_attended_session.py` and `tests/test_lane_local_inputs.py` (`E-05`)**:
   - In `tests/test_attended_session.py`:
     - Parametrized over `["oc", "agy"]`:
       - Test that an `attended: required` + `main_checkout: required` plan executes with `self_finalize=True` and default `isolate_execute=True` directly in `repo` (cwd == `repo.resolve()`, no `.aw/worktrees/<id6>` directory created, prompt omits `## Work here` / `ISOLATED GIT WORKTREE`, gitignored main-checkout file is readable by the fake agent, `attempt["main_checkout_execution"] is True`, and `attended-session-start` records `isolated: False, main_checkout: True`).
       - Test that an ordinary `attended: required` plan WITHOUT `main_checkout: required` still runs inside `.aw/worktrees/<id6>` under `self_finalize=True` and default isolation (preserving D176).
       - Test fail-closed refusals before launch when `main_checkout: required` runs under `execution_profile="hardened"` (`main-checkout-hardened-conflict`) or when an active peer `driver.lock` exists (`main-checkout-peer-driver-active`), proving zero interactive session launches occur.
       - Test `aw work begin` for `main_checkout: required` (runs in `repo` without creating `.aw/worktrees/<id6>`, refuses dirty tracked tree) and for isolated `local_inputs` (stages gitignored file into `.aw/worktrees/<id6>`, exits 2 when missing).
   - In `tests/test_lane_local_inputs.py`:
     - Test `stage_local_inputs` happy path (stages gitignored `.aw/records/history.jsonl` and `.aw/state/durable/migrations/m0001/descriptions.jsonl` into lane worktree as `0444` copies with `.aw/state/local-inputs-staged.json` SHA-256 digests), missing-file refusal, symlink escape refusal, and `..` / absolute / `.git` refusal.
     - Test `driver_written_lane_paths` and `inventory_lane` teardown: untouched staged local inputs allow clean teardown (`torn_down=True`), whereas a worker-modified staged file is preserved (`torn_down=False`).
     - Test `execute_item` end-to-end across `oc` and `agy` for an isolated plan declaring `local_inputs`: fake agent reads staged gitignored files inside `.aw/worktrees/<id6>`, prompt includes `## Staged local inputs`, and missing input fails closed with `local-input-missing` without launching the agent.

## Deferred / out of scope (with reason)

- IPD metadata registry, schema, linter, and scaffold/set CLI flags for `main_checkout` and `local_inputs`: owned by prerequisite child `40yav-sod75` (Order 01).
  - Carrier: 40yav-sod75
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
3. `aw check meta` and `aw ipd lint --phase pre-transition 32gob-zos43`

## Spec / documentation sync

Deferred to child `76dar-zut26` (Order 03), which updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`.

## Open questions

None. Repository evidence in `DECISIONS.md` D176, `GEMINI.md` Rule 1, `agent_workflows/runner_shared.py::execute_item_core`, `agent_workflows/runners/oc.py::_apply_execution_profile`, and `agent_workflows/lane_containment.py::driver_written_lane_paths` settles the isolation rules, fail-closed guards, and manifest-backed teardown contract.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/lane_containment.py` hunks showing `LOCAL_INPUTS_MANIFEST_REL`, `stage_local_inputs`, `read_local_inputs_manifest`, and the `driver_written_lane_paths` update, plus passing pytest output for `tests/test_lane_local_inputs.py` proving atomic `0444` staging, symlink/traversal refusal, clean teardown when untouched, and preservation when modified.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks for `hold_attended_plan`, `remark_attended_on_requeue`, `effective_item_isolation`, `execute_item_core` main-checkout guards, and `run_attended_turn`, plus passing pytest output for `tests/test_attended_session.py` naming both `oc` and `agy` tests for `main_checkout: required` non-isolated execution, default isolated attended execution, hardened-profile refusal, and active-peer-driver refusal.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks wiring `stage_local_inputs` and the `## Staged local inputs` prompt notice in `execute_item_core` / `build_prompt`, plus passing pytest output from `tests/test_lane_local_inputs.py` demonstrating both `oc` and `agy` end-to-end staging of gitignored files into `.aw/worktrees/<id6>` and fail-closed `local-input-missing` refusal with zero agent turns when a declared file is absent.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the `git diff -- agent_workflows/work_cmd.py` hunks and passing pytest output from `tests/test_attended_session.py` proving `aw work begin` runs `main_checkout: required` plans directly in `repo` (refusing dirty tracked trees and active peer drivers) and stages `local_inputs` into allocated worktrees (exiting 2 on missing inputs).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the passing pytest output for `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, `tests/test_isolation_per_action.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and `tests/test_runner_shared.py`, plus the bare `python3 -m pytest` pass summary line and `aw check meta` exit 0 output.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/32gob-zos43.jsonl`) and after prerequisite child `40yav-sod75` reaches `executed`. Open questions: none.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/32gob-zos43.jsonl`): `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`, `tests/test_attended_session.py`, `tests/test_lane_local_inputs.py`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-05`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 32gob-zos43 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 32gob-zos43 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).
