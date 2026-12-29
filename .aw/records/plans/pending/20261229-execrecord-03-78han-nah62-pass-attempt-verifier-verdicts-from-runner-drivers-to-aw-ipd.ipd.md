---
id: 78han-nah62
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/78han-nah62.jsonl; use `aw show 78han-nah62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Pass attempt verifier verdicts from runner drivers to aw ipd finalize

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire attempt-level verifier verdict classification in `agent_workflows/runner_shared.py` and the four thin host runner wrappers (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) into `aw ipd finalize`'s Command-Line Interface (CLI) flags `--verifier-verdict`, `--decided-by`, and `--decision` (added by child `40tan-yut50`) so runner-finalized plans record accurate per-V-item verification outcomes (`34yef-mak44 R-02` / `34yef-mak44 AC-02`) without rewriting `op: finalize` during lane integration.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Map attempt verifier verdicts and thread them through all four runners

- [x] E-01 Add attempt verifier-to-finalize verdict mapping helper in `agent_workflows/runner_shared.py` (`34yef-mak44 R-02`).
  - Depends on: none
  - Expected outcome: A pure helper (`agent_workflows/runner_shared.py::finalize_verification_from_attempt` (proposed), signature `finalize_verification_from_attempt(attempt: Mapping[str, Any], *, verify_ran: bool, override: bool = False) -> tuple[str, str, str]`) in `agent_workflows/runner_shared.py` maps attempt verification state onto `(verifier_verdict, decided_by, decision)` per specification `34yef-mak44 R-02` part (c) using `agent_workflows/runner_shared.py::map_verdict`:
    (a) when `verify_ran is False` (for example `--no-verify`, `--no-audit`, or `validate=False`), returns `("not-checked", "driver", "accepted-with-override" if override else "verified")`;
    (b) when `verify_ran is True`, evaluates `v_map = map_verdict(attempt.get("verify_verdict_raw"))`: if `attempt.get("verify_verdict_recognized") is False` or `not v_map.recognized` (covering unrecognized verdict strings, unreadable JSON, and missing verifier outcome files), returns `("unrecognized", "verifier", "accepted-with-override" if override else "refused")`;
    (c) when `v_map.recognized` is `True` and `not v_map.downgrade` (`VERDICT_VERIFIED` or `VERDICT_VERIFIED_SPLIT`), if `attempt.get(VERIFICATION_REFUSED_KEY)` is truthy (driver refused the pass for session collision, missing test evidence, or failed split gate), returns `("agrees", "driver", "accepted-with-override" if override else "refused")`, otherwise returns `("agrees", "verifier", "verified")`;
    (d) when `v_map.recognized` is `True` and `v_map.downgrade` is `True` (`VERDICT_BLOCKED`, `VERDICT_CORRECTION_REQUIRED`, or `VERDICT_NOT_CONFORMING`), returns `("disagrees", "verifier", "accepted-with-override" if override else "refused")`.
  - Execution state: performed

- [x] E-02 Thread `verifier_verdict`, `decided_by`, and `decision` through `agent_workflows/runner_shared.py::driver_finalize`, `agent_workflows/runner_shared.py::_call_driver_finalize`, `agent_workflows/runner_shared.py::finalize_with_contention_retry`, the fallback `driver_finalize` lambda in `agent_workflows/runner_shared.py::execute_item_core`, and both `execute_item_core` finalize call sites (`34yef-mak44 R-02`).
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py::driver_finalize` accepts optional keyword arguments `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` and appends `--verifier-verdict`, `--decided-by`, and `--decision` to `extra_args` only when each value is not `None` and non-empty (leaving `None` omitted so `aw ipd finalize` applies its own defaults, and preserving the flags across `_exec_finalize` missing-ack retries). `_call_driver_finalize` and `finalize_with_contention_retry` forward those keyword arguments using an ordered `TypeError` fallback cascade that preserves `evidence_out` for legacy 7-argument stubs (`run_id`, `evidence_out`), forwards verification arguments even when `evidence_out is None`, and falls back to `(run_id,)` and 5-argument positional stubs when needed. The fallback `driver_finalize` lambda inside `execute_item_core` (used when `driver_module` omits `driver_finalize`) accepts and forwards `verifier_verdict`, `decided_by`, and `decision` to `globals()["driver_finalize"]`. Both the isolated-lane arm and non-lane arm finalize call sites in `execute_item_core` compute `(verifier_verdict, decided_by, decision)` via `finalize_verification_from_attempt(attempt, verify_ran=bool(validate))` and pass them to `finalize_with_contention_retry`. Lane integration (`agent_workflows/runner_shared.py::integrate_lane_branch`) never rewrites the lane's `op: finalize` event.
  - Execution state: performed

