---
id: 80jiy-yox90
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/80jiy-yox90.jsonl; use `aw show 80jiy-yox90`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Close unreferenced module detection gaps, prune slow_allowlist, and verify Set targets

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Close the three module-level detection gaps surfaced during `/assess testing` (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`), prune resolved entries from `tests/slow_allowlist.txt` (currently 645 entries), and perform the whole-Set runtime and correctness verification for Set `testeff`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Close unreferenced module detection gaps

- [ ] E-01 Inspect `agent_workflows/_cli_vocab.py` and `agent_workflows/_lazy.py`, verify what failure modes are not yet detected through callers, and add compact, fast behavioral tests in `tests/test_cli_vocab_and_lazy.py` covering their public contracts and error paths (import failure, attribute miss, vocabulary invariants).
  - Depends on: none
  - Expected outcome: `tests/test_cli_vocab_and_lazy.py` detects regressions in both modules in under 0.5s.
  - Execution state: pending

- [ ] E-02 Inspect `agent_workflows/run_analytics_attempts.py`, verify uncovered failure/edge branches, and add compact, fast behavioral tests in `tests/test_run_analytics_attempts.py` covering malformed attempt inputs, missing fields, and aggregation edge cases.
  - Depends on: none
  - Expected outcome: `tests/test_run_analytics_attempts.py` detects regressions in `run_analytics_attempts.py` in under 0.5s.
  - Execution state: pending

### Task group 2: Prune `tests/slow_allowlist.txt` and measure whole-Set targets

- [ ] E-03 After Orders 01-03 (`37vah-sat71`, `49sem-geh94`, `23qaj-keg13`) have merged, run `make test-all` with duration reporting, remove every stale or now-fast (`< 2s`) entry from `tests/slow_allowlist.txt` (down from 645 entries), and update any stale budget comment in `pyproject.toml` if needed.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/slow_allowlist.txt` contains zero deleted or consistently sub-2s tests, and the slow-test warning count on `make test-all` is clean.
  - Execution state: pending

- [ ] E-04 Run the whole-Set verification measurements on combined HEAD: `python3 -m pytest` (routine core tier, target `< 20s`), `make test-all` (thorough tier, target `< 120s`), `python3 -m mypy agent_workflows`, and `aw check`; if thorough wall time remains above 120s after Orders 01-03, file a focused follow-up backlog item via `aw backlog new` naming the top remaining slow files.
  - Depends on: E-03
  - Expected outcome: All suites and typechecks pass with 0 failures, before/after timings are recorded in `V-04`, and any remaining thorough-tier gap above 120s is captured as a tracked backlog item.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Only 3 of 207 modules under `agent_workflows/` (`_cli_vocab.py`, `_lazy.py`, `run_analytics_attempts.py`) have zero direct name references across `tests/test_*.py`.
- `tests/slow_allowlist.txt` currently lists 645 entries, masking slow regressions and retaining deleted test node IDs.
- Whole-Set verification for orchestrator `67zox-yed93` is explicitly owned by this child plan (`80jiy-yox90`).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-06a | Medium | Low | Testing / QA | Three modules (`agent_workflows/_cli_vocab.py`, `agent_workflows/_lazy.py`, `agent_workflows/run_analytics_attempts.py`) have zero direct references in `tests/`, risking silent regressions in error and edge paths. |
| F-06b | Medium | Low | Performance / QA | `tests/slow_allowlist.txt` has grown to 645 entries and accumulates stale or now-fast node IDs, weakening slow-test regression visibility. |

## Proposed changes (ordered, validatable)

1. **`tests/test_cli_vocab_and_lazy.py` (Remediation Risk: Low):** Add fast behavioral tests for `_cli_vocab.py` and `_lazy.py` failure and edge paths (marking `@pytest.mark.core`).
2. **`tests/test_run_analytics_attempts.py` (Remediation Risk: Low):** Add fast behavioral tests for `run_analytics_attempts.py` edge and error handling (marking `@pytest.mark.core`).
3. **`tests/slow_allowlist.txt` & `pyproject.toml` (Remediation Risk: Low):** Prune entries for deleted tests and tests now running under 2s after Orders 01-03, keeping the allowlist tight and accurate.
4. **Whole-Set verification (Remediation Risk: Low):** Capture and record real timings and pass counts for `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, and `aw check`.

## Deferred / out of scope (with reason)

- Follow-up migration of remaining `run_cli()` and bespoke `_init_git` files outside Orders 02-03: tracked via a new backlog item in E-04 only if `make test-all` remains above 120s.

## Scope check

- Over-scope: none. 4 Scope-Paths, focused on coverage gaps, allowlist cleanup, and whole-Set verification.
- Under-scope: none. Covers every whole-Set criterion delegated by orchestrator `67zox-yed93`.

## Required tests / validation

- `python3 -m pytest tests/test_cli_vocab_and_lazy.py tests/test_run_analytics_attempts.py`
- `python3 -m pytest` (bare core tier; verify `< 20s` target and 0 failures)
- `make test-all` (thorough tier; verify `< 120s` target or file follow-up backlog item, and 0 failures)
- `python3 -m mypy agent_workflows` and `aw check`

## Spec / documentation sync

N/A: adds behavioral tests and cleans up `tests/slow_allowlist.txt`; no user-facing CLI or doc changes.

## Open questions

### OQ-01: What if `make test-all` finishes between 120s and 180s after Orders 01-03?

- Blocking: no
- Status: resolved
- Owner: `80jiy-yox90`
- Resolution or deferral rationale: Do not fail validation or weaken any detection test solely to hit 120s. Record the real timing improvement against the 438.78s baseline and file a tracked backlog item (`aw backlog new`) targeting the remaining top-10 slow files for a Wave 2 migration onto `support.run_cli_inproc` and `support.clone_template_git_repo`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `python3 -m pytest tests/test_cli_vocab_and_lazy.py` output showing all tests pass in `< 1.0s`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `python3 -m pytest tests/test_run_analytics_attempts.py` output showing all tests pass in `< 1.0s`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste before/after entry counts for `tests/slow_allowlist.txt` (`645` -> pruned count) and confirm zero stale/non-existent test node IDs remain.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual runner output for `python3 -m pytest` (pass count + wall time vs. 119.36s baseline), `make test-all` (pass count + wall time vs. 438.78s baseline), `python3 -m mypy agent_workflows` (0 issues), and `aw check` (clean), plus any follow-up backlog item ID if thorough wall time exceeded 120s.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 80jiy-yox90 --by-human --message ...`) are required before execution. Execute in an isolated git worktree after `37vah-sat71`, `49sem-geh94`, and `23qaj-keg13` merge, commit through `aw commit`, and finalize via `aw ipd finalize` after all `V-*` evidence is pasted.
