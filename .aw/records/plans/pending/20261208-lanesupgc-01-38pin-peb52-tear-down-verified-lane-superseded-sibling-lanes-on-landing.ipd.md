---
id: 38pin-peb52
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/38pin-peb52.jsonl; use `aw show 38pin-peb52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Tear down verified LANE_SUPERSEDED sibling lanes on landing and allow aw lanes prune to remove them

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement backlog item `54qih-gus74` across `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, and `agent_workflows/lanes_cli.py`. First, add a verified-superseded teardown path in `lane_containment` for clean lanes classified as `LANE_SUPERSEDED` whose implementation plan document (IPD) is `executed` on the target branch. Second, make `runner_shared` automatically attempt verified-superseded teardown for prior attempt lanes (`1..N-1`) when attempt `N` lands and moves a plan to `executed`, recording a preservation event without failing the landed item if any prior lane fails the inventory gate. Third, update `aw lanes list` and `aw lanes prune --apply` in `lanes_cli` to report and remove verified `LANE_SUPERSEDED` lanes cleanly while preserving stranded, live-owned, dirty, or uncollected-submission lanes.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Executed-on-target predicate, self-owner classification option, and post-landing sibling teardown in `runner_shared`

- [x] E-01 Add verified executed-on-target detection, `ignore_self_owner` support in `classify_lane_integration`, and post-landing superseded sibling teardown to `agent_workflows/runner_shared.py`.
  1. Add a shared helper `_lane_plan_id6(lane: Mapping[str, Any]) -> str` that reads `str(lane.get("id6") or "").strip()` and, only when that value is empty, strips a trailing `[:_]attempt\d+$` suffix from `str(lane.get("lane_id") or "").strip()`. Use `_lane_plan_id6` in `lane_plan_is_terminal` so attempt-scoped lanes such as `aw/lane/<id6>_attempt2` resolve to `<id6>` even when `"id6"` is absent from the lane dictionary.
  2. Add `lane_plan_is_executed_on_target(repo: Path, lane: Mapping[str, Any], *, target: str = LANE_INTEGRATION_TARGET_FALLBACK) -> Optional[bool]` directly after `lane_plan_is_terminal`:
     - Resolve `id6 = _lane_plan_id6(lane)`. Return `None` when empty.
     - Resolve `plan_path = resolve_plan_path(repo, str(lane.get("configured_file") or ""), id6)`. Catch `Exception` and return `None` (backlog items and unresolvable selectors never return `True`).
     - Read `bucket = plan_bucket(plan_path)`. Return `None` when `bucket is None`, and return `False` when `bucket != "executed"` (`pending`, `superseded`, `not-executed`, and `reusable` all return `False`).
     - Resolve `common_dir = agent_workflows/ipd_lifecycle.py::checkout_git_common_dir(repo)` and resolve `f"{target}^{{commit}}"` against `f"--git-dir={common_dir}"` using `_run_git`. Return `None` when either lookup fails.
     - When `plan_path.resolve()` lies inside `repo.resolve()`, compute its POSIX path relative to `repo.resolve()` and verify it exists in the target commit via `_run_git(repo, [f"--git-dir={common_dir}", "cat-file", "-e", f"{resolved_target}:{rel_path}"])`. Return `True` on exit code `0`, else `False`.
     - When `plan_path.resolve()` lies outside `repo.resolve()` and `_is_companion_records_context(_resolve_companion_context(repo))` is `True`, resolve the companion repository working root via `agent_workflows/ipd_lifecycle.py::checkout_control_root(plan_path.parent)` and its Git common directory via `agent_workflows/ipd_lifecycle.py::checkout_git_common_dir(plan_path.parent)`. If either is `None` or `plan_path.resolve()` does not lie inside `comp_root.resolve()` (for example an unversioned `home` records backend), fail closed and return `None`; otherwise compute `rel_in_companion = plan_path.resolve().relative_to(comp_root.resolve()).as_posix()` and verify `HEAD:<rel_in_companion>` via `git --git-dir={comp_common_dir} cat-file -e` (returning `True` on exit code `0`, else `False`). Otherwise return `None`.
  3. Add keyword-only `ignore_self_owner: bool = False` to `classify_lane_integration`:
     - When `ignore_self_owner` is `False` (default), preserve the existing rule: `live = bool(described.get("owned_by_other_live_process")) or owner_live is True`.
     - When `ignore_self_owner` is `True`, set `live = bool(described.get("owned_by_other_live_process"))` so the current driver process does not classify its own prior attempt lane as `LANE_LIVE` while any foreign live process, other-host owner, or unreadable owner record still classifies as `LANE_LIVE`.
  4. Add `teardown_superseded_sibling_lanes(repo: Path, run_dir: Path, item: dict[str, Any], *, active_handle: Any = None, target: str = LANE_INTEGRATION_TARGET_FALLBACK) -> list[dict[str, Any]]`:
     - Read `attempts = item.get("attempts") or []`. Return `[]` when `len(attempts) <= 1`.
     - Collect unique prior lanes from `attempts[:-1]` (attempts `1..N-1`) keyed by `(branch, normalized_worktree)` in attempt order, tracking all positive 1-based attempt numbers recorded against each prior lane (checking `att.get("number")` then `att.get("attempt")` as a positive `int` while rejecting `bool`, catching `(TypeError, ValueError)` and falling back to the 1-based attempt index `idx`). Skip entries lacking `worktree_branch` and skip any lane whose branch or resolved worktree path matches `active_handle`.
     - For each unique prior lane, derive `sib_lane_id` from `att.get("worktree_lane_id")` or `agent_workflows/worktree_lease.py::lane_id_from_branch(branch)` (skipping if empty), inspect it with `agent_workflows/worktree_lease.py::inspect_lane(repo, sib_lane_id)`, and skip lanes already in `agent_workflows/worktree_lease.py::LANE_ABSENT` so already-removed lanes never trigger false preservation events. Construct `agent_workflows/worktree_lease.py::WorktreeHandle` preferring `st.worktree_path` when present (else `Path(att_wt)`).
     - Invoke `agent_workflows/lane_containment.py::teardown_lane_if_classified(repo=repo, handle=sib_handle, run_dir=run_dir, item=item, attempt=attempt_nos[-1], attempts=attempt_nos, allow_superseded=True, target=target, ignore_self_owner=True)` inside a `try/except Exception` guard so no sibling teardown failure can raise or fail the landed item.
     - When `decision.torn_down` is `True`, clear `item`'s `preserved_*` fields via `agent_workflows/lane_containment.py::clear_preserved_lane_state(item)` if those fields pointed at `sib_handle`, and append a `"superseded-lane-torn-down"` event to `run_dir / "events.jsonl"` containing `at`, `id6`, `attempts`, `lane_id`, `branch`, `worktree`, and `superseded_by_attempt`.
     - When `decision.torn_down` is `False` (or an unexpected exception occurred), record the preservation refusal to `run_dir / "events.jsonl"` with `agent_workflows/lane_containment.py::LANE_PRESERVED_EVENT` (`"worktree-preserved"`), including `reason`, `retention_reasons`, `"superseded_sibling": True`, `"attempts": list(attempt_nos)`, and `decision.inventory.as_dict()`. Use `agent_workflows/lane_containment.py::record_lane_preserved` when `item` does not already record a different surviving `preserved_worktree`; otherwise append the event directly so another surviving lane's `preserved_*` state is not overwritten.
  5. Call `teardown_superseded_sibling_lanes` after an IPD transitions to `executed` on the target branch:
     - In `agent_workflows/runner_shared.py::execute_item_core` (isolated execute landing arm, after `item["status"] = "executed"` and before `save_state(run_dir, state)`), passing the saved active `wt_handle` reference before it is cleared to `None` (and clearing stale `item["preserved_*"]` via `clear_preserved_lane_state(item)` when the active `wt_handle` itself was torn down and matched `item["preserved_*"]`).
     - In `agent_workflows/runner_shared.py::execute_item_core` (strictly inside the non-isolated `elif self_finalize and not work_dir and integration.earned:` `fin_rc == 0` success branch after setting `disposition = "executed"` and `item["status"] = "executed"`, NOT inside the shared `if disposition == "executed":` block that runs for both arms), passing `active_handle=None`.
     - In `agent_workflows/runner_shared.py::retry_deferred_integrations` (`_finish`, after active-handle teardown handling and before `save_state(run_dir, state)`), passing `active_handle=handle`.
  6. Leave all fingerprint-pinned functions in `tests/fixtures/runner_shared_premove_fingerprints.json` (`_lane_records_from_state`, `describe_lane`, `resolve_plan_path`, `plan_bucket`) unmodified.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` exposes `lane_plan_is_executed_on_target`, supports `ignore_self_owner` on `classify_lane_integration`, and automatically attempts verified-superseded teardown for prior attempts `1..N-1` on every post-landing `executed` transition without failing the landed item or double-processing the active lane.
  - Execution state: performed

### Task group 2: Verified-superseded teardown gate in `lane_containment`

- [x] E-02 Add the verified-superseded teardown path and multi-attempt lane matching to `agent_workflows/lane_containment.py`.
  1. Add a defaulted boolean field `superseded_verified: bool = False` at the end of `LaneInventory`, and include `"superseded_verified": self.superseded_verified` in `LaneInventory.as_dict()`.
  2. Add `item_lane_attempt_numbers(item: Mapping[str, Any] | None, handle: Any) -> tuple[int, ...]` immediately after `item_recorded_attempt_in_lane`, using the same `(lane_id, resolved worktree path, branch)` matching logic and returning every matching positive 1-based attempt number (checking `att.get("number")` then `att.get("attempt")` as a positive `int` while rejecting `bool`, catching `(TypeError, ValueError)` and falling back to 1-based `idx`).
  3. Add a fail-closed helper `_verify_superseded_lane(*, lane: Path, branch: str, repo: Path | None, item: dict[str, Any] | None, target: str | None, ignore_self_owner: bool) -> bool`:
     - Resolve `effective_repo = Path(repo) if repo is not None else agent_workflows/ipd_lifecycle.py::checkout_control_root(lane)`. Return `False` when `effective_repo is None`.
     - Derive `lane_id = agent_workflows/worktree_lease.py::lane_id_from_branch(branch)`. Return `False` when `lane_id is None`.
     - Check live ownership: call `safe, _reason = agent_workflows/worktree_lease.py::lane_is_safe_to_adopt(effective_repo, lane_id)` and return `False` when `not safe` (blocks foreign live process identifiers (PIDs), other-host owners, and unreadable owner stores). When `ignore_self_owner` is `False`, also inspect `agent_workflows/worktree_lease.py::inspect_lane(effective_repo, lane_id).owner_live` and return `False` when `owner_live is True`.
     - Build `lane_dict` with `branch`, `lane_id`, `worktree=str(lane)`, `id6=str((item or {}).get("id6") or "")`, and `configured_file=str((item or {}).get("configured_file") or "")`.
     - Resolve `effective_target = target or agent_workflows/runner_shared.py::LANE_INTEGRATION_TARGET_FALLBACK`.
     - Call `agent_workflows/runner_shared.py::classify_lane_integration(effective_repo, lane_dict, target=effective_target, ignore_self_owner=ignore_self_owner)` and require `classif.get("lane_state") == runner_shared.LANE_SUPERSEDED`.
     - Call `agent_workflows/runner_shared.py::lane_plan_is_executed_on_target(effective_repo, lane_dict, target=effective_target)` and require the result is `True`.
     - Catch any exception and return `False` (fail toward preservation).
  4. Extend `inventory_lane` with optional keyword-only parameters `repo: Path | None = None`, `attempts: Sequence[int] | None = None`, `allow_superseded: bool = False`, `target: str | None = None`, and `ignore_self_owner: bool = False`:
     - When `attempts` is non-empty, evaluate `submission_retention` for every attempt number in `attempts`, setting `uncollected = True` if any attempt reports uncollected submissions, unioning `collected_paths` across all checked attempts, and aggregating `submission_detail` from the failing attempt(s) (joining non-empty `f"attempt {n}: {res.detail}"` strings whenever `uncollected` is `True`, rather than letting a later passing attempt overwrite an earlier failure's detail). When `attempts` is `None` or empty, keep existing single-`attempt` behavior unchanged.
     - Compute `effective_target = target or runner_shared.LANE_INTEGRATION_TARGET_FALLBACK` and pass `target=effective_target` to `agent_workflows/runner_shared.py::lane_work_has_landed(lane, str(branch), target=effective_target)` so both landing and superseded checks evaluate the same target branch.
     - When `unlanded` is `True`, `allow_superseded` is `True`, and `branch` is truthy, call `_verify_superseded_lane(...)`. Only when it returns `True`, set `unlanded = False` and `superseded_verified = True`.
     - Keep all other spec `50wuq-buw14` R5.5 inventory gates (`readable`, `dirty_tracked`, `unknown_untracked`, `uncollected_submission`) enforced unconditionally so dirty tracked files, unknown untracked files, or uncollected submissions on a superseded lane still refuse teardown with their exact R5.6 reason codes.
  5. Extend `teardown_lane_if_classified` with optional keyword-only parameters `attempts: Sequence[int] | None = None`, `allow_superseded: bool = False`, `target: str | None = None`, and `ignore_self_owner: bool = False`, and forward `repo=repo`, `attempts=attempts`, `allow_superseded=allow_superseded`, `target=target`, and `ignore_self_owner=ignore_self_owner` to `inventory_lane`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/lane_containment.py::inventory_lane` and `teardown_lane_if_classified` keep default behavior (`allow_superseded=False`) fail-closed and identical to existing spec `50wuq-buw14` R5.7 rules, while `allow_superseded=True` authorizes teardown only for verified `LANE_SUPERSEDED` lanes whose plan is `executed` on the target branch, with no live owner, no dirty tracked or unknown untracked files, and no uncollected submissions across any checked attempt.
  - Execution state: performed

