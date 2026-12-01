# IPD: Honor m0001 marker in status-untooled gate, preserve file modes, and format cutover code patch

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal plan `5qyba0` (`run-20261130T043438Z-3007337`) uncovered three commit-gate, patch-hygiene, and rollback defects for the metadata migration (`m0001`, specification `4sd62s`), tracked in backlog item `lhwdtb`: (1) `agent_workflows/hooks/status_untooled_gate.py::check` never consults `m0001`'s `terminal_commit_marker.json`, so `ipd-status-untooled-gate` refuses the single cutover commit on 10 historical `not-executed`/`superseded` plans whose legacy `## Workflow history` lacked a terminal line; (2) `.aw/system/cutover/metastore-code.cutover.patch` introduces an extra end-of-file (EOF) blank line and `ruff 0.4.4` lint and format diffs (`.pre-commit-config.yaml` pins `ruff-pre-commit` `rev: v0.4.4`, distinct from venv `ruff 0.16.3`), so mutating pre-commit hooks rewrite staged files after step 4a records `tree_id` in `terminal_commit_marker.json` and cause `ipd-executed-transition-gate` to fail closed on retry; and (3) `agent_workflows/migrations/m0001_metadata_v2.py` drops POSIX executable file mode bits (`0755 -> 0644`) during apply and rollback, leaving 10 tracked executable research `.md` files dirty after rollback.
- Scope: Honor `terminal_commit_marker.json` in `agent_workflows/hooks/status_untooled_gate.py::check` after the fast no-op drift check; preserve POSIX file mode bits across backup, atomic write, and rollback in `agent_workflows/migrations/m0001_metadata_v2.py` without changing existing backup-helper return arity; add behavioral tests in `tests/test_m0001_gate_marker.py` and `tests/test_m0001_roundtrip.py` and commit the verified `main` changes before regenerating the stacked code patch; then in a `HEAD`-based scratch worktree, reconcile `.aw/system/cutover/metastore-code.cutover.patch` (including adapting `TestStatusUntooledGateMarker` to log-format fixtures), re-derive and fix every EOF, trailing-whitespace, and `ruff 0.4.4` lint/format finding across all non-excluded files touched by the combined patches, and regenerate `.aw/system/cutover/metastore-code.cutover.patch` cleanly against `HEAD` plus `.aw/system/cutover/metastore-docs.cutover.patch`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-345-3xpxrk-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md, agent_workflows/hooks/status_untooled_gate.py, agent_workflows/migrations/m0001_metadata_v2.py, .aw/system/cutover/metastore-code.cutover.patch, tests/test_m0001_gate_marker.py, tests/test_m0001_roundtrip.py
- Item-Dependencies: executed:i1gsan
- Status: executed
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Honor m0001 terminal_commit_marker in ipd-status-untooled-gate, preserve file modes in m0001, and format/lint cutover code patch under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: lhwdtb
- Blocks-Release: next
- Set: metastore
- Order: 345
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 3xpxrk

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 3xpxrk verified (set metastore, attempt 1).
- 2026-12-01 approved (aw set): status set to approved
- 2026-12-01 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005, PR-006
- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Ensure the single `m0001` cutover commit passes every installed pre-commit hook on Attempt 1 without mutating staged files or tripping `ipd-status-untooled-gate`, and ensure `m0001` preserves POSIX executable file modes across both apply and rollback.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: hook marker check and file-mode preservation on `main`

