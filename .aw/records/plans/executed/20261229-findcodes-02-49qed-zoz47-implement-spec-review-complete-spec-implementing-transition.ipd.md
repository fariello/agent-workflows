---
id: 49qed-zoz47
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/49qed-zoz47.jsonl; use `aw show 49qed-zoz47`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement SPEC-REVIEW-COMPLETE, SPEC-IMPLEMENTING-TRANSITION, and implementing-to-implemented SPEC finding checks

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement and wire the six unbuilt `SPEC-*` verification predicates specified in specification `76hik-sih74` Section 4.8 (`SPEC-REVIEW-COMPLETE`, `SPEC-IMPLEMENTING-TRANSITION`, `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`, `SPEC-IMPLEMENTED-EVIDENCE`, and `SPEC-IMPLEMENTED-TRANSITION`) so every one of Section 4.8's 14 `SPEC-*` codes is backed by a callable, reachable enforcer without disturbing existing `implementing` specification dispatch contracts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Build spec completeness and transition verifiers

- [x] E-01 Implement `check_spec_completeness` in `agent_workflows/specs.py` for `SPEC-REVIEW-COMPLETE`
  - Depends on: none
  - Expected outcome: `agent_workflows/specs.py::check_spec_completeness(path, text, *, repo_root=None, state=None, require_body_section=True, validate_structure=True)` checks that a specification has: (a) when `require_body_section=True`, a non-empty `# ` title and at least one non-empty body section beyond front matter (grandfathered for pre-cutover specs), (b) when `validate_structure=True`, valid metadata and open-question structure by calling `validate_spec(..., _skip_completeness=True)` without recursing, and (c) zero bounded authoring placeholder tokens (`TODO` excluding filenames such as `TODO.md`, `TBD`, `FIXME`, `<placeholder>`, `XXX`) outside fenced code blocks and inline code spans (emitting `core.Drift(loc, "spec.incomplete-placeholder", ...)` and grandfathered for pre-cutover specifications lacking a leading `YYYYMMDD-` date or predating `spec_requires_requirement_ids`). `_validate_spec_with_state` and `validate_spec` invoke `check_spec_completeness(..., require_body_section=False, validate_structure=False)` when checking post-cutover `to-review` and `reviewed` specifications (never `draft`, because drafts are incomplete stubs by definition and existing test fixtures construct minimal `# Spec: Title\n` bodies), ensuring `specs.check_spec_completeness` is reachable without recursion or false positives on existing tests.
  - Execution state: performed

- [x] E-02 Add `spec_implementing_transition` in `agent_workflows/production_checks.py` and call it after `commit_spec_transition_output` in `agent_workflows/runner_shared.py`
  - Depends on: none
  - Expected outcome: `agent_workflows/production_checks.py::spec_implementing_transition(repo, spec_id6, produced_plan_ids, *, handoff_commit=None, status_before=None, host="<host>", run_id="<run-id>")` verifies that an `approved` specification moved to `implementing` through the setter (prior status `approved`, current status `implementing` under `specs/implementing/`, metadata event log carries the `transition -> implementing` event citing produced plan path or ID, commit ancestry after `handoff_commit` when `handoff_commit` is supplied and not in a staged companion lane, and staged companion lane handling via `lane_containment.companion_staged_records_root(repo)` mirroring `backlog_graduate_legitimacy`), returning `[("SPEC-IMPLEMENTING-TRANSITION", spec_id6, msg)]` rendered from specification `76hik-sih74` Section 4.8 on failure. `agent_workflows/runner_shared.py` calls `spec_implementing_transition` right after `commit_spec_transition_output` for non-note `approved -> implementing` transitions (`not is_implementing_source`), passing `status_before=curr_status or "approved"` and `produced_plan_ids`, and on any finding sets `disposition = "fail-gate"` and calls `record_refusal(item, code="SPEC-IMPLEMENTING-TRANSITION", ...)`.
  - Execution state: performed

### Task group 2: Wire implementing-to-implemented SPEC-* finding codes over autoclose

