---
id: 47fes-tid84
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/47fes-tid84.jsonl; use `aw show 47fes-tid84`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align core-tier authoring and aw suite budget documentation and run whole-Set verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align repository developer guidance (`AGENTS.md` repo-local section, `CONTRIBUTING.md`, and `docs/cli-human-guide.md`) on core-tier marker selection and `aw suite` vs. bare `python3 -m pytest` wall-time budget enforcement, prune any stale or newly fast entries from `tests/slow_allowlist.txt` after Orders 01 through 03 merge, and execute whole-Set verification for plan Set `corebudget` confirming bare `python3 -m pytest` passes under `conftest.py`'s 30.00s budget with full module and command-leaf coverage. This Implementation Plan Document (IPD) is Order 04 of plan Set `corebudget` (orchestrated by `71dum-mag86`), completing `graduated` backlog item `90kuc-tit99` after Order 03 (`69xih-roh83`) merges.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align core-tier authoring rules and `aw suite` vs. bare pytest budget documentation

- [x] E-01 Update the repo-local section of `AGENTS.md` (strictly below `<!-- /aw:block -->` under `## Repository development contract (repo-local rule)`, leaving the managed block untouched), `CONTRIBUTING.md` (under `## Self-tests (run before pushing tool changes)`), and `docs/cli-human-guide.md` (under ``## Running the test suite (`aw suite`)``). Document both rules specified in `## Proposed changes` item 1 in plain, dash-free technical prose: (1) the core-tier marker authoring rule (module-level `pytestmark = pytest.mark.core` for fast in-process unit modules only; per-test `@pytest.mark.core` for 1 to 3 fast invariants in heavy subprocess, pseudo-terminal (PTY), multi-host, or git-worktree suites) and (2) `aw suite` vs. bare `python3 -m pytest` wall-time budget enforcement (`AW_CORE_BUDGET_ENFORCE=0` correctness gating vs. enforced 30.00s budget on unloaded >= 12-CPU hosts). Preserve executed Set `testeff` sibling records (`49sem-geh94`, `23qaj-keg13`, `80jiy-yox90`) unmodified as immutable terminal history.
  - Depends on: none
  - Expected outcome: `AGENTS.md` (repo-local section only), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` state consistent, unambiguous core-tier authoring and `aw suite` vs. bare `python3 -m pytest` budget enforcement rules, `python3 -m tools.regen_agents_block --check` exits 0, and `python3 -m pytest tests/test_agents_block_target_neutral.py` passes with 0 failures.
  - Execution state: performed

- [x] E-02 After Orders 01 through 03 (`85suh-gof99`, `59daw-jif56`, and `69xih-roh83`) have merged into combined HEAD, cross-check `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` and `make test-all`'s `SLOW TESTS REPORT`. Remove any stale or consistently sub-2s entries sped up by Orders 01 and 02, document any genuinely > 2s unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab formatting, and acknowledge `tests/slow_allowlist.txt` with `--scope-ack` if no changes are needed.
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` has 0 non-existent node IDs and `make test-all` reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Whole-Set runtime, coverage, and conformance verification

- [x] E-03 Run whole-Set core-tier budget and coverage verification on combined HEAD: (1) record host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`) and run bare `python3 -m pytest` (with budget enforcement active, without `AW_CORE_BUDGET_ENFORCE=0`) three consecutive times confirming exit 0, 0 failures, and warm median `< 25.0s` (with all runs `< 30.00s` on an unloaded >= 12-CPU host); (2) run `aw suite` and confirm exit 0 and 0 failures; (3) run `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-final` and confirm `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`); and (4) after `.aw/state/corebudget-final/` exists, run `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-final/leaves.json` and confirm 0 newly missing declared `aw` command leaves compared to executed `69xih-roh83`'s `V-01`/`V-04` recorded leaf counts.
  - Depends on: E-01, E-02
  - Expected outcome: Bare `python3 -m pytest` exits 0 under the 30.00s budget (warm median `< 25.0s`), `aw suite` exits 0, every thorough-covered `agent_workflows/` module retains non-zero core coverage, and declared `aw` command-leaf coverage is preserved.
  - Execution state: performed

- [x] E-04 Run whole-Set thorough and repository conformance verification on combined HEAD: (1) `make test-all` confirming 0 failures, `0 unlisted slow tests`, and total collected test count greater than or equal to executed `69xih-roh83` `V-01`'s baseline (zero deleted tests); (2) `python3 -m mypy agent_workflows` confirming 0 issues; (3) `aw check --agent` confirming 0 errors or warnings introduced; (4) `aw attention --check` confirming exit 0; and (5) `aw sanitize --agent` confirming `outcome: clean` and `findings: 0`.
  - Depends on: E-03
  - Expected outcome: Thorough test suite, static type gate, repository conformance checks, attention check, and leak sanitizer all pass cleanly on combined HEAD.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `AGENTS.md` separates its managed block (`<!-- aw:block --> ... <!-- /aw:block -->`, installed into managed target repositories) from its repo-local section (`## Repository development contract (repo-local rule)`). Edits to `AGENTS.md` for this repository's own test-suite policy must stay strictly below `<!-- /aw:block -->` and pass `python3 -m tools.regen_agents_block --check` and `tests/test_agents_block_target_neutral.py`.
- `agent_workflows/suite_cache.py::build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` by default (backlog `46yuz-xit14`) so runner merge gates and `aw suite` verify correctness independent of host load, while bare `python3 -m pytest` (`make test`) enforces `conftest.py`'s 30.00s budget on unloaded >= 12-CPU hosts.
- Sibling Set `testeff` plans named in `90kuc-tit99` (`49sem-geh94` V-05 and `23qaj-keg13` V-02, plus `80jiy-yox90` V-04) are already `executed` terminal records and must remain unmodified per repository lifecycle rules and `.aw/system/workflows/technical-writing/technical-writing.md` ("Preserve the record"). Bringing bare `python3 -m pytest` back under 30.00s and documenting `aw suite` vs. bare pytest budget enforcement resolves the alignment gap for all live pending and future plans.
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` and `conftest.py::pytest_terminal_summary`.
- Whole-Set verification for orchestrator `71dum-mag86` is explicitly owned by this child plan (`47fes-tid84`, depending on `executed:69xih-roh83`).
- Write user-facing prose (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`) with zero em or en dashes (`GEMINI.md` Rule 3) and per `.aw/system/workflows/technical-writing/technical-writing.md`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Documentation / QA | `AGENTS.md`, `CONTRIBUTING.md`, and `docs/cli-human-guide.md` state the 30s core-tier budget but do not warn authors against placing blanket module-level `pytestmark = pytest.mark.core` on subprocess, PTY, or multi-host integration files, which caused the core tier to grow from 744 tests (27.13s) to 4,717 tests (80.03s to 105.67s). |
| F-02 | Medium | Low | Documentation / QA | `AGENTS.md`, `CONTRIBUTING.md`, and `docs/cli-human-guide.md` do not explain the enforcement boundary between `aw suite` (`AW_CORE_BUDGET_ENFORCE=0` default correctness gate) and bare `python3 -m pytest` (enforced 30.00s budget on unloaded >= 12-CPU hosts), creating confusion when authoring `V-*` validation items. |
| F-03 | Low | Low | Performance / QA | Speedups in Orders 01 (`85suh-gof99`) and 02 (`59daw-jif56`) may make allowlisted entries in `tests/slow_allowlist.txt` sub-2s or reveal newly > 2s thorough tests that must be reconciled before closing Set `corebudget`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Update AGENTS.md (repo-local), CONTRIBUTING.md, docs/cli-human-guide.md"] --> E3["E-03: Verify 3x bare pytest < 25s, aw suite, core_measure, leaf_probe"]
    E2["E-02: Reconcile tests/slow_allowlist.txt"] --> E3
    E3 --> E4["E-04: Verify make test-all, mypy, aw check, aw attention, aw sanitize"]