### Task group 3: `aw lanes list` and `aw lanes prune [--apply]` support in `lanes_cli`

- [x] E-03 Update `collect_lane_rows`, `_resolve_lane_verdict`, and `run_prune` in `agent_workflows/lanes_cli.py` to classify and prune verified `LANE_SUPERSEDED` lanes.
  1. Define module constants `VERDICT_REMOVABLE = "removable"` and `VERDICT_REMOVABLE_SUPERSEDED = "removable (superseded)"`, plus helper `_is_removable_verdict(verdict: str) -> bool` returning `verdict in (VERDICT_REMOVABLE, VERDICT_REMOVABLE_SUPERSEDED)`.
  2. In `collect_lane_rows`:
     - Populate `lane_dict` with `"id6"` (from `(resolved.item or {}).get("id6") or resolved.lane_record.get("id6")`) and `"configured_file"` (from `(resolved.item or {}).get("configured_file")`) whenever `resolved` is not `None`, so attempt-scoped branches such as `aw/lane/<id6>_attempt2` resolve to the owning plan.
     - Read `lane_state_val = classif.get("lane_state")` (replacing the mismatch where `classif.get("state")` read `worktree_lease`'s raw lane state instead of `classify_lane_integration`'s `lane_state`).
     - Compute `is_landed = bool(lane_state_val == runner_shared.LANE_LANDED or classif.get("landed") is True)`, `is_empty = bool(lane_state_val == runner_shared.LANE_EMPTY_OF_WORK)`, and `is_verified_superseded = bool(lane_state_val == runner_shared.LANE_SUPERSEDED and runner_shared.lane_plan_is_executed_on_target(repo, lane_dict) is True)`.
     - Preserve the existing precedence of safety guards (`owned_by_other_live`, unknown owner, `resolved is None`, and `lane_state.dirty`).
     - After confirming the lane has no live or unknown owner, resolves to a run record, and has a clean working tree (`not lane_state.dirty`), assign `verdict = VERDICT_REMOVABLE_SUPERSEDED` when `is_verified_superseded` is `True`. Otherwise assign `verdict = "keep: unmerged work"` when `not is_landed and not is_empty`, and `verdict = VERDICT_REMOVABLE` for landed or empty lanes.
  3. In `_resolve_lane_verdict`: map every verdict matching `_is_removable_verdict(verdict)` to `lifecycle_style.DONE` so `removable (superseded)` renders with the done marker and style in `render_lanes_table`.
  4. In `run_prune`:
     - Build `removable_rows = [r for r in rows if _is_removable_verdict(r.verdict)]` so dry-run previews, `removable_count`, and `--apply` removal include both `removable` and `removable (superseded)` lanes.
     - In `--apply` mode on the standard `teardown_lane_if_classified` branch, resolve `matched_attempts = lane_containment.item_lane_attempt_numbers(resolved.item, handle) if (resolved and resolved.item) else ()` and call `lane_containment.teardown_lane_if_classified(repo=repo, handle=handle, run_dir=resolved.run_dir if resolved else None, item=resolved.item if resolved else None, attempt=(matched_attempts[-1] if matched_attempts else None), attempts=(matched_attempts or None), allow_superseded=(r.verdict == VERDICT_REMOVABLE_SUPERSEDED))`.
  - Depends on: E-01, E-02
  - Expected outcome: `aw lanes list` and `aw lanes prune` display clean verified `LANE_SUPERSEDED` lanes as `removable (superseded)` (distinct from `removable` for `LANE_LANDED`), `aw lanes prune --apply` removes their worktrees and branches with exit code `0`, and genuinely stranded, non-executed, live-owned, dirty, or uncollected-submission lanes remain preserved.
  - Execution state: performed

