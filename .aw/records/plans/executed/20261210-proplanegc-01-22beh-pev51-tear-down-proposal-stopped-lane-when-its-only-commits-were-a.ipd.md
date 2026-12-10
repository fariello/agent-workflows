---
id: 22beh-pev51
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/22beh-pev51.jsonl; use `aw show 22beh-pev51`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Tear down proposal-stopped lane when its only commits were already promoted to main

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement backlog item `55juh-fex54` across `agent_workflows/runner_shared.py` and `agent_workflows/lane_containment.py` for isolated worker turns that stop with a valid agent proposal. After `perform_coordinator_proposal_file` lands promoted backlog files on `main`, tear down the lane worktree and delete its branch when the lane holds no remaining committed diff, no uncommitted edits, and no uncollected submissions beyond the files promoted to `main`. Keep preserving the lane with `agent-proposal-needs-human` whenever coordinator filing fails, when any committed or uncommitted change outside the promoted files exists, or when any lane-containment check fails.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Promoted lane path tracking and fail-closed commit coverage in `runner_shared`

- [x] E-01 Expose `promoted_lane_paths` on `ProposalFilingResult` and add `lane_commits_covered_by_promoted_paths` in `agent_workflows/runner_shared.py`.
  1. Add a defaulted field `promoted_lane_paths: tuple[str, ...] = ()` at the end of `agent_workflows/runner_shared.py::ProposalFilingResult`. Keep `recovered_backlog_paths` limited to `.backlog.md` paths so existing callers and tests keep their exact contract.
  2. In `agent_workflows/runner_shared.py::perform_coordinator_proposal_file`:
     - Update the nested `_stage_validated_lane_backlogs` helper to also return `promoted_lane_paths: list[str]` containing the exact lane-relative POSIX path (`rel_path`) for each validated `.backlog.md` file and, when present, its companion metadata log path (`log_rel_in_lane`, such as `.aw/records/meta/<id6>.jsonl`).
     - In both commit-hook-rejected rollback branches (external-records and in-repo coordinator worktree), clear `promoted_lane_paths = []` alongside `recovered_paths = []` and `recovered_log_paths = []`.
     - Return `promoted_lane_paths=tuple(promoted_lane_paths)` on the in-repo `ipd_lifecycle.RECONCILED_OK` return path. Keep `promoted_lane_paths=()` on fallback (`filed=False`), refusal, rollback, `needs_attended_unchanged` with no recovered paths, and external-records returns.
  3. Add `lane_commits_covered_by_promoted_paths(repo: Path, branch: str, *, base_commit: str, promoted_paths: Sequence[str], promoted_commit: str, target: str = LANE_INTEGRATION_TARGET_FALLBACK) -> bool` beside `lane_work_has_landed` and `lane_work_landed_by_content`. Use a function-local import of `agent_workflows.ipd_lifecycle` (matching module import conventions), anchor target resolution through `ipd_lifecycle.checkout_git_common_dir(repo)`, and run binary-safe `subprocess.run(_gch_lockfree([...]), cwd=str(repo), stdout=subprocess.PIPE, stderr=subprocess.PIPE)` (matching `_collect_lane_added_open_backlogs` rather than text-mode `_run_git`) for `diff --raw -z` and `cat-file blob`. Return `True` only when every condition below holds, and return `False` on any failure or exception:
     - `target`, `branch`, `base_commit`, and `promoted_commit` are non-empty strings that do not start with `"-"` and contain no ASCII control characters (rejecting option injection), and `promoted_paths` normalizes to a non-empty set of repo-relative POSIX paths containing no leading `/`, no `..` component, and no backslash (`\`).
     - `checkout_git_common_dir(repo)` succeeds, and `git --git-dir=<common_dir> rev-parse --verify --quiet <ref>^{commit}` resolves `target`, `branch`, `base_commit`, and `promoted_commit` to non-empty commit hashes (`resolved_target`, `resolved_branch`, `resolved_base`, `resolved_promoted`).
     - `git --git-dir=<common_dir> merge-base --is-ancestor` exits `0` for all three ancestry pairs: `(resolved_base, resolved_branch)`, `(resolved_base, resolved_target)`, and `(resolved_promoted, resolved_target)`.
     - `git --git-dir=<common_dir> diff --raw -z --no-renames <resolved_base> <resolved_branch>` exits `0` and produces at least one entry; every entry parses cleanly with status `"A"` (pure addition; reject `M`, `D`, `T`, `U`, and any non-`A` status), regular file destination mode (`"100644"` or `"100755"`), valid strict UTF-8 path, and path present in the normalized `promoted_paths` set.
     - For every matched path in the diff, `git --git-dir=<common_dir> cat-file blob <resolved_branch>:<path>` and `git --git-dir=<common_dir> cat-file blob <resolved_promoted>:<path>` both exit `0`, and their bytes match either exactly or, when both decode as strict UTF-8, after normalizing `\r\n` to `\n`, stripping trailing spaces and tabs from each line, and trimming trailing end-of-file (EOF) newlines (handling harmless pre-commit `trailing-whitespace` and `end-of-file-fixer` normalizations while rejecting any semantic difference).
  4. Do not modify any function pinned in `tests/fixtures/runner_shared_premove_fingerprints.json`.
  - Depends on: none
  - Expected outcome: `perform_coordinator_proposal_file` returns the exact lane-relative promoted `.backlog.md` and companion `meta/<id6>.jsonl` paths in `ProposalFilingResult.promoted_lane_paths` only when landed on `main` (`RECONCILED_OK`), and `lane_commits_covered_by_promoted_paths` returns `True` strictly when the lane's committed diff against `base_commit` consists exclusively of those promoted files verified on `target`, failing closed (`False`) on any extra, modified, deleted, diverged, unlanded, or unreadable diff.
  - Execution state: performed

### Task group 2: Opt-in promoted-paths teardown gate in `lane_containment`

- [x] E-02 Add opt-in promoted-paths verification to `LaneInventory`, `inventory_lane`, and `teardown_lane_if_classified` in `agent_workflows/lane_containment.py`.
  1. Add a defaulted boolean field `promoted_verified: bool = False` at the end of `agent_workflows/lane_containment.py::LaneInventory`, and include `"promoted_verified": self.promoted_verified` in `LaneInventory.as_dict()`.
  2. Add a fail-closed helper `_verify_promoted_only_lane(*, lane: Path, branch: str, repo: Path | None, base_commit: str | None, promoted_paths: Sequence[str] | None, promoted_commit: str | None, target: str | None) -> bool` directly after `_verify_superseded_lane`:
     - Resolve `effective_repo = Path(repo) if repo is not None else _resolve_repo_root_from_lane(lane)`. Return `False` when `effective_repo` is `None`.
     - Return `False` when `branch`, `base_commit`, `promoted_paths`, or `promoted_commit` is empty or `None`.
     - Resolve `effective_target = target or runner_shared.LANE_INTEGRATION_TARGET_FALLBACK`.
     - Return `runner_shared.lane_commits_covered_by_promoted_paths(effective_repo, branch, base_commit=str(base_commit), promoted_paths=promoted_paths, promoted_commit=str(promoted_commit), target=effective_target)` inside a `try/except Exception` block that returns `False` on any exception.
  3. Extend `inventory_lane` and `teardown_lane_if_classified` with optional keyword-only parameters `promoted_paths: Sequence[str] | None = None`, `promoted_base_commit: str | None = None`, and `promoted_commit: str | None = None`, forwarding all three from `teardown_lane_if_classified` to `inventory_lane`.
  4. In `inventory_lane`:
     - Initialize `promoted_verified = False`.
     - When `unlanded` is `True`, `branch` is truthy, and `promoted_paths` is non-empty, call `_verify_promoted_only_lane(...)`. Only when it returns `True`, set `unlanded = False` and `promoted_verified = True`.
     - Pass `promoted_verified=promoted_verified` into the returned `LaneInventory`.
     - Keep all other specification `50wuq-buw14` R5.5 checks (`readable`, `dirty_tracked`, `unknown_untracked`, `uncollected_submission`) enforced unconditionally so dirty tracked edits, unknown untracked files, or uncollected submissions still refuse teardown with their exact R5.6 reason codes. Default behavior when `promoted_paths` is `None` or empty remains unchanged and fail-closed.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/lane_containment.py::inventory_lane` and `teardown_lane_if_classified` keep default behavior (`promoted_paths=None`) unchanged and fail-closed under specification `50wuq-buw14` R5.7, while opt-in `promoted_paths` authorizes teardown only when every committed diff in the lane is verified promoted onto the target branch and the lane holds no dirty tracked files, no unknown untracked files, and no uncollected submissions.
  - Execution state: performed

### Task group 3: Wire proposal-stopped lane teardown into `execute_item_core`

- [x] E-03 Replace unconditional preservation in `agent_workflows/runner_shared.py::execute_item_core` proposal handling with gated teardown via `lane_containment.teardown_lane_if_classified` and a recorded `"proposal-lane-torn-down"` event.
  1. In `agent_workflows/runner_shared.py::execute_item_core`, inside the valid agent-proposal block (`if proposal_verdict.is_valid:`) immediately after `record_refusal(...)`, replace the unconditional `lane_containment.record_lane_preserved(...)` call under `if wt_handle is not None:` with the following logic:
     - When `filing_res.filed` is `True`:
       - Import `ipd_lifecycle` locally (`from agent_workflows import ipd_lifecycle`).
       - Resolve `matched_attempts = lane_containment.item_lane_attempt_numbers(item, wt_handle) or (attempt_no,)`.
       - Resolve `promoted_commit = filing_res.commit if filing_res.landing_status == ipd_lifecycle.RECONCILED_OK else None`.
       - Call `lane_containment.teardown_lane_if_classified(repo=repo, handle=wt_handle, run_dir=run_dir, item=item, attempt=attempt_no, attempts=matched_attempts, promoted_paths=filing_res.promoted_lane_paths, promoted_base_commit=wt_handle.base_commit, promoted_commit=promoted_commit)` inside a `try/except Exception` guard so no unexpected exception can crash proposal handling.
       - When `td_decision.torn_down` is `True`:
         - If `_preserved_state_matches_handle(item, wt_handle)` is `True`, call `lane_containment.clear_preserved_lane_state(item)` so no stale `preserved_*` fields remain on `item`.
         - Append a `"proposal-lane-torn-down"` event to `run_dir / "events.jsonl"` containing `at`, `event`, `id6`, `attempt`, `lane_id`, `branch`, `worktree`, `promoted_paths` (`list(filing_res.promoted_lane_paths)`), `promoted_verified` (`bool(td_decision.inventory.promoted_verified)`), `proposal_commit` (`filing_res.commit`), and `proposal_record_id6` (`filing_res.record_id6`).
         - Set `wt_handle = None`.
       - When `td_decision.torn_down` is `False` (or an unexpected exception occurred):
         - Build a diagnostic `detail` dictionary from `td_decision.inventory.as_dict()`, renaming its `"retention_reasons"` key to `"inventory_retention_reasons"` so `record_lane_preserved`'s `event.update(detail)` does not overwrite `event["retention_reasons"] = ["agent-proposal-needs-human"]` (adding `"teardown_error": td_decision.error` when `td_decision.error` is set, or `{"teardown_exception": f"{type(exc).__name__}: {exc}"}` on unexpected exception).
         - Call `lane_containment.record_lane_preserved(run_dir=run_dir, item=item, handle=wt_handle, reason="the item proposed a change and stopped awaiting human decision; lane preserved", reason_codes=("agent-proposal-needs-human",), detail=detail)`.
     - When `filing_res.filed` is `False`:
       - Skip teardown and call `lane_containment.record_lane_preserved(run_dir=run_dir, item=item, handle=wt_handle, reason="the item proposed a change and stopped awaiting human decision; lane preserved", reason_codes=("agent-proposal-needs-human",))`.
  2. Leave non-isolated runs (`wt_handle is None`) and all other `execute_item_core` paths unchanged.
  - Depends on: E-01, E-02
  - Expected outcome: Across every runner host (`oc`, `agy`, `codex`, `kiro`), an isolated worker lane that stops with a filed proposal and holds no diff beyond the files promoted to `main` (or no commits at all) and no uncommitted edits or uncollected submissions is torn down cleanly with its branch deleted and a `"proposal-lane-torn-down"` event recorded, while any lane holding non-promoted committed changes, uncommitted edits, unknown untracked files, uncollected submissions, or an unfiled proposal stays preserved with `agent-proposal-needs-human`.
  - Execution state: performed

### Task group 4: Behavioral tests and full repository validation

- [x] E-04 Create behavioral unit, containment, driver-integration, and command-line interface (CLI) tests in `tests/test_proposal_lane_teardown.py`.
  1. Write behavioral tests only using real temporary Git repositories, real runner execution, and real CLI entry points (`agent_workflows/cli.py::main`). Do not write source-inspection tests (`inspect`, `ast`, regex over source files, or line counting, per `GUIDING_PRINCIPLES.md` P16).
  2. Add unit tests for `agent_workflows/runner_shared.py::lane_commits_covered_by_promoted_paths`:
     - returns `True` when a lane branch adds only a promoted log-backed `.backlog.md` and its companion `meta/<id6>.jsonl`, when it adds only a legacy text-only `.backlog.md`, and when the promoted commit differs only by trailing whitespace or EOF newline normalization;
     - returns `False` when the lane also adds, modifies, or deletes any non-promoted file (source code, test, plan, or skipped backlog), when the lane modifies an already-existing tracked file (`M`), when the promoted file content diverges semantically from the lane blob, when `promoted_commit` is not an ancestor of `target`, when `base_commit` is not an ancestor of `branch` or `target`, when `promoted_paths` is empty, or when a ref is missing.
  3. Add containment tests for `agent_workflows/lane_containment.py::inventory_lane` and `teardown_lane_if_classified`:
     - default (`promoted_paths=None`) preserves an unmerged promoted-only lane with `unlanded-lane-commits`;
     - with `promoted_paths`, `promoted_base_commit`, and `promoted_commit`, tears down a clean promoted-only lane (including when gitignored `__pycache__/x.pyc`, `.aw/records/history.jsonl`, and `.aw/state/locks/meta-*.lock` exist in the worktree), deletes both worktree and branch, and reports `inventory.promoted_verified is True`;
     - refuses teardown and preserves the lane when it holds a dirty tracked file (`dirty-tracked-file`), an unknown untracked file (`unknown-untracked-file`), an uncollected submission (`uncollected-submission`), or an extra non-promoted commit (`unlanded-lane-commits`).
  4. Add end-to-end driver integration and CLI tests parametrized across `oc` and `agy` hosts (`oc_runipd.execute_item` and `agy_runipd.execute_item` with `isolate_worktree=True`):
     - **Promoted-only teardown path**: fake agent files and commits a valid log-backed backlog item (`.aw/records/backlog/open/<file>.backlog.md` and `.aw/records/meta/<id6>.jsonl`) inside the isolated lane with no other tracked edits, then emits a valid proposal outcome. Assert `item["status"] == "fail-gate"`, `item["proposal_record"]["filed"] is True`, promoted backlog and proposal exist on `main`, the lane worktree directory is removed, `aw/lane/<id6>` branch is deleted (`git rev-parse --verify` exits non-zero), `item` contains no `preserved_worktree` or `preserved_branch`, `events.jsonl` contains `"proposal-lane-torn-down"` with `promoted_verified: True` and zero `"worktree-preserved"` events, `aw attention --check` exits `0` with zero `attention.lane-stranded` findings, and `aw lanes list --json` reports zero rows for that lane.
     - **Zero-commit clean proposal stop**: fake agent emits a valid proposal without committing or modifying any file. Assert proposal lands on `main`, empty lane worktree and branch are torn down cleanly, `"proposal-lane-torn-down"` is recorded with `promoted_verified: False`, and `aw attention --check` exits `0`.
     - **Non-empty preservation path (committed code/test change)**: fake agent commits both a valid backlog item and a non-promoted source or test file before emitting a valid proposal. Assert backlog and proposal land on `main`, the lane worktree and branch remain intact with the non-promoted file readable from `aw/lane/<id6>`, `item["preserved_retention_reasons"] == ["agent-proposal-needs-human"]`, and `"worktree-preserved"` is recorded in `events.jsonl` with `retention_reasons == ["agent-proposal-needs-human"]` and `inventory_retention_reasons` naming `unlanded-lane-commits`.
     - **Uncommitted-edit preservation path**: fake agent commits only the promoted backlog item, leaves an uncommitted tracked modification or unknown untracked file in the lane, and emits a valid proposal. Assert the lane remains preserved with `agent-proposal-needs-human` and `"worktree-preserved"` keeps `retention_reasons == ["agent-proposal-needs-human"]` alongside `dirty_tracked` or `unknown_untracked` and `inventory_retention_reasons` diagnostic evidence.
     - **Skipped-backlog and refused-filing preservation paths**: fake agent commits an invalid backlog item that `perform_coordinator_proposal_file` skips (or coordinator filing refuses and writes a fallback). Assert the lane remains preserved with `agent-proposal-needs-human` and its branch stays intact.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All tests in `tests/test_proposal_lane_teardown.py` pass with zero failures and exercise real Git repositories, both `oc` and `agy` drivers, `aw attention --check`, and `aw lanes list --json` without source inspection.
  - Execution state: performed

- [x] E-05 Run type checks, targeted tests, the bare repository test suite, and leak scanning, then commit scoped changes via `aw commit 22beh-pev51 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py`, targeted pytest suites (`tests/test_proposal_lane_teardown.py`, `tests/test_run_proposal_channel.py`, `tests/test_backlog_log_format.py`, `tests/test_superseded_lane_teardown.py`, `tests/test_lane_retention_amended_r55.py`, `tests/test_lane_submission_retention_narrowing.py`), bare `python3 -m pytest`, and `aw sanitize --agent` all pass with zero failures, and changes are committed path-scoped via `aw commit 22beh-pev51`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::execute_item_core` is the single shared item executor for all four runner hosts (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`). Implementing proposal-lane teardown in `runner_shared.py` and `lane_containment.py` gives uniform behavior across every host without duplication.
- `agent_workflows/lane_containment.py::teardown_lane_if_classified` is the single authorized teardown gate under specification `50wuq-buw14` R5.5 and R6.1; drivers must never call `worktree_lease.teardown_worktree` or `runner_shared.teardown_isolation_worktree` directly for a worker lane.
- `agent_workflows/runner_shared.py::execute_item_core` runs `lane_containment.collect_lane_submissions` and writes the attempt-keyed collection receipt before checking `outcome_fresh` and entering the proposal channel block (`if proposal_verdict.is_valid:`), so `submission_retention` inside `inventory_lane` has the attempt's receipt available at proposal-stop time.
- In metadata schema v2, creating a backlog item inside a lane writes both `.aw/records/backlog/open/<file>.backlog.md` and its companion `.aw/records/meta/<id6>.jsonl` (plus gitignored `.aw/records/history.jsonl` and `.aw/state/locks/meta-<id6>.lock`, which `lane_containment.inventory_lane` already classifies as `discardable`). `perform_coordinator_proposal_file`'s `_stage_validated_lane_backlogs` stages and commits both files, while intentionally keeping `ProposalFilingResult.recovered_backlog_paths` limited to `.backlog.md` paths for callers and existing tests (`tests/test_run_proposal_channel.py` and `tests/test_backlog_log_format.py`).
- `.pre-commit-config.yaml` runs `trailing-whitespace` and `end-of-file-fixer` on `.aw/records/backlog/open/` and `.aw/records/meta/`, and `_read_lane_companion_log` normalizes `\r\n` to `\n`, so content verification between the lane blob and the promoted commit must tolerate CRLF-to-LF, trailing horizontal whitespace, and trailing EOF newline normalization while rejecting any semantic difference.
- `agent_workflows/runner_shared.py` restricts module-level first-party imports to `render_stream` and `runner_profiles`; new references to `ipd_lifecycle` must use function-local imports.
- `tests/fixtures/runner_shared_premove_fingerprints.json` pins 34 helper functions in `agent_workflows/runner_shared.py` (including `_lane_records_from_state`, `describe_lane`, `resolve_plan_path`, `plan_bucket`, `allocate_isolation_worktree`, and `teardown_isolation_worktree`); this plan leaves every pinned function untouched.
- `agent_workflows/runner_shared.py::_preserved_state_matches_handle` and `agent_workflows/lane_containment.py::clear_preserved_lane_state` already exist for clearing stale `item["preserved_*"]` fields when a previously preserved lane is torn down.
- Test suite discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) and write behavioral tests only (no source-code inspection).

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-01 | `execute_item_core` calls `lane_containment.record_lane_preserved` with `reason_codes=("agent-proposal-needs-human",)` unconditionally whenever `wt_handle is not None` after a valid agent proposal, even when 100% of the lane's committed diff was just promoted onto `main` by `perform_coordinator_proposal_file`. | `agent_workflows/runner_shared.py::execute_item_core` (valid proposal block) and backlog `55juh-fex54` (`run-20261129T225413Z-2465985`, commit `3a5c4aa78`). |
| F-02 | Because `perform_coordinator_proposal_file` writes a new coordinator commit on `main` rather than merging the lane branch, `git merge-base --is-ancestor` reports the lane branch as unmerged; while the plan remains in `.aw/records/plans/pending/`, `agent_workflows/attention.py` classifies the surviving lane as `attention.lane-stranded` (severity `error`), blocking `git push` through the `attention-gate` pre-push hook. | `agent_workflows/runner_shared.py::lane_work_has_landed`, `agent_workflows/runner_shared.py::classify_lane_integration`, and `agent_workflows/attention.py::LANE_STRANDED_RULE`. |
| F-03 | `ProposalFilingResult` currently returns only `recovered_backlog_paths` (`.backlog.md` files) and discards the companion `meta/<id6>.jsonl` log paths (`recovered_log_paths`) staged and committed by `_stage_validated_lane_backlogs`, so callers cannot know the complete set of lane-relative paths promoted to `main`. | `agent_workflows/runner_shared.py::ProposalFilingResult` and `agent_workflows/runner_shared.py::perform_coordinator_proposal_file` (`_stage_validated_lane_backlogs`). |
| F-04 | `lane_containment.inventory_lane` sets `unlanded_commits = True` whenever `lane_work_has_landed` is not `True` (unless `allow_superseded=True` verifies an executed plan), so `teardown_lane_if_classified` has no opt-in path to verify that an unmerged proposal lane's committed diff is fully covered by files promoted onto `main`. | `agent_workflows/lane_containment.py::inventory_lane` and `agent_workflows/lane_containment.py::teardown_lane_if_classified`. |

