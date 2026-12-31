---
id: 22ses-kos92
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/22ses-kos92.jsonl; use `aw show 22ses-kos92`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Filter non-human and non-blocking OQs from preflight and refuse post-cutover v1

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update runner preflight Open Question (OQ) handling in `agent_workflows/runner_shared.py` so preflight always skips non-human owners (`open_questions.is_non_human_oq_owner`) and skips `Blocking: no` items by default (preserving `--blocking-only` for backward compatibility and adding `--include-non-blocking` for opt-in collection). Fail preflight cleanly with `runner_shared.DriverError` before prompting when a queued post-cutover Implementation Plan Document (IPD) violates `IPD-Q503` (unvalidated legacy Markdown `### OQ-*` blocks or forbidden non-human owners), update all three `IPD-Q502` production-prompt guidance lines to point to `aw oq add <id6> --from-json <FILE|->`, amend specification `21bis-mex58` (`R1.2` and `A1`) to match the new default scope, and perform whole-Set verification across Set `oqv2scaffold`.

```mermaid
flowchart TD
    Queue["Resolved runner queue in initialize_run_core"] --> V2Check{"Post-cutover plan fails IPD-Q503 (legacy ### OQ-* or non-human owner)?"}
    V2Check -- "Yes" --> FailPreflight["Raise DriverError with IPD-Q503 and aw oq add <id6> --from-json <FILE|->"]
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

- [x] E-01 Update `agent_workflows/runner_shared.py::collect_preflight_questions`, `RUN_POLICY_FLAGS`, and `initialize_run_core`. First, change the default of `collect_preflight_questions(..., blocking_only: bool = True)` so `Blocking: no` items are skipped by default while callers passing `blocking_only=False` still collect human-owned non-blocking questions. Second, skip any question whose owner satisfies `open_questions.is_non_human_oq_owner(owner)` regardless of `blocking_only` across all three collection branches: SQLite `v2` rows (`payload.get("owner") or row.get("owner")`), metadata-log replay fallback (`payload.get("owner") or rec.state.get("owner")`), and legacy Markdown (`oq.get("Owner")`). Third, register `--include-non-blocking` (`dest="include_non_blocking"`, `kind="bool"`, `implemented=True`, `owner="runner_shared.collect_preflight_questions"`, `resume_rule=RESUME_NONE_DEFAULT`) in `RUN_POLICY_FLAGS`, keep `--blocking-only` registered for backward compatibility (updating its help text to state it is now the default and takes precedence if both flags are passed), and compute `blocking_only = True if getattr(args, "blocking_only", False) else not bool(getattr(args, "include_non_blocking", False))` in `initialize_run_core`.
  - Depends on: none
  - Expected outcome: Default `collect_preflight_questions(repo, queue)` and default `initialize_run_core` skip `Blocking: no` items and non-human owners (`executor`, `agent`, `worker`, `runner`, `bot`, `automation`) across SQLite `v2`, log-replay fallback, and legacy Markdown branches, while `--include-non-blocking` (and explicit `blocking_only=False`) opts into human-owned non-blocking questions and `--blocking-only` stays registered across all runner hosts.
  - Action receipt: commit:08dc69758c5f4c68bd7a38b5bd43cee280fb0f22
  - Execution state: performed

- [x] E-02 Add a preflight validation helper `enforce_open_questions_v2_preflight(repo, queue)` called in `agent_workflows/runner_shared.py::initialize_run_core` immediately before `collect_preflight_questions` (when `not prepare_only` and `normalized_action != "validate"`, prior to `run_dir` creation). For every queued non-terminal `.ipd.md` plan (skipping non-plan items and terminal directories), resolve its date with `ipd_lint._resolve_state_date`, check `open_questions.plan_requires_v2_open_questions`, gather unified entries via `open_questions.unified_open_questions`, and evaluate `ipd_lint.check_open_questions_list(unified, enforce_v2=True, plan_id=id6)`. Collect all `IPD-Q503` diagnostics across the entire queue; if any exist, raise `runner_shared.DriverError` listing each offending plan ID, its `IPD-Q503` diagnostic, and the `aw oq add <id6> --from-json <FILE|->` remediation without opening an interactive prompt or creating a run directory. Leave pre-cutover plans and unstamped repositories unaffected.
  - Depends on: E-01
  - Expected outcome: Queued post-cutover plans carrying unvalidated legacy Markdown `### OQ-*` blocks or forbidden non-human owners raise `runner_shared.DriverError` with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` remediation before prompting or creating a run directory, while pre-cutover plans and unstamped repositories pass cleanly.
  - Action receipt: commit:08dc69758c5f4c68bd7a38b5bd43cee280fb0f22
  - Execution state: performed