- [x] E-03 Tag `SpecCloseDecision` diagnostics in `agent_workflows/autoclose.py` and add the four `SPEC-*` verifiers in `agent_workflows/production_checks.py`
  - Depends on: none
  - Expected outcome: `agent_workflows/autoclose.py::SpecCloseDecision` gains an optional `finding_code: Optional[str] = None` field (default `None` so all existing callers remain backward compatible) populated by `evaluate_spec_autoclose` with `"SPEC-LINKED-PLANS"` (no linked plans), `"SPEC-CHILD-OUTCOMES"` (linked plans not all executed / invalid retirement), `"SPEC-IMPLEMENTED-EVIDENCE"` (uncited mandatory TRACE IDs, unresolved deferred IDs, missing evidence path, or unresolvable evidence path), or `"SPEC-IMPLEMENTED-TRANSITION"` (unreadable/missing spec, non-eligible status, or refused lifecycle-policy transition), without calling back into `production_checks.spec_*` (avoiding recursion). `agent_workflows/production_checks.py` adds `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, and `spec_implemented_transition` (lazily importing `autoclose` to avoid circular top-level imports), delegating to `autoclose.evaluate_spec_autoclose` (plus post-transition status/history verification in `spec_implemented_transition`), each returning `[(code, spec_id6, message)]` rendered from specification `76hik-sih74` Section 4.8. `autoclose.close_spec_autoclose` references and invokes all four verifiers (matching `decision.finding_code` on pre-close refusal and validating post-transition `spec_implemented_transition` after the `implemented` transition succeeds) so all four functions are provably `"reachable"` from production entrypoints via `run_evidence.prove_predicate_reachability`. `run_selection_policy.runner_action("spec", "implementing", uncited_trace_ids=False)` remains `"undetermined"` so `tests/test_implementing_spec_replan.py` stays green.
  - Execution state: performed

- [x] E-04 Add behavioral test suite `tests/test_spec_finding_codes.py` covering all six newly wired `SPEC-*` checks
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_spec_finding_codes.py` tests positive and negative behavioral cases for all six checks: (1) `check_spec_completeness` rejects post-cutover specs with `TODO`/`TBD`/`FIXME`/`XXX`/`<placeholder>` outside code fences or missing body sections (when `require_body_section=True`), ignores placeholders inside fenced blocks and inline backticks as well as `TODO.md` filenames, grandfathers pre-cutover specs, does not fail `draft` specs in `validate_spec`, and passes complete specs; (2) `spec_implementing_transition` passes after a real `aw specs set implementing` transition citing produced plans and emits `[SPEC-IMPLEMENTING-TRANSITION]` when the spec stays `approved` or lacks a setter transition; (3) `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, and `spec_implemented_transition` (and `autoclose.evaluate_spec_autoclose`'s `finding_code`) emit the exact Section 4.8 finding codes for missing plans, unexecuted children, missing/unresolvable evidence or uncited TRACE IDs, and unauthorized `implemented` status, and return empty findings when all invariants pass; and (4) `run_evidence.prove_predicate_reachability` returns `"reachable"` for all six functions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/production_checks.py` already implements `spec_plan_count` (`SPEC-PLAN-COUNT`), `spec_plan_conformance` (`SPEC-PLAN-CONFORMANCE`), `spec_plan_set` (`SPEC-PLAN-SET`), `spec_plan_trace` (`SPEC-PLAN-TRACE`), `spec_plan_gate_carry` (`SPEC-PLAN-GATE-CARRY`), and all six `BACKLOG-*` verifiers (including `backlog_graduate_legitimacy` with staged companion-lane handling via `lane_containment.companion_staged_records_root`) using the uniform return type `list[tuple[str, str, str]]` (`[(code, id6, message)]`).
- `agent_workflows/autoclose.py::evaluate_spec_autoclose` already performs the complete deterministic `implementing -> implemented` check (linked `From-Spec` and `Graduated-To` plans via `_find_from_spec_plans_all`, carrier completion via `_evaluate_plan_carrier_set`, deferred ID refusal via `specs._deferred_ids_refusal`, TRACE coverage via `production_checks._compute_spec_trace_coverage`, evidence resolvability via `specs._evidence_resolvable`, and policy transition via `lifecycle_policy.evaluate_transition`). `autoclose.py` imports `production_checks` at module top level, so `production_checks.spec_*` must import `autoclose` lazily.
- Existing tests (`tests/test_cutover_log_checkers.py`, `tests/test_specs_releases_descriptive_safety.py`, `tests/test_specs_metadata_duplicate_bullet.py`, `tests/test_specs_verbs.py`) pass minimal `# Spec: Title\n` bodies and `gate_ref="TODO.md"` into `specs.validate_spec`, so `validate_spec` must call `check_spec_completeness(..., require_body_section=False, validate_structure=False)` on post-cutover `to-review`/`reviewed` specs only (never `draft`) and exclude `TODO.md` filenames from placeholder matching.
- `tests/test_implementing_spec_replan.py` explicitly verifies that `run_selection_policy.runner_action("spec", "implementing", uncited_trace_ids=False)` returns `"undetermined"` because `implementing -> implemented` runs deterministically (zero-agent) via `autoclose.py` on child execution and in `aw drain`, not by spawning an agent turn.
- `agent_workflows/run_evidence.py::prove_predicate_reachability` requires every `BOUND` predicate to be reachable from production CLI or runner entrypoints; wiring `check_spec_completeness` into `specs.validate_spec`, `spec_implementing_transition` into `runner_shared.py`, and all four `spec_linked_plans` / `spec_child_outcomes` / `spec_implemented_evidence` / `spec_implemented_transition` verifiers into `autoclose.close_spec_autoclose` ensures all six pass reachability in Order 03 (`77zav-vaf49`).