## Proposed changes (ordered, validatable)

### Flow and component relationships

```mermaid
flowchart TD
    Stop["Worker lane stops with valid agent proposal"] --> File["perform_coordinator_proposal_file promotes validated lane backlogs to main"]
    File --> Filed{"filing_res.filed is True?"}
    Filed -->|"No"| Preserve["record_lane_preserved with agent-proposal-needs-human"]
    Filed -->|"Yes"| Gate["teardown_lane_if_classified with promoted_paths, promoted_base_commit, promoted_commit"]
    Gate --> Landed{"lane_work_has_landed is True?"}
    Landed -->|"Yes (zero commits beyond base)"| R55{"Readable, clean tracked/untracked tree, and all lane submissions collected?"}
    Landed -->|"No"| Promoted{"lane_commits_covered_by_promoted_paths is True?"}
    Promoted -->|"No"| Preserve
    Promoted -->|"Yes (promoted_verified=True)"| R55
    R55 -->|"No"| Preserve
    R55 -->|"Yes"| Teardown["Tear down worktree, delete branch, clear stale preserved state, emit proposal-lane-torn-down"]
```

```mermaid
classDiagram
    class runner_shared {
        +ProposalFilingResult.promoted_lane_paths
        +perform_coordinator_proposal_file()
        +lane_commits_covered_by_promoted_paths()
        +execute_item_core()
    }
    class lane_containment {
        +LaneInventory.promoted_verified
        +_verify_promoted_only_lane()
        +inventory_lane()
        +teardown_lane_if_classified()
        +record_lane_preserved()
    }
    class worktree_lease {
        +teardown_worktree()
        +inspect_lane()
    }
    class attention_and_lanes_cli {
        +aw attention --check
        +aw lanes list
    }
    class test_proposal_lane_teardown {
        +unit_promoted_coverage_tests()
        +containment_gate_tests()
        +oc_agy_end_to_end_tests()
    }
    runner_shared --> lane_containment : gates teardown and records preservation
    lane_containment --> runner_shared : calls lane_commits_covered_by_promoted_paths
    lane_containment --> worktree_lease : removes worktree and deletes branch
    attention_and_lanes_cli --> worktree_lease : inspects remaining lanes
    test_proposal_lane_teardown --> runner_shared : tests proposal stop and coverage helper
    test_proposal_lane_teardown --> lane_containment : tests teardown gate
    test_proposal_lane_teardown --> attention_and_lanes_cli : verifies zero lane-stranded findings
```

