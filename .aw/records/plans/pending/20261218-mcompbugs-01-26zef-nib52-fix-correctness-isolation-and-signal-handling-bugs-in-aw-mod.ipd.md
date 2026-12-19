---
id: 26zef-nib52
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/26zef-nib52.jsonl; use `aw show 26zef-nib52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix correctness, isolation, and signal-handling bugs in aw-model-compare

## Goal

Fix ten empirically verified bugs in `agent_workflows/model_compare.py` (`aw-model-compare`) discovered during a `/assess-bugs` review: self-snapshotting of `--out`, fail-open records-backend checks, broken `prompt` agent flags, unparseable `--json` output, unreachable non-branch `--rev` commits, non-atomic bundle allocation, orphaned failed-snapshot directories, broken `clean --older-than` filtering, subprocess streaming and signal-handling defects, and incomplete crash/parked harvesting. Add behavioral regression tests for every fix in `tests/test_model_compare.py` and keep `tools/README.md` accurate.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item covers one focused concern with a matching `V-*` validation check. Accepted execution states: blocked, failed, pending, performed; terminal gate demands `performed`.

### Task group 1: Snapshot isolation and pre-flight integrity

- [ ] E-01 Harden `model_compare.check_records_backend_safe`, `model_compare.create_point_in_time_snapshot`, and `model_compare.cmd_run` pre-flight snapshot handling (fixes B-01, B-02, B-05, B-07).
  - Depends on: none
  - Expected outcome:
    1. `model_compare.check_records_backend_safe` fails closed with `CompareError` whenever `project_context.resolve_project_context` raises any configuration, schema, or security error (no bare `except Exception: return "repository"`).
    2. `model_compare.create_point_in_time_snapshot` accepts an optional `exclude_roots: Sequence[Path]` (passed `[compare_dir]` by `model_compare.cmd_run`) and filters out any untracked path inside those directories so `--out` inside a non-ignored subdirectory of `source_repo` can never be captured into the snapshot commit.
    3. When `target_sha` is absent from `snapshot_git` after `git clone --bare --no-local --no-tags` (for example `--rev <tag>` pointing to a commit not on any local branch), `model_compare.create_point_in_time_snapshot` fetches `target_sha` explicitly from `source_repo` into `snapshot_git` before verifying `cat-file -e`.
    4. `model_compare.cmd_run` validates `--rev` against `HEAD` whenever `--with-uncommitted` or `--with-untracked` is set before both `--dry-run` return and `compare_dir` creation, and wraps `create_point_in_time_snapshot` in `try...except` so a pre-run failure deletes `.work/` and cleans up the unstarted `compare_dir` (never leaving an orphaned `status: "running"` directory).
  - Execution state: pending

### Task group 2: Atomic bundle allocation and machine-readable JSON output

- [ ] E-02 Make bundle allocation atomic and keep `aw-model-compare run --json` stdout strictly valid JSON (fixes B-04, B-06).
  - Depends on: E-01
  - Expected outcome:
    1. Extract a helper `model_compare.allocate_compare_dir(compare_root, base_id)` that reserves `compare_dir` atomically via `mkdir(parents=True, exist_ok=False)` across suffixes 1..99 and raises `CompareError` if all 99 candidates exist (matching `runner_shared.mint_run_dir`).
    2. When `args.json` is set in `model_compare.cmd_run`, force `stream_to_console=False` and suppress or route human progress banners (`Comparison:`, `[i/N] START`, `[i/N] OK`) to `sys.stderr` so `stdout` contains only the single JSON object emitted by `json.dumps(marker_payload, indent=2)`.
  - Execution state: pending

### Task group 3: Host-aware runner flags and conflict checks

- [ ] E-03 Fix per-host `prompt` agent flag mapping and expand conflicting runner flag checks in `model_compare.validate_runner_args` and `model_compare.build_model_command` (fixes B-03).
  - Depends on: none
  - Expected outcome:
    1. Add `--agent`, `--oc-agent`, and `--kiro-agent` to `model_compare.CONFLICTING_RUNNER_FLAGS` so `validate_runner_args` rejects them fail-closed as its error message already states.
    2. In `model_compare.build_model_command`, when `spec.agent` is set and `subcmd == "prompt"`, emit `--oc-agent <agent>` for `oc`, `--kiro-agent <agent>` for `kiro`, and raise `CompareError` fail-closed for `agy` or `codex` (which accept no agent flag on `prompt`). For `run`/`runipd`/`runagy`/`review`, emit `--agent <agent>` only for hosts whose `runner_profiles.RUNNER_REGISTRY[host].supports_agent` is true (raising `CompareError` otherwise).
  - Execution state: pending

### Task group 4: Subprocess streaming, signal safety, and harvesting integrity

- [ ] E-04 Fix console streaming fallback, `SIGINT`/`SIGTERM` lifecycle safety, and complete crash/parked artifact harvesting in `model_compare._run_model_subprocess`, `model_compare.cmd_run`, and `model_compare.harvest_model_artifacts` (fixes B-09, B-10).
  - Depends on: E-01, E-02
  - Expected outcome:
    1. In `model_compare._run_model_subprocess`, write streamed bytes to `sys.stdout.buffer` when available and fall back to decoding and writing to `sys.stdout` when `sys.stdout` has no `.buffer` attribute (for example `io.StringIO`).
    2. Coordinate child process-group termination through a single `threading.Lock` and `signaled` flag shared between the `KeyboardInterrupt` handler and `_watch_stop` so a serial `Ctrl+C` never sends duplicate `SIGINT` signals or races on `proc.wait()`.
    3. Install a temporary `SIGTERM` handler in `model_compare.cmd_run` (restored in `finally`) that sets `stop_event` and raises `KeyboardInterrupt` on the main thread so `SIGTERM` triggers child process-group termination, harvesting, and clone/worktree cleanup instead of abandoning orphans.
    4. In `model_compare.harvest_model_artifacts`: (a) when uncommitted untracked non-ignored files exist in `clone_dir` at harvest time (excluding `.aw/records/runs/`, `.aw/state/`, `.aw/worktrees/`), save their paths in `dirty-untracked.json` and copy them under `dirty-untracked/` (setting `has_dirty_diff = True` or recording `dirty_untracked_files`); (b) assign unique filenames under `parked/` when two parked branch names collide after 64-character `slugify` truncation (matching `_assign_unique_slugs`); (c) compute `outcome.saved_bytes` after writing `result.json` (and re-write `result.json` or record final size consistently).
  - Execution state: pending

### Task group 5: `clean` filter validation, regression tests, and docs sync

- [ ] E-05 Fix `clean --older-than` validation and target intersection in `model_compare.cmd_clean` and `model_compare._resolve_clean_targets`, add behavioral regression tests covering B-01 through B-10 in `tests/test_model_compare.py`, and update `tools/README.md` if behavior notes change (fixes B-08 and locks B-01..B-10).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome:
    1. Reject negative, `NaN`, or infinite `--older-than` values in `model_compare.cmd_clean` with `CompareError` (exit 2).
    2. Apply the `--older-than` cutoff inside `model_compare._resolve_clean_targets` even when explicit `targets` are supplied, so `aw-model-compare clean <id> --older-than 14` never deletes a bundle younger than 14 days.
    3. Add dedicated behavioral regression tests in `tests/test_model_compare.py` reproducing and verifying every finding B-01 through B-10 (no source-inspection tests).
    4. Sync `tools/README.md` to document `dirty-untracked/` harvesting and `SIGTERM` cleanup behavior if changed.
  - Execution state: pending

## Process Flow (Hardened Snapshot and Run Lifecycle)

```mermaid
flowchart TD
    A["Validate CLI args, records_backend, and --rev vs dirty flags"] --> B{"--dry-run?"}
    B -->|Yes| C["Print plan (JSON or text) and exit 0"]
    B -->|No| D["Atomically reserve compare_dir (exist_ok=False)"]
    D --> E["Create bare snapshot + fetch target_sha; exclude compare_dir from untracked"]
    E -->|Snapshot fails| F["Clean .work and remove unstarted compare_dir; exit 2"]
    E -->|Snapshot ok| G["Install SIGTERM handler; run models (serial or -j N)"]
    G --> H["Harvest runs, diffs, bundles, dirty-untracked, unique parked patches"]
    H --> I["Remove clone worktrees and delete clone in finally"]
    I --> J["Delete snapshot.git, write summary.md + marker, restore SIGTERM"]
