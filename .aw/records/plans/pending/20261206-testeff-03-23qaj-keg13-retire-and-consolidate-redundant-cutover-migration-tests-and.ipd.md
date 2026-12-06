---
id: 23qaj-keg13
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/23qaj-keg13.jsonl; use `aw show 23qaj-keg13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retire and consolidate redundant cutover migration tests and remove non-contract sleeps

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Reduce thorough-suite bloat and wall time by running coverage-differential and mutation verification on the 30-file (`25,876`-line) `test_cutover_*` / `test_m0001_*` / `test_legacy_finalize.py` migration cluster, retiring zero-exclusive-reach duplicates, consolidating overlapping scenarios, and replacing non-contract `time.sleep()` delays with event or fake-clock synchronization.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coverage-verified retirement and consolidation of cutover/migration tests

- [ ] E-01 Run `tools/replay_coverage_diff.py` (or per-file exclusive-line coverage analysis) across the 15 `tests/test_cutover_*.py`, 14 `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py` files to classify each file/test into (a) zero exclusive production-line reach (safe retirement candidate), (b) overlapping setup/scenarios (consolidation candidate), or (c) unique migration/cutover invariant (keep or fold into a consolidated scenario).
  - Depends on: none
  - Expected outcome: A deterministic classification table recorded in execution notes listing exclusive lines reached per candidate file.
  - Execution state: pending

- [ ] E-02 Retire zero-exclusive-reach duplicate tests from `tests/test_cutover_*.py`, `tests/test_m0001_*.py`, and `tests/test_legacy_finalize.py` and consolidate overlapping multi-file migration/cutover tests onto shared scenario fixtures using `support.clone_template_git_repo` and `support.run_cli_inproc` (from `49sem-geh94`), preserving every unique production-line invariant.
  - Depends on: E-01
  - Expected outcome: Material reduction in test count, line count, and wall time across the migration/cutover cluster with zero loss of exclusive production-code reach.
  - Execution state: pending

- [ ] E-03 Verify detection preservation after E-02 by running `tools/mutation_probe.py` on at least two representative post-cutover/migration production functions whose tests were retired or consolidated.
  - Depends on: E-02
  - Expected outcome: All mutation probes report `verdict: "killed"` on the surviving/consolidated test selection.
  - Execution state: pending

### Task group 2: Remove non-contract `time.sleep()` waits

- [ ] E-04 Audit `time.sleep()` calls in the top five sleep-heavy test files (`tests/test_suite_slot_lock.py` 12 calls, `tests/test_stall_progress_agy.py` 6 calls, `tests/test_turn_bounds.py` 6 calls, `tests/test_ipd_lifecycle_cli.py` 5 calls, `tests/test_notify_cli.py` 4 calls) and replace non-wall-clock delays with `threading.Event` barriers, polling with short backoff, or injected fake clocks while keeping real-timeout physics tests intact.
  - Depends on: none
  - Expected outcome: All five files pass deterministically with reduced wall-clock time and fewer fixed `time.sleep()` waits.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tools/replay_coverage_diff.py` computes a baseline of production code covered by surviving tests and isolates exclusive vs. shared line reach for retirement candidates.
- `tools/mutation_probe.py` runs worktree-isolated mutation probes against named production targets and reports `killed` vs. `survived`.
- Detection-first principle (`.aw/system/workflows/assess/lenses/testing.md`): one stronger consolidated test that detects the same regressions as five narrower tests is preferred over five separate test setups.
- Depends on `49sem-geh94` (Order 02) so consolidated migration tests can reuse `support.run_cli_inproc` and `support.clone_template_git_repo`.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-04 | High | Medium | QA / Software Engineer | 30 files (`15` `test_cutover_*.py`, `14` `test_m0001_*.py`, `1` `test_legacy_finalize.py`) totaling 25,876 lines test one-time metadata-v2 cutover and migration defects that heavily duplicate post-cutover tests and repeatedly bootstrap git repositories. |
| F-05 | Medium | Low | Performance / QA | 83 `time.sleep()` calls across 37 test files introduce avoidable wall-clock latency; the top 5 files alone (`test_suite_slot_lock.py`, `test_stall_progress_agy.py`, `test_turn_bounds.py`, `test_ipd_lifecycle_cli.py`, `test_notify_cli.py`) contain 33 sleep sites. |

## Proposed changes (ordered, validatable)

1. **Coverage-differential classification (Remediation Risk: Low):** Measure exclusive vs. shared production-code reach across the 30 cutover/migration files before deleting or merging any test.
2. **Evidence-backed retirement and consolidation (Remediation Risk: Medium):** Delete tests with zero exclusive reach (or fold any isolated assertion into a surviving scenario test), and collapse repetitive cutover/migration files into compact multi-step scenario tests backed by `support.clone_template_git_repo` and `support.run_cli_inproc`.
3. **Mutation proof (Remediation Risk: Low):** Run `tools/mutation_probe.py` on representative production targets to confirm the reduced suite still detects injected faults.
4. **Sleep replacement (Remediation Risk: Low):** Replace non-contract fixed `time.sleep()` calls in the top 5 sleep-heavy files with `threading.Event`, short-interval polling helpers, or fake clocks.

## Deferred / out of scope (with reason)

- Deleting `tools/migrations/` production code itself: out of scope for `/assess testing`; external repos may still migrate to metadata-v2, so genuine migration invariants must stay detected in consolidated tests.
- Pruning `tests/slow_allowlist.txt` and whole-Set timing measurement: owned by Order 04 (`80jiy-yox90`).

## Scope check

- Over-scope: none. Strictly scoped to the measured 30-file cutover/migration cluster and top 5 sleep-heavy files.
- Under-scope: none; safe-pruning verification (`replay_coverage_diff.py` + `mutation_probe.py`) is built into the execution steps.

## Required tests / validation

- Before/after test counts and timings for the cutover/migration cluster and the 5 sleep-heavy files (`python3 -m pytest -m "" ...`).
- `tools/mutation_probe.py` outputs showing `verdict: "killed"`.
- Full `python3 -m pytest` (core tier) green.

## Spec / documentation sync

N/A: test retirement, consolidation, and synchronization improvements only; no production behavior changes.

## Open questions

### OQ-01: Must one-time migration `0001` tests keep end-to-end coverage for external repos still upgrading?

- Blocking: no
- Status: resolved
- Owner: `23qaj-keg13`
- Resolution or deferral rationale: Yes. Keep end-to-end migration `0001` regression detection via compact consolidated scenario tests covering every exclusive branch, and retire only tests whose assertions are duplicated by surviving post-cutover or consolidated migration tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste the coverage-differential summary table for the 30 cutover/migration files showing exclusive vs. shared reach counts for each candidate.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste before and after test counts, line counts, and `python3 -m pytest -m ""` timings across the cutover/migration cluster confirming 0 failures and net reduction in test count and wall time.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual `python3 tools/mutation_probe.py ...` outputs for at least two representative production targets confirming `verdict: "killed"`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste before and after `python3 -m pytest -m "" tests/test_suite_slot_lock.py tests/test_stall_progress_agy.py tests/test_turn_bounds.py tests/test_ipd_lifecycle_cli.py tests/test_notify_cli.py` timings and `time.sleep` counts showing 0 failures and reduced wall time.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 23qaj-keg13 --by-human --message ...`) are required before execution. Execute in an isolated git worktree after `49sem-geh94` merges, commit through `aw commit`, and finalize via `aw ipd finalize` after all `V-*` evidence is pasted.