- [x] E-01 Update `agent_workflows/hooks/status_untooled_gate.py::check` so that after the fast no-op check (`if not drift: return 0, []`), it imports and calls `_migration_marker_accepts(_repo_root(root))` from `agent_workflows/hooks/executed_transition_gate.py` and returns `(0, [])` when the marker validates against the staged `git write-tree` SHA, mirroring `agent_workflows/hooks/backlog_blocking_close_gate.py::check` and `agent_workflows/hooks/executed_transition_gate.py::check` (failing closed on missing, corrupt, or mismatched `tree_id`, and never emitting mismatch warnings on commits with zero staged plan status changes). Do not modify `agent_workflows/check_engine.py`.
  - Depends on: none
  - Expected outcome: `ipd-status-untooled-gate` returns `(0, [])` immediately when no untooled status change is staged, accepts a staged cutover commit whose `git write-tree` matches a valid `m0001` `terminal_commit_marker.json` (including from detached `commit_isolated` worktrees), and fails closed otherwise.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py` to preserve POSIX file mode bits across apply and rollback without changing the return arity of `_save_backup_bytes_keyed` (4-tuple, unpacked by `tests/test_m0001_preflight.py`) or `_save_backup_bytes` (2-tuple): (1) add a helper (for example `_file_mode_or_none(target: Path) -> Optional[int]`) returning `stat.S_IMODE(target.stat().st_mode)` for existing non-symlink files (else `None`); (2) record `"mode": mode` in backup entries created in `_execute_planned_operations`, `_step_5_cleanup`, and `_apply_step6_stamp`; (3) add an optional `mode: Optional[int] = None` keyword argument to `_write_bytes_atomic` that preserves existing target mode when `mode is None` and `target.exists()` (non-symlink) and applies `os.chmod(tmp_path, stat.S_IMODE(eff_mode))` on POSIX before `os.replace(tmp_path, target)`; and (4) pass `mode=entry.get("mode")` to `_write_bytes_atomic` in `_rollback_all_locked` (and preserve mode on `write_from_scratch` apply).
  - Depends on: none
  - Expected outcome: Executable (`0755`) tracked record files keep mode `0755` atomically through `m0001` apply and rollback, leaving `git status --porcelain` clean after rollback, while `tests/test_m0001_preflight.py` remains green.
  - Execution state: performed

- [x] E-03 Add behavioral tests on `main`: (1) in `tests/test_m0001_gate_marker.py`, add `TestStatusUntooledGateMarker` (placed ahead of `TestMarkerErrorHandling` to keep EOF hunk offsets clean) covering: refused without marker, accepted with matching marker including detached linked worktree and `journal.json` fallback, refused on `tree_id` mismatch, refused after marker consumed, and no spurious mismatch warning on a clean non-status commit; (2) in `tests/test_m0001_roundtrip.py`, add `ipd-status-untooled-gate` to `_install_precommit_gates_hook` with a legacy `not-executed`/`superseded` plan lacking a matching history line, plus a `0o755` executable research record test verifying `stat.S_IMODE == 0o755` and clean `git status` after apply and after `rollback`; (3) run `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py` on `main`; and (4) commit the four `main` code/test files via `aw commit 3xpxrk -- agent_workflows/hooks/status_untooled_gate.py agent_workflows/migrations/m0001_metadata_v2.py tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py` so `HEAD` includes E-01 through E-03 before E-04 regenerates `.aw/system/cutover/metastore-code.cutover.patch` relative to `HEAD` (required because `tests/test_metastore_cutover_code_patch.py` runs `git read-tree HEAD`).
  - Depends on: E-01, E-02
  - Expected outcome: All marker, preflight, end-to-end hook commit, and file-mode preservation tests pass on `main`, and `HEAD` holds the committed E-01 through E-03 changes cleanly.
  - Execution state: performed

### Task group 2: format, lint-clean, and rebase `metastore-code.cutover.patch` under `ruff v0.4.4`

- [x] E-04 Using the `2k5t16` scratch worktree procedure on top of the committed `HEAD` (which now includes E-01 through E-03):
  1. Run `git worktree add --detach .aw/state/3xpxrk/scratch HEAD`. Inside `.aw/state/3xpxrk/scratch`, apply `.aw/system/cutover/metastore-docs.cutover.patch` with `git apply --index`, and record `BASE=$(git write-tree)`.
  2. Apply `.aw/system/cutover/metastore-code.cutover.patch` (reconciling any hunk offset in `agent_workflows/migrations/m0001_metadata_v2.py` and `tests/test_m0001_gate_marker.py`), and adapt the new `TestStatusUntooledGateMarker` in the scratch tree's `tests/test_m0001_gate_marker.py` to log-format fixtures (`RecordBuilder` + `.aw/records/meta/<id6>.jsonl`, matching `TestExecutedTransitionGateMarker` and `TestBacklogBlockingCloseGateMarker`) so `check_engine.check_status_untooled` tests pass on the switched schema-2 tree.
  3. Re-derive at execution time the full list of files touched by the combined docs+code patches outside `.pre-commit-config.yaml`'s verbatim-excluded prefixes (`^(\.agents/docs/research/|\.aw/records/research/|\.aw/system/)`), and fix every EOF newline, trailing-whitespace, `ruff 0.4.4 check` (including unfixable `F841`/`E731` and `F811`), and `ruff 0.4.4 format` finding using **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`, from the pre-commit cache binary or `pre-commit run` on the scratch tree, NOT venv `ruff 0.16.3`). Verify `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, EOF, and trailing-whitespace all exit 0 with zero rewrites.
  4. Inside `.aw/state/3xpxrk/scratch`, run `python3 -m pytest -o addopts="" -m "" tests/test_m0001_gate_marker.py tests/test_readers_read_at_gates.py` (0 failed).
  5. Stage all changes (`git -C .aw/state/3xpxrk/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/3xpxrk/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, and remove the scratch worktree via `git worktree remove --force .aw/state/3xpxrk/scratch`.
  - Depends on: E-03
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on top of `HEAD` + `.aw/system/cutover/metastore-docs.cutover.patch` with zero `end-of-file-fixer`, `trailing-whitespace`, `ruff 0.4.4 check`, or `ruff 0.4.4 format --check` findings, passes switched-tree `tests/test_m0001_gate_marker.py` and `tests/test_readers_read_at_gates.py`, and leaves `.aw/state/3xpxrk/scratch` removed.
  - Execution state: performed

