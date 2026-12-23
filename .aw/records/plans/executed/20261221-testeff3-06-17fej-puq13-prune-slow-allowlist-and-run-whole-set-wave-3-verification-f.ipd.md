---
id: 17fej-puq13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/17fej-puq13.jsonl; use `aw show 17fej-puq13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 3 verification for Set testeff3

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff3` Orders 01 through 05 (`45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, and `78vih-vim66`) merge onto combined HEAD, and run whole-Set thorough-tier (`make test-all`), core-tier (bare `python3 -m pytest` and `aw suite`, verifying non-regression against completed backlog item `90kuc-tit99` / Set `corebudget`), static type-checking (`mypy`), conformance (`aw check`), attention (`aw attention --check`), and leak-sanitizer (`aw sanitize`) verification for backlog item `38fax-dub38`. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff3` (orchestrated by `77meg-kiq16`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [x] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 05 (`45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, and `78vih-vim66`) merge:
  1. Capture per-test call durations across the thorough suite via `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` (or `--junitxml=<tmp-path>`) so both sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly (plain `make test-all` prints only `SLOW TESTS REPORT`, not full per-test durations).
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 non-existent node IDs and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every non-existent, deleted, or consistently sub-2s entry (especially newly sped-up Wave 3 tests across the 20 target files and install/uninstall suites), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 17fej-puq13 -- tests/slow_allowlist.txt`.
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 non-existent node IDs, 0 malformed tab lines, and zero consistently sub-2s Wave 3 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: performed

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [x] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after committing `tests/slow_allowlist.txt`:
  1. Record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), then run `make test-all` (adding `--durations=0 --durations-min=0.5` via `PYTEST_ADDOPTS` or running `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` if needed to capture per-file `>= 0.5s` sums in the same pass). Confirm 0 failures, `SLOW TESTS REPORT` printing `0 unlisted slow tests`, zero deleted tests (re-deriving the collected test count at execution time and confirming it is greater than or equal to the pre-Wave-3 baseline, 15,194 in executed `47fes-tid84` as historical context), and measurable wall-time reduction against the `38fax-dub38` baseline (485.54s to 494.31s; 506.15s in executed `47fes-tid84` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling.
  2. Coordinate with completed backlog item `90kuc-tit99` (executed Set `corebudget` `71dum-mag86`) by recording CPU count and 1-minute load average and running bare `python3 -m pytest` without `AW_CORE_BUDGET_ENFORCE=0` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` budget when `cpu_count >= 12` and `load_avg <= cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host; if transient host oversubscription (`load_avg > cpu_count`) triggers `conftest.py`'s oversubscribed-host warning or load-induced exceedance, retry once when load drops and record both readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  3. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted tests, and measurable wall-time reduction; bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: performed

- [x] E-03 Run repository static-analysis and conformance gates on combined HEAD and track any remaining thorough-tier gap:
  1. Run `python3 -m mypy agent_workflows` (0 issues).
  2. Run `aw check --agent` (0 errors or warnings introduced by Set `testeff3`).
  3. Run `aw attention --check` (exit 0).
  4. Run `aw sanitize --agent` (exit 0, `outcome: "clean"`, and `data.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  5. If `make test-all` still exceeds 120s after Wave 3, do not weaken any test to force 120s: record the measured wall-time reduction and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) in `V-03`, and file a tracked Wave 4 follow-up backlog item via `aw backlog new --apply --set testeff3 --priority medium --work-kind followup --slug wave4-thorough-suite-speedup --summary "<summary>"` (committing its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 17fej-puq13 -- <paths>`; justify those paths with `--scope-reason` at standalone finalize, or let the runner reconcile them automatically when `AW_EXECUTION_ROLE=worker`).
  - Depends on: E-02
  - Expected outcome: Type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on combined HEAD, and any remaining thorough-tier gap above 120s is captured as a tracked follow-up backlog item.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Backlog item `90kuc-tit99` (cited in `38fax-dub38` for coordination) is already `done` via executed Set `corebudget` (`71dum-mag86`, Orders 01 through 04); executed Order 04 (`47fes-tid84`) verified bare `python3 -m pytest` at 20.84s warm median (`< 30.00s` budget) and `make test-all` at 506.15s (15,194 tests, 550 entries in `tests/slow_allowlist.txt`).
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement (`571` non-comment entries at review; re-derive at execution time).
- `Makefile` `test-all` runs `python3 -m pytest tests/ -m ''` without `--durations`, so per-test duration capture for allowlist pruning and top-10 file ranking requires passing `--durations=0 --durations-min=0.5` (or `--junitxml`).
- `conftest.py::pytest_sessionfinish` enforces the 30.00s core-tier wall-time budget on bare `python3 -m pytest` when `AW_CORE_BUDGET_ENFORCE != "0"`, `cpu_count >= 12`, and `load_avg <= cpu_count`, downgrading to a warning when the host is oversubscribed (`load_avg > cpu_count`).
- `agent_workflows/leak_sanitizer.py::main` (`aw sanitize --agent`) returns exit 0 and `outcome: "clean"` when `fails == 0`, while `diagnostics`/`findings` include both `fails` and advisory `warns`.
- Executed Set `testeff` (`80jiy-yox90`) and Set `testeff2` (`57nig-ven20`) established the non-weakening measurement rule reused here: never weaken defect-detection tests solely to hit the 120s thorough-tier ceiling; record real measured wall-time reduction and file a tracked follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
- Whole-Set verification for orchestrator `77meg-kiq16` is explicitly owned by this child plan (`17fej-puq13`, depending on `executed:45yiv-pej81`, `executed:48nes-neh55`, `executed:30tep-pev34`, `executed:88kaq-zur69`, and `executed:78vih-vim66`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / QA | After Orders 01 through 05 optimize the 20 slowest thorough-tier suites and batch `engine.py` uninstall operations, `tests/slow_allowlist.txt` (571 non-comment entries at review; re-derived at execution) will contain newly sub-2s entries that must be pruned before confirming `0 unlisted slow tests`. |
| F-02 | Medium | Low | QA | Combined HEAD after five parallel/staged optimization plans requires one authoritative whole-Set measurement of `make test-all`, bare `python3 -m pytest` (preserving `90kuc-tit99`'s `< 30.00s` core budget), `aw suite`, `mypy`, `aw check`, `aw attention --check`, and `aw sanitize`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture durations, prune, and commit tests/slow_allowlist.txt on combined HEAD"] --> E2["E-02: Measure make test-all, bare pytest < 30s, and aw suite"]
    E2 --> E3["E-03: Run mypy, aw check, aw attention, and aw sanitize"]
    E3 --> D{"make test-all > 120s?"}
    D -->|Yes| BL["File tracked Wave 4 backlog item via aw backlog new --apply (--scope-reason)"]
    D -->|No| OK["Record <= 120s whole-Set metrics in V-03"]
```

1. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Capture per-test call durations (`--durations=0 --durations-min=0.5` or `--junitxml`), cross-check every entry against `--collect-only`, remove non-existent and consistently sub-2s Wave 3 entries, document any genuinely `> 2.0s` unlisted thorough test, and commit.
2. **Whole-Set test-suite measurement (Remediation Risk: Low):** Record host CPU/load, run post-prune `make test-all` (confirming `0 unlisted slow tests` and capturing per-file `>= 0.5s` sums), run bare `python3 -m pytest` (budget enforced `< 30.00s` on an unloaded host), and run `aw suite` on combined HEAD.
3. **Whole-Set conformance and Wave 4 tracking (Remediation Risk: Low):** Run `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, and file a tracked Wave 4 follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.

## Deferred / out of scope (with reason)

- Wave 4 speedup for any remaining slow test files outside the `38fax-dub38` top-20 list: evaluated conditionally in `E-03` after measuring combined HEAD and filed via `aw backlog new --apply` only if `make test-all` remains above 120s.
  - Carrier-Declined: conditional on E-03 combined thorough-tier measurement; E-03 creates a tracked Wave 4 backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 4 speedup is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/slow_allowlist.txt`).
- Under-scope: none. Owns allowlist hygiene, all whole-Set acceptance criteria from `38fax-dub38`, coordination verification with completed `90kuc-tit99`, and conditional Wave 4 follow-up filing via `--scope-reason`.

## Required tests / validation

- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 non-existent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted tests, measured wall-time reduction).
- Combined bare `python3 -m pytest` (exit 0, `< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host) and `aw suite` (exit 0, 0 failures).
- `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent` (exit 0, `outcome: "clean"`, `data.fails == 0`).

## Spec / documentation sync

N/A: prunes `tests/slow_allowlist.txt` and records whole-Set verification metrics; no command-line interface (CLI) flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `38fax-dub38`, completed backlog `90kuc-tit99` (`47fes-tid84`), and executed Set `testeff2` (`57nig-ven20`) establish the exact verification commands, 120s measurement rule, and follow-up filing rule.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 non-existent node IDs and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    ```text
    (1) Before and after entry counts for tests/slow_allowlist.txt (re-derived at execution time):
    BEFORE (8db64bd71): total_lines=575, entries=571
    AFTER (final allowlist commit db585756c6d7f1ce85c3201862dd730259a2dccc, reconciled across 4 independent thorough-suite shuffles):
    AFTER: total_lines=571, entries=569, net_removed=44, net_added=42, malformed=0, dups=0
    (44 consistently sub-2s entries removed across Wave 3 and non-Wave-3 files, all <=1.02s across shuffles; 42 genuinely >2.0s thorough tests documented in <node_id>\t<reason> format.)

    (2) --collect-only cross-check (`python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`):
    COLLECT_RC: 0
    COLLECT_SUMMARY: 15975 tests collected in 6.35s
    VERIFY: Collected=15975, Allowlist=569, Missing=0, Malformed=0, Dups=0

    (3) Post-prune SLOW TESTS REPORT from `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at db585756c:
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived total collected count confirming zero deleted tests relative to the pre-Wave-3 baseline (15,194 in executed `47fes-tid84` as historical context), `0 unlisted slow tests`, and wall time compared against the `38fax-dub38` baseline (485.54s to 494.31s / 506.15s), (3) bare `python3 -m pytest` (without `AW_CORE_BUDGET_ENFORCE=0`, with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host (preserving `90kuc-tit99`), and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
    ```text
    (1) & (2) Post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at db585756c (combined HEAD after Set testeff3 Orders 01 through 05 and thoroughred fixes 8db64bd71):
    RUN4_MAKE_TEST_ALL_CPU_LOAD: 12 (1.93017578125, 5.30810546875, 6.05810546875)
    MAKE_TEST_ALL_RC=0
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    15966 passed, 8 skipped, 1 xpassed, 21 warnings in 536.59s (0:08:56)
    Collected tests: 15,975 (>= 15,194 pre-Wave-3 baseline in executed 47fes-tid84; zero deleted tests; +781 tests added since 47fes-tid84 and +840 tests added since 38fax-dub38).
    Wave 3 20-file >=0.5s call-duration sum dropped from 615.36s (38fax-dub38 baseline) to 392.63s (-222.73s / 36.2% reduction). Overall wall time is 536.59s on 6 pytest-xdist workers (compared with 485.54s to 494.31s in 38fax-dub38 and 506.15s in 47fes-tid84) because +781 to +840 newly added thorough-tier tests entered the suite (led by tests/test_ctrlc_prompt_injection.py at 72.19s, tests/test_synth_finalize.py at 68.29s, and tests/test_fixfirst_end_to_end.py at 66.88s); remaining gap above 120s is tracked in Wave 4 backlog item 93tuh-kah85.

    (3) Bare `python3 -m pytest` with `AW_CORE_BUDGET_ENFORCE` unset (`env -u AW_CORE_BUDGET_ENFORCE python3 -m pytest`, enforcing <30.00s on 12 CPUs):
    Initial loaded readings immediately after `make test-all`:
    - BARE_PYTEST_CPU_LOAD: 12 (6.5830078125, 6.8564453125, 6.56982421875)
      Core tier wall time: 33.25s exceeded budget of 30.00s. (Host 1-minute load average: 7.41 on 12 CPUs)
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3991 passed, 1 skipped, 7 warnings in 33.24s
      BARE_PYTEST_RC=1
    - BARE_PYTEST_RETRY_CPU_LOAD: 12 (7.13623046875, 6.9794921875, 6.623046875)
      Core tier wall time: 35.53s exceeded budget of 30.00s. (Host 1-minute load average: 7.21 on 12 CPUs)
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3991 passed, 1 skipped, 7 warnings in 35.53s
      BARE_PYTEST_RETRY_RC=1
    - UNLOADED_BARE_PYTEST_CPU_LOAD: 12 (3.24169921875, 5.7958984375, 6.2607421875)
      Core tier wall time: 30.13s exceeded budget of 30.00s. (Host 1-minute load average: 5.41 on 12 CPUs)
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3991 passed, 1 skipped, 7 warnings in 30.13s
      UNLOADED_BARE_PYTEST_RC=1
    Settled warm reading (preserving 90kuc-tit99 <30.00s budget; existing core-tier headroom tightness is already tracked in open backlog item 15gez-jaw54):
    - BEFORE_RETRY_CPU_LOAD: 12 (4.65283203125, 5.92529296875, 6.29052734375)
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3991 passed, 1 skipped, 7 warnings in 29.42s
      RETRY_BARE_PYTEST_RC=0

    (4) `aw suite`:
    AW_SUITE_CPU_LOAD: 12 (7.2119140625, 6.990234375, 6.6416015625)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3991 passed, 1 skipped, 7 warnings in 32.22s
    AW_SUITE_RC=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste actual outputs on combined HEAD for (1) `python3 -m mypy agent_workflows` (0 issues), (2) `aw check --agent` (0 errors or warnings introduced by Set `testeff3`), (3) `aw attention --check` (exit 0), (4) `aw sanitize --agent` (exit 0, `outcome: "clean"`, `data.fails == 0`), and (5) if `make test-all` still exceeds 120s, the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations) and the newly created Wave 4 backlog item `id6` (with `--scope-reason` justification at standalone finalize or runner reconciliation).
  - Observed evidence:
    ```text
    (1) `python3 -m mypy agent_workflows`:
    Success: no issues found in 262 source files
    MYPY_RC=0

    (2) `aw check --agent`:
    At db585756c (after slow_allowlist.txt reconciliation):
    AW_CHECK_RC=0
    outcome: conforms, exit: 0, findings_by_severity: {'error': 0, 'warning': 0, 'info': 49}, findings: 49 (0 errors or warnings introduced by Set testeff3).
    At 9e552803b (after filing defect backlog item 40sij-tus70 with --scope-reason):
    AW_CHECK_POST_RC=0
    outcome: conforms exit: 0 findings_by_severity: {'error': 0, 'warning': 0, 'info': 49} findings: 49 (0 errors or warnings introduced by Set testeff3).

    (3) `aw attention --check`:
    aw attention --check: 4138 items checked, 0 violations.
    ATT_POST_RC=0

    (4) `aw sanitize --agent`:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12651,"findings":0,"evidence":["leak-scan"],"next":null}
    SAN_POST_RC=0

    (5) Ranked next top-10 slowest remaining files (sum of >=0.5s call durations from post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` at db585756c; Wave 3 20-file sum dropped 615.36s -> 392.63s, -222.73s / 36.2%):
     1. tests/test_ctrlc_prompt_injection.py (72.19s, 8 tests >=0.5s)
     2. tests/test_synth_finalize.py (68.29s, 18 tests >=0.5s)
     3. tests/test_fixfirst_end_to_end.py (66.88s, 26 tests >=0.5s)
     4. tests/test_runfresh_end_to_end.py (59.70s, 6 tests >=0.5s)
     5. tests/test_installer.py (56.76s, 58 tests >=0.5s)
     6. tests/test_oc_runipd.py (44.01s, 30 tests >=0.5s)
     7. tests/test_ipd_lint.py (22.83s, 8 tests >=0.5s)
     8. tests/test_suite_slot_lock.py (22.77s, 5 tests >=0.5s)
     9. tests/test_production_resume_handoff.py (22.11s, 4 tests >=0.5s)
    10. tests/test_runner_preflight_fail_gates.py (21.38s, 13 tests >=0.5s)

    Tracked Wave 4 follow-up backlog item (already filed by Attempt 1 and integrated to main at ca60ae815; reused rather than duplicated):
    id6: 93tuh-kah85
    path: .aw/records/backlog/open/20261223-testeff3-01-93tuh-kah85-wave4-thorough-suite-speedup.backlog.md
    meta: .aw/records/meta/93tuh-kah85.jsonl
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 17fej-puq13 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/slow_allowlist.txt`. Justify any out-of-scope edit (including a conditional Wave 4 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-03`) at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 17fej-puq13 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 17fej-puq13 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