- [x] E-03 Forward `verifier_verdict`, `decided_by`, and `decision` in the four host `driver_finalize` wrappers (`oc.py`, `agy.py`, `codex.py`, `kiro.py`) (`34yef-mak44 R-02`).
  - Depends on: E-02
  - Expected outcome: `agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runners/agy.py::driver_finalize`, `agent_workflows/runners/codex.py::driver_finalize`, and `agent_workflows/runners/kiro.py::driver_finalize` each accept optional keyword-only arguments `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` and forward them unchanged to `agent_workflows/runner_shared.py::driver_finalize`.
  - Execution state: performed

- [x] E-04 Add `tests/test_runner_finalize_verdicts.py` verifying verdict mapping, CLI argument forwarding across all four host wrappers, `execute_item_core` lane and non-lane call sites, and end-to-end `op: finalize` payload verification (`34yef-mak44 R-02`).
  - Depends on: E-03
  - Expected outcome: New behavioral test module `tests/test_runner_finalize_verdicts.py` passes assertions covering `VERIFIED` and `VERIFIED_SPLIT` -> `("agrees", "verifier", "verified")`, driver-refused `VERIFIED` (`VERIFICATION_REFUSED_KEY` set) -> `("agrees", "driver", "refused")`, `BLOCKED` / `CORRECTION_REQUIRED` / `NOT CONFORMING` -> `("disagrees", "verifier", "refused")`, unrecognized or absent verifier verdict when `verify_ran=True` -> `("unrecognized", "verifier", "refused")`, `verify_ran=False` -> `("not-checked", "driver", "verified")`, `override=True` -> `"accepted-with-override"`, ordered `_call_driver_finalize` backward compatibility (5-arg, 6-arg `run_id`, 7-arg `run_id` + `evidence_out`, and full signature with `evidence_out=None`), forwarding through all four host wrappers (`oc`, `agy`, `codex`, `kiro`) and `execute_item_core`'s fallback `driver_finalize` lambda plus both lane and non-lane call sites, and verification that `integrate_lane_branch` leaves the lane's committed `op: finalize` event bytes untouched.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::map_verdict` maps normalized tokens `VERDICT_VERIFIED`, `VERDICT_VERIFIED_SPLIT`, `VERDICT_CORRECTION_REQUIRED`, `VERDICT_BLOCKED`, and `VERDICT_NOT_CONFORMING` via `agent_workflows/runner_shared.py::normalize_verdict`, and `execute_item_core` records `attempt["verify_verdict_raw"]`, `attempt["verify_verdict_state"]`, `attempt["verify_verdict_recognized"]`, and (on driver refusal of verification) `attempt[VERIFICATION_REFUSED_KEY]`, while `attempt_validates` sets `validate` (recorded as `item["verifier_ran"] = bool(validate)`).
- `agent_workflows/runner_shared.py::driver_finalize` is the single shared subprocess caller for `aw ipd finalize`; the four host modules (`runners/oc.py`, `runners/agy.py`, `runners/codex.py`, `runners/kiro.py`) expose thin `driver_finalize` wrappers with explicit keyword-only parameters (`run_id`, `evidence_out`) that delegate to `runner_shared.driver_finalize`.
- `agent_workflows/runner_shared.py::execute_item_core` also binds a fallback `driver_finalize` lambda when `driver_module` does not define `driver_finalize` (covered by `tests/test_runner_fallback_bindings.py`).
- `agent_workflows/runner_shared.py::_call_driver_finalize` uses graceful `TypeError` fallback so existing unit tests injecting simplified stub functions (such as `tests/test_contention_wait.py`) continue to work.
- Specification `34yef-mak44` Section 2.2 `N5` and Section 8 delegate verifier granularity to this Set; keeping attempt-level verdicts and copying them to each V-item satisfies `34yef-mak44 R-02` part (c) and `34yef-mak44 AC-02`.

## Findings

- All four host wrappers (`agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runners/agy.py::driver_finalize`, `agent_workflows/runners/codex.py::driver_finalize`, `agent_workflows/runners/kiro.py::driver_finalize`) and the fallback `driver_finalize` lambda in `agent_workflows/runner_shared.py::execute_item_core` declare explicit keyword signatures rather than `**kwargs`, so each must accept and forward the three new optional keyword arguments to `agent_workflows/runner_shared.py::driver_finalize`.
- `execute_item_core` invokes `finalize_with_contention_retry` at two sites (the isolated-lane arm and the non-lane arm); both sites must pass the attempt's mapped verification fields (`verify_ran=bool(validate)`) so lane and non-lane runs record identical `op: finalize` verification metadata.
- `_call_driver_finalize`'s `TypeError` fallback cascade must try `(run_id, evidence_out)` before `(run_id,)` so legacy 7-argument test stubs do not lose `evidence_out`, and must still forward verification keyword arguments when `evidence_out is None`.

## Proposed changes (ordered, validatable)

### Verifier verdict mapping flow

```mermaid
flowchart TD
    A["Attempt finishes execute + optional verify turn"] --> B{"Did verifier turn run (verify_ran is True)?"}
    B -->|"no (for example --no-verify)"| C["verifier_verdict=not-checked, decided_by=driver, decision=verified (or accepted-with-override if override)"]
    B -->|"yes"| D{"verify_verdict_recognized is False or not map_verdict(raw).recognized?"}
    D -->|"yes"| E["verifier_verdict=unrecognized, decided_by=verifier, decision=refused (or accepted-with-override if override)"]
    D -->|"no"| F{"map_verdict(raw).downgrade?"}
    F -->|"no (VERIFIED or VERIFIED_SPLIT)"| G{"attempt[VERIFICATION_REFUSED_KEY] truthy?"}
    G -->|"no"| G1["verifier_verdict=agrees, decided_by=verifier, decision=verified"]
    G -->|"yes"| G2["verifier_verdict=agrees, decided_by=driver, decision=refused (or accepted-with-override if override)"]
    F -->|"yes (BLOCKED, CORRECTION_REQUIRED, or NOT CONFORMING)"| H["verifier_verdict=disagrees, decided_by=verifier, decision=refused (or accepted-with-override if override)"]
    C --> I["driver_finalize passes --verifier-verdict --decided-by --decision to aw ipd finalize"]
    E --> I
    G1 --> I
    G2 --> I
    H --> I