```

1. **`AGENTS.md`, `CONTRIBUTING.md`, and `docs/cli-human-guide.md` (Remediation Risk: Low):** Document in plain, dash-free technical prose per `.aw/system/workflows/technical-writing/technical-writing.md`: (a) the core-tier marker authoring rule (module-level `pytestmark = pytest.mark.core` for fast pure-unit modules only; per-test `@pytest.mark.core` for 1 to 3 fast behavioral invariants in heavy subprocess, PTY, multi-host runner, or git-worktree suites, matching `tests/test_attributable_typecheck.py`, verified with `tests.tools.core_measure` and `tests.tools.leaf_probe` so bare `python3 -m pytest` stays under 30.00s), and (b) `aw suite` vs. bare `python3 -m pytest` budget enforcement (`aw suite` and runner merge gates default `AW_CORE_BUDGET_ENFORCE=0` via `agent_workflows/suite_cache.py::build_suite_child_env` so host load never rejects a correct tree, whereas bare `python3 -m pytest` / `make test` enforces `conftest.py`'s 30.00s budget on unloaded >= 12-CPU hosts and demotes to a warning when 1-minute load average exceeds CPU count, allowing plan `V-*` items to choose bare `python3 -m pytest` for correctness plus budget enforcement or `aw suite` for load-immune cached correctness gating). Keep `AGENTS.md` edits strictly below `<!-- /aw:block -->`.
2. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Cross-check allowlist entries against `--collect-only` and `make test-all`'s `SLOW TESTS REPORT`, pruning stale or consistently sub-2s entries and documenting any genuinely > 2s thorough test.
3. **Whole-Set core-tier verification (Remediation Risk: Low):** Record host CPU/load (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), run 3 consecutive bare `python3 -m pytest` invocations confirming exit 0 and warm median `< 25.0s`, plus `aw suite`, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-final`, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-final/leaves.json`.
4. **Whole-Set thorough and conformance verification (Remediation Risk: Low):** Run `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` on combined HEAD and paste real outputs in `V-04`.

## Deferred / out of scope (with reason)

- Retroactively editing executed Set `testeff` sibling plans `49sem-geh94` (V-05), `23qaj-keg13` (V-02), and `80jiy-yox90` (V-04): terminal executed plans and their recorded evidence are immutable under repository lifecycle rules and `.aw/system/workflows/technical-writing/technical-writing.md`.
  - Carrier-Declined: executed plans 49sem-geh94, 23qaj-keg13, and 80jiy-yox90 are immutable terminal records; restoring bare python3 -m pytest under 30s and updating live developer docs resolves the alignment gap for all active and future plans.
- Wave 2 thorough-suite speedup for the top-10 thorough-tier slow files: already tracked in graduated backlog item `82tac-foz42` and pending Set `testeff2` (`91juq-daf71`).
  - Carrier: 91juq-daf71

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 4 files (`AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`, and `tests/slow_allowlist.txt`).
- Under-scope: none. Completes the documentation alignment part of `90kuc-tit99`, allowlist hygiene, and all whole-Set verification criteria delegated by orchestrator `71dum-mag86`.

## Required tests / validation

- `python3 -m tools.regen_agents_block --check` and `python3 -m pytest tests/test_agents_block_target_neutral.py` (confirming `AGENTS.md` managed block stays untouched and target-neutral).
- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check against `tests/slow_allowlist.txt`.
- Three consecutive bare `python3 -m pytest` runs (budget enforced, exit 0, warm median `< 25.0s`) with host CPU/load, `aw suite`, `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-final`, and `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-final/leaves.json`.
- `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted tests), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.