- [x] E-03 Update all three `IPD-Q502` Blunt Open Question rule lines in `agent_workflows/runner_shared.py::build_spec_production_prompt` (both the `implementing` and `approved` branches) and `agent_workflows/runner_shared.py::build_backlog_production_prompt` to instruct authoring agents to declare unresolved pre-execution human decisions with `aw oq add <id6> --from-json <FILE|->` (`blocking: true` in `aw.question/v2`, never legacy Markdown `### OQ-*` blocks). Update `tests/test_disguised_oq_and_attended_scaffold.py` to assert the updated `aw oq add` guidance across `build_backlog_production_prompt` and both branches (`approved` and `implementing`) of `build_spec_production_prompt`.
  - Depends on: E-01
  - Expected outcome: All three production-prompt branches direct agents to `aw oq add <id6> --from-json <FILE|->` (`blocking: true`) for `IPD-Q502` instead of legacy `- Blocking: yes` Markdown `OQ-*` items, and `tests/test_disguised_oq_and_attended_scaffold.py` verifies all three branches and passes.
  - Action receipt: commit:08dc69758c5f4c68bd7a38b5bd43cee280fb0f22
  - Execution state: performed

### Task group 2: Amend specification `21bis-mex58` (`R1.2` and `A1`) and add preflight tests

- [x] E-04 Amend `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` sections `R1.2` and `A1` to record the maintainer-directed change from backlog `28wet-toy35`: default preflight sweeps collect blocking (`blocking: true`) human-owned open questions only (skipping `Blocking: no` items by default and always skipping non-human owners such as `executor`/`agent`), with `--include-non-blocking` opting into human-owned non-blocking questions and `--blocking-only` preserved as a backward-compatible flag.
  - Depends on: E-01
  - Expected outcome: Spec `21bis-mex58` sections `R1.2` and `A1` agree with each other and accurately reflect the shipped preflight default scope and opt-in flag without contradicting any other section.
  - Action receipt: commit:08dc69758c5f4c68bd7a38b5bd43cee280fb0f22
  - Execution state: performed

