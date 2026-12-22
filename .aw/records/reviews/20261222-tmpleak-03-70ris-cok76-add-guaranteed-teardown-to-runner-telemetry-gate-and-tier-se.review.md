---
subject: 70ris-cok76
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70ris-cok76.jsonl; use `aw show 70ris-cok76`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 70ris-cok76

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Stacked a long noun phrase naming the six suites and omitted defining `TMPDIR` on first use | Split into two concise sentences naming the six suites clearly and defining `TMPDIR` on first use | Satisfies technical writing requirements 1, 2, and 4 (`PR-004`) |
| `E-01`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Did not distinguish the `mkdtemp()` parent from child `run_dir` in `tests/test_oc_runipd.py`, and cited `self.tmp` instead of `self._tmp` while offering `addCleanup` in `tests/test_run_recovery_cli.py` (which does not import `shutil`) | Specified wrapping the parent `mkdtemp()` directory (`with tempfile.TemporaryDirectory() as td: run_dir = Path(td) / f"run-track-{mode}"`, or `addCleanup` on the parent), clarified `self._tmp` / `self.tmp`, and specified `with tempfile.TemporaryDirectory()` for `tests/test_run_recovery_cli.py` | Prevents leaking `run_dir.parent` and avoids missing-import churn (`PR-001`, `PR-002`) |
| `E-02`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Allowed `try...finally: os.unlink(...)` without closing the open `NamedTemporaryFile` handle before calling `perform_gate_answer` or unlinking | Specified writing and closing `Path(td) / "outcome.json"` inside `with tempfile.TemporaryDirectory()` before calling `runner_shared.perform_gate_answer` (or closing before calling and unlinking in `finally` with `missing_ok=True`) | Prevents open-file `PermissionError` on Windows while guaranteeing file deletion (`PR-002`) |
| `E-03`, `## Project conventions discovered (Step 0)`, `## Proposed changes (ordered, validatable)` | Removed `tempfile.mkdtemp` in `tests/test_core_tier_selection.py::_gate_env` without noting the now-unused `import tempfile` | Required removing the now-unused `import tempfile` in `tests/test_core_tier_selection.py` | Prevents unused-import linter rejection at commit time (`PR-004`) |
| `## Proposed changes (ordered, validatable)` Mermaid flowchart | Placed `aw commit` inside node `V` before the `TMPDIR == 0` decision diamond | Split the isolated-`TMPDIR` check before the decision diamond and routed bare `python3 -m pytest` + `aw commit 70ris-cok76` onto the `Yes` branch | Aligns the flowchart with normative `E-04` execution order per technical writing requirement 12(d) (`PR-003`) |
| `E-04`, `## Required tests / validation`, `V-01`..`V-04` | Described isolated-`TMPDIR` pytest checks in prose without an exact command or `ls -A` listing and omitted bare-pytest flag guardrails | Added exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir> <modules>` and `ls -A <fresh-dir>` commands plus bare-pytest flag guardrails | Makes validation commands reproducible and checks dotfiles (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. This plan modifies only temporary-directory and temporary-file teardown inside six existing test files under `tests/`. No specification, CLI option, output format, file format, or configuration key changes.
2. No. None of the six declared `scope_paths` touch modules guarding private data, commits, worktree isolation, merges to main, or the sandbox (`quickpipe.excluded_paths`).
3. Yes (moderate). Four execution items in one task group span six distinct test modules across runner, telemetry, run-recovery, fix-it caps, gate-answer, and core-tier-selection suites as Order 03 of four-child Set `tmpleak`.
4. Yes. All six modified test files are explicitly declared in `.aw/records/meta/70ris-cok76.jsonl` (`scope_paths`, unchanged during review).
5. No. Edits are reversible test-only teardown changes; any broken teardown or assertion failure is caught immediately by the isolated-`TMPDIR` pytest check and bare `python3 -m pytest`.
- Selected tier: `standard` (cross-module test teardown spanning six suites and both `mkdtemp` and `NamedTemporaryFile` leaks; full `R1`, `R2`, `R3`, and `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 41 citations before edit; re-verified after edit), backlog `.aw/records/backlog/graduated/20261222-tmpleak-01-40puz-wod72-tests-leak-tmp-inodes-mkdtemp.backlog.md`, orchestrator `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md`, sibling plans `66jop-cek67`, `72wes-fib69`, and `86cub-hap72` metadata logs (confirming strictly disjoint `scope_paths` and live carrier status), and all six declared test files (`tests/test_oc_runipd.py`, `tests/test_run_analytics_telemetry.py`, `tests/test_run_recovery_cli.py`, `tests/test_fix_it_global_caps.py`, `tests/test_gate_answer_record_released.py`, `tests/test_core_tier_selection.py`) via full AST and line-level audit.
- Verified all seven target sites (`tests/test_oc_runipd.py:6924`, `tests/test_run_analytics_telemetry.py:1007`, `tests/test_run_recovery_cli.py:390,407`, `tests/test_fix_it_global_caps.py:674`, `tests/test_gate_answer_record_released.py:48`, and `tests/test_core_tier_selection.py:308`), all five existing `_gate_env` call sites in `tests/test_core_tier_selection.py` (`L335, 364, 392, 411, 445`, all passing `temp_project / ".suite-locks"`), and zero `@pytest.mark.slow` or `@pytest.mark.livecorpus` markers on any of the leaking tests. Found `PR-001` (`run_dir` child path of `mkdtemp()` parent), `PR-002` (open `NamedTemporaryFile` handles passed to `perform_gate_answer` + `self._tmp` attribute name), and `PR-004` (unused `import tempfile` at `tests/test_core_tier_selection.py:16`).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` (6 files) and `item_dependencies` (`none`) in `.aw/records/meta/70ris-cok76.jsonl`, `aw ipd lint --phase author --agent` (exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact re-derivation convention (zero hardcoded test counts), execution contract in `## Approval and execution gate` (all five required elements present and conformant), and isolated-`TMPDIR` zero-entry satisfiability.
- Fixed `PR-001` (parent-dir cleanup trap in `E-01`), `PR-002` (cross-platform closed-file teardown in `E-02`), `PR-003` (Mermaid flowchart ordering defect), and `PR-004` (exact `TMPDIR` + `--basetemp` + `ls -A` command pattern and bare-pytest flag guardrails).

