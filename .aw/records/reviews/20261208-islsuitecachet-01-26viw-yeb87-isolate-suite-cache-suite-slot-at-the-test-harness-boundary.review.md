---
subject: 26viw-yeb87
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/26viw-yeb87.jsonl; use `aw show 26viw-yeb87`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 26viw-yeb87

## Subject-Path

.aw/records/plans/pending/20261208-islsuitecachet-01-26viw-yeb87-isolate-suite-cache-suite-slot-at-the-test-harness-boundary.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, test harnesses, tests, commits, and records (`conftest.py`, `tests/__init__.py`, `agent_workflows/suite_cache.py`, `agent_workflows/platform_lock.py`, `agent_workflows/runner_shared.py`, `tests/test_suite_slot_lock.py`, `tests/test_capture_command_contract.py`, `tests/test_receipt_lane_record.py`, `tests/test_suite_cache.py`, `tests/test_core_tier_selection.py`, `tests/test_runner_seams_core_budget.py`, `tests/test_budget_only_revalidation.py`, `tests/test_gate_answer_wiring.py`, `tests/test_xdist_auto_workers.py`, `tests/slow_allowlist.txt`, commit `548fa71da`, graduated backlog item `74dod-vaz90`, and done backlog items `27yid-wig47` and `34tak-toc33`) were verified directly from repository files. Two findings (`PR-001` and `PR-002`) were identified, both with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Scope check` | Omitted `74dod-vaz90`'s `graduated` status and used `::TestReceiptLaneRecord::test_case_e_one_site_both_hosts` in prose | Names `74dod-vaz90` as graduated and uses `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts` in prose (preserving pytest node-ID syntax in CLI commands) | Check P accuracy and Section 11.1 citation form (`PR-002`) |
| `E-03` items 4, 5, and 6 | Item 5 omitted `-o addopts=`, `-p no:xdist`, `cwd=_REPO_ROOT`, `PYTHONPATH=str(_REPO_ROOT)`, and scrubbing `PYTEST_ADDOPTS`/`PYTEST_PLUGINS`; item 6 omitted `cwd=_REPO_ROOT` and `PYTHONPATH`; items 4 and 5 used tight `30s`/`20s` timeouts against a `60s` slot timeout | Standardizes scrubbed child-pytest flags/env on item 5, adds `cwd`/`PYTHONPATH` on item 6, and raises slot timeout to `120s` with `60.0s`/`45.0s` subprocess timeouts | Check R2 executability and R4 CI reliability (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/26viw-yeb87.jsonl` (`plan_role: child`, `order: 1`, `set: islsuitecachet`, `from_backlog: 74dod-vaz90`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 4 `scope_paths`), plan file (4 `E-*` items across 2 task groups, 4 `V-*` items, 0 open questions).

1. No - does not modify a specification, CLI option, output schema, file format, or production module under `agent_workflows/`; edits only test harness and test files.
2. Yes - modifies `conftest.py`'s `_SANDBOX_ENV` / `_restore_home_sandbox` test-session sandbox and `tests/__init__.py`'s unittest sandbox backstop, which guard test-process isolation across the full suite.
3. No - focused 4-item plan across 2 task groups modifying 4 test-infrastructure files.
4. Yes - `scope_paths` in `.aw/records/meta/26viw-yeb87.jsonl` declares all 4 targets (`conftest.py`, `tests/__init__.py`, `tests/test_suite_slot_lock.py`, `tests/slow_allowlist.txt`).
5. Yes - `conftest.py` executes at startup for every `pytest` run and xdist worker, so a mistake in lock-directory creation, POSIX `0o700` permissions, or `_restore_home_sandbox` would affect the whole test suite (though easily reversible).

Tier: `standard`.

### Step R1

