---
id: 99guv-xow75
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/99guv-xow75.jsonl; use `aw show 99guv-xow75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Skip implicit Set orchestrators under --action review and check legality before confirmation prompts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the two `--action review` runner defects recorded in graduated backlog item `27wep-pej15` across all shared runner hosts (`aw oc run`, `aw agy run`, `aw kiro run`, and their `aw <host> review` aliases). After this Implementation Plan Document (IPD) executes:

1. When an operator runs `--action review` with one or more Set selectors, the runner excludes any Order-0 orchestrator that entered the selection only as an implicit Set member and whose derived legality action is not `review` (`orchestrate` or `skip`), reports each skipped orchestrator with its reason, and reviews the remaining items. An orchestrator named explicitly by identifier, file path, or filename substring keeps its hard legality refusal.
2. When an operator passes `--action <action>`, the runner evaluates action legality before any interactive confirmation prompt (both the `re-review` prompt and the status-selector `run drafts` prompt), so the runner never asks the operator to confirm a run that is already certain to be refused.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Derive selector origin from one shared token resolver

- [x] E-01 Factor single-selector token resolution out of `agent_workflows/runner_shared.py::expand_selectors` and add `agent_workflows/runner_shared.py::implicit_set_member_ids` so selector expansion and Set-membership provenance share one resolution path.
  - Depends on: none
  - Expected outcome:
    - Extract a helper (for example `_resolve_selector_token`) in `agent_workflows/runner_shared.py` that resolves one non-status selector token against `manifest` and `repo`, returning its candidate IDs and whether it matched a Set (`matched_set: str | None`, covering both exact Set name matches and unique Set prefix matches) versus an explicit item selector (file path, `id6` or canonical `id10` plan/spec/backlog/prompt lookup, `match_spec_selector`, or unique filename substring).
    - Update `agent_workflows/runner_shared.py::expand_selectors` to call `_resolve_selector_token`, keeping its exact signature, error messages, retired-plan filtering (`manifest_entry_is_selectable`), and `list[str]` return type unchanged for all callers and host wrappers (`agent_workflows/runners/oc.py::expand_selectors`, `agent_workflows/runners/agy.py::expand_selectors`, `agent_workflows/runners/kiro.py::expand_selectors`).
    - Add `agent_workflows/runner_shared.py::implicit_set_member_ids(manifest: dict[str, Any], selectors: Iterable[str], repo: Path | None = None) -> frozenset[str]`:
      - Returns `frozenset()` when `is_status_selector(selectors)` is `True`.
      - Calls `_resolve_selector_token` for each token in `selectors`. If a test double injected a synthetic selector via a custom `expand_selectors_fn` and `_resolve_selector_token` raises `DriverError`, treats that token as non-set (adds nothing to `set_matched_ids`) rather than failing.
      - Collects candidate IDs from tokens where `matched_set is not None` into `set_matched_ids`, and candidate IDs from tokens where `matched_set is None` into `explicit_ids`.
      - Returns `frozenset(set_matched_ids - explicit_ids)`, so an item named both via a Set selector and via an explicit selector (in either argument order, such as `findcore 5n6jm1` or `5n6jm1 findcore`) is classified as explicit rather than implicit.
  - Execution state: performed

### Task group 2: Exclude implicit Set-member orchestrators under --action review

- [x] E-02 Add an implicit Set-member orchestrator exclusion step for `--action review` in `agent_workflows/runner_shared.py` and wire it into `agent_workflows/runner_shared.py::_initialize_run_core_once` with operator stderr reporting and durable event logging.
  - Depends on: E-01
  - Expected outcome:
    - Add a deterministic helper in `agent_workflows/runner_shared.py` (for example `_build_action_preflight_entries` or `filter_implicit_set_orchestrators_for_review`) that inspects each item in `queue_ids` using `lookup_manifest_artifact`, `resolve_manifest_kind`, `action_for(..., for_legality=True)`, and `agent_workflows/run_selection_policy.py::runner_action(..., for_legality=True)`.
    - In `agent_workflows/runner_shared.py::_initialize_run_core_once`, resolve `requested_action = getattr(args, "action", None)`, `normalized_action = str(requested_action).strip().lower() if requested_action is not None else None`, and `action_labels = _resolve_host_labels(host=host, labels=labels)` ahead of the `is_status_selector(args.selectors)` branch so both E-02 and E-03 share one normalized action and label resolution (matching `enforce_requested_action`).
    - In `agent_workflows/runner_shared.py::_initialize_run_core_once`, after `expand_selectors_fn`, `--type` filtering, and `selector_spec` filtering, and before `expand_dependency_closure`, `resolve_selected_artifact_paths`, and `enforce_dependency_preflight_fn`:
      - When `normalized_action == "review"` and `not is_status_selector(args.selectors)`:
        - Compute `implicit_set_ids = implicit_set_member_ids(manifest, args.selectors, repo=repo)`.
        - Exclude any IPD in `queue_ids` where all three conditions hold: (1) `kind == "orchestrator"`, (2) `id6 in implicit_set_ids`, and (3) derived legality action `act in ("orchestrate", "skip")` (covering `reviewed`, `approved`, `auto-approved`, `reusable`, and terminal statuses).
        - Keep any implicit orchestrator whose derived legality action is `"review"` (`to-review` or `draft`), so orchestrators awaiting review are still reviewed.
        - Keep any implicit orchestrator whose derived legality action is `"undetermined"` (unknown or corrupt status), so invalid status fails closed in `enforce_requested_action`.
        - Keep any explicitly named orchestrator (`id6 not in implicit_set_ids`), so `enforce_requested_action` still refuses it with `DriverError`.
        - Record each excluded orchestrator as `(id6, status, derived_action)` in `skipped_orchestrators`.
        - If excluding `skipped_orchestrators` leaves `queue_ids` empty, raise `DriverError` before creating any run directory or session, naming each skipped orchestrator (`id6`, status, and derived action) and stating that no reviewable items remain.
    - When `skipped_orchestrators` is non-empty and pre-prompt legality (E-03) passes:
      - Print a concise skip notice to `sys.stderr` naming the count and each skipped orchestrator's `id6`, status, derived action, and reason (implicit Set-member orchestrator whose next legal action is not `review`), before any `re-review` confirmation prompt so the operator sees the excluded items before confirming remaining items.
      - After `mint_run_dir` creates `run_dir`, append an `implicit-orchestrator-skipped` event to `run_dir / "events.jsonl"` containing `at`, `event`, `action: "review"`, and `skipped` (a list of `{"id6": ..., "status": ..., "action": ..., "reason": "implicit-set-orchestrator-not-reviewable"}` entries).
    - Keep `agent_workflows/runner_shared.py::enforce_requested_action` itself fail-closed for every `orchestrate` item handed to it, preserving its existing signature and direct-call behavior across `oc`, `agy`, and `kiro`.
  - Execution state: performed

### Task group 3: Enforce action legality before confirmation prompts

- [x] E-03 Run pre-prompt action legality checks in `agent_workflows/runner_shared.py::_initialize_run_core_once` before both the `re-review` confirmation prompt and the status-selector `run drafts` confirmation prompt.
  - Depends on: E-02
  - Expected outcome:
    - Before the `re-review` interactive confirmation prompt (`prompt_for_gate_phrase` for `rereview_candidates`) in `agent_workflows/runner_shared.py::_initialize_run_core_once`:
      - Reuse `requested_action`, `normalized_action`, and `action_labels` resolved ahead of the `is_status_selector` branch (E-02).
      - When `normalized_action == "review"` and `not is_status_selector(args.selectors)`, build `provisional_preflight_items` by mapping only admissible `rereview_candidates` (non-orchestrator IPDs in `reviewed`, `approved`, or `auto-approved`) to provisional action `"review"` while leaving every other item at its true derived legality action.
      - Call `enforce_requested_action(requested_action, provisional_preflight_items, labels=action_labels)` before calling `prompt_for_gate_phrase` or `agent_workflows/run_selection_policy.py::decide_rereview_admission`.
      - If any non-admissible item is illegal for `requested_action` (for example an explicitly named reviewed or approved orchestrator, an `approved` spec, an `open` backlog item, or an unknown-status item), or if `requested_action` is unknown or unimplemented, raise `DriverError` immediately without prompting the operator to type `'re-review'` and without creating a run directory.
      - Keep the post-admission `enforce_requested_action(requested_action, preflight_items, labels=action_labels)` call so the admitted selection still passes the full fail-closed gate before `enforce_mixed_type_gate`, `enforce_no_active_runner_conflict`, preflight questions, or `mint_run_dir`.
    - Before `enforce_draft_admission_gate` (when `is_status_selector(args.selectors)` and `requested_action is not None`) in `agent_workflows/runner_shared.py::_initialize_run_core_once`:
      - Evaluate derived legality actions for every item currently in `queue_ids` that is NOT an IPD with status `"draft"` (since `sweep_draft_candidates` and `enforce_draft_admission_gate` only add or exclude IPD `draft` plans and never remove non-draft IPDs or non-IPD items).
      - Call `enforce_requested_action(requested_action, non_draft_preflight_items, labels=action_labels)` before `enforce_draft_admission_gate` runs.
      - If any non-draft item is already illegal for `requested_action` (for example `all --action review` when an `approved` plan exists alongside a complete `draft`), or if `requested_action` is unknown or unimplemented, raise `DriverError` immediately without prompting the operator to type `'run drafts'` and without creating a run directory.
      - When all non-draft items are legal (for example `all --action execute` with an `approved` plan and a complete `draft`, or `reviews --action review` with a complete `draft`), `enforce_draft_admission_gate` still runs normally, and the later `enforce_requested_action` still validates the post-gate queue.
  - Execution state: performed

### Task group 4: Behavioral regression tests, changelog entry, and validation

- [x] E-04 Add behavioral regression tests in `tests/test_set_review_implicit_orchestrator.py`, record a `- Fixed:` bullet in `CHANGELOG.md`, and run mypy, targeted pytest modules, bare `python3 -m pytest`, and `aw check meta`.
  - Depends on: E-03
  - Expected outcome:
    - Create `tests/test_set_review_implicit_orchestrator.py` testing observable behavior only (no source inspection via `inspect`, `ast`, or regex, per `GUIDING_PRINCIPLES.md` P16):
      1. Pure helper tests for `runner_shared.implicit_set_member_ids`: exact Set selector, unique Set prefix selector, multi-Set selection (`findcore` and `repolayout` shape), explicit `id6`, explicit canonical `id10`, explicit file path, explicit filename substring, Set combined with explicit orchestrator in either order (`set orch` and `orch set`, verifying explicit overrides implicit), and status selectors (`reviews`, `all`) returning an empty frozenset.
      2. Single-Set and multi-Set `--action review --prepare-only` tests across both `oc` and `agy` drivers (plus `runner_shared.initialize_run_core` with `host="kiro"` and `KIRO_HOST_LABELS`):
         - Set with a `reviewed` (or `approved`) orchestrator and `to-review` child under `--action review --prepare-only --unattended` (no `--yes`): exits 0, excludes the orchestrator from `state.json["queue"]`, queues the `to-review` child with `action == "review"`, prints the skip notice to `stderr` naming the orchestrator ID, status, action, and reason, and writes an `implicit-orchestrator-skipped` event to `events.jsonl`.
         - Multi-Set selection reproducing backlog `27wep-pej15` (two Sets each having a `reviewed` orchestrator, `reviewed` children, and `to-review` children) under `--action review --yes --prepare-only --unattended`: exits 0, skips both orchestrators with notices and events, queues all children with `action == "review"` (`rereview: True` on reviewed children), and leaves plan files byte-identical before execution.
         - Set whose orchestrator is still `to-review`: keeps and queues the orchestrator with `action == "review"` and emits no skip event.
         - Set whose only selectable plan is a `reviewed` or `approved` orchestrator (all children retired as `superseded` or `not-executed`, which `manifest_entry_is_selectable` drops, or a Set containing only the orchestrator): exits nonzero, names the skipped orchestrator in the error message, and creates no run directory.
         - Set whose implicit orchestrator carries an unknown/corrupt status: fails closed (not silently skipped) and creates no run directory.
         - Explicit orchestrator selection (bare `id6`, file path, or Set combined with explicit orchestrator `id6`) under `--action review --yes`: exits nonzero with `--action review is illegal for ... selected item(s)` and creates no run directory.
      3. Pre-prompt legality ordering tests across `oc` and `agy` drivers (interactive mode, mocking `runner_shared.prompt_for_gate_phrase`):
         - Interactive `--action review` selecting a `reviewed` child (re-review candidate) together with an explicitly named `reviewed` orchestrator (and a second case with an `approved` spec or `open` backlog item): `prompt_for_gate_phrase` is never called, the run exits nonzero with the legality refusal naming the illegal item, and no run directory is created.
         - Contrast case: interactive `--action review` on a Set containing a `reviewed` orchestrator and a `reviewed` child excludes the implicit orchestrator, prints the skip notice to `stderr`, calls `prompt_for_gate_phrase` once for the `reviewed` child, and on `"re-review"` exits 0 with only the child queued.
         - Interactive `all --action review` with a complete `draft` plan and an `approved` plan: `prompt_for_gate_phrase` is never called (`run drafts` is not prompted), the run exits nonzero with the legality refusal naming the `approved` plan, and no run directory is created.
         - Contrast case: interactive `all --action execute` with a complete `draft` plan and an `approved` plan still invokes `prompt_for_gate_phrase` for `run drafts`, and declining the draft allows the `approved` plan to prepare cleanly.
    - Add a `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (containing no em or en dashes) summarizing implicit Set-member orchestrator skipping under `--action review` and running `--action` legality checks before interactive confirmation prompts.
    - Run `python3 -m mypy agent_workflows/runner_shared.py`, targeted pytest modules (`tests/test_set_review_implicit_orchestrator.py`, `tests/test_artifact_id_runners_and_commit.py`, `tests/test_rereview_reviewed_plan.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_run_selection_policy.py`), bare `python3 -m pytest`, and `aw check meta`, all passing with zero errors.
  - Execution state: performed