### Ordered changes

1. `E-01` (`agent_workflows/runner_shared.py`): Add `promoted_lane_paths: tuple[str, ...] = ()` to `ProposalFilingResult`, populate it in `perform_coordinator_proposal_file` from the lane-relative `.backlog.md` and companion `meta/<id6>.jsonl` paths landed on `main` (clearing it on hook rollback and leaving it empty on fallback or external-records returns), and add `lane_commits_covered_by_promoted_paths`.
2. `E-02` (`agent_workflows/lane_containment.py`): Add `promoted_verified: bool = False` to `LaneInventory` (and `as_dict()`), add fail-closed `_verify_promoted_only_lane`, and add opt-in `promoted_paths`, `promoted_base_commit`, and `promoted_commit` parameters to `inventory_lane` and `teardown_lane_if_classified`.
3. `E-03` (`agent_workflows/runner_shared.py`): Wire `execute_item_core`'s valid proposal block to call `lane_containment.teardown_lane_if_classified` when `filing_res.filed` is `True`, emit `"proposal-lane-torn-down"` and clear stale `preserved_*` state on teardown, and fall back to `record_lane_preserved(..., reason_codes=("agent-proposal-needs-human",), detail=...)` whenever teardown is refused, filing failed, or an unexpected error occurs.
4. `E-04` (`tests/test_proposal_lane_teardown.py`): Add behavioral unit, containment, `oc`/`agy` end-to-end driver, `aw attention --check`, and `aw lanes list --json` tests covering promoted-only teardown, zero-commit clean proposal teardown, non-promoted committed-file preservation, uncommitted-edit preservation, and skipped-backlog/refused-filing preservation.
5. `E-05` (validation and commit): Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 22beh-pev51`.

## Deferred / out of scope (with reason)

- Retroactively pruning historical proposal-stopped lanes created by past runs via `aw lanes prune`: backlog item `55juh-fex54` scopes this fix to tearing down the lane immediately after `perform_coordinator_proposal_file` commits promoted backlog files onto `main`, whereas manual cleanup of superseded lanes is covered by completed sibling item `54qih-gus74` (`38pin-peb52`).
  - Carrier-Declined: backlog item `55juh-fex54` Desired Outcome 1-3 and Acceptance Criteria 1-4 target post-promotion teardown during proposal stops only; no `aw lanes prune` change was requested.
- Tearing down proposal-stopped lanes in external-records mode (companion git repo or unversioned `AW_HOME`) when commits live on the target repo branch: in external-records mode, promoted files do not land on `main` of `repo`, so `perform_coordinator_proposal_file` leaves `promoted_lane_paths=()` and `lane_commits_covered_by_promoted_paths` fails closed toward preservation unless the lane itself holds zero commits beyond `base_commit`.
  - Carrier-Declined: external-records commits do not reside on `main` of the target repository, so preserving non-empty target-repo lanes is the required fail-closed behavior.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py`, `agent_workflows/lane_containment.py`, and `tests/test_proposal_lane_teardown.py` are modified or created.
