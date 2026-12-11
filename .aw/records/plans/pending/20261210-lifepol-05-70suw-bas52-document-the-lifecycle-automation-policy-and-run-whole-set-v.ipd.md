---
id: 70suw-bas52
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/70suw-bas52.jsonl; use `aw show 70suw-bas52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Document the lifecycle automation policy and run whole-Set validation for spec 96neb-muh63

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the shipped lifecycle automation policy surface, configuration format, directional CLI overrides, contract-closed transitions, and automated distinguishability guarantees in `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md`, and run whole-Set validation verifying all 14 acceptance criteria of approved specification `96neb-muh63` across combined Set `lifepol`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: User-facing documentation and CHANGELOG sync

- [ ] E-01 Update `docs/artifact-lifecycles.md` to document the `lifecycle_automation_policy` configuration in `.aw/config/project.json`, the `(artifact-type, transition)` pair-key grammar, the permissive default vs explicit contract-closed wildcard set (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), POLICY vs INVARIANT conditions, directional CLI overrides (`--policy-allow` / `--policy-deny`), and automated distinguishability (`96neb-muh63` Sections 4-8).
  1. Add a concise section in `docs/artifact-lifecycles.md` explaining `.aw/config/project.json` `lifecycle_automation_policy`, its pair-key syntax (`<type>:<old>-><new>`), why malformed entries fail as configuration errors (contrasting with `review_findings_gate`), which conditions are configurable POLICY vs non-negotiable INVARIANT, and the three contract-closed wildcard transitions that no override can open.
  2. Include a Mermaid `flowchart TD` illustrating the three-way verdict (`PERMIT`, `PERMIT_WITH_ATTESTATION`, `REFUSE` contract-closed vs policy-closed) using the exact same terms as the prose (`technical-writing.md` requirement 12).
  3. Write with zero em or en dashes (`AGENTS.md` execution contract).
  - Depends on: none
  - Expected outcome: `docs/artifact-lifecycles.md` accurately documents the shipped lifecycle automation policy with a matching Mermaid diagram and zero em or en dashes.
  - Execution state: pending

- [ ] E-02 Update `docs/cli-output-contract.md` and `.aw/records/plans/README.md` to document the `--policy-allow` / `--policy-deny` flags, `contract-closed` vs `policy-closed` refusal messages, malformed-policy `aw check` diagnostics, and how automated advances remain distinguishable (`auto-approved`, automated actor string, recorded loosening overrides) (`96neb-muh63` Sections 5.3, 5.4, 6.1-6.4, 8.3).
  1. In `docs/cli-output-contract.md`, document `--policy-allow` (loosening, recorded in workflow-history actor only when effective) and `--policy-deny` (tightening, never recorded) on `aw set`, `aw ipd set`, `aw specs set`, `aw backlog set`, and `aw ipd finalize`, plus the explicit distinction between `contract-closed` and `policy-closed` refusal messages and malformed-config errors.
  2. In `.aw/records/plans/README.md`, align the `auto-approved` and approval-gate notes with the shipped `lifecycle_automation_policy` surface while preserving D65 and human-approval rules.
  3. Write with zero em or en dashes in both files.
  - Depends on: E-01
  - Expected outcome: `docs/cli-output-contract.md` and `.aw/records/plans/README.md` reflect the shipped CLI flags, refusal wording, and distinguishability contract with zero em or en dashes.
  - Execution state: pending

- [ ] E-03 Add a `- Added:` entry under the pending release section of `CHANGELOG.md` summarizing the lifecycle automation policy, single shared predicate and transition performer, directional CLI overrides, and automated-transition inventory gate, with zero em or en dashes.
  1. Inspect the top unreleased/pending heading of `CHANGELOG.md` and insert one concise `- Added:` bullet matching house changelog style.
  2. Verify zero em or en dashes in the new text.
  - Depends on: E-02
  - Expected outcome: `CHANGELOG.md` records the feature cleanly under the pending release heading with zero em or en dashes.
  - Execution state: pending

### Task group 2: Whole-Set validation across all 14 criteria and scoped commit

- [ ] E-04 Run whole-Set validation across the combined Set `lifepol` verifying all 14 acceptance criteria of `96neb-muh63` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and this plan) (`96neb-muh63` Section 9 Criteria 1-14).
  1. Run all lifecycle-policy and conformance test suites: `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py`.
  2. Run `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`.
  3. Run a dash scan over all four edited documentation files (`docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`) confirming zero em dashes (U+2014) or en dashes (U+2013) were introduced.
  4. Do NOT alter spec `96neb-muh63`'s status (per `96neb-muh63` Section 6.4, `spec:*->implemented` is contract-closed for automated actors); record the exact maintainer `aw specs set implemented 96neb-muh63 --evidence ...` command in `V-04` for human completion.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Every lifecycle-policy test suite, CLI conformance suite, mypy, bare full pytest, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and documentation dash check passes cleanly.
  - Execution state: pending

- [ ] E-05 Commit only modified files in declared `scope_paths` (plus this plan) using `aw commit 70suw-bas52 -- <paths>`.
  1. Verify `git diff --name-only` contains only the four declared documentation files and this plan.
  2. Run `aw commit 70suw-bas52 -- docs/artifact-lifecycles.md docs/cli-output-contract.md .aw/records/plans/README.md CHANGELOG.md .aw/records/plans/pending/20261210-lifepol-05-70suw-bas52-document-the-lifecycle-automation-policy-and-run-whole-set-v.ipd.md`.
  - Depends on: E-04
  - Expected outcome: A single path-scoped commit lands in the lane worktree with zero unintended files staged.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `docs/artifact-lifecycles.md` documents `auto-approved` and `review_findings_gate.block_at`; `docs/cli-output-contract.md` documents status-filter behavior for `approved` vs `auto-approved` and CLI refusal conventions; `.aw/records/plans/README.md` documents D65's `auto-approved` rule.
- User-facing documentation (`docs/`, `.aw/records/plans/README.md`, `CHANGELOG.md`) must contain zero em or en dashes (`AGENTS.md` execution contract, `GEMINI.md` Rule 3).
- `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4), so this plan does not modify `.aw/records/specs/approved/20260920-lifecyclepol-01-96neb-muh63-lifecycle-automation-policy.spec.md` or transition `96neb-muh63` to `implemented`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md` | None of the user-facing lifecycle docs yet describe `lifecycle_automation_policy`, `--policy-allow` / `--policy-deny`, `contract-closed` vs `policy-closed` refusals, or the inventory-policing contract. |
| F-02 | `96neb-muh63` Section 9 Criteria 1-14 | Whole-Set validation must run after children `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, and `54rus-hug83` have all landed so every criterion is verified on the combined codebase. |