### Task group 4: Behavioral tests and full repository validation

- [x] E-04 Create behavioral unit and integration tests in `tests/test_superseded_lane_teardown.py`.
  1. Write behavioral tests only (no production source inspection, per `GUIDING_PRINCIPLES.md` P16). Add tests for `agent_workflows/runner_shared.py::lane_plan_is_executed_on_target` and `agent_workflows/runner_shared.py::classify_lane_integration(..., ignore_self_owner=...)` on real Git repositories:
     - plan committed under `.aw/records/plans/executed/` (and monthly shard `executed/202612/`) returns `True` (including against a non-default `target` branch);
     - plan in `pending/`, `superseded/`, `not-executed/`, or moved to `executed/` in the working tree without being committed on the target branch returns `False`;
     - missing plan returns `None`;
     - `classify_lane_integration` returns `LANE_LIVE` for a self-owned lane when `ignore_self_owner=False`, returns `LANE_SUPERSEDED` when `ignore_self_owner=True`, and still returns `LANE_LIVE` for a foreign live PID (`os.getppid()`) even when `ignore_self_owner=True`.
  2. Add tests for `agent_workflows/lane_containment.py::inventory_lane` and `agent_workflows/lane_containment.py::teardown_lane_if_classified` verified-superseded behavior:
     - default `allow_superseded=False` refuses a `LANE_SUPERSEDED` lane with `RETENTION_UNLANDED_LANE_COMMITS`;
     - `allow_superseded=True` tears down a clean `LANE_SUPERSEDED` lane (including one holding only a gitignored file such as `__pycache__/x.pyc`, and honoring a non-default `target` branch) when the plan is `executed` on the target branch and removes both worktree and branch, setting `inventory.superseded_verified is True`;
     - `allow_superseded=True` preserves the lane when the plan is in `pending/`, `not-executed/`, or uncommitted in `executed/` (`unlanded-lane-commits`), when a foreign live PID owns the lane (`unlanded-lane-commits`), when the lane holds a dirty tracked file (`dirty-tracked-file`), when the lane holds an unknown untracked file (`unknown-untracked-file`), or when attempt `1` holds an uncollected submission even if attempt `2` has a complete collection receipt (`uncollected-submission`, and `inventory.submission_detail` / `inventory.reason` names attempt `1`'s failure rather than attempt `2`'s passing receipt).
  3. Add tests for `agent_workflows/runner_shared.py::teardown_superseded_sibling_lanes` and post-landing execution completion:
     - when attempt `3` lands and moves the plan to `executed` on `main`, attempts `1` (`aw/lane/<id6>`) and `2` (`aw/lane/<id6>_attempt2`) are torn down automatically while emitting `"superseded-lane-torn-down"` events and clearing stale `item["preserved_*"]` fields;
     - when attempt `1` holds a dirty tracked file or uncollected submission and attempt `2` is clean, attempt `2` is torn down, attempt `1` is preserved on disk with a `"worktree-preserved"` event carrying `"superseded_sibling": True` and the exact `retention_reasons`, and the landed item remains `"executed"` with no raised error;
     - when attempt `1` is owned by a foreign live PID (`os.getppid()`), attempt `1` is preserved with a `"worktree-preserved"` event while the landed item stays `"executed"`;
     - an already-absent prior attempt lane is skipped cleanly without emitting a `"worktree-preserved"` event, and a prior attempt sharing the active handle is not double-processed.
  4. Add end-to-end command-line interface (CLI) tests driving `agent_workflows/cli.py::main` for `aw lanes list`, `aw lanes prune`, and `aw lanes prune --apply`:
     - clean verified `LANE_SUPERSEDED` lanes (both `aw/lane/<id6>` and `aw/lane/<id6>_attempt2`) render as `removable (superseded)` (distinct from `removable` for a `LANE_LANDED` lane) in table, `--json`, and `--agent` outputs;
     - `aw lanes prune` (dry run) previews their removal without deleting worktrees or branches;
     - `aw lanes prune --apply` deletes their worktrees and branches and exits `0`;
     - genuinely stranded lanes (`pending/` plan -> `keep: unmerged work`), non-executed retired plans (`not-executed/` -> `keep: unmerged work`), live-owned superseded lanes (`keep: live owner`), dirty superseded lanes (`keep: uncommitted changes`), and superseded lanes holding uncollected submissions (refused with `uncollected-submission` and exit code `1`) remain preserved on disk with intact branches.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All behavioral tests in `tests/test_superseded_lane_teardown.py` assert on real Git worktrees, branches, run events, CLI output, and exit codes without source introspection, and pass with zero failures.
  - Execution state: performed