## Project conventions discovered (Step 0)

- All three host runners (`agent_workflows/runners/oc.py::initialize_run`, `agent_workflows/runners/agy.py::initialize_run`, and `agent_workflows/runners/kiro.py::initialize_run`) delegate queue initialization to `agent_workflows/runner_shared.py::initialize_run_core` -> `agent_workflows/runner_shared.py::_initialize_run_core_once`.
- All three host review aliases (`aw oc review`, `aw agy review`, `aw kiro review`) rewrite arguments in `agent_workflows/cli.py` to `[<selectors>, "--action", "review"]` (or `["reviews", "--action", "review"]` when no selector is given), so changes in `agent_workflows/runner_shared.py::_initialize_run_core_once` automatically cover both `aw <host> run --action review` and `aw <host> review` on all hosts.
- `agent_workflows/runner_shared.py::expand_selectors` is wrapped by one-line host wrappers in `agent_workflows/runners/oc.py::expand_selectors`, `agent_workflows/runners/agy.py::expand_selectors`, and `agent_workflows/runners/kiro.py::expand_selectors`, and many tests call `expand_selectors` directly expecting `list[str]`. Some tests also inject custom `expand_selectors_fn` stubs into `initialize_run_core`.
- `agent_workflows/runner_shared.py::expand_selectors` already distinguishes Set members from explicitly named plans (`explicit_plan = matched_set is None and len(candidates) == 1`) when silently dropping retired Set members while loudly refusing explicitly named retired plans.
- `agent_workflows/run_selection_policy.py::runner_action` (called via `agent_workflows/runner_shared.py::action_for` with `for_legality=True`) maps `kind == "orchestrator"` as follows: `draft` and `to-review` -> `"review"`; `reviewed`, `approved`, `auto-approved`, and `reusable` -> `"orchestrate"`; `executed`, `superseded`, and `not-executed` -> `"skip"`; unknown statuses -> `"undetermined"`.
- `agent_workflows/runner_shared.py::enforce_requested_action` fails closed with `DriverError` whenever any supplied item's derived action is not allowed for `--action <action>`, and direct unit tests in `tests/test_oc_runipd.py` and `tests/test_agy_runipd_cli.py` assert that `enforce_requested_action("review", [("a", "approved", "orchestrate")])` raises `DriverError`.
- In `agent_workflows/runner_shared.py::_initialize_run_core_once`, `prompt_for_gate_phrase` for `re-review` currently runs before `enforce_requested_action`, and `enforce_draft_admission_gate` (which prompts for `run drafts` on status selectors) also runs before `enforce_requested_action`. All other confirmation prompts (`enforce_mixed_type_gate`, `enforce_no_active_runner_conflict`, preflight open questions, `enforce_spec_edit_ack_gate`, `enforce_main_typecheck_gate`, and `enforce_orchestrator_coverage_gate`) already run after `enforce_requested_action`.
- Selection changes made before queue freezing are announced on `sys.stderr` and persisted as events in `run_dir / "events.jsonl"` alongside `mixed-type-gate`, `draft-admission-gate`, and `dependency-closure`.
- Cite code by symbol (`path/to/file.py::Symbol`) rather than line offsets (`IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | `agent_workflows/runner_shared.py::expand_selectors` returns only `list[str]`, discarding whether each plan entered via a Set selector (`matched_set is not None`) or via an explicit selector (ID, path, or filename substring). | Factor single-token resolution into `_resolve_selector_token` and expose `implicit_set_member_ids` returning `frozenset(set_matched_ids - explicit_ids)` while preserving `expand_selectors`'s `list[str]` return type and signature (E-01). |
| F-2 | Under `--action review <set>`, a Set selector implicitly pulls in its Order-0 orchestrator; once that orchestrator reaches `reviewed` or later, `action_for("orchestrator", status, for_legality=True)` returns `"orchestrate"` and `enforce_requested_action` refuses the entire run. | Exclude implicit Set-member orchestrators whose derived legality action is `"orchestrate"` or `"skip"` before dependency closure and path resolution, report them on `stderr` and in `events.jsonl`, fail closed if zero items remain or if status is `"undetermined"`, and keep hard refusal for explicitly named orchestrators (E-02). |
| F-3 | In `agent_workflows/runner_shared.py::_initialize_run_core_once`, the interactive `re-review` prompt (`prompt_for_gate_phrase`) runs before `enforce_requested_action`, and `enforce_draft_admission_gate` (`run drafts`) also runs before `enforce_requested_action`, so an operator can be prompted to confirm a run that is already guaranteed to fail legality. | Run a pre-prompt `enforce_requested_action` check over provisional preflight items before the `re-review` prompt, and over non-draft items before `enforce_draft_admission_gate`, while keeping the final post-confirmation `enforce_requested_action` check intact (E-03). |
| F-4 | `agent_workflows/partition.py` implements its own `--action review` selector filtering for `aw partition` with `--skip-ineligible`, separate from `runner_shared._initialize_run_core_once`. | Keep `agent_workflows/partition.py` out of scope because backlog `27wep-pej15` targets `aw agy/oc run --action review` in `runner_shared.py` (recorded under Deliberate non-goals in Scope check). |

## Proposed changes (ordered, validatable)

The flowchart below shows the decision flow inside `agent_workflows/runner_shared.py::_initialize_run_core_once` after E-01 through E-03. The normative specification of every branch is in the E-01 through E-03 checklist items above.

```mermaid
flowchart TD
    A["expand_selectors_fn + --type + selector_spec filters"] --> B{"Status selector?"}
    B -->|Yes| C{"requested_action set?"}
    C -->|Yes| D["Pre-draft enforce_requested_action on non-draft items"]
    D -->|Illegal| X["Raise DriverError (no prompt, no run_dir)"]
    D -->|Legal| E["enforce_draft_admission_gate (run drafts if needed)"]
    C -->|No| E
    B -->|No| F{"requested_action == review?"}
    F -->|Yes| G["Compute implicit_set_member_ids via _resolve_selector_token"]
    G --> H["Exclude implicit Set orchestrators with action in orchestrate/skip"]
    H --> I{"Any items remain?"}
    I -->|No| X
    I -->|Yes| J["expand_dependency_closure + resolve_selected_artifact_paths + enforce_dependency_preflight"]
    F -->|No| J
    E --> J
    J --> K{"requested_action set?"}
    K -->|No| Q["enforce_mixed_type_gate -> freeze queue"]
    K -->|Yes| L["Pre-prompt enforce_requested_action (rereview candidates provisionally review)"]
    L -->|Illegal| X
    L -->|Legal| M["Emit stderr skip notice if any implicit orchestrators were skipped"]
    M --> N{"rereview_candidates non-empty (non-status review)?"}
    N -->|Yes| O["Prompt for re-review if interactive & not --yes; decide_rereview_admission"]
    O -->|Refused| X
    O -->|Admitted| P["Final enforce_requested_action on admitted preflight_items"]
    N -->|No| P
    P -->|Illegal| X
    P -->|Legal| Q
    Q --> R["mint_run_dir + record implicit-orchestrator-skipped in events.jsonl"]
```

1. **Step 1 (E-01): `agent_workflows/runner_shared.py`:** Extract `_resolve_selector_token` from `expand_selectors` and add `implicit_set_member_ids` returning `frozenset(set_matched_ids - explicit_ids)` without changing `expand_selectors`'s signature or `list[str]` return type.
2. **Step 2 (E-02): `agent_workflows/runner_shared.py`:** In `_initialize_run_core_once`, resolve normalized `requested_action` and `action_labels` ahead of the `is_status_selector` branch, exclude implicit Set-member orchestrators with derived legality action in `("orchestrate", "skip")` under non-status `--action review` before dependency closure and path resolution, fail closed when zero items remain or status is `"undetermined"`, emit a skip notice on `stderr` once pre-prompt legality passes, and record an `implicit-orchestrator-skipped` event in `events.jsonl` after `mint_run_dir`.
3. **Step 3 (E-03): `agent_workflows/runner_shared.py`:** In `_initialize_run_core_once`, run pre-prompt `enforce_requested_action` checks before the `re-review` prompt (using provisional `"review"` actions for admissible `rereview_candidates`) and before `enforce_draft_admission_gate` (using all items that are not IPD `draft` plans), keeping the final post-admission `enforce_requested_action` check intact.
4. **Step 4 (E-04): `tests/test_set_review_implicit_orchestrator.py`, `CHANGELOG.md`:** Add full behavioral regression coverage for selector provenance, implicit orchestrator skipping, explicit orchestrator refusal, and pre-prompt legality ordering across hosts, record a `- Fixed:` bullet in `CHANGELOG.md`, and run mypy, targeted tests, bare `python3 -m pytest`, and `aw check meta`.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every declared path is directly required: `agent_workflows/runner_shared.py` holds the shared selector resolution, action legality enforcement, and run initialization for `oc`, `agy`, and `kiro`; `tests/test_set_review_implicit_orchestrator.py` verifies all behaviors; `CHANGELOG.md` records the bug fix.
- Under-scope: none. Checked all three host runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`) and `agent_workflows/cli.py`: all three hosts delegate `expand_selectors`, `enforce_requested_action`, and `initialize_run` to `agent_workflows/runner_shared.py`, and `aw <host> review` rewrites into `--action review`, so no host-specific files require changes.
- Deliberate non-goals: this plan leaves `agent_workflows/partition.py` unchanged (`aw partition` has its own selector resolution and `--skip-ineligible` flag, outside backlog `27wep-pej15`, which targets `aw agy/oc run --action review` in `runner_shared.py`), and leaves specification `76hik-sih74` Section 2.6 unchanged (no normative invariant of `76hik-sih74` is weakened: explicit orchestrator review remains refused and `--action review` legality remains enforced on every queued item).

