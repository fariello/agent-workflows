---
id: 86jey-zop17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/86jey-zop17.jsonl; use `aw show 86jey-zop17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate plan-authoring, backlog-graduation, and orchestrator-coverage detail

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate detailed backlog-graduation, IPD-authoring, attestation-anti-forgery, orchestrator-checklist, and spec-amendment prose out of `agent_workflows/engine.py::agents_pointer_prose` into `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` while keeping crisp triggers, non-negotiable approval and attestation boundaries, and direct procedure links immediately visible in `AGENTS.md` (backlog `40web-nos22` R2, R3, A2, A3). Synchronize `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_authoring_coverage_guidance.py`, and `tests/test_walktest_offline.py` in the same change.

```mermaid
flowchart LR
    A["AGENTS.md concise plan/backlog trigger and prohibition"] --> B[".aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md (authoritative execution, attestation, coverage, spec-amendment rules)"]
    A --> C[".aw/system/workflows/templates/plans-README.md (authoring, scaffold, backlog graduation, Set checklist rules)"]
    B --> D["tests/test_authoring_coverage_guidance.py and tests/test_walktest_offline.py"]
    C --> D
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Relocate detailed plan and graduation rules into shipped destinations

- [ ] E-01 Move detailed plan-authoring, backlog-graduation, attestation, orchestrator-ownership, and spec-amendment obligations into `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md`.
  1. Consult `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) for every obligation owned by `86jey-zop17` from `Acting on a backlog item (graduate / implement / execute)` (1,642 bytes) and `Authoring and executing IPDs` (5,766 bytes).
  2. In `.aw/system/workflows/templates/plans-README.md`, ensure complete, authoritative coverage of: (a) the five-step backlog graduation contract (spec approval attestation, review-ready `to-review` plans with `E-*`/`V-*` bijection, `--from-backlog` / `--blocks-release` inheritance, resolving blocking open questions from repo evidence, and setting `graduated` rather than `done` only after every plan is `to-review`+, lints, and orchestrators pass `aw ipd coverage <id6>`); (b) the orchestrator checklist rule (an orchestrator holds `CONFIRM <child-id6> REACHED <status>` rows and no childless work; add a child rather than deleting parent items); and (c) spec amendment rules (declare every edited `.spec.md` in `Scope-Paths` and explain why in `Spec / documentation sync`).
  3. In `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, ensure complete, authoritative coverage of: (a) tool-owned authoring (`aw ipd scaffold`, `aw ipd sync`, `aw ipd lint`), (b) the anti-forgery attestation contract (never write `readiness` via hand-editing `.aw/records/meta/<id6>.jsonl`, never forge `approval`, `Observed evidence`, or `Execution state: performed`), and (c) the completion gate requiring `aw ipd lint --phase pre-transition` and pasted validation evidence before claiming done or moving to `executed/`.
  - Depends on: none
  - Expected outcome: Both `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` carry every relocated detail cleanly in both `aw` and `legacy` installs with zero loss of obligation strength.
  - Execution state: pending

### Task group 2: Shorten plan/backlog subsections in engine.py and regenerate AGENTS.md

- [ ] E-02 Replace the verbose `Acting on a backlog item` and `Authoring and executing IPDs` prose in `agent_workflows/engine.py::agents_pointer_prose` with concise triggers and hard prohibitions, then run `python3 -m tools.regen_agents_block`.
  1. Retain immediately visible prohibitions and positive commands in `agents_pointer_prose`: (a) when graduating/authoring plans or specs from a backlog item, use `aw ipd scaffold --from-backlog <id6>`, write review-ready `to-review` plans with `aw ipd sync` and `aw ipd lint`, run `aw ipd coverage <id6>` on orchestrators, set `graduated` (not `done`), and read `{plans_dir}/README.md` before drafting; (b) before executing or transitioning a plan, follow `{workflows_dir}/ipd-lifecycle/ipd-lifecycle.md` (never forge `readiness`, human `approval`, `Observed evidence`, or `performed` state; put all Set work in child plans; declare any `.spec.md` edits in `Scope-Paths`).
  2. Preserve layout-parameterized paths (`{workflows_dir}`, `{plans_dir}`) for both `aw` and `legacy` layouts and keep zero AW-only tokens or em/en dashes.
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` in the same change.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose` shrinks by at least 6,000 UTF-8 bytes across these two subsections while keeping every approval, attestation, graduation, and orchestrator trigger visible in `AGENTS.md`, and `AGENTS.md` / `.aw/system/managed-sections.json` stay in sync.
  - Execution state: pending

### Task group 3: Update delivery tests and verify W2, W8, and W10 offline reachability