- [x] E-05 Run type checks, targeted tests, the bare pytest suite, and leak scanning, then commit path-scoped via `aw commit 38pin-peb52 -- <changed paths>`.
  - Depends on: E-04
  - Expected outcome: `python3 -m mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::classify_lane_integration` sets `record["lane_state"]` (values `LANDED`, `EMPTY`, `SUPERSEDED`, `STRANDED`, `LIVE`, `UNKNOWN`, `AWAITING_HUMAN`), whereas `record["state"]` comes from `worktree_lease.inspect_lane` (`EMPTY`, `HOLDS-WORK`, `STALE`, `FOREIGN`, `ABSENT`). `agent_workflows/lanes_cli.py::collect_lane_rows` currently inspects `classif.get("state")`, which misses `LANE_SUPERSEDED` because superseded lanes have `state == "HOLDS-WORK"` and `lane_state == "SUPERSEDED"`.
- `agent_workflows/runner_shared.py::lane_plan_is_terminal` returns `True` for all four segments in `run_selection_policy.TERMINAL_DIRECTORY_SEGMENTS` (`executed`, `superseded`, `not-executed`, `reusable`) and for `graduated/` or `done/` backlog items on disk. Verified-superseded destructive teardown requires a stricter check (`lane_plan_is_executed_on_target`) confirming the plan is specifically in the `executed` bucket and committed on the checkout-anchored target branch.
- `agent_workflows/worktree_lease.py::allocate_worktree` writes the current process's PID into `.aw/worktrees/.owners/<lane_id>.json`, and `clear_lane_owner` is called only on teardown. Consequently, during post-landing sibling teardown inside the same driver process, `inspect_lane(...).owner_live` is `True` for prior attempt lanes while `lane_owned_by_other_live_process` is `False` and `lane_is_safe_to_adopt` returns `(True, ...)`. Adding `ignore_self_owner: bool = False` on `classify_lane_integration` lets the driver reclaim its own superseded prior attempts while keeping foreign live PIDs and unknown owners strictly blocked.
- `agent_workflows/lane_containment.py::submission_retention` defaults to `attempt_key(item)` (`len(item["attempts"])`), which points to attempt `N` rather than attempt `k < N` when evaluating a superseded sibling lane. Passing the matching attempt number(s) from `item["attempts"]` via `item_lane_attempt_numbers` ensures attempt `k`'s own collection receipt is verified instead of attempt `N`'s receipt.
- `tests/fixtures/runner_shared_premove_fingerprints.json` pins `_lane_records_from_state`, `describe_lane`, `resolve_plan_path`, and `plan_bucket` in `agent_workflows/runner_shared.py`; this plan composes them without editing their bodies.
- `agent_workflows/runner_shared.py::execute_item_core` is shared across all runner hosts (`oc`, `agy`, `kiro`), so wiring `teardown_superseded_sibling_lanes` in `runner_shared.py` covers every host uniformly without per-host edits.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::execute_item_core` and `agent_workflows/runner_shared.py::retry_deferred_integrations` | Post-landing teardown calls `lane_containment.teardown_lane_if_classified` only on the active attempt's worktree handle and never inspects or tears down prior attempt lanes (`1..N-1`) recorded on `item["attempts"]`. |
| F-02 | `agent_workflows/lane_containment.py::inventory_lane` and `agent_workflows/lane_containment.py::teardown_lane_if_classified` | `inventory_lane` sets `unlanded_commits = True` whenever `runner_shared.lane_work_has_landed` is not `True`, so `teardown_lane_if_classified` refuses every `LANE_SUPERSEDED` lane with `unlanded-lane-commits` even when the plan is `executed` on the target branch. |
| F-03 | `agent_workflows/lanes_cli.py::collect_lane_rows`, `_resolve_lane_verdict`, and `run_prune` | `collect_lane_rows` omits `id6` and `configured_file` from the lane dictionary passed to `classify_lane_integration`, checks `classif.get("state")` instead of `classif.get("lane_state")`, and marks only `LANE_LANDED` and `LANE_EMPTY_OF_WORK` as `removable`, leaving clean `LANE_SUPERSEDED` lanes as `keep: unmerged work`. |
| F-04 | `agent_workflows/lane_containment.py::submission_retention` and `agent_workflows/lanes_cli.py::run_prune` | Calling `teardown_lane_if_classified` on a prior attempt lane without specifying that lane's attempt number causes `submission_retention` to read attempt `N`'s receipt instead of the prior attempt's receipt. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `_lane_plan_id6`, `lane_plan_is_executed_on_target`, `ignore_self_owner` on `classify_lane_integration`, and `teardown_superseded_sibling_lanes` in `agent_workflows/runner_shared.py`, wired into post-landing `executed` transitions in `execute_item_core` and `retry_deferred_integrations`.
2. `E-02`: Add `superseded_verified` on `LaneInventory`, `item_lane_attempt_numbers`, and the opt-in `allow_superseded` verified-superseded teardown path in `agent_workflows/lane_containment.py` (`inventory_lane` and `teardown_lane_if_classified`).
3. `E-03`: Update `agent_workflows/lanes_cli.py` (`collect_lane_rows`, `_resolve_lane_verdict`, and `run_prune`) to pass plan identity, inspect `classif.get("lane_state")`, classify clean verified `LANE_SUPERSEDED` lanes as `removable (superseded)`, and prune them through `teardown_lane_if_classified(..., allow_superseded=True)` with the lane's matching attempt number(s).
4. `E-04`: Add unit, driver-integration, and CLI tests in `tests/test_superseded_lane_teardown.py`.
5. `E-05`: Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 38pin-peb52`.

