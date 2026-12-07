---
id: 67gir-mun66
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/67gir-mun66.jsonl; use `aw show 67gir-mun66`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Admit --type prompt on aw run and align refusal text with spec 76hik-sih74 2.1

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `88wuz-zar83` by admitting `--type prompt` on `aw <host> run` (`all`, mixed-type sweeps, and named prompt selectors) across OpenCode (`oc`), Antigravity (`agy`), and Kiro (`kiro`), enforcing explicit `--type` scoping on named selectors, wiring prompt path resolution into the shared typed-selection and pre-queue gates in `agent_workflows/runner_shared.py`, and aligning all `--type` refusal messages and command-line interface (CLI) help text with specification `76hik-sih74` Section 2.1.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Admit `prompt` in runnable type sets and typed path resolution

- [x] E-01 Admit `"prompt"` in the shared queueable-type gates, explicit named-selector `--type` filtering, and typed path resolvers inside `agent_workflows/runner_shared.py`.
  1. Add `"prompt"` to `QUEUEABLE_TYPES` so its value is `frozenset({"ipd", "spec", "backlog", "prompt"})`.
  2. Set `RUN_TYPE_ALLOWED_OUTSIDE_REVIEW = QUEUEABLE_TYPES` (or `frozenset({"ipd", "spec", "backlog", "prompt"})`) so `refuse_type_scoping_outside_the_review_sweep` admits `--type prompt` on `all`, mixed-type sweeps such as `all --type ipd --type spec --type prompt`, and named prompt selectors (`--type prompt <file>` and `--type prompt <id6>`).
  3. Extend `resolve_selected_artifact_paths` to resolve prompt IDs by checking `manifest["prompts"]` first (`repo / file`) and falling back to `resolve_prompt_item(repo, id6)`. Append resolved prompt paths to `all_paths` and never to `plan_paths`, so `enforce_dependency_preflight` inspects Implementation Plan Documents (IPDs) only while `enforce_mixed_type_gate` sees every prompt path and enforces `[RUN-MIXED-TYPES]`.
  4. Extend `enforce_no_active_runner_conflict` in all three typed branches: recognize `.prompt.md` files (mapping `record_type="prompt"`), resolve prompt IDs from `manifest["prompts"]` or `resolve_prompt_item(repo, id6)` alongside `plans`, `specs`, and `backlog`, and add a `manifest["prompts"]` fallback branch (`cfg = pr_info.get("file", "")`, `st = pr_info.get("status", "pending")`, `tree = "prompts"`) when building fallback `attention.Item` rows.
  5. Update the fallback path-lookup guard in `enforce_freeze_time_refusal` from `atype in ("ipd", "spec", "backlog")` to `atype in QUEUEABLE_TYPES` so `queue_artifact_path` fallback resolution covers `"prompt"` entries consistently.
  6. In `_initialize_run_core_once`, immediately after `expand_selectors_fn(...)` and ahead of selector-filter / dependency-closure steps, when `--type` was explicitly supplied (`bool(getattr(args, "types", None))`) and the selector is neither a review sweep nor `all`, filter `queue_ids` to items whose resolved type from `lookup_manifest_artifact(manifest, repo, id6)` is in `run_types`; if none match, raise `DriverError` naming the selector, requested `--type` value(s), and mismatched item(s)/type(s) before creating any durable run directory. Leave untyped named selectors (`not getattr(args, "types", None)`) unfiltered so direct file paths and bare `id6`s resolve across all known types per specification `76hik-sih74` Section 2.3.
  - Depends on: none
  - Expected outcome: `QUEUEABLE_TYPES` and `RUN_TYPE_ALLOWED_OUTSIDE_REVIEW` both contain `"ipd"`, `"spec"`, `"backlog"`, and `"prompt"`; `resolve_selected_artifact_paths` resolves prompt IDs into `all_paths` with empty `unresolved` and IPD-only `plan_paths`; explicit `--type` scopes named selectors instead of silently queueing mismatched types; mixed selections containing prompts trigger `[RUN-MIXED-TYPES]` without `--allow-mixed` and freeze all selected types with `--allow-mixed`; active-runner conflict detection (including fallback table rows) and freeze-time fallback resolution recognize prompt entries.
  - Execution state: performed

