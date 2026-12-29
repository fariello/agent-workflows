---
id: 78han-nah62
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/78han-nah62.jsonl; use `aw show 78han-nah62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pass attempt verifier verdicts from runner drivers to aw ipd finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire attempt-level verifier verdict classification in `agent_workflows/runner_shared.py` and the four thin host runner wrappers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) into `aw ipd finalize`'s `--verifier-verdict`, `--decided-by`, and `--decision` flags (added by child `40tan-yut50`) so runner-finalized plans record accurate per-V-item verification outcomes (`R-02` / `AC-02`) without rewriting `op: finalize` during lane integration.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Map attempt verifier verdicts and thread them through all four runners

- [ ] E-01 Add attempt verifier-to-finalize verdict mapping helper in `agent_workflows/runner_shared.py`.
  - Depends on: none
  - Expected outcome: A pure helper (proposed `finalize_verification_from_attempt(attempt: Mapping[str, Any], *, verify_ran: bool) -> Tuple[str, str, str]`) in `agent_workflows/runner_shared.py` maps attempt verification state onto `(verifier_verdict, decided_by, decision)` per specification `34yef-mak44` `R-02(c)`: `VERIFIED` / `VERIFIED_SPLIT` -> `("agrees", "verifier", "verified")`; `BLOCKED` / `CORRECTION_REQUIRED` / `NOT CONFORMING` -> `("disagrees", "verifier", "refused")` (or `"accepted-with-override"` if an explicit override applies); verifier ran with `verify_verdict_recognized is False` -> `("unrecognized", "verifier", "refused")`; and no verifier turn (`verify_ran is False`, e.g., `--no-verify`) -> `("not-checked", "driver", "verified")`.
  - Execution state: pending

- [ ] E-02 Thread `verifier_verdict`, `decided_by`, and `decision` through `driver_finalize`, `_call_driver_finalize`, `finalize_with_contention_retry`, and both `execute_item_core` finalize call sites in `agent_workflows/runner_shared.py`.
  - Depends on: E-01
  - Expected outcome: `runner_shared.driver_finalize` accepts optional `verifier_verdict`, `decided_by`, and `decision` keyword arguments and appends `--verifier-verdict`, `--decided-by`, and `--decision` to `extra_args` when supplied. `_call_driver_finalize` and `finalize_with_contention_retry` forward those arguments (with backward-compatible `TypeError` fallback for legacy mock callables in tests). Both the lane arm and non-lane arm finalize call sites in `execute_item_core` compute `(verifier_verdict, decided_by, decision)` from the current attempt via `finalize_verification_from_attempt` and pass them to `finalize_with_contention_retry`. Lane integration (`integrate_lane_branch`) never rewrites the lane's `op: finalize` event.
  - Execution state: pending

- [ ] E-03 Forward `verifier_verdict`, `decided_by`, and `decision` in the four host `driver_finalize` wrappers (`oc.py`, `agy.py`, `codex.py`, `kiro.py`).
  - Depends on: E-02
  - Expected outcome: `driver_finalize` in `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` each accept optional keyword arguments `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` and forward them unchanged to `runner_shared.driver_finalize`.
  - Execution state: pending

- [ ] E-04 Add `tests/test_runner_finalize_verdicts.py` verifying verdict mapping, CLI argument forwarding across all four host wrappers, and end-to-end `op: finalize` payload verification.
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_runner_finalize_verdicts.py` passes assertions covering `VERIFIED -> agrees`, `BLOCKED` / `CORRECTION_REQUIRED -> disagrees`, unrecognized verdict line -> `unrecognized`, no verifier turn -> `not-checked` + `decided_by: driver`, backward-compatible custom mock `driver_finalize` signatures in `_call_driver_finalize`, forwarding through all four host wrappers (`oc`, `agy`, `codex`, `kiro`), and verification that lane integration leaves the finalized `op: finalize` event bytes untouched.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::map_verdict` maps normalized tokens `VERDICT_VERIFIED`, `VERDICT_VERIFIED_SPLIT`, `VERDICT_CORRECTION_REQUIRED`, `VERDICT_BLOCKED`, and `VERDICT_NOT_CONFORMING`, and sets `attempt["verify_verdict_raw"]`, `attempt["verify_verdict_state"]`, and `attempt["verify_verdict_recognized"]` during the verifier turn in `execute_item_core`.
- `agent_workflows/runner_shared.py::driver_finalize` is the single shared subprocess caller for `aw ipd finalize`; the four host modules (`runners/oc.py`, `runners/agy.py`, `runners/codex.py`, `runners/kiro.py`) expose thin `driver_finalize` wrappers with explicit keyword parameters (`run_id`, `evidence_out`) that delegate to `runner_shared.driver_finalize`.
- `agent_workflows/runner_shared.py::_call_driver_finalize` uses graceful `TypeError` fallback so existing unit tests injecting simplified stub functions continue to work.
- Specification `34yef-mak44` Section 2.2 N5 and Section 8 delegate verifier granularity to this Set; keeping attempt-level verdicts and copying them to each V-item satisfies `R-02(c)` and `AC-02`.

## Findings

- All four host wrappers (`agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runners/agy.py::driver_finalize`, `agent_workflows/runners/codex.py::driver_finalize`, `agent_workflows/runners/kiro.py::driver_finalize`) declare explicit keyword signatures rather than `**kwargs`, so each must forward the three new optional keyword arguments to `agent_workflows/runner_shared.py::driver_finalize`.
- `execute_item_core` invokes `finalize_with_contention_retry` at two sites (the isolated-lane arm and the non-lane arm); both sites must pass the attempt's mapped verification fields so lane and non-lane runs record identical `op: finalize` verification metadata.

## Proposed changes (ordered, validatable)

### Verifier verdict mapping flow

```mermaid
flowchart TD
    A["Attempt finishes execute + optional verify turn"] --> B{"Did verifier turn run?"}
    B -->|"no (--no-verify)"| C["verifier_verdict=not-checked, decided_by=driver, decision=verified"]
    B -->|"yes"| D{"verify_verdict_recognized?"}
    D -->|"no"| E["verifier_verdict=unrecognized, decided_by=verifier, decision=refused"]
    D -->|"yes"| F{"Normalized verdict token"}
    F -->|"VERIFIED or VERIFIED_SPLIT"| G["verifier_verdict=agrees, decided_by=verifier, decision=verified"]
    F -->|"BLOCKED, CORRECTION_REQUIRED, or NOT CONFORMING"| H["verifier_verdict=disagrees, decided_by=verifier, decision=refused"]
    C --> I["driver_finalize passes --verifier-verdict --decided-by --decision to aw ipd finalize"]
    E --> I
    G --> I
    H --> I