```

## Project conventions discovered (Step 0)

- Repository records root: `aw path records` resolves to `.aw/records` (`records_backend: "repository"`).
- Run records directory: `.aw/workflow-artifacts/` is gitignored by `.aw/.gitignore` (`/workflow-artifacts/`, verified via `git check-ignore -v .aw/workflow-artifacts/`).
- Standalone packaged CLI convention: `aw-model-compare` mirrors `aw-profile` in `pyproject.toml` (`[project.scripts]`) with zero coupling to `agent_workflows/cli.py`.
- Test and typecheck gates: bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`), behavioral tests only (no `inspect`/`ast`/regex source-pinning tests), and `python3 -m mypy agent_workflows`.
- Isolation and commit discipline: all edits occur in an isolated git worktree under `.aw/worktrees/`, commits use `aw commit`, and merges to `main` hold `aw integration-lock`.

## Findings

All ten findings below were verified against `agent_workflows/model_compare.py` (eight reproduced directly via Python/CLI invocations, two verified directly on reachable code paths). Per `.aw/system/workflows/release-review/fix-decision-policy.md`, every finding has `Low` Remediation Risk and is proposed for fixing.

| ID | Severity | Remediation Risk (Axis) | Persona | Area | Finding and verified evidence |
| --- | --- | --- | --- | --- | --- |
| B-01 | High | Low (Functionality) | Data Integrity / QA | `model_compare.create_point_in_time_snapshot`, `model_compare.cmd_run` | When `--out` points to a non-ignored directory inside `source_repo` and `--with-untracked` is passed, `cmd_run` writes `.aw-model-compare.json` and `.work/snapshot.git` before snapshotting and `_is_excluded_untracked` does not exclude `compare_dir`. Reproduced: 23 files from `my-comparisons/compare-.../.aw-model-compare.json` and `.work/snapshot.git/*` were committed into the snapshot. |
| B-02 | High | Low (Security) | Software Engineer / Data Integrity | `model_compare.check_records_backend_safe` | Bare `except Exception: return "repository"` fails open when `project_context.resolve_project_context` raises `ValueError` (unsupported `schema_version`), `ConflictingConfigurationError`, `PathSecurityError`, or `ProjectContextError`. Reproduced: `project.json` with `{"schema_version": 99, "records_backend": "companion"}` caused `check_records_backend_safe` to return `'repository'`. |
| B-03 | High | Low (Functionality) | QA / Integration | `model_compare.build_model_command`, `model_compare.validate_runner_args` | `build_model_command` always emits `--agent <agent>`, but `aw oc prompt` requires `--oc-agent`, `aw kiro prompt` requires `--kiro-agent`, and `aw agy prompt`/`aw codex prompt` accept no agent flag. Reproduced: `aw oc prompt --agent build hi` exited 2 (`unrecognized arguments: --agent hi`). `CONFLICTING_RUNNER_FLAGS` also omits `--agent`, `--oc-agent`, and `--kiro-agent` despite its error text claiming agent flags are rejected. |
| B-04 | High | Low (Functionality) | QA / Contract | `model_compare.cmd_run`, `model_compare._execute_one_model` | `aw-model-compare run --json` writes plain-text banners (`Comparison: ...`, `[i/N] START/OK`) and live subprocess stdout ahead of `json.dumps(marker_payload)` on `stdout`. Reproduced: `json.loads(stdout)` failed at line 1 column 1 (`Comparison: ...`). |
| B-05 | High | Low (Functionality) | QA / Git Integration | `model_compare.create_point_in_time_snapshot` | `git clone --bare --no-local --no-tags` omits tags and commits unreachable from local branches. Reproduced: `--rev v0.1` on a tagged commit after branch deletion failed with `fatal: Not a valid object name ...^{commit}`. |
| B-06 | High | Low (Functionality) | Data Integrity / Concurrency | `model_compare.cmd_run` | Non-atomic `compare_dir.exists()` check followed by `mkdir(exist_ok=True)` races under concurrent invocations and silently overwrites `compare_dir` if suffixes 2..99 all exist. |
| B-07 | Medium | Low (Functionality) | Data Integrity / Error Handling | `model_compare.cmd_run` | Pre-execution snapshot failures leave an orphaned bundle with `status: "running"` and uncleaned `.work/snapshot.git` because `create_point_in_time_snapshot` sits outside `try...finally`. Also `--dry-run` skips `--rev` vs `--with-uncommitted`/`--with-untracked` validation. Reproduced: `--dry-run` exited 0 while real `run` exited 2 and left a `[running]` bundle on disk. |
| B-08 | Medium | Low (Functionality) | Data Integrity / QA | `model_compare.cmd_clean`, `model_compare._resolve_clean_targets` | (a) Passing explicit `targets` with `--older-than <days>` silently ignores `--older-than` (reproduced: `clean <fresh-bundle> --older-than 999` selected the 0-day-old bundle). (b) Negative/NaN/infinite `--older-than` values are accepted (reproduced: `--older-than -1` selected a fresh bundle). |
| B-09 | Medium | Low (Functionality) | Concurrency / Signal Handling | `model_compare._run_model_subprocess`, `model_compare.cmd_run` | (a) Serial `stream_to_console=True` crashes with `AttributeError: '_io.StringIO' object has no attribute 'buffer'` when `sys.stdout` has no `.buffer` (reproduced). (b) Serial `KeyboardInterrupt` races with `_watch_stop` to send duplicate `SIGINT`s and run concurrent `proc.wait()`. (c) `SIGTERM` is unhandled, bypassing `finally` cleanup and leaving orphaned child process groups, clones, and worktrees. |
| B-10 | Medium | Low (Functionality) | Data Integrity | `model_compare.harvest_model_artifacts` | (a) Untracked files created before a crash/failure are missed by `git diff HEAD` and lost when the clone is deleted. (b) Parked branch diff filenames use 64-char `slugify(branch)` with no deduplication, so long branch names sharing a prefix overwrite each other. (c) `outcome.saved_bytes` is measured before writing `result.json`. |

