# IPD: Refresh m0001 terminal commit marker on non-record hook retry

- Date: 2026-12-01
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261201T214211Z-960006`) proved that `aw migrate metadata --apply` (`m0001`, specification `4sd62s`) passes step 6 verification cleanly on a full repository clone, but fails step 7 (`agent_workflows/migrations/m0001_metadata_v2.py::commit_staged`) on Attempt 2 with a `terminal_commit_marker.json` `tree_id` mismatch (backlog `kljpwc`). During step 3, `m0001` citation rewriting expands legacy `YYYYMMDD-HHMM-NN-` specification filenames by 9 characters (`YYYYMMDD-<id6>-NN-<id6>-`) inside 4 tracked Python test files (`tests/test_ipd_lint.py`, `tests/test_ipd_templates.py`, `tests/test_scope_paths_status_agnostic.py`, and `tests/test_v_item_evidence_durability.py`), pushing lines past `ruff-format` v0.4.4's 88-character limit. On Attempt 1, `ruff-format` reformats those 4 non-record files after step 4a has already recorded `tree_id` in `terminal_commit_marker.json`. `agent_workflows/commit_lock.py::commit_isolated` re-stages the 4 files and retries Attempt 2 without refreshing the marker, so `ipd-executed-transition-gate` and `ipd-status-untooled-gate` reject Attempt 2 on `tree_id` mismatch.
- Scope: Add an optional `on_retry_restaged` callback parameter to `agent_workflows/commit_lock.py::commit_isolated` (capturing the pre-hook staged `pre_tree` SHA before Attempt 1, invoking the callback after re-staging hook-rewritten paths and confirming a non-empty staged diff right before Attempt 2, and converting callback exceptions to `ISO_ERROR`), and thread it through `agent_workflows/git_commit_helper.py::offer_commit` guarded by `_accepts_kwarg`. Wire a fail-closed marker refresh callback in `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` that refreshes `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` from `git -C <wt> write-tree` if and only if an active valid `m0001` marker already matches `pre_tree` and every hook-rewritten path lies strictly outside `records_root` (and inside `repo_path`, with no symlink escapes), restoring the prior marker atomically if Attempt 2 still fails. Add behavioral regression tests in `tests/test_m0001_marker_retry.py` built on real `m0001_metadata_v2.run(..., apply=True, commit=False)` cutover staging so the module passes unchanged on both `main` and the switched schema-2 tree, commit the `main` changes after pre-commit-cache `ruff 0.4.4` verification before reconciling the end-of-file (EOF) hunk offset in `.aw/system/cutover/metastore-code.cutover.patch`, and verify all targeted, patch-guard, and core tests.
- Scope-Paths: .aw/records/plans/pending/20261201-metastore-346-9ho69g-refresh-m0001-terminal-commit-marker-on-non-record-hook-retr.ipd.md, agent_workflows/commit_lock.py, agent_workflows/git_commit_helper.py, agent_workflows/migrations/m0001_metadata_v2.py, tests/test_m0001_marker_retry.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:3xpxrk
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Refresh m0001 terminal_commit_marker tree_id on commit_isolated retry when mutating hooks rewrite only non-record files
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: kljpwc
- Blocks-Release: next
- Set: metastore
- Order: 346
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 9ho69g

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-02 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 9ho69g verified (set metastore, attempt 1).
- 2026-12-02 approved (aw set): status set to approved
- 2026-12-02 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-12-02 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005 FIXED
- 2026-12-02 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 run-20261201T214211Z-960006 findings
- 2026-12-02 draft (antigravity/gemini): created.

## Goal

Allow the single `m0001` cutover commit to succeed on Attempt 2 when a mutating pre-commit hook (such as `ruff-format` v0.4.4) reformats only non-record files outside `records_root`, while preserving fail-closed rejection whenever any hook mutates a file under `records_root`, whenever no valid active `m0001` marker exists, or whenever the staged tree changed after step 4a.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: callback hook in `commit_isolated` and `offer_commit`

- [x] E-01 Add an optional keyword parameter `on_retry_restaged: Optional[Callable[[Path, Tuple[str, ...], str], None]] = None` to `agent_workflows/commit_lock.py::commit_isolated` and `agent_workflows/git_commit_helper.py::offer_commit`:
  1. In `agent_workflows/commit_lock.py::commit_isolated`, when `on_retry_restaged is not None`, capture `pre_tree` via `_git(wt, ["write-tree"])` immediately after initial `git add -- *rel` and the non-empty staged check (before Attempt 1; use `""` if `write-tree` exits non-zero or returns empty output so callers fail closed).
  2. After `readd` is staged (`git add -- *readd`) and the non-empty staged-diff check (`git diff --cached --name-only`) succeeds, and immediately before the Attempt 2 `git commit` call, invoke `on_retry_restaged(wt, hook_fixed, pre_tree)` when `on_retry_restaged is not None`, wrapped in `try ... except Exception as exc:` returning `IsolatedCommitResult(ISO_ERROR, None, f"on_retry_restaged callback failed: {exc}", hook_fixed)` so exceptions never escape `commit_isolated` or skip `offer_commit`'s index reset.
  3. In `agent_workflows/git_commit_helper.py::offer_commit`, build a `kwargs` dictionary inside `_call_commit_isolated` so `on_retry_restaged=on_retry_restaged` is forwarded whenever `on_retry_restaged is not None` and `_accepts_kwarg(_lock.commit_isolated, "on_retry_restaged")` is true, independently of `_accepts_kwarg(_lock.commit_isolated, "model")` (preserving compatibility with existing test doubles that stub `commit_isolated`).
  4. Keep behavior unchanged for all callers that omit `on_retry_restaged` (zero extra `git write-tree` subprocesses when `on_retry_restaged is None`).
  - Depends on: none
  - Expected outcome: `agent_workflows/commit_lock.py::commit_isolated` captures `pre_tree` before Attempt 1 when a callback is supplied, invokes `on_retry_restaged(wt, hook_fixed, pre_tree)` once right before Attempt 2 whenever mutating hooks rewrote staged paths and left a non-empty staged diff, converts callback exceptions into `ISO_ERROR`, and `agent_workflows/git_commit_helper.py::offer_commit` forwards the callback without breaking minimal `commit_isolated` stubs.
  - Execution state: performed

### Task group 2: fail-closed non-record marker refresh in `m0001_metadata_v2`

- [x] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py` to refresh the `m0001` terminal commit marker on retry strictly for non-record hook rewrites over an attested pre-hook tree:
  1. Extend `agent_workflows/migrations/m0001_metadata_v2.py::_step_4a_write_marker(repo: Union[str, Path], journal_dir: Union[str, Path], *, tree_repo: Optional[Union[str, Path]] = None) -> Path` so `git write-tree` runs against `Path(tree_repo)` when provided (defaulting to `repo_path`), while `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` continue to be written in `journal_dir` bound to `repo_path`.
  2. Add a helper `_is_path_outside_records(repo_path: Path, records_root: Path, rel_path: str, *, wt: Optional[Path] = None) -> bool` that returns `False` whenever `rel_path` is empty or whitespace, contains NUL bytes, is an absolute or Windows drive-prefixed path, contains `..` segments, is a symlink at `repo_path / rel_path` or (when `wt` is given) `wt / rel_path`, resolves outside `repo_path.resolve()`, or resolves inside `records_root.resolve()` (`is_relative_to`). When `records_root.resolve()` lies inside `repo_path.resolve()`, also verify lexically against the normalized POSIX relative records root; when `records_root` is an external companion backend outside `repo_path` (specification `4sd62s` 5.2a(3)), skip only the lexical check rather than raising `ValueError`.
  3. In `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged`, read the existing active marker from `journal_dir` before calling `agent_workflows/git_commit_helper.py::offer_commit` (via `agent_workflows/hooks/executed_transition_gate.py::_read_m0001_marker(journal_dir)` or an equivalent read-only validation requiring `not invalid`, `marker is not None`, `marker.get("migration_id") == "m0001"`, and non-empty `expected_tree = str(marker.get("tree_id") or "").strip()`), and snapshot the prior `terminal_commit_marker.json` bytes (if present) and `journal.json["terminal_commit_marker"]` entry. Collect every records root to guard (`records_root` from `_journal_dir_for(repo_path)`, plus `Path(tx_data["records_root"])` if present and distinct).
  4. Pass an `on_retry_restaged(wt, hook_fixed, pre_tree)` callback to `agent_workflows/git_commit_helper.py::offer_commit` only when an active valid `m0001` marker exists. Inside the callback, call `_step_4a_write_marker(repo_path, journal_dir, tree_repo=wt)` if and only if `bool(pre_tree) and pre_tree == expected_tree`, `bool(hook_fixed)`, and every `r` in `hook_fixed` satisfies `_is_path_outside_records(repo_path, rec_root, r, wt=wt)` for every guarded records root; otherwise leave the Attempt-1 marker untouched so pre-commit gates fail closed on Attempt 2 with a `tree_id` mismatch.
  5. If the callback refreshed the marker and `offer_commit` returns a status other than `STATUS_COMMITTED` and `STATUS_NOTHING_TO_COMMIT` (such as `STATUS_ERROR`), restore the snapshotted prior `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` atomically so `journal_dir` stays consistent with `repo_path` and `commit_staged` remains idempotent.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` refreshes `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` from `wt`'s staged index before Attempt 2 if and only if an active `m0001` marker matched `pre_tree` and every hook-modified path lies strictly outside `records_root` and inside `repo_path`; leaves the Attempt-1 `tree_id` untouched (failing closed) on record-root rewrites, missing markers, or post-step-4a tampering; and restores the prior marker if Attempt 2 fails.
  - Execution state: performed

### Task group 3: behavioral tests and `main` commit before patch rebase

- [x] E-03 Add a new core behavioral test module `tests/test_m0001_marker_retry.py` (marked `pytestmark = pytest.mark.core`, exercising real git repositories and hooks without inspecting production source):
  1. **Non-record hook rewrite succeeds on Attempt 2:** build a small legacy repository containing a legacy executed plan, a legacy `not-executed` plan lacking a terminal history line (to engage `ipd-status-untooled-gate`), and a tracked Python file outside `.aw/records/`, run `agent_workflows/migrations/m0001_metadata_v2.py::run(repo, apply=True, commit=False, ...)` (mirroring `tests/test_m0001_roundtrip.py` so the staged tree holds real v2 front matter, `.aw/records/meta/<id6>.jsonl` logs, `metadata_schema: 2`, and `terminal_commit_marker.json`, working identically on both `main` and the switched schema-2 tree), install a pre-commit hook that mutates the Python file on Attempt 1 (exiting 1) and runs `ipd-executed-gate` and `ipd-status-untooled-gate` on every attempt, call `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged`, and assert `outcome.status == STATUS_COMMITTED`, the rewritten Python file appears in `outcome.hook_fixed`, the committed blob holds the hook-formatted bytes, and `terminal_commit_marker.json` is cleaned up afterward.
  2. **Record-path hook rewrite fails closed on Attempt 2:** using the same real `m0001` staged setup, install a pre-commit hook that mutates a staged file under `.aw/records/` on Attempt 1 (exiting 1) and runs the gate checks, call `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged`, and assert `outcome.status == STATUS_ERROR`, Attempt 2 is rejected with a `tree_id` mismatch, and no commit lands on `HEAD`.
  3. **Missing or post-step-4a tampered marker fails closed on Attempt 2:** using the same real `m0001` staged setup with a non-record Python hook rewrite on Attempt 1, verify both (a) deleting `terminal_commit_marker.json` and clearing `journal.json["terminal_commit_marker"]` before `commit_staged` and (b) modifying a staged file under `.aw/records/` on disk after step 4a (`pre_tree != expected_tree`) fail closed with `outcome.status == STATUS_ERROR`, never mint or overwrite the marker, and land no commit on `HEAD`.
  4. **Failed Attempt 2 restores prior marker:** verify that when a non-record hook rewrite refreshes the marker on Attempt 1 and a subsequent hook rejects Attempt 2, `commit_staged` returns `STATUS_ERROR` and restores the pre-retry `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` `tree_id`.
  5. **Boundary helper and direct `commit_isolated` / `offer_commit` contracts:** verify `_is_path_outside_records` rejects empty paths, NUL bytes, absolute paths, `..` traversal, symlinks pointing inside `records_root`, and paths inside `records_root`, and handles an external companion `records_root` outside `repo_path`; verify `commit_isolated` does not invoke `on_retry_restaged` when Attempt 1 succeeds or fails with zero hook rewrites, invokes it once with `(wt, hook_fixed, pre_tree)` when a hook rewrites a staged file, and returns `ISO_ERROR` cleanly when `on_retry_restaged` raises; and verify `offer_commit` forwards `on_retry_restaged` while remaining compatible with a minimal `commit_isolated` stub omitting both `model` and `on_retry_restaged`.
  6. Run `ruff 0.4.4` (from the pre-commit cache binary matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3`) `check`, `check --select F811 --target-version py312`, and `format --check` on the four modified/new Python files (all exit 0), run `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py` (0 failed), and commit the four `main` files via `aw commit 9ho69g -- agent_workflows/commit_lock.py agent_workflows/git_commit_helper.py agent_workflows/migrations/m0001_metadata_v2.py tests/test_m0001_marker_retry.py` so `HEAD` holds E-01 through E-03 before E-04 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing marker, roundtrip, commit-lock, and commit-helper tests pass on `main`, pre-commit-cache `ruff 0.4.4` reports zero lint or format findings, and the four `main` files are committed to `HEAD`.
  - Execution state: performed