- [x] E-05 Update existing `initialize_run_core` tests in `tests/test_question_preflight.py` that intentionally exercise non-blocking prompting or unattended routing (including `test_a47_unattended_routing_and_checkpoint_consumption`, `test_v2_preflight_display_grouping_and_choice_number_mapping`, and `test_v2_preflight_record_persistence_mixed_plan_and_guards`) to pass `include_non_blocking=True`, and add behavioral tests verifying: (1) default `collect_preflight_questions(repo, queue)` skips `Blocking: no` and non-human owners (`executor`, `agent`, `worker`, `runner`) across SQLite `v2`, log-replay fallback, and legacy Markdown while keeping human/role owners (`human`, `maintainer`, `plan author`, `test author`, empty), (2) `--include-non-blocking` and `--blocking-only` parity across runner hosts (`oc`, `agy`, and `kiro`), and (3) `initialize_run_core` raises `DriverError` with `IPD-Q503` and `aw oq add` on a post-cutover plan containing a legacy Markdown `### OQ-*` block or non-human owner without opening a prompt while allowing pre-cutover legacy plans. Then run whole-Set verification on combined `HEAD` covering all four children (`86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, `22ses-kos92`).
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted preflight, host-parity, lint, scaffold, doc-parity, and core-suite tests pass on combined `HEAD`, along with `aw check all`, `aw check citations`, and `aw sanitize --agent`.
  - Action receipt: commit:08dc69758c5f4c68bd7a38b5bd43cee280fb0f22
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::collect_preflight_questions` serves all runner hosts (`aw oc run`, `aw agy run`, `aw codex run`, `aw kiro run`) via `initialize_run_core` and collects open questions across three branches: SQLite `v2` rows, metadata-log replay fallback (`_replay_v2_oq_records_fallback`), and legacy Markdown `doc.open_questions`. `RUN_POLICY_FLAGS` registers host flags once for every runner host with `resume_rule=RESUME_NONE_DEFAULT`.
- Whole-run preflight refusal gates in `initialize_run_core` (`enforce_freeze_time_refusal`, `enforce_orchestrator_shape_gate`) collect all findings across the queue and raise `runner_shared.DriverError` before creating a run directory or opening interactive prompts.
- `build_spec_production_prompt` emits its `IPD-Q502` Blunt Open Question rule in two branches (`spec_status == "implementing"` and the `approved` branch), alongside `build_backlog_production_prompt`.
- Existing tests (`tests/test_question_preflight.py`, `tests/test_open_questions_runner_hosts.py`, `tests/test_question_drain.py`) use human/role `owner` values such as `"test author"`, `"plan author"`, `"maintainer"`, or empty/`"none"`. Filtering via `open_questions.is_non_human_oq_owner` (from child `54suy-gox90`) skips automated agent/executor notes without dropping valid human-owned questions.
- Amending `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` requires declaring the `.spec.md` path in `scope_paths` and explaining why in `## Spec / documentation sync` (per `.aw/records/plans/README.md`).
- Run tests bare with `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`).

## Findings

