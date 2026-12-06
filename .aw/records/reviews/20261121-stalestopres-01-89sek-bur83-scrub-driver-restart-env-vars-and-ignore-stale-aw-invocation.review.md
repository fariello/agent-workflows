---
subject: 89sek-bur83
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89sek-bur83.jsonl; use aw show 89sek-bur83; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 89sek-bur83

## Round 1

Reviewed `.aw/records/plans/pending/20261121-stalestopres-01-89sek-bur83-scrub-driver-restart-env-vars-and-ignore-stale-aw-invocation.ipd.md` against backlog `19nim-guc50`, `agent_workflows/runner_shared.py`, `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `agent_workflows/attended_session.py`, `agent_workflows/runner_stop.py`, `conftest.py`, `tests/test_runner_resume_clears_stop.py`, `tests/test_statusline_behavior.py`, `tests/test_runner_startup_timings.py`, `tests/test_commit_run_trailers_env.py`, and spec `76hik-sih74`. The diagnosis is correct and was reproduced at review. Six findings (`PR-001` to `PR-006`), all fixed in place.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Right-sizing (R4) | plan E-04 (original text) | E-04 bundled four independent test surfaces (fixture refactor plus resume regression, three agent-launch child-env assertions, a pytest-subprocess probe, and implicit `resolve_invocation_start` unit coverage) in one item, failing diagnostics (a) through (c) of the conceptual-density check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split into E-04 (fixture helper, resume regression (a), resolver and scrub regression (b)) and new E-06 (child-env regression (c), pytest-session regression (d)); added V-06; E-05 now depends on E-04 and E-06; diagrams, proposed changes, V-01 to V-03, and Scope updated to cite the new letters. |
| PR-002 | HIGH | IN-SCOPE | Executability, unbounded recursion (R2) | plan E-04 (c) original: "a pytest subprocess launched with both variables set sees neither variable and passes `tests/test_runner_resume_clears_stop.py`" | A test inside `tests/test_runner_resume_clears_stop.py` that launches pytest on that same whole file re-collects itself and recurses without bound; the item also did not say how the subprocess observes `os.environ`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-06 (d) now specifies a marker-gated probe test plus a launcher that targets only the probe node id with `-o addopts=` and asserts exit 0 and `1 passed`, and states the no-whole-file rule explicitly. |
| PR-003 | MEDIUM | UNDER-SCOPE | Validation evidence (R2) | plan E-04 Expected outcome "fail against unpatched code"; V-04 original | E-04 promised regressions that fail on unpatched code, but no V-item demanded RED evidence; V-01 cited "new runner_shared regression assertions from E-04" that E-04 never defined. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-04 (b) now defines direct `scrub_driver_restart_env` and `resolve_invocation_start(require_restart_env=True)` assertions; V-04 and V-06 demand RED output, obtained before the production edits or in a temporary base-commit worktree, and forbid `git stash` or reverting files in the checkout. |
| PR-004 | MEDIUM | IN-SCOPE | Live-artifact success criteria (R2 G) | plan E-05 Expected outcome; V-05 original | E-05 required `aw check all --agent` and `aw sanitize --agent` to "pass with zero failures" and V-05 demanded "N passed" lines from both, which neither command prints (both emit `aw.agent/v1` records), and the repository-wide outcome may carry findings this plan does not own. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-05 and V-05 now require no failure or finding introduced by this change, with any pre-existing one shown to reproduce on the base commit (re-derived at execution), and demand the agent result records for those two commands. |
| PR-005 | LOW | IN-SCOPE | Spec sync truthfulness (R4) | `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` "An operator `resume` (when `AW_DRIVER_RESTART` is not set) clears any recorded `driver_restart_refusal`" | The N/A claim did not name the one spec that describes this behavior; the spec already defines a run without `AW_DRIVER_RESTART` as an operator resume, so no edit is needed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Spec / documentation sync now cites spec `76hik-sih74` and states why no amendment is needed. |
| PR-006 | LOW | IN-SCOPE | Precision and scope completeness (R1, P) | `agent_workflows/work_cmd.py` "env=att.child_env()"; `agent_workflows/runner_shared.py::pinned_child_env`; plan E-01 "read only when `AW_DRIVER_RESTART` is truthy when `require_restart_env=True`"; plan E-04 "repeated `env_manual` comprehensions" | E-01's conditional was hard to parse; E-04 named only `env_manual` while `ClearStopRequestHelperTests` uses `env`; the Scope check did not say why `work_cmd`'s interactive session and the driver's short-lived `pinned_child_env()` helper subprocesses are left unscrubbed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded E-01 (keyword-only parameter, explicit condition); E-04 names both variable spellings; Scope check records the deliberately unscrubbed paths and why. Added a cohesion rationale for the six-item count (advisory `IPD-Z603`). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should the extra test surfaces become a separate child plan or a sixth E-item in this plan? | A sixth E-item (E-06) in this plan, with a cohesion rationale. | A second child plan in Set `19nim-guc50` (rejected: it would leave E-01 to E-03 without the regressions that prove them, and the whole change is five files with one root cause). | `aw ipd lint` reports only advisory `IPD-Z603` for six items; plan Scope-Paths lists five files | yes |
| D-2 | Should `work_cmd`'s interactive session and `pinned_child_env()` helper subprocesses also scrub the two variables? | No; leave them unscrubbed and record why in the Scope check. | Scrub inside `pinned_child_env` itself (rejected: it changes every caller, including non-agent helpers, beyond the bug's reach). | `agent_workflows/work_cmd.py` "env=att.child_env()" runs from a human shell; helper subprocesses never call `resolve_invocation_start`; the suite-baseline pytest child is covered by the E-03 `conftest.py` scrub | yes |
| D-3 | How should V-04 and V-06 obtain RED evidence without disturbing a shared checkout? | Run the new tests before applying the production edits, or in a temporary base-commit `git worktree`; never stash or revert. | Require `git stash` of production edits (rejected: AGENTS.md forbids stashing in a shared checkout). | AGENTS.md "Never 'fix' a polluted index with a bare `git reset` or `git stash`" | yes |

### Step T

1. No; no public CLI option, output format, or spec changes; `resolve_invocation_start` gains a keyword-only parameter with a backward-compatible default.
2. No; the plan touches runner environment construction, not commit, merge, worktree-isolation, or sandbox guards.
3. Moderately; six E-items in two task groups across five files sharing one root cause.
4. Yes; `- Scope-Paths:` names five files, no `.spec.md`.
5. Yes, moderately; a wrong gate could make a self-restart clear a live stop request or lose elapsed-time continuity, which other runner code depends on.

### Step R1

- Checked: every symbol cited in the plan. `runner_shared.restart_on_new_code_if_needed` sets `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL`; `runner_shared.resolve_invocation_start` reads `AW_INVOCATION_START_WALL` first with no `AW_DRIVER_RESTART` check; `runner_shared.track_startup_timings` calls `resolve_invocation_start()`; `runner_shared.run_attended_turn` passes `att.child_env(extra_env)` (a plain `os.environ` copy); `agy_runipd.run_agy_turn` and `oc_runipd.run_opencode` call `pinned_child_env()` and pop other inherited keys but not these two; `agy_runipd.main` and `oc_runipd.main` call `runner_shared.resolve_invocation_start()`; `runner_stop.reset_deferred_request` exists; `conftest.py` pops the listed session keys and defines `_restore_home_sandbox`; `TestCwdBadgeAndOptionARunId.test_resolve_invocation_start_mono_preserves_script_start` calls `resolve_invocation_start_mono` with an explicit dict. Commits `a166b272c` and `b61073951` resolve. F-04 reproduced: `AW_DRIVER_RESTART=1 AW_INVOCATION_START_WALL=<now-300> python3 -m pytest tests/test_runner_resume_clears_stop.py -o addopts="" -p no:randomly -q --no-cov` gave `3 failed, 10 passed`, the same three tests.

### Step R2

- Checked: E/V bijection (now six to six), Scope-Paths against every edited file, dependencies (none external), concrete evidence in every V-item, and reachability. V-02 and V-03 demand observed runtime behavior: manual resume clearing is produced by `agy_runipd.main`/`oc_runipd.main` through `runner_shared.clear_stale_stop_request_on_manual_resume`, and the pytest-session observation is produced by the E-06 (d) probe. Execution contract present: scope fence without a stop clause, honesty rule, `aw commit 89sek-bur83`, never push, conditional finalize ownership.

### Step R3

- Checked: the change removes two variables from child environments and narrows when one is trusted; no secrets, auth, or new inputs. Trust-boundary note: `AW_INVOCATION_START_WALL` is parsed with `float()` inside a `try`; unchanged. No finding.

### Step R4

- Checked: invariants. Self-restart must preserve `stop-request.json` and elapsed time (covered by regression (a) and by `tests/test_driver_restart.py` in E-05); manual resume must clear an older stop file (regression (a)); explicit-env callers of `resolve_invocation_start_mono` keep current behavior (default `require_restart_env=False`, `tests/test_statusline_behavior.py` in E-05). Reuses existing pop-before-spawn pattern in both drivers. The suite-cache exclusion is justified. Spec sync addressed in `PR-005`.

### Step S5

- Checked: the plan has no open questions; review-created questions were resolved from repository evidence and recorded as `D-1` to `D-3`, all reversible. No finding at or above `HIGH` is left open.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| E-01 | "read only when `AW_DRIVER_RESTART` is truthy when `require_restart_env=True`" | keyword-only parameter; when `True`, read only if `AW_DRIVER_RESTART` is non-empty | Double "when" was ambiguous |
| E-04 | "repeated `env_manual` comprehensions" | names both `env` and `env_manual` comprehensions by class | Incomplete identifier list |
| E-05 / V-05 | "pass with zero failures"; "N passed" from `aw check`/`aw sanitize` | no introduced failure or finding; agent result records | Unsatisfiable evidence demand |
| Spec / documentation sync | bare N/A | N/A citing spec `76hik-sih74` rule | Substantiate the claim |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (`run-20261204T173843Z-3287941`) after `89sek-bur83` was demoted from `approved` to `to-review` (`stale-review`). The target plan `.aw/records/plans/pending/20261121-stalestopres-01-89sek-bur83-scrub-driver-restart-env-vars-and-ignore-stale-aw-invocation.ipd.md` was committed and unmodified, so no pre-review snapshot commit was made. Preflight `aw ipd lint --phase author --agent` returned `clean` (`0` errors, `0` warnings, `3` info advisories: `IPD-Z603` justified by cohesion rationale and `2` `IPD-C802` em dashes).

Static inspection against current HEAD confirmed all four production gaps remain live: `runner_shared.DRIVER_RESTART_ENV_VARS` and `scrub_driver_restart_env` are absent, `runner_shared.resolve_invocation_start` still reads `AW_INVOCATION_START_WALL` without `require_restart_env`, `runner_shared.run_attended_turn`, `agy_runipd.run_agy_turn`, `oc_runipd.run_opencode`, and `conftest.py` do not scrub the two variables, and `ClearStopRequestHelperTests` still strips only `AW_DRIVER_RESTART`. Commit `5079765c0` already updated `env_manual` in the two resume test classes to strip both keys (so the 13 existing tests currently pass under leaked env), which made `E-04`/`F-03`/`F-04` factually stale (`PR-201`). Four findings (`PR-201` through `PR-204`) were fixed in place.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Step T

1. No: no public CLI option, output format, or spec changes; `resolve_invocation_start` gains a keyword-only parameter with a backward-compatible default (`require_restart_env: bool = False`).
2. No: touches runner child-environment construction and pytest env scrubbing rather than commit, merge, worktree-isolation, or sandbox guards.
3. Moderately: six E-items in two task groups across five files sharing one root cause.
4. Yes: `scope_paths` (inspected via `aw show 89sek-bur83`) names all five files (`agent_workflows/runner_shared.py`, `agent_workflows/agy_runipd.py`, `agent_workflows/oc_runipd.py`, `conftest.py`, `tests/test_runner_resume_clears_stop.py`).
5. Yes, moderately: a wrong gate could make a self-restart clear a live `stop-request.json` or lose elapsed-time continuity.

Tier: standard.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-04`, `F-03`, `F-04` | Stated `env_manual` in the two resume classes still stripped only `AW_DRIVER_RESTART` and that the 3 existing tests still fail on HEAD | Notes commit `5079765c0` updated `env_manual` in the two resume classes (masking the still-live production bug on existing tests) while `ClearStopRequestHelperTests` still strips only `AW_DRIVER_RESTART` and regressions (a)-(d) reproduce RED on current HEAD | PR-201 |
| `E-05`, `Proposed changes` #6, flowchart, `Required tests`, `V-05` | Omitted `make typecheck` | Added `make typecheck` for the three modified `agent_workflows/` modules | PR-203 |
| `Concern`, `Approval and execution gate` | Omitted standalone `aw ipd begin 89sek-bur83`; used legacy `- Status:` / `- Scope-Paths:` / `- Blocks-Release:` bullet names | Added standalone `aw ipd begin 89sek-bur83 --actor <agent/model>` and post-cutover metadata-log field names (`status`, `scope_paths`, `item_dependencies`, `blocks_release`) | PR-202 |
| Checklist line 60, `Validation and cross-check` intro | Retained `Add further leaves as - [ ] E-NEW` boilerplate line and two `IPD-C802` em dashes | Removed `E-NEW` boilerplate line and replaced both em dashes with parentheses | PR-204 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining. Every cited symbol, commit, and behavior was verified at current HEAD. | - | - | - |

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`restart_on_new_code_if_needed:45092`, `resolve_invocation_start:45118`, `resolve_invocation_start_mono:45160`, `track_startup_timings:45368`, `run_attended_turn:28424`), `agent_workflows/agy_runipd.py` (`run_agy_turn:2500`, `main:4574`), `agent_workflows/oc_runipd.py` (`run_opencode:2662`, `main:5762`), `conftest.py` (import-time scrubs lines 389-412, `_restore_home_sandbox:464`), `tests/test_runner_resume_clears_stop.py` (lines 76-160 and 270-792), `tests/test_driver_restart.py`, `tests/test_runner_startup_timings.py`, `tests/test_statusline_behavior.py`, `tests/test_commit_run_trailers_env.py`, `tests/test_agent_user_config_containment.py`, `agent_workflows/suite_cache.py`, `Makefile`, and backlog `19nim-guc50`.
- Found factual drift in `E-04`/`F-03`/`F-04` after commit `5079765c0` (`PR-201`). Fixed in place.

