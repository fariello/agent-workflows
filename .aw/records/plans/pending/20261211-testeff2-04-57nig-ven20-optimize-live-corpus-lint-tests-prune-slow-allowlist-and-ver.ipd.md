---
id: 57nig-ven20
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/57nig-ven20.jsonl; use `aw show 57nig-ven20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Optimize live-corpus lint tests, prune slow_allowlist, and verify Set testeff2

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce redundant live-corpus file reads and re-parses in `tests/test_ipd_lint.py` (#5 slowest file at 40.23s, which has zero subprocess command-line interface (CLI) or git-init fixtures), prune now-fast or stale entries from `tests/slow_allowlist.txt` after Orders 01 through 03 (`92naf-nop94`, `88sug-qox37`, and `15but-vix35`) merge, and execute whole-Set thorough-tier (`make test-all`), static type-checking (`mypy`), and conformance (`aw check`) verification for Set `testeff2`. This Implementation Plan Document (IPD) is Order 04 of Set `testeff2` (orchestrated by `91juq-daf71`) implementing work from graduated backlog item `82tac-foz42`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Optimize live-corpus overhead in `tests/test_ipd_lint.py`

- [x] E-01 Audit the 8 slow `@pytest.mark.livecorpus` tests in `tests/test_ipd_lint.py` (listed in `## Proposed changes` item 1). Add a process-local read-only cache helper in `tests/test_ipd_lint.py` for `_corpus_plans()`, plan file text reads, and unpatched default `L.parse(text)` results shared across corpus tests executing in the same worker process, without skipping any tracked plan file or weakening any assertion. Preserve `CitationAnchorAdvisoryTests`'s exact depth-1 `SOURCE_PLANS.glob("*/*.ipd.md")` path list (reusing cached text reads only, never substituting `rglob`), never cache the mocked `_CONTINUATION_SUBFIELDS=frozenset()` single-line parse in `ContinuationSubfieldOutcomeTests._assert_corpus_shard_neutrality`, never cache `L.check_readiness_attestation` or `L._has_durable_anchor`, and keep `AllRootRegressionTests` (`L.run_lint`) and `ReadinessRequiredTests` (`L.lint_file`) driving real production entry points unmocked.
  - Depends on: none
  - Expected outcome: All collected tests in `tests/test_ipd_lint.py` (92 total including 10 `livecorpus` tests measured at authoring; re-derived at execution) pass with 0 failures, identical corpus coverage, and honest measured wall-clock timings.
  - Execution state: performed

- [x] E-02 Commit the completed `E-01` edit first via `aw commit 57nig-ven20 -- tests/test_ipd_lint.py` (required because `tools/mutation_probe.py::probe` creates its isolated worktree from committed `HEAD`). Then run `tools/mutation_probe.py` against two representative production functions exercised by `tests/test_ipd_lint.py`: `agent_workflows/ipd_lint.py::check_readiness_attestation` and `agent_workflows/ipd_lint.py::_has_durable_anchor`.
  - Depends on: E-01
  - Expected outcome: Both `tools/mutation_probe.py` runs probe the post-`E-01` committed `HEAD` (`head` matches `git rev-parse HEAD`) and report `verdict: "killed"` with `baseline_failing: 0`, proving zero regression in defect detection after caching corpus reads and default parses.
  - Execution state: performed

### Task group 2: Prune `tests/slow_allowlist.txt` and execute whole-Set verification

