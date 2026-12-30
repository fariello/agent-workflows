---
id: 57vex-wix23
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/57vex-wix23.jsonl; use `aw show 57vex-wix23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 7 verification for Set testeff7

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff7` Orders 01 through 06 (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, and `79xez-nug49`) merge onto combined HEAD. Execute whole-Set verification for backlog item `46fuz-mey44` across the thorough tier (`make test-all`), the core tier (bare `python3 -m pytest` under 30.00s on an unloaded host with at least 12 central processing units (CPUs) and `aw suite`), static type-checking (`mypy`), repository conformance (`aw check --agent`), attention validation (`aw attention --check`), and leak scanning (`aw sanitize --agent --verbose`). This Implementation Plan Document (IPD) is Order 07 of plan Set `testeff7` (orchestrated by `42tus-fij77`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [x] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, and `79xez-nug49`) merge:
  1. Capture per-test call durations across the thorough suite via `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5`) so both newly sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly without modifying `pyproject.toml`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 nonexistent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every nonexistent, deleted, or consistently sub-2s entry (especially newly fast Wave 7 entries across the 10 target files named in `46fuz-mey44`), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 57vex-wix23 -- tests/slow_allowlist.txt` (if pruning produces zero diff, skip the commit and acknowledge the unmodified path via `--scope-ack` at finalize).
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 nonexistent node IDs, 0 duplicate entries, 0 malformed tab lines, and zero consistently sub-2s Wave 7 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [x] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after `E-01` commits `tests/slow_allowlist.txt` (or confirms zero diff):
  1. Record host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`). If `E-01` modified `tests/slow_allowlist.txt`, run `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on the post-prune commit; if `E-01` produced zero diff on `tests/slow_allowlist.txt`, you may reuse `E-01`'s already-captured `make test-all` output on the identical HEAD. If the post-prune run surfaces any newly observed `> 2.0s` unlisted thorough test under randomized pytest-xdist scheduling, add it to `tests/slow_allowlist.txt` in `<node_id>\t<reason>` format, commit via `aw commit 57vex-wix23 -- tests/slow_allowlist.txt`, and re-run to confirm `0 unlisted slow tests`.
  2. Confirm 0 failures and `SLOW TESTS REPORT` printing `0 unlisted slow tests`. Verify zero deleted test functions across Wave 7's 10 target files by comparing the set of `def test_*` function names at `4a2132d67` (or the Set's pre-Order-01 base commit) against `HEAD` alongside `git diff --stat` across `tests/test_installer.py`, `tests/test_oc_runipd.py`, `tests/test_ctrlc_prompt_injection.py`, `tests/test_synth_finalize.py`, `tests/test_production_fix_it.py`, `tests/test_hook_and_suite_fix_it.py`, `tests/test_suite_cache.py`, `tests/test_research_index_name_fm_mismatch.py`, `tests/test_runfresh_end_to_end.py`, and `tests/test_orchestrator_status_gate.py` (confirming zero removed test function names), re-deriving the collected test count at execution time (with `16,234` in `46fuz-mey44` as historical context). Confirm measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum against the `46fuz-mey44` baseline (`237.17s` at `4a2132d67`: `35.81 + 27.63 + 27.24 + 26.85 + 23.07 + 20.81 + 19.14 + 19.06 + 18.78 + 18.78`) alongside overall `make test-all` wall time compared against `496.08s` in `46fuz-mey44` on 6 pytest-xdist workers (noting any concurrent suite growth in collected tests).
  3. Record CPU count and 1-minute load average and run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` core-tier budget when `cpu_count >= 12` and `load_avg <= cpu_count`, downgrading to a warning when `load_avg > cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host. If residual load triggers a load-induced budget exceedance or an oversubscribed-host warning (`load_avg > cpu_count`), wait for load to settle, retry once, and record all readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  4. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 7's 10 target files, and measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum (and overall wall time accounting for any concurrent test additions); bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: performed

- [x] E-03 Track any remaining thorough-tier gap above 120s and run repository static-analysis and conformance gates on the final combined HEAD:
  1. If `make test-all` still exceeds 120s after Wave 7, do not weaken any test to force 120s. Record the measured wall-time reduction, the Wave 7 10-file `>= 0.5s` call-duration delta (against `237.17s`), and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) for `V-03`. Check whether an open Wave 8 backlog item (`wave8-thorough-suite-speedup` under Set `testeff7`) already exists on disk and reuse it on retry rather than duplicating. Otherwise create a tracked Wave 8 follow-up backlog item via `aw backlog new --apply --set testeff7 --priority medium --work-kind followup --slug wave8-thorough-suite-speedup --summary "<one-line summary>" --body "<metrics, ranked top-10 files, and acceptance criteria>"` and commit its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 57vex-wix23 --scope-reason <backlog-path>="conditional Wave 8 follow-up backlog item per E-03" --scope-reason <meta-path>="metadata log for conditional Wave 8 follow-up backlog item per E-03" -- <backlog-path> <meta-path>`.
  2. Run `python3 -m mypy agent_workflows` (0 issues).
  3. Run `aw check --agent` on the final HEAD (including any newly committed Wave 8 backlog item; 0 errors or warnings introduced by Set `testeff7`).
  4. Run `aw attention --check` on the final HEAD (exit 0).
  5. Run `aw sanitize --agent --verbose` on the final HEAD (exit 0, `outcome: "clean"`, `findings == 0`, and `"leak-scan"` evidence entry `evidence[0].value.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  - Depends on: E-02
  - Expected outcome: Any remaining thorough-tier gap above 120s is captured as a single tracked Wave 8 follow-up backlog item committed with `--scope-reason`, and type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on the final combined HEAD.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog item `46fuz-mey44` recorded the post-Wave-6 baseline at `4a2132d67`: 16,234 collected tests, `237.17s` combined `>= 0.5s` call duration across the 10 Wave 7 target files (`35.81 + 27.63 + 27.24 + 26.85 + 23.07 + 20.81 + 19.14 + 19.06 + 18.78 + 18.78`), and `make test-all` running in `496.08s` on 6 pytest-xdist workers on a 12-CPU host (1-minute load average `4.81`). Executed Set `testeff6` Order 07 (`50kiw-pah77`) reused `46fuz-mey44` on its final Run 5 at `626362b90` (`495.85s` wall time, 1-minute load average `4.30`, 432 allowlist entries across 434 lines with `0 unlisted slow tests`).
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement.
- `conftest.py::pytest_sessionfinish` enforces the 30.00s core-tier wall-time budget on bare `python3 -m pytest` when `AW_CORE_BUDGET_ENFORCE != "0"`, `AW_TEST_TIER != "thorough"`, `cpu_count >= 12`, and `load_avg <= cpu_count`, downgrading to a warning (exit 0) when the host is oversubscribed (`load_avg > cpu_count`).
- `agent_workflows/leak_sanitizer.py::main` (`aw sanitize --agent --verbose`) returns exit 0, `outcome: "clean"`, `findings: 0`, and `"leak-scan"` evidence entry `evidence[0].value.fails == 0` when `fails == 0`.
- Executed Sets `testeff`, `testeff2`, `testeff3`, `testeff4`, `testeff5` (`38wat-yib42`), and `testeff6` (`50kiw-pah77`) established the non-weakening measurement rule: never weaken defect-detection tests solely to force the 120s thorough-tier ceiling; record real measured wall-time reduction and file a tracked follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
- Whole-Set verification for orchestrator `42tus-fij77` is explicitly owned by this child plan (`57vex-wix23`, depending on `executed:16noj-qer52`, `executed:25piv-vox42`, `executed:79xen-quc97`, `executed:78yif-jej82`, `executed:88nek-naj78`, and `executed:79xez-nug49`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / QA | After Orders 01 through 06 optimize the 10 slowest remaining thorough-tier test files and shared production hot paths, `tests/slow_allowlist.txt` will contain newly sub-2s entries that must be pruned before confirming `0 unlisted slow tests`. |
| F-02 | Medium | Low | QA | Combined HEAD after six parallel optimization plans requires one authoritative whole-Set measurement of `make test-all`, bare `python3 -m pytest` (`< 30.00s`), `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture durations, prune, and commit tests/slow_allowlist.txt on combined HEAD"] --> E2["E-02: Measure make test-all, bare pytest < 30s, and aw suite"]
    E2 --> D{"make test-all > 120s?"}
    D -- "Yes" --> BL["E-03(1): File or reuse tracked Wave 8 backlog item via aw backlog new --apply (--scope-reason)"]
    D -- "No" --> OK["E-03(1): Record <= 120s whole-Set metrics"]
    BL --> E3["E-03(2-5): Run mypy, aw check, aw attention, and aw sanitize on final HEAD"]
    OK --> E3
```

1. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Capture per-test call durations (`--durations=0 --durations-min=0.5`), cross-check every entry against `--collect-only`, remove nonexistent and consistently sub-2s Wave 7 entries, document any genuinely `> 2.0s` unlisted thorough test, and commit (or acknowledge with `--scope-ack` if unchanged).
2. **Whole-Set test-suite measurement (Remediation Risk: Low):** Record host CPU/load, run post-prune `make test-all` (confirming `0 unlisted slow tests` and capturing per-file `>= 0.5s` sums against the `237.17s` 10-file baseline), run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` on an unloaded host), and run `aw suite` on combined HEAD.
3. **Wave 8 tracking and whole-Set conformance (Remediation Risk: Low):** File (or reuse on retry) and commit a tracked Wave 8 follow-up backlog item via `aw backlog new --apply --summary ... --body ...` if `make test-all` still exceeds 120s, then run `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` on the final HEAD.