### Task group 2: Align `--type` refusal text and CLI help with specification `76hik-sih74` Section 2.1

- [x] E-02 Update the `--type` refusal messages, empty-sweep error text, and `RUN_POLICY_FLAGS` help text in `agent_workflows/runner_shared.py` to align with specification `76hik-sih74` Sections 2.1, 2.2, 2.4a, and 3.2 through 3.6.
  1. In `refuse_type_scoping_outside_the_review_sweep`, replace the stale refusal text that claims only `reviews` is type-scoped, that the manifest is compiled from plans trees only, that spec `52zoy-zeg35` owns unbuilt scoping, and that suggests `aw <host> run reviews --type <unsupported>`. State instead that `--type <unsupported>` names non-runnable record type(s) under specification `76hik-sih74` Sections 2.1 and 3.6, list the queueable types admitted outside `reviews` in `RUN_TYPE_CHOICES` order (`ipd, spec, backlog, prompt`), state that `research`, `release`, and `walkthrough` cannot be queued by `aw <host> run`, and end with `"No work started"`.
  2. In `refuse_unrunnable_selected_types` (the defense-in-depth backstop after `enforce_mixed_type_gate`), replace the stale refusal text that claims queue entries are plan-shaped and that per-type dispatch under spec `52zoy-zeg35` is not built. Keep `--type <unrunnable>` and `Selected: <named>`, state that `aw <host> run` queues `ipd, spec, backlog, prompt` while `research`, `release`, and `walkthrough` are non-runnable record types per specification `76hik-sih74` Sections 2.1 and 3.6, and end with `"No work started, and nothing durable was created"`.
  3. In `refuse_unsweepable_run_types`, keep `RUN_TYPE_SWEEPABLE = frozenset({"ipd", "spec"})` and preserve the required substring `"needs-review sweep can enumerate only"` (checked by `tests/test_typed_queue_entries.py::TestSelectionAndEntryShape.test_sweep_selectors_type_scoping`). Remove the stale `"Spec 52zoy-zeg35 (universal artifact dispatch) owns the remainder"` sentence; state instead that only `ipd` and `spec` have a review action under specification `76hik-sih74` Sections 2.1, 2.4a, and 3.2 through 3.6, note that runnable non-review types (`backlog`, `prompt`) are selected via `all` or named selectors rather than `reviews`, and end with `"No work started"`.
  4. In `RUN_POLICY_FLAGS` for `--type`, update the `help` string to state that `all` and named selectors accept `ipd`, `spec`, `backlog`, and `prompt`, that `reviews` enumerates `ipd` and `spec` (the only types with a review action), and that non-runnable record types (`research`, `release`, `walkthrough`) from specification `76hik-sih74` Section 2.1 are refused by name.
  5. In `expand_selectors` (the `all` branch), preserve `"No actionable pending IPDs found in repository"` when `effective == RUN_TYPE_DEFAULT`, and raise `DriverError(f"No actionable {', '.join(effective)} items found in repository")` when `effective != RUN_TYPE_DEFAULT` and no actionable items match.
  - Depends on: E-01
  - Expected outcome: Every `--type` refusal message and `--type` help string accurately reflects specification `76hik-sih74` Section 2.1 and shipped queueable types (`ipd`, `spec`, `backlog`, `prompt`), contains no stale `52zoy-zeg35` unbuilt-dispatch claim or broken `reviews --type research` command, preserves `"needs-review sweep can enumerate only"` for review-sweep refusals, and reports non-default empty `all --type ...` sweeps accurately.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Add behavioral tests in `tests/test_prompt_runner.py` and `tests/test_typed_queue_entries.py` covering `--type prompt` admission, named-selector `--type` filtering, mixed-type gating with prompts, prompt conflict/freeze-time fallback resolution, and spec-aligned refusals (observable behavior only; no source-reading or Abstract Syntax Tree (AST) assertions).
  1. In `tests/test_prompt_runner.py` (seeding valid `approved` IPDs and `to-review` specs via `tests.record_builder.RecordBuilder` so freeze-time preflight passes cleanly), test `aw oc run` and `aw agy run` with `--prepare-only --unattended` (and shared helpers) for:
     - `all --type prompt` freezing the pending tracked prompt entry (`artifact_type == "prompt"`, `action == "execute"`, `options["types"] == ["prompt"]`);
     - `<prompt-file> --type prompt` and `<prompt-id6> --type prompt` freezing the tracked prompt entry, and `<plan-id6> --type prompt` refusing with a mismatched-type error (no run directory created);
     - `all --type ipd --type spec --type prompt` without `--allow-mixed` refusing with `[RUN-MIXED-TYPES]` (and leaving no run directory) and with `--allow-mixed` freezing all three types (`ipd`, `spec`, `prompt`) into `state["queue"]`;
     - `<plan-id6> <prompt-id6>` without `--type` and without `--allow-mixed` refusing with `[RUN-MIXED-TYPES]`, and `runner_shared.resolve_selected_artifact_paths` placing the prompt path in `all_paths`, excluding it from `plan_paths`, and returning `unresolved == ()`;
     - `runner_shared.enforce_no_active_runner_conflict` detecting an active prompt conflict (including fallback row rendering with `tree == "prompts"` when `item_for_path` returns `None`) and `runner_shared.enforce_freeze_time_refusal` resolving a `"prompt"` queue entry via `queue_artifact_path` fallback when `configured_file` is empty;
     - `all --type prompt` on a repository with no pending prompts raising `DriverError` naming `prompt` rather than `IPDs`.
  2. In `tests/test_typed_queue_entries.py`, add tests across both `oc` and `agy` verifying:
     - `reviews --type prompt` raises `RunFlagRefusal` containing `"needs-review sweep can enumerate only"`, `"prompt"`, and no `"52zoy-zeg35"` substring;
     - `all --type research`, `all --type release`, `all --type walkthrough`, and `<plan-id6> --type research` each raise `RunFlagRefusal` before creating a run directory, citing specification `76hik-sih74` Section 2.1, naming the refused type and runnable types (`ipd`, `spec`, `backlog`, `prompt`), and containing neither `"52zoy-zeg35"` nor `"plans trees only"` nor `"reviews --type research"`;
     - `runner_shared.refuse_unrunnable_selected_types` returns `None` for `("prompt",)` and raises `RunFlagRefusal` aligned with specification `76hik-sih74` Section 2.1 (and free of `"52zoy-zeg35"` and `"plan-shaped"`) for `"research"`, `"release"`, and `"walkthrough"`.
  - Depends on: E-02
  - Expected outcome: Behavioral tests pass across `oc` and `agy` for every admitted `--type prompt` flow, explicit named-selector `--type` filtering, mixed-type gate enforcement with prompts, active-conflict and freeze-time fallback resolution for prompts, and spec-aligned refusal for `reviews --type prompt` and non-runnable record types (`research`, `release`, `walkthrough`).
  - Execution state: performed

