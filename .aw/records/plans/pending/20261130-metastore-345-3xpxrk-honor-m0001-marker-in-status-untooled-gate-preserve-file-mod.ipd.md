# IPD: Honor m0001 marker in status-untooled gate, preserve file modes, and format cutover code patch

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) uncovered three commit-gate, patch-hygiene, and rollback defects tracked in backlog `lhwdtb`: (1) `agent_workflows/hooks/status_untooled_gate.py::check` never consults `m0001`'s `terminal_commit_marker.json`, so `ipd-status-untooled-gate` refuses the single cutover commit on 10 historical `not-executed`/`superseded` plans whose legacy `## Workflow history` lacked a terminal line; (2) `.aw/system/cutover/metastore-code.cutover.patch` introduces 1 EOF blank line (`tests/test_cutover_log_readiness_runner_and_review_seq.py`), 36 files with `ruff 0.4.4` lint errors (including 14 with unfixable `F841`/`E731` errors), and 109 files failing `ruff 0.4.4` formatting (`.pre-commit-config.yaml` pins `ruff-pre-commit` `rev: v0.4.4`, distinct from venv `ruff 0.16.3`), so mutating pre-commit hooks rewrite staged files after step 4a records `tree_id` in `terminal_commit_marker.json` and cause `ipd-executed-transition-gate` to fail closed on retry; and (3) `agent_workflows/migrations/m0001_metadata_v2.py` drops executable file mode bits (`0755 -> 0644`) during apply and rollback, leaving 10 executable research `.md` files dirty after rollback.
- Scope: Add `_migration_marker_accepts` fast-return at the top of `agent_workflows/hooks/status_untooled_gate.py::check`; preserve POSIX file mode bits across backup, atomic write, and rollback in `agent_workflows/migrations/m0001_metadata_v2.py`; add behavioral tests in `tests/test_m0001_gate_marker.py` and `tests/test_m0001_roundtrip.py`; fix all EOF, trailing-whitespace, `ruff 0.4.4` lint (36 files including 14 unfixable `F841`/`E731`), and `ruff 0.4.4` format (109 files) issues in `.aw/system/cutover/metastore-code.cutover.patch` and regenerate the patch cleanly on top of `HEAD`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-345-3xpxrk-honor-m0001-marker-in-status-untooled-gate-preserve-file-mod.ipd.md, agent_workflows/hooks/status_untooled_gate.py, agent_workflows/migrations/m0001_metadata_v2.py, .aw/system/cutover/metastore-code.cutover.patch, tests/test_m0001_gate_marker.py, tests/test_m0001_roundtrip.py, tests/test_metastore_cutover_code_patch.py
- Item-Dependencies: executed:i1gsan
- Status: to-review
- Review-Depth: standard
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

- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Ensure the single `m0001` cutover commit passes every installed pre-commit hook on Attempt 1 without mutating staged files or tripping `ipd-status-untooled-gate`, and ensure `m0001` preserves executable file modes across both apply and rollback.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: hook marker check and file-mode preservation on `main`

