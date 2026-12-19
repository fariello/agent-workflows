---
id: 26zef-nib52
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/26zef-nib52.jsonl; use `aw show 26zef-nib52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix correctness, isolation, and signal-handling bugs in aw-model-compare

## Goal

Fix ten empirically verified defects in `agent_workflows/model_compare.py` (`aw-model-compare`) discovered during an `/assess-bugs` review: self-snapshotting of `--out`, fail-open records-backend checks, broken `prompt` agent flags, unparseable `--json` output, unreachable non-branch `--rev` commits, non-atomic bundle allocation, orphaned failed-snapshot directories, broken `clean --older-than` filtering, subprocess streaming and signal-handling defects, and incomplete crash and parked-branch harvesting. Add behavioral regression tests for every fix in `tests/test_model_compare.py` and update `tools/README.md` to match the updated bundle layout and cleanup behavior.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item covers one focused concern with a matching `V-*` validation check. Accepted execution states: blocked, failed, pending, performed; terminal gate demands `performed`.

### Task group 1: Snapshot isolation and pre-flight integrity

- [x] E-01 Harden `agent_workflows/model_compare.py::check_records_backend_safe`, `agent_workflows/model_compare.py::create_point_in_time_snapshot`, and `agent_workflows/model_compare.py::cmd_run` pre-flight snapshot handling (fixes B-01, B-02, B-05, B-07).
  - Depends on: none
  - Expected outcome:
    1. `agent_workflows/model_compare.py::check_records_backend_safe` fails closed by raising `agent_workflows/model_compare.py::CompareError` whenever `agent_workflows/project_context.py::resolve_project_context` raises any configuration, schema, security, or I/O error (`ValueError`, `ProjectContextError`, `ConflictingConfigurationError`, `PathSecurityError`, `OSError`, or any other `Exception`). Remove the bare `except Exception: return "repository"` fallback.
    2. `agent_workflows/model_compare.py::create_point_in_time_snapshot` accepts an optional `exclude_roots: Sequence[Path] = ()` parameter, and `agent_workflows/model_compare.py::cmd_run` passes `[compare_dir]`. Resolve both `source_repo` and each root in `exclude_roots` before deriving repo-relative exclusion prefixes, and skip every untracked path inside any resolved excluded root so `--out` inside a non-ignored subdirectory of `source_repo` cannot be captured into the snapshot commit (even through symlinked paths).
    3. When `target_sha` is absent from `snapshot_git` after `git clone --bare --no-local --no-tags` (for example `--rev <tag>` pointing to a commit not reachable from any local branch), `agent_workflows/model_compare.py::create_point_in_time_snapshot` runs `git --git-dir <snapshot_git> fetch --no-tags -- <source_repo> <target_sha>` before verifying `cat-file -e <target_sha>^{commit}`.
    4. `agent_workflows/model_compare.py::cmd_run` resolves `--rev` (via `git rev-parse --verify <rev>^{commit}`) and rejects `--rev` resolving to a commit other than `HEAD` whenever `--with-uncommitted` or `--with-untracked` is set. Perform both checks before the `--dry-run` return and before `compare_dir` allocation. Wrap the initial marker write through `create_point_in_time_snapshot` completion in `try...except BaseException:` so any pre-run failure or interrupt deletes `.work/` and removes the unstarted `compare_dir` before re-raising, never leaving an orphaned `status: "running"` directory.
  - Execution state: performed

### Task group 2: Atomic bundle allocation and machine-readable JSON output

- [x] E-02 Make bundle allocation atomic and keep `aw-model-compare run --json` stdout strictly valid JSON (fixes B-04, B-06).
  - Depends on: E-01
  - Expected outcome:
    1. Extract a new helper `agent_workflows/model_compare.py::allocate_compare_dir(compare_root: Path, base_id: str) -> Tuple[str, Path]` (proposed symbol) that reserves `compare_dir` atomically via `mkdir(parents=True, exist_ok=False)` across suffix 1 (bare `base_id`) through 99 (`f"{base_id}-{suffix}"`) and raises `agent_workflows/model_compare.py::CompareError` if all 99 candidates exist (matching `agent_workflows/runner_shared.py::mint_run_dir`).
    2. In `agent_workflows/model_compare.py::cmd_run`, keep `--dry-run` read-only (compute the preview `compare_id` and `compare_dir` without creating `compare_root` or `compare_dir`). Call `allocate_compare_dir` only on non-dry-run execution after pre-flight validation, and construct `run_label` and `commands_by_slug` using the allocated `compare_id` so `--label` never carries a stale colliding ID.
    3. When `args.json` is set in `agent_workflows/model_compare.py::cmd_run`, force `stream_to_console=False` and route human progress lines (`Comparison:`, `[i/N] START`, `[i/N] OK`) in `cmd_run` and `agent_workflows/model_compare.py::_execute_one_model` to `sys.stderr` (or suppress them) so `stdout` contains only the single JSON object emitted by `json.dumps(marker_payload, indent=2)`.
  - Execution state: performed

### Task group 3: Host-aware runner flags and conflict checks

- [x] E-03 Fix per-host `prompt` agent flag mapping and expand conflicting runner flag checks in `agent_workflows/model_compare.py::validate_runner_args` and `agent_workflows/model_compare.py::build_model_command` (fixes B-03).
  - Depends on: none
  - Expected outcome:
    1. Add `--agent`, `--oc-agent`, and `--kiro-agent` to `agent_workflows/model_compare.py::CONFLICTING_RUNNER_FLAGS` so `agent_workflows/model_compare.py::validate_runner_args` rejects them fail-closed as its error message already states.
    2. In `agent_workflows/model_compare.py::build_model_command`, handle `spec.agent` explicitly by subcommand and host:
       - When `subcmd == "prompt"`: emit `--oc-agent <agent>` for `oc`, emit `--kiro-agent <agent>` for `kiro`, and raise `agent_workflows/model_compare.py::CompareError` fail-closed for `agy` or `codex` (which accept no agent flag on `prompt`).
       - When `subcmd` is in `agent_workflows/model_compare.py::LABEL_SUPPORTED_SUBCOMMANDS` (`run`, `runipd`, `runagy`, `review`): emit `--agent <agent>` only when `agent_workflows/runner_profiles.py::RUNNER_REGISTRY[spec.host].supports_agent` is true, and raise `CompareError` fail-closed otherwise.
       - When `subcmd` is any other subcommand (such as `resume`, `integrate`, `status`, or `report`): raise `CompareError` fail-closed when `spec.agent` is set.
  - Execution state: performed

### Task group 4: Subprocess streaming, signal safety, and harvesting integrity

- [x] E-04 Fix console streaming fallback, `SIGINT` and `SIGTERM` lifecycle safety, and complete crash and parked-branch artifact harvesting in `agent_workflows/model_compare.py::_run_model_subprocess`, `agent_workflows/model_compare.py::cmd_run`, `agent_workflows/model_compare.py::_execute_one_model`, and `agent_workflows/model_compare.py::harvest_model_artifacts` (fixes B-09, B-10).
  - Depends on: E-01, E-02
  - Expected outcome:
    1. In `agent_workflows/model_compare.py::_run_model_subprocess`, write streamed bytes to `sys.stdout.buffer` when `sys.stdout` exposes a `.buffer` attribute. When `sys.stdout` has no `.buffer` attribute (for example `io.StringIO`), decode streamed chunks through an incremental UTF-8 decoder (`codecs.getincrementaldecoder("utf-8")("replace")`), write decoded text to `sys.stdout`, and flush `decoder.decode(b"", final=True)` at EOF so multi-byte UTF-8 characters split across 4096-byte reads are preserved.
    2. In `agent_workflows/model_compare.py::_run_model_subprocess`, coordinate child process-group termination through a single `threading.Lock` and `signaled` flag shared between the `KeyboardInterrupt` handler and `_watch_stop` (for example via a shared lock-guarded termination helper) so a serial `Ctrl+C` or `SIGTERM` sends `SIGINT` at most once, escalates to `SIGKILL` after 5 seconds if needed, never races on `proc.wait()`, and always provides a defined integer `rc` to the caller without `UnboundLocalError`.
    3. In `agent_workflows/model_compare.py::cmd_run`, when running on the main thread and `signal.SIGTERM` exists (`threading.current_thread() is threading.main_thread() and hasattr(signal, "SIGTERM")`), install a temporary `SIGTERM` handler (restored in `finally`) before snapshotting and model execution. On the first `SIGTERM`, set `stop_event` and raise `KeyboardInterrupt` on the main thread so `SIGTERM` triggers pre-run cleanup or child process-group termination, harvesting, and clone and worktree cleanup instead of abandoning orphans; do not re-raise `KeyboardInterrupt` on duplicate `SIGTERM` signals during `finally` cleanup.
    4. In `agent_workflows/model_compare.py::harvest_model_artifacts` and `agent_workflows/model_compare.py::_execute_one_model`:
       - (a) Collect uncommitted untracked non-ignored files in `clone_dir` via `git ls-files --others --exclude-standard -z`, filtering with `agent_workflows/model_compare.py::_is_excluded_untracked` and skipping directories (`is_dir() and not is_symlink()`). When any remain, record their relative paths on `agent_workflows/model_compare.py::ModelOutcome` as `dirty_untracked_files: List[str]` (serialized in `result.json`, keeping `has_dirty_diff` strictly for `dirty.diff`), write the path list to `dirty-untracked.json`, and copy each file under `dirty-untracked/` while enforcing path containment inside `dirty-untracked/` and refusing to dereference symlinks that point outside `clone_dir` (copy symlinks with `follow_symlinks=False` or skip external symlinks).
       - (b) Assign collision-free filenames under `parked/` using a `used_names` set (`f"{base}.diff"`, then `f"{base}-2.diff"`, `f"{base}-3.diff"`, ...) so parked branch names that collide after 64-character `slugify` truncation (or end with a literal `-2`) never overwrite each other.
       - (c) Write `result.json` through a bounded fixed-point helper (up to 3 writes) that updates `outcome.saved_bytes = dir_size_bytes(model_out_dir)` after writing `result.json` until `outcome.saved_bytes` equals `dir_size_bytes(model_out_dir)` across all `result.json` write paths (normal harvest, missing `clone_dir`, and `clone_kept` updates).
  - Execution state: performed

### Task group 5: `clean` filter validation, regression tests, and docs sync

- [x] E-05 Fix `clean --older-than` validation and target intersection in `agent_workflows/model_compare.py::cmd_clean` and `agent_workflows/model_compare.py::_resolve_clean_targets`, add behavioral regression tests covering B-01 through B-10 in `tests/test_model_compare.py`, and update `tools/README.md` (fixes B-08 and locks B-01 through B-10).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome:
    1. Validate `older_than` in both `agent_workflows/model_compare.py::cmd_clean` and `agent_workflows/model_compare.py::_resolve_clean_targets`: reject negative, `NaN`, infinite, or `timedelta`-overflowing values (catching `OverflowError` or checking range) with `agent_workflows/model_compare.py::CompareError` (exit 2).
    2. Apply the `older_than_days` cutoff inside `agent_workflows/model_compare.py::_resolve_clean_targets` even when explicit `targets` are supplied, so `aw-model-compare clean <id> --older-than 14` never deletes a bundle younger than 14 days.
    3. Add dedicated behavioral regression tests in `tests/test_model_compare.py` reproducing and verifying findings B-01 through B-10, including: `--out` inside a non-ignored repo subdir with `--with-untracked`, `check_records_backend_safe` fail-closed error handling, non-branch tagged `--rev` snapshots, `--rev` validation before `--dry-run` and cleanup on snapshot failure, atomic `allocate_compare_dir` exhaustion at 99 and `--dry-run` no-write preservation, strictly JSON `run --json` stdout, per-host `prompt` and `run`/`review` and unsupported-subcommand agent flag mapping and `CONFLICTING_RUNNER_FLAGS`, `io.StringIO` fallback streaming with multi-byte UTF-8, `SIGTERM` child termination and `.work/` cleanup, `dirty-untracked/` harvesting and symlink non-exfiltration, parked-branch collision deduplication, exact `saved_bytes` parity in `result.json`, and `clean <target> --older-than` intersection plus negative/`nan`/`inf`/overflow rejection (behavioral tests only; no `inspect`, `ast`, or regex source-pinning tests).
    4. Update `tools/README.md` under `## \`aw-model-compare\` (side-by-side model comparison harness)` (`### Saved Layout and Safety Boundaries`) to document `dirty-untracked.json`, `dirty-untracked/`, `SIGTERM` cleanup, and `--older-than` filtering with explicit targets.
  - Execution state: performed