```

### Ordered changes

1. **`agent_workflows/runner_shared.py`:**
   - Add `finalize_verification_from_attempt(attempt: Mapping[str, Any], *, verify_ran: bool, override: bool = False) -> tuple[str, str, str]` using `map_verdict` (which normalizes via `normalize_verdict`) so verdict normalization has one source of truth, mapping `verify_ran=False`, unrecognized/absent verdicts, `VERIFIED`/`VERIFIED_SPLIT` (checking `attempt.get(VERIFICATION_REFUSED_KEY)`), recognized rejections, and explicit `override=True` onto canonical `artifact_meta` verification enum strings.
   - Extend `driver_finalize`, `_call_driver_finalize`, `finalize_with_contention_retry`, and `execute_item_core`'s fallback `driver_finalize` lambda with optional `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` parameters.
   - In `driver_finalize`, append `--verifier-verdict`, `--decided-by`, and `--decision` to `extra_args` only when each value is not `None` and non-empty (omitting `None` so `aw ipd finalize` applies its own defaults; `_exec_finalize`'s missing-ack retry copies `cmd` and preserves all three flags automatically).
   - In `_call_driver_finalize`, implement an ordered `TypeError` fallback cascade: try the full applicable keyword set (including `evidence_out` when not `None` and verification kwargs when any is not `None`); if `TypeError` occurs, fall back to `(run_id, evidence_out)` when `evidence_out is not None`, then `(run_id,)` + verification kwargs when applicable, then `(run_id,)`, then the 5-argument positional signature.
   - At both `finalize_with_contention_retry` call sites in `execute_item_core` (isolated-lane arm and non-lane arm), compute `(verifier_verdict, decided_by, decision)` via `finalize_verification_from_attempt(attempt, verify_ran=bool(validate))` and pass them to `finalize_with_contention_retry`.
2. **`agent_workflows/runners/oc.py`, `agy.py`, `codex.py`, `kiro.py`:**
   - Add optional keyword-only `verifier_verdict: str | None = None`, `decided_by: str | None = None`, and `decision: str | None = None` arguments to `driver_finalize` and pass them through unchanged to `runner_shared.driver_finalize`.
3. **`tests/test_runner_finalize_verdicts.py`:**
   - Add unit and subprocess-level behavioral tests covering all verdict mapping branches (including `VERIFIED_SPLIT`, `NOT CONFORMING`, `VERIFICATION_REFUSED_KEY`, missing/unreadable verdict with `verify_ran=True`, and `override=True`), all four host wrappers plus `execute_item_core`'s fallback lambda and both lane/non-lane call sites, `_call_driver_finalize`'s full fallback cascade, and post-integration immutability of the committed `op: finalize` event bytes across `integrate_lane_branch`.

## Deferred / out of scope (with reason)

- Changing the verifier prompt or verifier outcome format from attempt-level to per-V-item verdicts: explicitly non-goal `N5` in specification `34yef-mak44` and resolved by keeping attempt-level copying for this Set.
  - Carrier-Declined: explicitly non-goal N5 of approved specification 34yef-mak44; attempt-level copying satisfies R-02(c) and AC-02.
- Enforcing `34yef-mak44 R-10` writer refusal of new scope `op: set` and hardening `executed_transition_gate.py`: owned by parallel sibling child `34piy-cog36`.
  - Carrier: 43qug-wox10
- Clone-safe CLI query flags and documentation updates: owned by child `87fux-now67`.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. Touches only `runner_shared.py`, the four thin runner `driver_finalize` wrappers, and one new test file (6 total `scope_paths`).
- Under-scope: none. Covers all four host drivers (`oc`, `agy`, `codex`, `kiro`), the `execute_item_core` fallback `driver_finalize` lambda, both lane and non-lane finalize call sites, and every verdict mapping branch required by `34yef-mak44 R-02` part (c) and `34yef-mak44 AC-02`.

## Required tests / validation

- Targeted tests: `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_runner_finalize_message.py tests/test_runner_fallback_bindings.py tests/test_contention_wait.py tests/test_ipd_finalize_record.py`
- Routine core gate: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`
- Repository checks: `aw check --agent`

