---
subject: 68saj-yaw69
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/68saj-yaw69.jsonl; use aw show 68saj-yaw69; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 68saj-yaw69

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 68 checks. All three findings (`PR-001` through `PR-003`) were fixed in place with zero remaining open questions and no `scope_paths` or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` item 1, `E-04`, `## Proposed changes` item 4, `## Required tests / validation`, `V-03` | Ran `python3 -m pytest -m "" tests/test_synth_engine_spec.py tests/test_synth_e2e.py` without `--durations=0` and compared only wall-clock time | Added `--durations=0` and recorded both wall-clock duration and `>= 0.5s` call-duration totals aligned with backlog `24hat-yih93` | Technical writing Requirement 6 and `PR-003` |
| `E-01` item 2, `E-03` item 1(a), `## Required tests / validation`, `V-01` | Left `BSD` unexpanded, omitted `worktree_lease.py` stdlib-only check, and lacked macOS/Windows CI guards and race-free dead-PID guidance for `_process_start_token` tests | Expanded Berkeley Software Distribution (BSD), added `tests/test_worktree_lease_stdlib_only.py`, and specified POSIX (`os.name != "nt"`) and macOS/Windows CI-safe dead-PID testing | Technical writing Requirements 4, 6, and `PR-001` |
| `E-02` items 1-2, `E-03` items 1(b) and 2, `## Proposed changes` item 3, `V-02` | Described `companion_owner_stem` symlink check as "intermediate path component from `rr` through `p`", duplicated already-existing `test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files`, and omitted symlink-escape and non-research `.data` boundary cases | Tightened loop bound to every component of `lex_rel.parts` under `rr` up to and including `p`, referenced and extended the existing test for symlink-escape and non-research `.data` cases, and added non-research `.data` preservation to `_iter_type_files` coverage | Technical writing Requirements 4, 5, and `PR-002` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. Yes: modifies shared production helpers `agent_workflows/worktree_lease.py::_process_start_token`, `agent_workflows/check_engine.py::_iter_type_files`, and `agent_workflows/research_contract.py::companion_owner_stem` used across lane liveness, synth dispatch/lock, check engine, index, and adopt scans.
2. Yes: touches PID-reuse liveness detection in `worktree_lease.py` and symlink-containment fast paths in `research_contract.py` and `check_engine.py`.
3. Moderate: 4 E-items in 3 task groups touching 3 production modules and 2 E2E/engine test suites, Order 01 of 7-child Set `testeff6` (`61juv-poc94`).
4. Yes: `scope_paths` explicitly declares all 5 modified files and is disjoint from parallel siblings `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77`.
5. Yes: an unguarded Linux-only test breaks `macos-latest`/`windows-latest` CI legs in `.github/workflows/tests.yml`, and a symlink check omitting the leaf `p` breaks containment inside `.data` companion directories.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `68saj-yaw69` (0 unresolved across 68 citations), `agent_workflows/worktree_lease.py::_process_start_token` (lines 782-846) and callers (`agent_workflows/synth_state.py`, `agent_workflows/synth_dispatch.py`), `agent_workflows/check_engine.py::_iter_type_files` (lines 1455-1565) and callers (`agent_workflows/artifact_adopt.py`, `agent_workflows/cli.py`, `agent_workflows/doctor.py`), `agent_workflows/research_contract.py::companion_owner_stem` (lines 599-643) and `parse_name` (lines 424-478), `agent_workflows/research_index.py::check_drift` (lines 1383-1465, confirming `check.research-companion-orphaned` does not depend on `_iter_type_files` and confirming `tests/test_synth_e2e.py` kills `companion_owner_stem --op return-none` via companion `.md` files with frontmatter), `tools/mutation_probe.py::probe`, `.github/workflows/tests.yml`, `pyproject.toml`, backlog `24hat-yih93`, orchestrator `61juv-poc94`, and test suites `tests/test_synth_engine_spec.py`, `tests/test_synth_e2e.py`, `tests/test_lane_owner_record_anchoring.py`, `tests/test_worktree_lease_stdlib_only.py`, `tests/test_research_companion.py`, `tests/test_check_engine.py`, and `tests/test_artifact_id_allocator.py`.
- Verified `tests/test_synth_engine_spec.py::test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files` (lines 2766-2805) already exists and covers the baseline cases cited in `E-03` item 1(b) (`PR-002`).
- Verified all three `V-04` `tools/mutation_probe.py` targets (`_process_start_token --op raise`, `_iter_type_files --op return-none`, `companion_owner_stem --op return-none`) are executed and asserted by their named test suites (`tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py`) and will yield `verdict: "killed"`.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-04` <-> `V-01`..`V-04`), `scope_paths` (5 files), `item_dependencies: none`, `from_backlog: 24hat-yih93`, `blocks_release: next`, execution contract in `## Approval and execution gate` (all 5 clauses present, compliant scope-fence wording without stop-on-scope-edit, conditional runner vs standalone `aw ipd finalize`), and post-commit requirement for `tools/mutation_probe.py::probe`.
- Fixed cross-platform CI test contract (`PR-001`), `companion_owner_stem` loop bound and boundary coverage (`PR-002`), and `--durations=0` timing capture (`PR-003`).

### Step R3

- Checked: symlink escape and parent-traversal containment in `agent_workflows/research_contract.py::companion_owner_stem` and `agent_workflows/check_engine.py::_iter_type_files`, PID-reuse liveness fail-safe in `agent_workflows/worktree_lease.py::_process_start_token` (including Linux `hidepid` parity where `ps` also reads `/proc`), and `worktree_lease.py` stdlib-only isolation (`tests/test_worktree_lease_stdlib_only.py`).
- Tightening `E-02` item 2 to check every component of `lex_rel.parts` up to and including leaf `p` and testing symlink escape inside `.data` closes the containment gap (`PR-002`).