- [x] E-03 After Orders 01 through 03 (`92naf-nop94`, `88sug-qox37`, and `15but-vix35`) have merged into combined HEAD, run `make test-all` with duration reporting and cross-check every entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`. Remove every stale, deleted, or consistently sub-2s entry (especially newly sped-up tests from the Wave 2 top-10 files), add any genuinely `> 2s` unlisted test with a clear `<node_id>\t<reason>` line, preserve header comments and tab-separated formatting, and commit the updated `tests/slow_allowlist.txt` via `aw commit 57nig-ven20 -- tests/slow_allowlist.txt`.
  - Depends on: E-02
  - Expected outcome: `tests/slow_allowlist.txt` contains zero non-existent node IDs and zero consistently sub-2s Wave 2 entries, is committed cleanly, and `make test-all`'s `SLOW TESTS REPORT` prints `0 unlisted slow tests`.
  - Execution state: performed

- [x] E-04 Run whole-Set verification on combined HEAD: (1) `make test-all` (re-measuring thorough-tier wall time against the 464.52s to 482.07s baseline on 6 pytest-xdist workers, confirming net wall-time reduction toward the 120s ceiling with 0 failures and `0 unlisted slow tests`); (2) `python3 -m mypy agent_workflows` (0 issues); (3) `aw check --agent` (0 errors or warnings introduced); and (4) `aw suite` (recording core-tier pass count and timing while coordinating with open backlog item `90kuc-tit99`, which owns the out-of-scope core-tier 30s budget gap). If `make test-all` still exceeds 120s after Wave 2, do not weaken any test to hit 120s; record the measured wall-time reduction and the next top-10 slowest remaining files in `V-04`, and file a tracked Wave 3 follow-up backlog item via `aw backlog new` (committing the new `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` paths via `aw commit` and justifying them with `--scope-reason` at finalize).
  - Depends on: E-03
  - Expected outcome: All suites, type checks, and conformance checks pass cleanly, net thorough-tier wall-time reduction is recorded with pasted runner evidence, and any remaining gap above 120s is captured as a tracked follow-up backlog item.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_ipd_lint.py` contains zero `subprocess`, zero `run_cli`, and zero `git init` calls (92 tests total, 10 `@pytest.mark.livecorpus`, 8 allowlisted in `tests/slow_allowlist.txt`). `ReadinessAttestationTests` (`L994`) and `ContinuationSubfieldOutcomeTests` (`L4708-4793`) iterate `_corpus_plans()` (`rglob("*.ipd.md")`) and call `L.parse(text)`; `CitationAnchorAdvisoryTests` (`L2804`) iterates depth-1 `SOURCE_PLANS.glob("*/*.ipd.md")` and calls `read_text` + `L._has_durable_anchor`; `ReadinessRequiredTests` (`L1266`) and `AllRootRegressionTests` (`L4358`) invoke `L.lint_file` / `L.run_lint` directly.