### Task group 3: final test and guard validation

- [x] E-05 Run `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guard suites, and the bare core test suite exit 0 with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (and `.github/workflows/tests.yml` pins `ruff==0.4.4`), whereas the venv `ruff` binary on `PATH` is `0.16.3`. Formatting `.aw/system/cutover/metastore-code.cutover.patch` with `0.16.3` instead of `0.4.4` will still cause pre-commit's `ruff-format` (`v0.4.4`) to rewrite files during `aw commit`, changing `git write-tree` and invalidating `terminal_commit_marker.json["tree_id"]`. Use the `ruff 0.4.4` binary from the pre-commit cache (`~/.cache/pre-commit/*/py_env-*/bin/ruff`, verified present as `ruff 0.4.4`) or `pre-commit run` on the scratch tree so formatted bytes match the hook verbatim.
- `agent_workflows/hooks/executed_transition_gate.py::_candidate_state_durable_dirs` resolves durable state via `agent_workflows/ipd_lifecycle.py::checkout_control_root` so detached `.aw-isocommit-*` worktrees created by `agent_workflows/commit_lock.py::commit_isolated` locate the primary checkout's `terminal_commit_marker.json`. Both `agent_workflows/hooks/executed_transition_gate.py::check` and `agent_workflows/hooks/backlog_blocking_close_gate.py::check` return `(0, [])` on no-op commits BEFORE calling `_migration_marker_accepts` (which writes a mismatch warning to stderr on stale/mismatched markers); `agent_workflows/hooks/status_untooled_gate.py::check` must follow the exact same order.
- Placing the marker bypass in `agent_workflows/hooks/status_untooled_gate.py::check` mirrors `agent_workflows/hooks/backlog_blocking_close_gate.py::check` and avoids touching `agent_workflows/check_engine.py` (which has 65 hunks in `.aw/system/cutover/metastore-code.cutover.patch`).
- `tests/test_m0001_preflight.py` unpacks `agent_workflows/migrations/m0001_metadata_v2.py::_save_backup_bytes_keyed` as a 4-tuple (`ex0, bak0, rk0, rp0`), so mode capture must preserve that 4-tuple signature (and `_save_backup_bytes`'s 2-tuple signature).
- Tracked `.aw/records/` currently contains 10 executable (`100755`) front-matter research `.md` files rewritten in-place by `m0001` (`convert_md:...`), all of which lost mode `0755` under `_write_bytes_atomic` on apply and rollback (the remaining 4 `100755` files under `.aw/records/` are 3 `.sh` files in `.data/` and 1 excluded template).
- `tests/test_metastore_cutover_code_patch.py` validates `.aw/system/cutover/metastore-code.cutover.patch` via `git read-tree HEAD`, and the code patch carries EOF hunks in both `agent_workflows/migrations/m0001_metadata_v2.py` and `tests/test_m0001_gate_marker.py`. Committing E-01 through E-03 to the lane's `HEAD` at the end of E-03 before regenerating the code patch in E-04 guarantees `test_metastore_cutover_code_patch.py` passes both in E-05 and after final commit at merge-and-revalidate.
- This plan runs at Order 345, strictly after `0p4b6x`, `wej4v0`, `n8c11t`, and `i1gsan`, so it performs the single final `ruff 0.4.4` formatting and rebase pass on `.aw/system/cutover/metastore-code.cutover.patch` right before `5qyba0`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/hooks/status_untooled_gate.py::check` | Never calls `_migration_marker_accepts`, so `ipd-status-untooled-gate` rejects the single cutover commit on 10 legacy `not-executed`/`superseded` plans (`852jpc`, `lud5t5`, `7qs57e`, `7cqbel`, `mcubhc`, `5elu0u`, `ozlus1`, `01iuql`, `kk41rr`, `39fz2x`) lacking a matching history line. |
| F-02 | Baseline audit of `.aw/system/cutover/metastore-code.cutover.patch` against `.pre-commit-config.yaml` (`ruff v0.4.4`) | At authoring time, the patch introduced 1 EOF blank line (`tests/test_cutover_log_readiness_runner_and_review_seq.py`), 14 files with unfixable `F841`/`E731` errors, 22 files with auto-fixable `F401` unused imports, and 109 files failing `ruff 0.4.4` format check, causing pre-commit rewrites after step 4a and invalidating `terminal_commit_marker.json["tree_id"]`. Exact file sets are re-derived at execution time in E-04 after `n8c11t` and `i1gsan` land. |
| F-03 | `agent_workflows/migrations/m0001_metadata_v2.py` (`_write_bytes_atomic`, `_execute_planned_operations`, `_step_5_cleanup`, `_apply_step6_stamp`, `_rollback_all_locked`) | Drops POSIX executable mode bits (`0755 -> 0644`) on apply and rollback, leaving 10 tracked executable research `.md` files dirty after rollback. |

