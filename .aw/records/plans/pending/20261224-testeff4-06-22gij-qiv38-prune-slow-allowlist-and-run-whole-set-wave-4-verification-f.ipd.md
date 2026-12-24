---
id: 22gij-qiv38
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/22gij-qiv38.jsonl; use `aw show 22gij-qiv38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 4 verification for Set testeff4

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff4` Orders 01 through 05 (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, and `20zid-kur31`) merge onto combined HEAD. Execute whole-Set verification for backlog item `93tuh-kah85` across the thorough tier (`make test-all`), core tier (bare `python3 -m pytest` under 30.00s and `aw suite`), static type-checking (`mypy`), conformance (`aw check --agent`), attention (`aw attention --check`), and leak-sanitizer (`aw sanitize --agent`) gates. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff4` (orchestrated by `98dur-rev21`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [x] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 05 (`91xuc-mud68`, `11dav-sew67`, `29dob-xef15`, `95wuy-qup78`, and `20zid-kur31`) merge:
  1. Capture per-test call durations across the thorough suite via `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5`) so both sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly without modifying `pyproject.toml`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 non-existent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every non-existent, deleted, or consistently sub-2s entry (especially newly sped-up Wave 4 tests across the 10 target files named in `93tuh-kah85`), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 22gij-qiv38 -- tests/slow_allowlist.txt` (if pruning produces zero diff, skip the commit and acknowledge the unmodified path via `--scope-ack` at finalize).
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 non-existent node IDs, 0 malformed tab lines, and zero consistently sub-2s Wave 4 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [ ] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after committing `tests/slow_allowlist.txt`:
  1. Record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), then run `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or plain `make test-all` plus per-file `>= 0.5s` sums). Confirm 0 failures, `SLOW TESTS REPORT` printing `0 unlisted slow tests`, zero deleted test functions across Wave 4's 10 target files (re-deriving the collected test count at execution time with `15,975` from `93tuh-kah85` / `17fej-puq13` as historical context, and verifying no test removals across Orders 01 through 05), and measurable reduction in the Wave 4 10-file `>= 0.5s` call-duration sum against the `93tuh-kah85` baseline (`413.78s` across the 10 target files) alongside overall `make test-all` wall time compared against `523.42s` in `93tuh-kah85` / `536.59s` in `17fej-puq13` on 6 pytest-xdist workers (noting any concurrent suite growth in collected tests).
  2. Record CPU count and 1-minute load average and run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` core-tier budget when `cpu_count >= 12` and `load_avg <= cpu_count`, downgrading to a warning when `load_avg > cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host; if residual load (such as immediately after `make test-all`) triggers a load-induced budget exceedance or an oversubscribed-host warning (`load_avg > cpu_count`), wait for load to settle, retry once, and record all readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  3. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted tests across Wave 4, and measurable reduction in the Wave 4 10-file `>= 0.5s` call-duration sum (and overall wall time accounting for any concurrent test additions); bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: blocked

- [x] E-03 Run repository static-analysis and conformance gates on combined HEAD and track any remaining thorough-tier gap:
  1. Run `python3 -m mypy agent_workflows` (0 issues).
  2. Run `aw check --agent` (0 errors or warnings introduced by Set `testeff4`).
  3. Run `aw attention --check` (exit 0).
  4. Run `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `findings == 0`, and `data.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  5. If `make test-all` still exceeds 120s after Wave 4, do not weaken any test to force 120s: record the measured wall-time reduction, the Wave 4 10-file `>= 0.5s` call-duration delta (against `413.78s`), and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) in `V-03`. Check whether an open Wave 5 backlog item (`wave5-thorough-suite-speedup` under Set `testeff4`) already exists on disk (reusing it on retry rather than duplicating); otherwise file a tracked Wave 5 follow-up backlog item via `aw backlog new --apply --set testeff4 --priority medium --work-kind followup --slug wave5-thorough-suite-speedup --summary "<one-line summary>" --body "<metrics, ranked top-10 files, and acceptance criteria>"` (committing its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 22gij-qiv38 -- <paths>`; justify those paths with `--scope-reason` at standalone finalize, or let the runner reconcile them automatically when `AW_EXECUTION_ROLE=worker`).
  - Depends on: E-02
  - Expected outcome: Type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on combined HEAD, and any remaining thorough-tier gap above 120s is captured as a single tracked Wave 5 follow-up backlog item.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed Set `testeff3` Order 06 (`17fej-puq13`) and backlog item `93tuh-kah85` recorded the pre-Wave-4 combined-HEAD baseline: 15,975 collected tests, 569 non-comment entries in `tests/slow_allowlist.txt` (571 lines on disk after 4-shuffle reconciliation in `17fej-puq13`; `93tuh-kah85` cited Attempt 1's 547 count) with `0 unlisted slow tests`, `413.78s` combined `>= 0.5s` call duration across the 10 Wave 4 target files in `93tuh-kah85`, and `make test-all` running in `523.42s` (`93tuh-kah85`) to `536.59s` (`17fej-puq13`) on 6 pytest-xdist workers on a 12-CPU host.
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement.
- `conftest.py::pytest_sessionfinish` enforces the 30.00s core-tier wall-time budget on bare `python3 -m pytest` when `AW_CORE_BUDGET_ENFORCE != "0"`, `AW_TEST_TIER != "thorough"`, `cpu_count >= 12`, and `load_avg <= cpu_count`, downgrading to a warning (exit 0) when the host is oversubscribed (`load_avg > cpu_count`).
- `agent_workflows/leak_sanitizer.py::main` (`aw sanitize --agent --verbose`) returns exit 0, `outcome: "clean"`, and `data.fails == 0` when `fails == 0` (compact `aw sanitize --agent` reports `findings: 0` without the `data` object).
- Executed Sets `testeff`, `testeff2`, and `testeff3` (`17fej-puq13`) established the non-weakening measurement rule: never weaken defect-detection tests solely to force the 120s thorough-tier ceiling; record real measured wall-time reduction and file a tracked follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
- Whole-Set verification for orchestrator `98dur-rev21` is explicitly owned by this child plan (`22gij-qiv38`, depending on `executed:91xuc-mud68`, `executed:11dav-sew67`, `executed:29dob-xef15`, `executed:95wuy-qup78`, and `executed:20zid-kur31`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / QA | After Orders 01 through 05 optimize the 10 slowest remaining thorough-tier test files and hot-path production code, `tests/slow_allowlist.txt` will contain newly sub-2s entries that must be pruned before confirming `0 unlisted slow tests`. |
| F-02 | Medium | Low | QA | Combined HEAD after five parallel optimization plans requires one authoritative whole-Set measurement of `make test-all`, bare `python3 -m pytest` (`< 30.00s`), `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture durations, prune, and commit tests/slow_allowlist.txt on combined HEAD"] --> E2["E-02: Measure make test-all, bare pytest < 30s, and aw suite"]
    E2 --> E3["E-03: Run mypy, aw check, aw attention, and aw sanitize"]
    E3 --> D{"make test-all > 120s?"}
    D -->|Yes| BL["File or reuse tracked Wave 5 backlog item via aw backlog new --apply (--scope-reason)"]
    D -->|No| OK["Record <= 120s whole-Set metrics in V-03"]
```

1. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Capture per-test call durations (`--durations=0 --durations-min=0.5`), cross-check every entry against `--collect-only`, remove non-existent and consistently sub-2s Wave 4 entries, document any genuinely `> 2.0s` unlisted thorough test, and commit (or acknowledge with `--scope-ack` if unchanged).
2. **Whole-Set test-suite measurement (Remediation Risk: Low):** Record host CPU/load, run post-prune `make test-all` (confirming `0 unlisted slow tests` and capturing per-file `>= 0.5s` sums against the `413.78s` 10-file baseline), run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` on an unloaded host), and run `aw suite` on combined HEAD.
3. **Whole-Set conformance and Wave 5 tracking (Remediation Risk: Low):** Run `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, and file (or reuse on retry) a tracked Wave 5 follow-up backlog item via `aw backlog new --apply --summary ... --body ...` if `make test-all` still exceeds 120s.

## Deferred / out of scope (with reason)

- Wave 5 speedup for any remaining slow test files outside the `93tuh-kah85` top-10 list: evaluated conditionally in `E-03` after measuring combined HEAD and filed via `aw backlog new --apply` only if `make test-all` remains above 120s.
  - Carrier-Declined: conditional on E-03 combined thorough-tier measurement; E-03 creates a tracked Wave 5 backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 5 speedup is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/slow_allowlist.txt`).
- Under-scope: none. Owns allowlist hygiene, all whole-Set acceptance criteria from `93tuh-kah85`, and conditional Wave 5 follow-up filing via `--scope-reason`.

## Required tests / validation

- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 non-existent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted tests across Wave 4, measured reduction in the Wave 4 10-file `>= 0.5s` call-duration sum and overall wall time).
- Combined bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (exit 0, `< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host) and `aw suite` (exit 0, 0 failures).
- `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `data.fails == 0`).

## Spec / documentation sync

N/A: prunes `tests/slow_allowlist.txt` and records whole-Set verification metrics; no command-line interface (CLI) flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `93tuh-kah85` and executed Set `testeff3` (`17fej-puq13`) establish the exact verification commands, 120s measurement rule, and follow-up filing rule.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 non-existent node IDs, 0 duplicates, and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    ```text
    (1) Before and after entry counts for tests/slow_allowlist.txt (re-derived at execution time):
    BEFORE (01cf56b49): total_lines=571, entries=569
    AFTER (reconciled across 3 thorough-suite shuffles at ed4872ff982898a94aed226bb5e97dc19c358b7e):
    total_lines=451, entries=449, net=-120 (128 consistently sub-2s entries removed including 24 newly fast Wave 4 entries; 8 genuinely >2.0s tests added in <node_id>\t<reason> format; 7 cold-start finding-table / spec-review / bounding entries restored after Run 2 shuffle).

    (2) --collect-only cross-check (`python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`):
    COLLECT_RC=0
    16203 tests collected in 34.91s
    RECONCILED: total_lines=451 entries=449 collected=16203 missing=0 dups=0 malformed=0

    (3) Post-prune SLOW TESTS REPORT from `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at ed4872ff982898a94aed226bb5e97dc19c358b7e:
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ```
  - Result: pass

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived collected test count (with `15,975` in `93tuh-kah85` as historical context) plus confirmation of zero deleted test functions across Wave 4's 10 target files, `0 unlisted slow tests`, Wave 4 10-file `>= 0.5s` call-duration sum compared against `413.78s` in `93tuh-kah85`, and overall wall time compared against `523.42s` / `536.59s` (noting any concurrent test additions), (3) bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host, and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
    ```text
    (1) & (2) Post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at ed4872ff982898a94aed226bb5e97dc19c358b7e:
    RUN3_CPU_LOAD: 12 (4.5712890625, 6.35009765625, 5.51220703125)
    RUN3_RC=2
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    =========================== short test summary info ============================
    FAILED tests/test_attention_db_first_perf.py::LiveRepoAttentionBenchmarkTests::test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens
    1 failed, 16193 passed, 8 skipped, 1 xpassed, 21 warnings in 513.04s (0:08:33)
    make: *** [Makefile:32: test-all] Error 1

    Blocking outside condition preventing 0 failures in make test-all:
    Pre-existing live-corpus failure in out-of-scope test tests/test_attention_db_first_perf.py::LiveRepoAttentionBenchmarkTests::test_live_repo_metastore_warm_selection_under_50ms_and_zero_unrelated_opens (`AssertionError: 0 not greater than 0` on `self.assertGreater(visible_count, 0)`). Commit 28c661567 (2026-12-24 02:43:12 -0500, 99 commits before Set testeff4) promoted the last open metastore research record to reference, so `aw attention metastore` now has 342 matched records (337 done, 5 parked) and 0 visible items under `show_all=False`. The test is also missing `@pytest.mark.livecorpus` and only skipped previously when `.aw/state/index.db` was absent. Filed as release-gating bug backlog item 47ham-nuv46 and recorded in the turn outcome proposal without altering the out-of-scope test.

    Collected test count and Wave 4 10-file non-deletion verification (c66f1c9ed..HEAD):
    Collected tests: 16,203 (+228 vs 15,975 in 93tuh-kah85 / 17fej-puq13).
    Wave 4 10 target files AST test-function count (c66f1c9ed -> HEAD): before=529, after=534, removed=0, added=5 (+2 in tests/test_installer.py, +3 in tests/test_ipd_lint.py; 0 deleted test functions across all 10 files).

    Wave 4 10-file >=0.5s call-duration sum (Run 3 at ed4872ff982898a94aed226bb5e97dc19c358b7e):
      tests/test_ctrlc_prompt_injection.py: 28.00s (8 tests >=0.5s)
      tests/test_synth_finalize.py: 49.19s (20 tests >=0.5s)
      tests/test_runfresh_end_to_end.py: 46.05s (6 tests >=0.5s)
      tests/test_installer.py: 48.50s (53 tests >=0.5s)
      tests/test_oc_runipd.py: 28.85s (26 tests >=0.5s)
      tests/test_kiro_runipd.py: 11.94s (17 tests >=0.5s)
      tests/test_ipd_lint.py: 15.71s (7 tests >=0.5s)
      tests/test_suite_slot_lock.py: 21.73s (5 tests >=0.5s)
      tests/test_runner_stop_triggers_e2e.py: 9.92s (7 tests >=0.5s)
      tests/test_production_correction_turn.py: 10.12s (8 tests >=0.5s)
    RUN3 WAVE 4 TOTAL: 270.01s (baseline 93tuh-kah85: 413.78s, delta: -143.77s / -34.7%).
    Overall make test-all wall time: 513.04s on 6 pytest-xdist workers (down from 523.42s in 93tuh-kah85 and 536.59s in 17fej-puq13 despite +228 newly added tests).

    (3) Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (budget enforced < 30.00s on 12 CPUs):
    BARE_PYTEST_CPU_LOAD: 12 (2.8251953125, 5.48583984375, 5.73388671875)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3891 passed, 1 skipped, 7 warnings in 27.64s
    BARE_PYTEST_RC=0

    (4) `aw suite`:
    AW_SUITE_CPU_LOAD: 12 (4.224609375, 5.58154296875, 5.75830078125)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3891 passed, 1 skipped, 7 warnings in 26.26s
    AW_SUITE_RC=0
    ```
  - Result: blocked

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs on combined HEAD for (1) `python3 -m mypy agent_workflows` (0 issues), (2) `aw check --agent` (0 errors or warnings introduced by Set `testeff4`), (3) `aw attention --check` (exit 0), (4) `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `data.fails == 0`), and (5) if `make test-all` still exceeds 120s, the Wave 4 10-file `>= 0.5s` call-duration delta (against `413.78s`), the ranked next top-10 slowest remaining files, and the created (or reused on retry) Wave 5 backlog item `id6` (with `--scope-reason` justification at standalone finalize or runner reconciliation).
  - Observed evidence:
    ```text
    (1) `python3 -m mypy agent_workflows`:
    Success: no issues found in 268 source files
    MYPY_RC=0

    (2) `aw check --agent`:
    At ed4872ff9 (after slow_allowlist.txt reconciliation):
    AW_CHECK_RC=0
    {"cmd": "check", "outcome": "conforms", "exit": 0, "findings": 48, "findings_by_severity": {"error": 0, "warning": 0, "info": 48}}
    At 3aebf6840 (after filing Wave 5 follow-up 36vip-buv51 and defect carrier 47ham-nuv46):
    AW_CHECK_POST_RC=0
    {"cmd": "check", "outcome": "conforms", "exit": 0, "findings": 48, "findings_by_severity": {"error": 0, "warning": 0, "info": 48}}

    (3) `aw attention --check`:
    At ed4872ff9: aw attention --check: the view is valid. 4174 items checked, 0 violations. (ATT_RC=0)
    At 3aebf6840: aw attention --check: the view is valid. 4176 items checked, 0 violations. (ATT_POST_RC=0)

    (4) `aw sanitize --agent --verbose`:
    At ed4872ff9: {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12794,"findings":0,"evidence":[{"key":"leak-scan","value":{"fails":0,"warns":0,"checked":12794},"status":"clean","detail":""}],"next":null} (SAN_RC=0)
    At 3aebf6840: {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12798,"findings":0,"evidence":[{"key":"leak-scan","value":{"fails":0,"warns":0,"checked":12798},"status":"clean","detail":""}],"next":null} (SAN_POST_RC=0)

    (5) Wave 4 10-file >=0.5s call-duration delta and ranked next top-10 slowest remaining files (from post-prune Run 3 at ed4872ff9; Wave 4 10-file sum dropped 413.78s -> 270.01s, -143.77s / -34.7%; make test-all wall time 513.04s > 120s):
     1. tests/test_synth_finalize.py (49.19s, 20 tests >=0.5s)
     2. tests/test_installer.py (48.50s, 53 tests >=0.5s)
     3. tests/test_runfresh_end_to_end.py (46.05s, 6 tests >=0.5s)
     4. tests/test_ipdrunner_runagy_shim.py (29.06s, 7 tests >=0.5s)
     5. tests/test_oc_runipd.py (28.85s, 26 tests >=0.5s)
     6. tests/test_ctrlc_prompt_injection.py (28.00s, 8 tests >=0.5s)
     7. tests/test_codex_runipd.py (26.59s, 7 tests >=0.5s)
     8. tests/test_synth_e2e.py (23.14s, 12 tests >=0.5s)
     9. tests/test_synth_engine_spec.py (23.05s, 20 tests >=0.5s)
    10. tests/test_suite_slot_lock.py (21.73s, 5 tests >=0.5s)

    Tracked Wave 5 follow-up backlog item (committed at 3aebf6840 with --scope-reason):
    id6: 36vip-buv51
    path: .aw/records/backlog/open/20261224-testeff4-01-36vip-buv51-wave5-thorough-suite-speedup.backlog.md
    meta: .aw/records/meta/36vip-buv51.jsonl

    Tracked defect-report bug backlog item for pre-existing make test-all failure (committed at 3aebf6840 with --scope-reason):
    id6: 47ham-nuv46
    path: .aw/records/backlog/open/20261224-thoroughred-01-47ham-nuv46-live-metastore-visible-zero.backlog.md
    meta: .aw/records/meta/47ham-nuv46.jsonl
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 22gij-qiv38 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence (including a conditional Wave 5 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-03`), make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 22gij-qiv38 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 22gij-qiv38 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