## Process Flow (Hardened Snapshot and Run Lifecycle)

```mermaid
flowchart TD
    A["Validate CLI args, records_backend, --rev resolution, and --rev vs dirty flags"] --> B{"--dry-run?"}
    B -->|Yes| C["Print preview plan without creating directories and exit 0"]
    B -->|No| D["Atomically reserve compare_dir (exist_ok=False) and build per-model commands"]
    D --> E["Install SIGTERM handler; write initial marker; create bare snapshot + fetch target_sha (excluding compare_dir)"]
    E -->|Snapshot fails or interrupted| F["Clean .work, remove unstarted compare_dir, restore SIGTERM; exit nonzero"]
    E -->|Snapshot ok| G["Run models (serial or -j N; --json routes progress off stdout)"]
    G --> H["Harvest runs, diffs, bundles, dirty-untracked (symlink-safe), unique parked patches, exact saved_bytes"]
    H --> I["Remove clone worktrees and delete clone in finally"]
    I --> J["Delete snapshot.git, write summary.md + final marker, emit JSON if --json, restore SIGTERM"]
```

## Project conventions discovered (Step 0)

- Repository records root: `aw path records` resolves to `.aw/records` (`records_backend: "repository"`).
- Run records directory: `.aw/workflow-artifacts/` is gitignored by `.aw/.gitignore` (`/workflow-artifacts/`, verified via `git check-ignore -v .aw/workflow-artifacts/`).
- Standalone packaged CLI convention: `aw-model-compare` mirrors `aw-profile` in `pyproject.toml` (`[project.scripts]`) with zero coupling to `agent_workflows/cli.py`.
- Test and typecheck gates: bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), behavioral tests only (no `inspect`, `ast`, or regex source-pinning tests), and `python3 -m mypy agent_workflows`.
- Isolation and commit discipline: all edits occur in an isolated git worktree under `.aw/worktrees/`, commits use `aw commit`, and merges to `main` hold `aw integration-lock`.