```mermaid
flowchart TD
    A["Inspect non-landed lane (allow_superseded=True)"] --> B{"No live or unknown owner (lane_is_safe_to_adopt)?"}
    B -->|No| KEEP_UNLANDED["Keep lane (unlanded-lane-commits)"]
    B -->|Yes| C{"classify_lane_integration returns LANE_SUPERSEDED?"}
    C -->|No| KEEP_UNLANDED
    C -->|Yes| D{"lane_plan_is_executed_on_target returns True?"}
    D -->|No| KEEP_UNLANDED
    D -->|Yes| E["Clear unlanded_commits and set superseded_verified=True"]
    E --> F{"Readable, clean tracked/untracked tree, and all lane attempt submissions collected?"}
    F -->|No| PRESERVE["Preserve lane and record exact R5.6 reason_codes"]
    F -->|Yes| TEARDOWN["Tear down worktree and delete branch"]
```

```mermaid
flowchart LR
    RS["runner_shared.py (lane_plan_is_executed_on_target, classify_lane_integration, teardown_superseded_sibling_lanes)"] --> LC["lane_containment.py (inventory_lane, teardown_lane_if_classified, item_lane_attempt_numbers)"]
    CLI["lanes_cli.py (collect_lane_rows, run_prune)"] --> RS
    CLI --> LC
    LC --> WL["worktree_lease.py (inspect_lane, lane_is_safe_to_adopt, teardown_worktree)"]
```

