---
subject: 80zub-qub21
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/80zub-qub21.jsonl; use aw show 80zub-qub21; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 80zub-qub21

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 58 checks. All three findings (`PR-001` through `PR-003`) were fixed in place with zero remaining open questions and no `scope_paths` or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` item 1, `E-01` items 2-3, `## Project conventions`, `## Findings` (`F-01`), `## Proposed changes` diagram and item 1 | Named `SelectorErrorTests` (pure unit class with no CLI runs) and instructed passing `--quiet` on non-existent live `start`/`resume` calls in `--prepare-only` classes | Replaced `SelectorErrorTests` with `SelectorResolutionTests` and removed the misleading `--quiet` instruction on `--prepare-only` classes | Technical writing Requirements 4, 5, 12(d)-(e), and `PR-001` |
| `## Goal` items 1-2, `E-01` item 4, `E-02` item 2, `## Findings` (`F-01`, `F-03`), `## Proposed changes` diagram and items 1-2 | Passed redundant `--no-verify` alias alongside `--no-validate` in `StallWatchdogTests` and instructed building a second empty-base git repo cache alongside `tests/support.py::clone_template_git_repo` | Simplified `StallWatchdogTests` to `--no-validate` and `--quiet` (noting `Run ID:` prints unconditionally), kept reusing `clone_template_git_repo` in `_get_temp_repo_template`, added `copy_function=shutil.copy` in `_init_temp_repo`, and specified `make_fake_executable` + `register_process_tempdir(..., reset=...)` for `_write_fake_host` | Technical writing Requirements 4, 5, 12(d)-(e), and `PR-002` |
| `E-01` item 1, `E-02` item 1, `E-03`, `## Proposed changes` item 3, `## Required tests / validation`, `V-01`, `V-02` | Omitted `--durations=0` on `tests/test_oc_runipd.py`, used `--durations=10` on `tests/test_ctrlc_prompt_injection.py`, and committed before running `mypy` and `pytest` | Standardized `--durations=0` and `>= 0.5s` call-duration reporting on both files and reordered `E-03` to verify `mypy` and tests before `aw commit` and post-commit mutation probes | Technical writing Requirements 3, 6, and `PR-003` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: `scope_paths` contains only two test files (`tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`) and zero production modules or specifications.
2. Indirectly: modifies regression suites that guard worktree isolation, fail-closed integration guards, stall watchdogs, policy observation, and interactive `SIGINT` prompt injection, where over-broad fixture skips or shortened timers could mask regressions.
3. Moderate: 3 E-items in 3 task groups across 2 test suites, Order 04 of 7-child Set `testeff6` (`61juv-poc94`).
4. Yes: `scope_paths` explicitly declares both modified test files and is strictly disjoint from all parallel siblings in Set `testeff6`.
5. Yes: passing `--quiet` on `--prepare-only` tests asserting `stdout`, applying policy skips to policy-assertion classes, or weakening the 11s slow-start sensitivity floor would break tests or weaken defect detection.

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `80zub-qub21` (0 unresolved across 58 citations), `tests/test_oc_runipd.py` (`_enable_inproc_pinned_and_skip_baseline`, `_skip_opencode_policy_probe`, `DriverTests`, `SelectorResolutionTests`, `SelectorErrorTests`, `StallWatchdogTests`, `WorktreeIsolationTests`, `FailClosedIntegrationGuardTests`, `TestDeferredReattemptBacklogCloseCoordinatorWorktree`, `ReviewsSelectorDocumentedTests`, `LaunchProfileFrozenTurnArgvTests`, `VerifierLaunchFreezeTests`), `agent_workflows/runners/oc.py` (`build_parser`, help text from commit `c2355928e`, `Run ID:` print under `--quiet`, `run_queue`), `agent_workflows/runner_stop.py::handle_interactive_interrupt`, `tests/test_ctrlc_prompt_injection.py` (`_FAKE_HOST_SCRIPT`, `_get_temp_repo_template`, `_init_temp_repo`, `_write_fake_host`, `FAKE_START_DELAY`, `_CONSECUTIVE_INJECTION_LIVENESS_CEILING_SECONDS`), `tests/support.py::clone_template_git_repo`, backlog `24hat-yih93`, orchestrator `61juv-poc94`, and sibling `50kiw-pah77`.
- Verified `SelectorErrorTests` only calls pure `driver.expand_selectors(...)` while `SelectorResolutionTests` calls `run_cli_inproc`; verified `oc.build_parser()` accepts `--no-validate` and `--quiet` and prints `Run ID:` unconditionally; verified `c2355928e` updated `oc.py` help text to `"Every reviewable IPD and spec"` with `"--type ipd"` and `"--type spec"`; verified `clone_template_git_repo` already caches the empty git repository template per worker.