### Specification verification flow

```mermaid
flowchart TD
    Review["Spec check (to-review / reviewed)"] --> Complete["specs.check_spec_completeness (SPEC-REVIEW-COMPLETE)"]
    Plan["Spec plan production (approved -> implementing)"] --> Commit["runner_shared.commit_spec_transition_output"]
    Commit --> ImplTrans["production_checks.spec_implementing_transition (SPEC-IMPLEMENTING-TRANSITION)"]
    Close["Zero-agent spec autoclose (implementing -> implemented)"] --> CloseFn["autoclose.close_spec_autoclose"]
    CloseFn --> Eval["autoclose.evaluate_spec_autoclose (tags finding_code)"]
    CloseFn --> Linked["production_checks.spec_linked_plans (SPEC-LINKED-PLANS)"]
    CloseFn --> Child["production_checks.spec_child_outcomes (SPEC-CHILD-OUTCOMES)"]
    CloseFn --> Evid["production_checks.spec_implemented_evidence (SPEC-IMPLEMENTED-EVIDENCE)"]
    CloseFn --> DoneTrans["production_checks.spec_implemented_transition (SPEC-IMPLEMENTED-TRANSITION)"]
```

## Findings

- At current `HEAD`, 5 of 14 `SPEC-*` codes in specification `76hik-sih74` Section 4.8 are bound and emitted (`SPEC-PLAN-COUNT`, `SPEC-PLAN-CONFORMANCE`, `SPEC-PLAN-SET`, `SPEC-PLAN-TRACE`, `SPEC-PLAN-GATE-CARRY`).
- Three more (`SPEC-REVIEW-STRUCTURE`, `SPEC-REVIEW-TRANSITION`, `SPEC-APPROVAL-AUTHORITY`) already have complete shipped enforcers (`specs.validate_spec`, `check_engine.check_spec_review_attestation`, `lifecycle_policy.evaluate_transition`, `specs.run_set`).
- Six `SPEC-*` codes lack dedicated code-emitting verifiers or completeness checks: `SPEC-REVIEW-COMPLETE` (no placeholder/completeness scan), `SPEC-IMPLEMENTING-TRANSITION` (transition runs in `runner_shared.commit_spec_transition_output` with no post-transition verifier), and `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`, `SPEC-IMPLEMENTED-EVIDENCE`, `SPEC-IMPLEMENTED-TRANSITION` (logic exists inside `autoclose.evaluate_spec_autoclose` without Section 4.8 code tagging or exported `production_checks` verifiers).
- Live repository scan on 2026-12-29 confirmed zero existing specs under `.aw/records/specs/{draft,to-review,reviewed,approved,implementing}/` contain unescaped `TODO`/`TBD`/`FIXME`/`XXX`/`<placeholder>` tokens outside code fences and inline backticks, so placeholder checking on post-cutover `to-review`/`reviewed` specs introduces zero corpus regressions.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/specs.py`**:
   - Define `SPEC_PLACEHOLDER_TOKENS: Tuple[str, ...] = ("TODO", "TBD", "FIXME", "XXX", "<placeholder>")` and `check_spec_completeness(path: Path, text: str, *, repo_root: Optional[Path] = None, state: Any = None, require_body_section: bool = True, validate_structure: bool = True) -> List[core.Drift]`.
   - Strip fenced code blocks and inline backtick spans before scanning for whole-token placeholder sentinels (case-sensitive for `TODO`/`TBD`/`FIXME`/`XXX`, excluding filenames like `TODO.md` via negative lookahead `(?!\.md\b)`; case-insensitive for `<placeholder>`), emitting `core.Drift(loc, "spec.incomplete-placeholder", ...)`.
   - Gate placeholder and body-section findings on `production_checks.spec_requires_requirement_ids(path.name, repo_root=repo_root)` (lazily importing `production_checks`; cutover-aware grandfathering for pre-cutover specs).
   - When `validate_structure=True`, delegate to `validate_spec(path, text, state=state, repo_root=repo_root, _skip_completeness=True)` to prevent infinite recursion.
   - Add internal `_skip_completeness: bool = False` on `validate_spec` and `_validate_spec_with_state`; when `not _skip_completeness` and status is `to-review` or `reviewed` (never `draft`), invoke `check_spec_completeness(path, text, repo_root=repo_root, state=state, require_body_section=False, validate_structure=False)`.
2. **`agent_workflows/autoclose.py`**:
   - Add `finding_code: Optional[str] = None` (default `None`) to `SpecCloseDecision`.
   - Set `finding_code` to `"SPEC-LINKED-PLANS"`, `"SPEC-CHILD-OUTCOMES"`, `"SPEC-IMPLEMENTED-EVIDENCE"`, or `"SPEC-IMPLEMENTED-TRANSITION"` on each corresponding refusal branch in `evaluate_spec_autoclose` (never calling `production_checks.spec_*` inside `evaluate_spec_autoclose`).
   - In `close_spec_autoclose`, map `decision.finding_code` to the corresponding `production_checks` verifier (`spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, `spec_implemented_transition`) on refusal and call `production_checks.spec_implemented_transition(...)` after the `implemented` transition succeeds, making all four verifiers statically reachable from production entrypoints without recursion.