## Findings

All ten findings below were verified against `agent_workflows/model_compare.py` (eight reproduced directly via Python or CLI invocations, two verified directly on reachable code paths). Per `.aw/system/workflows/release-review/fix-decision-policy.md`, every finding has `Low` Remediation Risk and is proposed for fixing.

| ID | Severity | Remediation Risk (Axis) | Persona | Area | Finding and verified evidence |
| --- | --- | --- | --- | --- | --- |
| B-01 | High | Low (Functionality) | Data Integrity / QA | `agent_workflows/model_compare.py::create_point_in_time_snapshot`, `agent_workflows/model_compare.py::cmd_run` | When `--out` points to a non-ignored directory inside `source_repo` and `--with-untracked` is passed, `cmd_run` writes `.aw-model-compare.json` and `.work/snapshot.git` before snapshotting and `_is_excluded_untracked` does not exclude `compare_dir`. Reproduced: 23 files from `my-comparisons/compare-.../.aw-model-compare.json` and `.work/snapshot.git/*` were committed into the snapshot. |
| B-02 | High | Low (Security) | Software Engineer / Data Integrity | `agent_workflows/model_compare.py::check_records_backend_safe` | Bare `except Exception: return "repository"` fails open when `agent_workflows/project_context.py::resolve_project_context` raises `ValueError` (unsupported `schema_version`), `ConflictingConfigurationError`, `PathSecurityError`, or `ProjectContextError`. Reproduced: `project.json` with `{"schema_version": 99, "records_backend": "companion"}` caused `check_records_backend_safe` to return `'repository'`. |
| B-03 | High | Low (Functionality) | QA / Integration | `agent_workflows/model_compare.py::build_model_command`, `agent_workflows/model_compare.py::validate_runner_args` | `build_model_command` always emits `--agent <agent>`, but `aw oc prompt` requires `--oc-agent`, `aw kiro prompt` requires `--kiro-agent`, and `aw agy prompt` and `aw codex prompt` accept no agent flag. Reproduced: `aw oc prompt --agent build hi` exited 2 (`unrecognized arguments: --agent hi`). `CONFLICTING_RUNNER_FLAGS` also omits `--agent`, `--oc-agent`, and `--kiro-agent` despite its error text claiming agent flags are rejected. |
| B-04 | High | Low (Functionality) | QA / Contract | `agent_workflows/model_compare.py::cmd_run`, `agent_workflows/model_compare.py::_execute_one_model` | `aw-model-compare run --json` writes plain-text banners (`Comparison: ...`, `[i/N] START/OK`) and live subprocess stdout ahead of `json.dumps(marker_payload)` on `stdout`. Reproduced: `json.loads(stdout)` failed at line 1 column 1 (`Comparison: ...`). |
| B-05 | High | Low (Functionality) | QA / Git Integration | `agent_workflows/model_compare.py::create_point_in_time_snapshot` | `git clone --bare --no-local --no-tags` omits tags and commits unreachable from local branches. Reproduced: `--rev v0.1` on a tagged commit after branch deletion failed with `fatal: Not a valid object name ...^{commit}`. |
| B-06 | High | Low (Functionality) | Data Integrity / Concurrency | `agent_workflows/model_compare.py::cmd_run` | Non-atomic `compare_dir.exists()` check followed by `mkdir(exist_ok=True)` races under concurrent invocations and silently overwrites `compare_dir` if suffixes 2..99 all exist. |
| B-07 | Medium | Low (Functionality) | Data Integrity / Error Handling | `agent_workflows/model_compare.py::cmd_run` | Pre-execution snapshot failures leave an orphaned bundle with `status: "running"` and uncleaned `.work/snapshot.git` because `create_point_in_time_snapshot` sits outside `try...finally`. Also `--dry-run` skips `--rev` vs `--with-uncommitted`/`--with-untracked` validation. Reproduced: `--dry-run` exited 0 while real `run` exited 2 and left a `[running]` bundle on disk. |
| B-08 | Medium | Low (Functionality) | Data Integrity / QA | `agent_workflows/model_compare.py::cmd_clean`, `agent_workflows/model_compare.py::_resolve_clean_targets` | (a) Passing explicit `targets` with `--older-than <days>` silently ignores `--older-than` (reproduced: `clean <fresh-bundle> --older-than 999` selected the 0-day-old bundle). (b) Negative, `NaN`, infinite, and `timedelta`-overflowing `--older-than` values are accepted or cause unhandled `OverflowError` (reproduced: `--older-than -1` selected a fresh bundle). |
| B-09 | Medium | Low (Functionality) | Concurrency / Signal Handling | `agent_workflows/model_compare.py::_run_model_subprocess`, `agent_workflows/model_compare.py::cmd_run` | (a) Serial `stream_to_console=True` crashes with `AttributeError: '_io.StringIO' object has no attribute 'buffer'` when `sys.stdout` has no `.buffer` (reproduced). (b) Serial `KeyboardInterrupt` races with `_watch_stop` to send duplicate `SIGINT`s and run concurrent `proc.wait()`. (c) `SIGTERM` is unhandled, bypassing `finally` cleanup and leaving orphaned child process groups, clones, and worktrees. |
| B-10 | Medium | Low (Functionality) | Data Integrity | `agent_workflows/model_compare.py::harvest_model_artifacts`, `agent_workflows/model_compare.py::_execute_one_model` | (a) Untracked files created before a crash or failure are missed by `git diff HEAD` and lost when the clone is deleted. (b) Parked branch diff filenames use 64-char `slugify(branch)` with no deduplication, so long branch names sharing a prefix overwrite each other. (c) `outcome.saved_bytes` is measured before writing `result.json`. |

