# IPD: Refresh m0001 terminal commit marker on non-record hook retry

- Date: 2026-12-01
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261201T214211Z-960006`) proved that `aw migrate metadata --apply` (`m0001`, specification `4sd62s`) passes step 6 verification cleanly on the full repository clone, but fails step 7 (`agent_workflows/migrations/m0001_metadata_v2.py::commit_staged`) on Attempt 2 with a `terminal_commit_marker.json` `tree_id` mismatch (backlog `kljpwc`). During step 3, `m0001` citation rewriting expands legacy `YYYYMMDD-HHMM-NN-` specification filenames by 9 characters (`YYYYMMDD-<id6>-NN-<id6>-`) inside 4 tracked Python test files (`tests/test_ipd_lint.py`, `tests/test_ipd_templates.py`, `tests/test_scope_paths_status_agnostic.py`, and `tests/test_v_item_evidence_durability.py`), pushing lines over `ruff-format` v0.4.4's 88-character limit. On Attempt 1, `ruff-format` reformats those 4 non-record files after step 4a has already recorded `tree_id` in `terminal_commit_marker.json`; `agent_workflows/commit_lock.py::commit_isolated` re-stages the 4 files and retries Attempt 2 without refreshing the marker, causing `ipd-executed-transition-gate` and `ipd-status-untooled-gate` to reject Attempt 2 on `tree_id` mismatch.
- Scope: Add an optional `on_retry_restaged` callback parameter to `agent_workflows/commit_lock.py::commit_isolated` (invoked after re-staging hook-rewritten paths and confirming a non-empty staged diff, immediately before Attempt 2 `git commit`), thread it through `agent_workflows/git_commit_helper.py::offer_commit` (guarded by `_accepts_kwarg`), and wire a fail-closed marker refresh callback in `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` that refreshes `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` from `git -C <wt> write-tree` if and only if every hook-rewritten path lies strictly outside `records_root`. Add behavioral regression tests in `tests/test_m0001_marker_retry.py`, commit the `main` changes before reconciling the EOF hunk offset in `.aw/system/cutover/metastore-code.cutover.patch`, and verify all targeted, patch-guard, and core tests.
- Scope-Paths: .aw/records/plans/pending/20261201-metastore-346-9ho69g-refresh-m0001-terminal-commit-marker-on-non-record-hook-retr.ipd.md, agent_workflows/commit_lock.py, agent_workflows/git_commit_helper.py, agent_workflows/migrations/m0001_metadata_v2.py, tests/test_m0001_marker_retry.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:3xpxrk
- Status: to-review
- Review-Depth: standard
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

- 2026-12-02 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 run-20261201T214211Z-960006 findings
- 2026-12-02 draft (antigravity/gemini): created.

## Goal

Allow the single `m0001` cutover commit to succeed on Attempt 2 when a mutating pre-commit hook (such as `ruff-format` v0.4.4) reformats only non-record files outside `records_root`, while preserving fail-closed rejection whenever any hook mutates a file under `records_root`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: callback hook in `commit_isolated` and `offer_commit`

- [ ] E-01 Add an optional keyword parameter `on_retry_restaged: Optional[Callable[[Path, Tuple[str, ...]], None]] = None` to `agent_workflows/commit_lock.py::commit_isolated` and `agent_workflows/git_commit_helper.py::offer_commit`:
  1. In `agent_workflows/commit_lock.py::commit_isolated`, after `readd` is staged (`git add -- *readd`) and the non-empty staged-diff check (`git diff --cached --name-only`) succeeds, and immediately before the Attempt 2 `git commit` call, call `on_retry_restaged(wt, hook_fixed)` when `on_retry_restaged is not None`.
  2. In `agent_workflows/git_commit_helper.py::offer_commit`, pass `on_retry_restaged=on_retry_restaged` into `_lock.commit_isolated` inside `_call_commit_isolated` only when `on_retry_restaged is not None` and `_accepts_kwarg(_lock.commit_isolated, "on_retry_restaged")` is true (preserving compatibility with existing test doubles that stub `commit_isolated`).
  3. Keep behavior unchanged for all callers that omit `on_retry_restaged`.
  - Depends on: none
  - Expected outcome: `commit_isolated` invokes `on_retry_restaged(wt, hook_fixed)` once right before Attempt 2 whenever mutating hooks rewrote staged paths and left a non-empty staged diff, and `offer_commit` forwards the callback without breaking existing `commit_isolated` stubs.
  - Execution state: pending

### Task group 2: fail-closed non-record marker refresh in `m0001_metadata_v2`

- [ ] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py` to refresh the `m0001` terminal commit marker on retry strictly for non-record hook rewrites:
  1. Extend `_step_4a_write_marker(repo: Union[str, Path], journal_dir: Union[str, Path], *, tree_repo: Optional[Union[str, Path]] = None) -> Path` so `git write-tree` runs against `Path(tree_repo)` when provided (defaulting to `repo_path`), while `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` continue to be written in `journal_dir` bound to `repo_path`.
  2. Add a helper `_is_path_outside_records(repo_path: Path, records_root: Path, rel_path: str) -> bool` that returns `False` whenever `rel_path` resolves inside `records_root` (checked both via `(repo_path / rel_path).resolve().is_relative_to(records_root.resolve())` and lexically after normalizing POSIX path segments against `records_root` relative to `repo_path`, plus refusing empty or `..`-escaping paths).
  3. In `commit_staged`, pass an `on_retry_restaged` callback to `git_commit_helper.offer_commit` that checks `bool(hook_fixed)` and `all(_is_path_outside_records(repo_path, records_root, r) for r in hook_fixed)`: if true, call `_step_4a_write_marker(repo_path, journal_dir, tree_repo=wt)` to refresh `tree_id` from the isolated worktree's re-staged index; if false (any rewritten path lies inside `records_root`), do not refresh the marker so the pre-commit gates fail closed on Attempt 2 with the `tree_id` mismatch error.
  - Depends on: E-01
  - Expected outcome: `commit_staged` refreshes `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` from `wt`'s staged index before Attempt 2 when mutating hooks modify only non-record files, and leaves the Attempt-1 `tree_id` untouched (failing closed) if any modified file lies under `records_root`.
  - Execution state: pending

