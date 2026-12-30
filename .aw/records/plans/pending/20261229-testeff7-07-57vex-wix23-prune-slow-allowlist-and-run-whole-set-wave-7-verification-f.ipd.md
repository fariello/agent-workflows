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

- [ ] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 (`16noj-qer52`, `25piv-vox42`, `79xen-quc97`, `78yif-jej82`, `88nek-naj78`, and `79xez-nug49`) merge:
  1. Capture per-test call durations across the thorough suite via `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5`) so both newly sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly without modifying `pyproject.toml`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 nonexistent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every nonexistent, deleted, or consistently sub-2s entry (especially newly fast Wave 7 entries across the 10 target files named in `46fuz-mey44`), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 57vex-wix23 -- tests/slow_allowlist.txt` (if pruning produces zero diff, skip the commit and acknowledge the unmodified path via `--scope-ack` at finalize).
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 nonexistent node IDs, 0 duplicate entries, 0 malformed tab lines, and zero consistently sub-2s Wave 7 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: pending

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [ ] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after `E-01` commits `tests/slow_allowlist.txt` (or confirms zero diff):
  1. Record host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`). If `E-01` modified `tests/slow_allowlist.txt`, run `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on the post-prune commit; if `E-01` produced zero diff on `tests/slow_allowlist.txt`, you may reuse `E-01`'s already-captured `make test-all` output on the identical HEAD. If the post-prune run surfaces any newly observed `> 2.0s` unlisted thorough test under randomized pytest-xdist scheduling, add it to `tests/slow_allowlist.txt` in `<node_id>\t<reason>` format, commit via `aw commit 57vex-wix23 -- tests/slow_allowlist.txt`, and re-run to confirm `0 unlisted slow tests`.
  2. Confirm 0 failures and `SLOW TESTS REPORT` printing `0 unlisted slow tests`. Verify zero deleted test functions across Wave 7's 10 target files by comparing the set of `def test_*` function names at `4a2132d67` (or the Set's pre-Order-01 base commit) against `HEAD` alongside `git diff --stat` across `tests/test_installer.py`, `tests/test_oc_runipd.py`, `tests/test_ctrlc_prompt_injection.py`, `tests/test_synth_finalize.py`, `tests/test_production_fix_it.py`, `tests/test_hook_and_suite_fix_it.py`, `tests/test_suite_cache.py`, `tests/test_research_index_name_fm_mismatch.py`, `tests/test_runfresh_end_to_end.py`, and `tests/test_orchestrator_status_gate.py` (confirming zero removed test function names), re-deriving the collected test count at execution time (with `16,234` in `46fuz-mey44` as historical context). Confirm measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum against the `46fuz-mey44` baseline (`237.17s` at `4a2132d67`: `35.81 + 27.63 + 27.24 + 26.85 + 23.07 + 20.81 + 19.14 + 19.06 + 18.78 + 18.78`) alongside overall `make test-all` wall time compared against `496.08s` in `46fuz-mey44` on 6 pytest-xdist workers (noting any concurrent suite growth in collected tests).
  3. Record CPU count and 1-minute load average and run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` core-tier budget when `cpu_count >= 12` and `load_avg <= cpu_count`, downgrading to a warning when `load_avg > cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host. If residual load triggers a load-induced budget exceedance or an oversubscribed-host warning (`load_avg > cpu_count`), wait for load to settle, retry once, and record all readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  4. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 7's 10 target files, and measurable reduction in the Wave 7 10-file `>= 0.5s` call-duration sum (and overall wall time accounting for any concurrent test additions); bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: pending

- [ ] E-03 Track any remaining thorough-tier gap above 120s and run repository static-analysis and conformance gates on the final combined HEAD:
  1. If `make test-all` still exceeds 120s after Wave 7, do not weaken any test to force 120s. Record the measured wall-time reduction, the Wave 7 10-file `>= 0.5s` call-duration delta (against `237.17s`), and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) for `V-03`. Check whether an open Wave 8 backlog item (`wave8-thorough-suite-speedup` under Set `testeff7`) already exists on disk and reuse it on retry rather than duplicating. Otherwise create a tracked Wave 8 follow-up backlog item via `aw backlog new --apply --set testeff7 --priority medium --work-kind followup --slug wave8-thorough-suite-speedup --summary "<one-line summary>" --body "<metrics, ranked top-10 files, and acceptance criteria>"` and commit its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 57vex-wix23 --scope-reason <backlog-path>="conditional Wave 8 follow-up backlog item per E-03" --scope-reason <meta-path>="metadata log for conditional Wave 8 follow-up backlog item per E-03" -- <backlog-path> <meta-path>`.
  2. Run `python3 -m mypy agent_workflows` (0 issues).
  3. Run `aw check --agent` on the final HEAD (including any newly committed Wave 8 backlog item; 0 errors or warnings introduced by Set `testeff7`).
  4. Run `aw attention --check` on the final HEAD (exit 0).
  5. Run `aw sanitize --agent --verbose` on the final HEAD (exit 0, `outcome: "clean"`, `findings == 0`, and `"leak-scan"` evidence entry `evidence[0].value.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  - Depends on: E-02
  - Expected outcome: Any remaining thorough-tier gap above 120s is captured as a single tracked Wave 8 follow-up backlog item committed with `--scope-reason`, and type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on the final combined HEAD.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 nonexistent node IDs, 0 duplicates, and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived collected test count (with `16,234` in `46fuz-mey44` as historical context), `def test_*` function-name comparison and `git diff --stat` confirmation of zero deleted test functions across Wave 7's 10 target files, `0 unlisted slow tests`, Wave 7 10-file `>= 0.5s` call-duration sum compared against `237.17s` in `46fuz-mey44`, and overall wall time compared against `496.08s` (noting any concurrent test additions), (3) bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host, and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs on the final combined HEAD (after committing any conditional Wave 8 backlog item) for (1) if `make test-all` still exceeds 120s, the Wave 7 10-file `>= 0.5s` call-duration delta (against `237.17s`), the ranked next top-10 slowest remaining files, and the created (or reused on retry) Wave 8 backlog item `id6` committed via `aw commit 57vex-wix23 --scope-reason ...`, (2) `python3 -m mypy agent_workflows` (0 issues), (3) `aw check --agent` (0 errors or warnings introduced by Set `testeff7`), (4) `aw attention --check` (exit 0), and (5) `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` evidence entry `evidence[0].value.fails == 0`).
  - Observed evidence:
  - Result: pending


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