## Deferred / out of scope (with reason)

- Wave 8 speedup for any remaining slow test files outside the 10 files named in backlog `46fuz-mey44`: evaluated conditionally in `E-03` after measuring combined HEAD and filed via `aw backlog new --apply` only if `make test-all` remains above 120s.
  - Carrier-Declined: conditional on E-03 combined thorough-tier measurement; E-03 creates a tracked Wave 8 backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 8 speedup is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/slow_allowlist.txt`).
- Under-scope: none. Owns allowlist hygiene, all whole-Set acceptance criteria from `46fuz-mey44`, and conditional Wave 8 follow-up filing via `--scope-reason`.

## Required tests / validation

- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 nonexistent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 7's 10 target files, measured reduction in the Wave 7 10-file `>= 0.5s` call-duration sum against `237.17s` and overall wall time against `496.08s`).
- Combined bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (exit 0, `< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host) and `aw suite` (exit 0, 0 failures).
- `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` evidence entry `evidence[0].value.fails == 0`) on the final HEAD (including any newly committed Wave 8 backlog item).

## Spec / documentation sync

N/A: prunes `tests/slow_allowlist.txt` and records whole-Set verification metrics; no Command-Line Interface (CLI) flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `46fuz-mey44` and executed Set `testeff6` (`50kiw-pah77`) establish the exact verification commands, 120s measurement rule, and follow-up filing rule.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 nonexistent node IDs, 0 duplicates, and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    ```text
    (1) Before and after entry counts for tests/slow_allowlist.txt (re-derived at execution time):
    BEFORE (main f06caf717): total_lines=303 entries=301
    AFTER bringing forward attempt-2 reconciliation (87e784df9): total_lines=328 entries=326 (-13 fast Wave 7 entries, +38 >2.0s thorough tests)
    AFTER adding 3 observed >=2.0s thorough tests from uncontested Run 3 (cc545bfd3): total_lines=331 entries=329 (-13 fast Wave 7 entries, +41 >=2.0s thorough tests, net +28)

    (2) --collect-only cross-check (`python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`) on `cc545bfd3`:
    COLLECT_RC= 0
    COLLECT_SUMMARY: 16626 tests collected in 6.42s
    FINAL_ALLOWLIST: total_lines=331 entries=329 collected=16626 missing=0 dups=0 malformed=0

    (3) Post-prune `SLOW TESTS REPORT` section from uncontested `make test-all` (Run 5 on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived collected test count (with `16,234` in `46fuz-mey44` as historical context), `def test_*` function-name comparison and `git diff --stat` confirmation of zero deleted test functions across Wave 7's 10 target files, `0 unlisted slow tests`, Wave 7 10-file `>= 0.5s` call-duration sum compared against `237.17s` in `46fuz-mey44`, and overall wall time compared against `496.08s` (noting any concurrent test additions), (3) bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host, and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
    ```text
    (1) & (2) Uncontested `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8` (Run 5):
    HEAD=cc545bfd3f541d380c4249a2af7f14b493ddb5a8
    START_CPU_LOAD: 12 (5.30419921875, 9.248046875, 10.12158203125)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    (48297 durations < 0.5s hidden.  Use -vv to show these durations.)
    16617 passed, 8 skipped, 1 xpassed, 21 warnings in 521.76s (0:08:41)
    MAKE_TEST_ALL_RC=0
    END_CPU_LOAD: 12 (7.4697265625, 7.79052734375, 8.9833984375)
    FAILED_COUNT=0

    Re-derived collected test count and Wave 7 10-file non-deletion verification (`4a2132d67..HEAD`):
    Collected tests: 16,626 (+392 vs 16,234 in 46fuz-mey44, including the concurrently added 34.81s cold-cache tests/test_typecheck_gate.py).
    AST `def test_*` function-name comparison across Wave 7's 10 target files:
      tests/test_installer.py: before=178 after=181 removed=0 added=3
      tests/test_oc_runipd.py: before=175 after=176 removed=0 added=1
      tests/test_ctrlc_prompt_injection.py: before=18 after=18 removed=0 added=0
      tests/test_synth_finalize.py: before=20 after=22 removed=0 added=2
      tests/test_production_fix_it.py: before=13 after=14 removed=0 added=1
      tests/test_hook_and_suite_fix_it.py: before=10 after=10 removed=0 added=0
      tests/test_suite_cache.py: before=20 after=22 removed=0 added=2
      tests/test_research_index_name_fm_mismatch.py: before=7 after=7 removed=0 added=0
      tests/test_runfresh_end_to_end.py: before=6 after=6 removed=0 added=0
      tests/test_orchestrator_status_gate.py: before=13 after=13 removed=0 added=0
    TOTAL: before=460 after=469 removed=0 added=9
    `git diff --stat 4a2132d67..HEAD` across the 10 target files:
      10 files changed, 1587 insertions(+), 203 deletions(-)

    Wave 7 10-file >=0.5s call-duration sum (Run 5 on cc545bfd3):
      tests/test_installer.py: 24.06s (27 tests >=0.5s) [base 35.81s, delta -11.75s]
      tests/test_oc_runipd.py: 32.86s (24 tests >=0.5s) [base 27.63s, delta +5.23s]
      tests/test_ctrlc_prompt_injection.py: 29.14s (8 tests >=0.5s) [base 27.24s, delta +1.90s]
      tests/test_synth_finalize.py: 25.47s (16 tests >=0.5s) [base 26.85s, delta -1.38s]
      tests/test_production_fix_it.py: 26.96s (13 tests >=0.5s) [base 23.07s, delta +3.89s]
      tests/test_hook_and_suite_fix_it.py: 11.17s (6 tests >=0.5s) [base 20.81s, delta -9.64s]
      tests/test_suite_cache.py: 12.31s (8 tests >=0.5s) [base 19.14s, delta -6.83s]
      tests/test_research_index_name_fm_mismatch.py: 1.40s (2 tests >=0.5s) [base 19.06s, delta -17.66s]
      tests/test_runfresh_end_to_end.py: 19.50s (6 tests >=0.5s) [base 18.78s, delta +0.72s]
      tests/test_orchestrator_status_gate.py: 0.81s (1 tests >=0.5s) [base 18.78s, delta -17.97s]
    WAVE7_TOTAL: 183.68s (base 237.17s, delta -53.49s / -22.6%)
    Overall make test-all wall time: 521.76s (0:08:41) on 6 pytest-xdist workers vs 496.08s in 46fuz-mey44 (+25.68s overall while absorbing +392 concurrently added tests including the 34.81s cold-cache tests/test_typecheck_gate.py test).

    (3) Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8` (unloaded 12-CPU host, load 7.62 -> 6.98 <= 12):
    HEAD=cc545bfd3f541d380c4249a2af7f14b493ddb5a8
    BARE_START_CPU_LOAD: 12 (7.623046875, 10.26123046875, 10.47705078125)
    NOTE: 12566 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4059 passed, 1 skipped, 7 warnings in 29.63s
    BARE_RC=0
    BARE_END_CPU_LOAD: 12 (6.978515625, 9.81884765625, 10.32080078125)

    (4) `aw suite` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`:
    HEAD=cc545bfd3f541d380c4249a2af7f14b493ddb5a8
    SUITE_CPU_LOAD: 12 (6.18896484375, 7.490234375, 8.86572265625)
    NOTE: 12566 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4059 passed, 1 skipped, 7 warnings in 29.03s
    AW_SUITE_RC=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs on the final combined HEAD (after committing any conditional Wave 8 backlog item) for (1) if `make test-all` still exceeds 120s, the Wave 7 10-file `>= 0.5s` call-duration delta (against `237.17s`), the ranked next top-10 slowest remaining files, and the created (or reused on retry) Wave 8 backlog item `id6` committed via `aw commit 57vex-wix23 --scope-reason ...`, (2) `python3 -m mypy agent_workflows` (0 issues), (3) `aw check --agent` (0 errors or warnings introduced by Set `testeff7`), (4) `aw attention --check` (exit 0), and (5) `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` evidence entry `evidence[0].value.fails == 0`).
  - Observed evidence:
    ```text
    (1) Wave 7 10-file >=0.5s call-duration delta and ranked next top-10 slowest remaining files (from uncontested Run 5 on cc545bfd3; Wave 7 10-file sum reduced 237.17s -> 183.68s, -53.49s / -22.6%; make test-all wall time 521.76s > 120s):
     1. tests/test_typecheck_gate.py (34.81s, 1 tests >=0.5s)
     2. tests/test_oc_runipd.py (32.86s, 24 tests >=0.5s)
     3. tests/test_ctrlc_prompt_injection.py (29.14s, 8 tests >=0.5s)
     4. tests/test_production_fix_it.py (26.96s, 13 tests >=0.5s)
     5. tests/test_synth_finalize.py (25.47s, 16 tests >=0.5s)
     6. tests/test_installer.py (24.06s, 27 tests >=0.5s)
     7. tests/test_runner_verified_split.py (20.65s, 20 tests >=0.5s)
     8. tests/test_gradcover_end_to_end.py (20.51s, 4 tests >=0.5s)
     9. tests/test_runfresh_end_to_end.py (19.50s, 6 tests >=0.5s)
    10. tests/test_inlane_retirement_lands.py (19.32s, 7 tests >=0.5s)

    Tracked Wave 8 follow-up backlog item (already open on disk on main; reused without duplicating per E-03):
    id6: 11zid-pom80
    path: .aw/records/backlog/open/20261230-testeff7-01-11zid-pom80-wave8-thorough-suite-speedup.backlog.md
    meta: .aw/records/meta/11zid-pom80.jsonl

    (2) `python3 -m mypy agent_workflows` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`:
    Success: no issues found in 272 source files
    MYPY_RC=0

    (3) `aw check --agent` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":48,"findings_by_severity":{"error":0,"warning":0,"info":48},"evidence":["inventory","rules"],...}
    CHECK_RC=0

    (4) `aw attention --check` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`:
    aw attention --check: the view is valid. 4258 items checked, 0 violations.
    ATTENTION_RC=0

    (5) `aw sanitize --agent --verbose` on `cc545bfd3f541d380c4249a2af7f14b493ddb5a8`:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13047,"findings":0,"evidence":[{"key":"leak-scan","value":{"fails":0,"warns":0,"checked":13047},"status":"clean","detail":""}],"next":null}
    SANITIZE_RC=0
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 57vex-wix23 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence (including a conditional Wave 8 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-03`), make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 57vex-wix23 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 57vex-wix23 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