### Step R3

- Checked: full security and privacy rubric (authentication/authorization, secrets/trust boundaries, file-operation safety, sensitive-data exposure, privileged bypasses).
- No production code, credentials, network calls, or privilege boundaries are modified. Verified that every planned cleanup targets strictly freshly created temporary files or directories (never repo or ambient lock directories) and reinforced temp-only cleanup in Step 0 conventions.

### Step R4

- Checked: correctness and cross-platform failure handling (caught `PR-001` `run_dir.parent` leak trap and `PR-002` open-handle `NamedTemporaryFile` lock hazard on Windows), architecture and KISS (reuses stdlib `tempfile.TemporaryDirectory` and removes dead `mkdtemp` fallback + unused `import tempfile`), anti-regression and invariants (preserves all assertions and existing `atexit`-cleaned template fixtures), right-sizing and conceptual density (4 focused single-concern mechanical E-items across 6 test files within `IPD-Z603` guidance), and `## Spec / documentation sync` truthfulness (`N/A` verified: test-fixture teardown only).

### Step S5

- Checked: `## Open questions` (`No open questions`), `## Deferred / out of scope (with reason)` carriers (`66jop-cek67`, `72wes-fib69`, `86cub-hap72` all verified live in `plans/pending/`), and all four Round 1 findings (`PR-001`..`PR-004`).
- All four findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are required (`questions: []` in the outcome JSON), and one reversible scope-alignment decision (`D-1`) is recorded below.

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every revised section (`Goal`, `E-01`..`E-04`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-01`..`V-04`) for consistency, and introduced no new ambiguities or findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | Parent-directory leak trap in `E-01` for `tests/test_oc_runipd.py` (R4/R2) | `tests/test_oc_runipd.py::OcStreamTrackerOutputModeTests.test_run_opencode_updates_tracker_across_output_modes:6924` | Line 6924 allocates `run_dir = Path(tempfile.mkdtemp()) / f"run-track-{mode}"` inside a loop. `E-01` offered `addCleanup` without distinguishing the `mkdtemp()` parent from child `run_dir`; registering `addCleanup(shutil.rmtree, run_dir, True)` would leak `run_dir.parent` on every mode iteration. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-01` and `Proposed changes` to wrap the parent `mkdtemp()` directory (`with tempfile.TemporaryDirectory() as td: run_dir = Path(td) / f"run-track-{mode}"`, or `addCleanup` on the parent directory, never `run_dir`) (recommendation strength: `strong`). |
| PR-002 | MEDIUM | IN-SCOPE | Cross-platform open-handle unlink hazard in `E-02` and attribute/import precision in `E-01` (R4/R2) | `tests/test_fix_it_global_caps.py::TestPerformGateAnswerCap.test_perform_gate_answer_cap_reached:674`, `tests/test_gate_answer_record_released.py::_drive_gate_answer:48`, `tests/test_run_recovery_cli.py::TestBoundedRetry:204` | Both `NamedTemporaryFile` sites keep the handle open while passing `f.name` to `perform_gate_answer`; unlinking in `finally` without closing first raises `PermissionError` on Windows. Additionally, `TestBoundedRetry.tearDown` cleans `self._tmp` (backing `self.tmp`) and `tests/test_run_recovery_cli.py` does not import `shutil`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Revised `E-02` to prefer writing and closing `Path(td) / "outcome.json"` inside `with tempfile.TemporaryDirectory()` before calling `perform_gate_answer` (or closing before calling and unlinking in `finally` with `missing_ok=True`), and clarified `self._tmp` / `with tempfile.TemporaryDirectory()` in `E-01` and Step 0 (recommendation strength: `strong`). |
| PR-003 | MEDIUM | IN-SCOPE | Mermaid flowchart disagrees with normative execution order (P/R2, technical writing req 12(d)) | `.aw/records/plans/pending/20261222-tmpleak-03-70ris-cok76-add-guaranteed-teardown-to-runner-telemetry-gate-and-tier-se.ipd.md#Proposed changes (ordered, validatable)` | The flowchart bundled `aw commit` into node `V` before the `TMPDIR == 0` decision diamond, depicting a commit before leak verification and a retry loop back through `aw commit`, contradicting `E-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split the flowchart so the isolated-`TMPDIR` zero-leak check precedes the decision diamond and only the `Yes` branch proceeds to bare `python3 -m pytest` and `aw commit 70ris-cok76` (recommendation strength: `strong`). |
| PR-004 | LOW | IN-SCOPE | Technical writing clarity, unused `tempfile` import in `E-03`, and exact validation commands (P/R1/R4) | `.aw/records/plans/pending/20261222-tmpleak-03-70ris-cok76-add-guaranteed-teardown-to-runner-telemetry-gate-and-tier-se.ipd.md#Goal`, `#Required tests / validation`, `#Validation and cross-check (verify before reporting done)`; `tests/test_core_tier_selection.py:16` | `## Goal` stacked a long noun phrase and omitted defining `TMPDIR`; removing line 308's `mkdtemp` leaves `import tempfile` at line 16 of `tests/test_core_tier_selection.py` unused; and `E-04`, `Required tests / validation`, and `V-01`..`V-04` omitted the exact `TMPDIR=<fresh-dir> python3 -m pytest --basetemp=<outside-dir>` + `ls -A` pattern and bare-pytest flag guardrails. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Goal` defining `TMPDIR`, required removing unused `import tempfile` in `E-03`, and added exact `TMPDIR` + `--basetemp` + `ls -A` commands plus bare-pytest flag guardrails across `E-04`, `Required tests / validation`, and `V-01`..`V-04` (recommendation strength: `medium`). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should Order 03 also modify the four module-cached `atexit`-cleaned template `mkdtemp` helpers in `tests/test_oc_runipd.py` (`_clone_base_driver_repo`, `_init_repo_with_conforming_plan`, `_repo_with_statuses`) and `tests/test_fix_it_global_caps.py` (`_get_caps_fixture_template`)? | Keep those four `atexit`-cleaned template helpers untouched in Order 03. | Wire those four module-local template helpers into a custom shutdown registry in Order 03. | `.aw/records/plans/pending/20261222-tmpleak-04-86cub-hap72-harden-session-template-cleanup-suite-tmpdir-containment-and.ipd.md#Deferred / out of scope (with reason)` explicitly defers per-module `atexit`-cleaned template helpers because clean pytest runs already clean them via `atexit` and Order 04 (`86cub-hap72`) contains abnormal runner exits via `suite_cache.py` scoped `TMPDIR`. | yes |