- Checked: `conftest.py` (`pytest_terminal_summary` L309-344, `_AW_TEST_SANDBOX` / `_SANDBOX_ENV` / `_restore_home_sandbox` L474-506, `_DEFAULT_TEST_WALL_TIMEOUT` / `TestHangTimeout` L573-586, `_ensure_xdist_then_reexec` L871-908), `tests/__init__.py` (L26-33 `AW_HOME` backstop), `agent_workflows/suite_cache.py` (`SUITE_KEY_ENV_VARS` L104-112, `resolve_suite_lock_dir` L889-936, `suite_slot` L1010-1178, `build_suite_child_env` L1180-1210, `run_full_suite` L1468-1545), `agent_workflows/platform_lock.py` (non-reentrant `acquire` L32-42), `agent_workflows/runner_shared.py` (`integearn-03` L16143/L60500), `tests/test_suite_slot_lock.py` (all 703 lines), `tests/test_capture_command_contract.py` (L209/L303/L329), `tests/test_receipt_lane_record.py` (L26/L406/L614), `tests/test_suite_cache.py` (L32-36/L835-866), `tests/test_core_tier_selection.py` (L307/L366-430), `tests/test_runner_seams_core_budget.py` (L35/L83-84), `tests/test_budget_only_revalidation.py` (L26/L363), `tests/test_gate_answer_wiring.py` (L272-285), `tests/test_xdist_auto_workers.py` (all 213 lines), `tests/slow_allowlist.txt` (L403-404), commit `548fa71da`, graduated backlog `74dod-vaz90`, and done backlogs `27yid-wig47` and `34tak-toc33`. Also scanned all `tests/**/*.py` for `resolve_suite_lock_dir`, `XDG_RUNTIME_DIR`, `suite_slot(`, and `_SANDBOX_ENV` and confirmed zero conflicts with unconditional `AW_SUITE_LOCK_DIR` isolation.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (all 4 declared paths match planned edits, with `--scope-ack` explicitly documented if `tests/slow_allowlist.txt` is unneeded), `item_dependencies: none`, concrete behavioral evidence and reachability in every `V-*`, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both exit 0, 0 findings), and complete execution contract in `## Approval and execution gate`. Fixed unscrubbed child-pytest invocation in `E-03` item 5, missing `cwd`/`PYTHONPATH` in item 6, and tight timeouts in items 4-5 (`PR-001`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Both `conftest.py` (`E-01`) and `tests/__init__.py` (`E-02`) create private temporary suite-lock directories with `mode=0o700` and explicit POSIX `os.chmod(..., 0o700)` so `umask` cannot expose group/other write bits (`suite_cache.resolve_suite_lock_dir` enforces `st_mode & 0o022 == 0`). `conftest.py` sets `AW_SUITE_LOCK_DIR` unconditionally in `_SANDBOX_ENV`, restores and recreates it if deleted in `_restore_home_sandbox`, and never sets `AW_SUITE_SLOT_HELD`. Production slot locking in `agent_workflows/suite_cache.py` is unchanged. `E-04` runs `aw sanitize --agent` before commit.

### Step R4

- Checked: Isolating `AW_SUITE_LOCK_DIR` once at the test harness boundary (`conftest.py` + `tests/__init__.py`) eliminates the recurring per-file defect class (third occurrence after `27yid-wig47` and `34tak-toc33`) without modifying production code or breaking `suite_key` digests (`AW_SUITE_LOCK_DIR` is absent from `SUITE_KEY_ENV_VARS`); each `pytest-xdist` worker gets its own `_AW_TEST_SANDBOX/suite-locks` directory cleaned up on exit via `atexit`; `platform_lock.acquire` is non-reentrant so `E-03` item 3's in-process positive saturation control genuinely blocks unisolated callers; `resolve_suite_lock_dir` honors `XDG_RUNTIME_DIR` on both POSIX and Windows; `E-03` exercises both named tests (`test_run_suite_check_records_are_schema_valid` and `test_case_e_one_site_both_hosts`), inherited `AW_SUITE_LOCK_DIR` override, and the `tests/__init__.py` backstop; right-sizing is clean (4 cohesive E-items across 4 scope paths, no split needed); `## Spec / documentation sync` is truthful (`N/A`).

### Step S5

- Checked: Plan has zero pre-existing open questions (`## Open questions`: `None.`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero autonomous decisions on unresolved questions were needed, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R2 Executability and R4 Test Reliability | plan `E-03` items 4-6 (`L45-47`), `tests/test_xdist_auto_workers.py:53-79` (`_run_pytest_without_xdist`), `agent_workflows/suite_cache.py:1180-1210` (`build_suite_child_env`) | `E-03` item 5 omitted `-o addopts=`, `-p no:xdist`, `cwd=_REPO_ROOT`, `PYTHONPATH=str(_REPO_ROOT)`, and scrubbing `PYTEST_ADDOPTS`/`PYTEST_PLUGINS` on its second child `pytest` subprocess (which fails when run under `aw suite`), item 6 omitted `cwd=_REPO_ROOT` and `PYTHONPATH=str(_REPO_ROOT)`, and items 4-5 used tight `30s`/`20s` subprocess timeouts against a `60s` slot timeout that risk flaking under parallel xdist load or Windows CI. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized item 5 onto the same scrubbed child-pytest flags and environment as item 4, added `cwd=_REPO_ROOT` and `PYTHONPATH=str(_REPO_ROOT)` to item 6, and increased `AW_SUITE_SLOT_TIMEOUT` to `120` with `60.0s`/`45.0s` subprocess timeouts in items 4-5 (recommendation strength: strong). |
| PR-002 | LOW | IN-SCOPE | Check P Technical Writing and Citations | `.aw/records/backlog/graduated/20261122-islsuitecachet-01-74dod-vaz90-isolate-suite-cache-suite-slot-in-unit-tests-calli.backlog.md:3`, plan `## Goal` (`L12`), `## Scope check` (`L110`), `.aw/system/workflows/plan-review/steps/p-proofread.md:22` | `## Goal` omitted `74dod-vaz90`'s `graduated` status, and prose references in `## Goal` and `## Scope check` used pytest node-ID `::Class::method` syntax instead of Section 11.1's `path::Class.method` form. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `74dod-vaz90` as graduated in `## Goal` and updated the prose citations in `## Goal` and `## Scope check` to `tests/test_receipt_lane_record.py::TestReceiptLaneRecord.test_case_e_one_site_both_hosts` while keeping pytest CLI node IDs in `E-03` and `V-03` intact (recommendation strength: strong). |
