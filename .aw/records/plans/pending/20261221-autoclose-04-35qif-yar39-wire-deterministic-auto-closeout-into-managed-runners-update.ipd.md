---
id: 35qif-yar39
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/35qif-yar39.jsonl; use `aw show 35qif-yar39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire deterministic auto-closeout into managed runners, update AGENTS.md and docs, and validate Set autoclose

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire deterministic, zero-agent backlog and specification auto-closeout into `agent_workflows/runner_shared.py` across all five managed runner landing paths (isolated lane merge and non-isolated execution in `agent_workflows/runner_shared.py::execute_item_core`, Set orchestrator retirement in `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, stranded-lane reintegration in `agent_workflows/runner_shared.py::finish_reintegrated_item`, retired-lane integration in `agent_workflows/runner_shared.py::integrate_retired_lane`, and deferred-integration re-attempt in `agent_workflows/runner_shared.py::retry_deferred_integrations`) while preserving split-tree (`main` versus lane) isolation and zero Large Language Model (LLM) or agent turns (backlog `24nub-wum69`). Update `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` so documentation aligns with deterministic tool-owned specification and backlog closeout, add runner behavioral tests in `tests/test_autoclose_runner.py`, and execute whole-Set validation (`mypy`, bare `pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`).

```mermaid
flowchart TD
    A["Managed runner lands plan (execute_item_core merge or non-isolated finalize, dispatch_orchestrator_item, finish_reintegrated_item, integrate_retired_lane, or retry_deferred_integrations)"] --> B["driver_finalize passes --no-auto-close; dispatch_orchestrator_item passes auto_close=False"]
    B --> C["Preserve in-lane process_backlog_close for from_backlog items before merge"]
    C --> D["After landing on main (or in external records store), run runner_shared.process_autoclose"]
    D --> E{"Eligible parent specs (from_spec or graduated_to)?"}
    E -->|Yes| F["Advance spec implementing -> implemented (or approved -> implementing -> implemented) and record spec-implemented event"]
    E -->|No| G["Leave spec active and record spec-left-open diagnostic event"]
    F --> H{"Remaining eligible parent backlog items (graduated_to, replaced retired carriers, or mixed spec->backlog cascade)?"}
    G --> H
    H -->|Yes| I["Close backlog item to done and record backlog-item-closed event"]
    H -->|No| J["Leave backlog active and record backlog-item-left-open diagnostic"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire deterministic auto-closeout into `agent_workflows/runner_shared.py`

- [x] E-01 Suppress in-lane double-closeout in `agent_workflows/runner_shared.py::driver_finalize` and `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, and add `agent_workflows/runner_shared.py::process_autoclose`.
  1. In `agent_workflows/runner_shared.py::driver_finalize`, append `"--no-auto-close"` to `extra_args` so finalizing an Implementation Plan Document (IPD) inside an isolated lane never evaluates sibling carriers against a stale lane snapshot or runs twice alongside the runner's main-side closeout pass.
  2. In `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, pass `auto_close=False` to `agent_workflows/ipd_lifecycle.py::retire_orchestrator` so the runner owns both backlog and specification closeout reporting and event logging in one place.
  3. Add `process_autoclose(run_dir, state, item, *, plan_path=None, host_label, policy_override=None)` in `agent_workflows/runner_shared.py` delegating to `agent_workflows/autoclose.py::run_autoclose_for_plan`:
     - Pass `actor=autoclose.DEFAULT_AUTOCLOSE_ACTOR` (never a human-looking actor string, preserving specification `96neb-muh63` Section 8.3 automated distinguishability), `run_id=str(state.get("run_id") or "") or None`, and `policy_allow` / `policy_deny` when `policy_override` is supplied.
     - Select `commit_mode="worktree"` for normal git-backed in-repo records so closes commit inside a throwaway coordinator worktree and land onto `main` without dirtying the shared checkout mid-run. When `agent_workflows/runner_shared.py::_is_companion_records_context(_resolve_companion_context(repo))` is active or `repo` is not a git checkout, select `commit_mode="defer"` (never running target-repo `land_worktree_commit`), and when external records live in a versioned `project_context.record_git_root(...)`, commit only `autoclose_res.touched_paths` there (leaving unversioned external records persisted on disk, mirroring `agent_workflows/runner_shared.py::perform_coordinator_backlog_close`).
     - Discover parent specifications (`from_spec` and `graduated_to`) and any parent backlog items not already closed by `agent_workflows/runner_shared.py::process_backlog_close` (including `graduated_to`-linked backlog items, replaced-retired-carrier backlog items, and mixed-carrier backlog items unblocked once a parent specification closes to `implemented`).
     - Record structured `item["spec_close"]` / `item["spec_closes"]` and merge any newly closed backlog results into `item["backlog_close"]` / `item["backlog_closes"]` while preserving existing `_summarize_backlog_closes` fields and never overwriting an already-successful in-lane `backlog_close` record (`wrote_in == "lane"`).
     - Append `spec-implemented`, `spec-left-open`, `backlog-item-closed`, or `backlog-item-left-open` events to `run_dir / "events.jsonl"` and print concise status lines; catch unexpected exceptions fail-closed so closeout never crashes the run loop.
  - Depends on: none
  - Expected outcome: `agent_workflows/runner_shared.py` suppresses double-closeout inside `driver_finalize` and `dispatch_orchestrator_item`, routes runner-side specification and extended backlog closeout through `agent_workflows/autoclose.py::run_autoclose_for_plan` using `autoclose.DEFAULT_AUTOCLOSE_ACTOR` and safe commit-mode selection without dirtying the shared checkout mid-run, and preserves existing `process_backlog_close`, `evaluate_backlog_close`, and `backlog_item_already_complete` contracts.
  - Execution state: performed

- [x] E-02 Invoke `agent_workflows/runner_shared.py::process_autoclose` at all five runner landing points in `agent_workflows/runner_shared.py`.
  1. Wire `process_autoclose` after landing (and persist `save_state(run_dir, state)` when `item` is updated) in:
     - `agent_workflows/runner_shared.py::execute_item_core` on the converged `if disposition == "executed":` branch after `last_plan_path` is resolved (covering both the isolated lane merge path and the non-isolated `self_finalize` execution path);
     - `agent_workflows/runner_shared.py::dispatch_orchestrator_item` unconditionally after `retire_orchestrator` succeeds with `exit_code == 0` and `last_plan_path` is resolved (NOT gated on `item.get("from_backlog")`, forwarding `policy_override=policy_override` so orchestrators linked only via `from_spec` or `graduated_to` still close their parents);
     - `agent_workflows/runner_shared.py::finish_reintegrated_item` after stranded-lane reintegration records `landed_status` (`executed` or `RETIRED_STATUS`) and resolves `last_plan_path`;
     - `agent_workflows/runner_shared.py::integrate_retired_lane` after a retired lane lands on `main`, resolves `last_plan_path`, and completes `perform_coordinator_backlog_close`;
     - `agent_workflows/runner_shared.py::retry_deferred_integrations` (inside `_finish`) after a deferred isolated lane integrates to `main`, resolves `last_plan_path`, and completes `perform_coordinator_backlog_close`.
  2. Preserve all existing `process_backlog_close` in-lane behavior and `wrote_in == "lane"` assertions for `from_backlog` items on isolated turns so `tests/test_runner_backlog_close_behavior.py`, `tests/test_backlog_already_complete.py`, `tests/test_outer_close_spec_carrier.py`, and `tests/test_runner_delegation_and_host_independence.py` remain green.
  3. Confirm that `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py` inherit the shared behavior automatically through `agent_workflows/runner_shared.py` without needing duplicate host logic.
  - Depends on: E-01
  - Expected outcome: All five managed runner landing paths deterministically close eligible parent specifications and backlog items with zero LLM or agent turns, persist `spec_close`/`backlog_close` state and run events, and leave ineligible parents untouched with concise diagnostics.
  - Execution state: performed

### Task group 2: Align `AGENTS.md`, managed section hashes, and documentation

- [x] E-03 Update `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json` so the specification-closeout ownership rule aligns with deterministic tool-owned closeout.
  1. In `agent_workflows/engine.py::agents_managed_sections` (the managed `AGENTS.md#aw:pointer` section generator, under `"### What needs attention (cross-tree view)"`), replace the stale clause stating agents `"may NOT set `implemented` (needs cited evidence via `--evidence`)"` with accurate wording explaining that managed worker lanes (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) still may not set `implemented` directly, while `aw` deterministically advances completed specifications (`approved -> implementing -> implemented` and `implementing -> implemented`) and completed backlog items (`open` or `graduated -> done`) with cited executed-IPD evidence when their final linked plan or orchestrator finishes, governed by `lifecycle_automation_policy` (condition `C-7`).
  2. Run `python3 -m tools.regen_agents_block` to synchronize `AGENTS.md` and `.aw/system/managed-sections.json` so `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` passes cleanly.
  3. Verify zero em dashes or en dashes appear in `AGENTS.md` via `agent_workflows/docs_check.py::check_no_unicode_dashes`.
  - Depends on: E-02
  - Expected outcome: `agent_workflows/engine.py::agents_managed_sections`, `AGENTS.md`, and `.aw/system/managed-sections.json` agree identically, `AGENTS.md` contains zero em or en dashes, and `tests/test_agents_section_records.py` passes.
  - Execution state: performed

