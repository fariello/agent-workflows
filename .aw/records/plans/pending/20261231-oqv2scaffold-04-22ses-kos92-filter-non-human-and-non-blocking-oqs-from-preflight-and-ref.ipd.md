---
id: 22ses-kos92
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/22ses-kos92.jsonl; use `aw show 22ses-kos92`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Filter non-human and non-blocking OQs from preflight and refuse post-cutover v1

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update runner preflight question handling in `agent_workflows/runner_shared.py` so preflight skips non-human Open Question (OQ) owners (`open_questions.is_non_human_oq_owner`) always, skips `Blocking: no` items by default (preserving `--blocking-only` for backward compatibility and adding `--include-non-blocking` for opt-in collection), fails preflight cleanly before prompting when a queued post-cutover plan contains unvalidated legacy Markdown `### OQ-*` blocks, updates the `IPD-Q502` production-prompt guidance to point to `aw oq add <id6> --from-json <FILE|->`, amends specification `21bis-mex58` R1.2 to match the new default scope, and performs whole-Set verification across Set `oqv2scaffold`.

```mermaid
flowchart TD
    Queue["Resolved runner queue in initialize_run_core"] --> V2Check{"Post-cutover plan has legacy Markdown ### OQ-*?"}
    V2Check -- "Yes" --> FailPreflight["Fail preflight cleanly with aw oq add <id6> --from-json <FILE|-> remedy"]
    V2Check -- "No" --> Collect["collect_preflight_questions"]
    Collect --> OwnerCheck{"open_questions.is_non_human_oq_owner(owner)?"}
    OwnerCheck -- "Yes" --> Skip["Skip item (never halt human)"]
    OwnerCheck -- "No" --> BlockCheck{"blocking == True or include_non_blocking?"}
    BlockCheck -- "No" --> Skip
    BlockCheck -- "Yes" --> Prompt["Surface to human via v2 box renderer"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update preflight collection, validation, flags, and production prompts

- [ ] E-01 Update `agent_workflows/runner_shared.py::collect_preflight_questions`, `RUN_POLICY_FLAGS`, and `initialize_run_core`: (1) change the default of `collect_preflight_questions(..., blocking_only: bool = True)` so `Blocking: no` items are skipped by default while callers passing `blocking_only=False` still collect human-owned non-blocking questions; (2) skip any `v2` or legacy question whose owner satisfies `open_questions.is_non_human_oq_owner(owner)` regardless of `blocking_only`; (3) add `--include-non-blocking` (`dest="include_non_blocking"`) to `RUN_POLICY_FLAGS` while keeping `--blocking-only` registered for backward compatibility (updating `--blocking-only` help text to note it is the default and takes precedence if both flags are passed), and compute `blocking_only = True if getattr(args, "blocking_only", False) else not bool(getattr(args, "include_non_blocking", False))` in `initialize_run_core`.
  - Depends on: none
  - Expected outcome: Default `collect_preflight_questions(repo, queue)` and default `initialize_run_core` skip `Blocking: no` items and non-human owners (`executor`, `agent`, `worker`, `runner`, `bot`, `automation`), while `--include-non-blocking` (and explicit `blocking_only=False`) opts into human-owned non-blocking questions and `--blocking-only` stays registered across all runner hosts.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Add a preflight validation helper (for example `enforce_open_questions_v2_preflight(repo, queue)` called in `agent_workflows/runner_shared.py::initialize_run_core` before `collect_preflight_questions` when `not prepare_only` and `normalized_action != "validate"`) that checks queued non-terminal plans against `open_questions.plan_requires_v2_open_questions` and `ipd_lint.check_open_questions_list(..., enforce_v2=True, plan_id=id6)`: when any queued post-cutover plan carries an unvalidated legacy Markdown `### OQ-*` block or forbidden non-human owner (`IPD-Q503`), refuse preflight cleanly (without opening an interactive prompt) and report the offending plan ID, `IPD-Q503` diagnostic, and `aw oq add <id6> --from-json <FILE|->` remediation. Pre-cutover plans and repositories without `cutovers.open_questions_v2` stamped remain unaffected.
  - Depends on: E-01
  - Expected outcome: Unvalidated post-cutover legacy Markdown `### OQ-*` blocks in a queued plan fail runner preflight cleanly with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` guidance instead of rendering an unvalidated v1 prompt with no evidence list or recommendation.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Update the `IPD-Q502` Blunt Open Question rule lines in `agent_workflows/runner_shared.py::build_spec_production_prompt` and `agent_workflows/runner_shared.py::build_backlog_production_prompt` to instruct authoring agents to declare unresolved pre-execution human decisions with `aw oq add <id6> --from-json <FILE|->` (`blocking: true` in `aw.question/v2`, never legacy Markdown `### OQ-*` blocks), and update `tests/test_disguised_oq_and_attended_scaffold.py` to assert the updated `aw oq add` guidance.
  - Depends on: E-01
  - Expected outcome: Both production prompt builders direct agents to `aw oq add <id6> --from-json <FILE|->` (`blocking: true`) for `IPD-Q502`, and `tests/test_disguised_oq_and_attended_scaffold.py` passes.
  - Action receipt:
  - Execution state: pending

