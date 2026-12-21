---
id: 35qif-yar39
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/35qif-yar39.jsonl; use `aw show 35qif-yar39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire deterministic auto-closeout into managed runners, update AGENTS.md and docs, and validate Set autoclose

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire deterministic zero-agent backlog and specification auto-closeout into `agent_workflows/runner_shared.py` across every managed runner landing path (isolated lane merge, non-isolated execution, stranded lane reintegration, retired lane integration, and Set orchestrator retirement) while preserving split-tree (`main` vs lane) isolation and zero agent turns (backlog `24nub-wum69`). Update `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` so documentation aligns with deterministic tool-owned spec and backlog closeout, add runner behavioral tests in `tests/test_autoclose_runner.py`, and run whole-Set validation.

```mermaid
flowchart TD
    A["Managed runner completes plan (isolated merge, non-isolated finalize, reintegration, retired lane, or orchestrator retirement)"] --> B["driver_finalize passes --no-auto-close; dispatch_orchestrator_item passes auto_close=False"]
    B --> C["Preserve in-lane process_backlog_close for from_backlog items before merge"]
    C --> D["After landing on main (or in coordinator worktree), run runner_shared.process_autoclose"]
    D --> E{"Eligible parent specs (from_spec or graduated_to)?"}
    E -->|Yes| F["Advance spec implementing -> implemented (or approved -> implementing -> implemented) via coordinator worktree and record spec-implemented event"]
    E -->|No| G["Leave spec active and record spec-left-open diagnostic event"]
    F --> H{"Remaining eligible parent backlog items (graduated_to, replaced retired carriers, or mixed spec->backlog cascade)?"}
    G --> H
    H -->|Yes| I["Close backlog item to done via coordinator worktree and record backlog-item-closed event"]
    H -->|No| J["Leave backlog active and record diagnostic"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire deterministic auto-closeout into `agent_workflows/runner_shared.py`

- [ ] E-01 Suppress in-lane double-closeout in `runner_shared.driver_finalize` and `runner_shared.dispatch_orchestrator_item`, and add `process_autoclose` / `perform_coordinator_autoclose` in `agent_workflows/runner_shared.py`.
  1. In `runner_shared.driver_finalize`, append `"--no-auto-close"` to `extra_args` so finalizing a plan inside an isolated lane never evaluates sibling carriers against a stale lane snapshot or runs twice alongside the runner's main-side closeout pass.
  2. In `runner_shared.dispatch_orchestrator_item`, pass `auto_close=False` to `ipd_lifecycle.retire_orchestrator` so the runner owns both backlog and spec closeout reporting and event logging in one place.
  3. Add `process_autoclose(run_dir, state, item, *, plan_path=None, host_label=...)` in `agent_workflows/runner_shared.py` delegating to `autoclose.run_autoclose_for_plan(..., commit_mode="worktree")` (or direct external-records write when `_is_companion_records_context` is active, mirroring `perform_coordinator_backlog_close`):
     - Discover parent specs (`from_spec` and `graduated_to`) and any parent backlog items not already closed by `process_backlog_close` (including `graduated_to`-linked backlog items, replaced-retired-carrier backlog items, and mixed-carrier backlog items unblocked once a parent spec closes to `implemented`).
     - Record structured `item["spec_close"]` / `item["spec_closes"]` and merge any newly closed backlog results into `item["backlog_close"]` / `item["backlog_closes"]` without overwriting an already-successful in-lane `backlog_close` record.
     - Append `spec-implemented`, `spec-left-open`, `backlog-item-closed`, or `backlog-item-left-open` events to `run_dir / "events.jsonl"` and print concise status lines (never raising an uncaught exception into the run loop).
  - Depends on: none
  - Expected outcome: `runner_shared.py` routes runner-side spec closeout and extended backlog closeout through `autoclose.run_autoclose_for_plan` using coordinator-worktree commits without dirtying the shared checkout mid-run and without breaking existing `process_backlog_close` / `evaluate_backlog_close` / `backlog_item_already_complete` contracts.
  - Execution state: pending

- [ ] E-02 Invoke `process_autoclose` at every runner landing point in `agent_workflows/runner_shared.py`.
  1. Wire `process_autoclose` after landing in:
     - `execute_item_core` (after isolated lane merge succeeds and `item["status"] = "executed"`, AND on the non-isolated `disposition == "executed"` path);
     - `dispatch_orchestrator_item` (after `retire_orchestrator` succeeds with `exit_code == 0`);
     - `record_reintegrated_item` (after stranded-lane reintegration lands);
     - `integrate_retired_lane` (after a retired lane lands on `main`).
  2. Preserve all existing `process_backlog_close` in-lane behavior and `wrote_in == "lane"` assertions for `from_backlog` items on isolated turns so `tests/test_runner_backlog_close_behavior.py`, `tests/test_backlog_already_complete.py`, and `tests/test_runner_delegation_and_host_independence.py` remain green.
  3. Confirm that `runners/oc.py`, `runners/agy.py`, `runners/codex.py`, and `runners/kiro.py` inherit the shared behavior automatically through `runner_shared` without needing duplicate host logic.
  - Depends on: E-01
  - Expected outcome: Every managed runner landing path deterministically closes eligible parent specs and backlog items with zero LLM or agent turns, records run events, and leaves ineligible parents untouched with concise diagnostics.
  - Execution state: pending

### Task group 2: Align `AGENTS.md`, managed section hashes, and documentation

- [ ] E-03 Update `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json` so the spec-closeout ownership rule aligns with deterministic tool-owned closeout.
  1. In `agent_workflows/engine.py` (the managed `AGENTS.md#aw:pointer` section generator, "What needs attention (cross-tree view)"), replace the stale clause stating agents "may NOT set `implemented` (needs cited evidence via `--evidence`)" with accurate wording explaining that managed worker agents still may not set `implemented` directly (C-8 worker-role invariant), while `aw` deterministically advances completed specs (`approved -> implementing -> implemented` / `implementing -> implemented`) and completed backlog items (`open`/`graduated -> done`) with cited executed-IPD evidence when their final linked plan or orchestrator finishes, governed by `lifecycle_automation_policy` (`C-7`).
  2. Synchronize `AGENTS.md` and `.aw/system/managed-sections.json` so `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` passes cleanly.
  3. Ensure zero em dashes or en dashes appear in user-facing prose (`agent_workflows/docs_check.py`).
  - Depends on: E-02
  - Expected outcome: `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json` agree identically and `tests/test_agents_section_records.py` passes.
  - Execution state: pending

- [ ] E-04 Update `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` to document deterministic tool-owned backlog and spec auto-closeout and the updated `CONTRACT_CLOSED_TRANSITIONS` table.
  1. In `docs/artifact-lifecycles.md`: update rule 7, the spec `-> implemented` table row, the `CONTRACT_CLOSED_TRANSITIONS` table (now `ipd:*->approved` and `spec:*->approved`), and the `C-7` row to document deterministic tool-owned backlog and spec auto-closeout (`from_backlog`, `from_spec`, `graduated_to`, `--no-auto-close`, C-7 policy control, and C-8 worker-role refusal).
  2. In `docs/cli-output-contract.md`: update the `contract-closed` transition list to `ipd:*->approved` and `spec:*->approved` (removing `spec:*->implemented`).
  3. In `.aw/records/specs/README.md`: update the `-> implemented` ownership bullet to state that `aw` automatically advances completed specs to `implemented` with cited executed-IPD evidence when their final linked plan or orchestrator finishes, while managed workers remain barred from setting `implemented` directly.
  4. Verify zero em dashes or en dashes in all modified docs (`python3 -m pytest -o addopts="" tests/test_docs_check.py` or `aw check docs` if present).
  - Depends on: E-03
  - Expected outcome: All user-facing docs and READMEs agree with the shipped code and specification `96neb-muh63`, with zero em/en dashes and zero doc-check failures.
  - Execution state: pending

### Task group 3: Add runner behavioral tests and execute whole-Set validation

- [ ] E-05 Create `tests/test_autoclose_runner.py` and run whole-Set validation across all acceptance criteria of backlog `24nub-wum69`.
  1. In `tests/test_autoclose_runner.py`, add behavioral tests driving `runner_shared` (using zero source-inspection assertions and spying on agent/LLM launchers and network sockets to prove zero agent turns and zero network calls during closeout):
     - Runner merge path closing a `graduated` backlog item (both `from_backlog` and `graduated_to` linkage) with cited executed IPD path and commit SHA, and refusing (staying `graduated`) while a sibling plan remains pending.
     - Runner merge path advancing an `approved` spec (`approved -> implementing -> implemented`) and an `implementing` spec (`implementing -> implemented`) with `--evidence` resolving to the executed plan, and refusing fail-closed when a sibling plan is pending or `[Deferred]` IDs remain unresolved.
     - Runner `dispatch_orchestrator_item` retiring an Order-00 orchestrator and deterministically closing both its parent spec (citing the executed orchestrator path as `--evidence`) and parent backlog item in one pass with zero agent turns.
     - Runner `integrate_retired_lane` closing a parent backlog item / spec when a retired carrier has an executed replacement (`supersedes`/`split_from`) and refusing fail-closed when a `not-executed` carrier has no replacement.
     - Mixed-carrier backlog item (carrying both a spec and a plan) closing both the spec (`implemented`) and backlog item (`done`) deterministically once the final plan lands.
  2. Run whole-Set validation across the combined Set `autoclose` (`62gey-hos57`, `17kad-cid50`, `24miw-ken50`, `35qif-yar39`):
     - `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_inventory.py tests/test_transition_authority_extension.py tests/test_agents_section_records.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py`
     - `python3 -m mypy agent_workflows`
     - Bare `python3 -m pytest`
     - `aw check`
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every test in `tests/test_autoclose_runner.py` and the combined Set test suite passes, `python3 -m mypy agent_workflows` passes with 0 errors, bare `python3 -m pytest` passes with 0 regressions, and `aw check` exits 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run the full test suite bare: `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`); use `-o addopts=""` only for targeted single-file runs.
- Tests must assert observable behavior and side effects; never inspect source code (`GEMINI.md` rule 6).
- Commit through `aw commit 35qif-yar39 -- <paths>`; never push.
- `tests/test_agents_section_records.py` asserts live parity between `agent_workflows/engine.py::agents_managed_sections`, `AGENTS.md`, and `.aw/system/managed-sections.json`.
- `agent_workflows/docs_check.py` forbids em dashes and en dashes in user-facing prose (`AGENTS.md`, `docs/*.md`, `README.md`).
- All four host runners (`oc`, `agy`, `codex`, `kiro`) delegate `driver_finalize`, `dispatch_orchestrator_item`, `execute_item_core`, `process_backlog_close`, and `perform_coordinator_backlog_close` to `agent_workflows/runner_shared.py`, so wiring `runner_shared.py` covers all hosts without re-forking.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | All four host drivers (`oc`, `agy`, `codex`, `kiro`) delegate finalize, orchestrator retirement, and backlog closeout to `agent_workflows/runner_shared.py`. | `agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, `agent_workflows/runner_shared.py::execute_item_core` | Wiring `process_autoclose` and passing `--no-auto-close` / `auto_close=False` inside `runner_shared.py` covers all four hosts with zero host duplication. |
| F-02 | `AGENTS.md#aw:pointer` is generated from `agent_workflows/engine.py` and guarded against drift by `.aw/system/managed-sections.json` and `tests/test_agents_section_records.py`. | `agent_workflows/engine.py`, `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` | Updating `AGENTS.md` requires updating `engine.py` and `.aw/system/managed-sections.json` in the same commit. |
| F-03 | `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `.aw/records/specs/README.md` currently document `spec:*->implemented` as contract-closed / human-only. | `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `.aw/records/specs/README.md` | All three documents must be updated alongside `AGENTS.md` to satisfy backlog `24nub-wum69` Expected Outcome 4. |