| ID | Severity | Area | Evidence | Impact |
|---|---|---|---|---|
| F-01 | High | `agent_workflows/runner_shared.py::collect_preflight_questions` | Defaults to `blocking_only=False` and does not inspect `owner` in any of its three collection branches (SQLite `v2`, log-replay fallback, legacy Markdown). | Runner preflight halts the human for `Blocking: no` / `Owner: executor` implementation notes rendered without evidence or recommendation. |
| F-02 | Medium | `agent_workflows/runner_shared.py::initialize_run_core` | Never checks post-cutover plans for unvalidated legacy Markdown `### OQ-*` blocks or forbidden non-human owners before starting interactive prompting. | A post-cutover plan with legacy Markdown OQs that bypassed `aw ipd set` still reaches interactive preflight prompting with empty v1 fields. |
| F-03 | Medium | `agent_workflows/runner_shared.py::build_spec_production_prompt`, `build_backlog_production_prompt` | All three production-prompt branches (implementing spec, approved spec, open backlog) tell authoring agents to declare `- Blocking: yes` `OQ-*` items under `## Open questions` instead of `aw oq add <id6> --from-json <FILE|->`. | Automated plan production turns are instructed to write legacy v1 Markdown open questions. |
| F-04 | Low | `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (`R1.2`, `A1`) | Spec sections `R1.2` and `A1` previously mandated prompting non-blocking open questions by default. | Changing the default preflight scope requires amending both `R1.2` and `A1` together to keep spec requirements, acceptance criteria, and implementation aligned. |

## Proposed changes (ordered, validatable)

1. Update `agent_workflows/runner_shared.py::collect_preflight_questions` (all three branches: SQLite `v2`, log-replay fallback, legacy Markdown), `RUN_POLICY_FLAGS`, and `initialize_run_core` to skip non-human owners (`open_questions.is_non_human_oq_owner`) always, skip `Blocking: no` by default, preserve `--blocking-only` (with updated help text), and add `--include-non-blocking` (`resume_rule=RESUME_NONE_DEFAULT`).
2. Add post-cutover `IPD-Q503` preflight refusal (`enforce_open_questions_v2_preflight`) in `agent_workflows/runner_shared.py::initialize_run_core` raising `DriverError` before prompting or creating `run_dir`, delegating to `ipd_lint._resolve_state_date`, `open_questions.plan_requires_v2_open_questions`, `open_questions.unified_open_questions`, and `ipd_lint.check_open_questions_list(..., enforce_v2=True)`.
3. Update all three `IPD-Q502` guidance lines in `build_spec_production_prompt` (`implementing` and `approved` branches) and `build_backlog_production_prompt` to cite `aw oq add <id6> --from-json <FILE|->` (`blocking: true`), updating `tests/test_disguised_oq_and_attended_scaffold.py` to test all three branches.
4. Amend `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` sections `R1.2` and `A1`.
5. Update and extend `tests/test_question_preflight.py` and execute whole-Set verification on combined `HEAD`.

## Deferred / out of scope (with reason)

- Changing parked mid-run worker question handling (`question_inbox.py`, `drain_parked_questions`), which already emits and validates `aw.question/v2` payloads under spec `95cah-bic45`.
  - Carrier-Evidence: .aw/records/specs/implemented/20261206-runneroq-01-95cah-bic45-standardized-open-questions-and-runner-prompt.spec.md

## Scope check

- Over-scope: none. Every file in `scope_paths` directly owns runner preflight logic, the amended spec (`R1.2` and `A1`), or the behavioral preflight and production-prompt tests.
- Under-scope: none. All runner hosts share `runner_shared.py`, so updating `collect_preflight_questions`, `RUN_POLICY_FLAGS`, `initialize_run_core`, and all three production-prompt branches covers every host uniformly.

## Required tests / validation

- Targeted suites: `python3 -m pytest tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py tests/test_question_drain.py tests/test_disguised_oq_and_attended_scaffold.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py tests/test_record_builder.py tests/test_walktest_offline.py tests/test_records_readme_pointers.py tests/test_agents_section_records.py tests/test_retired_scaffold_readme_hashes.py`.
- Whole-Set combined `HEAD` verification: bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`.

## Spec / documentation sync

