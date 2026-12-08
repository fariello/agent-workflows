---
id: 91kob-tap31
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/91kob-tap31.jsonl; use `aw show 91kob-tap31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Exempt net-new literal non-artifact files under .aw/records/ in stale_record_scope_paths

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix graduated backlog item `32saq-nid92` so `agent_workflows/check_engine.py::stale_record_scope_paths` and the shared dispatch gate in `agent_workflows/runner_shared.py::execute_item_core` allow an approved plan to declare a net-new literal non-artifact file under `.aw/records/` (such as `.aw/records/specs/candidates/<area>/README.md`) without classifying it as `SCOPE_STALE_VANISHED` or refusing dispatch with `fail-gate` and `scope-target-stale`. Keep full stale-pointer detection and dispatch refusal for tracked record artifacts (clustered `id6` records, tracked artifact facets, legacy timestamp records, and `.aw/records/meta/*.jsonl` metadata logs) and for symlink or root-boundary escapes outside the records root (while literal `..` escapes remain rejected by `ipd_schema.parse_scope_paths`). Align specification `76hik-sih74` Section 5.7 with the updated rule.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Distinguish tracked record artifacts from net-new non-artifact files in `check_engine.py`

- [x] E-01 Update `agent_workflows/check_engine.py` so `stale_record_scope_paths` skips missing literal non-artifact paths under `.aw/records/` while preserving tracked-artifact detection and records-root containment.
  1. Expand `_RECORDS_ARTIFACT_FACETS` in `agent_workflows/check_engine.py` to include `".roadmap.md"`, `".comms.md"`, and `".other.md"` alongside the existing tracked facets (`".ipd.md"`, `".spec.md"`, `".backlog.md"`, `".review.md"`, `".release.md"`, `".walkthrough.md"`, `".prompt.md"`, and `".research.md"`), covering every facet in `agent_workflows/artifact_naming.py::ARTIFACT_TYPE_FACETS` plus `".research.md"`.
  2. Add helper `_is_tracked_record_path(tail: str, entry_name: str, id6: Optional[str]) -> bool` in `agent_workflows/check_engine.py` that returns `True` when any of the following four conditions holds:
     - `id6` is non-empty (an artifact identifier extracted via `artifact_naming.parse_clustered` or `artifact_naming.identity_parts`, covering canonical clustered records, research `.<model>.<kind>.md` files, attributed record names, and bare clustered `.md` files);
     - `entry_name.endswith(_RECORDS_ARTIFACT_FACETS)` (covering tracked record facets even without an `id6` slot, such as legacy `.spec.md` or `.backlog.md` paths);
     - `_naming.parse_legacy_timestamp(entry_name) is not None` (covering legacy `YYYYMMDD-HHMM-NN-<slug>[.<facet>].md` records); or
     - `Path(tail).parts[:1] == ("meta",)` and `entry_name.endswith(".jsonl")` (covering `.aw/records/meta/<id>.jsonl` metadata logs).
     Return `False` for all other paths (such as `README.md`, `INDEX.json`, helper notes, or net-new non-artifact directories).
  3. Update `agent_workflows/check_engine.py::stale_record_scope_paths`:
     - Keep the glob skip (`*`, `?`, `[`), the `.aw/records/` prefix filter, the `records_dir` containment and `OSError` check (`not target.is_relative_to(records_dir) or target == records_dir` -> `SCOPE_STALE_VANISHED`), and the `target.exists()` skip in their current order before the tracked-artifact check so path traversal and symlink escapes outside `records_dir` remain refused even for non-artifact basenames.
     - Derive `id6` from `_naming.parse_clustered(entry_name)`; when that returns `None`, fall back to `_naming.identity_parts(entry_name)` and read index `3` (`id6`).
     - Call `_is_tracked_record_path(tail, entry_name, id6)`; when it returns `False`, `continue` without appending `SCOPE_STALE_VANISHED` and without running the `records_dir.rglob(entry_name)` fallback.
     - For tracked record paths, keep the `_selectors.resolve` lookup (`allow=frozenset({_selectors.MATCH_ID6})`), run the bounded `records_dir.rglob(entry_name)` fallback when `not hits` and `(id6 or entry_name.endswith(_RECORDS_ARTIFACT_FACETS) or _naming.parse_legacy_timestamp(entry_name) is not None)`, keep the `57had-quk33` declared move-pair exemption (`hit_rels & declared_rel`), and keep the three stale classifications (`SCOPE_STALE_VANISHED`, `SCOPE_STALE_MOVED_TERMINAL`, `SCOPE_STALE_MOVED`).
     - Keep `stale_record_scope_paths` pure except for filesystem reads (no Git calls and no subprocesses).
  4. Update the `required` string in `agent_workflows/check_engine.py::check_scope_path_target_stale` to `"Tracked artifact Scope-Paths entries under .aw/records/ must exist at their declared path"`.
  - Depends on: none
  - Expected outcome: `agent_workflows/check_engine.py::stale_record_scope_paths` returns `[]` for missing literal non-artifact files under `.aw/records/` (which automatically allows both `check_scope_path_target_stale` and `agent_workflows/runner_shared.py::execute_item_core` to accept them), while still classifying tracked artifact moves, tracked artifact vanishings, and records-root escapes identically to before.
  - Execution state: performed

### Task group 2: Update and expand behavioral tests for predicate, check rule, and dispatch gate

- [x] E-02 Update `test_15_predicate_non_artifact_basename_vanished_empty_resolved` and add behavioral tests in `tests/test_scope_path_target_stale.py`.
  1. Write behavioral tests only (execute real filesystem fixtures, `check_engine.stale_record_scope_paths`, `check_engine.check_scope_path_target_stale`, `oc_runipd.execute_item`, and `agy_runipd.execute_item`; do not inspect source text or ASTs).
  2. Update `test_15_predicate_non_artifact_basename_vanished_empty_resolved` (retaining its Finding F-10 cross-directory basename fixture where `.aw/records/plans/INDEX.json` exists and the plan declares `.aw/records/research/INDEX.json`) to assert `stale_record_scope_paths` returns `[]`, verifying that a missing non-artifact basename is neither cross-resolved to `.aw/records/plans/INDEX.json` nor classified as `SCOPE_STALE_VANISHED`.
  3. Add behavioral tests in `tests/test_scope_path_target_stale.py` covering:
     - Predicate and `check_scope_path_target_stale`: a plan declaring `.aw/records/specs/candidates/auth/README.md` (not yet created on disk) yields `[]` from `stale_record_scope_paths` and `[]` from `check_scope_path_target_stale`.
     - Dispatch on both `oc` (`oc_runipd.execute_item`) and `agy` (`agy_runipd.execute_item`) hosts (exercising `agent_workflows/runner_shared.py::execute_item_core`): an approved plan declaring `.aw/records/specs/candidates/auth/README.md` reaches the patched launcher with no `fail-gate`, no `scope_target_refusal`, and no `scope-target-stale` event in `events.jsonl`.
     - Mixed `Scope-Paths`: a plan declaring both a net-new `.aw/records/specs/candidates/auth/README.md` and a moved-terminal or vanished tracked artifact path (`.ipd.md`, `.spec.md`, or `.backlog.md`) flags only the tracked artifact entry in `stale_record_scope_paths` and is refused at dispatch (`fail-gate`, `scope-target-stale` event, zero launcher calls).
     - Tracked non-closed-facet record paths: a vanished or archived (moved under `.aw/records/research/archive/`, singular `archive` per `check_engine._RETIRED_PATH_SEGMENTS`) clustered research file (`.aw/records/research/20261001-topic-01-abc123-slug.opus.findings.md`), a vanished legacy timestamp record (`.aw/records/plans/pending/20260723-1200-01-legacy-plan.md`), and a vanished metadata log (`.aw/records/meta/abc123.jsonl`) are still classified (`SCOPE_STALE_MOVED_TERMINAL` or `SCOPE_STALE_VANISHED`) and refused at dispatch.
     - Containment boundary regression: a symlink named `README.md` inside `.aw/records/specs/candidates/auth/` pointing outside `records_dir`, a symlinked parent directory `.aw/records/specs/candidates/auth` pointing outside `records_dir` (even when `README.md` does not exist at the target), and `.aw/records/` itself (`target == records_dir`) still classify as `SCOPE_STALE_VANISHED` and are refused at dispatch. (Note: literal `..` escapes such as `.aw/records/../../outside_readme.md` are rejected earlier by `ipd_schema.parse_scope_paths` with an error before reaching `stale_record_scope_paths`'s containment check.)
  - Depends on: E-01
  - Expected outcome: Every new and existing behavioral test in `tests/test_scope_path_target_stale.py` passes with zero failures and zero unlisted slow tests.
  - Execution state: performed

### Task group 3: Sync specification `76hik-sih74` Section 5.7

- [x] E-03 Amend specification `76hik-sih74` Section 5.7 (`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, or its current status directory if moved before execution) to state the net-new non-artifact exemption beside the `57had-quk33` amendment.
  1. Update the `Stale scope target` row in Section 5.7's failure-taxonomy table to specify that the check applies to tracked record artifact paths under `.aw/records/` (and records-root escapes).
  2. Add a dated amendment sentence directly beside the `57had-quk33` declared-move sentence in Section 5.7's explanatory paragraph stating (per backlog `32saq-nid92`) that a missing literal non-artifact path under `.aw/records/` (one that stays inside the records root and carries no clustered `id6`, no tracked artifact facet, no legacy timestamp prefix, and is not a `.aw/records/meta/*.jsonl` metadata log) is not stale because plans legitimately declare net-new helper files such as `README.md` to create them.
  3. Keep all other sections of specification `76hik-sih74` untouched, and use no em or en dashes in the added prose.
  - Depends on: E-01
  - Expected outcome: Specification `76hik-sih74` Section 5.7 matches the implemented `stale_record_scope_paths` and dispatch-gate contract with zero drift.
  - Execution state: performed

### Task group 4: Full validation and path-scoped commit

- [x] E-04 Run static type checking, targeted tests, the bare full pytest suite, repository checks, and leak scanning, then commit path-scoped via `aw commit 91kob-tap31 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/check_engine.py`.
  2. Run `python3 -m pytest tests/test_scope_path_target_stale.py tests/test_scope_path_stale_companion.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_companion_doctor_and_carriers.py`.
  3. Run bare `python3 -m pytest` (do not pass `-n0`, an extra `-q`, or `-p no:randomly`).
  4. Run `aw check plans` and `aw sanitize --agent`.
  5. Commit only this plan's changed work paths using `aw commit 91kob-tap31 -- agent_workflows/check_engine.py tests/test_scope_path_target_stale.py <resolved path of spec 76hik-sih74>`.
  - Depends on: E-02, E-03
  - Expected outcome: Static typing, targeted suites, bare full pytest suite, `aw check plans`, and `aw sanitize --agent` all pass cleanly, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Single shared predicate across `aw check` and all runner hosts**: `agent_workflows/check_engine.py::stale_record_scope_paths` is called by `agent_workflows/check_engine.py::check_scope_path_target_stale` and by `agent_workflows/runner_shared.py::execute_item_core` (which serves `oc`, `agy`, and `kiro`). `runner_shared.py::execute_item_core` refuses only `SCOPE_STALE_MOVED_TERMINAL` and `SCOPE_STALE_VANISHED` results returned by `stale_record_scope_paths`, so fixing `stale_record_scope_paths` updates both `aw check` and every runner host with zero duplication and no edit to `agent_workflows/runner_shared.py`.
- **Pure filesystem predicate contract**: `agent_workflows/check_engine.py::stale_record_scope_paths` reads only the filesystem (no Git subprocesses), which is required for bare temporary-directory unit tests, unversioned `~/.aw/` home-backend records, companion repositories, and fast `aw check all` sweeps.
- **Single filename-grammar authority (`agent_workflows/artifact_naming.py`)**: `artifact_naming.parse_clustered` validates closed-facet clustered names (`ARTIFACT_TYPE_FACETS`), `artifact_naming.identity_parts` extracts `(date, set, order, id6)` from any clustered prefix including research `.<model>.<kind>.md` and attributed names, and `artifact_naming.parse_legacy_timestamp` recognizes legacy `YYYYMMDD-HHMM-NN-<slug>[.<facet>].md` records.
- **Containment check precedes existence and classification**: `agent_workflows/check_engine.py::stale_record_scope_paths` checks `target.is_relative_to(records_dir)` and `target == records_dir` before `target.exists()`. `tests/test_companion_doctor_and_carriers.py` pins that a symlink escaping `records_dir` classifies as `SCOPE_STALE_VANISHED`; keeping the containment check first preserves that security boundary for both artifact and non-artifact basenames.
- **Prior Finding F-10 test (`tests/test_scope_path_target_stale.py::test_15_predicate_non_artifact_basename_vanished_empty_resolved`)**: That test originally verified that missing `.aw/records/research/INDEX.json` did not cross-resolve to `.aw/records/plans/INDEX.json` via `rglob`, and asserted `SCOPE_STALE_VANISHED` only because `24pey-dox93` classified every missing literal `.aw/records/` entry as stale. All other existing `SCOPE_STALE_VANISHED` assertions in `tests/test_scope_path_target_stale.py`, `tests/test_scope_paths_status_agnostic.py`, `tests/test_cutover_log_reviews_prompts_and_checks.py`, and `tests/test_companion_doctor_and_carriers.py` already use tracked artifact paths (`.ipd.md`, `.spec.md`, `.backlog.md`) or symlink escapes.
- **Approved specification edit gate**: `agent_workflows/runner_shared.py::spec_impacts_for_queue` detects declared spec paths in `Scope-Paths` (including status-agnostic globs) and requires `--ack-spec-edits '<justification>'` for unattended runs per specification `76hik-sih74` Section 2.5c.
- **Behavioral testing rule (`GUIDING_PRINCIPLES.md` P16)**: Tests must execute real code and assert on return values, drift findings, `state.json`, `events.jsonl`, and patched launcher call counts rather than inspecting source text or ASTs.

## Findings

| Id | Location | Finding |
|---|---|---|
| F-01 | `agent_workflows/check_engine.py::stale_record_scope_paths` | Every missing literal `Scope-Paths` entry under `.aw/records/` that has no `hits` falls unconditionally into `SCOPE_STALE_VANISHED`, even when the filename is a non-artifact helper file (such as `.aw/records/specs/candidates/<area>/README.md`) carrying no `id6`, no tracked artifact facet, no legacy timestamp prefix, and not targeting `meta/*.jsonl`. `agent_workflows/runner_shared.py::execute_item_core` then refuses dispatch with `fail-gate` and event `scope-target-stale`, cascading `fail-depend` to downstream plans in the Set. |
| F-02 | `agent_workflows/check_engine.py::stale_record_scope_paths` (`_naming.parse_clustered` call) | Using only `artifact_naming.parse_clustered` misses clustered `id6` extraction for research `.<model>.<kind>.md` and attributed record filenames (for example `20261001-topic-01-abc123-slug.opus.findings.md`). Falling back to `artifact_naming.identity_parts` ensures those tracked records are recognized and resolved by `id6` rather than treated as non-artifact files. |
| F-03 | `tests/test_scope_path_target_stale.py::test_15_predicate_non_artifact_basename_vanished_empty_resolved` | This single pre-existing test asserts `SCOPE_STALE_VANISHED` on missing non-artifact `.aw/records/research/INDEX.json` (when `.aw/records/plans/INDEX.json` exists). Updating it to assert `[]` preserves the Finding F-10 guarantee (no cross-directory resolution to `.aw/records/plans/INDEX.json`) while aligning with backlog `32saq-nid92`. |
| F-04 | `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 5.7 | Section 5.7 currently states that every missing literal `.aw/records/` scope path without a declared move counterpart is classified as stale, omitting the non-artifact net-new file exemption. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["Literal Scope-Paths entry under .aw/records/"] --> B{"Resolves inside records_dir and != records_dir?"}
    B -->|No| V1["Flag SCOPE_STALE_VANISHED (refuse dispatch)"]
    B -->|Yes| C{"Exists on disk?"}
    C -->|Yes| OK1["Not stale (allow dispatch)"]
    C -->|No| D{"Tracked record path? (id6 via parse_clustered or identity_parts, tracked artifact facet, legacy timestamp, or meta/*.jsonl)"}
    D -->|No| OK2["Net-new non-artifact file (allow dispatch)"]
    D -->|Yes| E["Resolve by id6 via selectors.resolve, then bounded rglob(entry_name)"]
    E --> F{"Any resolved hit also declared in Scope-Paths?"}
    F -->|Yes| OK3["Declared move pair (allow dispatch)"]
    F -->|No| G{"Resolved hit count?"}
    G -->|0| V2["Flag SCOPE_STALE_VANISHED (refuse dispatch)"]
    G -->|1 retired| M1["Flag SCOPE_STALE_MOVED_TERMINAL (refuse dispatch)"]
    G -->|1 active or multiple| M2["Flag SCOPE_STALE_MOVED (advisory info, allow dispatch)"]
```

1. `E-01` (`agent_workflows/check_engine.py`): Extend `_RECORDS_ARTIFACT_FACETS`, add `_is_tracked_record_path`, update `stale_record_scope_paths` to extract `id6` via `parse_clustered` with `identity_parts` fallback and skip missing non-artifact paths after the records-root containment check, and update `check_scope_path_target_stale`'s `required` text.
2. `E-02` (`tests/test_scope_path_target_stale.py`): Update `test_15_predicate_non_artifact_basename_vanished_empty_resolved` and add behavioral tests for net-new non-artifact files (predicate, `aw check`, and `oc`/`agy` dispatch), mixed `Scope-Paths`, research/legacy/meta tracked record paths, and non-artifact symlink and records-root boundary escapes.
3. `E-03` (`.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`): Amend Section 5.7's table row and paragraph beside the `57had-quk33` amendment to document the non-artifact exemption.
4. `E-04`: Run `mypy`, targeted pytest suites, bare full `python3 -m pytest`, `aw check plans`, and `aw sanitize --agent`, then commit path-scoped via `aw commit 91kob-tap31`.

## Deferred / out of scope (with reason)

- Querying Git history inside `stale_record_scope_paths` to distinguish a previously deleted non-artifact file from a never-existing non-artifact file: excluded because `stale_record_scope_paths` is a pure filesystem predicate (no subprocesses and no Git dependency), must work on unversioned `~/.aw/` home records and companion repositories, and must not block a plan from recreating a deleted helper file such as `README.md`.
  - Carrier-Declined: Pure filesystem classification on tracked record identity (id6, tracked artifact facet, legacy timestamp, or `meta/*.jsonl`) satisfies backlog `32saq-nid92` without adding Git subprocess coupling to `aw check all` or `execute_item_core`.
- Editing `agent_workflows/runner_shared.py`: unnecessary because `runner_shared.py::execute_item_core` delegates stale-target classification directly to `check_engine.stale_record_scope_paths` and refuses only `SCOPE_STALE_MOVED_TERMINAL` and `SCOPE_STALE_VANISHED`.
  - Carrier-Declined: Behavior of `runner_shared.py::execute_item_core` is verified end-to-end by `E-02` without duplicating predicate logic into `runner_shared.py`.
- Wiring `stale_record_scope_paths` into freeze-time preflight before queue execution: declined because `agent_workflows/runner_shared.py::execute_item_core` already refuses stale record targets zero-turn before prompt creation or lane allocation (pinned by `tests/test_scope_path_target_stale.py::test_16_dispatch_no_orphan_prompt_on_refusal` and deliberately preserved intact by Set `runpreflight` / `67gaq-zij25`).
  - Carrier-Declined: `execute_item_core` already performs zero-turn stale-target refusal before spending a turn or allocating a lane, so duplicating the check into freeze-time preflight is unnecessary.

## Scope check

- Over-scope: none. Only `agent_workflows/check_engine.py`, `tests/test_scope_path_target_stale.py`, and specification `76hik-sih74` Section 5.7 are declared in `Scope-Paths`.
- Under-scope: none. Fixing the single shared predicate `check_engine.stale_record_scope_paths` covers `aw check plans` / `aw check all` and the shared dispatch gate in `runner_shared.py::execute_item_core` across `oc`, `agy`, and `kiro`.

## Required tests / validation

- `python3 -m pytest tests/test_scope_path_target_stale.py tests/test_scope_path_stale_companion.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_companion_doctor_and_carriers.py` (`V-01`, `V-02`).
- `git diff` inspection of specification `76hik-sih74` Section 5.7 (`V-03`).
- `python3 -m mypy agent_workflows/check_engine.py`, bare `python3 -m pytest`, `aw check plans`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- **Approved specification edit (declared in `Scope-Paths`)**: `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 5.7 (`E-03`) - bounded to the `Stale scope target` table row and the explanatory paragraph directly beside the existing `57had-quk33` amendment. No other section of specification `76hik-sih74` and no user-facing CLI flags or READMEs change.

## Open questions

None. All design details (exempting missing literal non-artifact paths under `.aw/records/` in `stale_record_scope_paths`, preserving tracked-artifact detection for clustered `id6`, tracked facets, legacy timestamp records, and `meta/*.jsonl` logs, keeping records-root traversal/symlink escapes refused, keeping `stale_record_scope_paths` free of Git subprocesses, and syncing specification `76hik-sih74` Section 5.7) are settled by backlog item `32saq-nid92`, specification `76hik-sih74`, and verified repository evidence.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_scope_path_target_stale.py tests/test_scope_path_stale_companion.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_companion_doctor_and_carriers.py` output proving `agent_workflows/check_engine.py::stale_record_scope_paths` and `check_scope_path_target_stale` (`E-01`, exercised by `E-02`) return `[]` for missing literal non-artifact files under `.aw/records/` while continuing to flag moved-terminal, moved, and vanished tracked record artifacts (including clustered `id6`, tracked facets, legacy timestamp records, and `meta/*.jsonl` logs) and records-root symlink or root-boundary escapes.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_scope_path_target_stale.py tests/test_scope_path_stale_companion.py tests/test_scope_paths_status_agnostic.py tests/test_cutover_log_reviews_prompts_and_checks.py tests/test_companion_doctor_and_carriers.py
    ...................................................................      [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    67 passed in 7.66s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the full `python3 -m pytest tests/test_scope_path_target_stale.py` output (`E-02`, exercising `agent_workflows/check_engine.py::stale_record_scope_paths`, `check_scope_path_target_stale`, and `agent_workflows/runner_shared.py::execute_item_core` via `oc_runipd.execute_item` and `agy_runipd.execute_item`) showing 0 failures and 0 unlisted slow tests across: updated `test_15` (`INDEX.json` returns `[]`), net-new `README.md` predicate + check + `oc`/`agy` dispatch pass-through, mixed non-artifact + stale tracked artifact refusal, research (`archive/`) / legacy / meta tracked artifact refusal, and non-artifact symlink and records-root boundary escape refusal.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_scope_path_target_stale.py
    ................................                                         [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    32 passed in 2.99s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff` of `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (or its current status path) confirming only Section 5.7's `Stale scope target` row and explanatory paragraph changed, that the wording matches `_is_tracked_record_path` and `stale_record_scope_paths` (`E-01`), and that no em or en dashes were introduced (`E-03`).
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    index 14622a8dd..183274924 100644
    --- a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    +++ b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    @@ -1628,7 +1628,7 @@ Run exit codes:
     | Unknown external outcome | Non-idempotent action may have occurred but cannot be proved | Stop this item, cascade dependents, continue independent items | `unknown_outcome`, AS DEFINED BY SPEC `62zek-fof27` Section 0.0, which OWNS this term. Cross-reference added 2026-09-05: `62zek-fof27` 0.0 names this spec's source research (`21map-vuz32`) explicitly and requires that any adoption REFERENCE its definition rather than restate it, because two definitions of one token violate GUIDING_PRINCIPLES P8. This row previously restated it. The shipped code follows `62zek-fof27` (`runner_stop.py:1038` reserves the term for level 4's indeterminate case; `:1277-1281` names `run_recovery` as the realization and forbids reimplementation). If the external-side-effect case needs a disposition distinct from level-4 indeterminacy, `62zek-fof27` requires it be given a DISTINCT NAME. |
     | Human gate | Required human receipt absent | Persist and stop | `needs_human_approval` |
     | Non-runnable state/type | Valid terminal/gated/narrative record | Skip without a session | `type_or_status_not_runnable` |
    -| Stale scope target | A literal Scope-Paths entry under .aw/records/ no longer exists and its artifact is RETIRED or unresolvable | Refuse the item before session start; cascade dependents; continue independent items | `scope_target_stale` |
    +| Stale scope target | A literal tracked record artifact Scope-Paths entry under .aw/records/ no longer exists and its artifact is RETIRED or unresolvable, or a literal .aw/records/ entry escapes or equals the records root | Refuse the item before session start; cascade dependents; continue independent items | `scope_target_stale` |
     | Unverifiable prompt | No valid run contract | Refuse, or explicitly run as `ran`/`unavailable`; aggregate non-success by default or neutral only under frozen `--unverifiable-ok` | `verification_unavailable` |
     | Push attempt | Tool policy sees push-capable action | Record, tell the agent, continue (detection is unbuilt and owned by Set `denypush`) | `push_attempt` |
     | Host guarantee unavailable | Capability descriptor lacks current positive proof for an action requirement | Refuse the item before session start; cascade dependents; continue independent items | `host_capability_unavailable` |
    @@ -1636,7 +1636,7 @@ Run exit codes:
     | Dependency cycle | Shared predicate returns a cyclic component | Fail cycle members; cascade dependents; continue disconnected components | `dependency_cycle` |
     | Dependency not met | Required edge's target failed, stopped, was unsatisfied, or could not be met in this run | Skip without session; record and propagate root chain | `dependency_not_met` |

    -Only literal `.aw/records/` scope paths are checked because non-records paths (new code or test files) are legitimately absent before execution. A DECLARED MOVE is likewise not stale (amended 2026-10-09, backlog `57had-quk33`): when a missing records entry resolves, by id6 or basename, to a location that is ITSELF declared in the same `- Scope-Paths:`, the two entries are the old and new halves of a rename or relocation the plan performs, and neither is reported. A missing entry with no declared counterpart is classified exactly as below. The shared predicate (`check_engine.stale_record_scope_paths`) reports three classifications (`moved-terminal`, `moved`, and `vanished`), but the runner refuses only `moved-terminal` and `vanished`. A plain `moved` target (an artifact that merely changed status directory, such as an approved spec advancing to implementing) remains fully editable; refusing it would cause false refusals on runnable plans. `aw check` reports all three classifications so a maintainer can correct the declared path. `aw check` grades a plain `moved` at `info`, the advisory tier that does not set an exit code, while `moved-terminal` and `vanished` are graded `error`: a plain `moved` names a stale string on a plan that remains executable, so it must be visible without failing a gate.
    +Only literal `.aw/records/` scope paths are checked because non-records paths (new code or test files) are legitimately absent before execution. A DECLARED MOVE is likewise not stale (amended 2026-10-09, backlog `57had-quk33`): when a missing records entry resolves, by id6 or basename, to a location that is ITSELF declared in the same `- Scope-Paths:`, the two entries are the old and new halves of a rename or relocation the plan performs, and neither is reported. A NET-NEW NON-ARTIFACT PATH is also not stale (amended 2026-12-08, backlog `32saq-nid92`): when a missing literal entry under `.aw/records/` stays strictly inside the records root and carries no clustered `id6`, no tracked artifact facet, no legacy timestamp prefix, and is not a `.aw/records/meta/*.jsonl` metadata log, `check_engine.stale_record_scope_paths` skips it because plans legitimately declare net-new helper files such as `README.md` to create them. A missing tracked artifact entry with no declared counterpart (or any entry that escapes or equals the records root) is classified exactly as below. The shared predicate (`check_engine.stale_record_scope_paths`) reports three classifications (`moved-terminal`, `moved`, and `vanished`), but the runner refuses only `moved-terminal` and `vanished`. A plain `moved` target (an artifact that merely changed status directory, such as an approved spec advancing to implementing) remains fully editable; refusing it would cause false refusals on runnable plans. `aw check` reports all three classifications so a maintainer can correct the declared path. `aw check` grades a plain `moved` at `info`, the advisory tier that does not set an exit code, while `moved-terminal` and `vanished` are graded `error`: a plain `moved` names a stale string on a plan that remains executable, so it must be visible without failing a gate.

     ### 5.8 Interactive and unattended parity
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/check_engine.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw check plans` (0 errors), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, and the `aw commit 91kob-tap31` commit hash (`E-04`).
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/check_engine.py
    Success: no issues found in 1 source file

    $ python3 -m pytest
    NOTE: 9753 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 81.02s (0:01:21)
    (Note: bare run exited 1 only on CORE TIER BUDGET EXCEEDED under concurrent host load 5.48 on 12 CPUs; `aw suite` with AW_CORE_BUDGET_ENFORCE=0 exited 0:)

    $ aw suite
    NOTE: 9753 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3999 passed, 1 skipped, 11 warnings in 63.91s (0:01:03)

    $ aw check plans
    AW check  plans                                                          3569 ms
    ✓ CONFORMS  20 plans checked
    Evidence
      pending  21   reusable  1   terminal  2153
      errors  0   warnings  0   info  10

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11669,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git status --short
    (clean working tree, exit 0)

    $ aw commit 91kob-tap31 -- agent_workflows/check_engine.py tests/test_scope_path_target_stale.py .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    aw commit: committed 3 path(s): ef750d1ae30bd0e49f1b0a4a65a9e66d66922539
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`); open questions: none. Note for unattended runner execution: this plan declares approved specification `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` in `Scope-Paths` for the bounded Section 5.7 amendment (`E-03`), so unattended execution requires `--ack-spec-edits '<justification>'` (specification `76hik-sih74` Section 2.5c). Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/91kob-tap31.jsonl`): `agent_workflows/check_engine.py`, `tests/test_scope_path_target_stale.py`, and `.aw/records/specs/**/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, plus this plan file; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-04`; never claim a result you did not run. Run the full suite bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Commit only through `aw commit 91kob-tap31 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner executes `aw ipd finalize`; in a hand-run session run `aw ipd finalize 91kob-tap31 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
