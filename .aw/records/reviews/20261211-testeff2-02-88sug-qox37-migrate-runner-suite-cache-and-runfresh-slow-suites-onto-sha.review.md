---
subject: 88sug-qox37
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/88sug-qox37.jsonl; use `aw show 88sug-qox37`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 88sug-qox37

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Described `82tac-foz42` as an "open backlog item" | Noted `82tac-foz42` is `graduated` | Factual accuracy (`PR-005`) |
| `E-01`, `V-01`, `## Project conventions`, `## Findings` (`F-01`), `## Proposed changes` item 1 | Instructed routing `_DRIVER_CMD` calls onto `run_cli_inproc` without the `["oc", "runipd", ...]` prefix, `cwd`/`env` forwarding, or `AW_NO_DRIVER_RESTART="1"` guard, and cited 22 CLI/driver subprocesses | Specified `run_cli_inproc(["oc", "runipd", *rest], cwd=repo, env=env)` for `_DRIVER_CMD`, direct `run_cli_inproc(rest, ...)` for `-m agent_workflows`, `AW_NO_DRIVER_RESTART="1"` for full fake-agent runs, exact 18 eligible vs 4 process-boundary counts, and expanded `V-01` `-k` filter to include `DriverTests`, `ReviewPlanRoutingTests`, and `AllSelectorAndFullAutoTests` | Prevent argparse dispatch failures, lost `_profile_store` env, and in-process `os.execv` risk (`PR-001`) |
| `E-03`, `## Project conventions`, `## Findings` (`F-02`), `## Proposed changes` item 2 | Assumed env settings could force single-worker execution on `aw suite` cache misses | Documented that `suite_cache.py::resolve_suite_workers` hard-floors `aw suite` workers at `max(2, cpus // slots)` via `PYTEST_ADDOPTS`, specified `run_cli_inproc(["suite", *args], cwd=repo, env=_fixture_env(extra_env))` and worker-cached default `_init_fixture_repo`, and directed passing `argv=[sys.executable, "-m", "pytest", "-n", "0"]` on direct non-scaling `run_full_suite` calls (preserving `suite_key` parity via `_normalize_argv_after_interpreter`) | Replace impossible env-based single-worker instruction with verified working mechanism (`PR-002`) |
| `E-02`, `V-02`, `E-03`, `V-03`, `E-04`, `V-04` | Hardcoded collected test counts (`175`, `20`, `6`) as `V-*` pass bars and listed 6 test-method names inline in `E-04` | Moved authoring-time counts to context, required re-derived matching before/after pass counts with 0 failures at execution time, and moved the 6 `RunfreshEndToEndTests` method names to `## Proposed changes` item 3 | Satisfy `r2-executability.md:67` re-derivation rule and keep `E-04` concise (`PR-004`, `PR-005`) |
| `E-05`, `V-05`, `## Proposed changes` item 4, Mermaid flowchart | Ran `tools/mutation_probe.py` without committing `E-01`..`E-04` first and did not require verifying `head` or `baseline_failing: 0` | Required committing `E-01`..`E-04` via `aw commit 88sug-qox37 -- ...` first, required pasting `git rev-parse HEAD` alongside JSON proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`, and synchronized the Mermaid diagram | Prevent probing pre-migration `HEAD` (`PR-003`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **No** - modifies three test files only; introduces no production or shared-helper public contract changes.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - modifies only `tests/test_oc_runipd.py`, `tests/test_suite_cache.py`, and `tests/test_runfresh_end_to_end.py`; touches none of the seven guarded production modules.
3. Large or cross-cutting across modules or Set coordination: **No** - 5 E-items across 3 task groups touching 3 test files with `item_dependencies: none`.
4. All modified files listed in `scope_paths`: **Yes** - `scope_paths` declares `['tests/test_oc_runipd.py', 'tests/test_suite_cache.py', 'tests/test_runfresh_end_to_end.py']`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - migrating full fake-agent driver runs in `tests/test_oc_runipd.py` in-process risks `os.execv` replacing the pytest worker if `AW_NO_DRIVER_RESTART` is unset, routing `_DRIVER_CMD` without `["oc", "runipd", ...]` breaks dispatch, misconfiguring `tests/test_suite_cache.py` `argv` breaks `suite_key` parity, and running `tools/mutation_probe.py` before committing validates pre-migration `HEAD`.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md`, `.aw/records/meta/88sug-qox37.jsonl`, backlog `82tac-foz42` (`graduated`), Set `testeff2` orchestrator `91juq-daf71` and siblings (`92naf-nop94`, `15but-vix35`, `57nig-ven20`), `tests/support.py` (`clone_template_git_repo:483-508`, `run_cli_inproc:671-750`), `tests/test_oc_runipd.py` (175 tests, 25 allowlisted, 16 `_DRIVER_CMD` sites with 2 in `StallWatchdogTests`, 4 `sys.executable -m agent_workflows` sites, 2 `ChildTerminationTests` helper spawns, two-commit base setups in `DriverTests`, `ReviewPlanRoutingTests`, `AllSelectorAndFullAutoTests`), `tests/test_suite_cache.py` (20 tests, 7 allowlisted, 17 `_run_aw_suite` calls, `_init_fixture_repo`, `_fixture_env`, `_private_suite_lock_dir`), `tests/test_runfresh_end_to_end.py` (6 tests, 6 allowlisted, `_get_runfresh_base_template:264-300`, `RunfreshEndToEndTests:462-897`), `agent_workflows/cli.py` (`oc runipd` `argparse.REMAINDER` passthrough `L7885-7898`), `agent_workflows/runners/oc.py` (`initialize_run:1965`, `main:5318-5857`), `agent_workflows/suite_cache.py` (`SUITE_CHECK_ARGV:58`, `_normalize_argv_after_interpreter:308-329`, `suite_key:496`, `resolve_suite_workers:795-803`, `build_suite_child_env:1180-1217`, `run_full_suite:1468-1510`), `agent_workflows/runner_shared.py` (`restart_decision:53777-53801`, `reconcile_disposition:56042`), and `tools/mutation_probe.py` (`probe:223-295`).
- Found and fixed `PR-001` (`_DRIVER_CMD` `["oc", "runipd", ...]` dispatch, `cwd`/`env` forwarding, `AW_NO_DRIVER_RESTART="1"`, and 18 vs 22 count), `PR-002` (`resolve_suite_workers` `max(2, ...)` floor vs direct `run_full_suite(..., argv=[..., "-n", "0"])`), `PR-003` (commit before `tools/mutation_probe.py`), `PR-004` (hardcoded test counts), and `PR-005` (`82tac-foz42` status and prose/diagram sync).