```

### Ordered changes

1. **`agent_workflows/runner_shared.py`:**
   - Add `finalize_verification_from_attempt(attempt: Mapping[str, Any], *, verify_ran: bool) -> Tuple[str, str, str]` using `normalize_verdict` and `map_verdict` so verdict normalization has one source of truth.
   - Extend `driver_finalize`, `_call_driver_finalize`, and `finalize_with_contention_retry` with optional `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` parameters.
   - In `driver_finalize`, append `--verifier-verdict`, `--decided-by`, and `--decision` to `extra_args` whenever non-empty.
   - At both `finalize_with_contention_retry` call sites in `execute_item_core`, pass the mapped values from `finalize_verification_from_attempt`.
2. **`agent_workflows/runners/oc.py`, `agy.py`, `codex.py`, `kiro.py`:**
   - Add optional `verifier_verdict`, `decided_by`, and `decision` keyword arguments to `driver_finalize` and pass them through to `runner_shared.driver_finalize`.
3. **`tests/test_runner_finalize_verdicts.py`:**
   - Add unit and subprocess-level behavioral tests covering all verdict branches, all four host wrappers, `_call_driver_finalize` backward compatibility, and post-integration immutability of the `op: finalize` event.

## Deferred / out of scope (with reason)

- Changing the verifier prompt or verifier outcome format from attempt-level to per-V-item verdicts: explicitly non-goal `N5` in specification `34yef-mak44` and resolved by keeping attempt-level copying for this Set.
  - Carrier-Declined: explicitly non-goal N5 of approved specification 34yef-mak44; attempt-level copying satisfies R-02(c) and AC-02.
- Enforcing `R-10` writer refusal of new scope `op: set` and hardening `executed_transition_gate.py`: owned by parallel sibling child `34piy-cog36`.
  - Carrier: 34piy-cog36
- Clone-safe CLI query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. Touches only `runner_shared.py`, the four thin runner `driver_finalize` wrappers, and one new test file (6 total `scope_paths`).
- Under-scope: none. Covers all four host drivers (`oc`, `agy`, `codex`, `kiro`), both lane and non-lane finalize call sites, and every verdict mapping branch required by `R-02(c)` and `AC-02`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_runner_finalize_message.py tests/test_ipd_finalize_record.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `34yef-mak44` governs this plan; no spec amendment is needed.
- Documentation updates (`R-11` / `AC-10`) are owned by child `87fux-now67`.

## Open questions

No open questions. Attempt-level verifier copying follows specification `34yef-mak44` `R-02(c)` and Section 8 delegated choice (1).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py` output confirming `finalize_verification_from_attempt` maps `VERIFIED` -> `agrees`, `BLOCKED` / `CORRECTION_REQUIRED` -> `disagrees`, unrecognized verdict -> `unrecognized`, and no verifier turn -> `not-checked` / `driver`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_runner_finalize_message.py` output confirming `driver_finalize` passes `--verifier-verdict`, `--decided-by`, and `--decision` into `aw ipd finalize` and preserves backward compatibility with stub callables in `_call_driver_finalize`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py` output confirming `oc.driver_finalize`, `agy.driver_finalize`, `codex.driver_finalize`, and `kiro.driver_finalize` all forward the verification arguments to `runner_shared.driver_finalize`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest` (bare core suite), `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`, and `aw check --agent` outputs all passing with zero errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, and `tests/test_runner_finalize_verdicts.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`). Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 78han-nah62 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: after every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence, complete the lifecycle transition via `aw ipd finalize 78han-nah62 --actor <agent/model> --message "<summary>" --apply` (or report completion in a managed runner lane so the coordinator finalizes).
