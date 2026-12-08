---
id: 30xof-wij70
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/30xof-wij70.jsonl; use `aw show 30xof-wij70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Preserve awaiting-human EMPTY lanes and allow fresh-lane resume when prior EMPTY lane was reclaimed

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix graduated backlog item `31bar-ror67` across `agent_workflows/runner_shared.py` and `agent_workflows/lanes_cli.py` so resuming an isolated `awaiting-human` item after its questions are answered succeeds even when attempt 1 produced zero commits and a clean working tree (`EMPTY` lane). First, prevent `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (in both `run-end` and `interrupt` modes) and `agent_workflows/lanes_cli.py::collect_lane_rows` (`aw lanes list` and `aw lanes prune`) from reclaiming or pruning the active lane of an `awaiting-human` item or a `queued` item carrying `resume_with_answers=True`, honoring specification `21bis-mex58` requirements `R3.4` and `R9.4`. Second, allow `agent_workflows/runner_shared.py::execute_item_core` to allocate a fresh isolated worktree with a fresh session during answer-resume only when three preconditions hold: the prior lane is `LANE_ABSENT` (neither worktree registered nor branch present in Git), `worktree_lease.lane_is_safe_to_adopt` passes, and `run_dir / "events.jsonl"` records positive evidence that the driver reclaimed that exact branch as empty (`LANE_EMPTY` or `LANE_STALE`) after its last allocation. Preserve strict `answer-resume-refused` and `fail-lane` refusal for every other missing, non-empty, branch-present, or unsafe lane.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preserve active lanes of awaiting-human and answer-resume items during reclamation

- [x] E-01 Add `lane_is_awaiting_human_resume` and preserve active awaiting-human and answer-resume lanes in `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`.
  1. Add a shared predicate `lane_is_awaiting_human_resume(item: Mapping[str, Any] | None, lane: Mapping[str, Any]) -> bool` in `agent_workflows/runner_shared.py`:
     - Return `False` when `item` is `None` or is not a `Mapping`.
     - Treat the item as waiting on human answer resume only when `str(item.get("status") or "").strip() == AWAITING_HUMAN_STATUS` or (`str(item.get("status") or "").strip() == "queued"` and `bool(item.get("resume_with_answers"))`). Return `False` otherwise.
     - Resolve the item's active parked lane through `resolve_prior_lane(dict(item))` to obtain `(prior_lane_id, _prior_base, prior_branch)`, normalize branch strings by stripping any leading `"refs/heads/"` prefix, and normalize `item.get("preserved_worktree")` and `lane.get("worktree")` through `_norm_lane_worktree_path`.
     - Return `True` only when `lane` matches the active parked lane by non-empty `lane_id == prior_lane_id`, non-empty normalized `branch == prior_branch`, or non-empty normalized `worktree == preserved_worktree`. Return `False` for `preflight_parked` items with no lane, for unrelated older displaced lanes, and for review sweep lanes.
  2. Update `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` in the `if mode != "run-end":` pre-classification loop:
     - Skip any candidate where `lane_is_awaiting_human_resume(item_c, candidate)` is `True` (alongside the existing `recovery_next` fix-it skip) so interactive interrupts never offer a parked `awaiting-human` lane in the discard batch menu.
  3. Update `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` in the main `for lane in lanes:` loop, right after `handle = worktree_lease.WorktreeHandle(...)` (after `owned_by_other_live_process` and `kept-for-fix-it`, and before `lane_is_recovered_and_reclaimable`, `lane["holds_work"]`, and `reclaim_lane_through_gate`):
     - When `lane_is_awaiting_human_resume(item_for_lane, lane)` is `True` (reusing `item_for_lane` and `handle` already computed in the loop):
       - Preserve existing retention metadata on `item_for_lane`: read `existing_codes = list(item_for_lane.get("preserved_retention_reasons") or [])`, append `lane_containment.RETENTION_AWAITING_HUMAN` if absent, and read `retention_reason = str(item_for_lane.get("preserved_reason") or "").strip() or f"IPD {item_for_lane.get('id6') or lane['id6']} awaiting human answer; lane preserved"`.
       - Do not call `reclaim_lane_through_gate`, `worktree_lease.teardown_worktree`, `worktree_lease.snapshot_lane_dirty_work`, or `lane_containment.clear_preserved_lane_state`, and do not overwrite existing `preserved_reason` or `preserved_retention_reasons` with `"holds-unmerged-work"`. If `item_for_lane` lacks `preserved_lane_id`, `preserved_worktree`, a non-empty `preserved_reason`, or `lane_containment.RETENTION_AWAITING_HUMAN` in `preserved_retention_reasons`, backfill durable preserved state via `lane_containment.record_preserved_lane_state(item=item_for_lane, handle=handle, reason=retention_reason, reason_codes=existing_codes)`.
       - Set `lane["action"] = "preserved"`, `lane["retention_reason"] = retention_reason`, and `lane["retention_reason_codes"] = list(existing_codes)`.
       - Append `"lane-preserved-at-run-end"` (when `mode == "run-end"`) or `"lane-preserved-on-interrupt"` (when `mode != "run-end"`) to `run_dir / "events.jsonl"` with keys `at`, `event`, `id6`, `branch`, `worktree`, `state`, `commits_ahead`, `dirty`, `reason`, `retention_reason`, and `retention_reasons`.
       - Continue to the next lane so the `EMPTY` or work-holding parked lane survives intact and `state["lanes_summary"]` counts it under `kept`.
  4. Leave `_lane_records_from_state` and `describe_lane` (recorded in the retained historical fixture `tests/fixtures/runner_shared_premove_fingerprints.json`) unmodified.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (and `reclaim_run_lanes` across `oc`, `agy`, and `kiro`) preserves the active lane of every `awaiting-human` or `resume_with_answers` item in both `run-end` and `interrupt` modes regardless of whether the lane is `EMPTY` or holds commits, keeps `preserved_*` state and `RETENTION_AWAITING_HUMAN` intact, and continues reclaiming ordinary `EMPTY` lanes of non-awaiting items.
  - Execution state: performed