- [x] E-04 Update `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` to document deterministic tool-owned backlog and specification auto-closeout and the updated `CONTRACT_CLOSED_TRANSITIONS` table.
  1. In `docs/artifact-lifecycles.md`:
     - Update rule 7 (`"7. **Only a human approves plans and specs or marks specs implemented.**"`) so it states that only a human approves plans and specifications (`ipd:*->approved`, `spec:*->approved`), while `spec:*->implemented` is governed under policy condition `C-7` for deterministic tool-owned closeout with resolvable `--evidence` and remains barred for managed workers (`AW_EXECUTION_ROLE=worker`, invariant `C-8`).
     - Update the specification `-> implemented` table row (under `### Gates on the key moves`) to reflect human or deterministic `aw` closeout under `C-7` with resolvable `--evidence` and `C-8` worker-role refusal.
     - Update Section 9 (`### Contract-closed transitions` and `### POLICY versus INVARIANT conditions`): update the prose counts from `"three"` to `"two"` (`DEFAULT_CLOSED_TRANSITIONS` and `"Two wildcard transitions"`), remove the `spec:*->implemented` row from the `CONTRACT_CLOSED_TRANSITIONS` table (leaving `ipd:*->approved` and `spec:*->approved`), add `spec:*->implemented` alongside `ipd:*->executed` and `backlog:*->done` in the policy-governed paragraph below the table, update the `C-7` row to cover deterministic backlog and specification auto-closeout (`from_backlog`, `from_spec`, `graduated_to`, `--no-auto-close`), and note `status_set` worker-role refusal on `spec:*->implemented` in the `C-8` row.
  2. In `docs/cli-output-contract.md`: under `### 18.2 Refusal Categories and Wording`, update the `contract-closed` bullet from `"three contract-closed wildcard transitions"` to `"two contract-closed wildcard transitions"` and remove `spec:*->implemented` (leaving `ipd:*->approved` and `spec:*->approved`).
  3. In `.aw/records/specs/README.md`: update the `aw spec set` bullet (under `## What a spec graduated into (graduated_to)`) to state that `aw` deterministically advances completed specifications to `implemented` with cited executed-IPD evidence when their final linked plan or orchestrator finishes (governed by `C-7`), while managed worker lanes (`AW_EXECUTION_ROLE=worker`, `C-8`) remain barred from setting `implemented` directly even with `--evidence`.
  4. Verify zero em dashes, en dashes, broken links, or unknown command-line interface (CLI) commands via `python3 -m pytest -o addopts="" tests/test_docs_check.py` and verify zero em or en dashes in `.aw/records/specs/README.md` and `AGENTS.md` via `agent_workflows/docs_check.py::check_no_unicode_dashes`.
  - Depends on: E-03
  - Expected outcome: `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` agree with the shipped code and amended specification `96neb-muh63`, `tests/test_docs_check.py` passes, and zero em or en dashes appear in any modified user-facing prose.
  - Execution state: performed