## Proposed changes (ordered, validatable)

1. Suppress in-lane double-closeout in `runner_shared.driver_finalize` and `dispatch_orchestrator_item`, and add `process_autoclose` in `agent_workflows/runner_shared.py` (E-01).
2. Invoke `process_autoclose` across all four runner landing paths in `agent_workflows/runner_shared.py` while preserving existing in-lane `process_backlog_close` contracts (E-02).
3. Update `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json` (E-03).
4. Update `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` (E-04).
5. Add `tests/test_autoclose_runner.py` and execute whole-Set validation (`mypy`, bare `pytest`, `aw check`) (E-05).

## Deferred / out of scope (with reason)

- Closing already-stranded historical specs or backlog items in the repository (outside the newly triggered closeout hooks) is operational cleanup outside this feature's code scope and is handled by operators or `/aw-drain` audits once Set `autoclose` ships.
  - Carrier: 24nub-wum69

## Scope check

- Over-scope: none. Every path is required for runner integration, managed `AGENTS.md` synchronization, user-facing documentation, or runner behavioral tests.
- Under-scope: none. All four host drivers inherit `runner_shared.py` changes without per-host edits.

## Required tests / validation

- Targeted Set pytest: `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_inventory.py tests/test_transition_authority_extension.py tests/test_agents_section_records.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

- Updates `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` in E-03 and E-04.
- Specification `96neb-muh63` was already amended in prerequisite child `62gey-hos57`.

## Open questions

None open on this child. All policy, engine, and direct-hook contracts are settled by prerequisite children `62gey-hos57`, `17kad-cid50`, and `24miw-ken50`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/runner_shared.py` showing `--no-auto-close` in `driver_finalize`, `auto_close=False` in `dispatch_orchestrator_item`, and `process_autoclose` implementation.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_autoclose_runner.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py` confirming all four runner landing paths close eligible backlog items and specs with zero agent turns while preserving existing backlog-close contracts.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/engine.py AGENTS.md .aw/system/managed-sections.json` and passing output of `python3 -m pytest -o addopts="" tests/test_agents_section_records.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `git diff -- .aw/records/specs/README.md docs/artifact-lifecycles.md docs/cli-output-contract.md` and verify zero em/en dashes via `python3 -m agent_workflows.docs_check` (or `aw check`).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of the targeted Set pytest run, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution and depends on `executed:17kad-cid50` and `executed:24miw-ken50`. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 35qif-yar39 -- <paths>` and finalize via `aw ipd finalize 35qif-yar39`.