## Proposed changes (ordered, validatable)

1. **E-01 (`agent_workflows/model_compare.py`):** Fail closed in `check_records_backend_safe`, exclude resolved `compare_dir` roots in `create_point_in_time_snapshot`, fetch unreachable `target_sha` commits into `snapshot_git`, validate `--rev` resolution and dirty-flag compatibility before `--dry-run`, and clean up unstarted `compare_dir` and `.work/` on `BaseException` during snapshotting. Remediation Risk: Low (Functionality/Security).
2. **E-02 (`agent_workflows/model_compare.py`):** Add atomic `allocate_compare_dir` (`mkdir(exist_ok=False)`, fail closed at 99) called only after `--dry-run`, build `run_label` and per-model commands with the allocated `compare_id`, and keep `--json` `stdout` strictly JSON-only on `run`. Remediation Risk: Low (Functionality).
3. **E-03 (`agent_workflows/model_compare.py`):** Add `--agent`, `--oc-agent`, and `--kiro-agent` to `CONFLICTING_RUNNER_FLAGS` and map per-host `prompt`, queue-driver (`run`/`runipd`/`runagy`/`review`), and unsupported-subcommand agent flags fail-closed in `build_model_command`. Remediation Risk: Low (Functionality).
4. **E-04 (`agent_workflows/model_compare.py`):** Add incremental UTF-8 fallback streaming when `sys.stdout` lacks `.buffer`, serialize process-group `SIGINT` termination under a lock with guaranteed `rc` propagation, install a main-thread `SIGTERM` handler restored in `finally` without re-raising during cleanup, harvest dirty untracked files symlink-safely into `dirty-untracked/` with `dirty_untracked_files` in `result.json`, deduplicate parked-branch diff names, and converge `saved_bytes` to exact directory size after writing `result.json`. Remediation Risk: Low (Functionality/Security).
5. **E-05 (`agent_workflows/model_compare.py`, `tests/test_model_compare.py`, `tools/README.md`):** Validate finite non-negative in-range `--older-than`, apply `--older-than` to explicit `clean` targets, add behavioral regression tests for B-01 through B-10, and update `tools/README.md` for `dirty-untracked/`, `SIGTERM` cleanup, and `--older-than` target filtering. Remediation Risk: Low (Functionality).