- [ ] E-01 Update `agent_workflows/hooks/status_untooled_gate.py::check` to import and call `_migration_marker_accepts(_repo_root(root))` from `agent_workflows.hooks.executed_transition_gate` at the top of `check()` and return `(0, [])` when the marker validates against the staged `git write-tree` SHA, mirroring `executed_transition_gate.check` and `backlog_blocking_close_gate.check` (and failing closed on missing, corrupt, or mismatched `tree_id`). Do not modify `agent_workflows/check_engine.py`.
  - Depends on: none
  - Expected outcome: `ipd-status-untooled-gate` accepts a staged cutover commit whose `git write-tree` matches a valid `m0001` `terminal_commit_marker.json` (including from detached `commit_isolated` worktrees) and fails closed otherwise.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py` (`_save_backup_bytes_keyed`, `_save_backup_bytes`, `_write_bytes_atomic`, `_execute_planned_operations`, `_step_5_cleanup`, `_apply_step6_stamp`, `_rollback_all_locked`) to capture `stat.S_IMODE(target.stat().st_mode)` in backup entries, preserve pre-existing target mode bits in `_write_bytes_atomic(..., mode=...)` on `write_from_scratch` apply, and restore recorded mode bits via `os.chmod` during rollback.
  - Depends on: none
  - Expected outcome: Executable (`0755`) tracked record files keep mode `0755` through `m0001` apply and rollback, leaving `git status --porcelain` clean after rollback.
  - Execution state: pending

- [ ] E-03 Add behavioral tests in `tests/test_m0001_gate_marker.py` (new `TestStatusUntooledGateMarker` class: refused without marker, accepted with matching marker including detached linked worktree and journal fallback, refused on `tree_id` mismatch, refused after marker consumed) and `tests/test_m0001_roundtrip.py` (add `ipd-status-untooled-gate` to `_install_precommit_gates_hook` with a legacy `not-executed`/`superseded` plan lacking a matching history line, plus a `0o755` executable research record test verifying `stat.S_IMODE == 0o755` and clean `git status` after apply and after `rollback`).
  - Depends on: E-01, E-02
  - Expected outcome: All marker, end-to-end hook commit, and file-mode preservation tests pass on `main`.
  - Execution state: pending

### Task group 2: format, lint-clean, and rebase `metastore-code.cutover.patch` under `ruff v0.4.4`

- [ ] E-04 In a disposable temporary clone/worktree on top of `HEAD` (including E-01..E-03), apply both cutover patches (reconciling any offset in `m0001_metadata_v2.py` and `tests/test_m0001_gate_marker.py`), fix every hygiene finding listed in F-02 (the EOF blank line, all 14 unfixable `F841`/`E731` errors, all 22 auto-fixable `F401` unused imports, and all 109 format diffs) using **`ruff 0.4.4`** (matching `.pre-commit-config.yaml` `rev: v0.4.4`, NOT venv `ruff 0.16.3`), verify `ruff check`, `ruff format --check`, EOF, and trailing-whitespace all exit 0 with zero rewrites and `tests/test_m0001_gate_marker.py` passes on the switched tree, then regenerate `.aw/system/cutover/metastore-code.cutover.patch` and remove the disposable directory.
  - Depends on: E-03
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on top of `HEAD` + `metastore-docs.cutover.patch` with zero `end-of-file-fixer`, `trailing-whitespace`, `ruff 0.4.4`, or `ruff-format 0.4.4` findings.
  - Execution state: pending

### Task group 3: final test and guard validation

- [ ] E-05 Run `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_readers_read_at_gates.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guards, and the bare core test suite exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (and `.github/workflows/tests.yml` pins `ruff==0.4.4`), whereas the venv `ruff` binary on `PATH` is `0.16.3`. Formatting `metastore-code.cutover.patch` with `0.16.3` instead of `0.4.4` will still cause pre-commit's `ruff-format` (`v0.4.4`) to rewrite files during `aw commit`, changing `git write-tree` and invalidating `terminal_commit_marker.json["tree_id"]`. Use the `ruff 0.4.4` binary from the pre-commit cache (or `pre-commit run` on the disposable clone) so the formatted bytes match the hook verbatim.
- `agent_workflows/hooks/executed_transition_gate.py::_candidate_state_durable_dirs` resolves durable state via `ipd_lifecycle.checkout_control_root` so detached `.aw-isocommit-*` worktrees created by `commit_lock.commit_isolated` locate the primary checkout's `terminal_commit_marker.json`. Reusing `_migration_marker_accepts(_repo_root(root))` from `executed_transition_gate` gives `status_untooled_gate` identical detached-worktree and fail-closed behavior with zero duplication.
- Placing the marker bypass in `agent_workflows/hooks/status_untooled_gate.py::check` mirrors `backlog_blocking_close_gate.py` and avoids touching `agent_workflows/check_engine.py` (which has 65 hunks in `metastore-code.cutover.patch`).
- Tracked `.aw/records/` currently contains 10 executable (`100755`) front-matter research `.md` files rewritten in-place by `m0001` (`convert_md:...`), all of which lost mode `0755` under `_write_bytes_atomic` on rollback.
- This plan runs at Order 345, strictly after `0p4b6x`, `wej4v0`, `n8c11t`, and `i1gsan`, so it performs the single final `ruff 0.4.4` formatting and rebase pass on `.aw/system/cutover/metastore-code.cutover.patch` right before `5qyba0`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/hooks/status_untooled_gate.py::check` | Never calls `_migration_marker_accepts`, so `ipd-status-untooled-gate` rejects the single cutover commit on 10 legacy `not-executed`/`superseded` plans (`852jpc`, `lud5t5`, `7qs57e`, `7cqbel`, `mcubhc`, `5elu0u`, `ozlus1`, `01iuql`, `kk41rr`, `39fz2x`) lacking a matching history line. |
| F-02 | In-memory audit of `metastore-code.cutover.patch` against `.pre-commit-config.yaml` (`ruff v0.4.4`) | Patch introduces 1 EOF blank line (`tests/test_cutover_log_readiness_runner_and_review_seq.py`), 14 files with unfixable `F841`/`E731` errors (`test_artifact_group.py`, `test_event_overrides.py`, `test_history_label_parity.py`, `test_hostcapgate_descriptor_freeze.py`, `test_ipd_lint.py`, `test_oc_runipd.py`, `test_orchestrator_child_retired.py`, `test_readers_check_engine.py`, `test_readers_ipd_lint.py`, `test_readers_record_modules.py`, `test_run_proposal_channel.py`, `test_set_dispatch_parity.py`, `test_specs_recursive_read.py`, `test_status_set_partial_batch.py`), 22 files with auto-fixable `F401` unused imports, and 109 files failing `ruff 0.4.4` format check, causing pre-commit rewrites after step 4a and breaking `terminal_commit_marker.json["tree_id"]`. |
| F-03 | `agent_workflows/migrations/m0001_metadata_v2.py` (`_save_backup_bytes_keyed`, `_write_bytes_atomic`, `_rollback_all_locked`) | Drops POSIX executable mode bits (`0755 -> 0644`) on apply and rollback, leaving 10 tracked executable research `.md` files dirty after rollback. |

## Proposed changes (ordered, validatable)

1. E-01: Add `_migration_marker_accepts` check at the top of `agent_workflows/hooks/status_untooled_gate.py::check`.
2. E-02: Capture and restore POSIX file mode bits across backup, atomic write, and rollback in `agent_workflows/migrations/m0001_metadata_v2.py`.
3. E-03: Add behavioral tests in `tests/test_m0001_gate_marker.py` and `tests/test_m0001_roundtrip.py`.
4. E-04: Fix EOF, 36 `ruff 0.4.4` lint files (14 unfixable + 22 `F401`), and 109 `ruff 0.4.4` format files in `.aw/system/cutover/metastore-code.cutover.patch` and regenerate cleanly against `HEAD`.
5. E-05: Run targeted suites, both cutover patch guards, and bare core pytest.

```mermaid
flowchart TD
    A["E-01: status_untooled_gate checks terminal_commit_marker"] --> C["E-03: Add gate-marker & 0755 mode behavioral tests"]
    B["E-02: m0001 preserves POSIX mode on apply & rollback"] --> C
    C --> D["E-04: Disposable clone -> apply patches -> fix EOF + ruff 0.4.4 lint/format -> regenerate code patch"]
    D --> E["E-05: Targeted tests, cutover patch guards & bare core pytest"]
