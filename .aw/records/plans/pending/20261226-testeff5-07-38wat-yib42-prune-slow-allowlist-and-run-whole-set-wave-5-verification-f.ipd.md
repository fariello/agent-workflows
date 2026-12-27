---
id: 38wat-yib42
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/38wat-yib42.jsonl; use `aw show 38wat-yib42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 5 verification for Set testeff5

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff5` Orders 01 through 06 (`74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, and `26pew-vop38`) merge onto combined HEAD. Execute whole-Set verification for backlog item `36vip-buv51` across the thorough tier (`make test-all`), core tier (bare `python3 -m pytest` under 30.00s and `aw suite`), static type-checking (`mypy`), conformance (`aw check --agent`), attention (`aw attention --check`), and leak-sanitizer (`aw sanitize --agent --verbose`) gates. This Implementation Plan Document (IPD) is Order 07 of plan Set `testeff5` (orchestrated by `56mew-few55`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [ ] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 06 (`74sew-dob12`, `25tod-qab19`, `32qur-neq89`, `91haj-qaq98`, `90quv-qem55`, and `26pew-vop38`) merge:
  1. Capture per-test call durations across the thorough suite via `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` (or `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5`) so both sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly without modifying `pyproject.toml`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 nonexistent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every nonexistent, deleted, or consistently sub-2s entry (especially newly sped-up Wave 5 tests across the 10 target files named in `36vip-buv51`), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 38wat-yib42 -- tests/slow_allowlist.txt` (if pruning produces zero diff, skip the commit and acknowledge the unmodified path via `--scope-ack` at finalize).
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 nonexistent node IDs, 0 duplicate entries, 0 malformed tab lines, and zero consistently sub-2s Wave 5 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: pending

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [ ] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after `E-01` commits `tests/slow_allowlist.txt` (or confirms zero diff):
  1. Record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`). If `E-01` modified `tests/slow_allowlist.txt`, run `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` on the post-prune commit; if `E-01` produced zero diff on `tests/slow_allowlist.txt`, you may reuse `E-01`'s already-captured `make test-all` output on the identical HEAD.
  2. Confirm 0 failures and `SLOW TESTS REPORT` printing `0 unlisted slow tests`. Verify zero deleted test functions across Wave 5's 10 target files by checking `git diff ed4872ff9..HEAD -- tests/test_synth_finalize.py tests/test_installer.py tests/test_runfresh_end_to_end.py tests/test_ipdrunner_runagy_shim.py tests/test_oc_runipd.py tests/test_ctrlc_prompt_injection.py tests/test_codex_runipd.py tests/test_synth_e2e.py tests/test_synth_engine_spec.py tests/test_suite_slot_lock.py` (confirming zero removed `def test_` functions), re-deriving the collected test count at execution time (with `16,203` in `36vip-buv51` / `22gij-qiv38` as historical context). Confirm measurable reduction in the Wave 5 10-file `>= 0.5s` call-duration sum against the `36vip-buv51` baseline (`324.16s` at `ed4872ff9`) alongside overall `make test-all` wall time compared against `513.04s` in `36vip-buv51` on 6 pytest-xdist workers (noting any concurrent suite growth in collected tests).
  3. Record CPU count and 1-minute load average and run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` core-tier budget when `cpu_count >= 12` and `load_avg <= cpu_count`, downgrading to a warning when `load_avg > cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host. If residual load (such as immediately after `make test-all`) triggers a load-induced budget exceedance or an oversubscribed-host warning (`load_avg > cpu_count`), wait for load to settle, retry once, and record all readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  4. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted test functions across Wave 5's 10 target files, and measurable reduction in the Wave 5 10-file `>= 0.5s` call-duration sum (and overall wall time accounting for any concurrent test additions); bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: pending

- [ ] E-03 Run repository static-analysis and conformance gates on combined HEAD and track any remaining thorough-tier gap:
  1. Run `python3 -m mypy agent_workflows` (0 issues).
  2. Run `aw check --agent` (0 errors or warnings introduced by Set `testeff5`).
  3. Run `aw attention --check` (exit 0).
  4. Run `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `findings == 0`, and `data.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  5. If `make test-all` still exceeds 120s after Wave 5, do not weaken any test to force 120s. Record the measured wall-time reduction, the Wave 5 10-file `>= 0.5s` call-duration delta (against `324.16s`), and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) in `V-03`. Check whether an open Wave 6 backlog item (`wave6-thorough-suite-speedup` under Set `testeff5`) already exists on disk and reuse it on retry rather than duplicating. Otherwise create a tracked Wave 6 follow-up backlog item via `aw backlog new --apply --set testeff5 --priority medium --work-kind followup --slug wave6-thorough-suite-speedup --summary "<one-line summary>" --body "<metrics, ranked top-10 files, and acceptance criteria>"`. Commit its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 38wat-yib42 --scope-reason <backlog-path>="conditional Wave 6 follow-up backlog item per E-03" --scope-reason <meta-path>="metadata log for conditional Wave 6 follow-up backlog item per E-03" -- <backlog-path> <meta-path>` (passing `--scope-reason` directly to `aw commit` satisfies the commit-time scope gate and persists both justifications into the begin receipt for standalone finalize and runner reconciliation).
  - Depends on: E-02
  - Expected outcome: Type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on combined HEAD, and any remaining thorough-tier gap above 120s is captured as a single tracked Wave 6 follow-up backlog item committed with `--scope-reason`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Executed Set `testeff4` Order 06 (`22gij-qiv38`) and backlog item `36vip-buv51` recorded the pre-Wave-5 combined-HEAD baseline at `ed4872ff9`: 16,203 collected tests, 449 non-comment entries in `tests/slow_allowlist.txt` (451 lines on disk) with `0 unlisted slow tests`, `324.16s` combined `>= 0.5s` call duration across the 10 Wave 5 target files (`49.19 + 48.50 + 46.05 + 29.06 + 28.85 + 28.00 + 26.59 + 23.14 + 23.05 + 21.73`), and `make test-all` running in `513.04s` on 6 pytest-xdist workers on a 12-CPU host (1-minute load average `4.57`).
- `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement.
- `conftest.py::pytest_sessionfinish` enforces the 30.00s core-tier wall-time budget on bare `python3 -m pytest` when `AW_CORE_BUDGET_ENFORCE != "0"`, `AW_TEST_TIER != "thorough"`, `cpu_count >= 12`, and `load_avg <= cpu_count`, downgrading to a warning (exit 0) when the host is oversubscribed (`load_avg > cpu_count`).
- `agent_workflows/leak_sanitizer.py::main` (`aw sanitize --agent --verbose`) returns exit 0, `outcome: "clean"`, and `data.fails == 0` when `fails == 0`.
- Executed Sets `testeff`, `testeff2`, `testeff3` (`17fej-puq13`), and `testeff4` (`22gij-qiv38`) established the non-weakening measurement rule: never weaken defect-detection tests solely to force the 120s thorough-tier ceiling; record real measured wall-time reduction and file a tracked follow-up backlog item via `aw backlog new --apply` if `make test-all` still exceeds 120s.
- Whole-Set verification for orchestrator `56mew-few55` is explicitly owned by this child plan (`38wat-yib42`, depending on `executed:74sew-dob12`, `executed:25tod-qab19`, `executed:32qur-neq89`, `executed:91haj-qaq98`, `executed:90quv-qem55`, and `executed:26pew-vop38`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / QA | After Orders 01 through 06 optimize the 10 slowest remaining thorough-tier test files and shared production hot paths, `tests/slow_allowlist.txt` will contain newly sub-2s entries that must be pruned before confirming `0 unlisted slow tests`. |
| F-02 | Medium | Low | QA | Combined HEAD after six parallel optimization plans requires one authoritative whole-Set measurement of `make test-all`, bare `python3 -m pytest` (`< 30.00s`), `aw suite`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Capture durations, prune, and commit tests/slow_allowlist.txt on combined HEAD"] --> E2["E-02: Measure make test-all, bare pytest < 30s, and aw suite"]
    E2 --> E3["E-03: Run mypy, aw check, aw attention, and aw sanitize"]
    E3 --> D{"make test-all > 120s?"}
    D -->|Yes| BL["File or reuse tracked Wave 6 backlog item via aw backlog new --apply (--scope-reason)"]
    D -->|No| OK["Record <= 120s whole-Set metrics in V-03"]
```

1. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Capture per-test call durations (`--durations=0 --durations-min=0.5`), cross-check every entry against `--collect-only`, remove nonexistent and consistently sub-2s Wave 5 entries, document any genuinely `> 2.0s` unlisted thorough test, and commit (or acknowledge with `--scope-ack` if unchanged).
2. **Whole-Set test-suite measurement (Remediation Risk: Low):** Record host CPU/load, run post-prune `make test-all` (confirming `0 unlisted slow tests` and capturing per-file `>= 0.5s` sums against the `324.16s` 10-file baseline), run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (`< 30.00s` on an unloaded host), and run `aw suite` on combined HEAD.
3. **Whole-Set conformance and Wave 6 tracking (Remediation Risk: Low):** Run `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`, and file (or reuse on retry) a tracked Wave 6 follow-up backlog item via `aw backlog new --apply --summary ... --body ...` if `make test-all` still exceeds 120s.

## Deferred / out of scope (with reason)

- Wave 6 speedup for any remaining slow test files outside the `36vip-buv51` top-10 list: evaluated conditionally in `E-03` after measuring combined HEAD and filed via `aw backlog new --apply` only if `make test-all` remains above 120s.
  - Carrier-Declined: conditional on E-03 combined thorough-tier measurement; E-03 creates a tracked Wave 6 backlog item via aw backlog new --apply if make test-all exceeds 120s, otherwise no Wave 6 speedup is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only 1 file (`tests/slow_allowlist.txt`).
- Under-scope: none. Owns allowlist hygiene, all whole-Set acceptance criteria from `36vip-buv51`, and conditional Wave 6 follow-up filing via `--scope-reason`.

## Required tests / validation

- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 nonexistent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (0 failures, `0 unlisted slow tests`, zero deleted tests across Wave 5, measured reduction in the Wave 5 10-file `>= 0.5s` call-duration sum against `324.16s` and overall wall time against `513.04s`).
- Combined bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (exit 0, `< 30.00s` core-tier budget on an unloaded `>= 12`-CPU host) and `aw suite` (exit 0, 0 failures).
- `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `data.fails == 0`).

## Spec / documentation sync

N/A: prunes `tests/slow_allowlist.txt` and records whole-Set verification metrics; no command-line interface (CLI) flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `36vip-buv51` and executed Set `testeff4` (`22gij-qiv38`) establish the exact verification commands, 120s measurement rule, and follow-up filing rule.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 nonexistent node IDs, 0 duplicates, and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived collected test count (with `16,203` in `36vip-buv51` as historical context), `git diff ed4872ff9..HEAD` confirmation of zero deleted `def test_` functions across Wave 5's 10 target files, `0 unlisted slow tests`, Wave 5 10-file `>= 0.5s` call-duration sum compared against `324.16s` in `36vip-buv51`, and overall wall time compared against `513.04s` (noting any concurrent test additions), (3) bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host, and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs on combined HEAD for (1) `python3 -m mypy agent_workflows` (0 issues), (2) `aw check --agent` (0 errors or warnings introduced by Set `testeff5`), (3) `aw attention --check` (exit 0), (4) `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `data.fails == 0`), and (5) if `make test-all` still exceeds 120s, the Wave 5 10-file `>= 0.5s` call-duration delta (against `324.16s`), the ranked next top-10 slowest remaining files, and the created (or reused on retry) Wave 6 backlog item `id6` committed via `aw commit 38wat-yib42 --scope-reason ...`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 38wat-yib42 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence (including a conditional Wave 6 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-03`), make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 38wat-yib42 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 38wat-yib42 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
