---
subject: 55got-wup99
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/55got-wup99.jsonl; use `aw show 55got-wup99`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 55got-wup99

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Long first sentence; cited unqualified `_default_replace`; stated backlog `89sav-fox84` is `open`; claimed unexpected values "never mutate restart state" unconditionally | Short complete sentences; cites `agent_workflows/runner_shared.py::_default_replace`; describes `89sav-fox84` as `graduated`; scopes guarantee to not entering the restart path, recording restart events, releasing the lock early, or calling `replace` | Technical writing Req 2, factual accuracy, and Section 11.1 citations (`PR-003`, `PR-005`) |
| `E-01`, `## Proposed changes`, `V-01` | Claimed unrecognized decisions raise `ValueError` "without mutating restart counters or run state" / "before ... mutating `driver_restarts` / `driver_restarts_without_progress` / `driver.loaded_code`" | Scopes docstring and expected outcome to raising `ValueError` before entering the restart path (no `driver_restarts` increment, no restart-path update to `driver_restarts_without_progress` or `driver.loaded_code`, no `driver-restarted` or `driver-restart-unavailable` event, no early run-lock release, and no `replace` call) | Avoids overclaiming past the pre-decision forward-progress streak reset at `agent_workflows/runner_shared.py::restart_on_new_code_if_needed:54124-54126` (`PR-003`) |
| `E-02`, `V-02` | Asserted `runner_shared.held_run_lock(run_dir)` stays non-None inside `with runner_shared.locked_run(run_dir):` as proof the helper did not release the lock early; set `AW_NO_DRIVER_RESTART="1"` without specifying `mock.patch.dict`; named only `oc_runipd.run_queue` and `agy_runipd.run_queue` | Requires asserting inside `with locked_run(run_dir):` that `lock = held_run_lock(run_dir)` is non-None, `lock.released` is `False`, `lock.holds_current_path()` is `True`, and `platform_lock.acquire(run_dir / "driver.lock")` raises `platform_lock.LockBusy`, then after exit `held_run_lock(run_dir)` is `None` and `platform_lock.acquire` succeeds; specifies `mock.patch.dict(os.environ, {"AW_NO_DRIVER_RESTART": "1"})`; links `oc_runipd`/`agy_runipd` to canonical runner module paths | Fixes vacuous lock-held assertion (`PR-001`) and improves citation precision (`PR-005`) |
| `## Findings` (`F-01`, `F-03`, `F-04`), `## Scope check`, `OQ-01` | Cited nonexistent `agent_workflows/runner_shared.py::run_queue`; named only `oc` and `agy` host runners; cited `00abdec4c` without relationship to reviewed `HEAD` | Cites `agent_workflows/runner_shared.py::run_queue_core` and all four delegating host runners (`oc.py`, `agy.py`, `codex.py`, `kiro.py`); notes `00abdec4c` is an ancestor of reviewed `HEAD` `1d5257cef` (unchanged on both scope files) | Reference accuracy (`PR-002`, `PR-005`) |
| `## Spec / documentation sync` | Named `76hik-sih74` Section 5.3b without exact heading anchor | Cites `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md#5.3b A run is judged by the toolkit code its own items have landed` (points 2 and 5) | Section 11.1 Markdown anchor (`PR-005`) |
| `V-03` | Used hardcoded collected test count `(at least 21 passed total)` as validation bar | Requires re-deriving the collected test set at execution time with 0 failures, 0 errors, 0 skips, and both new fail-closed behavioral tests shown as `PASSED` | R2 re-derivation convention (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. The plan adds an internal fail-closed `ValueError` guard for unrecognized return values outside the already-documented four-value vocabulary `("none", "unavailable", "limit-reached", "restart")` of `agent_workflows/runner_shared.py::restart_decision`. It changes no spec, CLI option, output format, file format, or configuration key.
2. No. It edits only `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` and `tests/test_driver_restart.py`, touching none of the guarded modules (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. No. Three execution items across three task groups touching one production function and one test file.
4. Yes. `scope_paths` is `["agent_workflows/runner_shared.py", "tests/test_driver_restart.py"]` (inspected via `aw show 55got-wup99` and `.aw/records/meta/55got-wup99.jsonl`).
5. Yes. `agent_workflows/runner_shared.py::restart_on_new_code_if_needed` executes on every queue loop iteration across all four host runners and controls run-lock release and process replacement (`os.execve` / `subprocess.call`), so an error in the guard condition could break legitimate restarts or fail to stop a restart loop.
- Selected tier: `standard` (matching Q5 = yes, the plan's `- Size assessment: standard`, and its release-blocking bug scope under `89sav-fox84`).

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/runner_shared.py` (module-level first-party imports lines 173-187; `held_run_lock` line 514; `verifier_session_collision_refusal_text` lines 39455-39467; `run_lock` lines 53677-53740; `locked_run` line 53743; `restart_decision` lines 53779-53804; `_default_replace` lines 53850-53858; `restart_on_new_code_if_needed` lines 54091-54246; `run_queue_core` lines 68265 and 68579), `agent_workflows/runner_shutdown.py::RunLockHandle.release` (lines 346-374), `agent_workflows/platform_lock.py`, `agent_workflows/runners/oc.py` (`run_queue` line 4539, `main` line 5841), `agent_workflows/runners/agy.py` (`run_queue` line 3608, `main` line 4633), `agent_workflows/runners/codex.py` (`run_queue` line 2423, `main` line 3314), `agent_workflows/runners/kiro.py` (`run_queue` line 2164, `main` line 3132), `tests/test_driver_restart.py` (19 tests collected via `--collect-only`, `DriverRestartBoundaryTests` line 392, no `@pytest.mark.core` or `@pytest.mark.slow`), `tests/test_runfresh_end_to_end.py` (`pytestmark = pytest.mark.slow` line 37), `conftest.py::pytest_collection_modifyitems` (line 139), `pyproject.toml` `[tool.pytest.ini_options]`, `tools/mutation_probe.py` (`return-none` lines 26 and 113), `GUIDING_PRINCIPLES.md` (P16), backlog `89sav-fox84` (`.aw/records/backlog/graduated/20261219-fail-closed-in-01-89sav-fox84-fail-closed-in-runner-shared-restart-on-new-code-i.backlog.md` and `.aw/records/meta/89sav-fox84.jsonl`, status `graduated`, `blocks_release: next`, `work_kind: bug`), spec `76hik-sih74` Section 5.3b (`#5.3b A run is judged by the toolkit code its own items have landed`), commit `00abdec4c` (ancestor of `HEAD` `1d5257cef` with zero diff on scope files), and `.aw/records/meta/55got-wup99.jsonl`.
- Found nonexistent symbol `agent_workflows/runner_shared.py::run_queue` and incomplete host-runner list (`PR-002`), pre-decision forward-progress reset omitted from `E-01` docstring wording (`PR-003`), vacuous lock-held test check (`PR-001`), and minor citation/status drift (`PR-005`). All resolved in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-03` <-> `V-01`..`V-03`), `scope_paths`, `item_dependencies: none`, every `V-*` evidence demand, runtime-demonstration reachability, `## Approval and execution gate` execution contract, `## Open questions`, and deterministic lint checkpoints.
- Bijection holds 1:1, `scope_paths` matches all planned work files, and `item_dependencies: none` is accurate (sole plan in Set `restartguard`).
- `E-02` / `V-02` contained a vacuous lock-still-held check (`held_run_lock(run_dir)` stays non-None even after `lock.release()`, `PR-001`), and `V-03` carried a hardcoded collected test count `(at least 21 passed total)` violating the R2 re-derivation convention (`PR-004`). Both fixed in place.
- All `V-*` demands are reachable by construction (diffs, pytest runs, commit output). No disguised human preconditions (`IPD-Q502`). Execution contract in `## Approval and execution gate` is complete (resolved open questions, scope fence with `--scope-reason`, honesty rule, path-scoped `aw commit`, never push, and conditional runner vs. hand-run `aw ipd finalize` forbidding raw `git mv`).
- Lint: `aw ipd lint --phase author --agent` before edits returned `outcome: clean`, exit 0, 0 findings; `aw ipd lint --phase review-finalize --agent` after edits confirmed clean.

### Step R3

- Checked (full form):
  - Identity and authorization: internal guard inside `restart_on_new_code_if_needed`; no external caller or auth boundary changes.
  - Secrets and trust-boundary inputs: `ValueError(f"Unexpected restart decision: {decision!r}")` formats only the internal decision value; no secrets, credentials, or PII are logged or exposed.
  - Commands, files, and outbound calls: failing closed prevents unintended `os.execve` / `subprocess.call` process replacement and unbounded restart loops.
  - Logging, errors, and abuse controls: closes a fail-open bypass of `AW_NO_DRIVER_RESTART=1` and the 20-restart consecutive no-progress limit; `ValueError` propagates cleanly to `handle_unexpected_runner_failure` across all four host runners.
- No security or privacy finding.

### Step R4

- Checked:
  - Correctness and data integrity: guard placement right after `if decision == "limit-reached":` preserves all four valid decisions (`"none"`, `"unavailable"`, `"limit-reached"`, `"restart"`), stops before lock inspection/release and restart-path state writes, and fails closed deterministically. Docstring wording tightened to reflect the pre-decision forward-progress reset (`PR-003`).
  - Architecture and operability: reuses the module's existing `raise ValueError(...)` pattern (`verifier_session_collision_refusal_text`) and adds no module-level first-party import to `agent_workflows/runner_shared.py`.
  - Anti-regression and domain invariants: existing 19 tests in `tests/test_driver_restart.py` pin valid paths; two new behavioral tests pin direct helper and host `run_queue` fail-closed paths without source-code inspection (`GUIDING_PRINCIPLES.md` P16). Replacing the vacuous lock-held assertion (`PR-001`) makes the direct test genuinely sensitive to early lock release.
  - KISS and right-sizing: minimal 2-line guard + 1-sentence docstring + 2 behavioral tests. Each E-item owns one focused concern in one file/pass; no split needed.
  - Spec and documentation sync: verified against `76hik-sih74` Section 5.3b points 2 and 5; no spec or doc update required.

### Step S5

- Checked: `## Open questions` (`OQ-01` already `Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in backlog `89sav-fox84`, `verifier_session_collision_refusal_text`, and `run_queue_core`'s break condition), all five findings raised in Round 1, and whether any decision requires human input.
- All five findings (`PR-001` through `PR-005`) have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`.
- One reversible scope judgement call (`D-1`: keep queue-level tests on `oc_runipd` and `agy_runipd` matching `tests/test_driver_restart.py` while documenting all four delegating host runners) was resolved from repository evidence and recorded in `### Decisions`. No human question is needed, and the outcome JSON records `"questions": []`.

### Step S6

- Checked: review edits added or removed zero `E-*` or `V-*` items, left `scope_paths` and `item_dependencies` unchanged, and introduced no new open questions or structural ambiguities. One review pass is sufficient.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Behavioral test validity (R2/R4, `GUIDING_PRINCIPLES.md` P16) | `.aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` `E-02`, `V-02`; `agent_workflows/runner_shared.py::run_lock:53733-53739`; `agent_workflows/runner_shutdown.py::RunLockHandle.release:346-374` | `E-02` and `V-02` asserted `runner_shared.held_run_lock(run_dir)` stays non-None inside `with runner_shared.locked_run(run_dir):` as proof the helper did not release the lock early. Because `RunLockHandle.release` drops the OS lock and sets `released = True` without popping `_HELD_RUN_LOCKS` (which pops only in `run_lock`'s `finally`), that assertion passes vacuously even if the helper released the lock early. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` and `V-02` to assert inside `with locked_run(run_dir):` that `lock = held_run_lock(run_dir)` is non-None, `lock.released` is `False`, `lock.holds_current_path()` is `True`, and `platform_lock.acquire(run_dir / "driver.lock")` raises `platform_lock.LockBusy`, then after exit `held_run_lock(run_dir)` is `None` and `platform_lock.acquire` succeeds; also specified `mock.patch.dict(os.environ, {"AW_NO_DRIVER_RESTART": "1"})` in `E-02` item 2 and `V-02`. |
| PR-002 | MEDIUM | IN-SCOPE | Reference accuracy (R1) | `.aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` `F-03`, `F-04`, `## Scope check`, `OQ-01`; `agent_workflows/runner_shared.py::run_queue_core:68265`; `agent_workflows/runners/codex.py::run_queue:2423`; `agent_workflows/runners/kiro.py::run_queue:2164` | `F-03`, `F-04`, `## Scope check`, and `OQ-01` cited nonexistent symbol `agent_workflows/runner_shared.py::run_queue` instead of `agent_workflows/runner_shared.py::run_queue_core`, and listed only `oc` and `agy` instead of all four host runners (`oc.py`, `agy.py`, `codex.py`, `kiro.py`) delegating to `run_queue_core` and `handle_unexpected_runner_failure`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `F-03`, `F-04`, `## Scope check`, and `OQ-01` to cite `agent_workflows/runner_shared.py::run_queue_core` and all four host runner entry points (`oc.py`, `agy.py`, `codex.py`, `kiro.py`). |
| PR-003 | MEDIUM | IN-SCOPE | Docstring and behavior accuracy (R1/R4) | `.aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` `## Goal`, `E-01`, `## Proposed changes`, `V-01`; `agent_workflows/runner_shared.py::restart_on_new_code_if_needed:54120-54126` | `E-01` bullet 2 and `Expected outcome` claimed an unrecognized decision raises `ValueError` "without mutating restart counters or run state". When `progressed` is `True` and `driver_restarts_without_progress != 0`, lines 54124-54126 reset `driver_restarts_without_progress` to `0` and save state before `restart_decision` is called. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `## Goal`, `E-01`, `## Proposed changes`, and `V-01` so the docstring and expected outcome accurately scope the guarantee to raising `ValueError` before entering the restart path (no `driver_restarts` increment, no restart-path update to `driver_restarts_without_progress` or `driver.loaded_code`, no `driver-restarted` or `driver-restart-unavailable` event, no early run-lock release, and no `replace` call). |
| PR-004 | MEDIUM | IN-SCOPE | Validation re-derivation convention (R2) | `.aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` `V-03`; `.aw/system/workflows/plan-review/steps/r2-executability.md` | `V-03` item 1 used a hardcoded collected test count `(at least 21 passed total)` as a validation bar, violating the R2 rule that collected test counts are artifacts of test organization and must be re-derived at execution time rather than serving as a V-item bar. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `(at least 21 passed total)` from `V-03` item 1 and required execution-time re-derivation of the collected test set with 0 failures, 0 errors, 0 skips, and both new fail-closed behavioral tests shown as `PASSED`. |
| PR-005 | LOW | IN-SCOPE | Proofreading, citations, and backlog status (P/R1) | `.aw/records/plans/pending/20261219-restartguard-01-55got-wup99-fail-closed-on-unexpected-decision-in-restart-on-new-code-if.ipd.md` `## Goal`, `E-02`, `F-01`, `## Spec / documentation sync`, `V-02`; `.aw/records/meta/89sav-fox84.jsonl:2` | `## Goal` called `89sav-fox84` `open` (it is `graduated`), cited unqualified `_default_replace`, and combined multiple clauses into one long sentence; `F-01` omitted the relationship of `00abdec4c` to reviewed `HEAD` `1d5257cef`; `## Spec / documentation sync` omitted the exact heading anchor for `76hik-sih74` Section 5.3b; and `E-02`/`V-02` did not link `oc_runipd`/`agy_runipd` to their canonical runner modules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `## Goal` into short complete sentences with `graduated` status and qualified `_default_replace`, clarified `00abdec4c` as ancestor of `1d5257cef` in `F-01`, added the exact `76hik-sih74` Section 5.3b heading anchor, and linked `oc_runipd`/`agy_runipd` to `agent_workflows/runners/oc.py::run_queue` and `agent_workflows/runners/agy.py::run_queue`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-02` item 2 expand beyond `oc_runipd.run_queue` and `agy_runipd.run_queue` to also test `codex.run_queue` and `kiro.run_queue`, since all four host drivers delegate to `runner_shared.run_queue_core`? | Keep `E-02` item 2 testing `oc_runipd.run_queue` and `agy_runipd.run_queue`, while accurately documenting all four delegating host drivers in `F-03`, `F-04`, `## Scope check`, and `OQ-01`. | Add `codex` and `kiro` imports and queue-level test cases to `tests/test_driver_restart.py::DriverRestartBoundaryTests`. | Every existing host-level test in `tests/test_driver_restart.py` (`FakeReplacementTests` and `DriverRestartBoundaryTests.test_manual_resume_clears_refusal_while_self_restart_preserves`) tests `oc_runipd` and `agy_runipd`, and all four host `run_queue` wrappers delegate directly to `agent_workflows/runner_shared.py::run_queue_core` (`agent_workflows/runners/oc.py::run_queue:4539`, `agent_workflows/runners/agy.py::run_queue:3608`, `agent_workflows/runners/codex.py::run_queue:2423`, `agent_workflows/runners/kiro.py::run_queue:2164`). | yes |
