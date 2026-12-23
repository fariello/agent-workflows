---
id: 17fej-puq13
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/17fej-puq13.jsonl; use `aw show 17fej-puq13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prune slow_allowlist and run whole-Set Wave 3 verification for Set testeff3

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reconcile and prune `tests/slow_allowlist.txt` after Set `testeff3` Orders 01 through 05 (`45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, and `78vih-vim66`) merge onto combined HEAD, and run whole-Set thorough-tier (`make test-all`), core-tier (bare `python3 -m pytest` and `aw suite`, verifying non-regression against completed backlog item `90kuc-tit99` / Set `corebudget`), static type-checking (`mypy`), conformance (`aw check`), attention (`aw attention --check`), and leak-sanitizer (`aw sanitize`) verification for backlog item `38fax-dub38`. This Implementation Plan Document (IPD) is Order 06 of plan Set `testeff3` (orchestrated by `77meg-kiq16`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Prune `tests/slow_allowlist.txt` on combined HEAD

- [ ] E-01 Reconcile and prune `tests/slow_allowlist.txt` on combined HEAD after Orders 01 through 05 (`45yiv-pej81`, `48nes-neh55`, `30tep-pev34`, `88kaq-zur69`, and `78vih-vim66`) merge:
  1. Capture per-test call durations across the thorough suite via `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` (or `--junitxml=<tmp-path>`) so both sub-2s allowlist entries and any genuinely `> 2.0s` unlisted tests are measured directly (plain `make test-all` prints only `SLOW TESTS REPORT`, not full per-test durations).
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 non-existent node IDs and valid `<node_id>\t<reason>` tab formatting.
  3. Remove every non-existent, deleted, or consistently sub-2s entry (especially newly sped-up Wave 3 tests across the 20 target files and install/uninstall suites), add any genuinely `> 2.0s` unlisted thorough test in `<node_id>\t<reason>` format, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 17fej-puq13 -- tests/slow_allowlist.txt`.
  - Depends on: none
  - Expected outcome: `tests/slow_allowlist.txt` contains 0 non-existent node IDs, 0 malformed tab lines, and zero consistently sub-2s Wave 3 entries, committed cleanly so the post-prune `make test-all` run in `E-02` reports `0 unlisted slow tests`.
  - Execution state: pending

### Task group 2: Execute whole-Set runtime and repository conformance verification

- [ ] E-02 Run whole-Set thorough-tier and core-tier verification on combined HEAD after committing `tests/slow_allowlist.txt`:
  1. Record host central processing unit (CPU) count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), then run `make test-all` (adding `--durations=0 --durations-min=0.5` via `PYTEST_ADDOPTS` or running `python3 -m pytest tests/ -m "" --durations=0 --durations-min=0.5` if needed to capture per-file `>= 0.5s` sums in the same pass). Confirm 0 failures, `SLOW TESTS REPORT` printing `0 unlisted slow tests`, zero deleted tests (re-deriving the collected test count at execution time and confirming it is greater than or equal to the pre-Wave-3 baseline, 15,194 in executed `47fes-tid84` as historical context), and measurable wall-time reduction against the `38fax-dub38` baseline (485.54s to 494.31s; 506.15s in executed `47fes-tid84` on 6 pytest-xdist workers) toward the 120s thorough-tier ceiling.
  2. Coordinate with completed backlog item `90kuc-tit99` (executed Set `corebudget` `71dum-mag86`) by recording CPU count and 1-minute load average and running bare `python3 -m pytest` without `AW_CORE_BUDGET_ENFORCE=0` (so `conftest.py::pytest_sessionfinish` enforces the `< 30.00s` budget when `cpu_count >= 12` and `load_avg <= cpu_count`). Confirm exit 0, 0 failures, and `< 30.00s` on an unloaded `>= 12`-CPU host; if transient host oversubscription (`load_avg > cpu_count`) triggers `conftest.py`'s oversubscribed-host warning or load-induced exceedance, retry once when load drops and record both readings honestly without passing `AW_CORE_BUDGET_ENFORCE=0`.
  3. Run `aw suite` and confirm exit 0 with 0 failures.
  - Depends on: E-01
  - Expected outcome: `make test-all` passes with 0 failures, `0 unlisted slow tests`, zero deleted tests, and measurable wall-time reduction; bare `python3 -m pytest` passes under the 30.00s core-tier budget on an unloaded host; and `aw suite` exits 0.
  - Execution state: pending

- [ ] E-03 Run repository static-analysis and conformance gates on combined HEAD and track any remaining thorough-tier gap:
  1. Run `python3 -m mypy agent_workflows` (0 issues).
  2. Run `aw check --agent` (0 errors or warnings introduced by Set `testeff3`).
  3. Run `aw attention --check` (exit 0).
  4. Run `aw sanitize --agent` (exit 0, `outcome: "clean"`, and `data.fails == 0`; record any pre-existing advisory `warns` honestly if present).
  5. If `make test-all` still exceeds 120s after Wave 3, do not weaken any test to force 120s: record the measured wall-time reduction and the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations from the post-prune `E-02` run) in `V-03`, and file a tracked Wave 4 follow-up backlog item via `aw backlog new --apply --set testeff3 --priority medium --work-kind followup --slug wave4-thorough-suite-speedup --summary "<summary>"` (committing its `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit 17fej-puq13 -- <paths>`; justify those paths with `--scope-reason` at standalone finalize, or let the runner reconcile them automatically when `AW_EXECUTION_ROLE=worker`).
  - Depends on: E-02
  - Expected outcome: Type-checking, repository conformance, attention validation, and leak scanning all pass cleanly on combined HEAD, and any remaining thorough-tier gap above 120s is captured as a tracked follow-up backlog item.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs showing (1) before and after entry counts for `tests/slow_allowlist.txt` (re-derived at execution time), (2) the `--collect-only` cross-check confirming 0 non-existent node IDs and 0 malformed tab lines, and (3) the post-prune `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs on combined HEAD showing (1) host CPU count and 1-minute load average (`python3 -c "import os; print(os.cpu_count(), os.getloadavg())"`), (2) `make test-all` pass count, re-derived total collected count confirming zero deleted tests relative to the pre-Wave-3 baseline (15,194 in executed `47fes-tid84` as historical context), `0 unlisted slow tests`, and wall time compared against the `38fax-dub38` baseline (485.54s to 494.31s / 506.15s), (3) bare `python3 -m pytest` (without `AW_CORE_BUDGET_ENFORCE=0`, with CPU/load recorded) exiting 0 under 30.00s on an unloaded `>= 12`-CPU host (preserving `90kuc-tit99`), and (4) `aw suite` exiting 0 with 0 failures.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual outputs on combined HEAD for (1) `python3 -m mypy agent_workflows` (0 issues), (2) `aw check --agent` (0 errors or warnings introduced by Set `testeff3`), (3) `aw attention --check` (exit 0), (4) `aw sanitize --agent` (exit 0, `outcome: "clean"`, `data.fails == 0`), and (5) if `make test-all` still exceeds 120s, the ranked next top-10 slowest remaining files (sum of `>= 0.5s` call durations) and the newly created Wave 4 backlog item `id6` (with `--scope-reason` justification at standalone finalize or runner reconciliation).
  - Observed evidence:
  - Result: pending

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
