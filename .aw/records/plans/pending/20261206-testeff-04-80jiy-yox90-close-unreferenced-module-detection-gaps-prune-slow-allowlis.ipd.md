---
id: 80jiy-yox90
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/80jiy-yox90.jsonl; use `aw show 80jiy-yox90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Close unreferenced module detection gaps, prune slow_allowlist, and verify Set targets

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the three direct-test coverage gaps surfaced during `/assess testing` (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, and `agent_workflows/run_analytics_attempts.py`), prune stale and now-fast entries from `tests/slow_allowlist.txt` (645 entries at authoring time), and execute whole-Set runtime and conformance verification for plan Set `testeff` after Orders 01-03 (`37vah-sat71`, `49sem-geh94`, and `23qaj-keg13`) merge. This implementation plan document (IPD) is Order 04 of Set `testeff` (orchestrated by `67zox-yed93`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Close unreferenced module detection gaps

- [x] E-01 Create compact, fast behavioral tests (with module-level `pytestmark = pytest.mark.core`, zero AST/source-reading assertions per `GUIDING_PRINCIPLES.md` P16) in `tests/test_cli_vocab_and_lazy.py` covering `agent_workflows/_cli_vocab.py` (re-export parity with `run_viewer.RUNS_VIEWER_LEAF_NAMES`, `completion.SUPPORTED_SHELLS`, `backlog.BACKLOG_*`, and `lifecycle_dirs.LIFECYCLE_SUBDIRS["backlog"]`, plus zero heavy transitive imports such as `runner_shared`, `platform_lock`, or `check_engine` in a fresh import check) and `agent_workflows/_lazy.py` (`LazyModule` / `lazy_module`: deferred import until first attribute access, non-triggering `repr` before load vs. module `repr` after load, single-load caching, `__getattr__`/`__setattr__`/`__delattr__`/`__dir__` forwarding, `ModuleNotFoundError` on missing module, and `AttributeError` on missing attribute).
  - Depends on: none
  - Expected outcome: `tests/test_cli_vocab_and_lazy.py` detects regressions in both modules' public contracts and error paths in under 0.5s.
  - Execution state: performed

- [x] E-02 Create compact, fast behavioral tests (with module-level `pytestmark = pytest.mark.core`, pure behavioral assertions per P16) in `tests/test_run_analytics_attempts.py` covering `agent_workflows/run_analytics_attempts.py`: `attempts_path` (`latest/attempts.jsonl` vs. fallback), `load_attempt_rows` (missing file returning `([], {})`, malformed/non-dict JSONL lines skipped cleanly, `header` vs. `row` parsing), `parse_attempt_filters`/`parse_attempt_group`/`parse_attempt_metrics`/`parse_attempt_stat` (`AttemptQueryError` on missing `=`, duplicate filter, unknown field/metric/stat, plus default/deduped parsing), `summarize_group` (`MINIMUM_SAMPLE_SIZE` refusal withholding distribution stats while keeping `count`/`sum`, `bool` rejected by `_value`, `token_share`/`cost_share`/`with_value`/`with_cost`/`with_model`), `view_attempts` (default `MAIN_ROLE` filtering vs. `role`/`phase`/`review_step` override), `view_tools` (`top` truncation and zero-bytes share), and `view_experiment` (folding verifier/corrective spend into main rows, skipping items with no `main` row, and `outcome`/`readiness` tallies).
  - Depends on: none
  - Expected outcome: `tests/test_run_analytics_attempts.py` detects regressions across `agent_workflows/run_analytics_attempts.py`'s parsing, refusal, and aggregation branches in under 0.5s.
  - Execution state: performed

### Task group 2: Prune `tests/slow_allowlist.txt` and measure whole-Set targets

- [x] E-03 After Orders 01-03 (`37vah-sat71`, `49sem-geh94`, and `23qaj-keg13`) have merged, run `make test-all` with duration reporting and cross-check every entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q`. Remove every stale/deleted or consistently sub-2s entry, add any genuinely `> 2s` unlisted test with a clear `<node_id>\t<reason>` line, preserve the file's header comments and tab-separated format, and update any stale budget comment in `pyproject.toml` only if needed (acknowledge `pyproject.toml` with `--scope-ack` if unchanged).
  - Depends on: E-01, E-02
  - Expected outcome: `tests/slow_allowlist.txt` contains zero non-existent or consistently sub-2s test node IDs, and `make test-all`'s `SLOW TESTS REPORT` reports `0 unlisted slow tests`.
  - Execution state: performed

