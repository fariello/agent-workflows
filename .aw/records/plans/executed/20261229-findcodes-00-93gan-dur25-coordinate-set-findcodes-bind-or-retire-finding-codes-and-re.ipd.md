---
id: 93gan-dur25
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/93gan-dur25.jsonl; use `aw show 93gan-dur25`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set findcodes: bind or retire finding codes and resolve Section 6.2 in spec 76hik-sih74

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate three child Implementation Plan Documents (IPDs) in plan Set `findcodes` to graduate backlog item `57yam-tuq41` (which gates the next release, `Blocks-Release: next`). The Set resolves every finding code in specification `76hik-sih74` Sections 4.2 through 4.12 (measured at 70 codes across 10 families at current `HEAD`, correcting the 2026-10-25 backlog count of 58 non-`RUN-*` codes) and resolves or transfers all eight implementation choices in specification `76hik-sih74` Section 6.2:

- Child `29huc-saj30` (Order 01) implements `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents` (proposed) and binds `RUN-COMMIT-CONTENTS` in `agent_workflows/run_evidence.py::RUN_FINDING_CODES`. It retires the unbuilt `RUN-COMMIT-GATEWAY` row from specification `76hik-sih74` Section 4.2 and `agent_workflows/run_evidence.py` (following the `RUN-NO-PUSH` retirement precedent from executed plan `60baj-rag88`), bringing Section 4.2 to 11 of 11 bound and reachable `RUN-*` codes.
- Child `49qed-zoz47` (Order 02) builds the remaining unbuilt `SPEC-*` verification predicates for specification `76hik-sih74` Section 4.8: `agent_workflows/specs.py::check_spec_completeness` (proposed) for `SPEC-REVIEW-COMPLETE`, `agent_workflows/production_checks.py::spec_implementing_transition` (proposed) wired after `agent_workflows/runner_shared.py::commit_spec_transition_output` (`SPEC-IMPLEMENTING-TRANSITION`), and `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, and `spec_implemented_transition` (proposed) delegating to `agent_workflows/autoclose.py::evaluate_spec_autoclose` with structured code tags on `SpecCloseDecision` and wired through `agent_workflows/autoclose.py::close_spec_autoclose` for static reachability.
- Child `77zav-vaf49` (Order 03) runs after both `29huc-saj30` and `49qed-zoz47` reach `executed`. It expands `agent_workflows/run_evidence.py::IPD_EXEC_FINDING_CODES` from 3 to all 11 Section 4.6 rows, adds the unified `SPEC_76HIK_FINDING_CODES` registry and `validate_all_finding_tables` validator covering Sections 4.2 through 4.11 (58 `BOUND` and reachable, 11 `UNBOUND-BY-DEPENDENCY` citing durable owners, 1 retired, 0 `UNBOUND-UNBUILT`), files a post-2.0.0 backlog carrier for `IPD-REUSE-*`, amends specification `76hik-sih74` preamble, Sections 4.3 through 4.12, and Section 6.2, and runs whole-Set verification.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set findcodes children

- [ ] E-01 CONFIRM 29huc-saj30 REACHED executed
  - Depends on: none
  - Expected outcome: Child `29huc-saj30` ships `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents` (proposed), binds `RUN-COMMIT-CONTENTS` in `agent_workflows/run_evidence.py::RUN_FINDING_CODES`, retires `RUN-COMMIT-GATEWAY` from `agent_workflows/run_evidence.py` and specification `76hik-sih74` Section 4.2, updates the Section 4.2 tests (`tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`), adds `tests/test_run_commit_contents.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 49qed-zoz47 REACHED executed
  - Depends on: none
  - Expected outcome: Child `49qed-zoz47` ships `agent_workflows/specs.py::check_spec_completeness` (proposed), adds `spec_implementing_transition`, `spec_linked_plans`, `spec_child_outcomes`, `spec_implemented_evidence`, and `spec_implemented_transition` in `agent_workflows/production_checks.py`, wires `SPEC-IMPLEMENTING-TRANSITION` into `agent_workflows/runner_shared.py`, tags `SpecCloseDecision` diagnostics and wires all four implementing-to-implemented verifiers through `agent_workflows/autoclose.py::close_spec_autoclose`, adds `tests/test_spec_finding_codes.py`, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 77zav-vaf49 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `77zav-vaf49` expands `IPD_EXEC_FINDING_CODES` to 11 rows, adds `SPEC_76HIK_FINDING_CODES` and `validate_all_finding_tables` in `agent_workflows/run_evidence.py`, files a post-2.0.0 backlog carrier for `IPD-REUSE-*`, amends specification `76hik-sih74` Sections 4.3 through 4.12 and Section 6.2, updates `tests/test_ipd_exec_finding_codes.py`, adds `tests/test_all_finding_codes_registry.py`, passes whole-Set validation on combined `HEAD`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `29huc-saj30` | `20261229-findcodes-01-29huc-saj30-bind-run-commit-contents-and-retire-run-commit-gateway-in-sp.ipd.md` | Build `ipd_lifecycle.verify_run_commit_contents`, bind `RUN-COMMIT-CONTENTS`, retire `RUN-COMMIT-GATEWAY` in `run_evidence.py` and spec `76hik-sih74` 4.2, and update/add Section 4.2 tests. | none |