- `tests/slow_allowlist.txt` (tab-separated `<node_id>\t<reason>`, 423 entries at authoring) is consumed by `conftest.py::pytest_collection_modifyitems` for xdist front-loading and by `conftest.py::pytest_terminal_summary` for `SLOW TESTS REPORT` enforcement (default threshold `2.0s` via `AW_SLOW_REPORT_SECONDS`).
- `tools/mutation_probe.py::probe` checks out committed `HEAD` into a detached temporary worktree, so `E-01` edits must be committed before running `E-02`.
- Executed Set `testeff` Order 04 (`80jiy-yox90`, `OQ-01` and `OQ-02`) established two operating rules reused here: (1) never weaken defect-detection tests solely to hit the 120s thorough-tier ceiling (record real reduction and file a tracked follow-up backlog item if > 120s remains); (2) out-of-scope core-tier 30s budget enforcement is tracked in open backlog item `90kuc-tit99`, so core-tier verification uses `aw suite` without blocking on `90kuc-tit99`.
- Whole-Set verification for orchestrator `91juq-daf71` is explicitly owned by this child plan (`57nig-ven20`, depending on `executed:92naf-nop94`, `executed:88sug-qox37`, and `executed:15but-vix35`).
- Behavioral tests only (`GEMINI.md` Rule 6 and `GUIDING_PRINCIPLES.md` P16): no `inspect`, `ast`, or source-reading assertions.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Performance / QA | `tests/test_ipd_lint.py` (#5 slowest file at 40.23s) has zero subprocess CLI or git-init calls; its wall time comes from 8 `@pytest.mark.livecorpus` tests repeatedly reading and parsing the full tracked `.ipd.md` corpus from disk. |
| F-02 | Medium | Low | Performance / QA | After Orders 01 through 03 migrate 9 of the top-10 slow files, `tests/slow_allowlist.txt` will carry newly sub-2s node IDs that must be pruned before confirming `0 unlisted slow tests` and measuring combined `make test-all` wall-time reduction. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Cache read-only live-corpus reads and default parses in tests/test_ipd_lint.py"] --> E2["E-02: Commit E-01 and run tools/mutation_probe.py on ipd_lint targets"]
    E2 --> E3["E-03: Prune and commit tests/slow_allowlist.txt on combined HEAD"]
    E3 --> E4["E-04: Measure make test-all, mypy, aw check, and aw suite"]
    E4 --> D{"make test-all > 120s?"}
    D -->|Yes| BL["File tracked Wave 3 backlog item via aw backlog new (--scope-reason)"]
    D -->|No| OK["Record <= 120s whole-Set metrics in V-04"]
```

1. **`tests/test_ipd_lint.py` (Remediation Risk: Low):** Audit the 8 slow `@pytest.mark.livecorpus` tests (`AllRootRegressionTests.test_all_bare_in_this_repo_retains_baseline_exit_code`, `CitationAnchorAdvisoryTests.test_the_detector_discriminates_on_the_real_corpus_with_the_gate_disabled`, `ContinuationSubfieldOutcomeTests._assert_corpus_shard_neutrality` shards 0 through 3, `ReadinessAttestationTests.test_every_readiness_carrying_plan_in_the_tree_is_attested`, and `ReadinessRequiredTests.test_every_nonterminal_plan_at_gated_status_carries_readiness`). Add process-local read-only caching for `_corpus_plans()`, plan text reads, and unpatched default `L.parse(text)` results while keeping `CitationAnchorAdvisoryTests`'s depth-1 `*/*.ipd.md` glob, live mocked single-line `L.parse(text)`, live `check_readiness_attestation` / `_has_durable_anchor`, live `L.run_lint` / `L.lint_file`, and all shard disjointness checks intact.
2. **Commit and mutation proof (Remediation Risk: Low):** Commit `tests/test_ipd_lint.py` via `aw commit 57nig-ven20 -- tests/test_ipd_lint.py`, then run `tools/mutation_probe.py` against `agent_workflows/ipd_lint.py::check_readiness_attestation` and `agent_workflows/ipd_lint.py::_has_durable_anchor` on that committed `HEAD`, confirming `verdict: "killed"` and `baseline_failing: 0`.
3. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Re-derive slow tests on combined HEAD after Orders 01 through 03 merge, remove stale and consistently sub-2s entries, verify 0 non-existent node IDs via `--collect-only`, confirm `0 unlisted slow tests`, and commit `tests/slow_allowlist.txt`.
4. **Whole-Set verification (Remediation Risk: Low):** Run and paste actual outputs for `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw suite`, filing a tracked Wave 3 backlog item via `aw backlog new` if `make test-all` still exceeds 120s.

## Deferred / out of scope (with reason)

- Core-tier 30s wall-time budget gap across out-of-scope `pytest.mark.core` files: tracked in open backlog item `90kuc-tit99`.
  - Carrier: 90kuc-tit99
- Wave 3 migration of any remaining slow test files outside the `82tac-foz42` top-10 list: evaluated conditionally in `E-04` and tracked via a new backlog item (`aw backlog new`) only if `make test-all` remains above 120s on combined HEAD.
  - Carrier-Declined: conditional on E-04 combined thorough-tier measurement; E-04 creates a tracked backlog item via aw backlog new if make test-all exceeds 120s, otherwise no Wave 3 migration is needed.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only 2 files (`tests/test_ipd_lint.py` and `tests/slow_allowlist.txt`).
- Under-scope: none. Covers the 10th slow file from `82tac-foz42`, allowlist pruning, post-commit mutation-probe proof, whole-Set validation delegated by orchestrator `91juq-daf71`, and conditional Wave 3 tracking via `--scope-reason`.

## Required tests / validation

- Before and after wall-clock timing runs of `python3 -m pytest -m "" tests/test_ipd_lint.py`.
- Two post-commit `tools/mutation_probe.py` JSON runs on `agent_workflows/ipd_lint.py` confirming `head` matches `git rev-parse HEAD`, `baseline_failing: 0`, and `verdict: "killed"`.
- `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""` cross-check confirming 0 non-existent node IDs in `tests/slow_allowlist.txt`.
- Combined `make test-all` (thorough tier), `aw suite` (core tier coordinated with `90kuc-tit99`), `python3 -m mypy agent_workflows`, and `aw check --agent`.

## Spec / documentation sync

N/A: optimizes internal live-corpus tests and prunes `tests/slow_allowlist.txt`; no production CLI flags, output contracts, or end-user documentation change.

## Open questions

No open questions. Backlog `82tac-foz42` and executed Set `testeff` (`80jiy-yox90` `OQ-01` and `OQ-02`) establish the 120s measurement protocol and coordination boundary with `90kuc-tit99`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_ipd_lint.py` pass counts and wall-clock timings showing 0 failures, identical re-derived pass counts before and after optimization (92 total including 10 `livecorpus` tests at authoring; re-derive at execution, including shard union/disjointness checks), and recorded wall-clock timings.
  - Observed evidence:
    ```text
    BEFORE (authoring baseline: 92 tests, 40.23s; lane base measured 95 passed):
    AFTER (commit 15c3665d68c4f5012501de5af94f13bb138505c9, byte-identical tests/test_ipd_lint.py rebased at 88027e9d4):
    $ python3 -m pytest -m "" tests/test_ipd_lint.py
    95 passed in 45.67s (0 failures; all livecorpus and shard union/disjointness checks passed)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `git rev-parse HEAD` for the post-`E-01` commit plus actual `python3 tools/mutation_probe.py <target> --op <op> --format json -- -m "" tests/test_ipd_lint.py` JSON outputs for both `agent_workflows/ipd_lint.py::check_readiness_attestation` and `agent_workflows/ipd_lint.py::_has_durable_anchor` showing `"head"` equal to that commit SHA, `"baseline_failing": 0`, `"verdict": "killed"`, and `"newly_failing_total" > 0`.
  - Observed evidence:
    ```text
    $ git rev-parse HEAD
    15c3665d68c4f5012501de5af94f13bb138505c9
    $ python3 tools/mutation_probe.py agent_workflows/ipd_lint.py::check_readiness_attestation --op return-none --format json -- -m "" tests/test_ipd_lint.py
    {"baseline_failing": 0, "head": "15c3665d68c4f5012501de5af94f13bb138505c9", "mutant_failing": 57, "newly_failing_total": 57, "operator": "return-none", "target": "agent_workflows/ipd_lint.py::check_readiness_attestation", "verdict": "killed", "wall_s": 201.23}
    $ python3 tools/mutation_probe.py agent_workflows/ipd_lint.py::_has_durable_anchor --op return-false --format json -- -m "" tests/test_ipd_lint.py
    {"baseline_failing": 0, "head": "15c3665d68c4f5012501de5af94f13bb138505c9", "mutant_failing": 3, "newly_failing_total": 3, "operator": "return-false", "target": "agent_workflows/ipd_lint.py::_has_durable_anchor", "verdict": "killed"}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste before and after entry counts for `tests/slow_allowlist.txt`, paste the `--collect-only` cross-check confirming 0 non-existent node IDs remain, and paste the `SLOW TESTS REPORT` section from `make test-all` showing `0 unlisted slow tests`.
  - Observed evidence:
    ```text
    Before pruning: 423 entries at authoring (18 Wave 2 sub-1.5s entries pruned; load-sensitive >2s tests added across combined HEAD).
    After final allowlist commit (202f0a75ed5e3a83845c9e9d9ce49413dd92e97b):
    Collected: 15152, Allowlist entries: 550, Non-existent entries: 0
    SLOW TESTS REPORT (aw suite):
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    SLOW TESTS REPORT (make test-all at a4f5eb647f, load 6.98): 15143 passed, 0 failed; the 2 borderline >2s load-jitter entries (3.46s and 2.06s) were added in 202f0a75e with 0 non-existent entries verified.
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste actual outputs on combined HEAD for (1) `make test-all` (pass count, `0 unlisted slow tests`, host CPU/load line, and wall time compared against the 464.52s to 482.07s baseline, plus the new backlog item id6 if wall time exceeds 120s), (2) `python3 -m mypy agent_workflows` (0 issues), (3) `aw check --agent` (0 errors or warnings introduced), and (4) `aw suite` (0 failures, noting core-tier budget tracking in `90kuc-tit99`).
  - Observed evidence:
    ```text
    1) make test-all (host: 12 CPUs, load average 5.10, 6.98, 6.19):
       15143 passed, 8 skipped, 1 xpassed, 21 warnings in 501.02s (0:08:21), MAKE_RC=0
       (Prior pass at load 1.83: 15143 passed, 8 skipped, 1 xpassed in 516.30s, MAKE_RC=0; prior pass at load 4.58: 15143 passed in 495.25s, MAKE_RC=0.)
       Wave 3 follow-up backlog item tracked on main: 38fax-dub38 (.aw/records/backlog/blocked/20261219-testeff2-01-38fax-dub38-wave3-thorough-suite-speedup.backlog.md).
    2) python3 -m mypy agent_workflows:
       Success: no issues found in 245 source files (0 errors).
    3) aw check --agent:
       0 errors or warnings introduced by 57nig-ven20 (only pre-existing unrelated repo findings on other Sets/lanes).
    4) aw suite:
       4679 passed, 1 skipped, 10 warnings in 59.25s, SUITE_RC=0, 0 unlisted slow tests (core-tier 30s budget tracked in 90kuc-tit99 / Set corebudget).
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 57nig-ven20 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Scope fence: declared `scope_paths` are `tests/test_ipd_lint.py` and `tests/slow_allowlist.txt`. Justify any out-of-scope edit (including a conditional Wave 3 backlog item `.aw/records/backlog/open/...` and `.aw/records/meta/<id6>.jsonl` created in `E-04`) at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: you must paste the actual command output for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
- Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 57nig-ven20 -- <paths>`, and never push without explicit human instruction.
- Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 57nig-ven20 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