```

## Deferred / out of scope (with reason)

- Full clone cutover rehearsal verifying all hooks and both test tiers on the migrated clone.
  - Carrier: 5qyba0
- Runner worktree isolation behavior for `Attended: required` plans (tracked separately in backlog `bf3fel`).
  - Carrier: bf3fel

## Scope check

- Over-scope: none. Covers strictly the three defects recorded in backlog `lhwdtb` and their regression tests.
- Under-scope: none. Fixes both the 14 unfixable `F841`/`E731` lint errors and all `ruff 0.4.4` formatting/EOF diffs so pre-commit executes with zero rewrites on Attempt 1.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py tests/test_readers_read_at_gates.py`
- `ruff 0.4.4` `check` and `format --check` plus `end-of-file-fixer` / `trailing-whitespace` verification on the patched disposable clone (0 findings)
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- N/A: `ipd-status-untooled-gate` marker verification follows the existing spec `4sd62s` step 4a single-commit marker contract already implemented by `ipd-executed-transition-gate` and `backlog-blocking-close-gate`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/hooks/status_untooled_gate.py` showing `_migration_marker_accepts(_repo_root(root))` returning `(0, [])` at the top of `check()`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py` showing `stat.S_IMODE` capture in backup helpers, mode preservation in `_write_bytes_atomic`, and `os.chmod` restoration in `_rollback_all_locked`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_m0001_gate_marker.py tests/test_m0001_roundtrip.py -v` output showing `TestStatusUntooledGateMarker`, the end-to-end `ipd-status-untooled-gate` commit test, and the `0o755` apply+rollback mode test passing.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the `ruff --version` (`0.4.4`), `ruff check`, `ruff format --check`, and EOF/trailing-whitespace check outputs (all exit 0 / 0 findings) from the disposable patched tree, plus confirmation that the disposable directory was removed and `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_m0001_gate_marker.py`, `tests/test_m0001_roundtrip.py`, `tests/test_readers_read_at_gates.py`, `tests/test_metastore_cutover_patch.py`, `tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:i1gsan`. Commit all changes path-scoped through `aw commit 3xpxrk -- <paths>`, verify `aw ipd lint --phase pre-transition`, and finalize via `aw ipd finalize`. Never push.