| 02 | `49qed-zoz47` | `20261229-findcodes-02-49qed-zoz47-implement-spec-review-complete-spec-implementing-transition.ipd.md` | Build `specs.check_spec_completeness`, wire `SPEC-IMPLEMENTING-TRANSITION`, add `SPEC-LINKED-PLANS` / `SPEC-CHILD-OUTCOMES` / `SPEC-IMPLEMENTED-*` verifiers over `autoclose.evaluate_spec_autoclose`, and add tests. | none |
| 03 | `77zav-vaf49` | `20261229-findcodes-03-77zav-vaf49-build-unified-spec-76hik-sih74-finding-code-registry-amend-s.ipd.md` | Expand `IPD_EXEC_FINDING_CODES` to 11 rows, add `SPEC_76HIK_FINDING_CODES` across Sections 4.2-4.11, file post-2.0.0 `IPD-REUSE-*` carrier, amend spec `76hik-sih74` 4.3-4.12 and 6.2, and run whole-Set verification. | `executed:29huc-saj30, executed:49qed-zoz47` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 29huc-saj30 (RUN-COMMIT-CONTENTS and RUN-COMMIT-GATEWAY)"] --> O3["Order 03: 77zav-vaf49 (Unified registry, spec 76hik-sih74 4.3-4.12 & 6.2, whole-Set verify)"]
    O2["Order 02: 49qed-zoz47 (SPEC-REVIEW-COMPLETE, SPEC-IMPLEMENTING-TRANSITION, SPEC-IMPLEMENTED-*)"] --> O3
    O3 --> Done{"All 3 children executed on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 93gan-dur25 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `RUN-COMMIT-CONTENTS` is bound to reachable `verify_run_commit_contents` (in `agent_workflows/ipd_lifecycle.py`) and `RUN-COMMIT-GATEWAY` is retired from `agent_workflows/run_evidence.py::RUN_FINDING_CODES` and specification `76hik-sih74` Section 4.2, leaving 11 of 11 `RUN-*` codes bound and reachable with passing transcription, abort-partition, reachability, and behavioral commit-contents tests. Owner: `29huc-saj30`.
- `SPEC-REVIEW-COMPLETE`, `SPEC-IMPLEMENTING-TRANSITION`, `SPEC-LINKED-PLANS`, `SPEC-CHILD-OUTCOMES`, `SPEC-IMPLEMENTED-EVIDENCE`, and `SPEC-IMPLEMENTED-TRANSITION` are backed by callable, reachable predicates in `agent_workflows/specs.py`, `agent_workflows/production_checks.py`, `agent_workflows/autoclose.py`, and `agent_workflows/runner_shared.py`, verified by `tests/test_spec_finding_codes.py` without breaking existing `implementing` spec dispatch tests. Owner: `49qed-zoz47`.
- Every one of the 69 surviving finding codes in specification `76hik-sih74` Sections 4.2 through 4.11 (after `RUN-COMMIT-GATEWAY` retirement) is registered in proposed `SPEC_76HIK_FINDING_CODES` (in `agent_workflows/run_evidence.py`) with exact spec-table transcription, 58 `BOUND` codes with verified reachable predicates, 11 `UNBOUND-BY-DEPENDENCY` codes naming live durable owners (`20pic-dex34`, `24qim-bev60`, and the newly filed `IPD-REUSE-*` carrier), and 0 `UNBOUND-UNBUILT` codes. Owner: `77zav-vaf49`.
- Specification `76hik-sih74` preamble, Sections 4.3 through 4.12, and all eight bullets of Section 6.2 accurately cite shipped enforcers, decisions, or live owners, and whole-Set verification (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, `aw sanitize --agent`) passes on combined `HEAD`. Owner: `77zav-vaf49`.

## Cross-IPD validation

- Orders 01 (`29huc-saj30`) and 02 (`49qed-zoz47`) declare strictly disjoint `scope_paths` (`ipd_lifecycle.py`, `run_evidence.py`, `76hik-sih74`, and Section 4.2 tests in `29huc-saj30` vs `specs.py`, `production_checks.py`, `autoclose.py`, `runner_shared.py`, and `tests/test_spec_finding_codes.py` in `49qed-zoz47`) so both execute safely in parallel in isolated worktrees. Owners: `29huc-saj30`, `49qed-zoz47`.
- Order 03 (`77zav-vaf49`) depends on both `executed:29huc-saj30` and `executed:49qed-zoz47` and validates the combined Set on merged `HEAD`: asserting every Section 4.2-4.11 code against specification `76hik-sih74` bytes, verifying reachability of every `BOUND` predicate (including the new predicates shipped by `29huc-saj30` and `49qed-zoz47`), verifying every Section 6.2 bullet has a recorded decision or live owner, and running full suite, type-check, repository check, citation check, and leak-sanitizer verification. Owner: `77zav-vaf49`.

## Deferred / out of scope (with reason)

- Tracked `.prompt.md` dispatch, the `## Run contract` parser, the repository check-recipe registry format (Section 6.2 bullet 3), prompt-contract placeholder rules (Section 6.2 bullet 7 prompt half), and the six Run-contract finding codes (`PROMPT-CONTRACT-PARSE`, `PROMPT-SOURCE-FROZEN`, `PROMPT-CHANGE-POLICY`, `PROMPT-EXPECTED-PATHS`, `PROMPT-CHECK-RECIPES`, `PROMPT-COMMIT-POLICY`): owned by blocked sibling backlog item `24qim-bev60` (deferred past release `2.0.0` via `Gate-Ref: 60zop-sep21`).
  - Carrier: 24qim-bev60
- Structured execution-record action receipts, artifact bindings, and evidence IDs required to promote `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` from `UNBOUND-BY-DEPENDENCY` to `BOUND`: owned by graduated backlog item `20pic-dex34` (graduated to Set `execrecord` implementing specification `34yef-mak44`, `Blocks-Release: next`).
  - Carrier: 20pic-dex34
- Reusable IPD frozen instance execution records and post-run byte-stability verification (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, `IPD-REUSE-NO-TERMINAL-MOVE`): zero reusable plans exist under `.aw/records/plans/reusable/`; child `77zav-vaf49` files a dedicated post-2.0.0 backlog carrier via `aw backlog new --apply` and cites its ID in Section 4.7 and `SPEC_76HIK_FINDING_CODES`.
  - Carrier: 75kef-gas64
- Host-level commit-gateway interception (`supports_commit_gateway` in `agent_workflows/host_sandbox_profile.py`) and host-level network push confinement (`23geg-reg69`, decided against on 2026-10-11): no host intercepts agent shell `git commit` command arguments (`argv`); `29huc-saj30` retires `RUN-COMMIT-GATEWAY` honestly following the `RUN-NO-PUSH` (`60baj-rag88`) precedent rather than faking a fail-open check.
  - Carrier-Declined: decided against per host_sandbox_profile.py declared-never-probed fail-closed contract and the 60baj-rag88 RUN-NO-PUSH retirement precedent; runner_shared.check_lane_hook_bypass remains the shipped post-hoc hook re-run detector.

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `findcodes` children `29huc-saj30`, `49qed-zoz47`, and `77zav-vaf49` and performs no direct code or specification edits.
- Under-scope: none. Every finding code across specification `76hik-sih74` Sections 4.2 through 4.12 and every implementation choice in Section 6.2 is assigned to a concrete child plan or a live durable carrier.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `29huc-saj30`: `tests/test_run_commit_contents.py`, `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, `tests/test_ipd_lifecycle_cli.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
- Child `49qed-zoz47`: `tests/test_spec_finding_codes.py`, `tests/test_specs_verbs.py`, `tests/test_spec_production.py`, `tests/test_implementing_spec_replan.py`, `tests/test_autoclose_engine.py`, `tests/test_autoclose_lifecycle_hooks.py`, `tests/test_autoclose_runner.py`, `tests/test_cutover_log_checkers.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
- Child `77zav-vaf49`: `tests/test_ipd_exec_finding_codes.py`, `tests/test_all_finding_codes_registry.py`, `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_abort_partition.py`, `tests/test_run_finding_reachability.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Each family disposition and Section 6.2 resolution follows existing maintainer rulings (`60baj-rag88`, `96ruh-tor56`, `51guk-gox88`, `72wad-nit19`, `23geg-reg69`, `24qim-bev60`, `20pic-dex34`) and shipped repository infrastructure (`autoclose.py`, `host_capability_registry.py`, `.aw/config/project.json`, `.github/workflows/tests.yml`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 29huc-saj30 --history` output confirming `29huc-saj30` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 49qed-zoz47 --history` output confirming `49qed-zoz47` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 77zav-vaf49 --history` output confirming `77zav-vaf49` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 93gan-dur25 --by-human --message ...`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: This orchestrator modifies no product files; its declared `scope_paths` covers only its own plan record. Do not expand scope casually; if coordination genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only the plan's own changed files via `aw commit 93gan-dur25 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Once all three child plans (`29huc-saj30`, `49qed-zoz47`, `77zav-vaf49`) reach `executed` on disk, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns orchestrator retirement via `ipd_lifecycle.retire_orchestrator` and a worker must not call `aw ipd finalize`; in a standalone session, run `aw ipd finalize 93gan-dur25 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