### Step R2

- Checked: `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths`, `item_dependencies: none`, `## Required tests / validation`, `## Deferred / out of scope`, `## Open questions`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), zero hardcoded test counts as `V-*` bars after `PR-004`, zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` / `- Carrier-Declined:` entries on all three deferred items, conditional managed-runner vs standalone finalize ownership in `## Approval and execution gate`, and runtime-demonstration reachability for all five `V-*` items (after `PR-003` ordered committing before `tools/mutation_probe.py`).
- Verified `aw ipd lint --phase author --agent` (pre-edit, exit 0, 0 findings) and `aw ipd lint --phase review-finalize --agent` (post-edit, exit 0, 0 findings, `conforming`).

### Step R3

- Checked (full form, `standard` tier):
  - **Identity & authorization**: N/A (test files only).
  - **Process & environment isolation (`PR-001`, `PR-002`)**: `tests/support.py::run_cli_inproc` saves and restores `os.getcwd()`, `os.environ`, `sys.argv`, and `sys.stdin` in a `finally` block; `AW_NO_DRIVER_RESTART="1"` prevents in-process driver tests from calling `os.execv` inside the pytest worker; `AW_SUITE_LOCK_DIR` remains pointed at the per-test temp dir in `tests/test_suite_cache.py`.
  - **Host `.git/config` & worktree safety**: replacing raw `git init`/`git config` in `tests/test_runfresh_end_to_end.py::_get_runfresh_base_template` with `tests/support.py::clone_template_git_repo(tpl, with_commit=False, branch="main")` gains `clean_git_env()`, `--local`, and `rev-parse --absolute-git-dir` guards; `V-02` and `V-04` confirm host `.git/config` is untouched; `tools/mutation_probe.py` runs in a detached temp worktree outside the repo.
  - **Secrets, sensitive data, and commit hygiene**: no hardcoded secrets or sensitive data handling; `## Approval and execution gate` enforces isolated `.aw/worktrees/` execution, path-scoped `aw commit 88sug-qox37 -- <paths>`, and never-push.