### Step R2

- Checked: `E-01`..`E-03` and `V-01`..`V-03` 1:1 bijection, `scope_paths`, `item_dependencies` (`none`), `## Approval and execution gate` (execution contract, non-stopping scope fence, conditional runner/executor `aw ipd finalize`), `## Deferred / out of scope` carrier (`50kiw-pah77`, live pending plan), mutation probe targets (`agent_workflows/runners/oc.py::run_queue --op raise` and `agent_workflows/runner_stop.py::handle_interactive_interrupt --op return-none`), and runtime-demonstration reachability.
- Fixed the class name mismatch (`PR-001`), removed redundant flag/template cache instructions (`PR-002`), standardized `--durations=0`, and reordered `E-03` to validate before committing (`PR-003`).

### Step R3

- Checked: policy-observation, hardened-sandbox, subprocess-pinning, and POSIX `SIGINT` test boundaries in `tests/test_oc_runipd.py` and `tests/test_ctrlc_prompt_injection.py`.
- Confirmed none of the seven target classes in `tests/test_oc_runipd.py` assert policy observation, confirmed `StallWatchdogTests` keeps real subprocess execution and unchanged timers (`0.3s`, `3.0s`, `8 * 0.5s`), and confirmed `_FAKE_HOST_SCRIPT` writes all state exclusively under per-test `FAKE_STATE_DIR` so sharing the executable script per worker creates zero cross-test contamination.

### Step R4

- Checked: correctness, test isolation, reuse of `tests/support.py::clone_template_git_repo` / `make_fake_executable` / `register_process_tempdir`, anti-regression preservation (zero deleted tests/assertions, intact 11s slow-start floor, synced `c2355928e` help assertion), KISS, right-sizing (3 focused E-items across 2 test files), and `## Spec / documentation sync` truthfulness (confirmed test-only changes aligning with shipped `76hik-sih74` 2.4a).

### Step R5

- Checked: all eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- Confirmed both suites preserve all defect-detection boundaries and back the optimizations with post-commit `tools/mutation_probe.py` killed verdicts.

### Step R6

- Checked: conceptual density and decomposition across `E-01`..`E-03` and 2 `scope_paths`.
- Split-Recommended: no
- Rationale: `E-01` (`tests/test_oc_runipd.py`), `E-02` (`tests/test_ctrlc_prompt_injection.py`), and `E-03` (verify, commit, and mutation probes) each focus on one file/concern and form a compact, cohesive 2-file test-only child plan.

### Step R7