### Task group 3: Add runner behavioral tests and execute whole-Set validation

- [x] E-05 Create `tests/test_autoclose_runner.py` and run whole-Set validation across all acceptance criteria of backlog `24nub-wum69`.
  1. In `tests/test_autoclose_runner.py`, add behavioral tests driving `agent_workflows/runner_shared.py` (using zero source-inspection assertions and spying on agent/LLM launchers and `socket.create_connection` to prove zero agent turns and zero network calls during closeout):
     - Runner `execute_item_core` merge and non-isolated paths closing a `graduated` backlog item (both `from_backlog` and `graduated_to` linkage) with cited executed IPD path and Secure Hash Algorithm (SHA) commit hash, and refusing (staying `graduated`) while a sibling plan remains pending.
     - Runner landing paths advancing an `approved` specification (`approved -> implementing -> implemented`) and an `implementing` specification (`implementing -> implemented`) with `--evidence` resolving to the executed plan, and refusing fail-closed when a sibling plan is pending or `[Deferred]` IDs remain unresolved.
     - Runner `dispatch_orchestrator_item` retiring an Order-00 orchestrator (including one with no `from_backlog`, linked via `from_spec` or `graduated_to`) and deterministically closing both its parent specification (citing the executed orchestrator path as `--evidence`) and parent backlog item in one pass with zero agent turns.
     - Runner `integrate_retired_lane` and `finish_reintegrated_item` closing a parent backlog item and specification when a retired carrier has an executed replacement (`supersedes` or `split_from`) and refusing fail-closed when a `not-executed` carrier has no replacement.
     - Runner `retry_deferred_integrations` landing a deferred isolated lane onto `main` and deterministically closing its parent specification and backlog item.
     - Mixed-carrier backlog item (carrying both a specification and a plan) closing both the specification (`implemented`) and backlog item (`done`) deterministically once the final plan lands.
  2. Run whole-Set validation across the combined Set `autoclose` (`62gey-hos57`, `17kad-cid50`, `24miw-ken50`, `35qif-yar39`), aligned with orchestrator `43nas-taz50`:
     - `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_inventory.py tests/test_transition_authority_extension.py tests/test_agents_section_records.py tests/test_docs_check.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py tests/test_runner_delegation_and_host_independence.py`
     - `python3 -m mypy agent_workflows`
     - Bare `python3 -m pytest`
     - `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every test in `tests/test_autoclose_runner.py` and the combined Set test suite passes, `python3 -m mypy agent_workflows` passes with 0 errors, bare `python3 -m pytest` passes with 0 regressions, and `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent` exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run the full test suite bare: `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`); use `-o addopts=""` only for targeted single-file runs.
- Tests must assert observable behavior and side effects; never inspect source code (`GEMINI.md` rule 6).
- Commit through `aw commit 35qif-yar39 -- <paths>`; never use raw `git commit` and never push.
- `tests/test_agents_section_records.py` asserts live parity between `agent_workflows/engine.py::agents_managed_sections`, `AGENTS.md`, and `.aw/system/managed-sections.json`, reconciled via `python3 -m tools.regen_agents_block`.
- `agent_workflows/docs_check.py::check_docs_dir` (tested by `tests/test_docs_check.py`) and `agent_workflows/docs_check.py::check_no_unicode_dashes` forbid em dashes and en dashes in user-facing prose (`AGENTS.md`, `docs/*.md`, README files).
- All four host runners (`agent_workflows/runners/oc.py`, `agy.py`, `codex.py`, `kiro.py`) delegate `driver_finalize`, `dispatch_orchestrator_item`, `execute_item_core`, `finish_reintegrated_item`, `integrate_retired_lane`, `retry_deferred_integrations`, `process_backlog_close`, and `perform_coordinator_backlog_close` to `agent_workflows/runner_shared.py`, so wiring `runner_shared.py` covers all hosts without re-forking.
- `agent_workflows/lifecycle_policy.py::evaluate_transition` refuses human-looking actors on automated transitions (`96neb-muh63` Section 8.3), so `process_autoclose` must pass `autoclose.DEFAULT_AUTOCLOSE_ACTOR`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | All four host drivers (`oc`, `agy`, `codex`, `kiro`) delegate finalize, orchestrator retirement, reintegration, deferred-integration re-attempts, and backlog closeout to `agent_workflows/runner_shared.py`. | `agent_workflows/runners/oc.py::driver_finalize`, `agent_workflows/runners/agy.py::retry_deferred_integrations`, `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, `agent_workflows/runner_shared.py::execute_item_core`, `agent_workflows/runner_shared.py::finish_reintegrated_item`, `agent_workflows/runner_shared.py::integrate_retired_lane`, `agent_workflows/runner_shared.py::retry_deferred_integrations` | Wiring `process_autoclose` across all five landing paths and passing `--no-auto-close` / `auto_close=False` inside `agent_workflows/runner_shared.py` covers all four hosts with zero host duplication. |
| F-02 | `AGENTS.md#aw:pointer` is generated from `agent_workflows/engine.py::agents_managed_sections`, reconciled by `tools/regen_agents_block.py`, and guarded against drift by `.aw/system/managed-sections.json` and `tests/test_agents_section_records.py`. | `agent_workflows/engine.py::agents_managed_sections`, `tools/regen_agents_block.py`, `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` | Updating `AGENTS.md` requires updating `agent_workflows/engine.py::agents_managed_sections` and running `python3 -m tools.regen_agents_block` in the same commit. |
| F-03 | `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `.aw/records/specs/README.md` currently document `spec:*->implemented` as one of three contract-closed / human-only transitions. | `docs/artifact-lifecycles.md#Contract-closed transitions`, `docs/cli-output-contract.md#18.2 Refusal Categories and Wording`, `.aw/records/specs/README.md` | All three documents must be updated alongside `AGENTS.md` to satisfy backlog `24nub-wum69` Expected Outcome 4. |

## Proposed changes (ordered, validatable)

1. Suppress in-lane double-closeout in `agent_workflows/runner_shared.py::driver_finalize` and `agent_workflows/runner_shared.py::dispatch_orchestrator_item`, and add `agent_workflows/runner_shared.py::process_autoclose` with `autoclose.DEFAULT_AUTOCLOSE_ACTOR` and git/external-records commit-mode selection (E-01).
2. Invoke `process_autoclose` across all five runner landing paths in `agent_workflows/runner_shared.py` (`execute_item_core`, `dispatch_orchestrator_item`, `finish_reintegrated_item`, `integrate_retired_lane`, and `retry_deferred_integrations`) while preserving existing in-lane `process_backlog_close` contracts (E-02).
3. Update `agent_workflows/engine.py::agents_managed_sections` and synchronize `AGENTS.md` and `.aw/system/managed-sections.json` via `python3 -m tools.regen_agents_block` (E-03).
4. Update `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` (E-04).
5. Add `tests/test_autoclose_runner.py` and execute whole-Set validation (`mypy`, bare `pytest`, scoped `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`) (E-05).

## Deferred / out of scope (with reason)

- Closing already-stranded historical specifications or backlog items in the repository (outside the newly triggered closeout hooks) is operational cleanup outside this feature's code scope and is handled by operators or `/aw-drain` audits once Set `autoclose` ships.
  - Carrier-Declined: Deliberate non-goal for Set `autoclose`; historical already-completed records are operational cleanup handled by operators or `/aw-drain` after Set `autoclose` closes backlog `24nub-wum69`, not a tracked code obligation.

## Scope check

- Over-scope: none. Every path is required for runner integration, managed `AGENTS.md` synchronization, user-facing documentation, or runner behavioral tests.
- Under-scope: none. All four host drivers inherit `agent_workflows/runner_shared.py` changes without per-host edits.

## Required tests / validation

- Targeted Set pytest: `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py tests/test_autoclose_lifecycle_hooks.py tests/test_autoclose_runner.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_config.py tests/test_lifecycle_policy_setters.py tests/test_lifecycle_policy_inventory.py tests/test_transition_authority_extension.py tests/test_agents_section_records.py tests/test_docs_check.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py tests/test_runner_delegation_and_host_independence.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Scoped repo and spec checks (aligned with orchestrator `43nas-taz50`): `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`

## Spec / documentation sync

- Updates `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, and `docs/cli-output-contract.md` in E-03 and E-04.
- Specification `96neb-muh63` was already amended in prerequisite child `62gey-hos57`.

## Open questions

None open on this child. All policy, engine, and direct-hook contracts are settled by prerequisite children `62gey-hos57`, `17kad-cid50`, and `24miw-ken50`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/runner_shared.py` showing `--no-auto-close` in `driver_finalize`, `auto_close=False` in `dispatch_orchestrator_item`, and `process_autoclose` implementation (using `autoclose.DEFAULT_AUTOCLOSE_ACTOR`, safe git vs. external-records commit-mode selection, and non-destructive `backlog_close` merge).
  - Observed evidence:
    Commit `3f018792806a262d191996f075a18019b319c5fb` (`git show 3f0187928 -- agent_workflows/runner_shared.py`, `464 insertions(+), 3 deletions(-)`):
    ```diff
    diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
    index ef9507857..c7f683baf 100644
    --- a/agent_workflows/runner_shared.py
    +++ b/agent_workflows/runner_shared.py
    @@ -16726,6 +16726,13 @@ def retry_deferred_integrations(
                     item,
                     process_backlog_close=process_backlog_close,
                 )
    +        process_autoclose(
    +            run_dir,
    +            state,
    +            item,
    +            plan_path=str(item.get("last_plan_path") or "") or None,
    +            host_label=_resolve_host_labels(state).command,
    +        )
             save_state(run_dir, state)
    @@ -17561,6 +17568,14 @@ def finish_reintegrated_item(
             with contextlib.suppress(Exception):
                 process_backlog_close(run_dir, state, item)
             save_state(run_dir, state)
    +    if process_autoclose(
    +        run_dir,
    +        state,
    +        item,
    +        plan_path=str(item.get("last_plan_path") or "") or None,
    +        host_label=_resolve_host_labels(state).command,
    +    ):
    +        save_state(run_dir, state)
    @@ -34288,6 +34303,7 @@ def dispatch_orchestrator_item(
                             children=rollup_children,
                             eligibility=eligibility,
                             apply=True,
    +                        auto_close=False,
    @@ -34321,6 +34337,14 @@ def dispatch_orchestrator_item(
                             with contextlib.suppress(Exception):
                                 process_backlog_close(run_dir, state, item, lane_repo=None)
    +                ac_updated = process_autoclose(
    +                    run_dir,
    +                    state,
    +                    item,
    +                    plan_path=str(item.get("last_plan_path") or "") or None,
    +                    host_label=_resolve_host_labels(state, host=resolved_host).command,
    +                    policy_override=policy_override,
    +                )
    @@ -54046,7 +54070,7 @@ def driver_finalize(
    -    extra_args: list[str] = ["--apply", "--json"]
    +    extra_args: list[str] = ["--apply", "--json", "--no-auto-close"]
    @@ -58065,6 +58089,14 @@ def integrate_retired_lane(
                 process_backlog_close=process_backlog_close,
             )
    +    if process_autoclose(
    +        run_dir,
    +        state,
    +        item,
    +        plan_path=str(item.get("last_plan_path") or "") or None,
    +        host_label=host_labels.command,
    +    ):
    +        save_state(run_dir, state)
    @@ -68766,6 +68798,13 @@ def execute_item_core(
    +                ac_updated = process_autoclose(
    +                    run_dir,
    +                    state,
    +                    item,
    +                    plan_path=executed_plan_evidence,
    +                    host_label=host_labels.command,
    +                )
    @@ -71441,4 +71480,423 @@ def perform_coordinator_backlog_close(
    +def process_autoclose(run_dir, state, item, *, plan_path=None, host_label, policy_override=None) -> bool:
    +    # commit_mode = "defer" if (is_ext_records or not has_git_head) else "worktree"
    +    # ac_res = _ac.run_autoclose_for_plan(..., commit_mode=commit_mode, actor=_ac.DEFAULT_AUTOCLOSE_ACTOR, run_id=run_id)
    +    # Commits only ac_res.touched_paths in rec_git_root for versioned external records;
    +    # preserves existing closed backlog_close records (wrote_in == "lane") without overwriting.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing re-derived execution-time output of `python3 -m pytest -o addopts="" tests/test_autoclose_runner.py tests/test_runner_backlog_close_behavior.py tests/test_backlog_already_complete.py tests/test_outer_close_spec_carrier.py tests/test_runner_delegation_and_host_independence.py` confirming all five runner landing paths (`execute_item_core`, `dispatch_orchestrator_item`, `finish_reintegrated_item`, `integrate_retired_lane`, and `retry_deferred_integrations`) close eligible backlog items and specifications with zero agent turns while preserving existing backlog-close contracts.
  - Observed evidence:
    ```text
    ============================= test session starts ==============================
    platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0
    Using --randomly-seed=3496933552
    collected 101 items
    tests/test_runner_backlog_close_behavior.py ..                           [  1%]
    tests/test_backlog_already_complete.py ..........                        [ 11%]
    tests/test_runner_backlog_close_behavior.py ............................ [ 39%]
    ..................                                                       [ 57%]
    tests/test_autoclose_runner.py ...........                               [ 68%]
    tests/test_backlog_already_complete.py ...                               [ 71%]
    tests/test_runner_delegation_and_host_independence.py .................. [ 89%]
    .....                                                                    [ 94%]
    tests/test_outer_close_spec_carrier.py ......                            [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 101 passed in 37.42s =============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/engine.py AGENTS.md .aw/system/managed-sections.json`, passing re-derived execution-time output of `python3 -m pytest -o addopts="" tests/test_agents_section_records.py`, and output of `python3 -c 'from pathlib import Path; from agent_workflows import docs_check; assert docs_check.check_no_unicode_dashes(Path("AGENTS.md").read_text(encoding="utf-8"), "AGENTS.md") == []; print("AGENTS.md: 0 unicode dashes")'`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/system/managed-sections.json b/.aw/system/managed-sections.json
    index 48ef5aa49..4eda0b789 100644
    --- a/.aw/system/managed-sections.json
    +++ b/.aw/system/managed-sections.json
    @@ -2146,7 +2146,7 @@
           "logical_id": "pointer",
    -      "sha256": "ac565a905565434ef920c018b50ace753d9ec4c7aad21424d28fa5c71c5ec20e"
    +      "sha256": "4a205e9b4adae7d4a3514d24699efcc949c995bbe252050554299262f0ae23de"
    diff --git a/agent_workflows/engine.py b/agent_workflows/engine.py
    index 1b6e9b363..ac6b5a1fa 100755
    --- a/agent_workflows/engine.py
    +++ b/agent_workflows/engine.py
    @@ -1586,8 +1586,13 @@ def agents_pointer_prose(
    -        "explicit attested speed bump; no TTY, no 'I am human' claim; and may "
    -        "NOT set `implemented` (needs cited evidence via `--evidence`). A `deferred` spec MUST "
    +        "explicit attested speed bump; no TTY, no 'I am human' claim. Managed worker lanes "
    +        "(`AW_EXECUTION_ROLE=worker`, invariant `C-8`) may NOT set `implemented` directly (even "
    +        "with `--evidence`), while `aw` deterministically advances completed specifications "
    +        "(`approved`->`implementing`->`implemented` and `implementing`->`implemented`) and "
    +        "completed backlog items (`open` or `graduated`->`done`) with cited executed-IPD "
    +        "evidence when their final linked plan or orchestrator finishes, governed by "
    +        "`lifecycle_automation_policy` (condition `C-7`). A `deferred` spec MUST "
    ```
    (`AGENTS.md#aw:pointer` regenerated identically via `python3 -m tools.regen_agents_block`: `Reconciled AGENTS.md: rewrote managed block; re-recorded AGENTS.md#aw:pointer`.)
    ```text
    tests/test_agents_section_records.py .........                           [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 0.22s ===============================
    AGENTS.md: 0 unicode dashes
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste `git diff -- .aw/records/specs/README.md docs/artifact-lifecycles.md docs/cli-output-contract.md`, passing re-derived execution-time output of `python3 -m pytest -o addopts="" tests/test_docs_check.py`, and output of `python3 -c 'from pathlib import Path; from agent_workflows import docs_check; assert docs_check.check_no_unicode_dashes(Path(".aw/records/specs/README.md").read_text(encoding="utf-8"), ".aw/records/specs/README.md") == []; print("specs/README.md: 0 unicode dashes")'`.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/README.md b/.aw/records/specs/README.md
    @@ -96,7 +96,10 @@
    -  bump, and may not set `implemented` without a resolvable `--evidence <path>` citation.
    +  bump. `aw` deterministically advances completed specifications to `implemented` with cited
    +  executed-IPD evidence when their final linked plan or orchestrator finishes (governed by policy
    +  condition `C-7`), while managed worker lanes (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) remain
    +  barred from setting `implemented` directly even with `--evidence`.
    diff --git a/docs/artifact-lifecycles.md b/docs/artifact-lifecycles.md
    @@ -60,11 +60,12 @@
    -7. **Only a human approves plans and specs or marks specs implemented.** ...
    +7. **Only a human approves plans and specifications.** ... Marking a specification `implemented` (`spec:*->implemented`) is governed under policy condition `C-7` ... remains barred for managed workers (`AW_EXECUTION_ROLE=worker`, invariant `C-8`; see Section 9).
    @@ -287,7 +288,7 @@
    -| `-> implemented` | human | ... `spec:*->implemented` is contract-closed ...
    +| `-> implemented` | human or deterministic `aw` closeout | `--evidence <path>` ... Governed under policy condition `C-7` (`96neb-muh63` Section 6.4); managed worker lanes (`AW_EXECUTION_ROLE=worker`, invariant `C-8`) are refused fail-closed even with `--evidence`. |
    @@ -634,7 +635,7 @@
    -  closes the three contract-closed wildcard pairs ...
    +  closes the two contract-closed wildcard pairs ...
    @@ -651,12 +652,14 @@
    -Three wildcard transitions are `contract-closed` ... (`spec:*->implemented` row removed)
    +Two wildcard transitions are `contract-closed` ... (`ipd:*->approved`, `spec:*->approved`; `spec:*->implemented` moved to policy-governed `C-7` paragraph with `C-8` worker refusal; `C-7` and `C-8` rows updated)
    diff --git a/docs/cli-output-contract.md b/docs/cli-output-contract.md
    @@ -851,8 +851,8 @@
    -- **`contract-closed`:** An automated actor attempted one of the three contract-closed wildcard
    -  transitions (`ipd:*->approved`, `spec:*->approved`, `spec:*->implemented`), or `--policy-allow`
    +- **`contract-closed`:** An automated actor attempted one of the two contract-closed wildcard
    +  transitions (`ipd:*->approved`, `spec:*->approved`), or `--policy-allow`
    ```
    ```text
    tests/test_docs_check.py ...............                                 [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 15 passed in 0.35s ==============================
    specs/README.md: 0 unicode dashes
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste passing re-derived execution-time output of the targeted Set pytest run, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and exit code `0` for `aw check plans`, `aw specs check 96neb-muh63`, and `aw sanitize --agent`.
  - Observed evidence:
    1. Targeted Set pytest (14 test files):
    ```text
    Using --randomly-seed=1611113735
    collected 282 items
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 282 passed in 54.46s =============================
    ```
    2. Type check (`python3 -m mypy agent_workflows`):
    ```text
    Success: no issues found in 249 source files
    ```
    3. Bare `python3 -m pytest`:
    ```text
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3769 passed, 1 skipped, 7 warnings in 23.23s
    ```
    4. Scoped repo, spec, and leak checks:
    ```text
    AW check  plans                                                          5718 ms
    ✓ CONFORMS  63 plans checked
    Evidence
      pending  64   reusable  1   terminal  2319
      errors  0   warnings  0   info  12
    AW_CHECK_PLANS_EXIT=0

    aw specs check: all specs conform. 1 specs checked.
    AW_SPECS_CHECK_EXIT=0

    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12488,"findings":0,"evidence":["leak-scan"],"next":null}
    AW_SANITIZE_EXIT=0
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 35qif-yar39`): `agent_workflows/runner_shared.py`, `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/records/specs/README.md`, `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, and `tests/test_autoclose_runner.py`. Any out-of-scope modification must be justified via `--scope-reason` and any unmodified declared path acknowledged via `--scope-ack` at finalize time.
- Prerequisites and open questions: depends on `executed:17kad-cid50` and `executed:24miw-ken50`; zero open questions; execute only after approval (`status: approved` or `auto-approved`).
- Honesty rule: every `V-*` item MUST carry pasted, actually observed command and test output produced during execution; never mark a `V-*` item `pass` from memory or without running the stated validation.
- Commit and push rule: commit only paths modified for this plan through `aw commit 35qif-yar39 -- <paths>` (never raw `git commit`), and never push.
- Lifecycle transition: when executing inside a managed runner lane (`AW_EXECUTION_ROLE=worker`), leave all `E-*` items `performed` and all `V-*` items `pass` with pasted evidence and commit your work so the runner coordinator runs `aw ipd finalize 35qif-yar39` (do not invoke `aw ipd finalize` or `git mv` inside a worker lane). When executing standalone outside a managed runner lane, finalize through `aw ipd finalize 35qif-yar39 --apply` rather than moving the plan file by hand.
