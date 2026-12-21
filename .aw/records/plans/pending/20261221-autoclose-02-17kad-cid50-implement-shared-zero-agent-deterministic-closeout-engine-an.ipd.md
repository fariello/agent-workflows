---
id: 17kad-cid50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/17kad-cid50.jsonl; use `aw show 17kad-cid50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement shared zero-agent deterministic closeout engine and register policy inventory sites

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create a cohesive, zero-agent deterministic closeout module at `agent_workflows/autoclose.py` that evaluates parent backlog items and parent specifications over tracked `.aw/records/` metadata and executes fail-closed `done` and `implementing -> implemented` transitions through `lifecycle_policy` and lifecycle-owned setters with zero LLM, agent-subprocess, or network calls (backlog `24nub-wum69`). Register its three automated transition sites in `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY` and prove every eligibility arm, cascade, and fail-closed refusal in `tests/test_autoclose_engine.py`, `tests/test_lifecycle_policy.py`, and `tests/test_lifecycle_policy_inventory.py`.

```mermaid
erDiagram
    PLAN ||--o{ BACKLOG_ITEM : "from_backlog or set in graduated_to"
    PLAN ||--o{ SPEC : "from_spec or set in graduated_to"
    SPEC ||--o{ BACKLOG_ITEM : "from_backlog carrier"
    PLAN ||--o{ PLAN : "supersedes or split_from replacement"
    AUTOCLOSE_ENGINE ||--o{ BACKLOG_ITEM : "evaluates and closes to done"
    AUTOCLOSE_ENGINE ||--o{ SPEC : "evaluates and advances to implemented"
```

```mermaid
flowchart TD
    A["Trigger plan reaches terminal state (executed, superseded, or not-executed)"] --> B["Discover candidate parent backlog items (from_backlog and graduated_to) and parent specs (from_spec and graduated_to)"]
    B --> C["Evaluate each candidate parent spec (status approved or implementing)"]
    C --> D{"All linked IPDs terminal, >=1 executed, all retired IPDs replaced or covered by executed orchestrator, zero [Deferred] IDs, zero uncited TRACE IDs, evidence resolvable, policy permits?"}
    D -->|Yes| E["Advance spec (approved -> implementing if needed, then implementing -> implemented) with executed orchestrator or plan as --evidence"]
    D -->|No| F["Leave spec untouched and record concise diagnostic"]
    E --> G["Re-include backlog items carried by newly implemented specs"]
    F --> G
    G --> H["Evaluate each candidate parent backlog item (status open or graduated)"]
    H --> I{"All linked IPDs terminal with >=1 executed and replaced/covered retired IPDs, all linked specs implemented, release gate preserved and evaluate_blocking_close passes, policy permits?"}
    I -->|Yes| J["Transition backlog item to done with cited executed IPD path and commit SHA"]
    I -->|No| K["Leave backlog item untouched and record concise diagnostic"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement pure-graph closeout predicates in `agent_workflows/autoclose.py`

- [ ] E-01 Create `agent_workflows/autoclose.py` with typed data structures, parent discovery, and carrier-replacement graph predicates.
  1. Define immutable result dataclasses: `BacklogCloseDecision`, `SpecCloseDecision`, `AutoCloseItemResult` (carrying `artifact_type`, `id6`, `closed`, `previous_status`, `new_status`, `evidence`, `commit_sha`, `touched_paths`, `reason`, `diagnostics`), and `AutoClosePassResult` (carrying `plan_id6`, `backlog_results`, `spec_results`, `touched_paths`, `diagnostics`).
  2. Implement `discover_parent_targets(repo_root, plan_id6, *, plan_path=None, set_id=None, from_backlog=None, from_spec=None)`:
     - Collect parent backlog IDs from the plan's `from_backlog` (`ipd_schema.parse_from_backlog_ids`) plus any `open` or `graduated` backlog item whose `graduated_to` (`check_engine.read_source_graduated_to`) names the plan's Set ID.
     - Collect parent spec IDs from the plan's `from_spec` plus any `approved` or `implementing` spec whose `graduated_to` (`check_engine.read_source_graduated_to`) names the plan's Set ID.
     - Preserve deterministic sorted order and deduplicate IDs.
  3. Implement the shared carrier-graph evaluator `_evaluate_plan_carrier_set(repo_root, ipd_paths, *, executed_overrides=None)`:
     - Classify each IPD carrier by bucket (`executed`, `superseded`, `not-executed`, `pending`) honoring optional `executed_overrides` (for split-tree isolated-lane evaluation against `main`).
     - Build the forward replacement map from `supersedes` and `split_from` metadata fields across plans (mirroring `check_engine.check_retired_plan_release_gates`), and identify Sets whose Order-00 orchestrator is in `executed/` (or `executed_overrides`).
     - Refuse fail-closed when: (a) any carrier is non-terminal (`pending`), naming each pending carrier; (b) zero carriers are `executed`; (c) any `not-executed` carrier lacks a reachable `executed` successor via BFS over `supersedes` and `split_from`, naming the unreplaced carrier; or (d) any standalone `superseded` carrier (not belonging to a Set with an `executed` Order-00 orchestrator) lacks a reachable `executed` successor via `supersedes` or `split_from`, naming the unreplaced carrier.
     - Select the canonical evidence path when eligible: prefer an `executed` Order-00 orchestrator among the carriers, else the triggering `executed` plan if it is a carrier, else the sorted first `executed` carrier path.
  - Depends on: none
  - Expected outcome: `agent_workflows/autoclose.py` discovers parents from both `from_*` and `graduated_to` links and classifies carrier graphs deterministically with zero LLM, subprocess, or network calls.
  - Execution state: pending

- [ ] E-02 Implement `evaluate_backlog_autoclose` and `evaluate_spec_autoclose` in `agent_workflows/autoclose.py`.
  1. `evaluate_backlog_autoclose(repo_root, item_id6, *, triggering_plan_id6=None, executed_overrides=None, lane_carrier_ref=None, lane_carrier_path=None)`:
     - Resolve the backlog item; if missing or status is not in `("open", "graduated")` (for example `done`, `blocked`, or `parked`), return `close=False` with a concise diagnostic.
     - Collect the union of carriers from `check_engine.find_from_backlog_artifacts(repo_root, item_id6)` and all plans belonging to any Set in `check_engine.read_source_graduated_to(repo_root, item_id6, source_kind="backlog")`.
     - Partition into IPDs and spec/other carriers; require at least one IPD carrier (never auto-close zero-IPD items here), require `_evaluate_plan_carrier_set` to pass, and require every linked spec carrier to have status `implemented`.
     - When the backlog item carries `blocks_release`, verify that the selected evidence carrier carries the matching release gate via `check_engine._same_release` (preventing an un-gated carrier from bypassing `evaluate_blocking_close`) and run `check_engine.evaluate_blocking_close(repo_root, item_path, "done", evidence=evidence_path, lane_carrier_ref=lane_carrier_ref, lane_carrier_path=lane_carrier_path)`; refuse fail-closed if `verdict.legitimate` is `False`.
  2. `evaluate_spec_autoclose(repo_root, spec_id6, *, triggering_plan_id6=None, executed_overrides=None, policy_override=None, actor=...)`:
     - Resolve the spec; if missing or status is not in `("approved", "implementing")`, return `close=False` with a concise diagnostic.
     - Collect the union of implementing plans from `check_engine.find_from_spec_plans(repo_root, spec_id6)` and all plans belonging to any Set in `check_engine.read_source_graduated_to(repo_root, spec_id6, source_kind="spec")`.
     - Require at least one linked plan and require `_evaluate_plan_carrier_set` to pass.
     - Run `specs._deferred_ids_refusal(spec_path, spec_text)` and refuse fail-closed when non-None.
     - Run `production_checks.spec_uncited_trace_ids(repo_root, spec_id6)` and refuse fail-closed when non-empty (protecting staged specifications with unplanned requirements).
     - Verify `specs._evidence_resolvable(spec_path, evidence_path)` (allowing an `executed_overrides` path only when verified against the lane/target tree as an `executed/` IPD).
     - Pre-evaluate `lifecycle_policy.evaluate_transition` for EVERY required step BEFORE any write: for an `approved` spec, verify both `spec:approved->implementing` AND `spec:implementing->implemented` are permitted (so a refusal on `->implemented` never leaves an `approved` spec half-transitioned at `implementing`).
  - Depends on: E-01
  - Expected outcome: Both predicates are pure read-only evaluators that fail closed on any missing link, unreadable record, unresolved `[Deferred]` ID, uncited TRACE ID, release-gate refusal, or policy refusal, and return structured diagnostics naming what remains.
  - Execution state: pending

### Task group 2: Implement deterministic transition performer and register policy sites

- [ ] E-03 Implement `close_backlog_autoclose`, `close_spec_autoclose`, and `run_autoclose_for_plan` in `agent_workflows/autoclose.py`.
  1. Support two commit modes:
     - `commit_mode="defer"`: execute the lifecycle-owned status transition in `write_repo` (via `status_set` / `backlog` / `specs` setters with `--no-commit` semantics) and return every modified/moved artifact path and companion `.aw/records/meta/<id6>.jsonl` log path in `touched_paths` so callers such as `status_set.run_set_command` or isolated lanes own the commit.
     - `commit_mode="worktree"`: perform the transition inside a throwaway `commit_lock.coordinator_worktree`, commit only the moved/updated artifact and companion metadata log paths with an attributed commit message citing the triggering plan ID and evidence path, and land onto `repo_root` via `ipd_lifecycle.land_worktree_commit` (with bounded `RECONCILED_RACED` retry matching `runner_shared.perform_coordinator_backlog_close`); record `commit_sha` on the result and fail closed without touching the shared checkout on refusal.
  2. Guard every automated transition with `lifecycle_policy.assert_registered_site` and `lifecycle_policy.evaluate_transition` under three registered site IDs:
     - `"autoclose.close_backlog_item"` (`backlog:open->done`, `backlog:graduated->done`)
     - `"autoclose.spec_implementing"` (`spec:approved->implementing`)
     - `"autoclose.spec_implemented"` (`spec:implementing->implemented`)
     Refuse immediately if `ipd_lifecycle.worker_role_active(env)` is True.
  3. In `run_autoclose_for_plan(...)`:
     - Discover parent specs and parent backlog items for the triggering plan.
     - Evaluate and close eligible parent specs first (`approved -> implementing -> implemented` or `implementing -> implemented`).
     - If any spec closed to `implemented`, include any `open`/`graduated` backlog item linked to that spec (`from_backlog` on the spec) in the backlog candidate set, then evaluate and close eligible parent backlog items (`open`/`graduated -> done`) citing the executed IPD path and commit SHA.
     - Never invoke any LLM, external agent subprocess, or network call; wrap per-item evaluation/execution so one parent refusal never aborts evaluation of an independent sibling parent.
  - Depends on: E-02
  - Expected outcome: `run_autoclose_for_plan` deterministically closes eligible specs and backlog items (including mixed spec+plan backlog cascades), commits cleanly in `"worktree"` mode or returns exact `touched_paths` in `"defer"` mode, and leaves ineligible parents untouched with concise diagnostics.
  - Execution state: pending

- [ ] E-04 Register the three deterministic closeout sites in `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY` and update `tests/test_lifecycle_policy.py` and `tests/test_lifecycle_policy_inventory.py`.
  1. In `agent_workflows/lifecycle_policy.py::AUTOMATED_TRANSITION_INVENTORY`, add `AutomatedTransitionSite` rows for:
     - `autoclose.close_backlog_item` -> `agent_workflows.autoclose.close_backlog_autoclose`, `artifact_type="backlog"`, transitions `("backlog:open->done", "backlog:graduated->done")`
     - `autoclose.spec_implementing` -> `agent_workflows.autoclose.close_spec_autoclose`, `artifact_type="spec"`, transitions `("spec:approved->implementing",)`
     - `autoclose.spec_implemented` -> `agent_workflows.autoclose.close_spec_autoclose`, `artifact_type="spec"`, transitions `("spec:implementing->implemented",)`
  2. Update `EXPECTED_SITES` in `tests/test_lifecycle_policy.py` to include the three new sites.
  3. Update `tests/test_lifecycle_policy_inventory.py::test_every_inventory_site_invokes_lifecycle_policy_under_its_declared_site_id` to invoke `autoclose.close_backlog_autoclose` and `autoclose.close_spec_autoclose` (on an `approved` spec so both `autoclose.spec_implementing` and `autoclose.spec_implemented` are observed by the spy), keeping `observed_sites == declared`.
  - Depends on: E-03
  - Expected outcome: All three `autoclose.*` sites are registered, resolve to real callable symbols, pass `test_no_live_inventory_site_performs_a_contract_closed_transition`, and are observed by the behavioral inventory spy test.
  - Execution state: pending

### Task group 3: Add comprehensive behavioral tests for the closeout engine

- [ ] E-05 Create `tests/test_autoclose_engine.py` covering every predicate arm, commit mode, cascade, policy interaction, and zero-agent guarantee.
  1. Backlog closeout cases:
     - Single executed plan linked via `from_backlog` closes `graduated -> done` and `open -> done` with cited executed IPD path and commit SHA (`commit_mode="worktree"` and `commit_mode="defer"`).
     - Backlog linked via `graduated_to` (without `from_backlog` on the plan) closes `graduated -> done`.
     - Pending sibling plan leaves backlog item `graduated` with diagnostic naming the pending sibling.
     - Retired `superseded` or `not-executed` sibling WITH an `executed` successor via `supersedes` or `split_from` closes `done`.
     - Retired `not-executed` sibling WITHOUT a replacement refuses fail-closed and names the unreplaced carrier; standalone unreplaced `superseded` sibling also refuses fail-closed.
     - Release-gated backlog item (`blocks_release`) closes when executed carrier carries the matching gate, and refuses fail-closed when the executed carrier lacks the matching gate.
     - `blocked` and `parked` backlog items are left untouched.
  2. Spec closeout cases:
     - `approved` spec with final executed plan advances `approved -> implementing -> implemented` with executed plan path as `--evidence`.
     - `implementing` spec with executed Order-00 orchestrator and children advances `implementing -> implemented` preferring the executed orchestrator path as `--evidence`.
     - Spec linked via `graduated_to` advances to `implemented`.
     - Pending sibling plan, unresolved `[Deferred]` ID (`specs._deferred_ids_refusal`), uncited non-deferred TRACE ID (`production_checks.spec_uncited_trace_ids`), or unreplaced `not-executed` plan leaves an `approved` spec untouched at `approved` (never half-transitioned to `implementing`) and records a concise diagnostic.
     - Configured `lifecycle_automation_policy` denying `spec:*->implemented` or `C-7` refuses closeout fail-closed and leaves an `approved` spec at `approved`.
     - `AW_EXECUTION_ROLE=worker` refuses closeout fail-closed without mutating either backlog items or specs.
  3. Mixed-carrier cascade and zero-agent proof:
     - Backlog item carrying both a spec (`from_backlog`) and an implementing plan (`from_spec` + `from_backlog`) closes BOTH the spec (`implemented`) and the backlog item (`done`) in one `run_autoclose_for_plan` pass.
     - Patch/spy network (`socket.create_connection`) and runner/agent launchers (`subprocess.Popen` / `subprocess.run` constrained to git-only) to prove zero LLM, subprocess-agent, or network calls occur during closeout evaluation and execution.
  - Depends on: E-04
  - Expected outcome: `tests/test_autoclose_engine.py`, `tests/test_lifecycle_policy.py`, `tests/test_lifecycle_policy_inventory.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check` all pass with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; use `-o addopts=""` only for narrowed file runs.
- Tests must assert observable behavior, files, exit codes, and metadata logs; never inspect source code via `ast` or `inspect`.
- Commit through `aw commit 17kad-cid50 -- <paths>`; never push.
- `check_engine.check_retired_plan_release_gates` establishes the BFS pattern over `supersedes` and `split_from` metadata fields; `runner_shared.perform_coordinator_backlog_close` establishes the `commit_lock.coordinator_worktree` + `ipd_lifecycle.land_worktree_commit` pattern.
- `agent_workflows/lifecycle_policy.py` keeps strict import discipline (stdlib + `attention_contract`, `config`, `ipd_schema` only); `AUTOMATED_TRANSITION_INVENTORY` references `agent_workflows.autoclose` by string module/symbol names, imported lazily only by tests.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `runner_shared._classify_backlog_carriers` only queries `check_engine.find_from_backlog_artifacts`, omitting `graduated_to` Sets, and rejects every retired carrier even when replaced via `supersedes`/`split_from`. | `agent_workflows/runner_shared.py::_classify_backlog_carriers` | A dedicated `agent_workflows/autoclose.py` module can handle both `from_*` and `graduated_to` links plus `supersedes`/`split_from` replacement traversal cleanly without breaking `runner_shared.backlog_item_already_complete`'s pinned behavior on unreplaced retired carriers (`tests/test_backlog_already_complete.py`). |
| F-02 | `attention_contract.SPEC_TRANSITIONS` allows `approved -> implementing` and `implementing -> implemented`, not `approved -> implemented` directly. | `agent_workflows/attention_contract.py::SPEC_TRANSITIONS` | Closing an `approved` spec must pre-verify all `-> implemented` gates and policy verdicts before executing `approved -> implementing`, then `implementing -> implemented`, so a refusal never leaves the spec half-transitioned. |
| F-03 | `production_checks.spec_uncited_trace_ids` returns non-empty IDs for staged implementing specs whose later-stage requirements have no plans yet, and `[]` for grandfathered or ID-less specs. | `agent_workflows/production_checks.py::spec_uncited_trace_ids` | Consulting `spec_uncited_trace_ids` alongside `specs._deferred_ids_refusal` prevents auto-closing a multi-stage spec after only Stage 1 plans execute. |

## Proposed changes (ordered, validatable)

1. Author `agent_workflows/autoclose.py` data types, parent discovery, and carrier replacement graph (E-01).
2. Add pure `evaluate_backlog_autoclose` and `evaluate_spec_autoclose` predicates (E-02).
3. Add `close_backlog_autoclose`, `close_spec_autoclose`, and `run_autoclose_for_plan` with `"defer"` and `"worktree"` commit modes and mixed-carrier cascade (E-03).
4. Register the three `autoclose.*` sites in `lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY` and update policy/inventory tests (E-04).
5. Add comprehensive behavioral test suite `tests/test_autoclose_engine.py` (E-05).

## Deferred / out of scope (with reason)

- Wiring `autoclose.run_autoclose_for_plan` into `ipd_lifecycle.finalize`, `ipd_lifecycle.retire_orchestrator`, and `status_set.run_set_command` is owned by Set `autoclose` Order 03 (`24miw-ken50`).
  - Carrier: 24miw-ken50
- Wiring `autoclose` into `runner_shared.py` and updating `AGENTS.md` and docs is owned by Set `autoclose` Order 04 (`35qif-yar39`).
  - Carrier: 35qif-yar39

## Scope check

- Over-scope: none. Every listed file is either the new closeout engine, its policy inventory registration, or behavioral tests for those two files.
- Under-scope: none. All pure graph predicates, gate checks, commit modes, and policy registrations needed by Orders 03 and 04 are delivered here.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py tests/test_lifecycle_policy.py tests/test_lifecycle_policy_inventory.py tests/test_backlog_already_complete.py`
- Type check: `python3 -m mypy agent_workflows`
- Full suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

- N/A for this child: specification `96neb-muh63` is amended in child `62gey-hos57`, and `AGENTS.md` plus user docs are updated in child `35qif-yar39` once all hooks are wired.

## Open questions

### OQ-01: When should a retired (`superseded` or `not-executed`) sibling carrier permit parent auto-closeout versus fail closed?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from backlog `24nub-wum69` Expected Outcome items 1-3, IPD `53kiy-buw79` OQ-01 (`tests/test_backlog_already_complete.py`), and `check_engine.check_retired_plan_release_gates`. A retired carrier permits auto-closeout when (a) a reachable `executed` successor exists via `supersedes` or `split_from` metadata links (the repository's established replacement graph), or (b) for a `superseded` child inside a Set, that Set's Order-00 orchestrator reached `executed` (meaning Set retirement and orchestrator coverage already verified the Set). Any `not-executed` carrier without a reachable `executed` replacement, any standalone unreplaced `superseded` carrier, and any carrier set with zero `executed` plans fail closed with a diagnostic naming the unreplaced carrier.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste test output from `tests/test_autoclose_engine.py` covering `discover_parent_targets` (`from_backlog`, `from_spec`, and `graduated_to`) and `_evaluate_plan_carrier_set` replacement BFS (`supersedes`, `split_from`, executed orchestrator coverage, and unreplaced refusals).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste test output from `tests/test_autoclose_engine.py` demonstrating `evaluate_backlog_autoclose` (release-gate pass/refuse, spec-carrier check, `blocked`/`parked` skip) and `evaluate_spec_autoclose` (`_deferred_ids_refusal`, `spec_uncited_trace_ids`, `_evidence_resolvable`, dual-step pre-check for `approved` specs).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste test output from `tests/test_autoclose_engine.py` demonstrating both `commit_mode="worktree"` (real git commit SHA landed on repo) and `commit_mode="defer"` (exact `touched_paths` returned without committing), mixed spec->backlog cascade, worker-role refusal, and zero LLM/agent/network calls.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_lifecycle_policy.py tests/test_lifecycle_policy_inventory.py` showing all three `autoclose.*` sites registered and observed by the spy.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_autoclose_engine.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution and depends on `executed:62gey-hos57`. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 17kad-cid50 -- <paths>` and finalize via `aw ipd finalize 17kad-cid50`.