### Task group 2: Allow clean fresh-lane fallback in `execute_item_core` only for provably reclaimed `EMPTY` prior lanes

- [x] E-02 Add `_prior_lane_was_reclaimed_empty` and update the isolated execute `is_answer_resume` branch in `agent_workflows/runner_shared.py::execute_item_core`.
  1. Add helper `_prior_lane_was_reclaimed_empty(run_dir: Path, id6: str, lane_branch: str) -> bool` in `agent_workflows/runner_shared.py`:
     - Return `False` when `id6` or `lane_branch` is empty, or when `run_dir / "events.jsonl"` does not exist or cannot be read (`OSError`).
     - Scan `run_dir / "events.jsonl"` in chronological line order, ignoring blank lines and ignoring non-object or malformed JSON lines (never treating corrupt data as positive evidence).
     - Maintain `reclaimed_empty = False`. For each event object where `str(ev.get("id6") or "") == id6` and `str(ev.get("branch") or "") == lane_branch`:
       - If `ev.get("event") == "worktree-allocated"`, reset `reclaimed_empty = False` so a later allocation on the same branch invalidates any earlier reclaim record.
       - If `ev.get("event") in ("lane-reclaimed-at-run-end", "lane-reclaimed-on-interrupt")`, set `reclaimed_empty = (ev.get("state") in (worktree_lease.LANE_EMPTY, worktree_lease.LANE_STALE)) and not bool(ev.get("merged_into_target"))`. (Both `LANE_EMPTY` and `LANE_STALE` denote zero commits ahead and a clean working tree in `worktree_lease.inspect_lane`, covering pre-fix runs where another item advanced `main` before reclaim; `LANE_HOLDS_WORK`, missing `state`, and `merged_into_target=True` remain strictly excluded.)
     - Return `reclaimed_empty`.
  2. Update the isolated execute `if is_answer_resume:` block in `agent_workflows/runner_shared.py::execute_item_core`:
     - Keep existing `resolve_prior_lane(item)` and `st = worktree_lease.inspect_lane(repo, lane_id)` inspection.
     - Derive `target_branch = lane_branch or st.branch or worktree_lease.lane_branch_name(lane_id)` when `lane_id` is non-empty.
     - Introduce `allow_fresh_lane = False`. When `lane_id` is non-empty and `st.state == worktree_lease.LANE_ABSENT` (meaning both `not st.worktree_registered` and `not st.branch_exists`), check:
       - `_prior_lane_was_reclaimed_empty(run_dir, str(item["id6"]), target_branch)` is `True`; and
       - `safe, safe_why = worktree_lease.lane_is_safe_to_adopt(repo, lane_id)` returns `safe is True`.
     - If `_prior_lane_was_reclaimed_empty` is `True` and `safe` is `False`, set `refusal_reason = f"prior lane {lane_id!r} is not safe to adopt: {safe_why}"` and refuse with `answer-resume-refused` and `fail-lane`.
     - If `st.branch_exists` is `True` while `not st.worktree_registered`, or if `_prior_lane_was_reclaimed_empty` is `False`, keep the existing refusal (`answer-resume-refused` and `fail-lane`) without allocating a fresh lane.
     - Branch cleanly on `(can_adopt, allow_fresh_lane)`:
       - When `not can_adopt and not allow_fresh_lane`: execute the existing refusal path (`record_refusal(..., code="answer-resume-refused")`, emit `answer-resume-refused`, set `fail-lane`, and return without allocating a lane).
       - When `allow_fresh_lane` is `True`: clear any residual preserved lane fields on `item` via `lane_containment.clear_preserved_lane_state(item)`. Set `attempt["answer_resume"] = "fresh: prior empty lane was reclaimed"`. Append `"answer-resume-fresh-lane"` to `run_dir / "events.jsonl"` with keys `at`, `event`, `id6`, `prior_lane_id` (`lane_id`), `prior_branch` (`target_branch`), and `reason` (`"prior lane was reclaimed as EMPTY; allocating fresh lane"`). Skip the in-place adoption block and leave `wt_handle = None` so control falls directly into the existing `if wt_handle is None:` allocation block (`allocate_isolation_worktree(repo, item["id6"])`). That block allocates a fresh isolated worktree, forces `session_id = None` and `use_continue = False` (preventing cross-tree session reuse per `87yak-hif96`), emits `worktree-allocated` and `receipt-lane-recorded`, and enters the existing `elif is_answer_resume or attempt.get("answer_resume", "").startswith("fresh"):` prompt path to prepend `build_answer_notice(consumed_answers)` to the full execution prompt.
       - Otherwise (`can_adopt` is `True`): execute the existing in-place lane adoption block unchanged.
  - Depends on: E-01
  - Expected outcome: Resuming an `awaiting-human` item whose prior `EMPTY` lane was previously reclaimed (for example by a pre-fix run-end or interrupt reclaim) cleanly allocates a fresh worktree and fresh session with the answers delivered in the prompt and emits `answer-resume-fresh-lane`, while any missing lane lacking a post-allocation `EMPTY` reclaim event, any lane whose branch still exists in Git, or any lane failing `lane_is_safe_to_adopt` still terminates with `answer-resume-refused` and `fail-lane`.
  - Execution state: performed