- [ ] E-04 Run the whole-Set verification measurements on combined HEAD: bare `python3 -m pytest` (routine core tier, target `< 20s` on an unloaded `>=12` CPU / 6-worker host), `make test-all` (thorough tier, target `< 120s`), `python3 -m mypy agent_workflows`, and `aw check`. If `make test-all` wall time remains above 120s after Orders 01-03, file a focused follow-up backlog item via `aw backlog new` naming the top remaining slow files (and justify the newly created `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths with `--scope-reason` at finalize).
  - Depends on: E-03
  - Expected outcome: All suites, typechecks, and conformance checks pass with 0 failures/errors, before/after timings are recorded in `V-04`, and any remaining thorough-tier gap above 120s is captured as a tracked backlog item.
  - Execution state: blocked
  - Execution note: All measurements completed and Wave 2 backlog item `82tac-foz42` filed; blocked on `OQ-02` because bare `python3 -m pytest` exits 1 on `conftest.py`'s 30s core-tier wall-time ceiling (`66.76s` at load `7.71` on 12 CPUs, 0 test failures) due to ~240 out-of-scope core-marked files tracked in `90kuc-tit99`.

## Project conventions discovered (Step 0)

- Three modules under `agent_workflows/` (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`) have zero direct module imports across `tests/test_*.py`.
- `tests/slow_allowlist.txt` (645 entries at authoring time; format `<node_id>\t<reason>`) is consumed by `conftest.py::pytest_collection_modifyitems` (for xdist work-stealing front-loading) and `conftest.py::pytest_terminal_summary` (`SLOW TESTS REPORT` for unlisted `> 2s` tests).
- Routine core tier (`python3 -m pytest`) is budgeted at 30s (`pyproject.toml` `[tool.pytest.ini_options]`, enforced by `conftest.py::pytest_sessionfinish` on `>=12` CPUs when 1-minute load average does not exceed CPU count).
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.
- Whole-Set verification for orchestrator `67zox-yed93` is explicitly owned by this child plan (`80jiy-yox90`, depending on `executed:37vah-sat71`, `executed:49sem-geh94`, and `executed:23qaj-keg13`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-06a | Medium | Low | Testing / QA | Three production modules (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`) have zero direct test suites in `tests/`, risking silent regressions in import isolation, lazy-proxy error paths, and attempt-grain analytics refusal/aggregation rules. |
| F-06b | Medium | Low | Performance / QA | `tests/slow_allowlist.txt` has grown to 645 entries (at authoring time) and accumulates deleted or now-fast node IDs, weakening slow-test regression visibility and xdist front-loading accuracy. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: tests/test_cli_vocab_and_lazy.py"] --> E3["E-03: Prune tests/slow_allowlist.txt & sync pyproject.toml"]
    E2["E-02: tests/test_run_analytics_attempts.py"] --> E3
    E3 --> E4["E-04: Measure bare pytest, make test-all, mypy, aw check"]
    E4 --> D{"make test-all > 120s?"}
    D -->|Yes| BL["File Wave 2 backlog item via aw backlog new (--scope-reason)"]
    D -->|No| OK["Record passing whole-Set metrics in V-04"]
```

1. **`tests/test_cli_vocab_and_lazy.py` (Remediation Risk: Low):** Add fast behavioral unit tests (`pytestmark = pytest.mark.core`) pinning `agent_workflows/_cli_vocab.py` (re-export parity and zero heavy transitive imports) and `agent_workflows/_lazy.py` (`LazyModule` / `lazy_module` deferred loading, caching, `repr`, attribute forwarding, and error paths).
2. **`tests/test_run_analytics_attempts.py` (Remediation Risk: Low):** Add fast behavioral unit tests (`pytestmark = pytest.mark.core`) pinning `agent_workflows/run_analytics_attempts.py` (`attempts_path`, `load_attempt_rows`, `parse_attempt_*` `AttemptQueryError` handling, `summarize_group` `MINIMUM_SAMPLE_SIZE` refusal and `bool` rejection, `view_attempts`, `view_tools`, and `view_experiment`).
3. **`tests/slow_allowlist.txt` & `pyproject.toml` (Remediation Risk: Low):** Re-derive the entry count on combined HEAD, prune deleted and consistently sub-2s entries, document any genuinely `> 2s` unlisted test in `<node_id>\t<reason>` format, and update any stale budget comment in `pyproject.toml` if needed.
4. **Whole-Set verification (Remediation Risk: Low):** Capture and paste real timings and pass counts for bare `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, and `aw check`, filing a tracked Wave 2 backlog item via `aw backlog new` if `make test-all` exceeds 120s.

## Deferred / out of scope (with reason)

- Follow-up Wave 2 migration of remaining `run_cli()` and bespoke git-init test files outside Orders 02-03 (`49sem-geh94` and `23qaj-keg13`): evaluated conditionally in `E-04` and tracked via a new backlog item (`aw backlog new`) only if `make test-all` remains above 120s on combined HEAD.
  - Carrier-Declined: conditional on E-04 post-Set thorough-tier measurement; E-04 creates a tracked backlog item via aw backlog new if make test-all exceeds 120s, otherwise no Wave 2 migration is needed

## Scope check

- Over-scope: none. 4 declared `scope_paths`, focused on module detection coverage, allowlist hygiene, and whole-Set verification.
- Under-scope: none. Covers every whole-Set completion criterion delegated by orchestrator `67zox-yed93` (and documents `--scope-reason` for any conditional Wave 2 backlog item created in `E-04`).

## Required tests / validation

- `python3 -m pytest tests/test_cli_vocab_and_lazy.py tests/test_run_analytics_attempts.py --durations=10 -o addopts="" -p no:xdist`
- `python3 -m pytest tests/ -m "" --collect-only -q` cross-check against `tests/slow_allowlist.txt`
- Bare `python3 -m pytest` (routine core tier; verify `< 20s` target and 0 failures)
- `make test-all` (thorough tier; verify `0 unlisted slow tests`, 0 failures, and `< 120s` target or file follow-up backlog item)
- `python3 -m mypy agent_workflows` and `aw check`

## Spec / documentation sync

N/A: adds behavioral unit tests, prunes `tests/slow_allowlist.txt`, and optionally refreshes comments in `pyproject.toml`; no user-facing CLI flags, output contracts, or end-user documentation changes.

## Open questions

### OQ-01: What if `make test-all` finishes between 120s and 180s after Orders 01-03?

- Blocking: no
- Status: resolved
- Owner: `80jiy-yox90`
- Resolution or deferral rationale: Do not fail validation or weaken any detection test solely to hit 120s. Record the real timing improvement against the 438.78s baseline and file a tracked backlog item (`aw backlog new`) targeting the remaining top-10 slow files for a Wave 2 migration onto `tests/support.py::run_cli_inproc` and `tests/support.py::clone_template_git_repo`.

### OQ-02: Should Order 04 (`80jiy-yox90`) and Set `testeff` (`67zox-yed93`) accept `aw suite` (0 failures, ~65.6s core wall time) while tracking the remaining core `< 30s` / `< 20s` gap in `90kuc-tit99`, or remain open until `90kuc-tit99` lands?

- Blocking: yes
- Status: open
- Owner: maintainer
- Carrier: 90kuc-tit99
- Resolution or deferral rationale: Bare `python3 -m pytest` passes all 3,910 core tests with 0 failures (`66.76s` at load `7.71` on 12 CPUs, down 44.1% from `119.36s`), but exits 1 on `conftest.py`'s `30.00s` wall-time budget due to ~240 out-of-scope core-marked test files already tracked in open backlog item `90kuc-tit99`. Under `aw suite` (`AW_CORE_BUDGET_ENFORCE=0`), all 3,910 tests pass with exit 0 in `65.63s` (`0 unlisted slow tests`). Awaiting maintainer decision on whether to narrow `V-04(1)` to `aw suite` 0 failures + wall-time reduction (matching Order 01 `37vah-sat71` `OQ-02`) and let `80jiy-yox90` and orchestrator `67zox-yed93` finalize, or keep `80jiy-yox90` parked until `90kuc-tit99` brings bare `python3 -m pytest` under 30s / 20s.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_cli_vocab_and_lazy.py --durations=10 -o addopts="" -p no:xdist` output showing all behavioral tests for `_cli_vocab.py` and `_lazy.py` pass in `< 1.0s` (and confirm module carries `pytestmark = pytest.mark.core`).
  - Observed evidence:
    `python3 -m pytest tests/test_cli_vocab_and_lazy.py --durations=10 -o addopts="" -p no:xdist` -> exit 0 (`pytestmark = pytest.mark.core` set at module level; zero AST/source-reading assertions):
    `collected 6 items` / `tests/test_cli_vocab_and_lazy.py ...... [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / slowest durations: `0.04s call tests/test_cli_vocab_and_lazy.py::CliVocabTests::test_fresh_import_avoids_heavy_transitive_modules`, `0.02s setup tests/test_cli_vocab_and_lazy.py::CliVocabTests::test_reexport_parity_with_runtime_modules` / `6 passed in 0.24s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_run_analytics_attempts.py --durations=10 -o addopts="" -p no:xdist` output showing all behavioral tests for `run_analytics_attempts.py` pass in `< 1.0s` (and confirm module carries `pytestmark = pytest.mark.core`).
  - Observed evidence:
    `python3 -m pytest tests/test_run_analytics_attempts.py --durations=10 -o addopts="" -p no:xdist` -> exit 0 (`pytestmark = pytest.mark.core` set at module level; zero AST/source-reading assertions):
    `collected 13 items` / `tests/test_run_analytics_attempts.py ............. [100%]` / `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / slowest durations: `0.01s call tests/test_run_analytics_attempts.py::AttemptsPathAndLoadTests::test_load_attempt_rows_parses_header_and_rows_skipping_bad_lines`, `0.01s setup tests/test_run_analytics_attempts.py::SummarizeGroupTests::test_bool_and_non_numeric_values_rejected_and_coverage_recorded` / `13 passed in 0.20s`. Combined with E-01: `19 passed in 0.45s` (`python3 -m unittest`: `Ran 19 tests in 0.065s OK`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste re-derived before/after entry counts for `tests/slow_allowlist.txt` (645 entries at authoring time -> pruned count on combined HEAD), paste the `--collect-only` cross-check confirming 0 non-existent node IDs remain in `tests/slow_allowlist.txt`, and paste the `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    Re-derived `tests/slow_allowlist.txt` counts: `645` entries before -> `409` entries after (`-236` / `-36.6%` net reduction; removed `1` stale entry `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` and consistently sub-2s entries while retaining/adding genuinely `> 2s` tests with `<node_id>\t<reason>` lines and preserving header comments). `pyproject.toml` budget comments verified accurate against `conftest.py` (unchanged; for `--scope-ack`).
    `--collect-only` cross-check (`python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`): `Allowlist entries: 409 (was 645)` / `Collected tests: 13284` / `Non-existent entries in allowlist: 0`.
    `make test-all` `SLOW TESTS REPORT` on final 409-entry allowlist -> exit 0:
    `============================== SLOW TESTS REPORT ===============================`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `13276 passed, 7 skipped, 1 xpassed, 17 warnings in 461.18s (0:07:41)`.
  - Result: pass

- [ ] V-04 validates E-04
  - Required evidence: Paste actual runner output for (1) bare `python3 -m pytest` (pass count and wall time vs. 119.36s baseline; note host CPU/load line if `conftest.py` suppresses budget enforcement), (2) `make test-all` (pass count and wall time vs. 438.78s baseline), (3) `python3 -m mypy agent_workflows` (0 issues), and (4) `aw check` (clean / 0 errors or warnings introduced), plus the new backlog item id6 if `make test-all` exceeded 120s.
  - Observed evidence:
    (1) BLOCKED ON `OQ-02`: Bare `python3 -m pytest` -> exit 1 on `conftest.py`'s `30.00s` core-tier budget with 0 test failures: `Core tier wall time: 66.76s exceeded budget of 30.00s.` / `Host 1-minute load average: 7.71 on 12 CPUs` / `3910 passed, 1 skipped, 11 warnings in 66.76s (0:01:06)` (down `52.60s` / `44.1%` from `119.36s` baseline; final tree run `3910 passed, 1 skipped, 11 warnings in 70.71s (0:01:10)`). Under `aw suite` (`AW_CORE_BUDGET_ENFORCE=0`, 6/6 workers) -> exit 0: `Host 1-minute load average: 8.10 on 12 CPUs`, `0 unlisted slow tests`, `3910 passed, 1 skipped, 11 warnings in 65.63s (0:01:05)` (down `53.73s` / `45.0%` from `119.36s` baseline). Remaining out-of-scope slow core files are tracked in open backlog item `90kuc-tit99`.
    (2) PASS (per `OQ-01`): `make test-all` -> exit 0: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).` / `13276 passed, 7 skipped, 1 xpassed, 17 warnings in 461.18s (0:07:41)` (measured on 12-CPU host at load average `8.6-9.7` vs. `438.78s` baseline; includes newly added suites such as `test_typecheck_gate.py` and `test_production_fix_it.py`). Filed Wave 2 follow-up backlog item `82tac-foz42` (`.aw/records/backlog/open/20261206-testeff-01-82tac-foz42-wave2-thorough-suite-speedup.backlog.md`, `.aw/records/meta/82tac-foz42.jsonl`) naming the remaining top-10 slow files.
    (3) PASS: `python3 -m mypy agent_workflows` -> exit 0: `Success: no issues found in 235 source files`.
    (4) PASS (0 errors/warnings introduced): `aw check --agent` -> `findings: 48` (`error: 2, warning: 1, info: 45`), consisting of pre-existing unrelated findings (`84tic-jej38` `check.scope-drift`, `.aw/system/layout.json` `check.system-layout-missing`, and 45 pre-existing `[INFO]` findings) plus expected `check.scope-drift` on `80jiy-yox90` solely for E-04's conditional Wave 2 backlog item `82tac-foz42` (designated for `--scope-reason` at finalize).
  - Result: blocked

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 80jiy-yox90 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: all resolved (`OQ-01`).
- Scope fence: declared `scope_paths` are `tests/test_cli_vocab_and_lazy.py`, `tests/test_run_analytics_attempts.py`, `tests/slow_allowlist.txt`, and `pyproject.toml`. Any out-of-scope edit (including a conditional Wave 2 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-04`) must be justified at finalize with `--scope-reason`; any declared path left unmodified (such as `pyproject.toml` if no comment needs updating) must be acknowledged with `--scope-ack`.
- Honesty rule: you MUST paste the actual runner output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/` after `37vah-sat71`, `49sem-geh94`, and `23qaj-keg13` merge, commit only your own modified paths through `aw commit 80jiy-yox90 -- <paths>` (verify `git diff --cached --name-only` when troubleshooting), and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker MUST NOT call it; in a standalone session, run `aw ipd finalize 80jiy-yox90 --actor <agent/model> --summary "<summary>"` (never hand-run `git mv` to `executed/`).
