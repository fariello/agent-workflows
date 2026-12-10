---
id: 65raf-qok76
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/65raf-qok76.jsonl; use `aw show 65raf-qok76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement Set-shared baselines staging, integration promotion, and lane retention

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 1 of graduated backlog item `19doz-tev11` (`.aw/records/backlog/graduated/20261124-planfambls-01-19doz-tev11-plan-family-baselines-kept-under-gitignored-aw-sta.backlog.md`) by giving plan-family (Set) baselines a lane-shared, gitignored home under `.aw/state/set-baselines/<set_id>/` (routed through `agent_workflows/ipd_lifecycle.py::control_state_dir`). Earlier plans in a Set write baseline files under `.aw/state/set-baselines/<set_id>/` inside their isolated lane worktree. Upon successful integration to `main`, the driver promotes new baseline files atomically to the Set's shared home. Before launching each later isolated lane in the same Set, the driver stages those shared baselines read-only (`0444`) into the lane so later plans compare against them directly without rebuilding them.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Set-shared baseline staging, promotion, and lane retention

- [x] E-01 Add Set-shared baseline constants, validation, two-phase staging (`stage_set_baselines`), and write-once integration promotion (`promote_set_baselines`) in `agent_workflows/lane_containment.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/lane_containment.py` defines `SET_BASELINES_DIR_NAME`, `SET_BASELINES_REL_PREFIX`, `SET_BASELINES_MANIFEST_REL`, `SET_BASELINES_PROMOTED_MANIFEST_REL`, `SetBaselinesStagingResult`, `SetBaselinesPromotionResult`, `validate_set_baseline_id`, `set_baselines_shared_dir`, `set_baselines_lane_rel`, `read_set_baselines_manifest`, `read_set_baselines_promoted_manifest`, `stage_set_baselines`, and `promote_set_baselines`. `stage_set_baselines` returns cleanly when the shared directory does not exist, validates every source, destination, and manifest path in Phase 1 before writing anything, and refuses symlinks, path escapes, and git-tracked destinations. On retry, `stage_set_baselines` preserves worker-modified pre-staged files (retaining the prior manifest digest) and worker-created files absent from the prior manifest (omitting them from both the staged manifest and `result.staged` so teardown and promotion still treat them as worker-created). For all other regular files, Phase 2 copies atomically as read-only (`0444`) link-independent files and writes `.aw/state/set-baselines-staged.json`. `promote_set_baselines` validates ancestor components against symlinks, copies newly created regular non-symlink files under `.aw/state/set-baselines/<set_id>/` atomically into `set_baselines_shared_dir` under a per-Set lock, skips unchanged pre-staged files, treats identical destination SHA-256 as idempotent success, refuses to overwrite an existing shared baseline with different content (recording conflicts without mutating the shared file), and atomically writes `.aw/state/set-baselines-promoted.json`.
  - Execution state: performed

- [x] E-02 Update `driver_written_lane_paths` and `inventory_lane` in `agent_workflows/lane_containment.py` to account for staged and promoted Set baselines while preserving unpromoted, modified, or conflicting baseline files.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/lane_containment.py::driver_written_lane_paths` includes `.aw/state/set-baselines-staged.json`, `.aw/state/set-baselines-promoted.json`, and every non-symlink regular file recorded in either manifest whose on-disk SHA-256 still matches. `agent_workflows/lane_containment.py::inventory_lane` classifies any file under `.aw/state/set-baselines/` (or any key in the staged manifest or promotion conflict list) that is absent from `accounted` as `unknown_untracked`, so clean lanes tear down after successful staging and promotion while any unpromoted, worker-modified, or conflicting Set baseline refuses teardown and preserves the lane.
  - Execution state: performed

### Task group 2: Runner and interactive worktree wiring

- [x] E-03 Wire `stage_set_baselines`, the `## Shared Set baselines` prompt block, and `promote_set_baselines` into `agent_workflows/runner_shared.py`.
  - Depends on: E-01, E-02
  - Expected outcome: In `agent_workflows/runner_shared.py::execute_item_core`, isolated execute turns for plans with a valid `set_id` call `lane_containment.stage_set_baselines` before prompt build and worker launch. If `stage_set_baselines` detects any invalid shared-store entry, the driver fails closed (`fail-gate` with refusal code `set-baselines-stage-failed` and clean teardown of a freshly created empty lane). When files are staged, the driver records `attempt["lane_set_baselines_staged"]` and emits event `lane-set-baselines-staged`. Both isolated `build_prompt` call sites in `execute_item_core` pass lane-relative `set_baselines_dir` and `staged_set_baselines` to `agent_workflows/runner_shared.py::build_prompt`, which emits pure-ASCII, lane-relative `## Shared Set baselines` guidance only when `lane_root is not None` (leaving non-isolated prompts byte-identical). On successful integration to `main` across all three isolated-lane execute integration paths (`execute_item_core`, `retry_deferred_integrations` before `teardown_lane_if_classified`, and `reintegrate_lane` for non-retired lanes with an existing worktree directory), the driver calls `lane_containment.promote_set_baselines`, records `lane-set-baselines-promoted` (and `lane-set-baselines-promotion-conflict` or surfaced `ReintegrationOutcome.reason` warnings when conflicts or invalid entries occur), and never promotes baselines from failed or unintegrated lanes.
  - Execution state: performed

- [x] E-04 Wire `stage_set_baselines` into `agent_workflows/work_cmd.py::run_work_begin` for isolated worktrees.
  - Depends on: E-01, E-02
  - Expected outcome: When `aw work begin <id6>` allocates an isolated lane worktree for a plan with a valid `set_id`, `run_work_begin` calls `lane_containment.stage_set_baselines(Path(handle.path), repo_root, set_id)`. If `sb_res.invalid` is non-empty, `run_work_begin` tears down a freshly created worktree via `lane_containment.teardown_lane_if_classified`, prints an error naming the invalid paths, and returns exit code `2` before opening a session. When files are staged, `run_work_begin` reports the staged shared-baseline file count in the startup output line. Plans running in main-checkout mode (`main_checkout: required` with `attended: required`) return before worktree allocation and skip staging.
  - Execution state: performed

### Task group 3: Behavioral regression tests