### Task group 3: Protect awaiting-human lanes in `aw lanes list` and `aw lanes prune`

- [x] E-03 Update `agent_workflows/lanes_cli.py` so `aw lanes list` and `aw lanes prune` keep active awaiting-human and answer-resume lanes.
  1. Define constant `VERDICT_KEEP_AWAITING_HUMAN = "keep: awaiting human"` in `agent_workflows/lanes_cli.py` alongside `VERDICT_REMOVABLE` and `VERDICT_REMOVABLE_SUPERSEDED`.
  2. In `agent_workflows/lanes_cli.py::collect_lane_rows`, in the verdict branch chain after `elif is_verified_superseded:` and before `elif not is_landed and not is_empty:`, add:
     - `elif runner_shared.lane_is_awaiting_human_resume(resolved.item, lane_dict): verdict = VERDICT_KEEP_AWAITING_HUMAN`.
     - Keeping `is_verified_superseded` ahead of this check ensures a stale husk whose plan has already reached `executed/` on the integration target remains `VERDICT_REMOVABLE_SUPERSEDED`, while an active `awaiting-human` or `resume_with_answers` lane (including an `EMPTY` one) is never marked `removable` and survives `aw lanes prune --apply`.
  3. In `agent_workflows/lanes_cli.py::_resolve_lane_verdict`, map `VERDICT_KEEP_AWAITING_HUMAN` to `lifecycle_style.WAITING_INPUT`.
  - Depends on: E-01
  - Expected outcome: `aw lanes list` labels an active `awaiting-human` or `resume_with_answers` lane (including an `EMPTY` lane) as `keep: awaiting human` with `WAITING_INPUT` styling, and `aw lanes prune --apply` does not remove it.
  - Execution state: performed