- [x] E-04 Run static type checking, targeted pytest suites, the bare core pytest suite, and leak scanning, then commit path-scoped via `aw commit 67gir-mun66 -- <changed paths>`.
  - Depends on: E-03
  - Expected outcome: `python3 -m mypy agent_workflows/runner_shared.py`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::RUN_TYPE_CHOICES` already declares all seven canonical type names from specification `76hik-sih74` Sections 2.1 and 2.2 in normative order: `("ipd", "spec", "backlog", "prompt", "research", "release", "walkthrough")`.
- `agent_workflows/runner_shared.py::QUEUEABLE_TYPES` and `agent_workflows/runner_shared.py::RUN_TYPE_ALLOWED_OUTSIDE_REVIEW` already admit `ipd`, `spec`, and `backlog` (`frozenset({"ipd", "spec", "backlog"})`), leaving `"prompt"` as the only runnable type missing from both sets.
- `agent_workflows/runner_shared.py` already ships `populate_manifest_prompts`, `resolve_prompt_item`, `lookup_manifest_artifact` (`prompts` branch), `expand_selectors` (`all` with `"prompt"` in `effective`, `.prompt.md` path lookup, and prompt `id6` lookup), `queue_artifact_path` (`atype == "prompt"`), `enforce_freeze_time_refusal` (`atype == "prompt"` body check), and `execute_item_core` (`is_prompt_execution`).
- All three host runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/kiro.py`) register `--type` via `runner_shared.register_run_policy_flags` and freeze runs via `runner_shared.initialize_run_core`, so updating `agent_workflows/runner_shared.py` applies uniformly to all three hosts without editing individual host driver modules.
- `agent_workflows/run_selection_policy.py` already maps resolver type `"prompts"` to spec type `"prompt"` (`SPEC_TYPE_BY_RESOLVER_TYPE`), includes `"prompt"` in `SPEC_TYPE_ORDER` and `TYPE_LABELS` (`"Prompts"`), and maps non-terminal prompts to `ACTION_EXECUTE` and terminal prompts (`executed`, `superseded`, `not-executed`) to `ACTION_SKIP` in `action_for_status`.
- `agent_workflows/runner_shared.py` avoids adding new module-level first-party imports (currently importing `artifact_core`, `question_schema`, `runner_profiles`, and `render_stream`, and never importing any host runner); any other first-party imports inside functions remain function-local.
- `tests/test_typed_queue_entries.py::TestSelectionAndEntryShape.test_sweep_selectors_type_scoping` asserts `"needs-review sweep can enumerate only"` and `"backlog"` in the `RunFlagRefusal` raised by `reviews --type backlog`.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::QUEUEABLE_TYPES`, `RUN_TYPE_ALLOWED_OUTSIDE_REVIEW`, and `_initialize_run_core_once` | Both sets contain `frozenset({"ipd", "spec", "backlog"})` and omit `"prompt"`, causing `aw <host> run all --type prompt`, `all --type ipd --type spec --type prompt`, and `--type prompt <file>` to refuse before selection or queueing; additionally, `_initialize_run_core_once` does not enforce explicit `--type` filtering on named selectors after `expand_selectors_fn`, silently queueing mismatched types (for example `<plan-id6> --type prompt`). |
| F-02 | `agent_workflows/runner_shared.py::resolve_selected_artifact_paths` | Resolves `plans`, `specs`, and `backlog` IDs only and omits `prompts`, placing every selected prompt ID into `selection.unresolved` instead of `selection.all_paths`; as a result, `enforce_mixed_type_gate` does not see prompts in mixed selections (such as `all --type ipd --type prompt` or `<plan-id6> <prompt-id6>`). |
| F-03 | `agent_workflows/runner_shared.py::enforce_no_active_runner_conflict` and `agent_workflows/runner_shared.py::enforce_freeze_time_refusal` | Both helpers list `ipd`/`spec`/`backlog` branches while omitting `prompt` (`.prompt.md`, `manifest["prompts"]` / `resolve_prompt_item`, and the fallback `attention.Item` branch in `enforce_no_active_runner_conflict`, plus `atype in ("ipd", "spec", "backlog")` in `enforce_freeze_time_refusal`). |
| F-04 | `agent_workflows/runner_shared.py::refuse_type_scoping_outside_the_review_sweep`, `refuse_unrunnable_selected_types`, `refuse_unsweepable_run_types`, and `RUN_POLICY_FLAGS` (`--type` row) | Refusal and help strings still carry stale pre-dispatch claims ("Only the needs-review sweep ... is type-scoped today", "compiled from the plans trees only", "A run queue entry is plan-shaped", "owned by spec 52zoy-zeg35 ... and is not built") and emit a broken recovery command (`aw <host> run reviews --type <unsupported>`) for non-reviewable types such as `research`, `release`, and `walkthrough`. |
| F-05 | `agent_workflows/runner_shared.py::expand_selectors` (`all` branch) | Raises `"No actionable pending IPDs found in repository"` even when `all --type prompt` (or another non-default `--type` selection) matches zero actionable items. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `"prompt"` to `QUEUEABLE_TYPES` and `RUN_TYPE_ALLOWED_OUTSIDE_REVIEW`, enforce explicit `--type` filtering on named selectors in `_initialize_run_core_once`, and wire `"prompt"` resolution into `resolve_selected_artifact_paths`, `enforce_no_active_runner_conflict` (all three typed branches), and `enforce_freeze_time_refusal` inside `agent_workflows/runner_shared.py`.
2. `E-02`: Align `refuse_type_scoping_outside_the_review_sweep`, `refuse_unrunnable_selected_types`, `refuse_unsweepable_run_types`, `RUN_POLICY_FLAGS` (`--type` help text), and empty non-default `all --type ...` error text in `agent_workflows/runner_shared.py` with specification `76hik-sih74` Section 2.1 (and Sections 2.2, 2.4a, 3.2 through 3.6).
3. `E-03`: Add behavioral tests in `tests/test_prompt_runner.py` and `tests/test_typed_queue_entries.py` verifying `--type prompt` admission, named-selector `--type` filtering, mixed-type gating with prompts, prompt conflict/freeze-time fallback handling, and spec-aligned refusal messages across `oc` and `agy`.
4. `E-04`: Run `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    START["Operator runs aw oc|agy|kiro run selector --type ..."] --> RES["resolve_run_types (default: ipd)"]
    RES --> ISREV{"Review sweep selector (reviews/review/to-review)?"}
    ISREV -->|Yes| SWEEP{"All types in RUN_TYPE_SWEEPABLE (ipd, spec)?"}
    SWEEP -->|No| REF1["RunFlagRefusal: refuse_unsweepable_run_types (exit 2, no durable state)"]
    SWEEP -->|Yes| EXP["expand_selectors (plans, specs, backlog, prompts)"]
    ISREV -->|No| OUT{"All types in QUEUEABLE_TYPES (ipd, spec, backlog, prompt)?"}
    OUT -->|No| REF2["RunFlagRefusal: refuse_type_scoping_outside_the_review_sweep (spec 76hik-sih74 2.1/3.6, exit 2)"]
    OUT -->|Yes| EXP
    EXP --> EMPTY{"Expanded IDs non-empty?"}
    EMPTY -->|No| ERR["DriverError (IPD default text or named-type empty message)"]
    EMPTY -->|Yes| NAMED{"Explicit --type on named selector?"}
    NAMED -->|Yes| FILT{"Any expanded IDs match run_types?"}
    FILT -->|No| ERR
    FILT -->|Yes| PATHS["resolve_selected_artifact_paths (plan_paths: IPDs only; all_paths: ipd, spec, backlog, prompt)"]
    NAMED -->|No| PATHS
    PATHS --> DEPS["enforce_dependency_preflight (plan_paths only)"]
    DEPS --> MIX{"enforce_mixed_type_gate (all_paths spans >1 type)?"}
    MIX -->|"Yes, unconfirmed"| REF3["DriverError: [RUN-MIXED-TYPES] (no work started)"]
    MIX -->|"No, or confirmed/--allow-mixed"| QCHK{"All types in QUEUEABLE_TYPES?"}
    QCHK -->|No| REF4["RunFlagRefusal: refuse_unrunnable_selected_types (spec 76hik-sih74 2.1/3.6)"]
    QCHK -->|Yes| FREEZE["enforce_no_active_runner_conflict -> build queue -> enforce_freeze_time_refusal -> freeze run"]