## Spec / documentation sync

- Specification `34yef-mak44` governs this plan; no spec amendment is needed.
- Documentation updates (`34yef-mak44 R-11` / `34yef-mak44 AC-10`) are owned by child `87fux-now67`.

## Open questions

No open questions. Attempt-level verifier copying follows specification `34yef-mak44 R-02` part (c) and Section 8 delegated choice (1).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py` output confirming (`34yef-mak44 AC-02`) `finalize_verification_from_attempt` maps `VERIFIED` and `VERIFIED_SPLIT` -> `("agrees", "verifier", "verified")`, driver-refused `VERIFIED` (`VERIFICATION_REFUSED_KEY` set) -> `("agrees", "driver", "refused")`, `BLOCKED` / `CORRECTION_REQUIRED` / `NOT CONFORMING` -> `("disagrees", "verifier", "refused")`, unrecognized or absent verdict when `verify_ran=True` -> `("unrecognized", "verifier", "refused")`, `verify_ran=False` -> `("not-checked", "driver", "verified")`, and `override=True` -> `"accepted-with-override"`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py
    Using --randomly-seed=3739874930
    collected 37 items
    tests/test_runner_finalize_verdicts.py ................................. [ 89%]
    ....                                                                     [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    37 passed in 3.19s
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_runner_finalize_message.py tests/test_runner_fallback_bindings.py tests/test_contention_wait.py` output confirming (`34yef-mak44 AC-02`) `driver_finalize` passes `--verifier-verdict`, `--decided-by`, and `--decision` into `aw ipd finalize` when non-empty (and omits `None`), `_call_driver_finalize` preserves backward compatibility across 5-arg, 6-arg `run_id`, and 7-arg `run_id` + `evidence_out` stubs while forwarding verification kwargs when `evidence_out is None`, `execute_item_core`'s fallback `driver_finalize` lambda forwards verification kwargs, and both the lane arm and non-lane arm finalize call sites pass `finalize_verification_from_attempt(attempt, verify_ran=bool(validate))`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_runner_finalize_message.py tests/test_runner_fallback_bindings.py tests/test_contention_wait.py
    Using --randomly-seed=3672048198
    collected 62 items
    tests/test_runner_finalize_verdicts.py ................................. [ 53%]
    ....                                                                     [ 59%]
    tests/test_contention_wait.py ............                               [ 79%]
    tests/test_runner_finalize_message.py .......                            [ 90%]
    tests/test_runner_fallback_bindings.py ......                            [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    62 passed in 6.99s
    (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py` output confirming (`34yef-mak44 AC-02`) `oc.driver_finalize`, `agy.driver_finalize`, `codex.driver_finalize`, and `kiro.driver_finalize` all forward `verifier_verdict`, `decided_by`, and `decision` unchanged to `runner_shared.driver_finalize`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py
    Using --randomly-seed=3739874930
    collected 37 items
    tests/test_runner_finalize_verdicts.py ................................. [ 89%]
    ....                                                                     [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    37 passed in 3.19s
    (exit 0)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_ipd_finalize_record.py` output confirming (`34yef-mak44 AC-02`) end-to-end `op: finalize` payload verification and immutability of committed `op: finalize` event bytes across `integrate_lane_branch`, plus bare `python3 -m pytest`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`, and `aw check --agent` outputs all passing with zero errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_runner_finalize_verdicts.py tests/test_ipd_finalize_record.py
    Using --randomly-seed=2333957467
    collected 60 items
    tests/test_runner_finalize_verdicts.py ................................. [ 55%]
    ....                                                                     [ 61%]
    tests/test_ipd_finalize_record.py .......................                [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    60 passed in 7.87s
    (exit 0)

    $ python3 -m pytest
    NOTE: 12424 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3967 passed, 1 skipped, 7 warnings in 27.60s
    (exit 0)

    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py
    Success: no issues found in 5 source files
    (exit 0)

    $ aw check --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],"next":"aw ipd board"}
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 78han-nah62 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none. This plan is ready for review and, once approved by a human, execution.
2. Scope fence: this plan declares `scope_paths` covering `agent_workflows/runner_shared.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, and `tests/test_runner_finalize_verdicts.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the declared `scope_paths`, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite symbol.
3. Honesty rule: paste the ACTUAL runner output for every test and check claimed in `Observed evidence`; never claim un-run tests passed.
4. Path-scoped commits: commit only this plan's changed files via `aw commit 78han-nah62 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human directive.
5. Terminal transition: finalization is required once every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 78han-nah62 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
