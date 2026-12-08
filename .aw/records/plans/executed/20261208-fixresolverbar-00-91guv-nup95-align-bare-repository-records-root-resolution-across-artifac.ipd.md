---
id: 91guv-nup95
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/91guv-nup95.jsonl; use `aw show 91guv-nup95`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align bare-repository records-root resolution across artifact_meta and metadata readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate Set `fixresolverbar`, which implements graduated backlog item `34raq-qis62` ("For a bare repo, resolve_project_context puts the records root under the AW_HOME companion dir while record verbs read project_records_dir, so artifact_meta callers using the full resolver can read a different tree than aw find"). Three child Implementation Plan Documents (IPDs) resolve the divergence in dependency order while keeping `project_context.resolve_project_context` compliant with specification `22moq-row81` Section 7:

- Order 01 (`76xes-jum50`): core `artifact_meta` records-root alignment.
- Order 02 (`59zes-cix36`): unpatched metadata readers in `plans`, `partition`, `suite_cache`, and `check_engine`.
- Order 03 (`20sah-nas68`): consolidation of the five ad-hoc bare-repository fallback helpers in `cli`, `ipd_lint`, `selectors`, `status_set`, and `runner_shared`, plus `CHANGELOG.md` and whole-Set validation.

This orchestrator owns no implementation steps and only confirms that every child reaches `executed`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core metadata alignment and unpatched callers

- [ ] E-01 CONFIRM 76xes-jum50 REACHED executed
  - Depends on: none
  - Expected outcome: Child `76xes-jum50` adds `_meta_records_root`, `_default_meta_context`, and `_resolve_ctx_and_roots`, refines `legacy_context` `state_root` handling, routes all 24 entry points in `agent_workflows/artifact_meta.py` through `_resolve_ctx_and_roots`, and proves parity with `project_records_dir` and `aw find all --paths` in `tests/test_records_root_resolver_alignment.py`.
  - Execution state: pending
- [ ] E-02 CONFIRM 59zes-cix36 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `59zes-cix36` routes `plans._cached_states_by_path`, `plans._scan_db_first`, `partition._cluster_backlog_sets`, `suite_cache._warm_metadata_index_cache` (removing its hardcoded in-tree `meta/` early return), and `check_engine` (`check_names`, `_meta_context_for_repo`, `_resolve_plan_state_from_text`, and `_git_read_at_context` via `has_stored_records_placement` and `_meta_state_root`) through `artifact_meta.legacy_context`, aligns `plans._resolve_area_dir` onto `project_context.project_records_dir`, and proves bare-repository and configured-repository behavior in `tests/test_records_root_resolver_alignment.py`.
  - Execution state: pending

### Task group 2: Ad-hoc fallback consolidation and whole-Set verification

- [ ] E-03 CONFIRM 20sah-nas68 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `20sah-nas68` consolidates `cli._run_search`, `ipd_lint._meta_context_and_state_map`, `selectors._resolve_selector_meta_context`, `status_set._meta_context_for_repo` (with `review_split._meta_context`), and `runner_shared._meta_context_for_repo` onto `artifact_meta.legacy_context`, updates `CHANGELOG.md`, and runs whole-Set `mypy`, targeted pytest suites, bare `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `76xes-jum50` | `20261208-fixresolverbar-01-76xes-jum50-align-artifact-meta-records-root-resolution-with-project-rec.ipd.md` | Add `_meta_records_root`, `_default_meta_context`, and `_resolve_ctx_and_roots` in `artifact_meta.py`, wire all 24 entry points, and create `tests/test_records_root_resolver_alignment.py`. | none |
| 02 | `59zes-cix36` | `20261208-fixresolverbar-02-59zes-cix36-route-unpatched-metadata-readers-in-plans-partition-suite-ca.ipd.md` | Switch unpatched metadata readers in `plans.py` (including `_resolve_area_dir` via `project_records_dir`), `partition.py`, `suite_cache.py`, and `check_engine.py` onto `artifact_meta.legacy_context` and align `_git_read_at_context`. | 01 |
| 03 | `20sah-nas68` | `20261208-fixresolverbar-03-20sah-nas68-consolidate-ad-hoc-bare-repo-metadata-fallbacks-in-cli-ipd-l.ipd.md` | Consolidate ad-hoc bare-repo metadata fallbacks in `cli.py`, `ipd_lint.py`, `selectors.py`, `status_set.py`, and `runner_shared.py`, add the `CHANGELOG.md` entry, and run whole-Set validation. | 01, 02 |

```mermaid
flowchart LR
    C1["01 76xes-jum50 artifact_meta core alignment"] --> C2["02 59zes-cix36 plans, partition, suite_cache, check_engine"]
    C1 --> C3["03 20sah-nas68 cli, ipd_lint, selectors, status_set, runner_shared & Set validation"]
    C2 --> C3
