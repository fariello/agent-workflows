---
id: 21wid-qam78
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/21wid-qam78.jsonl; use `aw show 21wid-qam78`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Part 2 quick-pipeline auto-approval in runner_shared via lifecycle_policy

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement Part 2 of approved specification `96kuv-bif43` under the maintainer's 2026-12-12 `OQ-05` Option (a) resolution (`e3ebb605d`), once prerequisite Set `lifepol` (`96neb-muh63`) has executed (`34var-nim29` Order 09 `53kuj-pem47` already recorded `BUILD THE REST` on 2026-10-26). Add the strict boolean `quickpipe.auto_approve_without_full_auto` reader in `agent_workflows/config.py`, add the runner-side quick-pipeline qualification predicate in `agent_workflows/quick_pipeline.py`, wire quick auto-approval into `agent_workflows/runner_shared.py` through `lifecycle_policy` (`ipd:reviewed->auto-approved`) while keeping existing `--full-auto` behavior unchanged, keep non-qualifying and non-`simple` plans unchanged at `reviewed`, preserve turn and worktree isolation, update `docs/artifact-lifecycles.md`, and verify with unit tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Runner qualification predicate, lifecycle_policy integration, docs, and unit tests

- [x] E-01 Add the strict repository opt-in config reader in `agent_workflows/config.py` and the runner-side qualification predicate `qualifies_for_quick_auto_approval` in `agent_workflows/quick_pipeline.py` (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-08`).
  1. In `agent_workflows/config.py`, define `QUICKPIPE_AUTO_APPROVE_KEY = "auto_approve_without_full_auto"` beside `QUICKPIPE_EXCLUDED_PATHS_KEY` and add `quickpipe_auto_approve_without_full_auto(repo_root, *, warn=None) -> bool`, mirroring `quickpipe_excluded_paths`: read `.aw/config/project.json` under `quickpipe.auto_approve_without_full_auto`, default to `False` when absent, return `True` only when the value is strictly boolean `True` (`isinstance(val, bool) and val`), and emit a warning and return `False` on invalid JSON or non-boolean values (such as `"true"` or `1`). Never raise.
  2. In `agent_workflows/quick_pipeline.py`, implement `QuickQualification(NamedTuple)` and `qualifies_for_quick_auto_approval(repo_root, plan_path, *, state=None) -> QuickQualification` returning `(qualified: bool, reasons: Tuple[str, ...])`. When `state` is `None`, resolve the plan's `id6` (via `artifact_meta.read_mirror_id6` or filename `identity_parts`) and load authoritative metadata via `artifact_meta.read(id6, project_context=...)` (falling back to `artifact_meta.read_text` only when no metadata log exists), because post-cutover `.ipd.md` front matter holds only `id` and `status`. Load unified open questions via `open_questions.unified_open_questions(Path(repo_root), Path(plan_path), plan_text, artifact_id=id6)` so `format: v2` metadata-log blocking questions are never missed.
  3. Require ALL of the following on the plan's CURRENT text and metadata state (fail closed on any missing, unreadable, or unresolvable input):
     - `pipeline == "quick"` (from `state.fields["pipeline"]`),
     - recorded `review_depth == "simple"` (normalized lowercase from `state.fields["review_depth"]`, written into `.aw/records/meta/<id6>.jsonl` by gate review events via `aw meta log-review` / `aw reviews record`; never inferred or mutated by this function),
     - `plan_readiness.is_plan_review_approved(Path(plan_path))` returns `True` (attested approving readiness; `no-go` or absent readiness fails closed), and
     - `evaluate_plan_admission(plan_text, state=state, excluded_paths=config.quickpipe_excluded_paths(repo_root), open_questions=oqs).admitted` is `True` (all eight mechanical rules of Section 3.2 of spec `96kuv-bif43` pass on the current plan text, including `format: v2` blocking open questions).
  4. Keep the helper read-only: it must never alter `review_depth`, workflow history, review records, or plan status.
  - Depends on: none
  - Expected outcome: `config.quickpipe_auto_approve_without_full_auto` fails closed to `False` on absent or malformed values, and `qualifies_for_quick_auto_approval` evaluates every Part 2 condition on current plan text and metadata (including `format: v2` open questions) without mutating review tier or plan state (`96kuv-bif43 R-03`, `96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-08`).
  - Execution state: performed

- [x] E-02 Wire Part 2 quick-pipeline auto-approval into `agent_workflows/runner_shared.py` (`set_plan_approved`, `_initialize_run_core_once`, and `execute_item_core`) through `lifecycle_policy` under the resolved 2026-12-12 `OQ-05` Option (a) rule (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  1. Define `QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE = "auto-approved by quick-pipeline: review readiness and Section 3.2 admission cleared (not human approval)"` beside `FULL_AUTO_APPROVAL_MESSAGE` (keeping `FULL_AUTO_APPROVAL_MESSAGE` byte-identical for `test_full_auto_approval_message_reintroduced_constant_value_pin`). Extend `runner_shared.set_plan_approved` with optional keyword `actor: str | None = None` (defaulting to `labels.full_auto_actor`) so quick-pipeline clearance without `--full-auto` passes `actor=f"aw {host_key} run quick-pipeline"` (parenthesis-free automated actor valid under `attention_contract.actor_refusal`) and `message=QUICK_PIPELINE_AUTO_APPROVAL_MESSAGE` through the existing `lifecycle_policy.perform_policy_transition(site_id="full_auto.set_plan_approved", ...)` path without falsely attributing the approval to `--full-auto` and without changing `lifecycle_policy.AUTOMATED_TRANSITION_INVENTORY`. Preserve 2-arg legacy `set_plan_approved_fn(repo, id6)` test-double compatibility at call sites.
  2. Implement the resolved `OQ-05` Option (a) rule at both runner sites (`_initialize_run_core_once` queue-build site and `execute_item_core` post-review site): keep existing `--full-auto` behavior unchanged regardless of the quick-pipeline opt-in; when `--full-auto` is NOT active, a `reviewed` IPD (at post-review, strictly `disposition == "reviewed"` and `not item.get("rereview")`) qualifies for automated clearance ONLY when `config.quickpipe_auto_approve_without_full_auto(repo)` is `True` AND `quick_pipeline.qualifies_for_quick_auto_approval(repo, plan_path).qualified` is `True`, and then clears only when `lifecycle_policy` permits `ipd:reviewed->auto-approved` (never writing `approved`, preserving D65).
  3. On permitted clearance at post-review (`execute_item_core`), reuse the shipped re-queue path (`item["action"] = action_for(kind, "auto-approved")`, `item["status"] = "queued"` when `run_action != "review"`), set `item["auto_approved"] = True`, and emit the `ipd-auto-approved` event in `events.jsonl` so execution runs as a separate attempt in its own isolated lane worktree (`isolate_worktree`), keeping plan files, event-log history, review records, and E/V evidence intact.
  4. When qualification fails, the opt-in is off, or `review_depth != "simple"`, leave the plan unchanged at `reviewed` (preserving existing non-`--full-auto` runner behavior without altering `review_depth`, workflow history, review records, or setting `NEEDS_INPUT_KEY` on ordinary non-qualifying reviews). When a qualifying quick plan is refused by `lifecycle_policy` (`outcome is not None and not outcome.permitted`), match `39jox-yih87` E-02.2/E-02.3: keep status `reviewed`, do NOT re-dispatch `action: execute`, and at post-review set `item[NEEDS_INPUT_KEY] = True` and append `ipd-auto-approve-refused` to `events.jsonl`.
  - Depends on: E-01
  - Expected outcome: Qualifying `simple` quick plans auto-clear to `auto-approved` (attributed to `quick-pipeline`, never `--full-auto` or human `approved`) and queue for isolated execution only when both `quickpipe.auto_approve_without_full_auto` and `qualifies_for_quick_auto_approval` and `lifecycle_policy` allow it, existing `--full-auto` stays unchanged, and every non-qualifying or policy-denied plan stops cleanly at `reviewed` (`96kuv-bif43 R-04`, `96kuv-bif43 R-05`, `96kuv-bif43 R-07`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`, `96kuv-bif43 R-10`).
  - Execution state: performed