## Deferred / out of scope (with reason)

None. Every verified finding has Low Remediation Risk and is included in this plan.

## Scope check

- Over-scope: none. Every change maps directly to a verified defect B-01 through B-10 in `aw-model-compare`.
- Under-scope: none. Snapshot safety, JSON contract, host CLI flag parity, signal cleanup, `clean` filtering, symlink-safe crash harvesting, and documentation sync are all covered with regression tests.

## Required tests / validation

- Run `python3 -m pytest tests/test_model_compare.py` (re-derive the collected count at execution time; 11 tests existed at authoring; all existing tests plus the new regression tests for B-01 through B-10 must pass with 0 failures).
- Run `python3 -m mypy agent_workflows` (0 issues).
- Run bare `python3 -m pytest` (0 test failures).

## Spec / documentation sync

- Update `tools/README.md` under `## \`aw-model-compare\` (side-by-side model comparison harness)` (`### Saved Layout and Safety Boundaries`) to document `dirty-untracked.json`, `dirty-untracked/`, `SIGTERM` cleanup, and `--older-than` filtering with explicit targets.
- No separate spec exists for `aw-model-compare` (verified against `.aw/records/specs/`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass after all `E-01` through `E-05` items (including the regression tests added in `E-05`) are performed. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands `pass`.

- [x] V-01 validates E-01
  - Required evidence: Paste verbatim pytest output from `tests/test_model_compare.py` (showing command, executed test cases, and pass summary; redact any local absolute home paths) proving: (a) `--out` inside a non-ignored repo subdir with `--with-untracked` captures 0 files from `compare_dir`, (b) `check_records_backend_safe` raises `CompareError` on `schema_version: 99` or conflicting config, (c) `--rev <tag>` on a non-branch commit snapshots and runs cleanly, and (d) invalid `--rev` or `--rev <old> --with-uncommitted` fails with exit 2 in both `--dry-run` and real `run` without leaving a `status: "running"` bundle or `.work/` directory behind.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_model_compare.py
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    Using --randomly-seed=1162252693
    collected 22 items
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b05_non_branch_tagged_rev_snapshots_and_runs PASSED [ 54%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b07_rev_validation_before_dry_run_and_snapshot_failure_cleanup PASSED [ 77%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b02_check_records_backend_safe_fails_closed_on_bad_config PASSED [ 81%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b01_out_inside_non_ignored_repo_subdir_excluded_from_snapshot PASSED [100%]
    22 passed in 7.53s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste verbatim pytest output from `tests/test_model_compare.py` proving: (a) `allocate_compare_dir` creates distinct directories atomically and raises `CompareError` when suffixes 1..99 exist, (b) `--dry-run` creates no `compare_root` or `compare_dir` and a collision-suffixed run passes the allocated `compare_id` as `--label`, and (c) `aw-model-compare run --json` produces `stdout` that parses cleanly with `json.loads()` with zero non-JSON preamble.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_model_compare.py
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    Using --randomly-seed=1162252693
    collected 22 items
    tests/test_model_compare.py::TestModelCompareEndToEnd::test_dry_run_prints_plan_without_writing PASSED [ 18%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b06_allocate_compare_dir_atomic_exhaustion_and_label_sync PASSED [ 59%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b04_run_json_stdout_is_strictly_valid_json PASSED [ 68%]
    22 passed in 7.53s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste verbatim pytest output from `tests/test_model_compare.py` proving: (a) `build_model_command` emits `--oc-agent` for `oc prompt`, `--kiro-agent` for `kiro prompt`, `--agent` for `oc`/`kiro` queue-driver subcommands (`run`, `runipd`, `review`), and raises `CompareError` when `spec.agent` is supplied for `agy` or `codex` or for unsupported subcommands (such as `resume`), and (b) `validate_runner_args` rejects `--agent`, `--oc-agent`, and `--kiro-agent`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_model_compare.py
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    Using --randomly-seed=1162252693
    collected 22 items
    tests/test_model_compare.py::TestModelSpecAndCommandBuilding::test_inline_specs_and_host_flag_mapping PASSED [ 45%]
    tests/test_model_compare.py::TestModelSpecAndCommandBuilding::test_refuses_conflicting_flags_and_host_prefixes PASSED [ 50%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b03_host_aware_agent_flags_and_conflicting_runner_flags PASSED [ 63%]
    22 passed in 7.53s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste verbatim pytest output from `tests/test_model_compare.py` proving: (a) serial run without `--quiet-stream` succeeds when `sys.stdout` is an `io.StringIO` (no `.buffer`) including multi-byte UTF-8 across chunk boundaries, (b) `SIGTERM` sent to a running `aw-model-compare run` subprocess terminates its child process and leaves zero `.work/` clones or worktrees behind, (c) a failed run creating an untracked file harvests it into `dirty-untracked/` with `dirty-untracked.json` and `dirty_untracked_files` in `result.json` while refusing to copy the target of a symlink escaping `clone_dir`, (d) two parked branches sharing a 64-char prefix produce two distinct `.diff` files under `parked/`, and (e) `result.json` reports non-zero `saved_bytes` matching `dir_size_bytes(model_out_dir)`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_model_compare.py
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
    Using --randomly-seed=1162252693
    collected 22 items
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b09_streaming_stringio_fallback_preserves_split_utf8 PASSED [ 72%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b10_dirty_untracked_symlink_safety_parked_dedup_and_saved_bytes PASSED [ 90%]
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b09_sigterm_terminates_child_and_cleans_work_dir PASSED [ 95%]
    22 passed in 7.53s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste verbatim command output of: (a) `python3 -m pytest tests/test_model_compare.py` (showing tests for `clean <target> --older-than 999` selecting 0 items and `--older-than -1`, `nan`, `inf`, and overflow values exiting 2, with 0 failures), (b) `git diff -- tools/README.md` showing the documented `dirty-untracked.json`, `dirty-untracked/`, `SIGTERM`, and `--older-than` updates, (c) `python3 -m mypy agent_workflows` with 0 issues, and (d) bare `python3 -m pytest` with 0 test failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_model_compare.py
    tests/test_model_compare.py::TestModelCompareBugRegressions::test_b08_clean_older_than_explicit_targets_and_validation PASSED [ 86%]
    22 passed in 7.53s

    $ python3 -m pytest tests/test_model_compare.py
    ......................                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    22 passed in 3.61s

    $ git diff -- tools/README.md
    diff --git a/tools/README.md b/tools/README.md
    index a5511aa1a..7d29d2a03 100644
    --- a/tools/README.md
    +++ b/tools/README.md
    @@ -570,8 +570,9 @@ aw-model-compare clean --all --older-than 14 --apply
     ### Saved Layout and Safety Boundaries

     - Comparisons are saved under `.aw/workflow-artifacts/model-comparisons/<compare-id>/` by default (overridable via `--out` or `AW_MODEL_COMPARE_ROOT`). `.aw/.gitignore` already ignores `/workflow-artifacts/`.
    -- Each comparison directory contains `.aw-model-compare.json` (safety marker and manifest), `summary.md`, and `models/<slug>/` with `result.json`, `console.log`, `runs/run-*/` (directly inspectable via `aw runs <path>`), `changes.diff`, `changes.bundle`, optional `dirty.diff`, and optional `parked/` patches.
    -- The source repository, its index, and its git object store are never modified. Working-tree snapshots (`--with-uncommitted`, `--with-untracked`) build a synthetic commit inside the temporary bare snapshot only.
    -- Every disposable clone has all git remotes removed and `url.*.pushInsteadOf` poisoned before execution. Repositories with non-`repository` `records_backend` (such as `companion` or `home`) are refused fail-closed.
    -- `aw-model-compare clean` refuses to delete any directory that does not contain a valid `.aw-model-compare.json` marker file.
    +- Each comparison directory contains `.aw-model-compare.json` (safety marker and manifest), `summary.md`, and `models/<slug>/` with `result.json`, `console.log`, `runs/run-*/` (directly inspectable via `aw runs <path>`), `changes.diff`, `changes.bundle`, optional `dirty.diff`, optional `dirty-untracked.json` and `dirty-untracked/` (untracked non-ignored files created before a crash or failure, copied with path containment and without dereferencing symlinks that escape the clone), and optional `parked/` patches (with collision-free names).
    +- The source repository, its index, and its git object store are never modified. Working-tree snapshots (`--with-uncommitted`, `--with-untracked`) build a synthetic commit inside the temporary bare snapshot only and exclude the active comparison output directory. If snapshot creation fails or is interrupted before model execution begins, `.work/` and the unstarted comparison directory are removed automatically.
    +- During main-thread execution, `SIGTERM` stops active child process groups, harvests partial model artifacts, and removes temporary clones and worktrees cleanly before exiting with status 130.
    +- Every disposable clone has all git remotes removed and `url.*.pushInsteadOf` poisoned before execution. Repositories with non-`repository` `records_backend` (such as `companion` or `home`) or invalid project configuration are refused fail-closed.
    +- `aw-model-compare clean` refuses to delete any directory that does not contain a valid `.aw-model-compare.json` marker file. When `--older-than <days>` is supplied, the age cutoff applies to both explicit targets and discovered bundles; negative, non-finite, or out-of-range values exit with status 2.
     - Host CLIs (`opencode`, `agy`, `kiro-cli`, `codex`) also write session history into their own user-home stores outside the repository; `aw-model-compare` never modifies those global stores.

    $ python3 -m mypy agent_workflows
    agent_workflows/cli.py:1371: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1473: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1496: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1502: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1543: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 244 source files

    $ aw suite
    4875 passed, 1 skipped, 11 warnings in 104.50s (0:01:44)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and explicitly approved by a human before execution; it is not executed automatically.

Execution contract (mandatory once approved):
- **Open questions:** None open.
- **Scope fence:** Declared `scope_paths` are `agent_workflows/model_compare.py`, `tests/test_model_compare.py`, and `tools/README.md`. Execute in an isolated git worktree under `.aw/worktrees/`. If an out-of-scope file must be edited, justify it at finalization with `--scope-reason`; if a declared path needs no edit, acknowledge it with `--scope-ack`.
- **Honesty rule (hard MUST):** Execute every validation command and paste the actual observed output verbatim into each `V-*` item's `Observed evidence` field. Never fabricate output or mark a check `pass` from memory; record `blocked` or `failed` honestly if any check cannot pass.
- **Commits and push:** Commit only task-modified paths using `aw commit`. Never run `git push`.
- **Lifecycle transition:** Finalization is mandatory once all `E-*` items are `performed` and all `V-*` items are `pass`. When run under an `aw` runner, the runner owns `aw ipd begin` and `aw ipd finalize`. When executed standalone without a runner, the executor runs `aw ipd begin 26zef-nib52` before editing and `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 26zef-nib52` after validation passes (never hand-move the plan file with `git mv` and never invoke `aw ipd set executed`).