### Task group 4: reconcile cutover code patch EOF hunk and run full validation

- [x] E-04 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against the new `HEAD` (since `agent_workflows/migrations/m0001_metadata_v2.py` carries an EOF append hunk in the code patch):
  1. Create a scratch worktree `git worktree add --detach .aw/state/9ho69g/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` with `git apply --index`, and record `BASE=$(git write-tree)`.
  2. Apply `.aw/system/cutover/metastore-code.cutover.patch` with `git apply --index` (reconciling the line-number offset at the EOF append of `agent_workflows/migrations/m0001_metadata_v2.py` if needed), verify pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, and `format --check`, not venv `ruff 0.16.3`) passes with zero rewrites on the scratch tree's `agent_workflows/commit_lock.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, and `tests/test_m0001_marker_retry.py`, and run `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py` inside scratch (all passing unchanged on the switched schema-2 tree).
  3. Stage all scratch changes (`git -C .aw/state/9ho69g/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/9ho69g/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, verify `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` and the patch header list confirm only `agent_workflows/migrations/m0001_metadata_v2.py`'s EOF hunk offset changed (no unintended hunks added for `commit_lock.py`, `git_commit_helper.py`, or `tests/test_m0001_marker_retry.py`), and remove the scratch worktree via `git worktree remove --force .aw/state/9ho69g/scratch`.
  - Depends on: E-03
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly with zero offset fuzz on top of `HEAD` plus `.aw/system/cutover/metastore-docs.cutover.patch`, adds no unintended file hunks, `tests/test_m0001_marker_retry.py` passes unchanged on the switched schema-2 tree, and `.aw/state/9ho69g/scratch` is removed.
  - Execution state: performed

- [x] E-05 Run `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted unit tests, both cutover patch guard suites, and the bare core test suite exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/commit_lock.py::commit_isolated` snapshots `HEAD` into a detached private worktree `wt`, copies `paths` into `wt`, hashes each path after `git add`, runs `git commit`, and on hook-induced rewrites (`hook_fixed`) stages `readd` and retries `git commit` once. Pre-commit hooks run inside `wt`, so Attempt 2's staged `git write-tree` must be computed with `git -C wt write-tree`, while `agent_workflows/hooks/executed_transition_gate.py::_candidate_state_durable_dirs` resolves `terminal_commit_marker.json` back to the primary checkout's `journal_dir`.
- `agent_workflows/git_commit_helper.py::offer_commit` wraps `_lock.commit_isolated` in `_call_commit_isolated` and uses `_accepts_kwarg(_lock.commit_isolated, ...)` so tests that monkeypatch `commit_isolated` with a minimal stub (such as `tests/test_contention_wait.py`) do not break on new optional keyword arguments.
- `agent_workflows/migrations/m0001_metadata_v2.py::_journal_dir_for` already returns `(journal_dir, records_root)`, and `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` currently discards `_records_root`.
- `.aw/system/cutover/metastore-code.cutover.patch` does not modify `agent_workflows/commit_lock.py` or `agent_workflows/git_commit_helper.py`, and appends the legacy loader at the EOF of `agent_workflows/migrations/m0001_metadata_v2.py`. Placing the new tests in `tests/test_m0001_marker_retry.py` and staging cutover fixtures via `agent_workflows/migrations/m0001_metadata_v2.py::run(..., apply=True, commit=False)` (mirroring `tests/test_m0001_roundtrip.py`) avoids touching `tests/test_m0001_gate_marker.py` and lets the new test module pass unchanged on both `main` and the switched schema-2 tree.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached under the local pre-commit cache, distinct from venv `ruff 0.16.3` on `PATH`), and `.github/workflows/tests.yml` also runs `ruff check --select F811 --target-version py312`. Any new or edited Python files must pass `ruff 0.4.4` check, `F811` check, and format without rewrites.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261201T214211Z-960006` (`02-5qyba0.json`, backlog `kljpwc`) | `m0001` step-3 citation rewriting expanded legacy `YYYYMMDD-HHMM-NN-` specification filenames by 9 characters in 4 Python test files (`tests/test_ipd_lint.py`, `tests/test_ipd_templates.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_v_item_evidence_durability.py`), causing `ruff-format` v0.4.4 to reformat those 4 lines on Attempt 1 after step 4a had already written `terminal_commit_marker.json`. |
| F-02 | `agent_workflows/commit_lock.py::commit_isolated` and `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` | `commit_isolated` re-stages `hook_fixed` files and retries Attempt 2 with no callback to refresh `terminal_commit_marker.json["tree_id"]`, so Attempt 2 fails closed in `ipd-executed-transition-gate` and `ipd-status-untooled-gate` even when hooks touched only non-record files outside `.aw/records/`. |

## Proposed changes (ordered, validatable)

1. E-01: Add optional `on_retry_restaged(wt, hook_fixed, pre_tree)` callback to `agent_workflows/commit_lock.py::commit_isolated` (with `pre_tree` capture before Attempt 1 and `ISO_ERROR` exception handling) and thread it through `agent_workflows/git_commit_helper.py::offer_commit`.
2. E-02: Extend `agent_workflows/migrations/m0001_metadata_v2.py::_step_4a_write_marker` with `tree_repo`, add `_is_path_outside_records` (with symlink, repo-containment, and companion-records guards), and pass the fail-closed refresh callback in `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` gated on `pre_tree == expected_tree` with atomic prior-marker restore on Attempt-2 failure.
3. E-03: Add behavioral tests in `tests/test_m0001_marker_retry.py` using real `m0001_metadata_v2.run(..., apply=True, commit=False)` fixtures, verify pre-commit-cache `ruff 0.4.4` and targeted tests on `main`, and commit the four `main` files to `HEAD`.
4. E-04: Reconcile and regenerate `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/9ho69g/scratch` on top of `HEAD` plus `.aw/system/cutover/metastore-docs.cutover.patch`, verifying pre-commit-cache `ruff 0.4.4`, clean EOF-only patch diff, and switched-tree `tests/test_m0001_marker_retry.py`.
5. E-05: Run targeted suites, both cutover patch guard suites, and bare core `pytest`.

```mermaid
flowchart TD
    A["Capture pre_tree via git -C wt write-tree and run Attempt 1 git commit in wt"] --> B{"Commit succeeded?"}
    B -->|Yes| Z["Advance branch via compare-and-swap (CAS) and clean marker"]
    B -->|No| C{"Mutating hooks rewrote staged paths?"}
    C -->|No| F["Fail closed: ISO_HOOK_REJECTED"]
    C -->|Yes| D["Re-stage hook_fixed in wt and check non-empty diff"]
    D --> E{"Active m0001 marker matches pre_tree AND every hook_fixed path outside records_root?"}
    E -->|Yes| G["Refresh terminal_commit_marker tree_id from git -C wt write-tree"]
    E -->|No| H["Keep Attempt-1 marker unchanged"]
    G --> G1{"Callback raised exception?"}
    G1 -->|Yes| FE["Return ISO_ERROR and restore prior marker"]
    G1 -->|No| I["Attempt 2: git commit in wt"]
    H --> I
    I -->|Pass| Z
    I -->|Fail| R["Fail closed: ISO_HOOK_REJECTED and restore prior marker if refreshed"]
```

## Deferred / out of scope (with reason)

- Converting `tests/test_show_history_renamed_citations.py` to log format in `.aw/system/cutover/metastore-code.cutover.patch` (Order 347, `696d5y`, backlog `g3ovsb`).
  - Carrier: 696d5y
- Updating retired `INDEX.md` allowlist fixture in `tests/test_agents_block_target_neutral.py` inside `.aw/system/cutover/metastore-code.cutover.patch` (Order 348, `4xjdl3`, backlog `owalp5`).
  - Carrier: 4xjdl3
- Full clone cutover rehearsal verifying all hooks and test tiers end to end (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Touches only the retry callback plumbing, `m0001` marker refresh and restore guards, dedicated behavioral tests, and the EOF offset rebase of `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Covers pre-hook `pre_tree` attestation, non-record hook rewrites (Attempt 2 pass), record-root hook rewrites (Attempt 2 fail-closed), missing or post-step-4a tampered markers (fail-closed), symlink and companion-records path checks, callback exception and Attempt-2 failure marker restoration, stub backward compatibility, and cutover code-patch rebase.

## Required tests / validation

- On `main` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) on the four modified/new Python files plus `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py`
- Inside `.aw/state/9ho69g/scratch` (E-04): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) on the four modified/new Python files plus `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py`
- Final validation (E-05): `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Preserves specification `4sd62s` section 5.2 step 4a and step 7 fail-closed single-commit marker invariants for both post-step-4a tampering (`pre_tree == expected_tree`) and all `.aw/records/` paths while allowing non-record code-formatting hook retries during step 7.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/commit_lock.py agent_workflows/git_commit_helper.py` showing `on_retry_restaged` added to `commit_isolated` (capturing `pre_tree` before Attempt 1 only when provided, invoking `on_retry_restaged(wt, hook_fixed, pre_tree)` after `readd` and the non-empty staged check before Attempt 2 `git commit`, and returning `ISO_ERROR` on callback exception) and threaded through `offer_commit` via `_call_commit_isolated` guarded by `_accepts_kwarg`.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/commit_lock.py b/agent_workflows/commit_lock.py
    index 454b82bd6..e86f8a972 100644
    --- a/agent_workflows/commit_lock.py
    +++ b/agent_workflows/commit_lock.py
    @@ -55,7 +55,7 @@ import sys
     import tempfile
     import time
     from pathlib import Path
    -from typing import Any, Callable, Dict, Iterator, NamedTuple, Optional
    +from typing import Any, Callable, Dict, Iterator, NamedTuple, Optional, Tuple
    @@ -241,6 +241,7 @@ def commit_isolated(
         runner: Optional[str] = None,
         run_id: Optional[str] = None,
         item_id6: Optional[str] = None,
    +    on_retry_restaged: Optional[Callable[[Path, Tuple[str, ...], str], None]] = None,
     ) -> IsolatedCommitResult:
    @@ -392,6 +393,12 @@ def commit_isolated(
                     ISO_NOTHING, None, "requested paths have no staged changes"
                 )

    +        pre_tree = ""
    +        if on_retry_restaged is not None:
    +            rc_wt, tree_out, _e_wt = _git(wt, ["write-tree"])
    +            if rc_wt == 0 and tree_out.strip():
    +                pre_tree = tree_out.strip()
    +
    @@ -465,6 +472,16 @@ def commit_isolated(
                         ),
                         hook_fixed,
                     )
    +            if rc == 0 and on_retry_restaged is not None:
    +                try:
    +                    on_retry_restaged(wt, hook_fixed, pre_tree)
    +                except Exception as exc:
    +                    return IsolatedCommitResult(
    +                        ISO_ERROR,
    +                        None,
    +                        f"on_retry_restaged callback failed: {exc}",
    +                        hook_fixed,
    +                    )
                 rc, out, err = _gch.call_git_with_env(
                     _git, wt, ["commit", "-m", commit_message, "--", *rel], ident.env
                 )
    diff --git a/agent_workflows/git_commit_helper.py b/agent_workflows/git_commit_helper.py
    index fb98b9a72..a7c64d64d 100644
    --- a/agent_workflows/git_commit_helper.py
    +++ b/agent_workflows/git_commit_helper.py
    @@ -38,7 +38,17 @@ import re
    -from typing import Any, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple
    +from typing import (
    +    Any,
    +    Callable,
    +    Dict,
    +    List,
    +    Mapping,
    +    NamedTuple,
    +    Optional,
    +    Sequence,
    +    Tuple,
    +)
    @@ -1052,6 +1062,7 @@ def offer_commit(
         runner: Optional[str] = None,
         run_id: Optional[str] = None,
         item_id6: Optional[str] = None,
    +    on_retry_restaged: Optional[Callable[[Path, Tuple[str, ...], str], None]] = None,
     ) -> CommitOutcome:
    @@ -1349,19 +1360,19 @@ def offer_commit(
                 def _call_commit_isolated() -> Any:
    +                kwargs: Dict[str, Any] = {"message": full_message}
                     if _accepts_kwarg(_lock.commit_isolated, "model"):
    -                    return _lock.commit_isolated(
    -                        repo_root,
    -                        our_staged,
    -                        message=full_message,
    +                    kwargs.update(
                             model=model,
                             runner=runner,
                             run_id=run_id,
                             item_id6=item_id6,
                         )
    -                return _lock.commit_isolated(
    -                    repo_root, our_staged, message=full_message
    -                )
    +                if on_retry_restaged is not None and _accepts_kwarg(
    +                    _lock.commit_isolated, "on_retry_restaged"
    +                ):
    +                    kwargs["on_retry_restaged"] = on_retry_restaged
    +                return _lock.commit_isolated(repo_root, our_staged, **kwargs)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` showing `_step_4a_write_marker(..., tree_repo=...)`, `_is_path_outside_records` (including symlink, repo-containment, traversal, and external companion `records_root` handling), and the `on_retry_restaged` callback in `commit_staged` that checks an active `m0001` marker plus `pre_tree == expected_tree` and non-record `hook_fixed` paths before refreshing, and restores the prior marker atomically when Attempt 2 fails.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/migrations/m0001_metadata_v2.py b/agent_workflows/migrations/m0001_metadata_v2.py
    index d01ef1816..64bfb9e8e 100644
    --- a/agent_workflows/migrations/m0001_metadata_v2.py
    +++ b/agent_workflows/migrations/m0001_metadata_v2.py
    @@ -15,8 +15,19 @@ import shutil
    -from pathlib import Path
    -from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple, Union
    +from pathlib import Path, PureWindowsPath
    +from typing import (
    +    Any,
    +    Callable,
    +    Dict,
    +    List,
    +    Mapping,
    +    Optional,
    +    Sequence,
    +    Set,
    +    Tuple,
    +    Union,
    +)
    @@ -1329,13 +1340,17 @@ def _unstage_migration_paths(repo_path: Path, paths: Sequence[str]) -> None:
     def _step_4a_write_marker(
    -    repo: Union[str, Path], journal_dir: Union[str, Path]
    +    repo: Union[str, Path],
    +    journal_dir: Union[str, Path],
    +    *,
    +    tree_repo: Optional[Union[str, Path]] = None,
     ) -> Path:
         repo_path = Path(repo)
    +    tree_path = Path(tree_repo) if tree_repo is not None else repo_path
         jdir = Path(journal_dir)
         proc = subprocess.run(
    -        ["git", "-C", str(repo_path), "write-tree"],
    +        ["git", "-C", str(tree_path), "write-tree"],
    @@ -1453,6 +1468,116 @@ def _apply_step6_stamp(
    +def _is_path_outside_records(
    +    repo_path: Path,
    +    records_root: Path,
    +    rel_path: str,
    +    *,
    +    wt: Optional[Path] = None,
    +) -> bool:
    +    """Return True iff ``rel_path`` is a safe repo-relative path strictly outside ``records_root``."""
    +    if not isinstance(rel_path, str) or not rel_path or not rel_path.strip():
    +        return False
    +    if "\x00" in rel_path:
    +        return False
    +    if rel_path.startswith(("/", "\\")):
    +        return False
    +    if (
    +        Path(rel_path).is_absolute()
    +        or PureWindowsPath(rel_path).is_absolute()
    +        or bool(PureWindowsPath(rel_path).drive)
    +    ):
    +        return False
    +    norm_str = rel_path.replace("\\", "/")
    +    raw_parts = norm_str.split("/")
    +    if ".." in raw_parts:
    +        return False
    +    parts = [part for part in raw_parts if part and part != "."]
    +    if not parts:
    +        return False
    +    # Symlink checks along repo_path and wt, resolve() containment checks against repo_res/wt_res/rec_res,
    +    # and lexical check when rec_res.is_relative_to(repo_res) (skipped for external companion records_root).
    +
    +def _restore_marker_snapshot(...) -> None:
    +    # Atomically restores terminal_commit_marker.json via _write_bytes_atomic and journal.json via mgr._save_transaction.
    @@ -1460,8 +1585,10 @@ def commit_staged(
    +    from agent_workflows.hooks import executed_transition_gate
    +    ...
    +    guarded_records_roots: List[Path] = [records_root] # + distinct tx_data["records_root"]
    +    marker, marker_invalid = executed_transition_gate._read_m0001_marker(journal_dir)
    +    # Snapshot prior_marker_bytes and prior_journal_marker; build _refresh_marker_on_retry gated on
    +    # expected_tree, pre_tree == expected_tree, hook_fixed non-empty, and _is_path_outside_records for all guarded roots.
    +    # On non-committed/non-nothing status when marker_refreshed, call _restore_marker_snapshot(...).
    ```
    Full 205-line diff committed in `7fd75faab16bc5d18b89c26d807f3c7fe81ca998`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (exit 0), `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py -v` output (0 failed) covering non-record Attempt-2 commit success, record-path Attempt-2 fail-closed rejection, missing/tampered marker fail-closed rejection, Attempt-2 failure marker restoration, `_is_path_outside_records` boundary cases, and direct `commit_isolated`/`offer_commit` callback and stub behavior, plus the intermediate `aw commit 9ho69g` output and `git log -1 --stat`.
  - Observed evidence:
    ```text
    ruff 0.4.4
    All checks passed!
    All checks passed!
    4 files already formatted

    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=325991685
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    6 workers [73 items]
    ........................................................................ [ 98%]
    .                                                                        [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 73 passed in 6.13s ==============================

    aw commit: committed 4 path(s): 7fd75faab16bc5d18b89c26d807f3c7fe81ca998
    commit 7fd75faab16bc5d18b89c26d807f3c7fe81ca998 (HEAD -> aw/lane/9ho69g)
        fix(m0001): refresh terminal_commit_marker on non-record hook retry (9ho69g)
        AW-Run: run-20261202T040135Z-2014281
        AW-Item: 9ho69g
        AW-Runner: aw agy run
     agent_workflows/commit_lock.py                  |  19 +-
     agent_workflows/git_commit_helper.py            |  27 +-
     agent_workflows/migrations/m0001_metadata_v2.py | 205 +++++++-
     tests/test_m0001_marker_retry.py                | 639 ++++++++++++++++++++++++
     4 files changed, 876 insertions(+), 14 deletions(-)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `BASE`, pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (exit 0), scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py` output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` confirming only the `m0001_metadata_v2.py` EOF offset hunk changed, and `git worktree list` confirming `.aw/state/9ho69g/scratch` was removed.
  - Observed evidence:
    ```text
    BASE=efd52740cd993ba2839a8215c0e90aabb82a2a78
    ruff 0.4.4
    All checks passed!
    All checks passed!
    4 files already formatted

    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=1032552106
    configfile: pyproject.toml
    plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
    collected 8 items
    tests/test_m0001_marker_retry.py ........                                [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 8 passed in 5.57s ===============================

     .aw/system/cutover/metastore-code.cutover.patch | 4 ++--
     1 file changed, 2 insertions(+), 2 deletions(-)
    diff --git a/.aw/system/cutover/metastore-code.cutover.patch b/.aw/system/cutover/metastore-code.cutover.patch
    index 235bd9758..b18909fbe 100644
    --- a/.aw/system/cutover/metastore-code.cutover.patch
    +++ b/.aw/system/cutover/metastore-code.cutover.patch
    @@ -12009,10 +12009,10 @@ index 26f05edf2..4f61ab960 100644
     diff --git a/agent_workflows/migrations/m0001_metadata_v2.py b/agent_workflows/migrations/m0001_metadata_v2.py
    -index d01ef1816..e757980c1 100644
    +index 64bfb9e8e..44375b9f4 100644
     --- a/agent_workflows/migrations/m0001_metadata_v2.py
     +++ b/agent_workflows/migrations/m0001_metadata_v2.py
    -@@ -2654,3 +2654,579 @@ def rollback(repo: Union[str, Path]) -> Dict[str, Any]:
    +@@ -2849,3 +2849,579 @@ def rollback(repo: Union[str, Path]) -> Dict[str, Any]:

    git worktree list: only primary checkout [main] (5f03542a5) and lane [aw/lane/9ho69g] (7fd75faab) remain; .aw/state/9ho69g/scratch removed.
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the pytest summary output for `tests/test_m0001_marker_retry.py`, `tests/test_m0001_gate_marker.py`, `tests/test_m0001_roundtrip.py`, `tests/test_metastore_cutover_patch.py`, and `tests/test_metastore_cutover_code_patch.py` (0 failed), plus the bare core `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
    ```text
    # Targeted + cutover patch guards:
    python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    ..........................................                               [100%]
    42 passed in 7.29s

    # Full core suite (aw suite):
    3032 passed, 1 skipped, 11 warnings in 99.92s (0:01:39)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:3xpxrk` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/commit_lock.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, `tests/test_m0001_marker_retry.py`, and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform switched-tree verification strictly inside `.aw/state/9ho69g/scratch`, never modifying `.aw/system/cutover/metastore-docs.cutover.patch` or `tests/test_m0001_gate_marker.py` in the executing checkout. Never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 9ho69g -- <paths>` (intermediate commit of the four `main` files at the end of E-03, followed by the final commit of `.aw/system/cutover/metastore-code.cutover.patch` and this plan); never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