- [x] E-03 Update `docs/artifact-lifecycles.md` to document Part 2 quick-pipeline auto-approval, its off-by-default repository opt-in, its `lifecycle_policy` (`96neb-muh63`) governance, and standard-path fallback (`96kuv-bif43 R-05`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  1. Document the Part 2 auto-approval conditions (`pipeline: quick`, `review_depth: simple`, approving `readiness`, all eight Section 3.2 rules passing on current text, explicit repository opt-in, and `lifecycle_policy` permission on `ipd:reviewed->auto-approved`).
  2. Document that review and execution remain separate runner turns with execution in an isolated lane worktree, and that any failed condition falls back to `reviewed` without discarding history or review records.
  3. Proofread per `.aw/system/workflows/technical-writing/technical-writing.md` and verify zero em or en dashes (`GEMINI.md` Rule 3).
  - Depends on: E-02
  - Expected outcome: `docs/artifact-lifecycles.md` accurately documents Part 2 behavior with zero em or en dashes (`96kuv-bif43 R-05`, `96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  - Execution state: performed

- [x] E-04 Write unit tests in `tests/test_quick_pipeline_runner.py`, run verification checks, and commit path-scoped via `aw commit 21wid-qam78 -- <paths>` (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  1. Write unit tests in `tests/test_quick_pipeline_runner.py` exercising `config.quickpipe_auto_approve_without_full_auto`, `qualifies_for_quick_auto_approval`, and `runner_shared` (`_initialize_run_core_once` via `initialize_run_core` and `execute_item_core`) across: (a) config reader defaults to `False` when absent, reads `False`/`True`, and warns and returns `False` on non-boolean `"true"` or malformed JSON; (b) qualifying `simple` quick plan with approving readiness and opt-in enabled -> `auto-approved` (attributed to `quick-pipeline`, not `--full-auto`) + `ipd-auto-approved` event + re-queued `execute` at both queue-build and post-review; (c) default repo without opt-in -> stays `reviewed` without `--full-auto`, while `--full-auto` keeps working unchanged; (d) `readiness: no-go` -> stays `reviewed`; (e) `review_depth: standard` -> stays `reviewed` with `review_depth`, history, and review record unchanged; (f) missing `pipeline: quick` -> stays `reviewed`; (g) Section 3.2 violation edited after creation and unresolved `format: v2` metadata-log blocking open question -> stay `reviewed`; (h) `lifecycle_policy` denying `ipd:reviewed->auto-approved` -> stays `reviewed`, sets `needs_input=True`, logs `ipd-auto-approve-refused`, and does not re-dispatch; and (i) assertion that `approved` is never written by any quick-pipeline path (`96kuv-bif43 AC-05`).
  2. Run `python3 -m pytest tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_admission.py`, `python3 -m mypy agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  3. Commit only declared `scope_paths` (plus this plan) via `aw commit 21wid-qam78 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All runner and admission unit tests, mypy, bare full pytest, `aw attention --check`, and `aw sanitize --agent` pass, and a clean path-scoped commit lands (`96kuv-bif43 R-08`, `96kuv-bif43 R-09`).
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::_initialize_run_core_once` (queue-build, called by `initialize_run_core`) and `runner_shared.py::execute_item_core` (post-review) are the two shipped call sites where `full_auto` clears a `reviewed` plan via `set_plan_approved` and re-queues it as `action: execute`, `status: queued` with event `ipd-auto-approved`.
- `agent_workflows/config.py::quickpipe_excluded_paths` owns the `quickpipe` section of `.aw/config/project.json` (constants `QUICKPIPE_CONFIG_KEY`, `QUICKPIPE_EXCLUDED_PATHS_KEY`); adding `quickpipe_auto_approve_without_full_auto` there keeps all `quickpipe.*` config parsing in one module.
- Spec `34var-nim29` Order 09 (`53kuj-pem47`) executed on 2026-10-26 and recorded `maintainer decision via /askme: BUILD THE REST` in `34var-nim29`'s history (`aw show 34var-nim29 --history`), satisfying the MD-20 pilot gate.
- Spec `96neb-muh63` is being implemented by Set `lifepol` (`31dov-jij72`, `73gon-zom99`, `39jox-yih87`, `54rus-hug83`, `70suw-bas52`); depending on `executed:54rus-hug83` ensures `lifecycle_policy.evaluate_transition` and `lifecycle_policy.perform_policy_transition` are shipped and migrated across all runner hosts before this plan executes.
- Gate review events (`aw meta log-review` and `agent_workflows/reviews.py::record_review`) write `review_depth` and `readiness` into `.aw/records/meta/<id6>.jsonl`, readable via `artifact_meta.read` (`state.fields["review_depth"]`) and `plan_readiness.is_plan_review_approved`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `aw show 34var-nim29 --history` and executed plan `53kuj-pem47` | `34var-nim29` Order 09 (`53kuj-pem47`) is already `executed` and recorded `maintainer decision via /askme: BUILD THE REST`, satisfying spec `96kuv-bif43` Section 7.2's pilot prerequisite. |
| F-02 | Pending Set `lifepol` (`39jox-yih87`, `54rus-hug83`) and `agent_workflows/runner_shared.py` | Set `lifepol` introduces `agent_workflows/lifecycle_policy.py` and migrates `runner_shared.set_plan_approved` through `perform_policy_transition(site_id="full_auto.set_plan_approved", ...)`; sequencing Order 05 after `executed:54rus-hug83` avoids merge conflicts and lets quick-pipeline clearance reuse that exact policy-governed performer with an honest `quick-pipeline` actor and message. |
| F-03 | `agent_workflows/runner_shared.py::execute_item_core` | Contiguous review-then-execute dispatch in separate isolated turns is already shipped (spec `96kuv-bif43` resolved `OQ-04`); Order 05 reuses that exact re-queue branch rather than building a second loop. |
| F-04 | `agent_workflows/quick_pipeline.py::evaluate_plan_admission` and `agent_workflows/open_questions.py::unified_open_questions` | Calling `evaluate_plan_admission` with `open_questions=None` checks only legacy Markdown questions and misses `format: v2` blocking open questions in `.aw/records/meta/<id6>.jsonl`. `qualifies_for_quick_auto_approval` must pass `unified_open_questions(...)` and load `state` via `artifact_meta.read`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `quickpipe_auto_approve_without_full_auto` to `agent_workflows/config.py` and `qualifies_for_quick_auto_approval` to `agent_workflows/quick_pipeline.py`.
2. `E-02`: Wire Part 2 quick auto-approval through `lifecycle_policy` in `agent_workflows/runner_shared.py::set_plan_approved`, `_initialize_run_core_once`, and `execute_item_core`.
3. `E-03`: Update `docs/artifact-lifecycles.md` for Part 2 quick auto-approval and fallback.
4. `E-04`: Add `tests/test_quick_pipeline_runner.py`, run pytest, mypy, `aw attention --check`, and `aw sanitize --agent`, and commit path-scoped.

```mermaid
flowchart TD
    Rev["Plan reaches reviewed"] --> Opt{"Repo opt-in enabled or --full-auto?"}
    Opt -->|Neither| Stop1["Stop at reviewed (human approval required)"]
    Opt -->|--full-auto + readiness approved| Pol{"lifecycle_policy permits ipd:reviewed->auto-approved?"}
    Opt -->|Quick opt-in| Qual{"pipeline=quick, review_depth=simple, readiness approved, Section 3.2 passes?"}
    Qual -->|No| Stop2["Fallback to reviewed (tier, history, review record unchanged)"]
    Qual -->|Yes| Pol
    Pol -->|No| Stop3["Stop at reviewed (policy-closed; needs_input=True)"]
    Pol -->|Yes| Clear["Set auto-approved and emit ipd-auto-approved"]
    Clear --> ReQ["Re-queue action=execute in separate isolated lane worktree"]
```

## Deferred / out of scope (with reason)

- Part 1 schema, CLI `aw ipd quick`, and plan-side bug release-gate check: owned by prerequisite children `90bof-xow27` (Order 01), `39zuj-qah75` (Order 02), and sibling `29mem-vag24` (Order 03).
  - Carrier: 90bof-xow27, 39zuj-qah75, 29mem-vag24
  - Carrier-Evidence: .aw/records/plans/executed/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md
- Mechanical `--by-human` enforcement on `aw ipd set approved` (spec `96kuv-bif43` OQ-03): declined by the maintainer on 2026-12-12; optional sibling child `69xaf-fov13` (Order 04) was retired `not-executed`.
  - Carrier-Declined: spec 96kuv-bif43 OQ-03 declined by the maintainer on 2026-12-12; plan 69xaf-fov13 retired not-executed.
- Full end-to-end Part 2 runner simulation tests (`AC-04`, `AC-06`, `AC-07`) and whole-Set verification: owned by follow-on child `47rut-naz27` (Order 06).
  - Carrier: 47rut-naz27

## Scope check

- Over-scope: none. Only `config.py`, `quick_pipeline.py`, `runner_shared.py`, `docs/artifact-lifecycles.md`, and `tests/test_quick_pipeline_runner.py` are modified.
- Under-scope: none. Every Part 2 config reader, runner qualification check (including `format: v2` open questions), `lifecycle_policy` integration, and fallback guarantee is covered here; multi-turn run-ledger and worktree simulation tests follow in Order 06 (`47rut-naz27`).

## Required tests / validation

- `python3 -m pytest -v tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_admission.py` (`V-01`, `V-02`, `V-04`).
- `python3 -m mypy agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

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

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `python3 -m pytest -k "qualifies or auto_approve_without_full_auto" tests/test_quick_pipeline_runner.py` confirming `config.quickpipe_auto_approve_without_full_auto` fails closed to `False` on absent/non-boolean/malformed config and returns `True` only for strict boolean `True`, and `qualifies_for_quick_auto_approval` returns True only when `pipeline == "quick"`, `review_depth == "simple"`, `is_plan_review_approved` is True, and all Section 3.2 rules (including `format: v2` metadata-log blocking questions) pass on current text, returning False without mutating plan state otherwise. Code path: `agent_workflows/config.py::quickpipe_auto_approve_without_full_auto` and `agent_workflows/quick_pipeline.py::qualifies_for_quick_auto_approval` (added by E-01).
  - Observed evidence:
    ```text
    $ python3 -m pytest -k "qualifies or auto_approve_without_full_auto" tests/test_quick_pipeline_runner.py
    .............                                                            [100%]
    NOTE: 12 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    13 passed in 3.01s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest -k "auto_approve or fallback or policy or full_auto" tests/test_quick_pipeline_runner.py` confirming `_initialize_run_core_once` (via `initialize_run_core`) and `execute_item_core` auto-approve qualifying quick plans to `auto-approved` (attributed to `quick-pipeline`, never `--full-auto` or `approved`), emit `ipd-auto-approved`, re-queue `execute`, keep existing `--full-auto` unchanged when opt-in is off, and stop at `reviewed` when opt-in is off, `readiness` is `no-go`, `review_depth` is `standard`, `pipeline` is not `quick`, a Section 3.2 rule fails, or `lifecycle_policy` denies `ipd:reviewed->auto-approved` (emitting `ipd-auto-approve-refused` and setting `needs_input=True` without re-dispatch). Code path: `agent_workflows/runner_shared.py::set_plan_approved`, `_initialize_run_core_once`, and `execute_item_core` (updated by E-02).
  - Observed evidence:
    ```text
    $ python3 -m pytest -k "auto_approve or fallback or policy or full_auto" tests/test_quick_pipeline_runner.py
    ......................                                                   [100%]
    NOTE: 3 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    22 passed in 4.22s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff --stat -- docs/artifact-lifecycles.md` and regex check output confirming zero em or en dashes in the modified sections of `docs/artifact-lifecycles.md`.
  - Observed evidence:
    ```text
    $ git diff --stat -- docs/artifact-lifecycles.md
     docs/artifact-lifecycles.md | 74 +++++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 74 insertions(+)
    $ python3 -c "... regex [\u2013\u2014] on added lines of docs/artifact-lifecycles.md ..."
    added_lines=74 em_en_dash_hits=0
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste full verbose pytest output from `python3 -m pytest -v tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_admission.py` (0 failures across all Part 2 config, qualification, auto-approval, policy-denial, `AC-05` non-approval, and separate-attempt re-queue cases; `96kuv-bif43 AC-05`, `96kuv-bif43 AC-06`, `96kuv-bif43 AC-07`), `python3 -m mypy agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py` (exit 0), bare `python3 -m pytest` (0 failures), `aw attention --check` (exit 0), `aw sanitize --agent` (clean), and `git show --stat HEAD` confirming only declared `scope_paths` (plus this plan) were committed via `aw commit 21wid-qam78 -- <paths>`.
  - Observed evidence:
    Blocked solely by an external repository condition outside this plan: `aw attention --check` exited 1 due to two unrelated active lanes (`aw/lane/28sut-fag42` stranded and `aw/lane/70xoh-mug42` awaiting human answers); zero attention findings involve `21wid-qam78` or any path modified by this plan. Every other required check passed on commit `507b53595c25978f0b945b0ba1a6235aa33aebd4`:
    ```text
    $ python3 -m pytest -v tests/test_quick_pipeline_runner.py tests/test_quick_pipeline_admission.py
    6 workers [116 items]
    ........................................................................ [ 61%]
    ............................................                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 116 passed in 4.17s ==============================

    $ python3 -m mypy agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py
    Success: no issues found in 3 source files

    $ python3 -m pytest
    NOTE: 11691 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3708 passed, 1 skipped, 7 warnings in 23.56s
    PYTEST_RC=0

    $ aw attention --check
    aw/lane/28sut-fag42: attention.lane-stranded: STRANDED lane; plan 28sut-fag42; 2 commit(s) beyond base; worktree .aw/worktrees/28sut-fag42; run run-20261221T041742Z-912264: the lane holds work that is NOT reachable from HEAD. Recover it with `aw oc integrate 28sut-fag42`.
    aw/lane/70xoh-mug42: attention.lane-awaiting-human: AWAITING_HUMAN lane; plan 70xoh-mug42; 1 commit(s) beyond base; worktree .aw/worktrees/70xoh-mug42; run run-20261220T232021Z-2962121: lane is parked awaiting human answers; answer pending questions and resume the run rather than integrating directly. Answer with `aw runs answer run-20261220T232021Z-2962121` and resume the run (do not integrate directly).
    aw attention --check: 2 finding(s) detected across 4063 items.
    ATTN_RC=1

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12378,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git show --stat 507b53595c25978f0b945b0ba1a6235aa33aebd4
     agent_workflows/config.py           |   69 +++
     agent_workflows/quick_pipeline.py   |  140 +++++
     agent_workflows/runner_shared.py    |  317 ++++++++--
     docs/artifact-lifecycles.md         |   74 +++
     tests/test_quick_pipeline_runner.py | 1154 +++++++++++++++++++++++++++++++++++
     5 files changed, 1705 insertions(+), 49 deletions(-)
    ```
    Re-verified on combined `main` (`adb11ee4d`) after peer lanes cleared:
    - Targeted pytest: `116 passed in 4.55s` (exit 0).
    - `python3 -m mypy agent_workflows/config.py agent_workflows/quick_pipeline.py agent_workflows/runner_shared.py`: `Success: no issues found in 3 source files` (exit 0).
    - Bare `python3 -m pytest`: `3788 passed, 1 skipped, 7 warnings in 25.52s` (exit 0, 0 unlisted slow tests).
    - `aw attention --check --agent`: `{"outcome":"clean","exit":0,"findings":0}` (exit 0).
    - `aw sanitize --agent`: `{"outcome":"clean","exit":0,"checked":12489,"findings":0}` (exit 0).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or authorized automated clear (`Status: auto-approved`) and after prerequisites `53kuj-pem47` (`34var-nim29` pilot), `54rus-hug83` (Set `lifepol`), `90bof-xow27` (Order 01), and `39zuj-qah75` (Order 02) are `executed`. Open questions: none blocking (`OQ-01` was resolved by the maintainer on 2026-12-12 selecting Option (a)). Scope fence (declared `scope_paths` in `.aw/records/meta/21wid-qam78.jsonl`, inspected with `aw show 21wid-qam78`): `agent_workflows/config.py`, `agent_workflows/quick_pipeline.py`, `agent_workflows/runner_shared.py`, `docs/artifact-lifecycles.md`, `tests/test_quick_pipeline_runner.py` (plus this plan); justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-04`; never claim tests pass without running them. Commit only scoped changes with `aw commit 21wid-qam78 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` before execution and `aw ipd finalize` after execution (worker-role processes must not invoke `begin` or `finalize`, per `C-8`); outside a managed runner lane, run `aw ipd begin 21wid-qam78 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 21wid-qam78 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass` (never use a raw `git mv` to `executed/`).
