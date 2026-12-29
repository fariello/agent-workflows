---
id: 50kiw-pah77
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/50kiw-pah77.jsonl; use `aw show 50kiw-pah77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 6 verification for Set testeff6

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff6` Orders 01 through 06 (`68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, and `41nuc-cuk50`) merge onto combined HEAD. Execute whole-Set verification for backlog item `24hat-yih93` across the thorough tier (`make test-all`), core tier (bare `python3 -m pytest` under 30.00s and `aw suite`), static type-checking (`mypy`), conformance (`aw check --agent`), attention (`aw attention --check`), and leak-sanitizer (`aw sanitize --agent --verbose`) gates. This Implementation Plan Document (IPD) is Order 07 of plan Set `testeff6` (orchestrated by `61juv-poc94`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [x] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 (`68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `15ved-bug88`, and `41nuc-cuk50`) merge:
  1. Capture per-test call durations across the thorough suite via `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5`) so both sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly without modifying `pyproject.toml`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 nonexistent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every nonexistent, deleted, or consistently sub-2s entry (especially newly sped-up Wave 6 tests across the 10 target files named in `24hat-yih93`), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 50kiw-pah77 -- tests/slow_allowlist.txt` (if pruning produces zero diff, skip the commit and acknowledge the unmodified path via `--scope-ack` at finalize).
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 nonexistent node IDs, 0 duplicate entries, 0 malformed tab lines, and zero consistently sub-2s Wave 6 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [x] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after `E-01` commits `tests/slow_allowlist.txt` (or confirms zero diff):
  1. Record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`). If `E-01` modified `tests/slow_allowlist.txt`, run `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on the post-prune commit; if `E-01` produced zero diff on `tests/slow_allowlist.txt`, you may reuse `E-01`'s already-captured `make test-all` output on the identical HEAD.
  2. Confirm 0 failures and `SLOW TESTS REPORT` printing `0 unlisted slow tests`. Verify zero deleted test functions across Wave 6's 10 target files by comparing the set of `def test_*` function names at `542018224` against `HEAD` alongside `git diff 542018224..HEAD -- tests/test_synth_finalize.py tests/test_installer.py tests/test_oc_runipd.py tests/test_ctrlc_prompt_injection.py tests/test_question_parking.py tests/test_synth_engine_spec.py tests/test_production_fix_it.py tests/test_synth_e2e.py tests/test_runner_preflight_fail_gates.py tests/test_freeze_time_refusal.py` (confirming zero removed test function names, avoiding false positives on reformatted signatures), re-deriving the collected test count at execution time (with `16,227` in `24hat-yih93` / `38wat-yib42` as historical context). Confirm measurable reduction in the Wave 6 10-file `>= 0.5s` call-duration sum against the `24hat-yih93` baseline (`251.91s` at `542018224`) alongside overall `make test-all` wall time compared against `499.21s` in `24hat-yih93` on 6 pytest-xdist workers (noting any concurrent suite growth in collected tests).
  3. Record CPU count and 1-minute load average and run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` core-tier budget when `cpu_count >= 12` and `load_avg <= cpu_count`, downgrading to a warning when `load_avg > cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host. If residual load triggers a load-induced budget exceedance or an oversubscribed-host warning (`load_avg > cpu_count`), wait for load to settle, retry once, and record all readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  4. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 6's 10 target files, and measurable reduction in the Wave 6 10-file `>= 0.5s` call-duration sum (and overall wall time accounting for any concurrent test additions); bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: performed

- [x] E-03 Track any remaining thorough-tier gap above 120s and run repository static-analysis and conformance gates on the final combined HEAD:
  1. If `make test-all` still exceeds 120s after Wave 6, do not weaken any test to force 120s. Record the measured wall-time reduction, the Wave 6 10-file `>= 0.5s` call-duration delta (against `251.91s`), and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) for `V-03`. Check whether an open Wave 7 backlog item (`wave7-thorough-suite-speedup` under Set `testeff6`) already exists on disk and reuse it on retry rather than duplicating. Otherwise create a tracked Wave 7 follow-up backlog item via `aw backlog new --apply --set testeff6 --priority medium --work-kind followup --slug wave7-thorough-suite-speedup --summary "<one-line summary>" --body "<metrics, ranked top-10 files, and acceptance criteria>"` and commit its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 50kiw-pah77 --scope-reason <backlog-path>="conditional Wave 7 follow-up backlog item per E-03" --scope-reason <meta-path>="metadata log for conditional Wave 7 follow-up backlog item per E-03" -- <backlog-path> <meta-path>`.
  2. Run `python3 -m mypy agent_workflows` (0 issues).
  3. Run `aw check --agent` on the final HEAD (including any newly committed Wave 7 backlog item; 0 errors or warnings introduced by Set `testeff6`).
  4. Run `aw attention --check` on the final HEAD (exit 0).
  5. Run `aw sanitize --agent --verbose` on the final HEAD (exit 0, `outcome: "clean"`, `findings == 0`, and `"leak-scan"` evidence entry `evidence[0].value.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  - Depends on: E-02
  - Expected outcome: Any remaining thorough-tier gap above 120s is captured as a single tracked Wave 7 follow-up backlog item committed with `--scope-reason`, and type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on the final combined HEAD.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed Set `testeff5` Order 07 (`38wat-yib42`) and backlog item `24hat-yih93` recorded the pre-Wave-6 combined-HEAD baseline at `542018224`: 16,227 collected tests, 330 non-comment entries in `tests/slow_allowlist.txt` (332 lines on disk) with `0 unlisted slow tests`, `251.91s` combined `>= 0.5s` call duration across the 10 Wave 6 target files (`36.15 + 33.55 + 27.37 + 26.62 + 25.17 + 20.96 + 20.87 + 20.54 + 20.48 + 20.20`), and `make test-all` running in `499.21s` on 6 pytest-xdist workers on a 12-CPU host (1-minute load average `4.19`).
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement.
- `conftest.py::pytest_sessionfinish` enforces the 30.00s core-tier wall-time budget on bare `python3 -m pytest` when `AW_CORE_BUDGET_ENFORCE != "0"`, `AW_TEST_TIER != "thorough"`, `cpu_count >= 12`, and `load_avg <= cpu_count`, downgrading to a warning (exit 0) when the host is oversubscribed (`load_avg > cpu_count`).
- `agent_workflows/leak_sanitizer.py::main` (`aw sanitize --agent --verbose`) returns exit 0, `outcome: "clean"`, `findings: 0`, and `"leak-scan"` evidence entry `evidence[0].value.fails == 0` when `fails == 0`.
- Executed Sets `testeff`, `testeff2`, `testeff3` (`17fej-puq13`), `testeff4` (`22gij-qiv38`), and `testeff5` (`38wat-yib42`) established the non-weakening measurement rule: never weaken defect-detection tests solely to force the 120s thorough-tier ceiling; record real measured wall-time reduction and file a tracked follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
- Whole-Set verification for orchestrator `61juv-poc94` is explicitly owned by this child plan (`50kiw-pah77`, depending on `executed:68saj-yaw69`, `executed:67cif-cos34`, `executed:79gan-fok54`, `executed:80zub-qub21`, `executed:15ved-bug88`, and `executed:41nuc-cuk50`).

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
    D -- "Yes" --> BL["E-03(1): File or reuse tracked Wave 7 backlog item via aw backlog new --apply (--scope-reason)"]
    D -- "No" --> OK["E-03(1): Record <= 120s whole-Set metrics"]
    BL --> E3["E-03(2-5): Run mypy, aw check, aw attention, and aw sanitize on final HEAD"]
    OK --> E3
```

1. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Capture per-test call durations (`--durations=0 --durations-min=0.5`), cross-check every entry against `--collect-only`, remove nonexistent and consistently sub-2s Wave 6 entries, document any genuinely `> 2.0s` unlisted thorough test, and commit (or acknowledge with `--scope-ack` if unchanged).
2. **Whole-Set test-suite measurement (Remediation Risk: Low):** Record host CPU/load, run post-prune `make test-all` (confirming `0 unlisted slow tests` and capturing per-file `>= 0.5s` sums against the `251.91s` 10-file baseline), run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` on an unloaded host), and run `aw suite` on combined HEAD.
3. **Wave 7 tracking and whole-Set conformance (Remediation Risk: Low):** File (or reuse on retry) and commit a tracked Wave 7 follow-up backlog item via `aw backlog new --apply --summary ... --body ...` if `make test-all` still exceeds 120s, then run `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` on the final HEAD.

## Deferred / out of scope (with reason)

- Wave 7 speedup for any remaining slow test files outside the `24hat-yih93` top-10 list: evaluated conditionally in `E-03` after measuring combined HEAD and filed via `aw backlog new --apply` only if `make test-all` remains above 120s.
  - Carrier-Declined: conditional on E-03 combined thorough-tier measurement; E-03 creates a tracked Wave 7 backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 7 speedup is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/slow_allowlist.txt`).