## Proposed changes (ordered, validatable)

1. **E-01 (`agent_workflows/model_compare.py`):** Fix `check_records_backend_safe` fail-open handling, exclude `compare_dir` in `create_point_in_time_snapshot`, fetch unreachable `target_sha` commits into `snapshot_git`, validate `--rev` against dirty flags before `--dry-run`, and clean up unstarted `compare_dir`/`.work/` if snapshot creation fails. Remediation Risk: Low (Functionality/Security).
2. **E-02 (`agent_workflows/model_compare.py`):** Add atomic `allocate_compare_dir` (`mkdir(exist_ok=False)`, fail closed at 99) and keep `--json` `stdout` strictly JSON-only on `run`. Remediation Risk: Low (Functionality).
3. **E-03 (`agent_workflows/model_compare.py`):** Add `--agent`/`--oc-agent`/`--kiro-agent` to `CONFLICTING_RUNNER_FLAGS` and map per-host `prompt` vs `run`/`review` agent flags in `build_model_command`. Remediation Risk: Low (Functionality).
4. **E-04 (`agent_workflows/model_compare.py`):** Guard `sys.stdout.buffer`, serialize process-group `SIGINT` signaling under a lock, add a restored `SIGTERM` handler in `cmd_run`, harvest dirty untracked files on failure/dirty exit, deduplicate parked-branch diff names, and measure `saved_bytes` after `result.json` write. Remediation Risk: Low (Functionality).
5. **E-05 (`agent_workflows/model_compare.py`, `tests/test_model_compare.py`, `tools/README.md`):** Validate finite non-negative `--older-than`, apply `--older-than` to explicit `clean` targets, add behavioral regression tests for B-01..B-10, and update `tools/README.md` if harvested outputs change. Remediation Risk: Low (Functionality).