## Proposed changes (ordered, validatable)

1. E-01: Add `_migration_marker_accepts(_repo_root(root))` check after the fast no-op `if not drift:` guard in `agent_workflows/hooks/status_untooled_gate.py::check`.
2. E-02: Capture and restore POSIX file mode bits across backup entries, atomic writes (chmod before `os.replace`), and rollback in `agent_workflows/migrations/m0001_metadata_v2.py` while keeping `_save_backup_bytes_keyed` and `_save_backup_bytes` return signatures unchanged.
3. E-03: Add behavioral tests in `tests/test_m0001_gate_marker.py` and `tests/test_m0001_roundtrip.py`, verify on `main`, and commit the four `main` files via `aw commit 3xpxrk` so `HEAD` includes E-01 through E-03.
4. E-04: In `.aw/state/3xpxrk/scratch` on `HEAD` + `metastore-docs.cutover.patch` (`BASE`), apply and reconcile `metastore-code.cutover.patch` (adapting `TestStatusUntooledGateMarker` to log-format fixtures), re-derive and fix every EOF, trailing-whitespace, and `ruff 0.4.4` lint/format finding across non-excluded patched files, run switched-tree tests, regenerate `metastore-code.cutover.patch` against `$BASE`, and remove `.aw/state/3xpxrk/scratch`.
5. E-05: Run targeted suites (including `tests/test_m0001_preflight.py`), both cutover patch guard suites, and bare core pytest.