## Proposed changes (ordered, validatable)

1. `E-01`: Document `lifecycle_automation_policy` configuration, pair-key grammar, POLICY vs INVARIANT split, contract-closed set, overrides, and verdict flowchart in `docs/artifact-lifecycles.md`.
2. `E-02`: Document CLI override flags, refusal wording, and distinguishability guarantees in `docs/cli-output-contract.md` and `.aw/records/plans/README.md`.
3. `E-03`: Record the feature under the pending release section of `CHANGELOG.md`.
4. `E-04`: Run whole-Set validation (all policy and conformance pytest suites, `mypy agent_workflows`, bare `pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and zero-dash verification).
5. `E-05`: Commit declared documentation files path-scoped via `aw commit 70suw-bas52 -- <paths>`.

```mermaid
flowchart LR
    D1["E-01: docs/artifact-lifecycles.md<br/>(policy config, pair keys, diagram)"] --> D2["E-02: docs/cli-output-contract.md<br/>& .aw/records/plans/README.md"]
    D2 --> D3["E-03: CHANGELOG.md<br/>(pending release entry)"]
    D3 --> V["E-04: Whole-Set validation<br/>(all 14 criteria, mypy, pytest, checks)"]
    V --> C["E-05: Scoped aw commit"]
```

## Deferred / out of scope (with reason)

- Transitioning specification `96neb-muh63` to `implemented`: `spec:*->implemented` is contract-closed for automated actors (`96neb-muh63` Section 6.4) and requires maintainer review with cited executed-Set evidence.
  - Carrier-Declined: maintainer-only transition per `96neb-muh63` Section 6.4 and `attention_contract.TRANSITION_AUTHORITY`.

## Scope check

- Over-scope: none. Only the four documentation/changelog files are edited; no production code or spec files are modified.
- Under-scope: none. All user-facing documentation updates and whole-Set verification across Criteria 1-14 are covered here.

## Required tests / validation

- `python3 -m pytest tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_transition_authority_extension.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_cli_overrides.py tests/test_lifecycle_policy_full_auto.py tests/test_lifecycle_policy_automated_advances.py tests/test_lifecycle_policy_inventory.py tests/test_command_surface_declarations.py tests/test_usage_refusal_agent_record.py tests/test_exit_contract_conformance.py tests/test_orchestrator_retirement.py` (`V-04`).
- `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, `aw sanitize --agent`, and em/en dash scan over edited docs (`V-01` through `V-05`).

## Spec / documentation sync

- Synchronizes `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, and `CHANGELOG.md` with the implementation shipped by `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, and `54rus-hug83`.

## Open questions

None open on this plan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff docs/artifact-lifecycles.md` confirming the `lifecycle_automation_policy` section, Mermaid verdict flowchart, contract-closed table, and POLICY vs INVARIANT summary match the shipped code, plus a Python check showing 0 em/en dashes (`\u2014`, `\u2013`) in added lines.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff docs/cli-output-contract.md .aw/records/plans/README.md` confirming `--policy-allow` / `--policy-deny`, `contract-closed` vs `policy-closed` refusal outputs, malformed-config diagnostics, and distinguishability rules are documented, plus a Python check showing 0 em/en dashes in added lines.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff CHANGELOG.md` confirming the new `- Added:` bullet under the pending release section with 0 em/en dashes.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste actual command outputs and exit codes for: (1) the combined 12-file lifecycle-policy and conformance pytest command (0 failures, proving `96neb-muh63` Criteria 1-14), (2) `python3 -m mypy agent_workflows` (exit 0), (3) bare `python3 -m pytest` (0 failures), (4) `aw specs check` (exit 0), `aw attention --check` (exit 0), `aw check all --agent` (exit 0, 0 error/warning findings), and `aw sanitize --agent` (clean), and (5) the exact `aw specs set implemented 96neb-muh63 --evidence ...` command ready for maintainer execution. Code path: combined implementation across `31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, and docs in E-01..E-03.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git show --stat HEAD` confirming only `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md`, and this plan were committed via `aw commit 70suw-bas52 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after `54rus-hug83` reaches `executed`. Before beginning work, run `aw ipd begin 70suw-bas52 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/70suw-bas52.jsonl`, inspected with `aw show 70suw-bas52`): `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/plans/README.md`, `CHANGELOG.md` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim tests pass without running them. Commit only scoped changes with `aw commit 70suw-bas52 -- <paths>`; never push. Finalize only through `aw ipd finalize 70suw-bas52 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