### Step R4

- Checked: correctness (`PR-001`..`PR-004`), canonical helper reuse (`tests/support.py::run_cli_inproc`, `tests/support.py::clone_template_git_repo`), anti-regression invariants (retaining `StallWatchdogTests`, `ChildTerminationTests`, and `RunfreshEndToEndTests` real subprocess boundary tests, preserving `suite_key` parity across `-n 0` normalization, and requiring post-commit `tools/mutation_probe.py` proof on all 3 targets), P16 behavioral testing compliance (zero source-inspection unit tests), right-sizing (5 focused E-items, 3 `scope_paths`, 0 `IPD-Z603` advisories), and `## Spec / documentation sync` (`N/A` verified: zero production or spec files modified).

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (all 3 items carry valid `- Carrier:` or `- Carrier-Declined:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T173632Z-4064555/03-88sug-qox37/attempt-1/outcomes/03-88sug-qox37.json`.

### Step S6

- No `E-*` or `V-*` items were added or removed, and neither `scope_paths` nor `item_dependencies` changed. Re-read the revised plan and verified `aw ipd lint --phase review-finalize --agent` exits `0` with 0 findings (`conforming`) and `aw check meta --agent` is clean; zero new findings or ambiguities remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 (Correctness / Architecture) & R1 (References) | `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md:20,52,75`; `tests/test_oc_runipd.py:49,213,355,460,2140,2264,5293,5777,5872,5892,6196-6743`; `agent_workflows/cli.py:7885-7898` | `_DRIVER_CMD` invokes `-m agent_workflows.runners.oc`, not `agent_workflows` CLI, so passing its bare args to `tests/support.py::run_cli_inproc` (`cli.main`) fails argparse unless prefixed with `["oc", "runipd", ...]`. `E-01` also omitted forwarding `cwd`/`env` (`_DRIVER_ENV`, `_profile_store`), omitted `AW_NO_DRIVER_RESTART="1"` to prevent in-process `os.execv` in full fake-agent runs, miscounted 22 CLI/driver subprocesses (actual: 20 total, 18 eligible outside `StallWatchdogTests`), and omitted `DriverTests`/`ReviewPlanRoutingTests`/`AllSelectorAndFullAutoTests` from `V-01`'s `-k` filter. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `V-01`, `## Project conventions`, `F-01`, and `## Proposed changes` item 1 to prefix `_DRIVER_CMD` calls with `["oc", "runipd", ...]`, pass `cwd=repo` and `env=env`, set `AW_NO_DRIVER_RESTART="1"` for full fake-agent runs, record exact 18 eligible vs 4 process-boundary counts, and include all migrated classes in `V-01` (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 (Correctness) & R1 (References) | `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md:32,53,62,76`; `agent_workflows/suite_cache.py::resolve_suite_workers:795-803`, `build_suite_child_env:1180-1217`, `_normalize_argv_after_interpreter:308-329`; `tests/test_suite_cache.py:40-53,342,394,806-858` | `E-03` instructed passing single-worker settings via `_fixture_env` so 1-test dummy `aw suite` cache-miss fixtures avoid multi-worker xdist startup, which is impossible via env vars because `resolve_suite_workers` hard-floors workers at `max(2, cpus // slots)` and `build_suite_child_env` appends `-n <workers>` to the end of `PYTEST_ADDOPTS`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `## Project conventions`, `F-02`, and `## Proposed changes` item 2 to document the `max(2, ...)` floor for `aw suite` misses, migrate `_run_aw_suite` onto `run_cli_inproc(["suite", *args], cwd=repo, env=_fixture_env(extra_env))` and `_init_fixture_repo` onto a worker-cached committed base cloned from `clone_template_git_repo`, and pass `argv=[sys.executable, "-m", "pytest", "-n", "0"]` on direct non-scaling `run_full_suite` calls (`test_reproducible_failure_stored_and_not_served_to_seam`, `test_collection_error_and_corrupt_or_expired_records`), where `_normalize_argv_after_interpreter` preserves exact `suite_key` parity (`D-2`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R2 (Executability / Reachability) & R4 (Verification) | `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md:44-47,132-135`; `tools/mutation_probe.py::probe:223-295` | `tools/mutation_probe.py::probe` creates its detached worktree strictly from committed `HEAD` (`git worktree add --detach wt_dir HEAD`), ignoring uncommitted edits. `E-05` and `V-05` omitted committing `E-01`..`E-04` first and did not verify `head` or `baseline_failing: 0`, risking probing pre-migration tests. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-05`, `## Proposed changes` item 4, `## Required tests / validation`, and `V-05` to require committing `E-01`..`E-04` via `aw commit 88sug-qox37 -- tests/test_oc_runipd.py tests/test_suite_cache.py tests/test_runfresh_end_to_end.py` before probing and pasting `git rev-parse HEAD` alongside JSON outputs proving `head` match, `baseline_failing: 0`, `verdict: "killed"`, and `newly_failing_total > 0`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 (Executability) | `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md:27,34,39,118,123,128`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67` | `E-02`/`V-02` (`all 175 tests`), `E-03`/`V-03` (`all 20 tests`), and `E-04`/`V-04` (`all 6 tests`) hardcoded collected test counts as pass bars instead of re-deriving matching before/after pass counts at execution time per `r2-executability.md:67`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved authoring-time test counts (`175`, `20`, `6`) to context and updated `E-02`..`E-04` and `V-02`..`V-04` to require 0 failures and matching re-derived before/after pass counts at execution time. Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 2, 4, 8, 12) | `.aw/records/plans/pending/20261211-testeff2-02-88sug-qox37-migrate-runner-suite-cache-and-runfresh-slow-suites-onto-sha.ipd.md:12,37,67-79`; `.aw/records/backlog/graduated/20261206-testeff-01-82tac-foz42-wave2-thorough-suite-speedup.backlog.md:1-4` | `## Goal` called `82tac-foz42` "open" (it is `graduated`), `E-04` listed 6 test-method names inline, and the Mermaid diagram did not reflect committing before `E-05` mutation probing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `82tac-foz42` status to `graduated`, moved the 6 `RunfreshEndToEndTests` method names to `## Proposed changes` item 3, standardized `path::Symbol` citations, and synchronized the Mermaid flowchart. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `tests/test_oc_runipd.py` invoke `_DRIVER_CMD` (`-m agent_workflows.runners.oc`) calls through `tests/support.py::run_cli_inproc` safely? | Prefix `_DRIVER_CMD + rest` with `["oc", "runipd", *rest]` (using `cli.py`'s verbatim `argparse.REMAINDER` passthrough to `oc.main`), forward each test's `cwd` and `env`, and set `AW_NO_DRIVER_RESTART="1"` on full fake-agent runs so in-process execution cannot trigger `os.execv`. | Add a separate `run_oc_driver_inproc` helper to `tests/support.py` (rejected: `tests/support.py` is outside `88sug-qox37`'s disjoint `scope_paths` and owned by parallel Order 01 `92naf-nop94`). | `tests/test_oc_runipd.py:49`; `agent_workflows/cli.py:7885-7898`; `.aw/records/plans/pending/20261211-testeff2-00-91juq-daf71-coordinate-set-testeff2-wave-2-thorough-suite-speedup-for-to.ipd.md:74`. | yes |
| D-2 | How should `tests/test_suite_cache.py` avoid unnecessary multi-worker xdist startup on 1-test dummy fixtures without editing out-of-scope `agent_workflows/suite_cache.py`? | Keep `aw suite` CLI misses exercising real `resolve_suite_workers` (`max(2, ...)`) while speeding them up via in-process `_run_aw_suite` and worker-cached `_init_fixture_repo`, and pass `argv=[sys.executable, "-m", "pytest", "-n", "0"]` only on direct non-scaling `suite_cache.run_full_suite` calls (`test_reproducible_failure_stored_and_not_served_to_seam`, `test_collection_error_and_corrupt_or_expired_records`) where `_normalize_argv_after_interpreter` guarantees identical `suite_key`. | Modify `agent_workflows/suite_cache.py::resolve_suite_workers` to allow 1 worker (rejected: out of `scope_paths` and alters production worker-floor contract tested by `test_worker_bound_from_aw_suite_slots`). | `agent_workflows/suite_cache.py::_normalize_argv_after_interpreter:308-329`, `resolve_suite_workers:795-803`, `build_suite_child_env:1180-1217`; `tests/test_suite_cache.py:806-858`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