```

## Completion criteria (the whole Set is done only when)

- Every public and git-revision entry point in `agent_workflows/artifact_meta.py` resolves `<repo>/.aw/records` on bare repositories (matching `project_context.project_records_dir` and `aw find`) whether `project_context` is omitted or passed from `project_context.resolve_project_context`, while preserving explicit flags, stored `repository`/`home`/`companion` placements, `clean-delta`, and synthetic contexts. Owner: `76xes-jum50`
- Unpatched metadata callers in `agent_workflows/plans.py`, `agent_workflows/partition.py`, `agent_workflows/suite_cache.py`, and `agent_workflows/check_engine.py` resolve records and state roots via `artifact_meta.legacy_context` (with `project_context.project_records_dir` in `plans._resolve_area_dir`, and `has_stored_records_placement` plus `artifact_meta._meta_state_root` in `_git_read_at_context`), eliminating path-join mismatches, conflicting `AW_HOME` scans in `plans.scan`, D177 false positives, missing backlog Set clustering, and wrong-tree or skipped cache warming on bare and configured repositories. Owner: `59zes-cix36`
- Ad-hoc bare-repository fallback copies in `agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/status_set.py` (with `agent_workflows/review_split.py::_meta_context`), and `agent_workflows/runner_shared.py` are consolidated onto `artifact_meta.legacy_context`, `CHANGELOG.md` records the fix, and whole-Set `mypy`, `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent` pass. Owner: `20sah-nas68`

## Cross-IPD validation

- `59zes-cix36` builds on `76xes-jum50`'s `artifact_meta._meta_records_root`, `_meta_state_root`, and `legacy_context` refinements, verifying that `plans` (`_cached_states_by_path`, `_resolve_area_dir`, `_scan_db_first`, `scan`), `partition._cluster_backlog_sets`, `suite_cache._warm_metadata_index_cache`, and `check_engine` produce identical records roots and paths as `artifact_meta` and `aw find` across bare and configured repositories. Owner: `59zes-cix36`
- `20sah-nas68` exercises the combined changes of `76xes-jum50`, `59zes-cix36`, and `20sah-nas68` across all ten modified modules in `tests/test_records_root_resolver_alignment.py`, `tests/test_records_root_accessor.py`, `tests/test_cutover_log_cli_creators_and_find.py`, `tests/test_cutover_log_setter_selectors_runner_commits.py`, `tests/test_project_context.py`, bare `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`. Owner: `20sah-nas68`

## Deferred / out of scope (with reason)

- Changing `project_context.resolve_project_context` Level 6 built-in default from `"home"` to `"repository"` or altering `specs.py`/`record_placement.py` bare-repository creation parity (`tests/test_records_root_accessor.py::test_bare_unconfigured_repo_parity`): specification `22moq-row81` Section 7 owns six-level policy defaults.
  - Carrier-Declined: intentionally preserved per specification 22moq-row81 Section 7 and test_bare_unconfigured_repo_parity.
- Non-metadata `resolve_project_context` callers that inspect `ctx.records_backend`, `ctx.delivery_mode`, or `ctx.durability_state` (install wizard, placement switch, storage, clean-delta adapters, companion staleness/commit hooks, and `doctor.probe_installed_doc_references`): they are not `artifact_meta` records-root readers and rely on full policy provenance.
  - Carrier-Declined: non-artifact_meta callers requiring full six-level policy provenance per specification 22moq-row81.

## Scope check

- Over-scope: none. This orchestrator performs no implementation work.
- Under-scope: none. Every `artifact_meta` entry point, every unpatched metadata reader, every ad-hoc bare-repository fallback copy, behavioral tests, `CHANGELOG.md`, and whole-Set validation for backlog `34raq-qis62` are assigned to an explicit child plan in the table above.

## Required tests / validation

- This orchestrator runs no tests directly. Child `76xes-jum50` runs `mypy` on `artifact_meta.py`, targeted `artifact_meta`/resolver tests, and bare `python3 -m pytest`; child `59zes-cix36` runs `mypy` on `plans.py`, `partition.py`, `suite_cache.py`, and `check_engine.py`, targeted caller tests, and bare `python3 -m pytest`; and child `20sah-nas68` runs whole-Set `mypy` across all ten modified modules, targeted alignment and parity tests, bare `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent`. Owner: `76xes-jum50`, `59zes-cix36`, `20sah-nas68`

## Open questions

### OQ-01: Are all backlog `34raq-qis62` obligations assigned to children in Set `fixresolverbar`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Core `artifact_meta` alignment (`76xes-jum50`), the four unpatched metadata-reader callers (`59zes-cix36`), and the five ad-hoc fallback consolidations plus `CHANGELOG.md` and whole-Set validation (`20sah-nas68`) cover every obligation of backlog `34raq-qis62`, and this orchestrator's checklist holds only `CONFIRM <child-id6> REACHED executed` rows. RESOLVED 2026-12-08 by evidence: the `## Child IPDs, sequence, and dependencies` table and the `Owner:` tags above.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 76xes-jum50` (optionally alongside `aw ipd board --set fixresolverbar` for the Set summary) confirming child `76xes-jum50` reached `executed` under `.aw/records/plans/executed/` with its `artifact_meta` diff and passing test output recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 59zes-cix36` (optionally alongside `aw ipd board --set fixresolverbar` for the Set summary) confirming child `59zes-cix36` reached `executed` under `.aw/records/plans/executed/` with its `plans`, `partition`, `suite_cache`, and `check_engine` diff and passing test output recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste `aw show 20sah-nas68` (optionally alongside `aw ipd board --set fixresolverbar` for the Set summary) confirming child `20sah-nas68` reached `executed` under `.aw/records/plans/executed/` with its consolidation diff, `CHANGELOG.md` entry, and passing whole-Set `mypy`, `python3 -m pytest`, `aw check`, `aw check meta`, and `aw sanitize --agent` output recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Do not execute directly before explicit human approval (`status: approved` in `aw show 91guv-nup95`) of this orchestrator and of each child (`76xes-jum50`, `59zes-cix36`, and `20sah-nas68`). All open questions are resolved. Scope fence: this orchestrator performs no code, test, or documentation work of its own; its declared `scope_paths` (inspected with `aw show 91guv-nup95`) covers only this plan file (justify any out-of-scope edit with `--scope-reason` and acknowledge any unmodified declared path with `--scope-ack`), and each child carries its own scope fence, validation evidence, and path-scoped `aw commit`. Lifecycle transition: under runner-managed execution (`aw oc run` / `aw agy run`), the runner enforces dependency order and retires this orchestrator to `executed` automatically once all three children (`76xes-jum50`, `59zes-cix36`, and `20sah-nas68`) reach a terminal status on disk (`executed`, `superseded`, or `not-executed`) and the orchestrator coverage gate passes, never via a hand-rolled `git mv`. In standalone direct retirement outside a runner, paste the actual `aw show <child-id6>` command output into `V-01`..`V-03` (hard MUST: never claim child execution or test results without pasting actual observed output), verify `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 91guv-nup95 --actor <agent/model> --message "<summary>" --apply`, and commit only through `aw commit 91guv-nup95 -- <paths>` (never raw `git commit`, never push).