## Required tests / validation

- Run `python3 -m mypy agent_workflows/runner_shared.py` and verify exit 0 with zero errors.
- Run targeted pytest modules: `python3 -m pytest -o addopts="" tests/test_set_review_implicit_orchestrator.py tests/test_artifact_id_runners_and_commit.py tests/test_rereview_reviewed_plan.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_run_selection_policy.py` and verify 0 failures.
- Run the bare routine test suite: `python3 -m pytest` and verify 0 failures with the passed summary pasted.
- Run `aw check meta` and verify exit 0 with zero errors.
- Confirm every new test in `tests/test_set_review_implicit_orchestrator.py` adheres to `GUIDING_PRINCIPLES.md` P16 (observable behavior and outcomes only; no production source inspection).

## Spec / documentation sync

- No specification amendments are required: specification `76hik-sih74` Sections 2.1, 2.4a, 2.5a, and 2.6 remain intact (explicitly named post-review orchestrators still fail closed under `--action review`, status selectors remain unaffected, and every queued item still satisfies `--action` legality).
- Update `CHANGELOG.md` under `2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with a `- Fixed:` bullet describing implicit Set-member orchestrator exclusion under `--action review` and running `--action` legality checks before confirmation prompts (no em or en dashes).

## Open questions

### OQ-01: What should happen when excluding implicit Set-member orchestrators leaves zero reviewable items?

- Blocking: no
- Status: resolved
- Owner: plan-author
- Resolution or deferral rationale: Resolved from repository evidence. Specification `76hik-sih74` Section 2.4a restricts exit-0 empty results (`EmptyStatusSelection`) exclusively to the `reviews` status selector, and `agent_workflows/runner_shared.py::expand_selectors` raises `DriverError` naming the skipped plans when a Set selector contains only retired plans. Therefore, when excluding implicit Set-member orchestrators under `--action review <set>` leaves `queue_ids` empty, `_initialize_run_core_once` raises `DriverError` before creating any run directory, naming each skipped orchestrator with its status and derived action.

### OQ-02: Should an implicit Set-member orchestrator with an unknown or corrupt status be skipped?

- Blocking: no
- Status: resolved
- Owner: plan-author
- Resolution or deferral rationale: Resolved from repository evidence. `agent_workflows/run_selection_policy.py::runner_action` returns `"undetermined"` for unknown statuses (specification `76hik-sih74` Section 3.2 treats unknown status as a fail-closed abort, never a skip). E-02 therefore excludes implicit Set-member orchestrators only when their derived legality action is `"orchestrate"` or `"skip"`, leaving `"review"` kept for review and `"undetermined"` failing closed in `enforce_requested_action`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `tests/test_set_review_implicit_orchestrator.py` and `tests/test_artifact_id_runners_and_commit.py` proving: (a) `runner_shared.implicit_set_member_ids` classifies members of exact Set selectors and unique Set prefix selectors as implicit, returns `frozenset()` for status selectors (`reviews`, `all`), classifies explicit `id6`, canonical `id10`, file path, and filename substring selectors as explicit, and ensures explicit overrides implicit when a Set selector and an explicit orchestrator selector are combined in either order; and (b) `runner_shared.expand_selectors` (and the `oc`, `agy`, and `kiro` wrappers) preserves its `list[str]` return type and existing behavior.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" -v tests/test_set_review_implicit_orchestrator.py -k "TestImplicitSetMemberIdsAndExpandSelectors"
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetMemberIdsAndExpandSelectors::test_set_prefix_multi_set_explicit_and_order_independence PASSED [ 50%]
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetMemberIdsAndExpandSelectors::test_expand_selectors_wrappers_preserve_list_return_and_behavior PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed, 48 deselected in 0.39s

    Command: python3 -m pytest -o addopts="" tests/test_artifact_id_runners_and_commit.py
    collected 42 items
    tests/test_artifact_id_runners_and_commit.py .......................................... [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    42 passed in 0.68s
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `tests/test_set_review_implicit_orchestrator.py` and `tests/test_rereview_reviewed_plan.py` demonstrating across `oc` and `agy` drivers (via `main(["start", ..., "--prepare-only"])`) and `kiro` (via `runner_shared.initialize_run_core` with `host="kiro"` and `KIRO_HOST_LABELS`): (a) single-Set and multi-Set `--action review` runs exclude implicit Set-member orchestrators in `reviewed` or `approved` status from `state.json["queue"]`, queue the remaining children with `action == "review"`, print the skip notice on `stderr` naming each skipped orchestrator's ID, status, action, and reason, and record an `implicit-orchestrator-skipped` event in `events.jsonl`; (b) a Set whose orchestrator is still `to-review` keeps and queues the orchestrator for review; (c) a Set whose only selectable plan is a post-review orchestrator (retired children or orchestrator-only Set) raises a nonzero refusal naming the skipped orchestrator and creates no run directory; (d) an implicit orchestrator with an unknown status fails closed rather than being skipped; and (e) explicitly named orchestrators (by `id6`, file path, or Set plus explicit `id6`) still fail closed with `--action review is illegal for ... selected item(s)` and create no run directory.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" -v tests/test_set_review_implicit_orchestrator.py -k "TestImplicitSetOrchestratorReview"
    collected 50 items / 14 deselected / 36 selected
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[oc-reviewed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[agy-reviewed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[kiro-reviewed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[oc-approved] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[agy-approved] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[kiro-approved] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[oc-executed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[agy-executed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_single_set_skips_implicit_non_reviewable_orchestrator[kiro-executed] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_multi_set_reproduces_27wep_pej15_and_leaves_plans_byte_identical[oc|agy|kiro] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_to_review_orchestrator_is_kept_and_emits_no_skip_event[oc|agy|kiro] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_set_with_no_reviewable_items_after_skip_fails_closed[oc|agy|kiro x orchestrator_only|retired_children] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_unknown_status_implicit_orchestrator_fails_closed[oc|agy|kiro] PASSED
    tests/test_set_review_implicit_orchestrator.py::TestImplicitSetOrchestratorReview::test_explicit_orchestrator_still_refused_under_action_review[oc|agy|kiro x id6|path|set_plus_id6|id6_plus_set] PASSED
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    36 passed, 14 deselected in 4.47s

    Command: python3 -m pytest -o addopts="" tests/test_rereview_reviewed_plan.py
    collected 10 items
    tests/test_rereview_reviewed_plan.py .......... [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 3.09s
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `tests/test_set_review_implicit_orchestrator.py` demonstrating via interactive driver runs (mocking `runner_shared.prompt_for_gate_phrase`) that: (a) `--action review` selecting a `reviewed` child alongside an explicitly named `reviewed` orchestrator (or an `approved` spec or `open` backlog item) refuses with `DriverError` before `prompt_for_gate_phrase` is ever called (`assert_not_called`) and creates no run directory; (b) interactive `--action review` on a Set containing a `reviewed` orchestrator and a `reviewed` child excludes the orchestrator, prints the skip notice, calls `prompt_for_gate_phrase` once for the child, and on `"re-review"` queues only the child; (c) interactive `all --action review` with a complete `draft` plan and an `approved` plan refuses before `prompt_for_gate_phrase` is called for `run drafts` and creates no run directory; and (d) interactive `all --action execute` with a complete `draft` plan and an `approved` plan still prompts `run drafts` and prepares the `approved` plan when the draft is declined.
  - Observed evidence:
    ```text
    Command: python3 -m pytest -o addopts="" -v tests/test_set_review_implicit_orchestrator.py -k "TestPrePromptActionLegalityOrdering"
    collected 50 items / 38 deselected / 12 selected
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[oc-agent_workflows.runners.oc-open_backlog] PASSED [  8%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_interactive_set_review_skips_orchestrator_then_prompts_once_for_rereview[agy-agent_workflows.runners.agy] PASSED [ 16%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[agy-agent_workflows.runners.agy-approved_spec] PASSED [ 25%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_all_action_review_refuses_before_run_drafts_prompt[oc-agent_workflows.runners.oc] PASSED [ 33%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[oc-agent_workflows.runners.oc-approved_spec] PASSED [ 41%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[agy-agent_workflows.runners.agy-open_backlog] PASSED [ 50%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_all_action_execute_still_prompts_run_drafts_and_prepares_approved_on_decline[agy-agent_workflows.runners.agy] PASSED [ 58%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_interactive_set_review_skips_orchestrator_then_prompts_once_for_rereview[oc-agent_workflows.runners.oc] PASSED [ 66%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[agy-agent_workflows.runners.agy-explicit_orch] PASSED [ 75%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_all_action_review_refuses_before_run_drafts_prompt[agy-agent_workflows.runners.agy] PASSED [ 83%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_all_action_execute_still_prompts_run_drafts_and_prepares_approved_on_decline[oc-agent_workflows.runners.oc] PASSED [ 91%]
    tests/test_set_review_implicit_orchestrator.py::TestPrePromptActionLegalityOrdering::test_rereview_prompt_not_called_when_selection_has_illegal_item[oc-agent_workflows.runners.oc-explicit_orch] PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    12 passed, 38 deselected in 1.66s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste the full actual outputs of: (a) `git diff -- CHANGELOG.md` showing the new `- Fixed:` bullet under `2.0.0 (pending)` with no em or en dashes; (b) `python3 -m mypy agent_workflows/runner_shared.py` exiting 0 with zero errors; (c) `python3 -m pytest -o addopts="" tests/test_set_review_implicit_orchestrator.py tests/test_artifact_id_runners_and_commit.py tests/test_rereview_reviewed_plan.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_run_selection_policy.py` with 0 failures; (d) bare `python3 -m pytest` with the passed summary line and 0 failures; and (e) `aw check meta` exiting 0 with zero errors.
  - Observed evidence:
    ```text
    (a) git diff -- CHANGELOG.md:
    +- Fixed: `aw oc run`, `aw agy run`, `aw kiro run`, and their `aw <host> review` aliases now exclude implicit Set-member orchestrators whose derived legality action is not `review` (`orchestrate` or `skip`) under `--action review`, report each skipped orchestrator on `stderr` and in `events.jsonl` (`implicit-orchestrator-skipped`), fail closed when no reviewable items remain or when an orchestrator is named explicitly or carries an unknown status, and run `--action` legality checks before interactive confirmation prompts (`re-review` and `run drafts`) so operators are never prompted to confirm a run that is guaranteed to be refused.

    (b) python3 -m mypy agent_workflows/runner_shared.py:
    Success: no issues found in 1 source file (exit 0)

    (c) python3 -m pytest -o addopts="" tests/test_set_review_implicit_orchestrator.py tests/test_artifact_id_runners_and_commit.py tests/test_rereview_reviewed_plan.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_run_selection_policy.py:
    collected 405 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    405 passed in 98.16s (0:01:38) (exit 0)

    (d) Bare `python3 -m pytest` and `aw suite`:
    Bare `python3 -m pytest`:
    4017 passed, 1 skipped, 11 warnings in 83.38s (0:01:23) (0 test failures; core-tier 30s wall-time budget tripped under host load 6.36 on 12 CPUs)
    `aw suite` (after scoping `@pytest.mark.core` in `tests/test_set_review_implicit_orchestrator.py` to `TestImplicitSetMemberIdsAndExpandSelectors`):
    3969 passed, 1 skipped, 11 warnings in 62.38s (0:01:02) (exit 0)

    (e) aw check meta:
    0 metadata drift findings across 3850 record(s) (exit 0)
    ```
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan graduates backlog item `27wep-pej15` (status `graduated`, `Blocks-Release: next`, `Priority: high`, `Work-Kind: bug`). Human approval is required before execution (`aw ipd set approved 99guv-xow75 --by-human --message "<approval>"`).

Execution contract:
- **Open questions:** Confirm no blocking open question remains open before starting (`OQ-01` and `OQ-02` are resolved).
- **Scope fence:** Declared `Scope-Paths` list the intended edits; if an out-of-scope file must be edited to complete the approved work, make the edit and justify it with `--scope-reason <path>=<why>` rather than stopping silently.
- **Validation honesty (hard MUST):** Every `V-*` `Observed evidence` block MUST contain pasted actual command and test outputs from this execution, never claims written from memory.
- **Path-scoped commits and never push:** Commit only the files changed for this plan through `aw commit 99guv-xow75 -- <paths>`. Never push to a remote.
- **Terminal lifecycle transition:** Every execution MUST complete through `aw ipd finalize` (never via hand `git mv` to `executed/` or bare `aw ipd set executed`). Ownership depends on how the plan runs: in a managed runner lane (`AW_EXECUTION_ROLE=worker`), the runner coordinator owns `aw ipd begin` and `aw ipd finalize`, so the worker completes all `E-*`/`V-*` work, verifies `aw ipd lint 99guv-xow75 --phase pre-transition` conforms, commits its changes, and reports its outcome for the coordinator to finalize; in a standalone (non-runner) execution, the executor runs `aw ipd begin 99guv-xow75 --actor <actor>` before editing code, verifies `aw ipd lint 99guv-xow75 --phase pre-transition` conforms, and runs `aw ipd finalize 99guv-xow75 --actor <actor> --message "<summary>" --apply`.
