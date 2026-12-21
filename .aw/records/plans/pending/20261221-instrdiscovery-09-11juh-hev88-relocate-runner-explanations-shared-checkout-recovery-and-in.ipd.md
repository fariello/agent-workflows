---
id: 11juh-hev88
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/11juh-hev88.jsonl; use `aw show 11juh-hev88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate runner explanations, shared-checkout recovery, and integration-lock detail

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate detailed runner guarantees, orchestrator retirement refusals, coverage-gate mechanics, failed raw-commit index recovery, and integration-lock protocol rationale out of `agent_workflows/engine.py::agents_pointer_prose` into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, while keeping immediately visible concurrent-work protections (`aw commit`, preserving unrelated edits, `aw integration-lock` for manual merges to `main`, and consulting `aw host capabilities` / `aw oc run --help`) in `AGENTS.md` (backlog `40web-nos22` R2, R3, A2, A3). Synchronize `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_authoring_coverage_guidance.py`, and `tests/test_walktest_offline.py` in the same change.

```mermaid
flowchart LR
    A["AGENTS.md concise concurrency, commit, lock, and runner trigger"] --> B[".aw/system/workflows/exec-set/exec-set.md (runner guarantees, retirement refusals, coverage gate)"]
    A --> C[".aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md (shared-checkout index recovery, aw integration-lock protocol)"]
    B --> D["tests/test_authoring_coverage_guidance.py and tests/test_walktest_offline.py"]
    C --> D
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Relocate runner, recovery, and lock details into shipped workflows

- [ ] E-01 Move detailed runner, orchestrator-retirement, shared-checkout recovery, and integration-lock prose into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`.
  1. Consult `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) for every obligation owned by `11juh-hev88` from `The runners own ordering, isolation, and orchestrators` (5,936 bytes), `Shared checkout: you are not alone in this repo` (1,878 bytes), and `Before you publish to main by hand, hold the integration lock` (2,474 bytes).
  2. In `.aw/system/workflows/exec-set/exec-set.md`, add a dedicated section covering: (a) runner runtime guarantees (dependency-depth queue sorting, dispatch-time dependency re-checks, isolated worktrees by default, and automatic zero-turn orchestrator retirement once every child is terminal); (b) deliberate retirement refusals (unauthored rows, zero children, non-terminal children, transition refusal); (c) the orchestrator coverage gate (pre-run and pre-retirement model probe, durable refusal in `aw runs` quoting uncovered passages, adding a child rather than deleting parent checklist rows, `--allow-uncovered-orchestrator-work`, and outage warning behavior); and (d) legitimate reasons to warn a human about an unattended queue versus non-issues (file overlap, queue order, Order-0 placement).
  3. In `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, add the detailed shared-checkout recovery and manual-publish lock protocol: `git diff --cached --name-only` verification and `git restore --staged <path>` recovery after any failed raw commit (never bare `git reset` or `git stash`), mutating pre-commit hook re-staging, `aw commit` snapshot/retry semantics, and wrapping manual merges to `main` in `aw integration-lock -- git merge --ff-only <branch>` with tip re-read inside the lock.
  - Depends on: none
  - Expected outcome: Both `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` preserve every runner, coverage-gate, shared-checkout, and integration-lock rule in full.
  - Execution state: pending

### Task group 2: Shorten runner and concurrency subsections in engine.py and regenerate AGENTS.md

- [ ] E-02 Shorten the three runner, shared-checkout, and integration-lock subsections in `agent_workflows/engine.py::agents_pointer_prose`, then run `python3 -m tools.regen_agents_block`.
  1. Replace the 10,288 baseline bytes across these three subsections with concise, immediately visible protections and triggers: (a) **Concurrent work and commits:** other workers may share this checkout; never revert, stage, commit, discard, or clean up changes you did not create; always commit only your changed paths via `aw commit <plan> -- <paths>` (or `aw commit --no-plan -m "<msg>" -- <paths>`); if a file is changing under you, stop and report; for manual merges to `main`, wrap the whole publish in `aw integration-lock -- git merge --ff-only <branch>` (see `{workflows_dir}/ipd-lifecycle/ipd-lifecycle.md` for recovery details); (b) **Unattended runs and Sets:** consult `aw host capabilities` and `aw oc run --help` (and `{workflows_dir}/exec-set/exec-set.md`) before warning about unattended queues; runners own dependency ordering, isolated worktrees, and orchestrator retirement, so do not flag file overlap or Order-0 placement as runtime hazards.
  2. Keep layout-parameterized `{workflows_dir}` paths valid for both `aw` and `legacy` layouts and keep zero AW-only tokens or em/en dashes.
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` in the same change.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose` shrinks by at least 8,500 UTF-8 bytes across these three subsections while keeping every concurrent-work, `aw commit`, and `aw integration-lock` protection immediately visible in `AGENTS.md`.
  - Execution state: pending

### Task group 3: Update tests and verify W4 and W5 reachability

- [ ] E-03 Update `tests/test_authoring_coverage_guidance.py` and `tests/test_walktest_offline.py` to assert the relocated runner/coverage-gate rules at their shipped destination and verify W4 and W5 triggers.
  1. In `tests/test_authoring_coverage_guidance.py`, update `AgentsPointerProseGuidanceTests` so the detailed `"may RETIRE"` and `"The refusal QUOTES each uncovered passage."` assertions verify the installed `exec-set/exec-set.md` workflow body (while asserting that `engine.agents_pointer_prose` routes unattended-queue and orchestrator-retirement questions to `exec-set/exec-set.md` and `aw host capabilities` and never contains `"The verdict is CACHED"`).
  2. In `tests/test_walktest_offline.py`, add live-generator checks confirming W4 (continue interrupted set -> `exec-set.md`) and W5 (commit your change preserving unrelated edit -> `aw commit` + shared-checkout protection directly in `AGENTS.md`) resolve cleanly in both `aw` and `legacy` layouts.
  3. Run `tests/test_authoring_coverage_guidance.py`, `tests/test_walktest_offline.py`, `tests/test_agents_section_records.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-02
  - Expected outcome: All targeted tests, `mypy`, bare `pytest`, and `aw check` pass with zero regressions and measured byte savings recorded.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Always run `python3 -m tools.regen_agents_block` after editing `agent_workflows/engine.py::agents_pointer_prose`.