- Checked: orchestrator `61juv-poc94` and sibling plans `68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `15ved-bug88`, `41nuc-cuk50`, and `50kiw-pah77` via `.aw/records/meta/*.jsonl`.
- Confirmed strictly disjoint `scope_paths` across parallel Orders 01 through 06, confirmed Order 07 (`50kiw-pah77`) depends on `executed:80zub-qub21` and owns `tests/slow_allowlist.txt` pruning (`Carrier: 50kiw-pah77`), and confirmed `blocks_release: next` and `from_backlog: 24hat-yih93` match Set `testeff6` conventions.

### Step S5

- Checked: open-question three-way sort under `.aw/system/workflows/askme/askme.md` and disguised prose preconditions (`IPD-Q502`).
- All three findings have Low overall remediation risk and deterministic repository-grounded fixes; zero blocking or non-blocking human decisions remain.

### Pass 2

- Checked: re-read revised `.aw/records/plans/pending/20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md` end-to-end after applying `PR-001` through `PR-003` fixes.
- Confirmed `## Goal`, `E-01`..`E-03`, `## Project conventions`, `## Findings`, `## Proposed changes` (including Mermaid diagram), `## Required tests / validation`, and `V-01`..`V-03` are mutually consistent, all checkboxes remain unchecked with `pending` states, `aw ipd lint --phase review-finalize --agent` passes cleanly, and `aw check citations` passes with 0 unresolved citations.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/R2.G Wrong Target Class & Misleading `--quiet` Instruction | `.aw/records/plans/pending/20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md:27-28` (`E-01` steps 2-3), `tests/test_oc_runipd.py::SelectorErrorTests`, `tests/test_oc_runipd.py::SelectorResolutionTests`, `tests/test_oc_runipd.py::LaunchProfileFrozenTurnArgvTests`, `tests/test_oc_runipd.py::VerifierLaunchFreezeTests` | `E-01` steps 2-3 named `SelectorErrorTests` (which only calls pure `driver.expand_selectors(...)` with zero CLI/runner invocations) instead of `SelectorResolutionTests` (which invokes `run_cli_inproc`), and instructed adding `--quiet` on live `start`/`resume` calls even though those three classes run `--prepare-only` / `status` / error-path `resume` invocations (and `SelectorResolutionTests` asserts `tst001` in `stdout`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `SelectorErrorTests` with `SelectorResolutionTests` across `## Goal`, `E-01` steps 2-3, `## Project conventions`, and `## Proposed changes`, wired `_enable_inproc_pinned_and_skip_baseline(self)` and `_skip_opencode_policy_probe(self)` into those three classes, and removed the misleading `--quiet` instruction on `--prepare-only` calls. Recommendation strength: strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1/R4.C Redundant `--no-verify` Alias & Duplicate Base-Repo Cache | `.aw/records/plans/pending/20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md:29,39` (`E-01` step 4, `E-02` step 2), `agent_workflows/runners/oc.py::build_parser`, `tests/support.py::clone_template_git_repo`, `tests/test_ctrlc_prompt_injection.py::_get_temp_repo_template` | `E-01` step 4 passed both `--no-validate` and its alias `--no-verify` in `StallWatchdogTests`, and `E-02` step 2 instructed building a separate worker-cached empty base git repo even though `_get_temp_repo_template` already calls `tests/support.py::clone_template_git_repo`, which already caches the empty git repository template per worker process. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Simplified `StallWatchdogTests` to `--no-validate` and `--quiet` (noting `Run ID:` prints unconditionally), updated `E-02` step 2 to keep reusing `clone_template_git_repo` in `_get_temp_repo_template`, pass `copy_function=shutil.copy` in `_init_temp_repo`, and cache `fake_oc`/`fake_agy` via `make_fake_executable` and `register_process_tempdir(..., reset=...)` in `_write_fake_host`. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2.G/R4.E Timing Reproducibility & Commit Order | `.aw/records/plans/pending/20261229-testeff6-04-80zub-qub21-optimize-test-oc-runipd-policy-inproc-watchdog-fixtures-sync.ipd.md:26,38,47,125-130`, `.aw/records/backlog/graduated/20261227-testeff5-01-24hat-yih93-wave6-thorough-suite-speedup.backlog.md` | `E-01` step 1, `E-03`, and `V-01` omitted `--durations=0` on `tests/test_oc_runipd.py`, `E-02` step 1 and `V-02` used `--durations=10` instead of `--durations=0` on `tests/test_ctrlc_prompt_injection.py` (omitting the `>= 0.5s` call-duration metric tracked by `24hat-yih93` and Order 07 `50kiw-pah77`), and `E-03` committed edits before verifying `mypy` and `pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized `--durations=0` and `>= 0.5s` call-duration reporting across `E-01`, `E-02`, `E-03`, `## Proposed changes`, `## Required tests / validation`, `V-01`, and `V-02`, and reordered `E-03` to verify `mypy` and test suites before `aw commit` and post-commit mutation probes. Recommendation strength: medium. |