## Spec / documentation sync

Updates `AGENTS.md` (repo-local section only), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` in `E-01` to document core-tier marker selection guidelines and `aw suite` vs. bare `python3 -m pytest` budget enforcement; no CLI flags or machine schemas change.

## Open questions

No open questions. Backlog `90kuc-tit99`, executed plan `22bek-doq45`, `agent_workflows/suite_cache.py::build_suite_child_env` (backlog `46yuz-xit14`), and `conftest.py::pytest_sessionfinish` establish the exact runtime behavior and documentation contract.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs of (1) `python3 -m tools.regen_agents_block --check` (exit 0), (2) `python3 -m pytest tests/test_agents_block_target_neutral.py` (0 failures), and (3) a `git diff --stat AGENTS.md CONTRIBUTING.md docs/cli-human-guide.md` plus confirmation that all three files carry zero em or en dashes in added lines and document both the core-tier marker authoring rule and `aw suite` vs. bare `python3 -m pytest` budget enforcement.
  - Observed evidence:
    Updated `AGENTS.md` (strictly below `<!-- /aw:block -->` under `## Repository development contract (repo-local rule)`), `CONTRIBUTING.md`, and `docs/cli-human-guide.md` in commit `aaa78077766af2adbd46290904f0a41aa88b6a62`; executed Set `testeff` records (`49sem-geh94`, `23qaj-keg13`, `80jiy-yox90`) remain unmodified.
    1. `python3 -m tools.regen_agents_block --check`:
       ```text
       Up to date: AGENTS.md managed block and section records.
       regen_agents_block EXIT=0
       ```
    2. `tests/test_agents_block_target_neutral.py` (all 5 tests carry `@pytest.mark.livecorpus`, so default bare filter deselects them with `no tests ran in 4.46s`; running with `-m ""` executes all 5):
       ```text
       python3 -m pytest -m "" tests/test_agents_block_target_neutral.py
       .....                                                                    [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       5 passed in 4.41s
       ```
    3. `git diff --stat cba74d469..HEAD -- AGENTS.md CONTRIBUTING.md docs/cli-human-guide.md` and dash check:
       ```text
        AGENTS.md               |  4 ++++
        CONTRIBUTING.md         | 10 ++++++++++
        docs/cli-human-guide.md |  6 +++++-
        3 files changed, 19 insertions(+), 1 deletion(-)
       Added lines: 19, em-dashes: 0, en-dashes: 0
       ```
       All three files document both the core-tier marker authoring rule (module-level `pytestmark = pytest.mark.core` for fast in-process pure-unit modules; per-test `@pytest.mark.core` for 1 to 3 fast behavioral invariants in heavy subprocess, PTY, multi-host, or git-worktree suites, verified with `tests.tools.core_measure` and `tests.tools.leaf_probe`) and `aw suite` vs. bare `python3 -m pytest` wall-time budget enforcement (`AW_CORE_BUDGET_ENFORCE=0` default in `agent_workflows/suite_cache.py::build_suite_child_env` vs. enforced 30.00s budget on unloaded >= 12-CPU hosts).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs of (1) before and after entry counts for `tests/slow_allowlist.txt` (or note unchanged for `--scope-ack`), (2) the `--collect-only` cross-check confirming 0 non-existent node IDs in `tests/slow_allowlist.txt`, and (3) the `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    Reconciled `tests/slow_allowlist.txt` in commits `aaa78077766af2adbd46290904f0a41aa88b6a62` and `ccd1b8b8ec5f72c267dbc23c40f59a22c03bb52a` (removed 2 entries sped up to sub-2s, added 2 genuinely > 2s thorough-tier tests in `<node_id>\t<reason>` format, preserving header comments and tab formatting):
    1. Before/after counts and `--collect-only` cross-check against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`:
       ```text
       Before: 550, After: 550, Collected: 15194, Non-existent: 0, Bad-tab: 0
       Removed: ['tests/test_runner_preflight_fail_gates.py::test_circuit_breaker_backlog_queue_zero_turns_and_worktrees[agy]', 'tests/test_runner_shared.py::IntegrationDeferralLadderTests::test_retry_incomplete_and_dispatch_reaches_ladder']
       Added: ['tests/test_carrier_finished_verification.py::CarrierFinishedVerificationTests::test_carrier_verification_unresolved_records_refusal_and_still_integrates', 'tests/test_kiro_runipd.py::TestKiroTerminalFailuresAndRecovery::test_terminal_failure_modes_never_finalize_and_preserve_recoverable_lane[exit_4_agent-unavailable_agent_or_mode-4]']
       ```
    2. `SLOW TESTS REPORT` from `make test-all` on commit `ccd1b8b8ec5f72c267dbc23c40f59a22c03bb52a`:
       ```text
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       15185 passed, 8 skipped, 1 xpassed, 21 warnings in 506.15s (0:08:26)
       ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs on combined HEAD of (1) host CPU/load (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`) plus three consecutive bare `python3 -m pytest` runs (without `AW_CORE_BUDGET_ENFORCE=0`) showing exit 0, 0 failures, and warm median wall time `< 25.0s` (under `conftest.py`'s 30.00s budget), (2) `aw suite` showing exit 0 and 0 failures, (3) `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-final` summary showing `Zero core coverage modules: ... (0 covered by thorough)` (`zero_core_full_covered == 0`), and (4) `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-final/leaves.json` summary showing 0 newly missing declared `aw` command leaves relative to executed `69xih-roh83`'s `V-01`/`V-04` baseline.
  - Observed evidence:
    All four checks executed on combined HEAD `ccd1b8b8ec5f72c267dbc23c40f59a22c03bb52a`:
    1. Host CPU/load and 3 consecutive bare `python3 -m pytest` runs (budget enforcement active, without `AW_CORE_BUDGET_ENFORCE=0`):
       ```text
       12 (3.087890625, 5.30859375, 6.6123046875)
       === RUN 1 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 21.24s
       === RUN 2 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 20.84s
       === RUN 3 ===
       NOTE: 11589 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 19.96s
       ```
       All 3 runs exited 0 with 0 failures; warm median wall time is `20.84s` (`< 25.0s` target and `< 30.00s` budget on an unloaded 12-CPU host).
    2. `aw suite` (exit 0, 0 failures):
       ```text
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3604 passed, 1 skipped, 7 warnings in 20.87s
       ```
    3. `AW_CORE_BUDGET_ENFORCE=0 python3 -m tests.tools.core_measure --out .aw/state/corebudget-final` (exit 0):
       ```text
       Core totals: 85649/167142 lines (47.5%), 28008/72382 branches (38.7%)
       Thorough totals: 144328/167142 lines (83.9%), 56733/72382 branches (78.4%)
       Zero core coverage modules: 0/245 (0 covered by thorough)
       ```
       (`zero_core_full_covered == 0`. During the 1h20m thorough coverage pass only, 4 timing-sensitive tests in `tests/test_suite_slot_lock.py` failed under branch/subprocess coverage tracing overhead; all 4 passed with 0 failures in normal `make test-all`.)
    4. `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest -p tests.tools.leaf_probe --leaf-probe-out .aw/state/corebudget-final/leaves.json` (exit 0):
       ```text
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       Leaf probe: 252/252 declared leaves driven (100.0%)
       3604 passed, 1 skipped, 7 warnings in 21.92s
       Baseline (69xih-roh83 after): driven=252/252 missing=0
       Final (47fes-tid84): driven=252/252 missing=0
       Newly missing: []
       ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs on combined HEAD of (1) `make test-all` showing 0 failures, `0 unlisted slow tests`, wall time, and total collected test count greater than or equal to executed `69xih-roh83` `V-01`'s baseline, (2) `python3 -m mypy agent_workflows` showing 0 issues, (3) `aw check --agent` showing 0 errors or warnings introduced, (4) `aw attention --check` exiting 0, and (5) `aw sanitize --agent` showing `outcome: clean` and `findings: 0`.
  - Observed evidence:
    All five checks executed on combined HEAD `ccd1b8b8ec5f72c267dbc23c40f59a22c03bb52a` (note: commit `17364178f14692411d7f637a1c4874d3aad21a57` also fixed a pre-existing thorough-tier regression in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` by adding 3 missing retired template hashes from commit `e316a3d3d` / plan `33neb-cev11`, and commit `e982e899d75ddac7096c25d3c03c01e9c73ea799` filed defect-report backlog carrier `32xud-wab29`, with `--scope-reason` recorded via `aw commit`):
    1. `make test-all` (exit 0, 0 failures, total `15185 + 8 + 1 = 15194` matching `69xih-roh83` `V-01` baseline `15194`, 0 deleted tests):
       ```text
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       15185 passed, 8 skipped, 1 xpassed, 21 warnings in 506.15s (0:08:26)
       ```
    2. `python3 -m mypy agent_workflows` (exit 0):
       ```text
       Success: no issues found in 245 source files
       ```
    3. `aw check --agent` (0 errors or warnings introduced by `47fes-tid84`; all 6 errors and 1 warning are pre-existing in unrelated pending/implementing artifacts `qpipe` `29mem-vag24`/`21wid-qam78`/`47rut-naz27`/`80sud-kik75`/`96kuv-bif43`, `kirosession` `68jot-noy13`, and `testeff2` backlog `38fax-dub38`; 0 findings on new backlog item `32xud-wab29`):
       ```text
       {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":64,"findings_by_severity":{"error":6,"warning":1,"info":57},...}
       ```
    4. `aw attention --check` (exit 0):
       ```text
       aw attention --check: the view is valid. 4054 items checked, 0 violations.
       ```
    5. `aw sanitize --agent` (exit 0):
       ```text
       {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12334,"findings":0,"evidence":["leak-scan"],"next":null}
       ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 47fes-tid84 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `AGENTS.md`, `CONTRIBUTING.md`, `docs/cli-human-guide.md`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path (such as `tests/slow_allowlist.txt` if already clean) with `--scope-ack`.
3. Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 47fes-tid84 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 47fes-tid84 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