## Deferred / out of scope (with reason)

- Auto-pruning `LANE_SUPERSEDED` lanes whose plans reached `superseded/`, `not-executed/`, or `reusable/`, or whose backlog items reached `graduated/` or `done/` without an `executed` plan on the target branch: backlog item `54qih-gus74` explicitly scopes verified-superseded teardown to plans that are `executed` on the target branch.
  - Carrier-Declined: backlog `54qih-gus74` Required outcome 1 and Acceptance criterion 3 restrict verified-superseded teardown to plans `executed` on the target branch so non-executed retired plans keep manual review protection.
- Changing interrupt-time reclamation (`reclaim_lanes_on_interrupt`) to tear down superseded lanes: outside backlog `54qih-gus74`, which scopes driver cleanup to post-landing sibling teardown on `executed` transitions and manual/batch cleanup to `aw lanes prune --apply`.
  - Carrier-Declined: backlog `54qih-gus74` Required outcomes 1 through 3 define the exact driver landing and `aw lanes prune` entry points without modifying interrupt reclamation.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, `agent_workflows/lanes_cli.py`, and the new test file `tests/test_superseded_lane_teardown.py` are touched.
- Under-scope: none. Every runner host (`oc`, `agy`, `kiro`) shares `runner_shared.execute_item_core` and `runner_shared.retry_deferred_integrations`, both drivers and `aw lanes prune` share `lane_containment.teardown_lane_if_classified`, and `lanes_cli.py` owns both `aw lanes list` and `aw lanes prune`.