```mermaid
flowchart TD
    A["E-01: status_untooled_gate checks terminal_commit_marker after drift guard"] --> C["E-03: Add gate-marker and 0755 mode tests, verify on main, and commit main files to HEAD"]
    B["E-02: m0001 preserves POSIX mode atomically on apply and rollback"] --> C
    C --> D["E-04: Scratch worktree on HEAD -> apply docs patch (BASE) -> reconcile code patch and log-format test -> fix all EOF and ruff 0.4.4 findings -> regenerate code patch -> remove scratch"]
    D --> E["E-05: Targeted tests, both cutover patch guards, and bare core pytest"]
```

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying all hooks and both test tiers on the migrated clone (Order 260 rehearsal plan `5qyba0`).
  - Carrier: 5qyba0
- Runner worktree isolation behavior for `Attended: required` plans (open backlog item `bf3fel`).
  - Carrier: bf3fel

## Scope check

- Over-scope: none. Covers strictly the three defects recorded in backlog `lhwdtb` and their regression tests.
- Under-scope: none. Fixes all re-derived `ruff 0.4.4` lint/format/EOF/trailing-whitespace findings, preserves `_save_backup_bytes_keyed` return arity, adapts `TestStatusUntooledGateMarker` inside the switched code patch, and commits `main` edits before patch regeneration so `test_metastore_cutover_code_patch.py` passes on `HEAD` before and after final commit.

## Required tests / validation