```

## Deferred / out of scope (with reason)

- Prompt `## Run contract` parsing and deterministic prompt contract verification (`PROMPT-*` finding codes from specification `76hik-sih74` Sections 3.5 and 4.10): tracked separately; tracked prompts continue executing through the shipped `execute_item_core` prompt path (`verification_status == "unavailable"`).
  - Carrier: 24qim-bev60
- One-shot `aw <host> prompt` gaps (`--text` flag, transport-only exit code, and specification `76hik-sih74` preamble alignment): tracked separately in Set `hostprompt` (from backlog item `26wog-yab82`).
  - Carrier: 83giy-nag36
- Amending stale prose in specification `52put-kuc22` Sections 0 and 6 (which still claim `--type spec` refuses to queue specs): tracked separately in open backlog item `90qug-did78`.
  - Carrier: 90qug-did78
- Making `research`, `release`, or `walkthrough` queueable work items under `QUEUEABLE_TYPES`: intentionally excluded by specification `76hik-sih74` Section 3.6, which defines those three types as non-runnable gray-skip record types rather than coding-runner work items.
  - Carrier-Declined: Specification 76hik-sih74 Section 3.6 designates research, release, and walkthrough as non-runnable record types rather than coding-runner work items, so refusing them in QUEUEABLE_TYPES is the intended final behavior.