### Task group 4: Behavioral tests and full validation

- [x] E-04 Create behavioral unit and integration tests in `tests/test_empty_lane_answer_resume.py`.
  1. Write behavioral tests only (executing real Git repositories, real worktrees, and real driver code; no production source-inspection or code-pinning assertions).
  2. Add full-sequence end-to-end tests across both `oc` and `agy` host drivers verifying:
     - Run an isolated execute turn that parks in `awaiting-human` with zero commits (`EMPTY` lane) and a recorded `session_id`. Run `reclaim_run_lanes` (`mode="run-end"`) and verify the lane stays preserved: `action == "preserved"`, worktree and branch still exist in Git, `preserved_lane_id` and `RETENTION_AWAITING_HUMAN` remain intact, `"lane-preserved-at-run-end"` is emitted with `"awaiting-human"` in `retention_reasons`, and no `"lane-reclaimed-at-run-end"` event is emitted for that lane. Record human answers via `question_inbox.write_answer`, drain them via `consume_answers`, and resume the run. Verify attempt 2 dispatches on the preserved lane with the prior session resumed, emits no `answer-resume-refused` or `fail-lane`, and completes cleanly.
     - Repeat the full sequence when attempt 1 records no `session_id` (fresh-turn answer-resume on the preserved `EMPTY` lane with the answer notice prepended to the full prompt).
  3. Add reclamation guard tests for `reclaim_lanes_on_interrupt` verifying:
     - `mode="interrupt"` preserves an `EMPTY` `awaiting-human` lane (emits `"lane-preserved-on-interrupt"` with `"awaiting-human"`, does not tear down or snapshot).
     - `mode="run-end"` preserves an `EMPTY` lane when `item["status"] == "queued"` and `item["resume_with_answers"] is True`.
     - `mode="run-end"` preserves a non-empty `awaiting-human` lane (holding commits) without overwriting `preserved_reason` or `preserved_retention_reasons` (`["awaiting-human"]`) with `"holds-unmerged-work"`.
     - `mode="run-end"` still reclaims a clean `EMPTY` lane belonging to a normal non-awaiting item with a complete collection receipt.
     - An older displaced lane of an `awaiting-human` item whose active parked lane is a different attempt-scoped lane is not protected by `lane_is_awaiting_human_resume`.
  4. Add defense-in-depth tests for `execute_item_core` answer-resume when a prior `EMPTY` lane was previously reclaimed:
     - Simulate a pre-fix run where attempt 1 parked `awaiting-human` with zero commits, the worktree and branch were deleted (`LANE_ABSENT`), `clear_preserved_lane_state` cleared `preserved_*`, and `events.jsonl` recorded `lane-reclaimed-at-run-end` with `state="EMPTY"`. Cover additional cases where `events.jsonl` recorded `lane-reclaimed-on-interrupt` with `state="EMPTY"` or `lane-reclaimed-at-run-end` with `state="STALE"` (`commits_ahead == 0`, clean tree cut from an older ancestor base).
     - Verify resuming allocates a fresh isolated worktree, drops any prior `session_id` (`use_continue=False`), sets `attempt["answer_resume"] == "fresh: prior empty lane was reclaimed"`, emits `answer-resume-fresh-lane`, delivers the answer notice in the full prompt, and completes without `answer-resume-refused` or `fail-lane`.
  5. Add fail-closed refusal tests for `execute_item_core` answer-resume verifying `fail-lane` and `answer-resume-refused` (with no fresh worktree allocated) in every disallowed case:
     - Prior lane was deleted externally (`git worktree remove --force` and `git branch -D`) with zero commits and no recorded `EMPTY` reclaim event.
     - Prior lane had a `lane-reclaimed-at-run-end` (`state="EMPTY"`) event on attempt 1, followed by a later `worktree-allocated` event on the same branch for attempt 2, and then attempt 2's lane was externally deleted.
     - Prior lane worktree is missing and an `EMPTY` reclaim event exists, but the Git branch still exists (`st.branch_exists is True`).
     - Prior lane is `LANE_ABSENT` with an `EMPTY` reclaim event, but `lane_is_safe_to_adopt` returns `False` (foreign live owner or unreadable owner store).
  6. Add `lanes_cli` coherence tests verifying:
     - `collect_lane_rows` reports verdict `"keep: awaiting human"` for an `EMPTY` lane owned by an `awaiting-human` item and for an `EMPTY` lane owned by a `queued` item with `resume_with_answers=True`, and `lanes_cli.run_prune(argparse.Namespace(dir=str(repo), apply=True, agent=False, json=False, no_color=True, include_unrecorded=False))` leaves both lanes intact on disk and in Git.
     - An `EMPTY` lane whose plan has reached `executed/` on `main` still receives `VERDICT_REMOVABLE_SUPERSEDED`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All behavioral unit and integration tests in `tests/test_empty_lane_answer_resume.py` pass with zero failures and zero unlisted slow tests.
  - Execution state: performed

