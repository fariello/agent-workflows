---
id: 21wid-qam78
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/21wid-qam78.jsonl; use `aw show 21wid-qam78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Part 2 quick-pipeline auto-approval in runner_shared via lifecycle_policy

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Part 2 of approved specification `96kuv-bif43` once prerequisite Set `lifepol` (`96neb-muh63`) has executed and the maintainer confirms `OQ-05` (`34var-nim29` Order 09 `53kuj-pem47` already recorded `BUILD THE REST` on 2026-10-26). Add the runner-side quick-pipeline qualification predicate in `agent_workflows/quick_pipeline.py`, wire quick auto-approval into `agent_workflows/runner_shared.py` through `lifecycle_policy` (`ipd:reviewed->auto-approved`) under the `OQ-05` rule, keep non-qualifying and non-`simple` plans unchanged at `reviewed`, preserve turn and worktree isolation, update `docs/artifact-lifecycles.md`, and verify with unit tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner qualification predicate, lifecycle_policy integration, docs, and unit tests

- [ ] E-01 Add the runner-side qualification predicate `qualifies_for_quick_auto_approval` in `agent_workflows/quick_pipeline.py` (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-08`).
  1. Implement `qualifies_for_quick_auto_approval(repo_root, plan_path, *, state=None) -> QuickQualification` returning `(qualified: bool, reasons: Tuple[str, ...])`.
  2. Require ALL of the following on the plan's CURRENT text and metadata state (fail closed on any missing or unreadable input):
     - `pipeline == "quick"` (from `state.fields["pipeline"]` / `artifact_meta`),
     - recorded `review_depth == "simple"` (read from the attested review state written by `aw reviews record`; never inferred or mutated by this function),
     - `plan_readiness.is_plan_review_approved(plan_path)` returns `True` (attested approving readiness; `no-go` or absent readiness fails closed), and
     - `evaluate_plan_admission(plan_text, state=state, excluded_paths=config.quickpipe_excluded_paths(repo_root)).admitted` is `True` (all eight mechanical rules of Section 3.2 of spec `96kuv-bif43` pass on the current plan text).
  3. Keep the helper read-only: it must never alter `review_depth`, workflow history, review records, or plan status.
  - Depends on: none
  - Expected outcome: One pure-ish fail-closed qualification helper evaluates every Part 2 condition on current plan text without mutating review tier or plan state (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-08`).
  - Execution state: pending

- [ ] E-02 Wire Part 2 quick-pipeline auto-approval into `agent_workflows/runner_shared.py` (`initialize_run_core` and `execute_item_core`) through `lifecycle_policy` under the `OQ-05` rule (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  1. Implement the `OQ-05` recommended rule (Option (a), off by default per repository via `.aw/config/project.json` under `quickpipe.auto_approve_without_full_auto: true` AND governed by `lifecycle_policy` for `ipd:reviewed->auto-approved`, or the exact alternative chosen by the maintainer in `OQ-01` before approval): when `--full-auto` is NOT active, a `reviewed` plan qualifies ONLY when the repository opt-in is enabled, `quick_pipeline.qualifies_for_quick_auto_approval(repo, plan_path)` is `True`, and `lifecycle_policy` permits `ipd:reviewed->auto-approved`.
  2. Perform the clearance exclusively via the shared `lifecycle_policy.perform_policy_transition` / `set_plan_approved` path setting status `auto-approved` (never `approved`, preserving D65) and emitting the `ipd-auto-approved` event in `events.jsonl`.
  3. In `execute_item_core`, reuse the shipped post-review re-queue path (`item["action"] = action_for(kind, "auto-approved")`, `item["status"] = "queued"` when `run_action != "review"`) so execution runs as a separate attempt in its own isolated lane worktree (`isolate_worktree`), keeping plan files, event-log history, review records, and E/V evidence intact.
  4. When qualification fails, the opt-in is off, `review_depth != "simple"`, or `lifecycle_policy` denies `ipd:reviewed->auto-approved`, leave the plan at `reviewed` (setting `NEEDS_INPUT_KEY = True` when not `--full-auto`) without modifying `review_depth`, workflow history, or review records.
  - Depends on: E-01
  - Expected outcome: Qualifying `simple` quick plans auto-clear to `auto-approved` and queue for isolated execution only when permitted by both `qualifies_for_quick_auto_approval` and `lifecycle_policy`, while every non-qualifying or policy-denied plan stops cleanly at `reviewed` (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  - Execution state: pending

- [ ] E-03 Update `docs/artifact-lifecycles.md` to document Part 2 quick-pipeline auto-approval, its off-by-default repository opt-in, its `lifecycle_policy` (`96neb-muh63`) governance, and standard-path fallback (`96kuv-bif43 R-05`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  1. Document the Part 2 auto-approval conditions (`pipeline: quick`, `review_depth: simple`, approving `readiness`, all eight Section 3.2 rules passing on current text, explicit repository opt-in, and `lifecycle_policy` permission on `ipd:reviewed->auto-approved`).
  2. Document that review and execution remain separate runner turns with execution in an isolated lane worktree, and that any failed condition falls back to `reviewed` without discarding history or review records.
  3. Proofread per `.aw/system/workflows/technical-writing/technical-writing.md` and verify zero em or en dashes (`GEMINI.md` Rule 3).
  - Depends on: E-02
  - Expected outcome: `docs/artifact-lifecycles.md` accurately documents Part 2 behavior with zero em or en dashes (`96kuv-bif43 R-05`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  - Execution state: pending

- [ ] E-04 Write unit tests in `tests/test_quick_pipeline_runner.py`, run verification checks, and commit path-scoped via `aw commit 21wid-qam78 -- <paths>` (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  1. Write unit tests in `tests/test_quick_pipeline_runner.py` exercising `qualifies_for_quick_auto_approval` and `runner_shared` (`initialize_run_core` and `execute_item_core`) across: (a) qualifying `simple` quick plan with approving readiness and opt-in enabled -> `auto-approved` + `ipd-auto-approved` event + re-queued `execute`, (b) default repo without opt-in -> stays `reviewed`, (c) `readiness: no-go` -> stays `reviewed`, (d) `review_depth: standard` -> stays `reviewed` with `review_depth`, history, and review record unchanged, (e) missing `pipeline: quick` -> stays `reviewed`, (f) Section 3.2 violation edited after creation -> stays `reviewed`, (g) `lifecycle_policy` denying `ipd:reviewed->auto-approved` -> stays `reviewed`, and (h) assertion that `approved` is never written by any quick-pipeline path.
  2. Run `python3 -m pytest tests/test_quick_pipeline_runner.py`, `python3 -m mypy agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  3. Commit only declared `Scope-Paths` (plus this plan) via `aw commit 21wid-qam78 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All runner unit tests, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass, and a clean path-scoped commit lands (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::initialize_run_core` (queue-build) and `runner_shared.py::execute_item_core` (post-review) are the two shipped call sites where `full_auto` clears a `reviewed` plan via `set_plan_approved` and re-queues it as `action: execute`, `status: queued` with event `ipd-auto-approved`.
- Spec `34var-nim29` Order 09 (`53kuj-pem47`) executed on 2026-10-26 and recorded `maintainer decision via /askme: BUILD THE REST` in `34var-nim29`'s history (`aw show 34var-nim29 --history`), satisfying the MD-20 pilot gate.
- Spec `96neb-muh63` is being implemented by Set `lifepol` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`); depending on `executed:54rus-hug83` ensures `lifecycle_policy.evaluate_transition` and `lifecycle_policy.perform_policy_transition` are shipped and migrated across all runner hosts before this plan executes.
- `agent_workflows/reviews.py` writes `review_depth` and `readiness` via `aw reviews record` into `.aw/records/meta/<id6>.jsonl`, readable via `artifact_meta.read` and `plan_readiness.is_plan_review_approved`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `aw show 34var-nim29 --history` and executed plan `53kuj-pem47` | `34var-nim29` Order 09 (`53kuj-pem47`) is already `executed` and recorded `maintainer decision via /askme: BUILD THE REST`, satisfying spec `96kuv-bif43` Section 7.2's pilot prerequisite. |
| F-02 | Pending Set `lifepol` (`39jox-yih87`, `54rus-hug83`) and `agent_workflows/runner_shared.py` | Set `lifepol` introduces `agent_workflows/lifecycle_policy.py` and migrates `runner_shared.set_plan_approved` through `perform_policy_transition`; sequencing Order 05 after `executed:54rus-hug83` avoids merge conflicts and gives direct access to the `96neb-muh63` predicate. |
| F-03 | `agent_workflows/runner_shared.py::execute_item_core` | Contiguous review-then-execute dispatch in separate isolated turns is already shipped (spec `96kuv-bif43` resolved `OQ-04`); Order 05 reuses that exact re-queue branch rather than building a second loop. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `qualifies_for_quick_auto_approval` to `agent_workflows/quick_pipeline.py`.
2. `E-02`: Wire Part 2 quick auto-approval through `lifecycle_policy` in `agent_workflows/runner_shared.py::initialize_run_core` and `execute_item_core`.
3. `E-03`: Update `docs/artifact-lifecycles.md` for Part 2 quick auto-approval and fallback.
4. `E-04`: Add `tests/test_quick_pipeline_runner.py`, run pytest, mypy, `aw attention --check`, and `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart TD
    Rev["Plan reaches reviewed"] --> Opt{"Repo opt-in enabled or --full-auto?"}
    Opt -->|Neither| Stop1["Stop at reviewed (human approval required)"]
    Opt -->|Quick opt-in| Qual{"pipeline=quick, review_depth=simple, readiness approved, Section 3.2 passes?"}
    Qual -->|No| Stop2["Fallback to reviewed (tier, history, review record unchanged)"]
    Qual -->|Yes| Pol{"lifecycle_policy permits ipd:reviewed->auto-approved?"}
    Pol -->|No| Stop3["Stop at reviewed (policy-closed)"]
    Pol -->|Yes| Clear["Set auto-approved and emit ipd-auto-approved"]
    Clear --> ReQ["Re-queue action=execute in separate isolated lane worktree"]
```

## Deferred / out of scope (with reason)

- Part 1 schema, CLI `aw ipd quick`, and plan-side bug release-gate check: owned by prerequisite children `90bof-xow27` (Order 01), `39zuj-qah75` (Order 02), and sibling `29mem-vag24` (Order 03).
  - Carrier: 90bof-xow27, 39zuj-qah75, 29mem-vag24
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): owned by sibling child `69xaf-fov13` (Order 04).
  - Carrier: 69xaf-fov13
- Full end-to-end Part 2 runner simulation tests (`AC-04`, `AC-06`, `AC-07`) and whole-Set verification: owned by follow-on child `47rut-naz27` (Order 06).
  - Carrier: 47rut-naz27

## Scope check

- Over-scope: none. Only `quick_pipeline.py`, `runner_shared.py`, `docs/artifact-lifecycles.md`, and `tests/test_quick_pipeline_runner.py` are modified.
- Under-scope: none. Every Part 2 runner qualification check, `lifecycle_policy` integration, and fallback guarantee is covered here; multi-turn run-ledger and worktree simulation tests follow in Order 06 (`47rut-naz27`).

## Required tests / validation

- `python3 -m pytest -v tests/test_quick_pipeline_runner.py` (`V-01`, `V-02`, `V-04`).
- `python3 -m mypy agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates `docs/artifact-lifecycles.md` per spec `96kuv-bif43` Section 7.2 Order 03. No changes to approved specification `96kuv-bif43`.

## Open questions

### OQ-01: Part 2 auto-approval scope relative to shipped --full-auto (spec 96kuv-bif43 OQ-05)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Specification `96kuv-bif43` `OQ-05` remains open and non-blocking for Part 1, with four options: (a) recommended (strength: moderate): allow a qualifying `simple` quick plan to auto-approve even without `--full-auto`, behind an explicit off-by-default per-repository opt-in governed by `96neb-muh63` `lifecycle_policy`; (b) keep `--full-auto` unchanged and record analytics only; (c) tighten `--full-auto` so only qualifying quick plans auto-approve; or (d) drop Part 2. This plan is drafted to implement recommended Option (a) upon maintainer confirmation at human approval (`Status: approved`). If the maintainer chooses (b) or (c), revise `E-02`/`E-03`/`E-04` and sibling `47rut-naz27` before approving; if the maintainer chooses (d), retire this plan and `47rut-naz27` to `not-executed` and Part 1 stands complete on its own. RESOLVED 2026-12-12 by the user via /askme: Option (a), allow qualifying quick plans to be cleared automatically without `--full-auto` only when the repository explicitly enables it and its automation policy permits it; keep the existing `--full-auto` behavior. No reason was given.
- Carrier-Declined: resolved by maintainer at human approval of this plan (confirming Option (a), revising to (b) or (c), or retiring this plan and `47rut-naz27` to not-executed for (d)); upstream approved spec `96kuv-bif43` `OQ-05` already records the decision surface.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k qualifies tests/test_quick_pipeline_runner.py` confirming `qualifies_for_quick_auto_approval` returns True only when `pipeline == "quick"`, `review_depth == "simple"`, `is_plan_review_approved` is True, and all Section 3.2 rules pass on current text, and returns False without mutating plan state otherwise. Code path: `agent_workflows/quick_pipeline.py::qualifies_for_quick_auto_approval` (added by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -k "auto_approve or fallback or policy" tests/test_quick_pipeline_runner.py` confirming `initialize_run_core` and `execute_item_core` auto-approve qualifying plans to `auto-approved` (never `approved`), emit `ipd-auto-approved`, re-queue `execute`, and stop at `reviewed` when `readiness` is `no-go`, `review_depth` is `standard`, `pipeline` is not `quick`, a Section 3.2 rule fails, or `lifecycle_policy` denies `ipd:reviewed->auto-approved`. Code path: `agent_workflows/runner_shared.py::initialize_run_core` and `execute_item_core` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff --stat -- docs/artifact-lifecycles.md` and regex check output confirming zero em or en dashes in the modified sections of `docs/artifact-lifecycles.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_quick_pipeline_runner.py` (0 failures across all Part 2 auto-approval, policy-denial, and separate-attempt re-queue cases; `96kuv-bif43 AC-06`, `96kuv-bif43 AC-07`), `python3 -m mypy agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `Scope-Paths` (plus this plan) were committed via `aw commit 21wid-qam78 -- <paths>`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`, confirming the `OQ-05` disposition in `OQ-01` above; never auto-execute while `OQ-01` is unconfirmed) and after prerequisites `53kuj-pem47` (`34var-nim29` pilot), `54rus-hug83` (Set `lifepol`), `90bof-xow27` (Order 01), and `39zuj-qah75` (Order 02) are `executed`. Before beginning work, run `aw ipd begin 21wid-qam78 --actor <agent/model>` to freeze scope and base HEAD. Scope fence (declared `scope_paths` in `.aw/records/meta/21wid-qam78.jsonl`, inspected with `aw show 21wid-qam78`): `agent_workflows/quick_pipeline.py`, `agent_workflows/runner_shared.py`, `docs/artifact-lifecycles.md`, `tests/test_quick_pipeline_runner.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 21wid-qam78 -- <paths>`; never push. Finalize only through `aw ipd finalize 21wid-qam78 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