- Keep all relocated procedural details under `.aw/system/workflows/` so they ship inside the wheel and resolve under both `.aw/system/workflows/` (`aw`) and `.agents/workflows/` (`legacy`).
- Commit through `aw commit 11juh-hev88 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `The runners own ordering, isolation, and orchestrators` (5,936 bytes), `Shared checkout` (1,878 bytes), and `Before you publish to main by hand, hold the integration lock` (2,474 bytes) total 10,288 UTF-8 bytes in `agents_pointer_prose`. | `agent_workflows/engine.py::agents_pointer_prose` | This single family accounts for 30 percent of `aw:pointer`; relocating historical incident stories (`2026-09-08`, `2026-09-22`) and detailed recovery procedures saves over 8.5 KiB while preserving immediate concurrency protections. |
| F-02 | `tests/test_authoring_coverage_guidance.py` pins the `"may RETIRE"` and `"The refusal QUOTES each uncovered passage."` clauses in `agents_pointer_prose`. | `tests/test_authoring_coverage_guidance.py::AgentsPointerProseGuidanceTests` | Updating that test to assert the trigger in `agents_pointer_prose` and the full clauses in installed `exec-set/exec-set.md` preserves behavioral coverage without keeping 6 KiB of runner prose in `AGENTS.md`. |

## Proposed changes (ordered, validatable)

1. Relocate detailed runner, retirement-refusal, coverage-gate, shared-checkout recovery, and integration-lock protocol prose into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (E-01).
2. Shorten the three subsections in `agent_workflows/engine.py::agents_pointer_prose` and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-02).
3. Update `tests/test_authoring_coverage_guidance.py` and extend `tests/test_walktest_offline.py` for W4 and W5 reachability (E-03).

## Deferred / out of scope (with reason)

- Deduplicating `askme`, tightening `Agent execution contract`, and asserting the final 8 KiB managed-block budget is owned by Order 10 (`44zaw-pav94`).
  - Carrier: 44zaw-pav94

## Scope check

- Over-scope: none. Only the three runner/concurrency subsections, their two shipped workflow destinations, regenerated `AGENTS.md` / `managed-sections.json`, and directly affected tests are edited.
- Under-scope: none for runner and concurrency relocation.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_walktest_offline.py tests/test_agents_section_records.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

Updates `.aw/system/workflows/exec-set/exec-set.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01, E-02).

## Open questions

None open. Relocated obligations and destinations are specified in `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff --stat` and relevant excerpts in `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` confirming every `11juh-hev88` obligation from `rule_inventory.json` is preserved.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste before/after UTF-8 byte counts of `engine.agents_managed_block("aw")` and `engine.agents_pointer_prose("aw")` confirming >= 8,500 bytes removed, plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_walktest_offline.py tests/test_agents_section_records.py -v`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 11juh-hev88 -- <paths>` and finalize via `aw ipd finalize 11juh-hev88`.