- [ ] E-03 Update `tests/test_authoring_coverage_guidance.py` and `tests/test_walktest_offline.py` to verify both the compact entry triggers and the relocated authoritative rules across both layouts.
  1. In `tests/test_authoring_coverage_guidance.py`, update `AgentsPointerProseGuidanceTests` and `FreshInstallManagedBlockTests` so they assert: (a) the concise `aw ipd coverage <id6>` and `graduated` precondition trigger remains in `engine.agents_pointer_prose` and installed `AGENTS.md` for both `aw` and `legacy` layouts (and the retired `"The verdict is CACHED"` phrase remains absent), and (b) the full precondition and orchestrator-coverage rules are present in the installed `plans-README.md` / `ipd-lifecycle.md` (preserving existing assertions on the runner-explanation subsection until Order 09 `11juh-hev88` relocates it).
  2. In `tests/test_walktest_offline.py`, add live-generator checks confirming W2 (plan review trigger + role boundary), W8 (broken procedure detection), and W10 (backlog-to-plan trigger + link to `plans-README.md` / `ipd-lifecycle.md`) resolve cleanly in both `aw` and `legacy` layouts.
  3. Run `tests/test_authoring_coverage_guidance.py`, `tests/test_walktest_offline.py`, `tests/test_agents_section_records.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-02
  - Expected outcome: Every updated test, `mypy`, bare `pytest`, and `aw check` pass with zero regressions and measured byte savings recorded.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_authoring_coverage_guidance.py` currently asserts specific substrings in `engine.agents_pointer_prose` for both `Acting on a backlog item` (handled here) and `The runners own ordering, isolation, and orchestrators` (handled in Order 09 `11juh-hev88`). Leave the runner-subsection assertions intact in this plan so `11juh-hev88` relocates them cleanly.
- Always run `python3 -m tools.regen_agents_block` after editing `engine.py`.
- Commit through `aw commit 86jey-zop17 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `Acting on a backlog item` (1,642 bytes) and `Authoring and executing IPDs` (5,766 bytes) total 7,408 UTF-8 bytes in `agents_pointer_prose`. | `agent_workflows/engine.py::agents_pointer_prose` | Relocating procedural detail and historical defect stories (`2026-09-06`, `'46 of 130'`, `23cok-mih99`) to `plans-README.md` and `ipd-lifecycle.md` saves over 6 KiB while keeping approval and anti-forgery guards visible at startup. |
| F-02 | `.aw/system/workflows/templates/plans-README.md` is installed into target repos for both `aw` (`.aw/records/plans/README.md`) and `legacy` (`.agents/plans/README.md`) layouts. | `agent_workflows/engine.py`, `.aw/system/workflows/templates/plans-README.md` | Placing relocated authoring and graduation rules in `templates/plans-README.md` guarantees clean delivery in both layouts and packaged wheels. |

## Proposed changes (ordered, validatable)

1. Relocate full backlog-graduation, attestation, orchestrator-checklist, and spec-amendment rules into `.aw/system/workflows/templates/plans-README.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (E-01).
2. Shorten `Acting on a backlog item` and `Authoring and executing IPDs` in `agent_workflows/engine.py::agents_pointer_prose` and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-02).
3. Update `tests/test_authoring_coverage_guidance.py` and extend `tests/test_walktest_offline.py` for W2, W8, and W10 reachability (E-03).

## Deferred / out of scope (with reason)

- Relocating `The runners own ordering, isolation, and orchestrators`, `Shared checkout`, and `integration-lock` prose is owned by Order 09 (`11juh-hev88`).
  - Carrier: 11juh-hev88
- Deduplicating `askme` and asserting the final 8 KiB managed-block budget is owned by Order 10 (`44zaw-pav94`).
  - Carrier: 44zaw-pav94

## Scope check

- Over-scope: none. Only the plan/backlog subsections, their two shipped destinations, regenerated `AGENTS.md` / `managed-sections.json`, and directly affected tests are modified.
- Under-scope: none for plan-authoring and backlog-graduation relocation.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_walktest_offline.py tests/test_agents_section_records.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

Updates `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/templates/plans-README.md`, `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01, E-02).

## Open questions

None open. Relocated obligations and destinations are specified in `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff --stat` and key relocated sections in `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` confirming every `86jey-zop17` rule from `rule_inventory.json` is preserved.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste before/after UTF-8 byte counts of `engine.agents_managed_block("aw")` and `engine.agents_pointer_prose("aw")` confirming >= 6,000 bytes removed, plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_walktest_offline.py tests/test_agents_section_records.py -v`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 86jey-zop17 -- <paths>` and finalize via `aw ipd finalize 86jey-zop17`.