- [x] E-05 Add behavioral regression tests in `tests/test_set_baselines.py` covering staging, promotion, retention, clean-delta routing, `oc` and `agy` end-to-end Set runs, `retry_deferred_integrations`, `reintegrate_lane`, `aw work begin`, and prompt purity.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_set_baselines.py` passes alongside `tests/test_lane_local_inputs.py`, `tests/test_lane_prompt_purity.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_runner_shared.py`, and bare `python3 -m pytest`, proving that an earlier plan's baselines written under `.aw/state/set-baselines/<set_id>/` survive integration (direct, deferred, and reintegrated) and teardown, and are readable read-only (`0444`) inside a later sibling plan's isolated lane across both `oc` and `agy` without rebuilding.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared lane containment owner (`agent_workflows/lane_containment.py`)**: Specification `50wuq-buw14` R2.6 and R6.1 require host-neutral lane staging, collection, and retention accounting to live in one shared module consumed by all runners rather than duplicated per host. `stage_local_inputs`, `LOCAL_INPUTS_MANIFEST_REL`, `driver_written_lane_paths`, and `inventory_lane` already live in `agent_workflows/lane_containment.py`.
- **Unified runner core (`agent_workflows/runner_shared.py`)**: All four host runners (`agent_workflows/runners/oc.py`, `agy.py`, `codex.py`, and `kiro.py`) delegate isolated execute-turn preparation, prompt build, integration, and teardown to `agent_workflows/runner_shared.py::execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane`. Adding optional keyword-only parameters to `runner_shared.py::build_prompt` preserves backward compatibility with all host wrappers and direct unit tests.
- **Control-state routing (`agent_workflows/ipd_lifecycle.py::control_state_dir`)**: Repository-local runtime state routes through `ipd_lifecycle.control_state_dir(repo_root, *parts)`, resolving to `<repo>/.aw/state/...` for standard `.aw/` repositories (gitignored by `.aw/.gitignore`'s `/state/` rule) and to `<AW_HOME>/projects/<project_id>/state/...` for `clean-delta`, legacy `.agents/`, and `Backend: home` repositories without `.aw/.gitignore` (matching `SUITE_BASELINE_SUBDIR = ".aw/state/suite-baselines"` in `agent_workflows/runner_shared.py`).
- **Prompt purity and ASCII invariants (`tests/test_lane_prompt_purity.py`, `tests/test_driver_prompt_ascii.py`)**: Per specification `50wuq-buw14` R1.1 and R1.3, isolated prompts must contain zero absolute paths outside `lane_root`, non-isolated prompts (`lane_root is None`) must remain byte-identical, and rendered driver prompts must contain pure ASCII only.
- **Retention fail-toward-preservation (`agent_workflows/lane_containment.py::inventory_lane`)**: Under amended specification `50wuq-buw14` R5.5, gitignored files normally classify as `unknown_ignored` and do not block teardown, which caused `87gaf-tes26`'s `.aw/state/65fan-nod14/` baselines to be lost upon teardown. Classifying unaccounted paths under `.aw/state/set-baselines/` as `unknown_untracked` (mirroring `local_inputs_manifest_keys` in `inventory_lane`) preserves unpromoted, modified, or conflicting baselines while allowing clean teardown once promoted.
- **No code-pinning tests (`GEMINI.md` Rule 6)**: All tests execute real functions and CLI/runner entry points and assert observable files, permissions, digests, exit codes, and run state without `inspect`, `ast`, or source regex checks.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Historical failure in Set `metastore` (`87gaf-tes26`, `51pen-dov24`, `60cix-dum52`, `65fan-nod14`) | Plan `87gaf-tes26` (Order 280) wrote baseline snapshots to gitignored `.aw/state/65fan-nod14/` inside its isolated lane worktree. Integration merged only git commits, and teardown discarded the gitignored lane files. Later plans (`51pen-dov24`, `60cix-dum52`, `65fan-nod14`) found `.aw/state/65fan-nod14/before/` absent and had to rebuild baselines (including `git archive` replay of `470e81220` in `65fan-nod14`). | Provide a Set-scoped lane-shared home under `.aw/state/set-baselines/<set_id>/` backed by `control_state_dir(repo, "set-baselines", set_id)`, with automatic pre-launch staging and post-integration promotion. |
| Gap left by `local_inputs` (Set `fixisolrunner`, plans `40yav-sod75` and `32gob-zos43`) | `stage_local_inputs` in `agent_workflows/lane_containment.py` is consumer-only and requires each concrete file to pre-exist in the main checkout before launch. It has no producer-side promotion from an earlier isolated lane and does not support directory-level Set baseline trees. | Add symmetric `stage_set_baselines` (before launch) and `promote_set_baselines` (on successful integration) in `agent_workflows/lane_containment.py`, preserving `local_inputs` unchanged for explicit per-file main-checkout inputs. |
| Teardown and conflict safety (`agent_workflows/lane_containment.py::driver_written_lane_paths`, `inventory_lane`) | `inventory_lane` treats gitignored files under `.aw/state/` as disposable unless listed in `local_inputs_manifest_keys`, so unpromoted or conflicting Set baselines could be destroyed on teardown; in repos without `.aw/.gitignore`, promoted baselines would appear as `unknown_untracked`. | Track staged files in `.aw/state/set-baselines-staged.json` and promoted files/conflicts in `.aw/state/set-baselines-promoted.json`; account for digest-verified staged and promoted files in `driver_written_lane_paths` and classify unaccounted `.aw/state/set-baselines/` files as `unknown_untracked`. |
| Runner and interactive entry points (`agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`) | `execute_item_core`, `retry_deferred_integrations`, `reintegrate_lane`, `build_prompt`, and `run_work_begin` stage `local_inputs` only and do not stage, advertise, or promote Set-shared baselines. | Stage and advertise `.aw/state/set-baselines/<set_id>/` in `execute_item_core`, `build_prompt`, and `run_work_begin`; promote new baselines in `execute_item_core`, `retry_deferred_integrations`, and `reintegrate_lane` strictly after integration succeeds. |

## Proposed changes (ordered, validatable)

### Entities and store relationships

The entity-relationship diagram below shows the four stores and manifests that coordinate Set-shared baselines between the repository control-state home and an isolated lane worktree. The detailed specification below and `E-01` through `E-05` are normative.

```mermaid
erDiagram
    SHARED_SET_BASELINES ||--o{ LANE_SET_BASELINES : "staged read-only (0444) into"
    LANE_SET_BASELINES ||--o{ SHARED_SET_BASELINES : "promoted write-once on integration to"
    LANE_SET_BASELINES ||--|| STAGED_MANIFEST : "pre-staged SHA-256 recorded in"
    LANE_SET_BASELINES ||--|| PROMOTED_MANIFEST : "promoted SHA-256 and conflicts recorded in"
```

### Set-shared baseline lifecycle across isolated lanes

The flowchart below shows the staging, execution, integration, promotion, and teardown branches for an isolated execute lane belonging to Set `<set_id>`. The detailed steps below and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["Isolated execute lane allocated for plan in Set"] --> B["stage_set_baselines reads control_state_dir(repo, 'set-baselines', set_id)"]
    B --> C{"Shared store absent or empty?"}
    C -->|Yes| E["build_prompt emits lane-relative ## Shared Set baselines notice"]
    C -->|No| D{"Phase 1 validation passes?"}
    D -->|No| R1["Tear down clean empty lane; refuse fail-gate (set-baselines-stage-failed)"]
    D -->|Yes| S["Phase 2 copies regular files (0444) and writes set-baselines-staged.json"]
    S --> E
    E --> W["Worker reads prior baselines and writes new baselines under .aw/state/set-baselines/<set_id>/"]
    W --> I{"Lane integrates to main?"}
    I -->|No| P0["Skip promotion; preserve lane with its own files"]
    I -->|Yes| P1["promote_set_baselines under per-Set lock copies new files and writes set-baselines-promoted.json"]
    P1 --> P2{"Any conflict, modified pre-staged file, or invalid entry?"}
    P2 -->|Yes| P3["Leave conflicting file out of promoted set; inventory_lane preserves lane"]
    P2 -->|No| T["driver_written_lane_paths accounts for staged and promoted files; clean teardown succeeds"]
```

### Detailed changes

1. **`agent_workflows/lane_containment.py` (`E-01`, `E-02`)**:
   - Define constants:
     - `SET_BASELINES_DIR_NAME = "set-baselines"`
     - `SET_BASELINES_REL_PREFIX = ".aw/state/set-baselines"`
     - `SET_BASELINES_MANIFEST_REL = ".aw/state/set-baselines-staged.json"`
     - `SET_BASELINES_PROMOTED_MANIFEST_REL = ".aw/state/set-baselines-promoted.json"`
   - Define result types:
     - `SetBaselinesStagingResult(NamedTuple)` with fields `set_id: str`, `staged: tuple[str, ...]`, `invalid: tuple[str, ...]`, `manifest_path: Path | None`, and `digests: dict[str, str]`.
     - `SetBaselinesPromotionResult(NamedTuple)` with fields `set_id: str`, `promoted: tuple[str, ...]`, `skipped_unchanged: tuple[str, ...]`, `conflicts: tuple[str, ...]`, `invalid: tuple[str, ...]`, `manifest_path: Path | None`, and `digests: dict[str, str]`.
   - Implement `validate_set_baseline_id(set_id: str | None) -> str | None` (proposed): strip surrounding whitespace, reject empty strings, NUL or control characters, `/`, `\`, `.`, `..`, Windows drive prefixes (`^[A-Za-z]:`), and case-insensitive `.git`; return the normalized single-segment `set_id` or `None`.
   - Implement `set_baselines_shared_dir(repo: Path | str, set_id: str) -> Path` (proposed): validate `set_id` (raise `ValueError` if invalid) and return `ipd_lifecycle.control_state_dir(repo, SET_BASELINES_DIR_NAME, valid_set_id)`.
   - Implement `set_baselines_lane_rel(set_id: str) -> str` (proposed): validate `set_id` (raise `ValueError` if invalid) and return `f"{SET_BASELINES_REL_PREFIX}/{valid_set_id}"`.
   - Implement `read_set_baselines_manifest(lane_root: Path | str) -> dict[str, str]` (proposed): read `.aw/state/set-baselines-staged.json` after containment and no-symlink verification, validating `set_id` with `validate_set_baseline_id` and accepting only normalized safe lane-relative POSIX keys strictly under `.aw/state/set-baselines/<valid_set_id>/` (no `..`, leading `/`, NUL/control chars, drive prefix, or `.git` segment) with non-empty string SHA-256 values; return `{lane_rel: sha256}` (or `{}` if absent or invalid).
   - Implement `read_set_baselines_promoted_manifest(lane_root: Path | str) -> tuple[dict[str, str], tuple[str, ...]]` (proposed): read `.aw/state/set-baselines-promoted.json` after containment and no-symlink verification, applying the same `validate_set_baseline_id` and strict `.aw/state/set-baselines/<valid_set_id>/` path-prefix validation to `"promoted"`, `"conflicts"`, and `"invalid"`, returning `(promoted_digests, conflict_and_invalid_paths)` (or `({}, ())` if absent or invalid).
   - Implement `stage_set_baselines(lane_root: Path, repo: Path, set_id: str) -> SetBaselinesStagingResult` (proposed) in two strict phases:
     - Validate `set_id`; if invalid, return `invalid=(str(set_id),)` with zero writes.
     - Verify `lane_root` is an existing non-symlink directory and resolve `lane_res = lane_root.resolve()`. Verify `SET_BASELINES_MANIFEST_REL` has no symlink components under `lane_res` and resolves inside `lane_res`; if not, record `SET_BASELINES_MANIFEST_REL` in `invalid` and return with zero writes.
     - Resolve `shared_root = set_baselines_shared_dir(repo, valid_set_id)`. Verify no symlink component on `shared_root` itself when it exists; if `shared_root` does not exist, return empty `staged=()`, `invalid=()`, `manifest_path=None`, `digests={}`.
     - **Phase 1 (validate all before writing):** walk `shared_root` deterministically (`sorted`), refusing any symlinked directory or file, non-regular file, or resolved path outside `shared_root.resolve()`. For each valid source relative path, compute `lane_rel = f".aw/state/set-baselines/{valid_set_id}/{rel_posix}"`, verify no symlink components and containment inside `lane_res`, verify `lane_rel` is not git-tracked in `lane_res`, and check `existing_manifest = read_set_baselines_manifest(lane_res)`. If `dst` already exists in `lane_res` as a regular non-symlink file:
       - Case (a): `lane_rel` is in `existing_manifest` with a different SHA-256 (worker modified a pre-staged baseline on a prior attempt) -> mark `lane_rel` as `preserve_modified[lane_rel] = existing_manifest[lane_rel]`.
       - Case (b): `lane_rel` is absent from `existing_manifest` (worker created it on an earlier interrupted attempt of the same lane) -> mark `lane_rel` in `preserve_untracked` so Phase 2 neither overwrites it nor records it in the staged manifest.
       If `invalid` is non-empty, return zero staged files and write nothing.
     - **Phase 2 (atomic copy and manifest write):** if no files exist under `shared_root`, return empty clean result without writing a manifest. Otherwise:
       - For each path in `preserve_untracked` (case (b)), skip copying and omit it from both `digests` and `result.staged` so `driver_written_lane_paths` does not discard it on teardown, `promote_set_baselines` evaluates it as a newly created lane file (idempotent if identical to `shared_root`, conflict if different), and the prompt does not claim it was pre-staged read-only.
       - For each path in `preserve_modified` (case (a)), skip overwriting `dst` and retain the prior manifest digest in `digests[lane_rel]` so teardown and promotion still detect the worker's modification.
       - For each remaining file, unseal any existing untouched `0444` destination (`os.chmod(dst, 0o600)`), copy bytes via `_atomic_write_bytes` (never symlink or hardlink), seal with `SEALED_FILE_MODE` (`0444`), and record its SHA-256 digest in `digests[lane_rel]` and `result.staged`.
       - Write `.aw/state/set-baselines-staged.json` atomically (`{"schema_version": 1, "set_id": valid_set_id, "files": dict(sorted(digests.items()))}`) whenever `digests` is non-empty (skip writing an empty manifest if every shared path was preserved under case (b)).
   - Implement `promote_set_baselines(lane_root: Path, repo: Path, set_id: str) -> SetBaselinesPromotionResult` (proposed):
     - Validate `set_id`; if invalid, return `invalid=(str(set_id),)` with zero writes.
     - Verify `lane_root` is an existing non-symlink directory and resolve `lane_res = lane_root.resolve()`. Verify no symlink components along `Path(SET_BASELINES_REL_PREFIX) / valid_set_id` under `lane_res` and that `lane_dir = lane_res / SET_BASELINES_REL_PREFIX / valid_set_id` resolves inside `lane_res`; if any ancestor or `lane_dir` is a symlink or escapes `lane_res`, return `invalid=(set_baselines_lane_rel(valid_set_id),)` with zero writes. If `lane_dir` does not exist, return empty clean result.
     - Acquire a per-Set advisory file lock at `ipd_lifecycle.control_state_dir(repo, "locks", f"set-baselines-{valid_set_id}.lock")` (using `fcntl.flock` where available, degrading gracefully on platforms without `fcntl`) so concurrent integrations serialize writes into `shared_root`.
     - Load `staged_manifest = read_set_baselines_manifest(lane_res)` and walk `lane_dir` deterministically (`sorted`):
       - Refuse symlinks, non-regular files, path escapes, and git-tracked paths into `invalid`.
       - Compute `src_sha = _sha256_file(src)`.
       - If `lane_rel` is in `staged_manifest`:
         - If `src_sha == staged_manifest[lane_rel]`: record in `skipped_unchanged` and continue.
         - If `src_sha != staged_manifest[lane_rel]`: the worker modified a pre-staged read-only baseline; record `lane_rel` in `conflicts` and do NOT overwrite `shared_root`.
       - Otherwise (`lane_rel` is newly created in the lane):
         - Verify destination `dst = shared_root / rel_posix` has no symlink components and resolves inside `shared_root.resolve()`.
         - If `dst` exists and is a symlink or non-file: record in `invalid`.
         - If `dst` exists and `_sha256_file(dst) == src_sha`: idempotent success; record `lane_rel` in `promoted` and `digests[lane_rel] = src_sha`.
         - If `dst` exists and `_sha256_file(dst) != src_sha`: record `lane_rel` in `conflicts` and do NOT overwrite `dst`.
         - If `dst` does not exist: create parent directories, copy bytes atomically via `_atomic_write_bytes` (mode `0o644` so later reads and operator cleanup work cleanly while lane copies remain sealed `0444`), verify digest, and record `lane_rel` in `promoted` and `digests[lane_rel] = src_sha`.
     - Whenever any file was promoted, conflicted, or marked invalid, verify `SET_BASELINES_PROMOTED_MANIFEST_REL` has no symlink components and resolves inside `lane_res` (recording `SET_BASELINES_PROMOTED_MANIFEST_REL` in `invalid` without writing if compromised) and write `.aw/state/set-baselines-promoted.json` atomically (`{"schema_version": 1, "set_id": valid_set_id, "promoted": dict(sorted(digests.items())), "conflicts": sorted(conflicts), "invalid": sorted(invalid)}`).
   - Update `agent_workflows/lane_containment.py::driver_written_lane_paths(lane_root)` (`E-02`):
     - Verify and add `SET_BASELINES_MANIFEST_REL` plus each listed regular non-symlink file strictly under `.aw/state/set-baselines/` inside `lane_root.resolve()` whose current SHA-256 matches the staged manifest.
     - Verify and add `SET_BASELINES_PROMOTED_MANIFEST_REL` plus each regular non-symlink file strictly under `.aw/state/set-baselines/` listed in `"promoted"` inside `lane_root.resolve()` whose current SHA-256 matches the promoted manifest.
   - Update `agent_workflows/lane_containment.py::inventory_lane` (`E-02`):
     - Read `set_baselines_manifest_keys = set(read_set_baselines_manifest(lane))` and `_promoted_map, set_baselines_conflict_keys = read_set_baselines_promoted_manifest(lane)`.
     - Treat any path absent from `accounted` where `norm_path.startswith(SET_BASELINES_REL_PREFIX + "/")` or `norm_path in set_baselines_manifest_keys` or `norm_path in set_baselines_conflict_keys` as `unknown_untracked` (even when gitignored under `.aw/state/`), so unpromoted, worker-modified, or conflicting Set baselines always preserve the lane instead of being silently destroyed.

2. **`agent_workflows/runner_shared.py` (`E-03`)**:
   - Define `SET_BASELINES_STAGE_FAILED_CODE = "set-baselines-stage-failed"`.
   - Add helper `_item_set_baseline_id(item: Mapping[str, Any] | None, *, repo: Path | None = None, plan_path: Path | None = None) -> str | None` (proposed): read `item.get("setid")`, falling back to `_read_state_for_path(owner_root, plan_path, record_type="ipd")` (`st.set_id` or `st.fields.get("set")`) when absent, and validate via `lane_containment.validate_set_baseline_id`.
   - Add shared promotion helper `_promote_integrated_lane_set_baselines(...)` (proposed) so all three integration success paths apply the same promotion logic without duplicating code.
   - Extend `agent_workflows/runner_shared.py::build_prompt` with optional keyword-only parameters `set_baselines_dir: str | None = None` and `staged_set_baselines: Sequence[str] | None = None` (both defaulting to `None`, preserving backward compatibility with all host wrappers and direct callers). When `lane_root is not None` and `set_baselines_dir` is set, append a pure-ASCII `## Shared Set baselines` section naming only the lane-relative directory (`<set_baselines_dir>/`), listing any pre-staged read-only (`0444`) files from prior integrated plans in the Set (or noting that none exist yet), and stating that new baseline files written there are promoted to the Set's shared home upon successful integration without overwriting existing files. When `lane_root is None`, emit nothing (preserving specification `50wuq-buw14` R1.3).
   - In `agent_workflows/runner_shared.py::execute_item_core`:
     - Initialize `set_id: str | None = None` before the isolated lane preparation block so later branches never hit an unbound local.
     - In the isolated execute-lane preparation block (`if work_dir and not is_review and not is_production:`, inside `if not is_prompt_execution:`, adjacent to `stage_local_inputs` and before `build_prompt`, `write_prompt`, and `materialize_lane_inputs`):
       - Resolve `set_id = _item_set_baseline_id(item, repo=repo, plan_path=plan_path)`.
       - When `set_id` is present, call `sb_res = lane_containment.stage_set_baselines(lane_root, repo, set_id)`.
       - If `sb_res.invalid`: tear down `wt_handle` via `lane_containment.teardown_lane_if_classified` if freshly created (`getattr(wt_handle, "disposition", "created") == "created"`), call `record_refusal(item, code=SET_BASELINES_STAGE_FAILED_CODE, ...)` naming the invalid paths, mark `fail-gate`, emit event `lane-set-baselines-stage-failed`, save state, and return before launching a worker.
       - Otherwise record `set_baselines_dir = lane_containment.set_baselines_lane_rel(set_id)` and `staged_set_baselines = sb_res.staged`, record `attempt["lane_set_baselines_staged"] = list(sb_res.staged)` and event `lane-set-baselines-staged` when `sb_res.staged` is non-empty, and pass `set_baselines_dir` and `staged_set_baselines` to BOTH isolated `build_prompt(...)` call sites in `execute_item_core` (fresh answer-resume and normal execution).
     - In the post-integration success branch (before `if lane_preserved_for_missing_input ... elif wt_handle is not None: teardown_lane_if_classified`):
       - When `wt_handle is not None` and `work_dir` and `promo_set_id = set_id or _item_set_baseline_id(item, repo=repo, plan_path=plan_path)` is present, call `promo_res = lane_containment.promote_set_baselines(Path(work_dir), repo, promo_set_id)`.
       - If `promo_res.promoted`: record `attempt["lane_set_baselines_promoted"] = list(promo_res.promoted)` and emit event `lane-set-baselines-promoted`.
       - If `promo_res.conflicts` or `promo_res.invalid`: record `attempt["lane_set_baselines_conflicts"] = list(promo_res.conflicts)` (and `attempt["lane_set_baselines_invalid"] = list(promo_res.invalid)` when non-empty) and emit event `lane-set-baselines-promotion-conflict`; because conflicting and invalid paths remain outside `promoted`, the immediately following `teardown_lane_if_classified` preserves the lane automatically.
   - In `agent_workflows/runner_shared.py::retry_deferred_integrations` (`_finish` callback, immediately before `lane_containment.teardown_lane_if_classified`):
     - When `handle` has an existing worktree directory (`handle.path.is_dir()`) and `_item_set_baseline_id(item, repo=repo)` resolves a valid `set_id`, call `lane_containment.promote_set_baselines(Path(handle.path), repo, set_id)` and record the same attempt fields and `lane-set-baselines-promoted` / `lane-set-baselines-promotion-conflict` events so deferred integrations promote baselines cleanly before teardown (and preserve the lane on conflict).
   - In `agent_workflows/runner_shared.py::reintegrate_lane`:
     - When `integrated` is `True`, `not retired`, and `bool(candidate.worktree and str(candidate.worktree).strip())` with `handle.path.is_dir()` and `handle.path.resolve() != repo.resolve()`: resolve `set_id` for `candidate.id6` via `artifact_meta.read(candidate.id6, project_context=_meta_context_for_repo(repo, artifact_meta, project_context))` (falling back to the lane's staged manifest `set_id`), call `promo_res = lane_containment.promote_set_baselines(handle.path, repo, set_id)`, and if `promo_res.conflicts` or `promo_res.invalid` is non-empty, append a plain-language warning naming those paths to `reason` before returning `REINTEGRATE_OK` so conflicts are never silently discarded.

3. **`agent_workflows/work_cmd.py` (`E-04`)**:
   - In `agent_workflows/work_cmd.py::run_work_begin`: after allocating the isolated worktree `handle` and staging any `local_inputs`, resolve `set_id` from `plan_state` (`plan_state.set_id` or `plan_state.fields.get("set")`) and validate via `lane_containment.validate_set_baseline_id`.
   - When `set_id` is valid, call `sb_res = lane_containment.stage_set_baselines(Path(handle.path), repo_root, set_id)`. If `sb_res.invalid` is non-empty, tear down a freshly created worktree via `lane_containment.teardown_lane_if_classified(repo=repo_root, handle=handle)` when `getattr(handle, "disposition", "created") == "created"` (preventing an orphaned empty worktree), print a clear error naming the invalid paths, and return exit code `2` before opening the session.
   - Include `; staged <N> set-baselines file(s)` in the startup summary line when `sb_res.staged` is non-empty. Plans in main-checkout mode (`main_checkout: required` with `attended: required`) already return before worktree allocation and skip staging.

4. **`tests/test_set_baselines.py` (`E-05`)**:
   - Test `validate_set_baseline_id`, `set_baselines_shared_dir` (standard `.aw/` repository vs `clean-delta` / `AW_HOME` routing via `control_state_dir`), and `set_baselines_lane_rel`.
   - Test `stage_set_baselines`: empty/absent shared store returns clean empty result; populated shared store copies regular files atomically as `0444` (verifying link independence: `st_nlink == 1` and distinct inode from source per `50wuq-buw14` R5.2) and writes `.aw/state/set-baselines-staged.json`; symlink, compromised manifest symlink, or tracked destination fails closed in Phase 1 with zero files written to `lane_root`; retry preserves both worker-modified pre-staged files (case (a), retaining the prior manifest digest) and worker-created files absent from the prior manifest (case (b), omitting them from the staged manifest and `result.staged` so teardown preserves them and promotion detects conflicts).
   - Test `promote_set_baselines`: promotes new files atomically into `set_baselines_shared_dir`, skips unchanged pre-staged files, treats identical destination SHA-256 as idempotent success, refuses overwrite on conflicting destination SHA-256 or modified pre-staged file without mutating the shared file, refuses symlinks (including ancestor symlinks and compromised promoted-manifest symlinks), and writes `.aw/state/set-baselines-promoted.json`.
   - Test `driver_written_lane_paths` and `inventory_lane` / `teardown_lane_if_classified`: clean teardown succeeds when staged files are untouched and newly written baselines are promoted (tested both with and without `.aw/.gitignore`); tampered manifests naming paths outside `.aw/state/set-baselines/<set_id>/` are rejected and never mark unrelated files discardable; teardown refuses and preserves the lane (`unknown_untracked`) when a baseline under `.aw/state/set-baselines/<set_id>/` is unpromoted, modified after staging, or hit a promotion conflict.
   - Test end-to-end two-plan Set execution parametrized across `oc` and `agy` via `execute_item_core`: Plan 1 runs in an isolated lane, writes `.aw/state/set-baselines/<set_id>/before/metrics.txt`, integrates to `main`, and tears down cleanly; Plan 2 runs in a fresh isolated lane, receives `.aw/state/set-baselines/<set_id>/before/metrics.txt` read-only (`0444`) and listed under `## Shared Set baselines` in its prompt, and reads the exact content without rebuilding it; verify a failed/unintegrated Plan 1 does NOT promote baselines into the shared store.
   - Test `retry_deferred_integrations` promotes baselines before teardown when a deferred lane integrates cleanly, test `reintegrate_lane` promotes baselines from a preserved executed lane (including repo-scoped `project_context` when invoked outside `repo` and surfacing conflict warnings in `outcome.reason`), and test `aw work begin` stages existing Set baselines into the allocated isolated worktree and tears down a freshly created worktree on invalid shared-store exit `2`.
   - Test specification `50wuq-buw14` R1.1 (zero absolute out-of-lane paths in the isolated prompt with `set_baselines_dir` and `staged_set_baselines`), R1.3 (non-isolated `build_prompt` remains byte-identical), and pure-ASCII prompt output.

## Deferred / out of scope (with reason)

- Specification `50wuq-buw14` Section R5 amendment, `DECISIONS.md` decision entry, `.aw/records/plans/README.md` author guidance, and whole-Set validation: owned by sibling child `97kaw-naw76` (Order 02).
  - Carrier: 97kaw-naw76
- Cross-machine or remote-CI replication of Set baselines via git commits: declined because baseline captures are ephemeral multi-megabyte generated dumps that risk `DECISIONS.md` D92 leak-sanitizer exposure and permanent git history bloat.
  - Carrier-Declined: out of scope for backlog 19doz-tev11; repository evidence in `.aw/.gitignore` and `DECISIONS.md` D92 requires generated state snapshots to stay gitignored rather than committed to git history.

## Scope check

- Over-scope: none; edits stay within `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`, and `tests/test_set_baselines.py`. All four host runners (`oc`, `agy`, `codex`, `kiro`) inherit staging, prompt guidance, and promotion automatically through `agent_workflows/runner_shared.py`.
- Under-scope: none for runtime staging, promotion, retention, and behavioral tests. Specification and documentation updates are assigned to sibling child `97kaw-naw76`.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`
2. `python3 -m pytest` (bare core suite)
3. `aw check meta` and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-01-65raf-qok76-implement-set-shared-baselines-staging-integration-promotion.ipd.md`

## Spec / documentation sync

Deferred to sibling child `97kaw-naw76` (Order 02), which amends `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` Section R5, appends the decision entry to `DECISIONS.md`, and updates `.aw/records/plans/README.md`.

## Open questions

None. Repository evidence settles the architecture cleanly: `.aw/.gitignore` and `DECISIONS.md` D92 forbid committing generated `.aw/state/` dumps into permanent git history (leak-containment and record-sweep collision rules), `DECISIONS.md` D176 addendum and specification `50wuq-buw14` R3.3a/R5.1/R5.2/R5.5 establish copy-based read-only (`0444`) up-front lane assembly with SHA-256 manifest teardown accounting, and `agent_workflows/ipd_lifecycle.py::control_state_dir` establishes the routing boundary for standard and `clean-delta` repositories.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/lane_containment.py` hunks showing `SET_BASELINES_DIR_NAME`, `SET_BASELINES_REL_PREFIX`, `SET_BASELINES_MANIFEST_REL`, `SET_BASELINES_PROMOTED_MANIFEST_REL`, `validate_set_baseline_id`, `set_baselines_shared_dir`, `stage_set_baselines`, and `promote_set_baselines`, plus passing `python3 -m pytest -v tests/test_set_baselines.py` test names covering empty-store staging, `0444` link-independent copy staging, Phase 1 symlink/manifest-symlink/tracked zero-write refusal, retry preservation for both worker-modified and worker-created files, write-once promotion, idempotent re-promotion, and conflict non-overwrite.
  - Observed evidence:
    ```diff
    @@ -1566,4 +1567,760 @@ def stage_local_inputs(
    +SET_BASELINES_DIR_NAME = "set-baselines"
    +SET_BASELINES_REL_PREFIX = ".aw/state/set-baselines"
    +SET_BASELINES_MANIFEST_REL = ".aw/state/set-baselines-staged.json"
    +SET_BASELINES_PROMOTED_MANIFEST_REL = ".aw/state/set-baselines-promoted.json"
    +class SetBaselinesStagingResult(NamedTuple): ...
    +class SetBaselinesPromotionResult(NamedTuple): ...
    +def validate_set_baseline_id(set_id: str | None) -> str | None: ...
    +def set_baselines_shared_dir(repo: Path | str, set_id: str) -> Path:
    +    ...
    +    return _ipd_lifecycle.control_state_dir(repo, SET_BASELINES_DIR_NAME, valid_set_id)
    +def set_baselines_lane_rel(set_id: str) -> str: ...
    +def read_set_baselines_manifest(lane_root: Path | str) -> dict[str, str]: ...
    +def read_set_baselines_promoted_manifest(lane_root: Path | str) -> tuple[dict[str, str], tuple[str, ...]]: ...
    +def stage_set_baselines(lane_root: Path, repo: Path, set_id: str) -> SetBaselinesStagingResult: ...
    +def promote_set_baselines(lane_root: Path, repo: Path, set_id: str) -> SetBaselinesPromotionResult: ...
    ```
    ```text
    $ python3 -m pytest -v -rA tests/test_set_baselines.py
    PASSED tests/test_set_baselines.py::test_validate_set_baseline_id_and_lane_rel
    PASSED tests/test_set_baselines.py::test_set_baselines_shared_dir_routes_standard_vs_clean_delta
    PASSED tests/test_set_baselines.py::test_stage_set_baselines_empty_or_absent_store_returns_clean_empty
    PASSED tests/test_set_baselines.py::test_stage_set_baselines_copies_0444_link_independent_and_writes_manifest
    PASSED tests/test_set_baselines.py::test_stage_set_baselines_phase1_refuses_symlinks_manifest_symlink_and_tracked_zero_writes
    PASSED tests/test_set_baselines.py::test_stage_set_baselines_retry_preserves_modified_and_worker_created_files
    PASSED tests/test_set_baselines.py::test_promote_set_baselines_write_once_idempotent_conflict_and_symlinks
    ============================== 22 passed in 5.52s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/lane_containment.py` hunks showing `driver_written_lane_paths` and `inventory_lane` updates, plus passing `python3 -m pytest -v tests/test_set_baselines.py -k "teardown or inventory or preserve or tamper"` output proving clean teardown for untouched staged and promoted baselines (with and without `.aw/.gitignore`), rejection of tampered manifests naming paths outside `.aw/state/set-baselines/<set_id>/`, and preservation (`unknown_untracked`) for unpromoted, modified, and conflicting Set baselines.
  - Observed evidence:
    ```diff
    @@ -4673,4 +5430,64 @@ def driver_written_lane_paths(lane_root: Path | str) -> set[str]:
    +    sb_staged_file = root / SET_BASELINES_MANIFEST_REL
    +    ...
    +            paths.add(SET_BASELINES_MANIFEST_REL)
    +            for rel_posix, expected_sha in read_set_baselines_manifest(root).items():
    +                if not rel_posix.startswith(SET_BASELINES_REL_PREFIX + "/"):
    +                    continue
    +                ...
    +                    if _sha256_file(candidate_res) == expected_sha:
    +                        paths.add(rel_posix)
    +    sb_promoted_file = root / SET_BASELINES_PROMOTED_MANIFEST_REL
    +    ...
    +            paths.add(SET_BASELINES_PROMOTED_MANIFEST_REL)
    +            promoted_map, _conflict_keys = read_set_baselines_promoted_manifest(root)
    +            for rel_posix, expected_sha in promoted_map.items():
    +                ...
    +                    if _sha256_file(candidate_res) == expected_sha:
    +                        paths.add(rel_posix)
    @@ -5010,2 +5850,5 @@ def inventory_lane(
         local_inputs_manifest_keys = set(read_local_inputs_manifest(lane))
    +    set_baselines_manifest_keys = set(read_set_baselines_manifest(lane))
    +    _sb_promoted_map, _sb_conflict_tuple = read_set_baselines_promoted_manifest(lane)
    +    set_baselines_conflict_keys = set(_sb_conflict_tuple)
    @@ -5115,6 +5958,13 @@ def inventory_lane(
    -        elif status == PORCELAIN_UNTRACKED or norm_path in local_inputs_manifest_keys:
    +        elif (
    +            status == PORCELAIN_UNTRACKED
    +            or norm_path in local_inputs_manifest_keys
    +            or norm_path.startswith(SET_BASELINES_REL_PREFIX + "/")
    +            or norm_path in set_baselines_manifest_keys
    +            or norm_path in set_baselines_conflict_keys
    +        ):
                 unknown_untracked.append(path)
    ```
    ```text
    $ python3 -m pytest -v -rA tests/test_set_baselines.py -k "teardown or inventory or preserve or tamper"
    PASSED tests/test_set_baselines.py::test_tampered_manifests_outside_prefix_are_rejected_by_inventory
    PASSED tests/test_set_baselines.py::test_stage_set_baselines_retry_preserves_modified_and_worker_created_files
    PASSED tests/test_set_baselines.py::test_teardown_and_inventory_clean_after_stage_and_promote[True]
    PASSED tests/test_set_baselines.py::test_teardown_and_inventory_clean_after_stage_and_promote[False]
    PASSED tests/test_set_baselines.py::test_inventory_and_teardown_preserve_unpromoted_modified_and_conflicting_baselines
    PASSED tests/test_set_baselines.py::test_deferred_integration_promotes_set_baselines_before_teardown
    ============================== 6 passed in 1.80s ===============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/runner_shared.py` hunks showing `build_prompt`, `execute_item_core` staging (both `build_prompt` call sites) and post-integration promotion, `retry_deferred_integrations` promotion, and `reintegrate_lane` promotion, plus passing `python3 -m pytest -v tests/test_set_baselines.py -k "runner or deferred or reintegrate or prompt"` output proving two-plan Set baseline handoff across both `oc` and `agy`, no promotion on failed turns, `retry_deferred_integrations` promotion, `reintegrate_lane` promotion (with repo-scoped context and surfaced conflict warning), R1.1 zero out-of-lane paths, and R1.3 byte-identical non-isolated prompts.
  - Observed evidence:
    ```diff
    @@ -16578,2 +16578,18 @@ def retry_deferred_integrations(
    +        if (handle is not None and getattr(handle, "path", None)
    +            and Path(handle.path).is_dir() and Path(handle.path).resolve() != repo.resolve()):
    +            deferred_set_id = _item_set_baseline_id(item, repo=repo)
    +            if deferred_set_id:
    +                _promote_integrated_lane_set_baselines(lane_root=Path(handle.path), repo=repo, set_id=deferred_set_id, run_dir=run_dir, item=item, attempt=(attempts[-1] if attempts else None))
    @@ -17347,2 +17363,41 @@ def reintegrate_lane(
    +    if (not retired and bool(candidate.worktree and str(candidate.worktree).strip())
    +        and handle.path.is_dir() and handle.path.resolve() != repo.resolve()):
    +        ...
    +        _reint_ctx = _meta_context_for_repo(repo, _am, _pc)
    +        _reint_st = _am.read(candidate.id6, project_context=_reint_ctx)
    +        ...
    +        if reint_set_id:
    +            promo_res = _promote_integrated_lane_set_baselines(lane_root=handle.path, repo=repo, set_id=reint_set_id)
    +            if promo_res is not None and (promo_res.conflicts or promo_res.invalid):
    +                reason = f"{reason}; warning: Set baseline promotion for {reint_set_id} left unpromoted file(s) in the lane (...)"
    @@ -31926,2 +31981,3 @@
    +SET_BASELINES_STAGE_FAILED_CODE: str = "set-baselines-stage-failed"
    @@ -48094,2 +48262,4 @@ def build_prompt(
    +    set_baselines_dir: str | None = None,
    +    staged_set_baselines: Sequence[str] | None = None,
    @@ -48231,3 +48427,3 @@ def build_prompt(
    -Mode: {mode}{lane_notice}{verify_notice}{correction_notice}{isolation_notice}{staged_inputs_notice}
    +Mode: {mode}{lane_notice}{verify_notice}{correction_notice}{isolation_notice}{staged_inputs_notice}{set_baselines_notice}
    @@ -57328,2 +57527,88 @@ def execute_item_core(
    +            set_id = _item_set_baseline_id(item, repo=repo, plan_path=plan_path)
    +            if set_id:
    +                sb_res = lane_containment.stage_set_baselines(lane_root, repo, set_id)
    +                if sb_res.invalid: ... record_refusal(item, code=SET_BASELINES_STAGE_FAILED_CODE, ...) ... return
    +                set_baselines_dir = lane_containment.set_baselines_lane_rel(set_id)
    +                staged_set_baselines = sb_res.staged
    @@ -57373,2 +57658,4 @@ def execute_item_core(
    +                set_baselines_dir=set_baselines_dir,
    +                staged_set_baselines=staged_set_baselines or None,
    @@ -57390,2 +57677,4 @@ def execute_item_core(
    +                    set_baselines_dir=set_baselines_dir,
    +                    staged_set_baselines=staged_set_baselines or None,
    @@ -63833,2 +64122,15 @@ def execute_item_core(
    +                            if wt_handle is not None and work_dir:
    +                                promo_set_id = set_id or _item_set_baseline_id(item, repo=repo, plan_path=plan_path)
    +                                if promo_set_id:
    +                                    _promote_integrated_lane_set_baselines(lane_root=Path(work_dir), repo=repo, set_id=promo_set_id, run_dir=run_dir, item=item, attempt=attempt)
    ```
    ```text
    $ python3 -m pytest -v -rA tests/test_set_baselines.py -k "runner or deferred or reintegrate or prompt"
    PASSED tests/test_set_baselines.py::test_prompt_purity_r11_r13_and_ascii_with_set_baselines
    PASSED tests/test_set_baselines.py::test_deferred_integration_promotes_set_baselines_before_teardown
    PASSED tests/test_set_baselines.py::test_runner_invalid_shared_baseline_fails_closed_and_tears_down_lane[oc]
    PASSED tests/test_set_baselines.py::test_runner_invalid_shared_baseline_fails_closed_and_tears_down_lane[agy]
    PASSED tests/test_set_baselines.py::test_runner_failed_turn_does_not_promote_set_baselines[agy]
    PASSED tests/test_set_baselines.py::test_reintegrate_lane_promotes_baselines_outside_cwd_and_surfaces_conflict_warning
    PASSED tests/test_set_baselines.py::test_runner_failed_turn_does_not_promote_set_baselines[oc]
    PASSED tests/test_set_baselines.py::test_runner_two_plan_set_handoff[oc]
    PASSED tests/test_set_baselines.py::test_runner_two_plan_set_handoff[agy]
    ============================== 9 passed in 3.98s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `git diff -- agent_workflows/work_cmd.py` hunks showing `stage_set_baselines` wiring and freshly created worktree cleanup on invalid shared-store failure in `run_work_begin`, plus passing `python3 -m pytest -v tests/test_set_baselines.py -k "work_begin"` output proving `aw work begin` stages existing Set baselines into an isolated worktree and tears down a freshly created worktree while exiting `2` on invalid shared-store entries.
  - Observed evidence:
    ```diff
    @@ -598,6 +598,29 @@ def run_work_begin(args: argparse.Namespace) -> int:
    +    staged_set_baselines: Tuple[str, ...] = ()
    +    from agent_workflows import lane_containment as _lc
    +
    +    raw_set_id = getattr(plan_state, "set_id", None) or plan_fields.get("set")
    +    set_id = _lc.validate_set_baseline_id(
    +        raw_set_id if isinstance(raw_set_id, str) else None
    +    )
    +    if set_id:
    +        sb_res = _lc.stage_set_baselines(Path(handle.path), repo_root, set_id)
    +        if sb_res.invalid:
    +            if getattr(handle, "disposition", "created") == "created":
    +                _lc.teardown_lane_if_classified(
    +                    repo=repo_root,
    +                    handle=handle,
    +                    allow_no_run_if_no_submissions=True,
    +                )
    +            print(
    +                f"aw work begin: cannot stage shared Set baselines for {plan_id} "
    +                f"(set {set_id}): invalid: " + ", ".join(sb_res.invalid)
    +            )
    +            return 2
    +        staged_set_baselines = sb_res.staged
    @@ -616,9 +639,14 @@ def run_work_begin(args: argparse.Namespace) -> int:
    +    sb_note = (
    +        f"; staged {len(staged_set_baselines)} set-baselines file(s)"
    +        if staged_set_baselines
    +        else ""
    +    )
         print(
             f"aw work begin: validated {plan_path.name}; allocated worktree {handle.path} "
    -        f"(branch {handle.branch}, base {handle.base_commit[:12]}){staged_note}"
    +        f"(branch {handle.branch}, base {handle.base_commit[:12]}){staged_note}{sb_note}"
         )
    ```
    ```text
    $ python3 -m pytest -v -rA tests/test_set_baselines.py -k "work_begin"
    PASSED tests/test_set_baselines.py::test_work_begin_main_checkout_skips_set_baselines_staging
    PASSED tests/test_set_baselines.py::test_work_begin_stages_set_baselines_and_cleans_up_fresh_worktree_on_invalid
    ============================== 2 passed in 2.98s ===============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing outputs from `python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py`, the bare core suite `python3 -m pytest`, `aw check meta`, `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-01-65raf-qok76-implement-set-shared-baselines-staging-integration-promotion.ipd.md`, and `git show --stat` of the `aw commit 65raf-qok76` commit listing only declared `Scope-Paths`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_set_baselines.py tests/test_lane_local_inputs.py tests/test_lane_prompt_purity.py tests/test_driver_prompt_ascii.py tests/test_runner_shared.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    196 passed in 7.42s

    $ aw suite
    NOTE: 10110 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4539 passed, 1 skipped, 11 warnings in 92.38s (0:01:32)

    $ aw check meta
    0 metadata drift findings across 3961 record(s)

    $ aw ipd lint --phase pre-transition .aw/records/plans/pending/20261210-planfambls-01-65raf-qok76-implement-set-shared-baselines-staging-integration-promotion.ipd.md
    -    ◕  approved     plan        20261210-planfambls-01-65raf-qok76  [low]  conforming

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11971,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git show --stat 7eead8cca4e8ca93e7795923e70ba7e0b0e746bf
    commit 7eead8cca4e8ca93e7795923e70ba7e0b0e746bf (HEAD -> aw/lane/65raf-qok76)
        work(65raf-qok76): Implement Set-shared baselines staging, integration promotion, and lane retention
     agent_workflows/lane_containment.py |  860 ++++++++++++++++++-
     agent_workflows/runner_shared.py    |  304 ++++++-
     agent_workflows/work_cmd.py         |   30 +-
     tests/test_set_baselines.py         | 1566 +++++++++++++++++++++++++++++++++++
     4 files changed, 2753 insertions(+), 7 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/65raf-qok76.jsonl`). This plan has no upstream `Item-Dependencies` and is unattended-runnable in an isolated lane worktree.

Scope fence (declared in `.aw/records/meta/65raf-qok76.jsonl`): `agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `agent_workflows/work_cmd.py`, `tests/test_set_baselines.py`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output and diffs into `V-01` through `V-05`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 65raf-qok76 -- <paths>`; never use `git add -A`, bare `git add`, or `git commit -a`; never push or tag.

Lifecycle: transition to `.aw/records/plans/executed/` only through `aw ipd finalize 65raf-qok76 --actor <agent/model> --message <summary> --apply` (never raw `git mv`) after every `E-*` is `performed`, every `V-*` is `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms. Under a managed runner, the runner performs finalize automatically.