### Task group 3: behavioral tests and `main` commit before patch rebase

- [ ] E-03 Add a new core behavioral test module `tests/test_m0001_marker_retry.py` (marked `pytestmark = pytest.mark.core`, exercising real git repositories and hooks without inspecting production source):
  1. **Non-record hook rewrite succeeds on Attempt 2:** stage a valid `m0001` cutover including a tracked Python file outside `.aw/records/` alongside a migrated terminal-status plan under `.aw/records/plans/executed/`, install a pre-commit hook that mutates the Python file on Attempt 1 (exiting 1) and runs `ipd-executed-transition-gate` and `ipd-status-untooled-gate` on every attempt, call `m0001_metadata_v2.commit_staged`, and assert `outcome.status == STATUS_COMMITTED`, the rewritten Python file appears in `outcome.hook_fixed`, the committed blob holds the hook-formatted bytes, and `terminal_commit_marker.json` is cleaned up afterward.
  2. **Record-path hook rewrite fails closed on Attempt 2:** install a pre-commit hook that mutates a staged file under `.aw/records/` on Attempt 1 (exiting 1) and runs the gate checks, call `m0001_metadata_v2.commit_staged`, and assert `outcome.status == STATUS_ERROR`, Attempt 2 is rejected with a `tree_id` mismatch, and no commit lands on `HEAD`.
  3. **Direct `commit_isolated` callback contract:** verify `on_retry_restaged` is not called when Attempt 1 succeeds or fails with zero hook rewrites, and is called once with `(wt, hook_fixed)` when a hook rewrites a staged file.
  4. Run `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py` (0 failed), and commit the four `main` files via `aw commit 9ho69g -- agent_workflows/commit_lock.py agent_workflows/git_commit_helper.py agent_workflows/migrations/m0001_metadata_v2.py tests/test_m0001_marker_retry.py` so `HEAD` holds E-01 through E-03 before E-04 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01, E-02
  - Expected outcome: All new and existing marker, roundtrip, commit-lock, and commit-helper tests pass on `main`, and the four `main` files are committed to `HEAD`.
  - Execution state: pending

### Task group 4: reconcile cutover code patch EOF hunk and run full validation