### Step R4

- Checked: correctness of Linux `/proc/self/stat` check (returns `None` on `FileNotFoundError` only when `/proc/self/stat` exists, leaving macOS/BSD `ps` fallback and Windows `GetProcessTimes` intact; `ProcessLookupError`/`PermissionError` already return `None` via `except Exception`), non-interference with `check.research-companion-orphaned` in `research_index.check_drift`, stale-index disk scan safety in `tests/test_artifact_id_allocator.py`, `mypy` type narrowing on `_rc`, behavioral-only testing (`GEMINI.md` Rule 6), and right-sizing (4 focused E-items, 5 `scope_paths`).
- Fixed `PR-001`, `PR-002`, and `PR-003`.

### Step R5

- Checked: all eight reviewer personas (`QA / QC`, `Testing and regression`, `UI / UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- Testing/regression and QA/QC personas surfaced the macOS/Windows CI breakage risk in `E-03` 1(a) (`PR-001`), the already-existing `companion_owner_stem` test and missing symlink-escape/non-research-`.data` boundary tests (`PR-002`), and parallel wall-clock jitter vs `--durations=0` call-duration accounting (`PR-003`).

### Step R6

- Checked: decomposition and sizing (`4` E-items, `5` `scope_paths`, `Size assessment: standard`).
- All three optimizations target shared production hot paths measured directly on `tests/test_synth_engine_spec.py` and `tests/test_synth_e2e.py`; splitting them across separate plans would fragment a tightly coupled 5-file change without improving safety.

### Step R7

- Checked: orchestrator `61juv-poc94` and sibling plans `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77` via `.aw/records/meta/*.jsonl`.
- Confirmed strictly disjoint `scope_paths` across parallel Orders 01 through 06, confirmed Order 07 (`50kiw-pah77`) depends on `executed:68saj-yaw69` and owns `tests/slow_allowlist.txt` pruning (`Carrier: 50kiw-pah77`), and confirmed `blocks_release: next` and `from_backlog: 24hat-yih93` match Set `testeff6` conventions.

### Step S5

- Checked: open-question three-way sort under `.aw/system/workflows/askme/askme.md`.
- All three findings have Low overall remediation risk and deterministic codebase/CI-grounded fixes; zero blocking or non-blocking human decisions remain.

### Pass 2

- Checked: re-read revised `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md` end-to-end after applying `PR-001` through `PR-003` fixes.
- Confirmed `E-01`..`E-04`, `## Proposed changes`, `## Required tests / validation`, and `V-01`..`V-04` are mutually consistent, all checkboxes remain unchecked with `pending` states, `aw ipd lint --phase review-finalize --agent` passes cleanly, and `aw check citations` passes with 0 unresolved citations.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R2/R4 Cross-Platform CI | `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md:42-46`, `.github/workflows/tests.yml:26`, `.github/workflows/tests.yml:113`, `agent_workflows/worktree_lease.py:782-846` (`_process_start_token`) | `.github/workflows/tests.yml` runs `tests/test_synth_engine_spec.py` on `ubuntu-latest`, `macos-latest`, and `windows-latest`, yet `E-03` item 1(a) omitted `os.name != "nt"` and `/proc/self/stat` platform guards, race-free dead-PID setup, and `tests/test_worktree_lease_stdlib_only.py` verification. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 2, `E-03` item 1(a), `## Proposed changes`, `## Required tests / validation`, and `V-01` to specify cross-platform POSIX/macOS/Windows test guards, race-free dead-PID testing, and `tests/test_worktree_lease_stdlib_only.py` verification. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1/R2/R3 Containment & Existing Coverage | `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md:36-46`, `agent_workflows/research_contract.py:599-643` (`companion_owner_stem`), `tests/test_synth_engine_spec.py:2766-2805` (`test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files`) | `E-02` item 2's phrase "intermediate path component from `rr` through `p`" risked omitting leaf `p` from `os.path.islink` checks; `E-03` item 1(b) duplicated an existing test while omitting symlink-escape-inside-`.data` and non-research `.data` boundary cases for `companion_owner_stem` and `_iter_type_files`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-02` item 2 to check every component of `lex_rel.parts` under `rr` up to and including `p`, referenced and extended `test_companion_owner_stem_handles_companion_symlink_parent_traversal_and_regular_files` in `E-03` item 1(b), added non-research `.data` preservation to `E-02` item 1 and `E-03` item 2, and aligned `## Proposed changes` and `V-02`. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2/R4 Timing Reproducibility | `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md:25-26`, `.aw/records/plans/pending/20261229-testeff6-01-68saj-yaw69-skip-linux-ps-fallback-in-worktree-lease-prune-companion-dir.ipd.md:135-138`, `pyproject.toml:228`, `.aw/records/backlog/graduated/20261227-testeff5-01-24hat-yih93-wave6-thorough-suite-speedup.backlog.md:10` | `E-01` item 1, `E-04`, and `V-03` compared only parallel wall-clock time under `-n auto` and `pytest-randomly` without `--durations=0`, risking xdist scheduling noise masking real savings and omitting the `>= 0.5s` call-duration metric tracked by backlog `24hat-yih93` and Order 07 (`50kiw-pah77`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--durations=0` to the pre-edit (`E-01` item 1) and post-edit (`E-04`) timing runs and updated `## Proposed changes`, `## Required tests / validation`, and `V-03` to record both wall-clock duration and `>= 0.5s` call-duration totals. Recommendation strength: medium. |