## Required tests / validation

- `python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_lanes_prune.py tests/test_lane_submission_retention_narrowing.py tests/test_lane_retention_amended_r55.py tests/test_lane_landing_anchor.py tests/test_attention_superseded_ux.py tests/test_runner_shared.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py agent_workflows/lanes_cli.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

N/A: backlog item `54qih-gus74` adds the opt-in verified-superseded teardown path (`allow_superseded=True`) in `agent_workflows/lane_containment.py` while keeping specification `50wuq-buw14` R5.5, R5.6, and R5.7 default fail-closed behavior (`allow_superseded=False`) intact, adds automatic post-landing sibling cleanup in `agent_workflows/runner_shared.py`, and adds `removable (superseded)` classification and pruning in `agent_workflows/lanes_cli.py` without introducing new CLI flags or requiring specification edits.

## Open questions

None. All design details (verified-superseded gate conditions, post-landing sibling teardown for attempts `1..N-1` with non-fatal preservation events, `removable (superseded)` classification in `aw lanes list` and `aw lanes prune`, and fail-closed preservation for non-executed, live-owned, dirty, and uncollected-submission lanes) are settled by backlog item `54qih-gus74` and verified repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_superseded_lane_teardown.py` and `tests/test_runner_shared.py` exercising `agent_workflows/runner_shared.py::lane_plan_is_executed_on_target`, `agent_workflows/runner_shared.py::classify_lane_integration(..., ignore_self_owner=...)`, and `agent_workflows/runner_shared.py::teardown_superseded_sibling_lanes` (`E-01`), proving: plans committed in `executed/` (including monthly shards and non-default target branches) return `True`, plans in `pending/`/`not-executed/`/`superseded/` or uncommitted on target return `False`, missing plans return `None`, self-owned vs foreign-live-owned classification honors `ignore_self_owner`, post-landing sibling teardown removes clean prior attempts `1..N-1` while skipping the active lane and absent lanes, and dirty/uncollected/live-owned prior attempts emit `"worktree-preserved"` events without failing the `"executed"` item.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_runner_shared.py
    ........................................................................ [ 45%]
    ........................................................................ [ 90%]
    ................                                                         [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    160 passed in 7.20s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_superseded_lane_teardown.py`, `tests/test_lane_submission_retention_narrowing.py`, and `tests/test_lane_retention_amended_r55.py` exercising `agent_workflows/lane_containment.py::inventory_lane`, `agent_workflows/lane_containment.py::teardown_lane_if_classified`, and `agent_workflows/lane_containment.py::item_lane_attempt_numbers` (`E-02`), proving: default `allow_superseded=False` preserves unlanded lanes with `unlanded-lane-commits`; `allow_superseded=True` tears down clean verified `LANE_SUPERSEDED` lanes (including gitignored-only lanes and non-default target branches) with `superseded_verified=True`; and `allow_superseded=True` still preserves lanes with non-executed plans, foreign live owners, dirty tracked files (`dirty-tracked-file`), unknown untracked files (`unknown-untracked-file`), or uncollected prior-attempt submissions (`uncollected-submission` with `submission_detail` naming the failing attempt).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_lane_submission_retention_narrowing.py tests/test_lane_retention_amended_r55.py
    ............................                                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    28 passed in 6.43s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_superseded_lane_teardown.py` and `tests/test_lanes_prune.py` exercising `agent_workflows/lanes_cli.py::collect_lane_rows`, `agent_workflows/lanes_cli.py::_resolve_lane_verdict`, and `agent_workflows/lanes_cli.py::run_prune` via `agent_workflows/cli.py::main` (`E-03`), proving: `aw lanes list` and `aw lanes prune` display clean verified `LANE_SUPERSEDED` lanes (including `_attemptN` branches) as `removable (superseded)` distinct from `removable`, `aw lanes prune --apply` deletes their worktrees and branches with exit code `0`, and stranded, non-executed, live-owned, dirty, and uncollected-submission lanes remain preserved.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_lanes_prune.py
    .....................                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    21 passed in 4.33s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_superseded_lane_teardown.py` output showing all behavioral tests pass with 0 failures (`E-04`), proving coverage of `lane_plan_is_executed_on_target` (including non-default target), `inventory_lane` verified-superseded gating (including multi-attempt `submission_detail` reporting and target forwarding), driver post-landing sibling teardown and preservation events, and `aw lanes list`/`aw lanes prune --apply` across superseded, stranded, live-owned, dirty, and uncollected-submission lanes.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_superseded_lane_teardown.py
    ...........                                                              [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 5.16s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py agent_workflows/lanes_cli.py` (0 issues), `python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_lanes_prune.py tests/test_lane_submission_retention_narrowing.py tests/test_lane_retention_amended_r55.py tests/test_lane_landing_anchor.py tests/test_attention_superseded_ux.py tests/test_runner_shared.py` (0 failures), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 38pin-peb52` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py agent_workflows/lanes_cli.py
    Success: no issues found in 3 source files

    $ python3 -m pytest tests/test_superseded_lane_teardown.py tests/test_lanes_prune.py tests/test_lane_submission_retention_narrowing.py tests/test_lane_retention_amended_r55.py tests/test_lane_landing_anchor.py tests/test_attention_superseded_ux.py tests/test_runner_shared.py
    ........................................................................ [ 36%]
    ........................................................................ [ 73%]
    ...................................................                      [100%]
    NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    195 passed in 11.44s

    $ aw suite
    NOTE: 9706 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 88.63s (0:01:28)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11633,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 38pin-peb52 -m "38pin-peb52: tear down verified LANE_SUPERSEDED sibling lanes and enable aw lanes prune" -- agent_workflows/runner_shared.py agent_workflows/lane_containment.py agent_workflows/lanes_cli.py tests/test_superseded_lane_teardown.py
    aw commit: committed 4 path(s): 14b9e15ba5ebb5b4ea8b9344a49e581cccdf2255

    $ git status --short
    (clean working tree after commit 14b9e15ba5ebb5b4ea8b9344a49e581cccdf2255)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/38pin-peb52.jsonl`): only the declared work files plus this plan file; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 38pin-peb52 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 38pin-peb52 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