## Deferred / out of scope (with reason)

None. Every verified finding has Low Remediation Risk and is included in this plan.

## Scope check

- Over-scope: none. Every change maps directly to a verified defect B-01..B-10 in `aw-model-compare`.
- Under-scope: none. Snapshot safety, JSON contract, host CLI flag parity, signal cleanup, `clean` filtering, and crash harvesting are all covered with regression tests.

## Required tests / validation

- Run `python3 -m pytest tests/test_model_compare.py` (all existing 11 tests plus new regression tests for B-01..B-10 pass).
- Run `python3 -m mypy agent_workflows` (0 issues).
- Run bare `python3 -m pytest` (0 test failures).

## Spec / documentation sync

- Update `tools/README.md` under the `aw-model-compare` section if `dirty-untracked/` harvesting or `--older-than` target-filtering behavior notes need updating. No separate spec exists for `aw-model-compare`.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands `pass`.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_model_compare.py` showing passing tests for: (a) `--out` inside a non-ignored repo subdir with `--with-untracked` captures 0 files from `compare_dir`, (b) `check_records_backend_safe` raises `CompareError` on `schema_version: 99` or conflicting config, (c) `--rev <tag>` on a non-branch commit snapshots and runs cleanly, and (d) `--rev <old> --with-uncommitted` fails with exit 2 in both `--dry-run` and real `run` without leaving a `status: "running"` bundle behind.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_model_compare.py` showing: (a) `allocate_compare_dir` creates distinct directories atomically and raises `CompareError` when suffixes 1..99 exist, and (b) `aw-model-compare run --json` produces `stdout` that parses cleanly with `json.loads()` with zero non-JSON preamble.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `tests/test_model_compare.py` showing: (a) `build_model_command` emits `--oc-agent` for `oc prompt`, `--kiro-agent` for `kiro prompt`, and raises `CompareError` when `agent` is supplied for `agy prompt` or `codex prompt`, and (b) `validate_runner_args` rejects `--agent`, `--oc-agent`, and `--kiro-agent`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `tests/test_model_compare.py` showing: (a) serial run without `--quiet-stream` succeeds when `sys.stdout` is an `io.StringIO` (no `.buffer`), (b) `SIGTERM` sent to a running `aw-model-compare run` subprocess terminates its child process and leaves zero `.work/` clones/worktrees behind, (c) a failed run creating an untracked file harvests it into `dirty-untracked/`, (d) two parked branches sharing a 64-char prefix produce two distinct `.diff` files under `parked/`, and (e) `result.json` reports non-zero `saved_bytes` matching the directory.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste full command output of: (a) `python3 -m pytest tests/test_model_compare.py` (including tests for `clean <target> --older-than 999` selecting 0 items and `--older-than -1` / `nan` / `inf` exiting 2), (b) `python3 -m mypy agent_workflows` with 0 issues, and (c) bare `python3 -m pytest` with 0 test failures.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed (optionally via `/aw-plan-review`) and explicitly approved by a human before execution. It is not executed automatically. Once approved, execute in an isolated git worktree under `.aw/worktrees/`, validate every `V-*` item with captured evidence, and complete the post-gate lifecycle transition via `aw ipd lint` and `aw ipd set executed 26zef-nib52`.