### Step R2

- Checked: E/V bijection 6/6 (`E-01..E-06` <-> `V-01..V-06`), `highest_e_allocated: 06`, acyclic dependencies, `scope_paths` (5 files), `item_dependencies: []`, `from_backlog: 19nim-guc50`, `blocks_release: next`, carrier obligations (`Carrier-Declined` on both Deferred rows), runtime reachability of `V-01..V-06`, and execution gate.
- Found missing standalone `aw ipd begin` and legacy bullet labels (`PR-202`) plus leftover `E-NEW` template line (`PR-204`). Fixed in place.

### Step R3

- Checked: full security/privacy rubric. Removing `AW_DRIVER_RESTART` and `AW_INVOCATION_START_WALL` from child environments and gating `AW_INVOCATION_START_WALL` on `AW_DRIVER_RESTART` narrows trust boundaries without introducing secrets, privilege bypasses, or new untrusted inputs; `float()` parsing remains inside `try/except`; `E-05` runs `aw sanitize --agent`. No security finding.

### Step R4

- Checked: correctness and data integrity, architecture/reuse (shared `scrub_driver_restart_env` and existing pop-before-spawn pattern in both drivers), anti-regression invariants (self-restart preserves `stop-request.json` and elapsed time; manual resume clears older stop file; explicit-env `resolve_invocation_start_mono` default preserved), verification (`make typecheck` added in `PR-203`), right-sizing (6 focused E-items with cohesion rationale for `IPD-Z603`), and spec/doc sync (spec `76hik-sih74` cited truthfully).

