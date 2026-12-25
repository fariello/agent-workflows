---
id: 37gat-hec73
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/37gat-hec73.jsonl; use `aw show 37gat-hec73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix companion spec review lane reconciliation and sweep teardown

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix two defects in the isolated review-sweep pipeline for repositories configured with `records_backend: companion` (`public-target-private-companion`, where durable records live in an external companion repository rather than the target repository):

1. Resolve relocated specifications and their metadata logs inside the staged lane worktree by artifact identifier (`id6`, covering both 6-character and hyphenated 10-character IDs) during `agent_workflows/runner_shared.py::reconcile_disposition`. Successful companion spec reviews then return `reviewed` instead of reading the untouched pre-move companion file and failing with `spec-review-refused`.
2. Preserve review-sweep lane worktrees in `agent_workflows/lane_containment.py::inventory_lane` and `agent_workflows/lane_containment.py::teardown_review_sweep_lane` when any participating item preserved the sweep lane itself (`preserved_retention_reasons` targeting that sweep lane rather than a separate parked branch), or when gitignored `<lane>/.aw/records/` holds unintegrated companion-staged modifications, symlinks, corrupt baseline data, or deletions.

This plan graduates backlog item `31buw-sig98` (`.aw/records/backlog/graduated/20261223-compspecrev-01-31buw-sig98-companion-spec-review-lane-reconcile-and-teardown.backlog.md`) and inherits its `Blocks-Release: next` release gate.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Companion spec lane reconciliation

- [x] E-01 Update `agent_workflows/runner_shared.py::reconcile_disposition` and add `_resolve_staged_companion_spec_path` (proposed) so spec review reconciliation resolves relocated specs by `id6` inside `<lane>/.aw/records/` when `source` is a companion-staged lane.
  - Depends on: none
  - Expected outcome: When `agent_workflows/lane_containment.py::companion_staged_records_root` returns `<lane>/.aw/records` for `source`, `reconcile_disposition` locates the spec by `id6` inside `<lane>/.aw/records/` via staged `meta/<id6>.jsonl` (using a staged context derived from `agent_workflows/runner_shared.py::_meta_context_for_repo`, checking `st.type == "spec"`, and resolving `st.path` via `agent_workflows/runner_shared.py::_resolve_meta_abs_path`) and a non-symlink scan of `<lane>/.aw/records/specs/`, then reads its status through `agent_workflows/runner_shared.py::_read_state_for_path`. It returns `("reviewed", None)` when the spec moved to `specs/reviewed/` with a conforming gate review under `<lane>/.aw/records/reviews/`, and fails closed (`status = None`, `fail-gate`) without falling back to the external companion file if the staged spec was deleted without relocation or matches multiple files.
  - Execution state: performed

### Task group 2: Companion-staged inventory and review-sweep lane teardown preservation

- [x] E-02 Update `agent_workflows/lane_containment.py::inventory_lane` to classify unintegrated companion-staged modifications, additions, symlinks, corrupt or invalid baseline entries, and missing baseline entries under `<lane>/.aw/records/` as `unknown_untracked` even when `.aw/records/` is gitignored.
  - Depends on: none
  - Expected outcome: In a companion-staged or external-records lane whose `.aw/.gitignore` ignores `/records/`, `inventory_lane` places any unaccounted entry under `.aw/records/` (modified staged files, newly created files such as `specs/reviewed/...` or `reviews/*.review.md`, symlinks including a symlinked `.aw/records` directory itself, invalid or missing entries in `.aw/state/companion-staged-baseline.json`, and an unparseable baseline manifest) in `unknown_untracked`, sets `classified = False`, and emits `RETENTION_UNKNOWN_UNTRACKED`. Untouched or routed baseline-matching files stay in `discardable` so clean lanes still tear down.
  - Execution state: performed

- [x] E-03 Update `agent_workflows/lane_containment.py::LaneInventory` and `agent_workflows/lane_containment.py::teardown_review_sweep_lane` to refuse sweep-lane teardown when any participating item preserved that sweep lane with `preserved_retention_reasons` (excluding items parked off onto a separate `aw/parked/...` branch) and to pass `repo=repo` into `inventory_lane`.
  - Depends on: E-02
  - Expected outcome: `LaneInventory` carries optional trailing fields `item_retention_reasons: tuple[str, ...] = ()` and `item_retention_detail: str | None = None`. `teardown_review_sweep_lane` collects non-empty `preserved_retention_reasons` in a pre-pass across participating items that preserved `handle` itself (excluding items with `review_parked_off_sweep_lane` or with `preserved_branch`/`preserved_lane_id` targeting another branch or lane), attaches them to every returned `LaneInventory` (including early-return refusals and `resolved`), and returns `LaneTeardownDecision(torn_down=False, inventory=...)` with those codes in `reason_codes` without calling `remove(repo, handle)`. Clean sweeps whose participating items integrated or cleanly parked commits off the sweep lane continue to tear down.
  - Execution state: performed

### Task group 3: Regression verification

- [x] E-04 Add behavioral regression tests in `tests/test_companion_spec_review_reconcile_and_teardown.py` (proposed) covering relocated companion spec reconciliation, clean companion integration and teardown, fail-closed negative cases (stale status, deleted staged spec, duplicate-`id6` ambiguity, symlinked `.aw/records`, corrupt baseline), and sweep-lane teardown refusal versus clean parked-off teardown.
  - Depends on: E-01, E-03
  - Expected outcome: `tests/test_companion_spec_review_reconcile_and_teardown.py` passes under `python3 -m pytest` and verifies every acceptance criterion of backlog item `31buw-sig98` (plus parked-off sweep teardown and symlink/corrupt-baseline fail-closed behavior) using real git repositories configured with `records_backend: companion` and `/records/` in `.aw/.gitignore`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- External-records lane staging: `agent_workflows/lane_containment.py::stage_companion_lane_artifact` copies companion artifacts and their `meta/<id6>.jsonl` logs into `<lane>/.aw/records/` and records SHA-256 digests in `.aw/state/companion-staged-baseline.json` (`COMPANION_STAGED_BASELINE_REL`). `agent_workflows/lane_containment.py::resolve_companion_lane_path` intentionally refuses to resurrect a path listed in that baseline when the worker moved or deleted it during a turn.
- Active staged lane detection: `agent_workflows/lane_containment.py::companion_staged_records_root` returns `<lane>/.aw/records` when `.aw/state/companion-staged-baseline.json` exists, `<lane>/.aw/records` is a non-symlink directory, and the lane resolves to an external records backend (`companion` or stored `home`) whose canonical records root differs from `<lane>/.aw/records`.
- Staged metadata reads: `agent_workflows/runner_shared.py::_read_state_for_path` already redirects `artifact_meta` reads to `<lane>/.aw/records` with `agent_workflows/artifact_meta.py::force_in_memory_cache` whenever the supplied `path` lies inside `companion_staged_records_root(repo)`. Similarly, `agent_workflows/runner_shared.py::_review_attestation_missing_in_tree` already accepts a conforming gate review under `<lane>/.aw/records/reviews/` verified against `<lane>/.aw/records/meta/<id6>.jsonl`.
- Companion record routing: `agent_workflows/runner_shared.py::route_companion_lane_records` validates lane review artifacts via `agent_workflows/runner_shared.py::check_review_lane_artifacts`, writes changed files to `<companion>/records/`, deletes moved-from files after replacement writes succeed, updates `.aw/state/companion-staged-baseline.json` (adding written digests and removing deleted keys), and commits those explicit paths in the companion git repository.
- Lane inventory classification: `agent_workflows/lane_containment.py::inventory_lane` enumerates with `LANE_INVENTORY_STATUS_ARGS` (`git status --porcelain --untracked-files=all --ignored=traditional`), which lists individual ignored files under `/records/` with status `PORCELAIN_IGNORED` (`!!`). Under amended spec `50wuq-buw14` R5.5, `unknown_ignored` does not block teardown, so `inventory_lane` explicitly promotes gitignored `local_inputs` and `set-baselines` paths into `unknown_untracked`. `agent_workflows/lane_containment.py::driver_written_lane_paths` already adds `.aw/state/companion-staged-baseline.json` and every digest-matching baseline file under `.aw/records/` to `accounted`.
- Per-item versus review-sweep teardown: per-item execute teardown callers (`agent_workflows/lane_containment.py::teardown_lane_if_classified`, `agent_workflows/runner_shared.py::teardown_superseded_sibling_lanes`) evaluate `inventory_lane` before calling `agent_workflows/lane_containment.py::clear_preserved_lane_state`. Therefore `preserved_retention_reasons` refusal belongs in `teardown_review_sweep_lane`, not in `inventory_lane`.
- Review-sweep retirement callers: `agent_workflows/runner_shared.py::retire_review_sweep_lane` and `agent_workflows/lanes_cli.py` both delegate sweep-lane teardown to `agent_workflows/lane_containment.py::teardown_review_sweep_lane` and read `decision.torn_down`, `decision.reason`, and `decision.reason_codes`.
- Companion test fixtures: `tests/test_companion_runner_integration.py::_provision_companion_repos` creates a real target and companion repo pair with `records_backend: companion` and `.aw/.gitignore` ignoring `/records/`; `tests/test_companion_review_attestation_kind.py::_write_staged_review` writes conforming staged `.review.md` files.

## Findings

1. **Defect 1 (spec reconciliation falls back to unintegrated companion repo)**: In `agent_workflows/runner_shared.py::reconcile_disposition` (the `atype == "spec"` branch), `agent_workflows/runner_shared.py::queue_artifact_path` calls `agent_workflows/runner_shared.py::discover_specs`, which resolves the external companion records root (`<companion>/records/specs/to-review/...`) because companion integration has not run yet. `agent_workflows/lane_containment.py::resolve_companion_lane_path(..., overwrite=False)` maps that path literally to `<lane>/.aw/records/specs/to-review/...` and refuses to resurrect it after `aw specs set reviewed` moved it to `<lane>/.aw/records/specs/reviewed/...`. Because `staged_spec.is_file()` is `False`, `reconcile_disposition` keeps `spec_path` pointing at the untouched companion file, reads `status = "to-review"`, and returns `("fail-gate", None)` with `SPEC_REVIEW_REFUSAL_CODE` (`spec status still 'to-review' (expected 'reviewed')`). Existing companion tests in `tests/test_companion_review_attestation_kind.py` did not catch this because their helper edited the staged spec in place under `specs/to-review/` instead of moving it to `specs/reviewed/`.
2. **Defect 2A (unintegrated gitignored companion edits ignored during inventory)**: In `agent_workflows/lane_containment.py::inventory_lane`, modified or newly created files under `<lane>/.aw/records/` do not match `driver_written_lane_paths(lane)` (their SHA-256 differs from `.aw/state/companion-staged-baseline.json` or they are absent from the baseline). However, in a standard `public-target-private-companion` repository where `.aw/.gitignore` ignores `/records/`, git reports them with `PORCELAIN_IGNORED` (`!!`). Because `inventory_lane` only promotes `local_inputs` and `set-baselines` out of `PORCELAIN_IGNORED`, unintegrated companion edits fall into `unknown_ignored`, which does not block teardown. In addition, a deleted baseline file produces no porcelain line when `.aw/records/` is gitignored. Existing companion teardown tests in `tests/test_companion_runner_integration.py` removed `/records/` from `.aw/.gitignore` before calling `inventory_lane`, masking this bug.
3. **Defect 2B (`teardown_review_sweep_lane` ignores item `preserved_retention_reasons`)**: When a review turn fails without parking commits off the sweep lane, `agent_workflows/runner_shared.py::execute_item_core` records `worktree-preserved` via `agent_workflows/lane_containment.py::record_lane_preserved` (setting `item["preserved_retention_reasons"]`, such as `["review-turn-failed"]`). Immediately afterward, `agent_workflows/runner_shared.py::retire_review_sweep_lane` calls `agent_workflows/lane_containment.py::teardown_review_sweep_lane`, which inspects only filesystem status, submissions, and branch landing, ignores `preserved_retention_reasons` on participating items, omits `repo=repo` when calling `inventory_lane`, emits `review-sweep-lane-retired`, and deletes the preserved worktree.

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Start["Spec review turn exits 0 in companion lane"] --> Reconcile["reconcile_disposition checks companion_staged_records_root"]
    Reconcile --> Lookup["_resolve_staged_companion_spec_path searches lane .aw/records/ by id6"]
    Lookup --> Found{"Unique regular non-symlink spec found in lane?"}
    Found -->|Yes| ReadState["Read lane status via _read_state_for_path and gate review in lane"]
    Found -->|No| Blocked{"Ambiguous match or removed from companion baseline?"}
    Blocked -->|Yes| FailClosed["Fail closed: status is None (fail-gate)"]
    Blocked -->|No| Fallback["Resolve via queue_artifact_path and resolve_companion_lane_path"]
    ReadState --> Gate{"Status reviewed and gate review present?"}
    Gate -->|Yes| Route["route_companion_lane_records lands edits and updates baseline"]
    Gate -->|No| FailPreserve["record_lane_preserved sets preserved_retention_reasons on sweep lane"]
    FailClosed --> FailPreserve
    Route --> SweepTeardown["retire_review_sweep_lane calls teardown_review_sweep_lane"]
    FailPreserve --> SweepTeardown
    SweepTeardown --> InvCheck["inventory_lane checks git status and companion baseline"]
    InvCheck --> ItemCheck{"Unintegrated .aw/records/ edits or item preserves this sweep lane?"}
    ItemCheck -->|Yes| Preserve["Return torn_down=False and emit review-sweep-lane-preserved"]
    ItemCheck -->|No| Retire["Remove worktree and emit review-sweep-lane-retired"]
```

### 1. Lane-local companion spec resolution in `agent_workflows/runner_shared.py` (`E-01`)

Add a helper `_resolve_staged_companion_spec_path(source: Path, id6: str) -> tuple[Path | None, bool]` (proposed) returning `(resolved_path, ambiguous)` and call it in the `atype == "spec"` branch of `agent_workflows/runner_shared.py::reconcile_disposition`:

1. Check `staged_root = _lc.companion_staged_records_root(source)`.
2. When `staged_root is not None` and `id6` is non-empty:
   - Resolve `source_res = source.resolve()`, `staged_res = staged_root.resolve()`, and `specs_dir = staged_res / "specs"`.
   - **Metadata-first lookup**: If `(staged_res / "meta" / f"{id6}.jsonl").is_file()` and not a symlink, derive a synthetic staged context from `agent_workflows/runner_shared.py::_meta_context_for_repo(source, _meta, _proj_ctx)` overriding `logical_roots["records"] = str(staged_res)` (matching `_read_state_for_path` so `logical_roots["state"]`, `physical_classes`, `repo_root`, and `target_repo` stay intact) and call `artifact_meta.read(id6, project_context=staged_ctx)` inside `with artifact_meta.ephemeral_if_uninitialized(), artifact_meta.force_in_memory_cache():`. When `st.type == "spec"` and `st.path` resolves through `agent_workflows/runner_shared.py::_resolve_meta_abs_path(st.path, staged_res, scan_repo_res, _meta)` to a regular non-symlink file strictly inside `specs_dir.resolve()` with no symlink components from `source_res` (verified via `agent_workflows/lane_containment.py::_assert_no_symlink_components`), select that path.
   - **Filesystem scan fallback inside `staged_root / "specs"`**: If metadata lookup did not find a regular file under `specs_dir` (for example, legacy specs without a JSONL log or stale log paths), walk `specs_dir` using `os.walk(specs_dir, followlinks=False)`, pruning symlinks and escaping directories, skipping `README.md`, and inspecting regular non-symlink `*.spec.md` files strictly inside `specs_dir.resolve()` with no symlink components from `source_res`. Match a file when its `id6` equals `id6` (case-insensitive) via `artifact_meta.read_mirror_id6`, `selectors.declared_id6`, or `artifact_naming.identity_parts(fname)[3]` (only when neither front matter nor legacy `- Id:` declares a different `id6`). Select the file if exactly one match exists; if multiple files claim the same `id6`, return `(None, True)`.
   - **Immediate fail-closed on ambiguity**: When `ambiguous` is `True`, skip the fallback path completely and keep `spec_path = None` and `status = None` (`fail-gate`) rather than picking arbitrarily or reading the external companion file.
   - **No fallback to untouched companion file after lane deletion**: When `ambiguous` is `False` and no staged spec file exists under `specs_dir`, resolve `staged_spec = resolve_companion_lane_path(source, queue_artifact_path(source, item), repo=repo, overwrite=False)`. If `staged_spec is not None and not staged_spec.is_file()`, the spec was recorded in `.aw/state/companion-staged-baseline.json` and removed in the lane, so keep `status = None` and do not read the external companion file. If `staged_spec` exists as a regular file (for example, a spec that had never been staged yet), read `staged_spec`.
3. When a lane-local `spec_path` is selected, call `agent_workflows/runner_shared.py::_read_state_for_path(source, spec_path, record_type="spec", id6=id6 or None)` and `agent_workflows/runner_shared.py::_non_plan_status_from_state(spec_state)`. Because `spec_path` is inside `staged_root`, `_read_state_for_path` automatically reads `<lane>/.aw/records/meta/<id6>.jsonl` using `force_in_memory_cache()`.
4. Keep `_review_attestation_missing_in_tree(repo, source, id6, "spec")` and the non-companion code path unchanged.

### 2. Companion-staged inventory classification in `agent_workflows/lane_containment.py::inventory_lane` (`E-02`)

1. Determine whether `lane` holds companion-staged or external-backend records:
   - `baseline_path = lane / COMPANION_STAGED_BASELINE_REL`; `has_companion_baseline = baseline_path.is_file() and not baseline_path.is_symlink()`.
   - `wt_records = lane / ".aw" / "records"`.
   - Treat `lane` as `has_companion_staged` when `has_companion_baseline` is true, OR `companion_staged_records_root(lane)` is non-`None`, OR (`(wt_records.exists() or wt_records.is_symlink())` and `project_context.resolve_project_context(target_repo=str(repo or lane))` satisfies `is_external_records_backend(ctx)` with canonical `records` root distinct from `wt_records.resolve()` when `wt_records` is not a symlink, or unconditionally when `wt_records.is_symlink()`).
   - Do not treat normal `records_backend: repository` lanes as companion-staged so existing gitignored paths (such as `.aw/records/runs/` or `.aw/records/comms/untracked/`) keep their current behavior.
2. In the `parse_porcelain_entries(out)` loop of `inventory_lane`:
   - Keep the existing earlier branches intact so digest-verified baseline files (`_is_within(path, accounted)`), `.aw/state/locks/meta-*.lock`, and `.aw/records/history.jsonl` continue to classify as `discardable`.
   - In the `unknown_untracked` branch (alongside `local_inputs_manifest_keys` and `SET_BASELINES_REL_PREFIX`), include `has_companion_staged and (norm_path.rstrip("/") == ".aw/records" or norm_path.startswith(".aw/records/"))`. Any modified, newly created, or symlinked file under `.aw/records/` (or a symlinked `.aw/records` directory itself) not in `accounted` therefore lands in `unknown_untracked` even when git reports `PORCELAIN_IGNORED` (`!!`).
3. After the porcelain loop:
   - If `has_companion_staged` and `wt_records.is_symlink()`, append `".aw/records"` to `unknown_untracked` even if git omitted a porcelain entry for it.
   - When `has_companion_baseline` is true (or `baseline_path.is_symlink()`), parse `.aw/state/companion-staged-baseline.json` strictly:
     - If `baseline_path` is a symlink, unreadable, or malformed JSON (not a JSON object with a valid `entries` dict of non-empty string keys and values), append `COMPANION_STAGED_BASELINE_REL` to `unknown_untracked` so a corrupt or tampered baseline fails closed.
     - For each key `rel_posix` in the baseline, reject empty, absolute, or `..`-traversing keys by appending `f".aw/records/{rel_posix}"` (or `COMPANION_STAGED_BASELINE_REL`) to `unknown_untracked`. For each valid relative path `norm_rel`, verify that `(lane / ".aw" / "records" / norm_rel)` exists as a regular non-symlink file strictly inside `wt_records.resolve()` with no symlink components from `lane.resolve()`. If it is missing or a symlink (meaning the lane deleted or moved a staged companion record that `route_companion_lane_records` has not yet routed and popped from the baseline), append `f".aw/records/{norm_rel}"` to `unknown_untracked`.
4. Leave `inventory_lane` independent of `item["preserved_retention_reasons"]` so per-item execute teardown callers that clear `preserved_*` state after `teardown_lane_if_classified` succeeds remain unaffected.

### 3. Participating-item preservation check in `agent_workflows/lane_containment.py::teardown_review_sweep_lane` (`E-03`)

1. Extend `LaneInventory` by appending two optional default-empty fields at the end of the `NamedTuple`:
   - `item_retention_reasons: tuple[str, ...] = ()`
   - `item_retention_detail: str | None = None`
   Update `LaneInventory.classified` to also require `not self.item_retention_reasons`. Update `LaneInventory.reason_codes` to append deduplicated non-empty codes from `self.item_retention_reasons` (skipping codes already present). Update `LaneInventory.reason` to append a clear clause citing `self.item_retention_detail` (or the reason codes) when `self.item_retention_reasons` is non-empty. Include `"item_retention_reasons"` and `"item_retention_detail"` in `LaneInventory.as_dict()`.
2. Add two small helpers in `agent_workflows/lane_containment.py`:
   - `_item_parked_off_sweep_lane(item: Mapping[str, Any], handle: Any) -> bool` (proposed): returns `True` when `item.get("review_parked_off_sweep_lane")` is non-empty, OR `item.get("preserved_branch")` is a non-empty string different from `handle.branch` (such as `aw/parked/<run_id>/<id6>`), OR `item.get("preserved_lane_id")` is a non-empty string different from `handle.lane_id` (such as `parked-<id6>`). These items moved their preservation onto a separate parked branch and reset the shared sweep lane, so their `preserved_retention_reasons` belong to the parked branch rather than `handle` (any leftover unintegrated companion edits on disk under `<lane>/.aw/records/` are independently caught by `inventory_lane` in `E-02`).
   - `_item_preserves_handle(item: Mapping[str, Any], handle: Any) -> bool` (proposed): returns `False` when `_item_parked_off_sweep_lane(item, handle)` is `True`; otherwise returns `True` when any of `item.get("preserved_lane_id")`, `item.get("preserved_branch")`, or `item.get("preserved_worktree")` matches `handle` (`lane_id`, `branch`, or resolved `path`).
3. In `teardown_review_sweep_lane`:
   - Pass `repo=repo` to every `inventory_lane(...)` call inside `teardown_review_sweep_lane`.
   - Run a **pre-pass** over `items` BEFORE the per-item probe loop so early returns never drop item-level retention reasons:
     - Extract non-empty stripped reason strings from `item.get("preserved_retention_reasons") or ()`.
     - Treat `item` as preserving this sweep lane when `item_reasons` is non-empty, `not _item_parked_off_sweep_lane(item, handle)`, AND (`item_recorded_attempt_in_lane(item, handle)` OR `_item_preserves_handle(item, handle)`).
     - Record matching codes into `preserved_item_codes` (order-preserving deduplication) and append `f"{item.get('id6') or '<unknown>'} ({', '.join(item_reasons)})"` to `preserved_item_entries`.
   - Define a helper closure `_attach_item_retention(inv: LaneInventory) -> LaneInventory` that returns `inv._replace(item_retention_reasons=tuple(preserved_item_codes), item_retention_detail=...)` whenever `preserved_item_codes` is non-empty.
   - In the per-item probe loop, keep the existing zero-attempt empty-submission exemption for items that neither recorded an attempt in `handle` nor preserve `handle` (via `_item_preserves_handle(item, handle)` with non-empty `item_reasons`). Apply `_attach_item_retention(...)` to every returned `LaneInventory` (both early-return refusals inside the loop and `resolved`).
   - Because `resolved.classified` is `False` whenever `item_retention_reasons` is non-empty or `unknown_untracked` is non-empty, `teardown_review_sweep_lane` refuses teardown without calling `remove(repo, handle)` and surfaces all active retention codes through `decision.reason_codes` and `decision.reason`.

### 4. Behavioral regression tests in `tests/test_companion_spec_review_reconcile_and_teardown.py` (proposed) (`E-04`)

Add an isolated pytest test module covering:

1. **Companion spec move + reconciliation + routing + clean sweep teardown**: provision a `public-target-private-companion` repository (keeping `/records/` in `.aw/.gitignore`), create a `to-review` spec, stage it into a review-sweep worktree lane, move it to `<lane>/.aw/records/specs/reviewed/` while updating `<lane>/.aw/records/meta/<id6>.jsonl` and writing a conforming gate review under `<lane>/.aw/records/reviews/*.review.md` (with the external companion repo untouched at `specs/to-review/`). Verify:
   - `runner_shared.reconcile_disposition` returns `("reviewed", None)` and does not mutate the companion repository;
   - before companion routing, `lane_containment.inventory_lane` and `lane_containment.teardown_review_sweep_lane` both refuse teardown (`classified=False`, `torn_down=False`, `RETENTION_UNKNOWN_UNTRACKED` in `reason_codes`) and leave the worktree on disk;
   - `runner_shared.route_companion_lane_records` routes the moved spec, gate review, and metadata log into `<companion>/records/` and removes the old `specs/to-review/` file;
   - after routing, `lane_containment.inventory_lane` classifies the lane as clean (`classified=True`) and `lane_containment.teardown_review_sweep_lane` tears down the worktree (`torn_down=True`).
2. **Companion spec reconciliation fail-closed negative cases**:
   - Staged spec left in `to-review` inside `<lane>/.aw/records/` returns `("fail-gate", None)` with `SPEC_REVIEW_REFUSAL_CODE`.
   - Staged spec deleted from `<lane>/.aw/records/specs/` without relocation fails closed (`("fail-gate", None)` with `spec status still None`) and does not read the untouched external companion spec.
   - Duplicate staged specs claiming the same `id6` under `<lane>/.aw/records/specs/` (without a valid single metadata target) fail closed (`("fail-gate", None)`, `spec status still None`) rather than picking arbitrarily or reading the external companion spec.
3. **Review-sweep teardown refusal versus parked-off cleanup**:
   - A participating review item marked `worktree-preserved` on `handle` itself with `preserved_retention_reasons = ["review-turn-failed"]` blocks `teardown_review_sweep_lane` (`torn_down=False`, `"review-turn-failed"` in `decision.reason_codes`) and keeps the worktree on disk even when the lane has zero dirty or unintegrated files.
   - `runner_shared.retire_review_sweep_lane` records `retired = False`, writes `preserved_worktree`, and emits `review-sweep-lane-preserved` with `"review-turn-failed"` in `reason_codes`.
   - A participating review item whose commits were parked off onto `aw/parked/<run_id>/<id6>` (`review_parked_off_sweep_lane` or `preserved_branch != handle.branch`, `preserved_lane_id = "parked-<id6>"`) with a clean reset sweep lane does NOT block `teardown_review_sweep_lane` (`torn_down=True`), while the same parked item WITH unintegrated edits remaining in `<lane>/.aw/records/` still refuses teardown with `RETENTION_UNKNOWN_UNTRACKED`.
4. **Companion baseline deletion, symlink, and corrupt-baseline detection under gitignored `/records/`**:
   - Deleting a staged companion file from `<lane>/.aw/records/` without writing any replacement file causes `inventory_lane` to report the missing baseline path in `unknown_untracked` (`classified=False`, `RETENTION_UNKNOWN_UNTRACKED`) and blocks `teardown_review_sweep_lane`.
   - Replacing `<lane>/.aw/records` with a symlink in an external-records lane (even without a baseline manifest) or corrupting `.aw/state/companion-staged-baseline.json` fails closed (`classified=False`, `RETENTION_UNKNOWN_UNTRACKED`).

## Deferred / out of scope (with reason)

None.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, and `tests/test_companion_spec_review_reconcile_and_teardown.py` are modified or created.
- Under-scope: none. Both defects in backlog item `31buw-sig98`, their interaction with gitignored `/records/` in `public-target-private-companion` repositories, fail-closed deletion handling, and end-to-end companion integration plus clean post-routing teardown are covered.

## Required tests / validation

1. Run the new targeted regression module and closely related existing suites:
   - `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_companion_review_attestation_kind.py tests/test_lane_submission_retention_narrowing.py tests/test_review_failure_reason.py tests/test_review_sweep_lane_refusal_isolation.py tests/test_superseded_lane_teardown.py tests/test_companion_runner_integration.py`
2. Run the repository core test gate bare:
   - `python3 -m pytest`
3. Verify no regressions in companion isolation tests (`tests/test_home_isolation.py`, `tests/test_companion_ipd_lifecycle.py`) if affected, and paste actual runner output for every test command executed.

## Spec / documentation sync

N/A: this change fixes two implementation defects against existing companion-staging and spec `50wuq-buw14` R5.5/R5.6 lane-retention contracts without altering any public CLI flag, record schema, or external specification.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_companion_review_attestation_kind.py` passes, demonstrating through `runner_shared.reconcile_disposition` and `runner_shared.route_companion_lane_records` (updated/created by E-01 and E-04) that a companion-staged spec moved to `<lane>/.aw/records/specs/reviewed/` with lane-local `meta/<id6>.jsonl` and gate `.review.md` returns `("reviewed", None)` and routes cleanly into `<companion>/records/`, while a deleted staged spec or duplicate-`id6` staged specs fail closed without falling back to the companion file.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_companion_review_attestation_kind.py`: `13 passed in 2.40s` (exit 0; 0 unlisted slow tests). Verified relocated 6-char (`spc701`) and 10-char (`37sap-rev29`) companion specs reconcile as `("reviewed", None)` without mutating `<companion>/records/`, route cleanly into `<companion>/records/`, fall back to non-symlink filesystem scan when meta is absent, and fail closed (`fail-gate`, `spec status still None`) on deleted staged spec and duplicate-`id6` staged specs.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_companion_runner_integration.py tests/test_home_isolation.py` passes, demonstrating through `lane_containment.inventory_lane` (updated in E-02 and exercised by E-04) that unintegrated modifications, additions, symlinks (including a symlinked `.aw/records` directory), corrupt baseline files, and baseline deletions under gitignored `<lane>/.aw/records/` classify as `unknown_untracked` (`classified=False`, `RETENTION_UNKNOWN_UNTRACKED`), while post-routing baseline-matching files classify as `discardable` (`classified=True`).
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_companion_runner_integration.py tests/test_home_isolation.py`: `55 passed in 16.22s` (exit 0; 0 unlisted slow tests). Verified unintegrated edits, additions, deleted baseline entries, symlinked `.aw/records`, and corrupt/traversal baseline manifests under gitignored `/records/` classify as `unknown_untracked` (`classified=False`, `RETENTION_UNKNOWN_UNTRACKED`), while post-routing baseline-matching files classify as `discardable` (`classified=True`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_lane_submission_retention_narrowing.py tests/test_review_failure_reason.py tests/test_review_sweep_lane_refusal_isolation.py tests/test_superseded_lane_teardown.py` passes, demonstrating through `lane_containment.teardown_review_sweep_lane` and `runner_shared.retire_review_sweep_lane` (updated in E-03 and exercised by E-04) that a review-sweep worktree is preserved with `review-turn-failed` in `reason_codes` and `review-sweep-lane-preserved` emitted when a participating item preserved the sweep lane itself, while clean integrated sweeps, cleanly parked-off reviews (`aw/parked/...`), and superseded per-item lanes tear down normally.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_companion_spec_review_reconcile_and_teardown.py tests/test_lane_submission_retention_narrowing.py tests/test_review_failure_reason.py tests/test_review_sweep_lane_refusal_isolation.py tests/test_superseded_lane_teardown.py`: `61 passed in 17.97s` (exit 0; 0 unlisted slow tests). Verified participating item preservation (`review-turn-failed`) refuses sweep teardown and emits `review-sweep-lane-preserved`, while clean integrated sweeps, cleanly parked-off reviews (`aw/parked/...`), and superseded per-item lanes tear down cleanly.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Bare repository core test suite `python3 -m pytest` completes with zero failures (pasting the actual runner summary line) and `git diff --stat` confirms changes stay within the declared `Scope-Paths`.
  - Observed evidence: Ran bare `python3 -m pytest`: `3891 passed, 1 skipped, 7 warnings in 25.46s` (exit 0; 0 unlisted slow tests; core wall-time budget satisfied). `git diff --stat` and `git status --short` confirm all product/test edits are strictly within declared `Scope-Paths` (`agent_workflows/lane_containment.py`, `agent_workflows/runner_shared.py`, `tests/test_companion_spec_review_reconcile_and_teardown.py`, plus this plan file).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (binding on any executor running this plan):

1. **Open questions**: All open questions are resolved (`No open questions.`). Do not execute this plan if any blocking open question is later added without resolution.
2. **Scope fence**: Declared `Scope-Paths` are `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, and `tests/test_companion_spec_review_reconcile_and_teardown.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` for out-of-scope edits, `--scope-ack` for declared-but-unmodified paths). Stop only for a genuinely unsafe condition such as an unresolvable concurrent edit conflict or missing prerequisites.
3. **Verification honesty**: Run the required validation commands and paste the actual runner output in `Observed evidence` and the execution report; never claim un-run tests passed.
4. **Path-scoped commits**: Commit only this plan's changed files via `aw commit 37gat-hec73 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push, tag, or publish without explicit human instruction.
5. **Lifecycle transition**: Every execution MUST complete through `aw ipd finalize` (never a hand-rolled `git mv` to `executed/`). Ownership depends on how the run is invoked: interactively or when `--self-finalize` is active, after completing all `E-*` and `V-*` items with passing evidence, the executor runs `aw ipd finalize 37gat-hec73 --actor <agent/model> --message "<summary>" --apply` to verify scope reconciliation, transition the plan to `executed/`, and make the lifecycle commit; under an isolated runner with driver-owned finalize (`--no-self-finalize`), the executor updates all `E-*` and `V-*` items with observed evidence, commits the plan's code and plan edits via `aw commit 37gat-hec73 -- <paths>`, and leaves `aw ipd finalize` to the driver.