3. **`agent_workflows/production_checks.py`**:
   - Add `spec_implementing_transition`, `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, and `spec_implemented_transition`, each returning `list[tuple[str, str, str]]` matching specification `76hik-sih74` Section 4.8 templates.
   - Mirror `backlog_graduate_legitimacy` in `spec_implementing_transition` (checking `status_before == "approved"`, status `implementing` under `specs/implementing/`, staged companion lane root via `lane_containment.companion_staged_records_root(repo)`, metadata log transition event citing produced plan IDs/paths, and optional `handoff_commit` ancestry).
   - Lazily import `autoclose` inside the four `implementing -> implemented` verifiers and reuse `autoclose.evaluate_spec_autoclose` and `_find_spec_state_and_path` rather than duplicating carrier or TRACE logic (with `spec_implemented_transition` also verifying post-transition `implemented` status, `specs/implemented/` path, and setter transition history when called on an already-`implemented` spec).
4. **`agent_workflows/runner_shared.py`**:
   - After `commit_spec_transition_output` succeeds for an `approved -> implementing` transition (`not is_implementing_source`), invoke `_pc.spec_implementing_transition(target_tree, item["id6"], [p_id for p_id, _p in all_verified_plans], handoff_commit=handoff_commit, status_before=curr_status or "approved", host=host_labels.host, run_id=run_id_val or "<run-id>")`; if any finding is returned, set `disposition = "fail-gate"` and call `record_refusal(item, code="SPEC-IMPLEMENTING-TRANSITION", reason=findings[0][2], remedy=f"{host_labels.command} {item['id6']}")`.
5. **`tests/test_spec_finding_codes.py`**:
   - Add comprehensive behavioral tests exercising all six checks (positive, negative, fenced-code and `TODO.md` exemption, `draft` non-regression, pre-cutover grandfathering, `SpecCloseDecision.finding_code`, and `prove_predicate_reachability`).

## Deferred / out of scope (with reason)

- Registering all 14 `SPEC-*` codes in proposed `SPEC_76HIK_FINDING_CODES` (in `agent_workflows/run_evidence.py`) and updating specification `76hik-sih74` Section 4.8 and Section 6.2 bullet 7 prose: owned by sibling child plan `77zav-vaf49` (Order 03 of Set `findcodes`).
  - Carrier: 77zav-vaf49
- Prompt-contract placeholder vocabulary (the second half of Section 6.2 bullet 7): owned by blocked sibling backlog item `24qim-bev60` (deferred past release `2.0.0`).
  - Carrier: 24qim-bev60

## Scope check

- Over-scope: none. Touches only `specs.py`, `production_checks.py`, `autoclose.py`, `runner_shared.py`, and new `tests/test_spec_finding_codes.py`; leaves `run_selection_policy.py` and specification `76hik-sih74` untouched (owned by `29huc-saj30` and `77zav-vaf49`).
- Under-scope: none. All six unbuilt `SPEC-*` checks from Section 4.8 are implemented, wired into live entrypoints, and behaviorally tested.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_specs_verbs.py tests/test_spec_production.py tests/test_implementing_spec_replan.py tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_cutover_log_checkers.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

- N/A in this child plan; sibling child plan `77zav-vaf49` (Order 03, depending on `executed:49qed-zoz47`) updates specification `76hik-sih74` Section 4.8 and Section 6.2 once these predicates land.

## Open questions

No open questions. `autoclose.evaluate_spec_autoclose` already implements the `implementing -> implemented` decision rules, `tests/test_implementing_spec_replan.py` pins the `runner_action` contract, and `production_checks.backlog_graduate_legitimacy` establishes the exact pattern for `spec_implementing_transition`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_specs_verbs.py tests/test_cutover_log_checkers.py` showing `check_spec_completeness` catches unescaped placeholders and missing body sections on post-cutover specs without recursing, ignores fenced code blocks and `TODO.md`, leaves `draft` stubs valid in `validate_spec`, grandfathers pre-cutover specs, confirms `prove_predicate_reachability("specs.check_spec_completeness") == "reachable"`, and passes `aw check --agent` cleanly on the repository corpus.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_specs_verbs.py tests/test_cutover_log_checkers.py` exited 0 (`58 passed in 13.09s`, seed 761435220; covers placeholder detection outside fences/inline code, `TODO.md` exclusion, body-section check, `draft` non-regression, pre-cutover grandfathering, non-recursive `validate_spec`, and `prove_predicate_reachability("specs.check_spec_completeness") == "reachable"`). `aw check --agent` exited 0 (`{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}`).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_spec_production.py` confirming `spec_implementing_transition` passes after a valid `approved -> implementing` setter commit and emits `[SPEC-IMPLEMENTING-TRANSITION]` on missing/invalid transitions, plus `prove_predicate_reachability("production_checks.spec_implementing_transition") == "reachable"`.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_spec_production.py` exited 0 (`39 passed in 21.93s`, seed 3291279775; covers valid `approved -> implementing` setter commit + ancestry, missing/invalid transitions emitting `[SPEC-IMPLEMENTING-TRANSITION]`, and `prove_predicate_reachability("production_checks.spec_implementing_transition") == "reachable"`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_implementing_spec_replan.py` confirming all four `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`, `SPEC-IMPLEMENTED-EVIDENCE`, and `SPEC-IMPLEMENTED-TRANSITION` codes and `SpecCloseDecision.finding_code` behave accurately, plus `prove_predicate_reachability` reporting `"reachable"` for all four `production_checks` functions.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_implementing_spec_replan.py` exited 0 (`68 passed in 33.88s`, seed 2168532176; covers `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`, `SPEC-IMPLEMENTED-EVIDENCE`, `SPEC-IMPLEMENTED-TRANSITION`, `SpecCloseDecision.finding_code`, unchanged `runner_action("spec", "implementing", uncited_trace_ids=False) == "undetermined"`, and `prove_predicate_reachability` returning `"reachable"` for all four `production_checks` functions).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py` confirming every unit (`check_spec_completeness`, `spec_implementing_transition`, `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, `spec_implemented_transition`, and `SpecCloseDecision.finding_code`) passes positive and negative cases, plus bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`, all exiting 0 with 0 failures.
  - Observed evidence: `python3 -m pytest -o addopts="" tests/test_spec_finding_codes.py` exited 0 (`15 passed in 9.42s`, seed 2600492048); combined 8-file suite exited 0 (`135 passed in 52.28s`, seed 813001274); bare `python3 -m pytest` exited 0 (`3893 passed, 1 skipped, 7 warnings in 26.25s`, under 30.00s core wall-time budget); `python3 -m mypy agent_workflows` exited 0 (`Success: no issues found in 268 source files`); `aw check --agent` exited 0 (`{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `Scope-Paths` covers `agent_workflows/specs.py`, `agent_workflows/production_checks.py`, `agent_workflows/autoclose.py`, `agent_workflows/runner_shared.py`, and `tests/test_spec_finding_codes.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 49qed-zoz47 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: After every `E-*` is `performed` and every `V-*` is `pass` with pasted evidence, complete the lifecycle transition via `aw ipd finalize 49qed-zoz47 --actor <agent/model> --message <summary> --apply` in standalone execution, or report completion in a managed runner lane so the coordinator finalizes.