- Under-scope: none. Owns allowlist hygiene, all whole-Set acceptance criteria from `24hat-yih93`, and conditional Wave 7 follow-up filing via `--scope-reason`.

## Required tests / validation

- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 nonexistent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted tests across Wave 6, measured reduction in the Wave 6 10-file `>= 0.5s` call-duration sum against `251.91s` and overall wall time against `499.21s`).
- Combined bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (exit 0, `< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host) and `aw suite` (exit 0, 0 failures).
- `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` evidence entry `evidence[0].value.fails == 0`) on the final HEAD (including any newly committed Wave 7 backlog item).

## Spec / documentation sync

N/A: prunes `tests/slow_allowlist.txt` and records whole-Set verification metrics; no command-line interface (CLI) flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `24hat-yih93` and executed Set `testeff5` (`38wat-yib42`) establish the exact verification commands, 120s measurement rule, and follow-up filing rule.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 nonexistent node IDs, 0 duplicates, and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    ```text
    (1) Before and after entry counts for tests/slow_allowlist.txt (re-derived at execution time):
    BEFORE (main d19229bfc): total_lines=332, entries=330
    AFTER final reconciliation (626362b908d01364d5acda44e888cc4cd3d9a7c9): total_lines=434, entries=432
    NET vs main (330 entries): removed=28 (including all 10 newly fast Wave 6 entries across tests/test_runner_preflight_fail_gates.py, tests/test_freeze_time_refusal.py, tests/test_synth_finalize.py, tests/test_synth_e2e.py, and tests/test_installer.py, all confirmed <1.50s), added=130 (>2.0s thorough tests observed across randomized xdist shuffles, including intermittent runner integration tests tracked in follow-up backlog item 76zud-raf26), net=+102.

    (2) --collect-only cross-check (`python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`) on 626362b908d01364d5acda44e888cc4cd3d9a7c9:
    COLLECT_RC=0
    16234 tests collected in 6.56s
    FINAL_ALLOWLIST: total_lines=434 entries=432 collected=16234 missing=0 dups=0 malformed=0

    (3) Post-prune SLOW TESTS REPORT from `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at 626362b908d01364d5acda44e888cc4cd3d9a7c9 (Run 5):
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived collected test count (with `16,227` in `24hat-yih93` as historical context), `def test_*` function-name comparison and `git diff 542018224..HEAD` confirmation of zero deleted test functions across Wave 6's 10 target files, `0 unlisted slow tests`, Wave 6 10-file `>= 0.5s` call-duration sum compared against `251.91s` in `24hat-yih93`, and overall wall time compared against `499.21s` (noting any concurrent test additions), (3) bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host, and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
    ```text
    (1) & (2) Post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on combined HEAD `626362b908d01364d5acda44e888cc4cd3d9a7c9` (Run 5):
    HEAD: 626362b908d01364d5acda44e888cc4cd3d9a7c9
    TESTALL_CPU_LOAD: 12 (4.29638671875, 6.37451171875, 5.74462890625)
    TESTALL_RC=0
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    16225 passed, 8 skipped, 1 xpassed, 21 warnings in 495.85s (0:08:15)

    Re-derived collected test count and Wave 6 10-file non-deletion verification (`542018224..HEAD`):
    Collected tests: 16,234 (+7 vs 16,227 in 24hat-yih93 / 38wat-yib42).
    AST `def test_*` function-name comparison and `git diff --stat 542018224..HEAD` across Wave 6's 10 target files:
      tests/test_synth_finalize.py: before=18 after=20 removed=0 added=2 (277 ++-)
      tests/test_installer.py: before=176 after=178 removed=0 added=2 (205 ++)
      tests/test_oc_runipd.py: before=175 after=175 removed=0 added=0 (46 +-)
      tests/test_ctrlc_prompt_injection.py: before=18 after=18 removed=0 added=0 (25 +-)
      tests/test_question_parking.py: before=7 after=7 removed=0 added=0 (162 +-)
      tests/test_synth_engine_spec.py: before=26 after=27 removed=0 added=1 (101 +)
      tests/test_production_fix_it.py: before=13 after=13 removed=0 added=0 (3011 +-)
      tests/test_synth_e2e.py: before=11 after=12 removed=0 added=1 (54 +)
      tests/test_runner_preflight_fail_gates.py: before=15 after=15 removed=0 added=0 (79 +-)
      tests/test_freeze_time_refusal.py: before=30 after=30 removed=0 added=0 (163 +-)
    TOTAL: before=489 after=495 removed=0 added=6 (0 deleted def test_* functions across all 10 files; 10 files changed, 2612 insertions(+), 1511 deletions(-)).

    Wave 6 10-file >=0.5s call-duration sum (Run 5 at 626362b908d01364d5acda44e888cc4cd3d9a7c9):
      tests/test_synth_finalize.py: 29.18s (18 tests >=0.5s) [base 36.15s, delta -6.97s]
      tests/test_installer.py: 27.17s (31 tests >=0.5s) [base 33.55s, delta -6.38s]
      tests/test_oc_runipd.py: 29.02s (26 tests >=0.5s) [base 27.37s, delta +1.65s]
      tests/test_ctrlc_prompt_injection.py: 26.39s (7 tests >=0.5s) [base 26.62s, delta -0.23s]
      tests/test_question_parking.py: 11.30s (8 tests >=0.5s) [base 25.17s, delta -13.87s]
      tests/test_synth_engine_spec.py: 17.20s (18 tests >=0.5s) [base 20.96s, delta -3.76s]
      tests/test_production_fix_it.py: 21.95s (12 tests >=0.5s) [base 20.87s, delta +1.08s]
      tests/test_synth_e2e.py: 16.41s (12 tests >=0.5s) [base 20.54s, delta -4.13s]
      tests/test_runner_preflight_fail_gates.py: 5.46s (7 tests >=0.5s) [base 20.48s, delta -15.02s]
      tests/test_freeze_time_refusal.py: 4.46s (2 tests >=0.5s) [base 20.20s, delta -15.74s]
    RUN 5 WAVE 6 TOTAL: 188.54s (baseline 24hat-yih93: 251.91s, delta: -63.37s / -25.2%).
    Overall make test-all wall time: 495.85s on 6 pytest-xdist workers (down from 499.21s in 24hat-yih93, -3.36s despite +7 newly collected tests: 16,227 -> 16,234).

    (3) Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` on `626362b908d01364d5acda44e888cc4cd3d9a7c9` (budget enforced < 30.00s on 12 CPUs, 1-min load 3.95 <= 12):
    BARE_CPU_LOAD: 12 (3.9462890625, 6.60986328125, 6.33544921875)
    NOTE: 12340 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3893 passed, 1 skipped, 7 warnings in 25.67s
    BARE_RC=0

    (4) `aw suite` on `626362b908d01364d5acda44e888cc4cd3d9a7c9`:
    SUITE_CPU_LOAD: 12 (5.7861328125, 6.8203125, 6.41259765625)
    NOTE: 12340 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3893 passed, 1 skipped, 7 warnings in 26.04s
    SUITE_RC=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs on the final combined HEAD (after committing any conditional Wave 7 backlog item) for (1) if `make test-all` still exceeds 120s, the Wave 6 10-file `>= 0.5s` call-duration delta (against `251.91s`), the ranked next top-10 slowest remaining files, and the created (or reused on retry) Wave 7 backlog item `id6` committed via `aw commit 50kiw-pah77 --scope-reason ...`, (2) `python3 -m mypy agent_workflows` (0 issues), (3) `aw check --agent` (0 errors or warnings introduced by Set `testeff6`), (4) `aw attention --check` (exit 0), and (5) `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` evidence entry `evidence[0].value.fails == 0`).
  - Observed evidence:
    ```text
    (1) Wave 6 10-file >=0.5s call-duration delta and ranked next top-10 slowest remaining files (from post-prune Run 5 at 626362b90; Wave 6 10-file sum dropped 251.91s -> 188.54s, -63.37s / -25.2%; make test-all wall time 495.85s > 120s):
     1. tests/test_turn_fix_it.py (44.00s, 8 tests >=0.5s)
     2. tests/test_fix_it_lane_adoption_snapshot.py (34.17s, 10 tests >=0.5s)
     3. tests/test_synth_finalize.py (29.18s, 18 tests >=0.5s)
     4. tests/test_oc_runipd.py (29.02s, 26 tests >=0.5s)
     5. tests/test_installer.py (27.17s, 31 tests >=0.5s)
     6. tests/test_ctrlc_prompt_injection.py (26.39s, 7 tests >=0.5s)
     7. tests/test_production_fix_it.py (21.95s, 12 tests >=0.5s)
     8. tests/test_suite_cache.py (20.44s, 9 tests >=0.5s)
     9. tests/test_hook_and_suite_fix_it.py (18.71s, 6 tests >=0.5s)
    10. tests/test_orchestrator_status_gate.py (18.32s, 9 tests >=0.5s)

    Tracked Wave 7 follow-up backlog item (reused existing open item on main per E-03 retry rule):
    id6: 46fuz-mey44
    path: .aw/records/backlog/open/20261229-testeff6-01-46fuz-mey44-wave7-thorough-suite-speedup.backlog.md
    meta: .aw/records/meta/46fuz-mey44.jsonl

    Additional defect-report follow-up backlog item filed for the intermittent +2.5s to +4.0s per-test runner slowdown observed across make test-all xdist shuffles (committed at b284bc6a3f59f2873d4e05059b1171709b33c7fb with --scope-reason):
    id6: 76zud-raf26
    path: .aw/records/backlog/open/20261229-xdistspike-01-76zud-raf26-runner-xdist-intermittent-slowdown.backlog.md
    meta: .aw/records/meta/76zud-raf26.jsonl

    (2) `python3 -m mypy agent_workflows` on final HEAD `b284bc6a3f59f2873d4e05059b1171709b33c7fb`:
    Success: no issues found in 268 source files
    FINAL_MYPY_RC=0

    (3) `aw check --agent` on final HEAD `b284bc6a3f59f2873d4e05059b1171709b33c7fb`:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":1,"warning":0,"info":48},"evidence":["inventory","rules"],"diagnostics":[{"location":".aw/records/plans/pending/20261229-execrecord-06-87fux-now67-add-clone-safe-changed-paths-and-plan-items-cli-queries-upda.ipd.md","rule":"check.ipd-dependency-findings-blocked"}, ...]}
    0 errors and 0 warnings introduced by Set `testeff6` (the sole error is pre-existing on `main` at `da3a7a051` on unrelated Set `execrecord` plan `87fux-now67`).

    (4) `aw attention --check` on final HEAD `b284bc6a3f59f2873d4e05059b1171709b33c7fb`:
    aw attention --check: the view is valid. 4219 items checked, 0 violations.
    FINAL_AW_ATTENTION_RC=0

    (5) `aw sanitize --agent --verbose` on final HEAD `b284bc6a3f59f2873d4e05059b1171709b33c7fb`:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12917,"findings":0,"evidence":[{"key":"leak-scan","value":{"fails":0,"warns":0,"checked":12917},"status":"clean","detail":""}],"next":null}
    FINAL_AW_SANITIZE_RC=0
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 50kiw-pah77 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence (including a conditional Wave 7 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-03`), make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 50kiw-pah77 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 50kiw-pah77 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