- Amends `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` sections `R1.2` and `A1` (declared in `scope_paths`): backlog `28wet-toy35` changes the default preflight sweep from prompting all open questions (including `Blocking: no`) to prompting blocking human-owned open questions by default, with `--include-non-blocking` as opt-in and `--blocking-only` retained for compatibility. Updating both `R1.2` and `A1` keeps the specification internally consistent and aligned with shipped runner behavior for downstream plans.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_question_preflight.py` and `tests/test_open_questions_runner_hosts.py` showing default `collect_preflight_questions` skips `Blocking: no` and non-human owners (`executor`, `agent`, `worker`, `runner`) across SQLite `v2`, log-replay fallback, and legacy Markdown branches, `--include-non-blocking` opts into human-owned non-blocking items, and both `--include-non-blocking` and `--blocking-only` are registered in `RUN_POLICY_FLAGS` across `oc`, `agy`, and `kiro`.
  - Observed evidence:
    Command: `python3 -m pytest -v tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py` (commit `08dc69758c5f4c68bd7a38b5bd43cee280fb0f22`, exit 0; covers `test_preflight_default_blocking_only_and_non_human_owner_filter_all_branches`, `test_host_flag_parity`, `test_a1_collector_scope`, `test_v2_preflight_collection_precedence_blocking_and_fallback`, and `oc`/`agy`/`kiro` runner-host tests):
    ```text
    Using --randomly-seed=3925552977
    6 workers [28 items]
    ............................                                             [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 28 passed in 5.37s ==============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_question_preflight.py` verifying that `initialize_run_core` raises `runner_shared.DriverError` with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` guidance when a queued post-cutover plan contains an unvalidated legacy Markdown `### OQ-*` block or forbidden non-human owner, without opening an interactive prompt or creating a run directory, while allowing pre-cutover legacy plans.
  - Observed evidence:
    Command: `python3 -m pytest -v tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py` (commit `08dc69758c5f4c68bd7a38b5bd43cee280fb0f22`, exit 0; covers `test_preflight_refuses_post_cutover_v1_and_non_human_owner_ipd_q503` verifying `DriverError` with `IPD-Q503` and `aw oq add <id6> --from-json <FILE|->` before prompting or creating `run_dir` on post-cutover legacy Markdown and non-human v2 owners while allowing pre-cutover, terminal, and unstamped plans):
    ```text
    Using --randomly-seed=3925552977
    6 workers [28 items]
    ............................                                             [100%]
    ============================== 28 passed in 5.37s ==============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste actual runner output of `python3 -m pytest tests/test_disguised_oq_and_attended_scaffold.py` confirming `build_spec_production_prompt` (both `approved` and `implementing` branches) and `build_backlog_production_prompt` emit `aw oq add <id6> --from-json <FILE|->` (`blocking: true`) guidance for `IPD-Q502` instead of legacy `- Blocking: yes` Markdown `OQ-*` items.
  - Observed evidence:
    Command: `python3 -m pytest -v tests/test_disguised_oq_and_attended_scaffold.py` (commit `08dc69758c5f4c68bd7a38b5bd43cee280fb0f22`, exit 0):
    ```text
    Using --randomly-seed=439639673
    6 workers [7 items]
    .......                                                                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 2.66s ===============================
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste `git show HEAD -- .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (or `git diff` on that path before committing) and `aw specs check` output showing both `R1.2` and `A1` match the shipped default-blocking-only preflight scope and `--include-non-blocking` / `--blocking-only` flags with zero drift.
  - Observed evidence:
    Command: `git show HEAD -- .aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md` (commit `08dc69758c5f4c68bd7a38b5bd43cee280fb0f22`, exit 0):
    ```diff
    diff --git a/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md b/.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md
    @@ -173,10 +173,15 @@
    -- **R1.2** The default scope MUST be every question that gates progress, not only `Blocking: yes`. Basis:
    -  `plan-review.md:543` NO-GOs on ANY open question, so a non-blocking OQ also gates progress, and a
    -  blocking-only sweep would leave the measured nine plans of 0.2 untouched. A `--blocking-only` flag MAY
    -  narrow it.
    +- **R1.2** Amended 2026-12-31 (backlog `28wet-toy35`, IPD `22ses-kos92`): the default pre-flight sweep
    +  scope MUST collect blocking (`blocking: true` / `Blocking: yes`) human-owned open questions only. The
    +  sweep MUST skip `Blocking: no` (`blocking: false`) items by default and MUST always skip open questions
    +  with non-human owners (such as `executor`, `agent`, `worker`, `runner`, `bot`, or `automation`, via
    +  `open_questions.is_non_human_oq_owner`) regardless of flags. An `--include-non-blocking` flag opts into
    +  collecting human-owned non-blocking open questions. The `--blocking-only` flag is preserved for backward
    +  compatibility as the default scope and takes precedence if both `--blocking-only` and
    +  `--include-non-blocking` are supplied. (Previously, R1.2 prompted all open questions by default, including
    +  `Blocking: no`, with `--blocking-only` narrowing the sweep.)
    @@ -564,11 +569,15 @@
    -- **A1** (R1.1, R1.2) A queue of artifacts carrying open questions produces a pre-flight batch containing
    -  ALL of them, including `Blocking: no` ones, and a `--blocking-only` run asks only the blocking subset.
    -  Assert on a FIXTURE queue of known shape, and separately re-derive the live `to-review` population at
    -  execution and report it as context. Do NOT assert against the nine plans of 0.2: they are all `approved`
    -  as of 2026-09-13, so a criterion naming them is already unsatisfiable.
    +- **A1** (R1.1, R1.2) Amended 2026-12-31 (backlog `28wet-toy35`, IPD `22ses-kos92`): a queue of artifacts
    +  carrying open questions produces a default pre-flight batch containing only blocking (`blocking: true` /
    +  `Blocking: yes`) human-owned open questions, skipping `Blocking: no` items by default and always skipping
    +  non-human owners (such as `executor` or `agent`) across all collection paths. Passing
    +  `--include-non-blocking` includes human-owned non-blocking open questions (while still skipping non-human
    +  owners), and `--blocking-only` remains registered for backward compatibility and takes precedence when
    +  combined with `--include-non-blocking`. Assert on a FIXTURE queue of known shape. Do NOT assert against
    +  the nine plans of 0.2: they are all `approved` as of 2026-09-13, so a criterion naming them is already
    +  unsatisfiable.
    ```
    Command: `aw specs check` (exit 0; zero findings on `21bis-mex58`):
    ```text
    aw specs check: 56 specs checked.
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: Paste actual runner output on combined `HEAD` of targeted pytest (`tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py tests/test_question_drain.py tests/test_disguised_oq_and_attended_scaffold.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py tests/test_record_builder.py tests/test_walktest_offline.py tests/test_records_readme_pointers.py tests/test_agents_section_records.py tests/test_retired_scaffold_readme_hashes.py`), bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent` showing zero errors.
  - Observed evidence:
    All commands executed on combined `HEAD` `08dc69758c5f4c68bd7a38b5bd43cee280fb0f22` (covering Set `oqv2scaffold` children `86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, `22ses-kos92`):
    1. Targeted pytest (`python3 -m pytest tests/test_question_preflight.py tests/test_open_questions_runner_hosts.py tests/test_question_drain.py tests/test_disguised_oq_and_attended_scaffold.py tests/test_open_questions_v2_enforcement.py tests/test_ipd_authoring.py tests/test_record_builder.py tests/test_walktest_offline.py tests/test_records_readme_pointers.py tests/test_agents_section_records.py tests/test_retired_scaffold_readme_hashes.py`, exit 0):
    ```text
    213 passed in 17.48s
    ```
    2. Bare `python3 -m pytest` (exit 0):
    ```text
    NOTE: 12623 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4072 passed, 1 skipped, 7 warnings in 29.70s
    ```
    3. `aw check all` (exit 0):
    ```text
    AW check  all                                                           22193 ms
    ✓ CONFORMS  4583 all checked
    Evidence
      plans  2   specs  1   prompts  6   research  152   backlog  2   walkthroughs  39   roadmaps  1   comms  1   releases  1   reviews  2083   other  2295
      errors  0   warnings  0   info  47
    ```
    4. `aw check citations` (exit 0):
    ```text
    0 unresolved citation(s) across 2 file(s) (113 checked)
    ```
    5. `aw sanitize --agent` (exit 0):
    ```text
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13094,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/runner_shared.py`, `.aw/records/specs/implemented/20260912-midrunqsurf-01-21bis-mex58-midrun-question-surfacing.spec.md`, `tests/test_question_preflight.py`, and `tests/test_disguised_oq_and_attended_scaffold.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Paste actual runner output for every test and command reported in `Observed evidence`; never claim un-run tests passed.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 22ses-kos92 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Lifecycle transition:** In a managed lane (`AW_EXECUTION_ROLE=worker`), report results and let the runner finalize. Outside a managed lane, run `aw ipd finalize 22ses-kos92 --actor <agent/model> --message "<summary>" --apply` after all validation passes; never hand-move this file with `git mv`.