### Step S5

- Checked: `## Open questions` (`No open questions.`). Zero human decisions needed; Round 2 decisions are reversible and recorded below.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | MEDIUM | IN-SCOPE | R1 References / Factual drift | `tests/test_runner_resume_clears_stop.py:270,342,428,578,676,735,792` (commit `5079765c0`); leaked-env pytest run returned `13 passed in 0.75s` | `E-04`, `F-03`, and `F-04` claimed `env_manual` in the two resume classes still stripped only `AW_DRIVER_RESTART` and that the 3 existing tests still failed on HEAD; `5079765c0` already patched `env_manual`, while `ClearStopRequestHelperTests` (`env`) and all production leaks remain live. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `F-03`, and `F-04` to match current HEAD accurately while keeping `_manual_resume_env()` unification and RED regressions (a)-(d); strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R2 Lifecycle | `89sek-bur83` `Approval and execution gate` lines 181-189; `aw ipd finalize --help`; `.aw/records/meta/89sek-bur83.jsonl` | Gate omitted standalone `aw ipd begin 89sek-bur83 --actor <agent/model>` and used legacy bullet names (`- Status:`, `- Scope-Paths:`, `- Blocks-Release:`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added standalone `aw ipd begin 89sek-bur83` to `POST-GATE LIFECYCLE` and updated metadata references to post-cutover `aw show 89sek-bur83` field names; strength: very strong. |
| PR-203 | MEDIUM | IN-SCOPE | R4 Verification | `Makefile` (`typecheck: python3 -m mypy agent_workflows`); `89sek-bur83` `E-05` line 55, `V-05` line 168 | `E-05`, `Required tests`, and `V-05` omitted `make typecheck` despite adding typed helpers and keyword-only parameters across three `agent_workflows/` modules. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `make typecheck` to `E-05`, `Proposed changes` #6, flowchart, `Required tests`, and `V-05`; strength: strong. |
| PR-204 | LOW | IN-SCOPE | Proofreading / Lint hygiene | `89sek-bur83` line 60 (`E-NEW` template line); `aw ipd lint --phase author --agent` (`2` `IPD-C802` advisories on line 149) | Plan retained the scaffold `E-NEW` boilerplate line and two em dashes (`IPD-C802`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the `E-NEW` boilerplate line and replaced both em dashes with parentheses; strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `E-04` still extract `_manual_resume_env()` now that commit `5079765c0` patched `env_manual` in two classes? | Yes: `ClearStopRequestHelperTests` still strips only `AW_DRIVER_RESTART`, and unifying all three classes onto `_manual_resume_env()` removes duplication and fixes the helper class | Edit only `ClearStopRequestHelperTests` (rejected: leaves 7 duplicated dict comprehensions across the file) | `tests/test_runner_resume_clears_stop.py:76-160,270-792`; PR-201 | yes |
| D-2 | Should `E-05`/`V-05` include `make typecheck`? | Yes: `89sek-bur83` edits three core `agent_workflows/` modules (`runner_shared.py`, `agy_runipd.py`, `oc_runipd.py`) | Omit `make typecheck` (rejected: leaves new typed signatures unchecked by `mypy`) | `Makefile`; PR-203 | yes |
| D-3 | Review tier for Round 2 | standard | simple, complex | Step T answers 3 and 5 | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: .aw/records/plans/pending/20261121-stalestopres-01-89sek-bur83-scrub-driver-restart-env-vars-and-ignore-stale-aw-invocation.ipd.md (reviewed; APPROVE WITH REVISIONS APPLIED; PR-201..PR-204 FIXED)
- NOT REVIEWED: (none)