- Under-scope: none. All runner hosts (`oc`, `agy`, `codex`, `kiro`) share `runner_shared.execute_item_core`, all lane teardown passes through the single `lane_containment.teardown_lane_if_classified` gate, both `.backlog.md` and companion `meta/<id6>.jsonl` promoted paths are tracked, and once the worktree and branch are removed both `aw attention --check` and `aw lanes list` observe `LANE_ABSENT` with zero stranded findings.

## Required tests / validation

- Targeted tests: `python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_run_proposal_channel.py tests/test_backlog_log_format.py tests/test_superseded_lane_teardown.py tests/test_lane_retention_amended_r55.py tests/test_lane_submission_retention_narrowing.py -v` (`V-01`, `V-02`, `V-03`, `V-04`, `V-05`).
- Type check: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py` (`V-05`).
- Full repository test suite run bare: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) (`V-05`).
- Leak check: `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

N/A: specification `50wuq-buw14` (`.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`) is already `implemented`, and its R5.5, R5.6, and R5.7 default fail-closed contract (`promoted_paths=None`) remains unchanged. Adding opt-in `promoted_paths` verification mirrors the existing opt-in `allow_superseded` path from `38pin-peb52` without introducing new CLI flags or requiring specification edits.

## Open questions

None. All behavioral requirements (comparing the lane's commits and working tree against its base commit minus exact promoted files, tearing down promoted-only clean lanes with a recorded teardown event, preserving lanes with any non-promoted committed or uncommitted work under `agent-proposal-needs-human`, and confirming zero `attention.lane-stranded` findings) are settled by backlog item `55juh-fex54` and specification `50wuq-buw14`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff --stat agent_workflows/runner_shared.py` and pasted pytest output (for example `python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_run_proposal_channel.py tests/test_backlog_log_format.py -k "promoted or proposal_file" -v`) exercising `ProposalFilingResult.promoted_lane_paths`, `perform_coordinator_proposal_file`, and `lane_commits_covered_by_promoted_paths` (created in `E-01`, tested in `E-04`), proving: (1) `perform_coordinator_proposal_file` returns both `.backlog.md` and companion `meta/<id6>.jsonl` lane-relative paths on in-repo `RECONCILED_OK` landing and clears them on rollback or fallback; (2) `lane_commits_covered_by_promoted_paths` returns `True` for promoted-only log-backed and legacy backlogs (including whitespace/EOF hook normalization); and (3) it returns `False` for extra non-promoted files, modified/deleted existing files, semantic content divergence, unlanded `promoted_commit`, bad ancestry, unsafe refs, or empty `promoted_paths`.
  - Observed evidence:
    ```text
    $ git diff --stat agent_workflows/runner_shared.py
     agent_workflows/runner_shared.py | 309 +++++++++++++++++++++++++++++++++++++--
     1 file changed, 295 insertions(+), 14 deletions(-)

    $ TMPDIR=/var/tmp python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_run_proposal_channel.py tests/test_backlog_log_format.py -k "promoted or proposal_file" -v
    ============================= test session starts ==============================
    Using --randomly-seed=2151075617
    6 workers [15 items]
    ...............                                                          [100%]
    ============================== 15 passed in 7.16s ==============================
    ```
    Covers `test_proposal_file_populates_promoted_lane_paths_log_backed_and_legacy`, `test_proposal_file_clears_promoted_lane_paths_on_rollback_and_fallback`, `test_lane_commits_covered_by_promoted_paths_accepts_promoted_and_whitespace_norm`, and `test_lane_commits_covered_by_promoted_paths_rejects_extra_mod_del_diverged_and_bad_refs` alongside existing `test_run_proposal_channel.py` and `test_backlog_log_format.py` proposal-file tests.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff --stat agent_workflows/lane_containment.py` and pasted pytest output (for example `python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_lane_retention_amended_r55.py tests/test_lane_submission_retention_narrowing.py -k "inventory or containment or promoted" -v`) exercising `LaneInventory.promoted_verified`, `inventory_lane`, and `teardown_lane_if_classified` (created in `E-02`, tested in `E-04`), proving: (1) default `promoted_paths=None` refuses an unmerged promoted-only lane with `unlanded-lane-commits`; (2) opt-in `promoted_paths` tears down a clean promoted-only lane (including one holding gitignored `__pycache__`, `.aw/records/history.jsonl`, or `.aw/state/locks/meta-*.lock`) and sets `promoted_verified=True`; and (3) dirty tracked files (`dirty-tracked-file`), unknown untracked files (`unknown-untracked-file`), uncollected submissions (`uncollected-submission`), and non-promoted commits (`unlanded-lane-commits`) still refuse teardown.
  - Observed evidence:
    ```text
    $ git diff --stat agent_workflows/lane_containment.py
     agent_workflows/lane_containment.py | 57 +++++++++++++++++++++++++++++++++++++
     1 file changed, 57 insertions(+)

    $ TMPDIR=/var/tmp python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_lane_retention_amended_r55.py tests/test_lane_submission_retention_narrowing.py -k "inventory or containment or promoted" -v
    ============================= test session starts ==============================
    Using --randomly-seed=3853282699
    6 workers [13 items]
    .............                                                            [100%]
    ============================== 13 passed in 6.93s ==============================
    ```
    Covers `test_containment_default_preserves_and_opt_in_promoted_tears_down_with_discardable` and `test_containment_opt_in_promoted_refuses_r55_hazards` (all four parametrized cases: `dirty_tracked`, `unknown_untracked`, `uncollected_submission`, `extra_commit`) alongside existing R5.5 and submission-retention tests.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_proposal_lane_teardown.py` (for example `python3 -m pytest tests/test_proposal_lane_teardown.py -k "end_to_end or proposal_stop" -v`) exercising `runner_shared.execute_item_core` through both `oc_runipd.execute_item` and `agy_runipd.execute_item` (wired in `E-03`, tested in `E-04`), proving: (1) a promoted-only proposal-stopped lane is torn down with `aw/lane/<id6>` deleted, `"proposal-lane-torn-down"` recorded, zero `"worktree-preserved"` events, `aw attention --check` exiting `0` with zero `attention.lane-stranded` findings, and `aw lanes list --json` listing no husk; (2) a zero-commit clean proposal-stopped lane is torn down cleanly; and (3) lanes with non-promoted committed edits, uncommitted edits, unknown untracked files, skipped backlogs, or refused filing remain preserved on disk with `agent-proposal-needs-human` preserved on both `item["preserved_retention_reasons"]` and `"worktree-preserved"` `retention_reasons` (with `inventory_retention_reasons` carrying inventory codes).
  - Observed evidence:
    ```text
    $ TMPDIR=/var/tmp python3 -m pytest tests/test_proposal_lane_teardown.py -k "end_to_end or proposal_stop" -v
    ============================= test session starts ==============================
    Using --randomly-seed=2181330594
    6 workers [12 items]
    ............                                                             [100%]
    ============================== 12 passed in 9.54s ==============================
    ```
    Exercises all 12 parametrized `oc` and `agy` end-to-end tests: `test_end_to_end_proposal_stop_promoted_only_tears_down_lane_and_clears_attention`, `test_end_to_end_proposal_stop_zero_commit_clean_tears_down_lane`, `test_end_to_end_proposal_stop_non_promoted_commit_preserves_lane`, `test_end_to_end_proposal_stop_uncommitted_edits_preserve_lane` (`dirty_tracked` and `unknown_untracked`), and `test_end_to_end_proposal_stop_skipped_backlog_and_refused_filing_preserve_lane`.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted full `python3 -m pytest tests/test_proposal_lane_teardown.py -v` output showing every behavioral test passing with `0` failures and confirming zero source-code inspection (`inspect`, `ast`, or regex over source files) is used in `tests/test_proposal_lane_teardown.py`.
  - Observed evidence:
    ```text
    $ TMPDIR="$PWD/.aw/state/pytest-tmp" python3 -m pytest tests/test_proposal_lane_teardown.py -v
    ============================= test session starts ==============================
    Using --randomly-seed=2667529875
    6 workers [21 items]
    .....................                                                    [100%]
    ============================= 21 passed in 54.02s ==============================

    source_inspect_imports: []
    ```
    Verified `tests/test_proposal_lane_teardown.py` uses zero `inspect`, `ast`, or regex source-inspection checks.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py` (0 issues), `python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_run_proposal_channel.py tests/test_backlog_log_format.py tests/test_superseded_lane_teardown.py tests/test_lane_retention_amended_r55.py tests/test_lane_submission_retention_narrowing.py -v` (0 failures), the pass summary line of bare `python3 -m pytest`, `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the path-scoped `aw commit 22beh-pev51` commit hash.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/lane_containment.py
    Success: no issues found in 2 source files

    $ TMPDIR="$PWD/.aw/state/pytest-tmp" python3 -m pytest tests/test_proposal_lane_teardown.py tests/test_run_proposal_channel.py tests/test_backlog_log_format.py tests/test_superseded_lane_teardown.py tests/test_lane_retention_amended_r55.py tests/test_lane_submission_retention_narrowing.py -v
    Using --randomly-seed=2112513426
    6 workers [117 items]
    ======================= 117 passed in 102.85s (0:01:42) ========================

    $ TMPDIR=/var/tmp aw suite
    4459 passed, 1 skipped, 11 warnings in 173.09s (0:02:53)

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11913,"findings":0,"evidence":["leak-scan"],"next":null}

    $ TMPDIR=/var/tmp aw commit 22beh-pev51 -m "Tear down clean proposal-stopped lanes when commits were promoted to main" -- agent_workflows/runner_shared.py agent_workflows/lane_containment.py tests/test_proposal_lane_teardown.py
    aw commit: committed 3 path(s): 51ed76691d2809aef8e0ccdc0f0708da8331cec3

    $ git status --short
    (clean working tree after scoped code/test commit)
    ```
    Note: `/tmp` (tmpfs) on the host was at 100% inode utilization (1048562/1048576 used), so test and commit runs set `TMPDIR=/var/tmp` (or a cleaned-up scratch dir during early targeted runs) to run the exact unmodified pytest and `aw suite` commands without `Errno 28`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution preconditions and contract:

- **Review and approval:** This plan must be reviewed (`/plan-review`), have all blocking open questions resolved (none exist), and be explicitly approved by a human (`aw ipd set approved 22beh-pev51 --by-human`) before execution begins.
- **Isolation and begin:** Work in an isolated git worktree rather than editing `main` directly, run `aw ipd begin 22beh-pev51 --actor <actor>` before editing any scoped file, and perform `E-01` through `E-05` in order.
- **Scope fence:** Declared `Scope-Paths` govern the expected write set. If execution requires modifying an undeclared path or leaving a declared path unmodified, make the needed change and justify it explicitly at finalize time (`--scope-reason` per out-of-scope path and `--scope-ack` per unmodified declared path). Stop only for a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols.
- **Shared checkout safety:** Never revert, stage, commit, discard, or clean up uncommitted changes or untracked files created by another agent or human.
- **Verification honesty (HARD MUST):** Collect pasted verification evidence for `V-01` through `V-05` in a separate validation pass. You MUST paste the actual observed command and test runner output into each `Observed evidence:` field; never paraphrase, summarize from memory, or fabricate passing results, and write behavioral tests only (no source-code inspection).
- **Commits and push policy:** Commit only paths you modified for this task via `aw commit 22beh-pev51 -- <paths>`. Never push, tag, or release.
- **Lifecycle finalization (conditional ownership):** The terminal transition to `.aw/records/plans/executed/` is a post-gate transaction, never an `E-*` checklist item and never a hand-rolled `git mv`. When executing inside an `aw` runner lane where the driver owns finalization, stop after committing scoped work and recording pasted `V-*` evidence so the driver runs finalize and integration; when executing standalone (or when the lane's self-finalize instruction explicitly directs you to finalize), complete the transition via `aw ipd finalize 22beh-pev51 --actor <actor> -m "<summary>" --apply`.