- [x] E-05 Run type checks, targeted tests, bare full pytest suite, and local leak scan, then commit path-scoped via `aw commit 30xof-wij70 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lanes_cli.py`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- All three host drivers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`) delegate queue execution, item execution, and lane reclamation to `agent_workflows/runner_shared.py::run_queue_core`, `execute_item_core`, `reclaim_run_lanes`, and `reclaim_lanes_on_interrupt`. Fixing `runner_shared.py` covers every host identically.
- `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` already preserves in-flight retry lanes (`kept-for-fix-it`, skipping both the `mode != "run-end"` interactive candidate list and the teardown branches). `agent_workflows/lane_containment.py` already defines `RETENTION_AWAITING_HUMAN = "awaiting-human"`, which `execute_item_core` writes via `agent_workflows/lane_containment.py::record_lane_preserved` when an execute turn parks with gating questions.
- `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` emits `lane-reclaimed-at-run-end` and `lane-reclaimed-on-interrupt` events containing `at`, `event`, `id6`, `branch`, `state`, and `reason` (without a `lane_id` field). Matching reclaimed-empty evidence in `run_dir / "events.jsonl"` must therefore match `id6` and `branch`, and must check `state in (worktree_lease.LANE_EMPTY, worktree_lease.LANE_STALE)` and `not merged_into_target` after the latest `worktree-allocated` event for `(id6, branch)`.
- `agent_workflows/runner_shared.py::execute_item_core` already handles fresh-lane answer-resume prompts in the `elif is_answer_resume or attempt.get("answer_resume", "").startswith("fresh"):` branch after `if wt_handle is None:`, prepending `build_answer_notice(consumed_answers)` to `build_prompt(...)` and materializing lane inputs. The `if wt_handle is None:` allocation block also enforces `session_id = None` and `use_continue = False` (preventing cross-tree session reuse per `87yak-hif96`).
- `agent_workflows/runner_shared.py::_lane_records_from_state` and `describe_lane` are recorded in the retained historical fixture `tests/fixtures/runner_shared_premove_fingerprints.json` (its former reading harness was removed in `19313eed`) and do not need modification for this change.
- Review items that park `awaiting-human` store their work on a branch `aw/parked/<run-id>/<id6>` and merge it into the review sweep lane on resume; they do not allocate a per-item worktree lane and are unaffected by this defect. `preflight_parked` items never allocate a lane before parking and clear `resume_with_answers` when answers are consumed.
- `tests/test_question_resume.py::test_preserved_lane_missing_or_unsafe_refusal` exercises a parked execute item with a commit whose worktree is removed externally via `git worktree remove --force` (with no `EMPTY` reclaim event) and asserts `fail-lane` and `answer-resume-refused`; this strict refusal contract must remain intact.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` | In `run-end` mode (and `interrupt` mode), an `awaiting-human` item with zero commits has `holds_work=False` and `reclaimable=True` (`state == "EMPTY"`). Because `reclaim_lanes_on_interrupt` has no guard for `awaiting-human` or `resume_with_answers` items, it passes the lane to `reclaim_lane_through_gate`, deletes the worktree and branch (the attempt's collection receipt is complete), calls `lane_containment.clear_preserved_lane_state`, and emits `lane-reclaimed-at-run-end`. |
| F-02 | `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt` (`if lane["holds_work"]:` branch in `mode == "run-end"`) | Even when an `awaiting-human` lane holds commits, `reclaim_lanes_on_interrupt(mode="run-end")` overwrites `item["preserved_reason"]` and `item["preserved_retention_reasons"]` with `"holds-unmerged-work"`, erasing the recorded `RETENTION_AWAITING_HUMAN` reason. Guarding `lane_is_awaiting_human_resume` before `lane["holds_work"]` fixes both the empty-lane deletion and the retention-reason overwrite. |
| F-03 | `agent_workflows/runner_shared.py::execute_item_core` (isolated execute `if is_answer_resume:` branch) | After `clear_preserved_lane_state` clears `preserved_*`, `resolve_prior_lane` falls back to attempt 1's `worktree_lane_id`, `worktree_lease.inspect_lane` reports `worktree_registered=False` (`LANE_ABSENT`), and `execute_item_core` unconditionally refuses with `answer-resume-refused` and `fail-lane`, even when `events.jsonl` proves the driver reclaimed that exact branch as `EMPTY`. |
| F-04 | `agent_workflows/lanes_cli.py::collect_lane_rows` | `reclaim_run_lanes` prints `lanes: <N> removed, <M> kept (aw lanes list)`, directing the operator to `aw lanes list` and `aw lanes prune`. Without a `keep: awaiting human` verdict in `collect_lane_rows`, an `EMPTY` lane preserved for an `awaiting-human` item is classified as `removable` and deleted by `aw lanes prune --apply`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `lane_is_awaiting_human_resume` to `agent_workflows/runner_shared.py` and guard `reclaim_lanes_on_interrupt` (interrupt pre-classification and main loop in both `run-end` and `interrupt` modes) so active lanes of `awaiting-human` and `resume_with_answers` items are preserved with `RETENTION_AWAITING_HUMAN` intact, never torn down, snapshotted, or cleared.
2. `E-02`: Add `_prior_lane_was_reclaimed_empty` to `agent_workflows/runner_shared.py` and update `execute_item_core`'s isolated execute `is_answer_resume` branch to allocate a fresh worktree with a fresh session (`session_id = None`, `use_continue = False`) and emit `answer-resume-fresh-lane` only when `st.state == worktree_lease.LANE_ABSENT`, `lane_is_safe_to_adopt` succeeds, and `events.jsonl` proves the driver reclaimed that branch as `EMPTY` after its last allocation; keep strict `answer-resume-refused` and `fail-lane` refusal for all other missing or unsafe lanes.
3. `E-03`: Add `VERDICT_KEEP_AWAITING_HUMAN = "keep: awaiting human"` in `agent_workflows/lanes_cli.py::collect_lane_rows` (using `runner_shared.lane_is_awaiting_human_resume`, ordered after `is_verified_superseded`) and map it to `lifecycle_style.WAITING_INPUT` in `_resolve_lane_verdict`.
4. `E-04`: Add behavioral tests in `tests/test_empty_lane_answer_resume.py` covering end-to-end `EMPTY` lane park -> run-end cleanup -> answer -> resume across `oc` and `agy`, interrupt and `resume_with_answers` preservation, non-empty `awaiting-human` retention-reason preservation, pre-fix reclaimed-`EMPTY` fresh-lane fallback, fail-closed refusal on externally deleted / stale-reclaim / branch-present / unsafe lanes, and `aw lanes list` / `aw lanes prune` preservation.
5. `E-05`: Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 30xof-wij70`.

```mermaid
flowchart TD
    A["Attempt 1 parks awaiting-human with 0 commits (EMPTY lane)"] --> B["reclaim_lanes_on_interrupt (run-end or interrupt) or lanes_cli.collect_lane_rows"]
    B --> C{"lane_is_awaiting_human_resume matches active lane?"}
    C -->|Yes| D["Preserve lane intact (keep RETENTION_AWAITING_HUMAN; emit lane-preserved-at-run-end or lane-preserved-on-interrupt; lanes_cli verdict keep: awaiting human)"]
    C -->|No| E["Normal reclaim or prune decision (reclaim_lane_through_gate)"]
    D --> F["Human answers questions; consume_answers sets resume_with_answers=True"]
    E -.->|"Pre-fix run reclaimed EMPTY lane (state=EMPTY)"| F
    F --> G["execute_item_core enters isolated execute is_answer_resume branch"]
    G --> H{"inspect_lane: worktree registered, directory exists, and lane_is_safe_to_adopt passes?"}
    H -->|Yes| I["Adopt prior lane in place (resume prior session if valid, else fresh turn on same lane)"]
    H -->|No| J{"st.state == LANE_ABSENT AND _prior_lane_was_reclaimed_empty AND lane_is_safe_to_adopt?"}
    J -->|Yes| K["Clear preserved_*; emit answer-resume-fresh-lane; allocate fresh worktree with fresh session and full prompt + answer notice"]
    J -->|No| L["Refuse with fail-lane and answer-resume-refused (no fresh lane allocated)"]
```

## Deferred / out of scope (with reason)

- Cross-tree session migration when a prior `EMPTY` lane was previously reclaimed: excluded because `lanesess` (`87yak-hif96`) prohibits carrying a host session bound to one worktree directory into a newly allocated worktree directory, and fresh-turn answer-resume with `build_answer_notice` prepended already satisfies specification `21bis-mex58` `R9.4` fallback semantics.
  - Carrier-Declined: `lanesess` (`87yak-hif96`) intentionally forbids cross-tree session reuse to prevent silent execution failures, so a fresh lane always starts a fresh session.
- Re-architecting `agent_workflows/attention.py` lane drift rules (`LANE_AWAITING_HUMAN_RULE`): `attention.py` reports stranded/parked lanes that hold work and does not tear down `EMPTY` lanes; no change to `attention.py` is needed for backlog `31bar-ror67`.
  - Carrier-Declined: `attention.py` is read-only and does not reclaim lanes or gate `execute_item_core` answer-resume.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py`, `agent_workflows/lanes_cli.py`, and the new behavioral test file `tests/test_empty_lane_answer_resume.py` are declared in `scope_paths`.
- Under-scope: none. All runner hosts (`oc`, `agy`, `kiro`) share `agent_workflows/runner_shared.py::reclaim_lanes_on_interrupt`, `reclaim_run_lanes`, and `execute_item_core`, and `agent_workflows/lanes_cli.py` closes the matching `aw lanes prune` path that the run-end `lanes_summary` points operators to.

## Required tests / validation

- `python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_question_resume.py tests/test_question_parking.py tests/test_lane_reclaim_decision_order.py tests/test_lanes_prune.py tests/test_production_fix_it.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lanes_cli.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

No specification or documentation update is required: this plan restores conformance to existing specification `21bis-mex58` (`R3.4` lane preservation for parked items, `R4b.4` no work discard, `R9.4` same-session resume and preserved-lane fallback) and adds no new command-line interface (CLI) flags or external contract changes.

## Open questions

None. All design details (preserving `awaiting-human` and `resume_with_answers` lanes during run-end, interrupt, and `aw lanes prune`, plus allowing fresh-lane fallback in `execute_item_core` strictly when `LANE_ABSENT`, `lane_is_safe_to_adopt` passes, and `events.jsonl` proves the branch was reclaimed as `EMPTY` after its last allocation) are settled by backlog item `31bar-ror67`, specification `21bis-mex58`, and verified repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_empty_lane_answer_resume.py`, `tests/test_lane_reclaim_decision_order.py`, and `tests/test_production_fix_it.py` exercising `agent_workflows/runner_shared.py::lane_is_awaiting_human_resume`, `reclaim_lanes_on_interrupt`, and `reclaim_run_lanes` (`E-01`), proving: `EMPTY` lanes of `awaiting-human` items and `queued` items with `resume_with_answers=True` survive both `run-end` and `interrupt` reclamation with worktree, branch, `preserved_*`, and `RETENTION_AWAITING_HUMAN` intact; `lane-preserved-at-run-end` or `lane-preserved-on-interrupt` is emitted with `"awaiting-human"` in `retention_reasons` and no `lane-reclaimed-*` event is emitted for that lane; non-empty `awaiting-human` lanes keep `RETENTION_AWAITING_HUMAN` instead of being overwritten with `"holds-unmerged-work"`; ordinary `EMPTY` lanes of non-awaiting items are still reclaimed; and older displaced lanes are not falsely protected.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_lane_reclaim_decision_order.py tests/test_production_fix_it.py
    ......................................                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    38 passed in 10.54s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_empty_lane_answer_resume.py`, `tests/test_question_resume.py`, and `tests/test_question_parking.py` exercising `agent_workflows/runner_shared.py::_prior_lane_was_reclaimed_empty` and `agent_workflows/runner_shared.py::execute_item_core` (`E-02`), proving: when a prior empty lane was previously reclaimed (`LANE_ABSENT` + `lane-reclaimed-at-run-end` or `lane-reclaimed-on-interrupt` with `state in ("EMPTY", "STALE")` and `not merged_into_target` after last allocation + `lane_is_safe_to_adopt` passes), answer-resume allocates a fresh isolated worktree with `session_id=None`, `use_continue=False`, `attempt["answer_resume"] == "fresh: prior empty lane was reclaimed"`, emits `answer-resume-fresh-lane`, delivers the answer notice in the full prompt, and completes without `answer-resume-refused` or `fail-lane`; and when the lane was deleted externally without an empty reclaim event, had a newer `worktree-allocated` event on the same branch, still has the branch present in Git, or fails `lane_is_safe_to_adopt`, answer-resume strictly refuses with `fail-lane` and `answer-resume-refused`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_question_resume.py tests/test_question_parking.py
    ...................................................                      [100%]
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        2.07s  tests/test_question_resume.py::TestQuestionResume::test_checkpoint_consumption_and_priority_dispatch_a43[agy]
    51 passed in 9.93s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_empty_lane_answer_resume.py` and `tests/test_lanes_prune.py` exercising `agent_workflows/lanes_cli.py::collect_lane_rows`, `_resolve_lane_verdict`, and `run_prune` (`E-03`), proving: `EMPTY` lanes belonging to `awaiting-human` items and `queued` items with `resume_with_answers=True` receive verdict `"keep: awaiting human"` mapped to `lifecycle_style.WAITING_INPUT` and survive `aw lanes prune --apply`, while superseded lanes whose plans have reached `executed/` on `main` still receive `VERDICT_REMOVABLE_SUPERSEDED`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_lanes_prune.py tests/test_superseded_lane_teardown.py
    ........................................                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    40 passed in 6.12s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_empty_lane_answer_resume.py` output showing 0 failures and 0 unlisted slow tests (`E-04`), proving end-to-end coverage across both `oc` and `agy` host drivers of the full sequence (isolated turn parks `awaiting-human` with zero commits -> run-end cleanup runs -> answers are recorded and consumed -> resume dispatches attempt 2 without `answer-resume-refused` or `fail-lane`), plus all preservation, fresh-lane fallback, fail-closed refusal, and `lanes_cli` cases.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_empty_lane_answer_resume.py
    ..................                                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    18 passed in 5.18s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lanes_cli.py` (0 issues), `python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_question_resume.py tests/test_question_parking.py tests/test_lane_reclaim_decision_order.py tests/test_lanes_prune.py tests/test_production_fix_it.py` (0 failures), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 30xof-wij70` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lanes_cli.py
    Success: no issues found in 2 source files

    $ python3 -m pytest tests/test_empty_lane_answer_resume.py tests/test_question_resume.py tests/test_question_parking.py tests/test_lane_reclaim_decision_order.py tests/test_lanes_prune.py tests/test_production_fix_it.py
    ........................................................................ [ 88%]
    .........                                                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
        2.04s  tests/test_question_resume.py::TestQuestionResume::test_checkpoint_consumption_and_priority_dispatch_a43[agy]
    81 passed in 16.24s

    $ python3 -m pytest
    3999 passed, 1 skipped, 11 warnings in 81.66s (0:01:21)
    (0 test failures; host 1-minute load average 6.56 on 12 CPUs triggered core tier wall-time budget exit 1; verified exit 0 under bounded workers via `aw suite`:)

    $ aw suite
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 62.21s (0:01:02)
    (exit code 0)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11668,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 30xof-wij70 -m "Preserve awaiting-human EMPTY lanes and allow reclaimed-empty fresh-lane resume (30xof-wij70)" -- agent_workflows/runner_shared.py agent_workflows/lanes_cli.py tests/test_empty_lane_answer_resume.py
    aw commit: committed 3 path(s): b3d841053ac1798da918cdfb28beb26c722e6df3

    $ git status --short
    (empty after commit)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved`); open questions: none. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/30xof-wij70.jsonl`): only the declared work files (`agent_workflows/runner_shared.py`, `agent_workflows/lanes_cli.py`, `tests/test_empty_lane_answer_resume.py`) plus this plan file; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 30xof-wij70 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 30xof-wij70 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