### Task group 2: Amend specification `21bis-mex58` R1.2 and add preflight tests

- [ ] E-04 Amend `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` section `R1.2` to record the maintainer-directed change from backlog `28wet-toy35`: default preflight sweeps collect blocking (`blocking: true`) human-owned open questions only (skipping `Blocking: no` items by default and always skipping non-human owners such as `executor`/`agent`), with `--include-non-blocking` opting into human-owned non-blocking questions and `--blocking-only` preserved as a backward-compatible flag.
  - Depends on: E-01
  - Expected outcome: Spec `21bis-mex58` R1.2 accurately reflects the shipped preflight default scope and opt-in flag without contradicting any other section.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Update existing `initialize_run_core` tests in `tests/test_question_preflight.py` that intentionally exercise non-blocking prompting to pass `include_non_blocking=True`, and add behavioral tests verifying: (1) default `collect_preflight_questions(repo, queue)` skips `Blocking: no` and non-human owners (`executor`, `agent`, `worker`, `runner`) across both `v2` and legacy questions while keeping human/role owners (`human`, `maintainer`, `plan author`, `test author`, empty), (2) `--include-non-blocking` and `--blocking-only` parity on both runner hosts (`oc` and `agy`), and (3) `initialize_run_core` fails preflight cleanly with `IPD-Q503` on a post-cutover plan containing a legacy Markdown `### OQ-*` block while allowing pre-cutover legacy plans. Then run whole-Set verification on combined `HEAD` covering all four children (`86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, `22ses-kos92`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted preflight, host-parity, lint, scaffold, doc-parity, and core-suite tests pass on combined `HEAD`, along with `aw check all`, `aw check citations`, and `aw sanitize --agent`.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::collect_preflight_questions` serves all runner hosts (`aw oc run`, `aw agy run`, `aw codex run`, `aw kiro run`) via `initialize_run_core`. `RUN_POLICY_FLAGS` registers host flags once for every runner host.
- Existing tests (`tests/test_question_preflight.py`, `tests/test_open_questions_runner_hosts.py`) use human/role `owner` values such as `"test author"`, `"plan author"`, `"maintainer"`, or empty/`"none"`. Filtering via `open_questions.is_non_human_oq_owner` (from child `54suy-gox90`) skips automated agent/executor notes without dropping valid human-owned questions.
- Amending `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` requires declaring the `.spec.md` path in `Scope-Paths` and explaining why in `## Spec / documentation sync` (per `.aw/records/plans/README.md`).
- Run tests bare with `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`).

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/runner_shared.py::collect_preflight_questions` | Defaults to `blocking_only=False` and does not inspect `owner` at all. | Runner preflight halts the human for `Blocking: no` / `Owner: executor` implementation notes rendered without evidence or recommendation. |
| F-02 | Medium | `agent_workflows/runner_shared.py::initialize_run_core` | Never checks post-cutover plans for unvalidated legacy Markdown `### OQ-*` blocks before starting interactive prompting. | A post-cutover plan with legacy Markdown OQs that bypassed `aw ipd set` still reaches interactive preflight prompting with empty v1 fields. |
| F-03 | Medium | `agent_workflows/runner_shared.py::build_spec_production_prompt`, `build_backlog_production_prompt` | Both prompt builders tell authoring agents to declare `- Blocking: yes` `OQ-*` items under `## Open questions` instead of `aw oq add <id6> --from-json <FILE|->`. | Automated plan production turns are instructed to write legacy v1 Markdown open questions. |
| F-04 | Low | `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (`R1.2`) | Spec R1.2 previously mandated prompting non-blocking open questions by default. | Changing the default preflight scope requires an explicit spec amendment to keep spec and implementation aligned. |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/runner_shared.py::collect_preflight_questions`, `RUN_POLICY_FLAGS`, and `initialize_run_core` to skip non-human owners (`open_questions.is_non_human_oq_owner`) always, skip `Blocking: no` by default, preserve `--blocking-only`, and add `--include-non-blocking`.
2. Add post-cutover legacy-Markdown OQ preflight refusal (`enforce_open_questions_v2_preflight`) in `agent_workflows/runner_shared.py::initialize_run_core` delegating to `open_questions.plan_requires_v2_open_questions` and `ipd_lint.check_open_questions_list(..., enforce_v2=True)`.
3. Update `IPD-Q502` guidance in `build_spec_production_prompt` and `build_backlog_production_prompt` to cite `aw oq add <id6> --from-json <FILE|->` (`blocking: true`), updating `tests/test_disguised_oq_and_attended_scaffold.py`.
4. Amend `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` R1.2.
5. Update and extend `tests/test_question_preflight.py` and execute whole-Set verification on combined `HEAD`.