## Scope check

- Over-scope: none. Only `agent_workflows/runner_shared.py` and two behavioral test modules (`tests/test_prompt_runner.py` and `tests/test_typed_queue_entries.py`) are modified. Individual host drivers (`oc.py`, `agy.py`, `kiro.py`), `run_selection_policy.py`, `docs/cli-output-contract.md`, and specification `76hik-sih74` already support the seven-type grammar and require no edits.
- Under-scope: none for backlog item `88wuz-zar83` under current `main`. `QUEUEABLE_TYPES` already admits `ipd`, `spec`, and `backlog`; this plan closes the remaining `--type prompt` admission gap (including explicit named-selector `--type` filtering, prompt path visibility into `enforce_mixed_type_gate`, active-runner conflict lookup and fallback rendering, and freeze-time fallback resolution) and aligns all `--type` refusal and help strings with specification `76hik-sih74` Section 2.1.

## Required tests / validation

- `python3 -m pytest tests/test_prompt_runner.py tests/test_typed_queue_entries.py tests/test_runner_shared.py tests/test_run_selection_policy.py tests/test_runner_active_conflict.py tests/test_freeze_time_refusal.py` (`V-01`, `V-02`, `V-03`).
- `python3 -m mypy agent_workflows/runner_shared.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

Specification `76hik-sih74` Sections 2.1, 2.2, 2.3, 2.4, 2.4a, 2.5, 3.5, and 3.6 and `docs/cli-output-contract.md` already specify the seven-type `--type` vocabulary (`ipd`, `spec`, `backlog`, `prompt`, `research`, `release`, `walkthrough`), the `all --type ipd --type spec --type prompt` mixed-type example, and the non-runnable disposition of `research`, `release`, and `walkthrough`; no specification or user-doc file edits are required. Stale prose in specification `52put-kuc22` Sections 0 and 6 remains tracked in open backlog item `90qug-did78`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_prompt_runner.py` exercising `runner_shared.initialize_run_core` (via `aw oc run` and `aw agy run` `--prepare-only --unattended`), `runner_shared.resolve_selected_artifact_paths`, `runner_shared.enforce_no_active_runner_conflict`, and `runner_shared.enforce_freeze_time_refusal` (`E-01`), proving: `all --type prompt`, `<prompt-file> --type prompt`, and `<prompt-id6> --type prompt` freeze queue entries with `artifact_type == "prompt"` and `action == "execute"`; `<plan-id6> --type prompt` refuses without creating a run directory; `all --type ipd --type spec --type prompt` refuses with `[RUN-MIXED-TYPES]` without `--allow-mixed` and freezes all three types with `--allow-mixed`; `<plan-id6> <prompt-id6>` without `--type` triggers `[RUN-MIXED-TYPES]`; `resolve_selected_artifact_paths` returns the prompt path in `all_paths`, excludes it from `plan_paths`, and returns empty `unresolved`; `enforce_no_active_runner_conflict` detects active prompt conflicts (including fallback `tree == "prompts"` rows); and `enforce_freeze_time_refusal` resolves a `"prompt"` entry via `queue_artifact_path` fallback when `configured_file` is empty.
  - Observed evidence: Ran `python3 -m pytest -v tests/test_prompt_runner.py` (seed 1409307230): `6 workers [12 items]` -> `............ [100%]`, `0 unlisted slow tests`, `12 passed in 3.19s` (exercising `test_type_prompt_all_and_named_selectors_and_mismatch_refusal[oc|agy]`, `test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths[oc|agy]`, `test_prompt_active_conflict_detection_and_fallback_row_rendering`, `test_freeze_time_refusal_resolves_prompt_via_queue_artifact_path_fallback`, and `test_empty_all_type_prompt_reports_prompt_not_ipds[oc|agy]`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste CLI help output from `python3 -m agent_workflows oc run --help` showing the updated `--type` description (`ipd`, `spec`, `backlog`, and `prompt` admitted outside `reviews`; `research`, `release`, and `walkthrough` refused as non-runnable record types per specification `76hik-sih74` Section 2.1), plus pytest output from `tests/test_typed_queue_entries.py` and `tests/test_prompt_runner.py` exercising `refuse_type_scoping_outside_the_review_sweep`, `refuse_unrunnable_selected_types`, `refuse_unsweepable_run_types`, and empty `all --type prompt` (`E-02`), proving each refusal aligns with specification `76hik-sih74` Section 2.1 without stale `52zoy-zeg35`, plans-only, or broken `reviews --type research` wording while preserving `"needs-review sweep can enumerate only"` for `reviews --type backlog` and `reviews --type prompt`.
  - Observed evidence: Ran `python3 -m agent_workflows oc run start --help | grep -A 10 -- "  --type TYPE"` (Note: `--type` is registered on the `start` subparser of `oc run`): `--type TYPE Scope selection to one or more artifact types (repeatable; e.g. --type ipd --type spec --type prompt selects the union). When omitted, sweeps select IPDs only: a type never joins 'reviews' or 'all' implicitly. 'all' and named selectors accept 'ipd', 'spec', 'backlog', and 'prompt'. 'reviews' enumerates 'ipd' and 'spec' (the only types with a review action). Non-runnable record types ('research', 'release', 'walkthrough') from specification 76hik-sih74 Section 2.1 are refused by name. Cannot be changed on --resume: the frozen value stands.` Ran `python3 -m pytest -v tests/test_typed_queue_entries.py` (seed 3571306257): `25 passed in 4.09s` (including `TestRunTypeRefusalsAlignedWithSpec` covering `reviews --type prompt`, `all --type research|release|walkthrough`, `<plan-id6> --type research`, and `refuse_unrunnable_selected_types`); and `python3 -m pytest -v tests/test_prompt_runner.py`: `12 passed in 3.19s` (including `test_empty_all_type_prompt_reports_prompt_not_ipds[oc|agy]`).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the full pass summary of `python3 -m pytest tests/test_prompt_runner.py tests/test_typed_queue_entries.py tests/test_runner_shared.py tests/test_run_selection_policy.py tests/test_runner_active_conflict.py tests/test_freeze_time_refusal.py` showing 0 failures and covering all added behavioral tests in `tests/test_prompt_runner.py` and `tests/test_typed_queue_entries.py` (`E-03`).
  - Observed evidence: Ran `python3 -m pytest tests/test_prompt_runner.py tests/test_typed_queue_entries.py tests/test_runner_shared.py tests/test_run_selection_policy.py tests/test_runner_active_conflict.py tests/test_freeze_time_refusal.py`: `NOTE: 1 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `297 passed in 14.60s`.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 67gir-mun66` commit hash.
  - Observed evidence: (1) `python3 -m mypy agent_workflows/runner_shared.py`: `Success: no issues found in 1 source file`. (2) Full core pytest suite via `aw suite`: `NOTE: 9401 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3919 passed, 1 skipped, 11 warnings in 77.06s (0:01:17)`. (3) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11476,"findings":0,"evidence":["leak-scan"],"next":null}`. (4) `aw commit 67gir-mun66 -m "Admit --type prompt on aw run and align refusal text with spec 76hik-sih74 2.1" -- agent_workflows/runner_shared.py tests/test_prompt_runner.py tests/test_typed_queue_entries.py`: `aw commit: committed 3 path(s): e0970f15c577dd0bf6cd6f6a4531ba9460b30252`. (5) `git status --short` after code/test commit: clean (empty output).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`); open questions: none open. Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/67gir-mun66.jsonl`): only the declared work files (`agent_workflows/runner_shared.py`, `tests/test_prompt_runner.py`, `tests/test_typed_queue_entries.py`) plus this plan file; justify any required edit outside `- Scope-Paths:` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Commit only through `aw commit 67gir-mun66 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 67gir-mun66 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