- [ ] E-04 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against the new `HEAD` (since `agent_workflows/migrations/m0001_metadata_v2.py` carries an EOF append hunk in the code patch):
  1. Create a scratch worktree `git worktree add --detach .aw/state/9ho69g/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` with `git apply --index`, and record `BASE=$(git write-tree)`.
  2. Apply `.aw/system/cutover/metastore-code.cutover.patch` with `git apply --index` (reconciling the line-number offset at the EOF append of `agent_workflows/migrations/m0001_metadata_v2.py` if needed), verify `ruff 0.4.4` `check` and `format --check` pass on the scratch tree's `agent_workflows/commit_lock.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, and `tests/test_m0001_marker_retry.py`, and run `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py` inside scratch (all passing).
  3. Stage all scratch changes (`git -C .aw/state/9ho69g/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/9ho69g/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove the scratch worktree via `git worktree remove --force .aw/state/9ho69g/scratch`.
  - Depends on: E-03
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly with zero offset fuzz on top of `HEAD` + `.aw/system/cutover/metastore-docs.cutover.patch`, `tests/test_m0001_marker_retry.py` passes on the switched tree too, and `.aw/state/9ho69g/scratch` is removed.
  - Execution state: pending

- [ ] E-05 Run `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted unit tests, both cutover patch guard suites, and the bare core test suite exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/commit_lock.py::commit_isolated` snapshots `HEAD` into a detached private worktree `wt`, copies `paths` into `wt`, hashes each path after `git add`, runs `git commit`, and on hook-induced rewrites (`hook_fixed`) stages `readd` and retries `git commit` once. Pre-commit hooks run inside `wt`, so Attempt 2's staged `git write-tree` must be computed with `git -C wt write-tree`, while `_candidate_state_durable_dirs` in `agent_workflows/hooks/executed_transition_gate.py` resolves `terminal_commit_marker.json` back to the primary checkout's `journal_dir`.
- `agent_workflows/git_commit_helper.py::offer_commit` wraps `_lock.commit_isolated` in `_call_commit_isolated()` and uses `_accepts_kwarg(_lock.commit_isolated, ...)` so tests that monkeypatch `commit_isolated` with a minimal stub do not break on new optional keyword arguments.
- `agent_workflows/migrations/m0001_metadata_v2.py::_journal_dir_for` already returns `(journal_dir, records_root)`, and `commit_staged` currently discards `_records_root`.
- `.aw/system/cutover/metastore-code.cutover.patch` does not modify `agent_workflows/commit_lock.py` or `agent_workflows/git_commit_helper.py`, and appends the legacy loader at the EOF of `agent_workflows/migrations/m0001_metadata_v2.py`. Placing the new tests in `tests/test_m0001_marker_retry.py` avoids touching `tests/test_m0001_gate_marker.py` (which is patched by `metastore-code.cutover.patch`).
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4`; any new or edited Python files must pass `ruff 0.4.4` check and format without rewrites.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261201T214211Z-960006` (`02-5qyba0.json`, backlog `kljpwc`) | `m0001` step-3 citation rewriting expanded legacy `YYYYMMDD-HHMM-NN-` spec filenames by 9 characters in 4 Python test files (`tests/test_ipd_lint.py`, `tests/test_ipd_templates.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_v_item_evidence_durability.py`), causing `ruff-format` v0.4.4 to reformat those 4 lines on Attempt 1 after step 4a had already written `terminal_commit_marker.json`. |
| F-02 | `agent_workflows/commit_lock.py::commit_isolated` and `agent_workflows/migrations/m0001_metadata_v2.py::commit_staged` | `commit_isolated` re-stages `hook_fixed` files and retries Attempt 2 with no hook to refresh `terminal_commit_marker.json["tree_id"]`, so Attempt 2 fails closed in `ipd-executed-transition-gate` and `ipd-status-untooled-gate` even when hooks touched only non-record files outside `.aw/records/`. |

## Proposed changes (ordered, validatable)

1. E-01: Add optional `on_retry_restaged` callback to `agent_workflows/commit_lock.py::commit_isolated` and thread it through `agent_workflows/git_commit_helper.py::offer_commit`.
2. E-02: Extend `agent_workflows/migrations/m0001_metadata_v2.py::_step_4a_write_marker` with `tree_repo`, add `_is_path_outside_records`, and pass the fail-closed refresh callback in `commit_staged`.
3. E-03: Add behavioral tests in `tests/test_m0001_marker_retry.py`, verify on `main`, and commit the four `main` files to `HEAD`.
4. E-04: Reconcile and regenerate `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/9ho69g/scratch` on top of `HEAD` + `metastore-docs.cutover.patch`, verifying `ruff 0.4.4` and switched-tree `tests/test_m0001_marker_retry.py`.
5. E-05: Run targeted suites, both cutover patch guard suites, and bare core pytest.

```mermaid
flowchart TD
    A["Attempt 1: git commit in isolated worktree wt"] --> B{"Commit succeeded?"}
    B -->|Yes| Z["Advance branch via CAS and clean marker"]
    B -->|No| C{"Mutating hooks rewrote staged paths?"}
    C -->|No| F["Fail closed: ISO_HOOK_REJECTED"]
    C -->|Yes| D["Re-stage hook_fixed in wt and check non-empty diff"]
    D --> E{"Every path in hook_fixed outside records_root?"}
    E -->|Yes| G["Refresh terminal_commit_marker tree_id from git -C wt write-tree"]
    E -->|No| H["Keep Attempt-1 tree_id unchanged"]
    G --> I["Attempt 2: git commit in wt"]
    H --> I
    I -->|Pass| Z
    I -->|Fail| F
```

## Deferred / out of scope (with reason)

- Converting `tests/test_show_history_renamed_citations.py` to log format in `.aw/system/cutover/metastore-code.cutover.patch` (Order 347, `696d5y`, backlog `g3ovsb`).
  - Carrier: 696d5y
- Updating retired `INDEX.md` allowlist fixture in `tests/test_agents_block_target_neutral.py` inside `.aw/system/cutover/metastore-code.cutover.patch` (Order 348, `4xjdl3`, backlog `owalp5`).
  - Carrier: 4xjdl3
- Full clone cutover rehearsal verifying all hooks and test tiers end to end (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Touches only the retry callback plumbing, `m0001` marker refresh guard, dedicated behavioral tests, and the EOF offset rebase of `.aw/system/cutover/metastore-code.cutover.patch`.
- Under-scope: none. Covers non-record hook rewrites (Attempt 2 pass), record-root hook rewrites (Attempt 2 fail-closed), detached worktree `tree_id` computation, stub backward compatibility, and cutover code-patch rebase.

## Required tests / validation

- On `main` (E-03): `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py`
- Inside `.aw/state/9ho69g/scratch` (E-04): `ruff 0.4.4` `check` and `format --check` on the four modified/new Python files plus `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py`
- Final validation (E-05): `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Preserves spec `4sd62s` section 5.2 step 4a's fail-closed single-commit marker invariant for all `.aw/records/` paths while allowing non-record code-formatting hook retries during step 7.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/commit_lock.py agent_workflows/git_commit_helper.py` showing `on_retry_restaged` added to `commit_isolated` (called after `readd` and the non-empty staged check, before Attempt 2 `git commit`) and threaded through `offer_commit` guarded by `_accepts_kwarg`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` showing `_step_4a_write_marker(..., tree_repo=...)`, `_is_path_outside_records`, and the `on_retry_restaged` callback in `commit_staged` that refreshes `terminal_commit_marker.json` and `journal.json["terminal_commit_marker"]` only when every path in `hook_fixed` is strictly outside `records_root`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_marker_retry.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_commit_lock.py tests/test_git_commit_helper.py -v` output (0 failed), quoting the passing assertions for non-record Attempt-2 commit success, record-path Attempt-2 fail-closed rejection, and direct `commit_isolated` callback behavior, plus the intermediate `aw commit 9ho69g` output and `git log -1 --stat`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `BASE`, `ruff --version` (`0.4.4`), `ruff check` and `ruff format --check` outputs (exit 0), scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_m0001_marker_retry.py` output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/9ho69g/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the pytest summary output for `tests/test_m0001_marker_retry.py`, `tests/test_m0001_gate_marker.py`, `tests/test_m0001_roundtrip.py`, `tests/test_metastore_cutover_patch.py`, and `tests/test_metastore_cutover_code_patch.py` (0 failed), plus the bare core `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:3xpxrk` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/commit_lock.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, `tests/test_m0001_marker_retry.py`, and `.aw/system/cutover/metastore-code.cutover.patch`. Perform switched-tree verification strictly inside `.aw/state/9ho69g/scratch`, never modifying `.aw/system/cutover/metastore-docs.cutover.patch` or `tests/test_m0001_gate_marker.py` in the executing checkout. Never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 9ho69g -- <paths>` (intermediate commit of the four `main` files at the end of E-03, followed by the final commit of `.aw/system/cutover/metastore-code.cutover.patch` and this plan); never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