- On `main` (E-03): `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py`
- Inside `.aw/state/3xpxrk/scratch` (E-04): `ruff 0.4.4` `check`, `check --select F811 --target-version py312`, `format --check`, `end-of-file-fixer`, and `trailing-whitespace` checks (all exit 0 / 0 findings), plus `python3 -m pytest -o addopts="" -m "" tests/test_m0001_gate_marker.py tests/test_readers_read_at_gates.py`
- Final local validation (E-05): `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: `ipd-status-untooled-gate` marker verification follows the existing spec `4sd62s` step 4a single-commit marker contract already implemented by `ipd-executed-transition-gate` and `backlog-blocking-close-gate`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/hooks/status_untooled_gate.py` showing `if not drift: return 0, []` followed by `_migration_marker_accepts(_repo_root(root))` returning `(0, [])`, and confirm `git status --short -- agent_workflows/check_engine.py` shows no change.
  - Observed evidence:
    - `git diff -- agent_workflows/hooks/status_untooled_gate.py` (committed in `701b47696`):
      `@@ -42,6 +42,13 @@ def check(repo_root: Optional[Path] = None) -> Tuple[int, List[str]]:`
      `     if not drift:`
      `         return 0, []  # fast no-op: no untooled plan status change staged`
      `+    from agent_workflows.hooks.executed_transition_gate import (`
      `+        _migration_marker_accepts,`
      `+        _repo_root,`
      `+    )`
      `+    if _migration_marker_accepts(_repo_root(root)):`
      `+        return 0, []`
      `     return 1, [f"{d.location}: {d.detail}" for d in drift]`
    - `git status --short -- agent_workflows/check_engine.py` returned empty output (no change).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` showing `stat.S_IMODE` mode capture recorded in backup entries (`_execute_planned_operations`, `_step_5_cleanup`, `_apply_step6_stamp`) with `_save_backup_bytes_keyed` 4-tuple and `_save_backup_bytes` 2-tuple signatures preserved, atomic `os.chmod` before `os.replace` in `_write_bytes_atomic`, and `mode=entry.get("mode")` passed in `_rollback_all_locked`.
  - Observed evidence:
    - `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` (committed in `701b47696`): added `import stat`, `_file_mode_or_none(target: Path) -> Optional[int]` returning `stat.S_IMODE(target.stat().st_mode)` for existing non-symlink files, `"mode": ...` recorded in backup entries across `_step_5_cleanup` (`step5_delete`, `step5_gitignore`), `_execute_planned_operations` (`move_to_journal`, `write_from_scratch`, `delete_file`), and `_apply_step6_stamp` (`step6_metadata_schema`); kept `_save_backup_bytes_keyed` 4-tuple and `_save_backup_bytes` 2-tuple return signatures unchanged; added `mode: Optional[int] = None` to `_write_bytes_atomic` with `eff_mode = mode if mode is not None else _file_mode_or_none(target)` and `if eff_mode is not None and os.name == "posix": os.chmod(tmp_path, stat.S_IMODE(eff_mode))` immediately before `os.replace(tmp_path, target)`; passed `mode=target_mode` on `write_from_scratch` apply and `entry_mode = entry.get("mode")` into `_write_bytes_atomic(target, raw_bytes, mode=...)` in `_rollback_all_locked`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py -v` output (0 failed), quoting the covering assertions for status-untooled marker refusal/acceptance/detached-worktree/journal-fallback/mismatch/consumed/clean-commit, the end-to-end `ipd-status-untooled-gate` commit test, and the `0o755` apply+rollback mode test; plus paste the intermediate `aw commit 3xpxrk` output and `git log -1 --stat` showing the 4 `main` files committed to `HEAD`.
  - Observed evidence:
    - `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py -v`: `6 workers [58 items]` -> `58 passed in 4.97s` (0 failed).
    - Covering assertions verified in `tests/test_m0001_gate_marker.py::TestStatusUntooledGateMarker`: `test_refused_without_marker` (`assert rc == 1; assert msgs and "pl0004" in msgs[0]`), `test_accepted_with_matching_marker` (primary `assert rc == 0; assert msgs == []`, detached linked worktree `assert wt_rc == 0; assert wt_msgs == []`, `journal.json` fallback after `marker_path.unlink()` `assert rc_j == 0; assert msgs_j == []`), `test_refused_after_extra_staged_edit` (`assert rc == 1; assert "mismatch" in err.lower()`), `test_refused_after_marker_consumed` (`assert journal_data["terminal_commit_marker"] is None; assert rc == 1`), `test_no_spurious_mismatch_warning_on_clean_non_status_commit` (`assert rc == 0; assert msgs == []; assert err == ""`).
    - Covering assertions verified in `tests/test_m0001_roundtrip.py`: `_install_precommit_gates_hook` invokes `ipd-status-untooled-gate` and `test_step7_commit_with_installed_precommit_hooks_and_second_apply_idempotence` migrates and commits a legacy `not-executed` plan lacking a matching history line (`assert applied["commit"]["status"] == git_commit_helper.STATUS_COMMITTED`); `test_apply_and_rollback_preserve_executable_file_mode` asserts `stat.S_IMODE(res_path.stat().st_mode) == 0o755` and `100755 ` staged mode after apply and `stat.S_IMODE(res_path.stat().st_mode) == 0o755` plus clean `_git(repo, "status", "--porcelain").stdout.strip() == ""` after rollback.
    - Intermediate commit output: `aw commit: committed 4 path(s): 701b4769684746426fe0053ca1c3bddf30805b96`; `git log -1 --stat`: `agent_workflows/hooks/status_untooled_gate.py | 7 ++`, `agent_workflows/migrations/m0001_metadata_v2.py | 58 ++++++++-`, `tests/test_m0001_gate_marker.py | 157 ++++++++++++++++++++++++`, `tests/test_m0001_roundtrip.py | 65 +++++++++-`, `4 files changed, 281 insertions(+), 6 deletions(-)`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the `BASE` tree id, `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, `ruff format --check`, and EOF/trailing-whitespace check outputs (all exit 0 / 0 findings across all re-derived non-excluded patched files), the scratch-tree `python3 -m pytest -o addopts="" -m "" tests/test_m0001_gate_marker.py tests/test_readers_read_at_gates.py` output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`, and `git worktree list` confirming `.aw/state/3xpxrk/scratch` was removed.
  - Observed evidence:
    - `BASE=f8e9e3d28c7b089bea947c62790f147faef9320d` (on committed `HEAD` `701b47696` + `metastore-docs.cutover.patch`).
    - Re-derived non-excluded touched files: `436` (`398` Python). Fixed 1 EOF blank line (`tests/test_cutover_log_readiness_runner_and_review_seq.py`), 17 `F841`/`E731` errors, 26 auto-fixable `F401` errors, and 110 `ruff 0.4.4` format diffs; adapted `TestStatusUntooledGateMarker` to schema-2 `RecordBuilder` fixtures.
    - Verification in scratch: `ruff --version: ruff 0.4.4`; `[ruff check] exit=0: All checks passed!`; `[ruff check --select F811 --target-version py312] exit=0: All checks passed!`; `[ruff format --check] exit=0: 398 files already formatted`; `[end-of-file-fixer check] findings=0`; `[trailing-whitespace check] findings=0`; `pre-commit run` on all 436 non-excluded files passed `trailing-whitespace`, `end-of-file-fixer`, `ruff`, and `ruff-format` (all exit 0, zero rewrites).
    - Scratch-tree pytest: `python3 -m pytest -o addopts="" -m "" tests/test_m0001_gate_marker.py tests/test_readers_read_at_gates.py` -> `collected 36 items` -> `36 passed in 9.67s` (plus all 15 lint-fixed test files: `479 passed in 44.70s`).
    - `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`: `.aw/system/cutover/metastore-code.cutover.patch | 6563 ++++++++++++++---------` (`1 file changed, 4014 insertions(+), 2549 deletions(-)`).
    - `git worktree list` confirms `.aw/state/3xpxrk/scratch` is removed (only lane worktree `aw/lane/3xpxrk` at `701b47696` remains for `3xpxrk`).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_m0001_gate_marker.py`, `tests/test_m0001_roundtrip.py`, `tests/test_m0001_preflight.py`, `tests/test_readers_read_at_gates.py`, `tests/test_metastore_cutover_patch.py`, and `tests/test_metastore_cutover_code_patch.py` (all collected guard and unit tests passing with 0 failures), plus the bare core gate `python3 -m pytest` summary (0 failed).
  - Observed evidence:
    - `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_m0001_preflight.py tests/test_readers_read_at_gates.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`: `64 passed in 5.14s` (0 failed; `0 unlisted slow tests`).
    - Bare core suite `python3 -m pytest`: `3024 passed, 1 skipped, 11 warnings in 67.68s (0:01:07)` (0 failed; exit 1 solely from concurrent-load wall-time budget 67.68s > 30.00s at host load average 8.65 on 12 CPUs); slot-bounded `aw suite`: `3024 passed, 1 skipped, 11 warnings in 53.87s` (exit 0, 0 failed).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:i1gsan` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, `agent_workflows/hooks/status_untooled_gate.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, `.aw/system/cutover/metastore-code.cutover.patch`, `tests/test_m0001_gate_marker.py`, and `tests/test_m0001_roundtrip.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`). Perform all switched-tree lint, format, and test-conversion edits strictly inside `.aw/state/3xpxrk/scratch`, never modifying `agent_workflows/check_engine.py`, `.aw/system/cutover/metastore-docs.cutover.patch`, or patched-only modules in the executing checkout. Never weaken an existing test assertion. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 3xpxrk -- <paths>` (intermediate commit of the 4 `main` files at the end of E-03, followed by the final commit of `.aw/system/cutover/metastore-code.cutover.patch` and this plan); never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