## Deferred / out of scope (with reason)

- Changing parked mid-run worker question handling (`question_inbox.py`, `drain_parked_questions`), which already emits and validates `aw.question/v2` payloads under spec `95cah-bic45`.
  - Carrier-Evidence: .aw/records/specs/implemented/20261206-runneroq-01-95cah-bic45-standardized-open-questions-and-runner-prompt.spec.md

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly owns runner preflight logic, the amended spec R1.2, or the behavioral preflight and production-prompt tests.
- Under-scope: none. All runner hosts share `runner_shared.py`, so updating `collect_preflight_questions`, `RUN_POLICY_FLAGS`, `initialize_run_core`, and both production prompt builders covers every host uniformly.

## Required tests / validation

- Targeted suites: `python3 -m pytest tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py tests/test_disguised_oq_and_attended_scaffold.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py tests/test_record_builder.py tests/test_walktest_offline.py`.
- Whole-Set combined `HEAD` verification: bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`.

## Spec / documentation sync

- Amends `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` section `R1.2` (declared in `Scope-Paths`): backlog `28wet-toy35` changes the default preflight sweep from prompting all open questions (including `Blocking: no`) to prompting blocking human-owned open questions by default, with `--include-non-blocking` as opt-in and `--blocking-only` retained for compatibility. Updating R1.2 keeps the specification aligned with shipped runner behavior for downstream plans.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_question_preflight.py` and `tests/test_open_questions_runner_hosts.py` showing default `collect_preflight_questions` skips `Blocking: no` and non-human owners (`executor`, `agent`, `worker`, `runner`), `--include-non-blocking` opts into human-owned non-blocking items, and both `--include-non-blocking` and `--blocking-only` are registered in `RUN_POLICY_FLAGS` across `oc` and `agy`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_question_preflight.py` verifying that `initialize_run_core` fails preflight cleanly with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` guidance when a queued post-cutover plan contains an unvalidated legacy Markdown `### OQ-*` block, without opening an interactive prompt, while allowing pre-cutover legacy plans.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_disguised_oq_and_attended_scaffold.py` confirming both `build_spec_production_prompt` and `build_backlog_production_prompt` emit `aw oq add <id6> --from-json <FILE|->` guidance for `IPD-Q502`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` and `aw specs check` output showing R1.2 matches the shipped default-blocking-only preflight scope and `--include-non-blocking` / `--blocking-only` flags with zero drift.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner output on combined `HEAD` of targeted pytest (`tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py tests/test_disguised_oq_and_attended_scaffold.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py tests/test_record_builder.py tests/test_walktest_offline.py`), bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent` showing zero errors.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/runner_shared.py`, `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md`, `tests/test_question_preflight.py`, and `tests/test_disguised_oq_and_attended_scaffold.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 22ses-kos92 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 22ses-kos92 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.
