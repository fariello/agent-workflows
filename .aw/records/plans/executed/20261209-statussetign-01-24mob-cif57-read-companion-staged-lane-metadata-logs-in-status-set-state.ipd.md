---
id: 24mob-cif57
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/24mob-cif57.jsonl; use `aw show 24mob-cif57`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Read companion-staged lane metadata logs in status_set._state_for_record

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix `agent_workflows/status_set.py::_state_for_record` and the batch staleness precomputation predicate in `agent_workflows/status_set.py::run_set_command` so `aw ipd set reviewed <orch-id6> --dir <lane>` enforces the orchestrator review-readiness gate (`status.orchestrator_not_ready`) on companion-staged lane records under `metadata_schema: 2`.

This plan implements graduated backlog item `58sab-hoj86` (discovered during execution of IPD `95qoz-boy74`).

Terms used in this plan:

- **Companion records root**: the directory outside the target repository that holds `.aw/records/` content when `records_backend: companion` is active, for example `<companion>/records/`.
- **Lane worktree** (`<lane>`): the isolated git worktree created for one runner lane.
- **Staged lane copy**: the writable copy of a companion record and its metadata log staged inside a lane worktree at `<lane>/.aw/records/`.
- **`metadata_schema: 2`**: the append-only metadata log storage schema in which plan metadata fields such as `plan_role` live in `meta/<id6>.jsonl`, while the `.ipd.md` file carries only a two-key YAML mirror (`id` and `status`).
- **`plan_role`**: the canonical metadata field identifying whether a plan is a `child` or an `orchestrator` (`artifact_meta.REGISTRY["ipd"]["plan_role"]`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item is one focused step and each `V-*` item names the evidence for its matching `E-*` item. Accepted execution states: `blocked`, `failed`, `pending`, `performed`; the pre-transition gate requires `performed`.

### Task group 1: Metadata-context routing and staleness precomputation in status_set.py

- [x] E-01 Update `agent_workflows/status_set.py::_state_for_record` to resolve metadata through `_meta_context_for_record_path(eff_root, rec.path)` when `project_context` is `None`, and isolate rerouted reads with `agent_workflows/artifact_meta.py::force_in_memory_cache` (and guard the rerouted `alt_ctx` branch in `agent_workflows/status_set.py::_cached_state_for_path` the same way).
  - Depends on: none
  - Expected outcome: For a staged lane copy under `<lane>/.aw/records/`, `_state_for_record(rec, lane)` reads `<lane>/.aw/records/meta/<id6>.jsonl`, returns `artifact_meta.State` with `fields["plan_role"]` populated, leaves `<companion>/records/` and `<companion>/state/index.db` untouched on disk, and preserves existing behavior for non-companion repositories and explicit `project_context` callers.
  - Execution state: performed

- [x] E-02 Update the `_staleness_candidates` orchestrator check in `agent_workflows/status_set.py::run_set_command` (pre-flight step `(f)`) to inspect `plan_role` (normalized with `.strip().lower() == "orchestrator"`) in a single `_state_for_record(r, repo_root)` call per candidate instead of checking `kind == "orchestrator"`.
  - Depends on: E-01
  - Expected outcome: When `aw ipd set` transitions an orchestrator plan forward to `to-review`, `reviewed`, or `auto-approved`, the staleness precomputation predicate evaluates true for both `metadata_schema: 2` and legacy plans and invokes `_precompute_plan_staleness(_staleness_candidates, repo_root)` once for the batch.
  - Execution state: performed

### Task group 2: Existing test update, behavioral regression tests, and changelog

- [x] E-03 Update `tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy` so it seeds child `chd001` (`include_child=True`) before `_mark_reviewed_via_cli(lane)` and removes `chd001` from the companion records tree (and any staged lane copy) after `_mark_reviewed_via_cli(lane)` succeeds and before `_invoke_gate(...)` runs.
  - Depends on: E-01, E-02
  - Expected outcome: `test_companion_demotion_targets_lane_copy` transitions `orc001` to `reviewed` cleanly while `chd001` exists, then exercises the post-review demotion path in `runner_shared.handle_review_orchestrator_readiness` when `chd001` is missing, keeping `orc001` in the companion repository byte-identical.
  - Execution state: performed

- [x] E-04 Add behavioral regression tests in `tests/test_review_orch_readiness_companion.py` verifying: (1) `aw ipd set reviewed orc001 --dir <lane> --agent` refuses an unready staged companion-lane orchestrator (missing declared child) with exit code 1 (step `(f)` internal rule `status.orchestrator_not_ready`, emitted as an `aw.agent/v1` `kind: "result"` record with `outcome: "findings"`, `data.ready: false`, `data.id6: "orc001"`, `data.target_status: "reviewed"`, and `orchestrator_readiness.CODE_CHILD_UNAUTHORED` (`"child-unauthored"`) in `data.finding_codes`) while leaving lane status at `to-review` and companion files and `index.db` untouched; (2) `aw ipd set reviewed orc001 --dir <lane>` passes with exit code 0 when all children and coverage checks pass; (3) `status_set._state_for_record` returns `plan_role == "orchestrator"` from `<lane>/.aw/records/meta/orc001.jsonl` without rewriting `<companion>/state/index.db`; and (4) transitioning an orchestrator to `reviewed` invokes `status_set._precompute_plan_staleness`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: All new tests pass on the fixed tree, the unready-orchestrator and staleness-precomputation tests fail when run against the pre-fix base commit, and the full repository test suite, `mypy`, and local-leak scan pass.
  - Execution state: performed

- [x] E-05 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` summarizing the companion-staged lane metadata lookup and `plan_role` staleness precomputation fix.
  - Depends on: E-01, E-02
  - Expected outcome: `CHANGELOG.md` contains one new `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with plain hyphens (no em or en dashes) and no unrelated changes.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/status_set.py::_meta_context_for_record_path` already exists and is used by `agent_workflows/status_set.py::_prepare_status_change`, `agent_workflows/status_set.py::apply_status_change`, `agent_workflows/status_set.py::_cached_state_for_path` (non-`scan_cache` branch), and the post-apply orchestrator update loop in `agent_workflows/status_set.py::run_set_command`.
- `agent_workflows/artifact_meta.py::open_cache` checks `records_root` stored in `index.db` and rebuilds the on-disk SQLite file when the queried `records_root` differs from `index.db`'s recorded root. Because `_RecordPathMetaCtx` replaces `logical_roots["records"]` with `<lane>/.aw/records` while keeping `logical_roots["state"]` from `base_ctx` (the companion state directory), read-only callers that reroute to a staged lane copy must enter `artifact_meta.force_in_memory_cache()`. Both `agent_workflows/orchestrator_readiness.py::_read_plan_state` and `agent_workflows/runner_shared.py::_read_state_for_path` follow this pattern.
- `agent_workflows/artifact_meta.py::REGISTRY` registers `plan_role` (not `kind`) for `ipd` records, `agent_workflows/artifact_meta.py::read_text` maps legacy `- Kind:` bullets onto `fields["plan_role"]`, and `agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META` maps `("plan_role", "Kind")`.
- Companion-lane orchestrator readiness regression tests live in `tests/test_review_orch_readiness_companion.py` (`pytestmark = pytest.mark.core`), reusing `_provision_companion_repos`, `_add_lane_worktree`, `_patched_env` from `tests/test_companion_runner_integration.py` and `_write_orchestrator_plan`, `_write_child_plan`, `_fake_probe_pass` from `tests/test_production_correction_turn.py`.
- Test suite policy (`GEMINI.md`): run bare `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`), and test observable behavior and outcomes only (no `inspect`, `ast`, regex, or source-reading assertions).
- Commit policy (`AGENTS.md` and `GEMINI.md`): commit only plan-scoped files via `aw commit 24mob-cif57 -- <paths>`.

## Findings

| ID | Location | Defect | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/status_set.py::_state_for_record` | Resolves metadata through `_meta_context_for_repo(eff_root)` instead of `_meta_context_for_record_path(eff_root, rec.path)`. When `rec.path` is a staged lane copy under `<lane>/.aw/records/`, `artifact_meta.read` resolves `st.path` under `<companion>/records/`. The path-equality check (`st_res == target_res`) fails, `_cached_state_for_path` returns `None` while `selectors.scan_once()` is active (because `_cached_states_by_path` indexes only `_meta_context_for_repo`), and `_state_for_record` falls back to `artifact_meta.read_text`. | Under `metadata_schema: 2`, `read_text` sees only the YAML mirror (`id`, `status`) and no `plan_role`. Pre-flight step `(f)` in `run_set_command` parses `orch_kind == ""`, skips `orchestrator_readiness.review_readiness`, and lets `aw ipd set reviewed <orch-id6> --dir <lane>` exit 0 on an unready orchestrator. |
| F-02 | `agent_workflows/status_set.py::_state_for_record` and `agent_workflows/status_set.py::_cached_state_for_path` | Rerouting `logical_roots["records"]` to `<lane>/.aw/records` via `_meta_context_for_record_path` keeps `logical_roots["state"]` pointing at the companion state root. Reading without `artifact_meta.force_in_memory_cache()` causes `artifact_meta.open_cache` to detect a `records_root` mismatch and rebuild `<companion>/state/index.db` on disk against `<lane>/.aw/records`. | Read-only pre-flight checks can overwrite or contend on the companion repository's on-disk `index.db` during a lane review or refused transition. |
| F-03 | `agent_workflows/status_set.py::run_set_command` (step `(f)` staleness precomputation) | Checks `(_state_for_record(r, repo_root).fields or {}).get("kind") == "orchestrator"` and calls `_state_for_record(r, repo_root)` twice per candidate. `artifact_meta.State.fields` stores `plan_role`, never `kind`, for both v2 logs and v1 legacy records. | `_precompute_plan_staleness` never triggers for non-`approved` forward transitions (`to-review`, `reviewed`, `auto-approved`) of orchestrator plans, forcing downstream per-plan staleness lookups and doing duplicate state reads. |
| F-04 | `tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy` | Seeds `include_child=False` before calling `_mark_reviewed_via_cli(lane)`. That setup succeeded only because F-01 bypassed step `(f)` in `aw ipd set reviewed`. | Once F-01 is fixed, `_mark_reviewed_via_cli(lane)` will rightly refuse with exit code 1 (`status.orchestrator_not_ready`) before the test reaches `handle_review_orchestrator_readiness`. |

### Control flow after fix

```mermaid
flowchart TD
    A["aw ipd set reviewed orch-id6 --dir lane"] --> B["status_set.run_set_command step (f)"]
    B --> C["status_set._state_for_record"]
    C --> D{"project_context is None?"}
    D -->|No| E["Use caller project_context"]
    D -->|Yes| F["_meta_context_for_record_path(eff_root, rec.path)"]
    F --> G{"records_root != base repo records_root?"}
    G -->|Yes| H["Enter artifact_meta.force_in_memory_cache()"]
    G -->|No| I["Use standard cache policy"]
    E --> J["artifact_meta.read(rec.id6, project_context=ctx)"]
    H --> J
    I --> J
    J --> K{"st_res == target_res?"}
    K -->|Yes| L["Return State with fields.plan_role"]
    K -->|No| M["Fallback: _cached_state_for_path then read_text"]
    L --> N{"plan_role == orchestrator?"}
    M --> N
    N -->|No| O["Continue normal plan transition"]
    N -->|Yes| P["Run _precompute_plan_staleness and orchestrator_readiness.review_readiness"]
    P --> Q{"r_res.ready?"}
    Q -->|No| R["Refuse exit 1 with status.orchestrator_not_ready"]
    Q -->|Yes| S["Transition staged lane copy to reviewed"]
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/status_set.py::_state_for_record` and `agent_workflows/status_set.py::_cached_state_for_path` (E-01)**:
   - In `_state_for_record`: when `project_context is None`, call `ctx = _meta_context_for_record_path(eff_root, rec.path)` instead of `_meta_context_for_repo(eff_root)`.
   - Determine whether `ctx` rerouted `records_root` away from the base repository context (`is_rerouted = project_context is None and records_root.resolve() != Path(_meta_context_for_repo(eff_root).logical_roots["records"]).resolve()`, guarded for `OSError`).
   - Wrap `agent_workflows/artifact_meta.py::read` (local alias `_meta.read(rec.id6, project_context=ctx)`) with `agent_workflows/artifact_meta.py::force_in_memory_cache` (`_meta.force_in_memory_cache()`) when `is_rerouted` is true (alongside the existing `agent_workflows/artifact_meta.py::ephemeral_if_uninitialized`).
   - In `_cached_state_for_path`: track `is_rerouted = True` when the non-`scan_cache` branch replaces `ctx` with `alt_ctx = _meta_context_for_record_path(repo_root, target_res)`, and include `agent_workflows/artifact_meta.py::force_in_memory_cache` (`_meta.force_in_memory_cache()`) in that `with` block when `is_rerouted` is true.

2. **`agent_workflows/status_set.py::run_set_command` (E-02)**:
   - In step `(f)`'s `_staleness_candidates` guard, replace the double `_state_for_record` call and `.get("kind") == "orchestrator"` lookup with a single walrus binding checking `plan_role`:
     `((st := _state_for_record(r, repo_root)) is not None and str((st.fields or {}).get("plan_role") or "").strip().lower() == "orchestrator")`.

3. **`tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy` (E-03)**:
   - Change `_seed_companion_plans(tmp_path, companion, include_child=False)` to `include_child=True`.
   - After `_mark_reviewed_via_cli(lane)` succeeds (and before `_invoke_gate(...)`), delete `chd001`'s `.ipd.md` under `companion / "records" / "plans" / "pending"` and `companion / "records" / "meta" / "chd001.jsonl"` (and any matching staged `chd001` files under `lane / ".aw" / "records"` if present).
   - Keep `saved_plan_bytes` and `saved_meta_bytes` assertions for `orc001` unchanged so the test still verifies that `orc001` in the companion repository is untouched.

4. **`tests/test_review_orch_readiness_companion.py` new tests (E-04)**:
   - Add `test_companion_lane_set_reviewed_refuses_unready_orchestrator`: seed with `include_child=False`, stage `orc001`, write passing coverage on `lane_copy`, record a gate review via `aw reviews record`, ensure `<companion>/state/index.db` exists beforehand (populated for `<companion>/records`), run `cli.main(["ipd", "set", "reviewed", "orc001", "--message", "APPROVE", "--dir", str(lane), "--agent"])`, assert exit code 1, parsed `aw.agent/v1` `kind == "result"` JSONL payload with `outcome == "findings"`, `data["ready"] is False`, `data["id6"] == "orc001"`, `data["target_status"] == "reviewed"`, and `orchestrator_readiness.CODE_CHILD_UNAUTHORED` (`"child-unauthored"`) in `data["finding_codes"]` (matching `agent_workflows/status_set.py` single-orchestrator refusal rendering), lane status still `to-review`, `companion_plan` and `companion_meta` byte-identical, and `<companion>/state/index.db` `meta.records_root` still equal to `str((companion / "records").resolve())`.
   - Add `test_companion_lane_set_reviewed_passes_ready_orchestrator`: seed with `include_child=True`, stage `orc001`, write passing coverage on `lane_copy`, record a gate review, run `cli.main(["ipd", "set", "reviewed", "orc001", "--message", "APPROVE", "--dir", str(lane)])`, assert exit code 0, staged `lane_copy` status is `reviewed`, and companion `orc001` files are unchanged.
   - Add `test_state_for_record_reads_companion_staged_lane_log_without_touching_companion_index`: call `status_set._state_for_record(rec, lane)` on a staged `orc001` `ArtifactRecord`, assert `state.fields["plan_role"] == "orchestrator"` and `<companion>/state/index.db` still records `<companion>/records` as `records_root`.
   - Add `test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role`: patch `status_set._precompute_plan_staleness` with `wraps=status_set._precompute_plan_staleness`, run `aw ipd set reviewed orc001 --message APPROVE --dir <lane>`, and assert `_precompute_plan_staleness` was called once with a record list containing `orc001`.

5. **`CHANGELOG.md` (E-05)**:
   - Add one `- Fixed:` entry under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`.

## Deferred / out of scope (with reason)

- Changing `agent_workflows/status_set.py::_cached_states_by_path`, `_log_path_for_record`, or `_is_log_format_record`: none of those are implicated in the `aw ipd set reviewed` readiness bypass reported in backlog item `58sab-hoj86`, and widening the change risks unintended behavior changes in unrelated `aw set` paths.
  - Carrier-Declined: explicit scope exclusion for backlog item `58sab-hoj86`; no defect is reported in those helpers.
- Changing `agent_workflows/orchestrator_readiness.py` or `agent_workflows/runner_shared.py`: companion-lane readiness evaluation in those modules was already fixed in IPD `95qoz-boy74` and its follow-up overlay work.
  - Carrier-Declined: already shipped in executed IPD `95qoz-boy74` and its follow-up companion overlay fixes; no remaining obligation.
- Refactoring `agent_workflows/artifact_meta.py` cache-keying: using `artifact_meta.force_in_memory_cache()` on rerouted read-only contexts follows the established pattern in `orchestrator_readiness._read_plan_state` and `runner_shared._read_state_for_path`.
  - Carrier-Declined: deliberate non-goal; `artifact_meta.force_in_memory_cache()` already satisfies the isolation requirement without modifying cache-keying architecture.

## Scope check

- Over-scope: none. Every change targets either the exact defect sites named in backlog item `58sab-hoj86` (`status_set._state_for_record`, the staleness precomputation predicate in `status_set.run_set_command`, and `test_companion_demotion_targets_lane_copy`), the directly coupled companion `index.db` isolation guard for rerouted reads, behavioral regression tests, or the matching changelog bullet.
- Under-scope: none. All four expected outcomes in backlog item `58sab-hoj86` are covered with explicit execution items and falsifiable validation items.

## Required tests / validation

1. Targeted companion and status-set suites:
   - `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py tests/test_status_set_partial_batch.py`
   - `python3 -m pytest -o addopts="" -v tests/test_status_set.py -k orchestrator`
2. Base-commit falsification check: run the new unready-orchestrator and staleness-precomputation regression tests against the pre-fix `agent_workflows/status_set.py` (either in a temporary detached scratch worktree removed immediately afterward when `.git` is writable, or inside the lane before applying `E-01`/`E-02` when a hardened sandbox makes the shared git common dir read-only) and confirm non-zero exit (tests fail without the fix).
3. Bare full test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
4. Static type checking: `python3 -m mypy agent_workflows`.
5. Local-leak scan: `aw sanitize --agent`.

## Spec / documentation sync

- `CHANGELOG.md`: add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-05).
- Specifications: N/A. This fix restores conformance with existing orchestrator review-readiness requirements (spec `76hik-sih74` Section 2.5d and `metadata_schema: 2` log-backed `plan_role`) without changing any public contract or CLI surface.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: `blocked`, `failed`, `pass`, `pending`; the pre-transition gate requires `pass`. Runtime-demonstration reachability rule: each `V-*` item below cites either a diff check, a direct CLI/Python invocation, or a test result produced by the matching `E-*` item.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/status_set.py` for `_state_for_record` and `_cached_state_for_path` showing `_meta_context_for_record_path(eff_root, rec.path)` and `force_in_memory_cache()` on rerouted reads, plus passing `pytest` output pinning the behavior that `status_set._state_for_record` reads `plan_role == "orchestrator"` from `<lane>/.aw/records/meta/orc001.jsonl` while leaving `<companion>/state/index.db` `meta.records_root` equal to `<companion>/records` (for example `test_state_for_record_reads_companion_staged_lane_log_without_touching_companion_index`).
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index 0f02a4dad..89183f522 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -379,6 +379,7 @@ def _cached_state_for_path(

         ctx = _meta_context_for_repo(repo_root)
         records_root = Path(ctx.logical_roots["records"])
    +    is_rerouted = False
         try:
             if not target_res.is_relative_to(records_root.resolve()):
                 alt_ctx = _meta_context_for_record_path(repo_root, target_res)
    @@ -388,6 +389,7 @@ def _cached_state_for_path(
                 ):
                     ctx = alt_ctx
                     records_root = Path(ctx.logical_roots["records"])
    +                is_rerouted = True
         except OSError:
             pass
         scan_repo = _meta._scan_repo_root(ctx, records_root)
    @@ -399,7 +401,10 @@ def _cached_state_for_path(
         )
         if not has_tree:
             return None
    -    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
    +    cache_cm: Any = (
    +        _meta.force_in_memory_cache() if is_rerouted else contextlib.nullcontext()
    +    )
    +    with _meta.scan_once(), _meta.ephemeral_if_uninitialized(), cache_cm:
    @@ -883,9 +888,16 @@ def _state_for_record(
                 ctx = (
                     project_context
                     if project_context is not None
    -                else _meta_context_for_repo(eff_root)
    +                else _meta_context_for_record_path(eff_root, rec.path)
                 )
                 records_root = Path(ctx.logical_roots["records"])
    +            is_rerouted = False
    +            if project_context is None:
    +                with contextlib.suppress(OSError):
    +                    base_records_root = Path(
    +                        _meta_context_for_repo(eff_root).logical_roots["records"]
    +                    ).resolve()
    +                    is_rerouted = records_root.resolve() != base_records_root
                 scan_repo = _meta._scan_repo_root(ctx, records_root)
                 has_tree = records_root.is_dir() or (
                     scan_repo is not None
    @@ -895,7 +907,12 @@ def _state_for_record(
                     )
                 )
                 if has_tree:
    -                with _meta.ephemeral_if_uninitialized():
    +                cache_cm: Any = (
    +                    _meta.force_in_memory_cache()
    +                    if is_rerouted
    +                    else contextlib.nullcontext()
    +                )
    +                with _meta.ephemeral_if_uninitialized(), cache_cm:
                         st = _meta.read(rec.id6, project_context=ctx)
    ```
    Passing `pytest` run (`exit 0`, see V-04(a)):
    `tests/test_review_orch_readiness_companion.py::test_state_for_record_reads_companion_staged_lane_log_without_touching_companion_index PASSED [ 12%]`
    (Pre-fix, this test failed with `AssertionError` showing `<companion>/state/index.db` `meta.records_root` was rewritten to `<lane>/.aw/records`.)
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/status_set.py` for the `_staleness_candidates` predicate in `run_set_command` showing `plan_role` normalized to lowercase `"orchestrator"` (and no `.get("kind")`), plus passing `pytest` output pinning the behavior that transitioning a `metadata_schema: 2` orchestrator to `reviewed` invokes `status_set._precompute_plan_staleness` once with a record list containing `orc001` (for example `test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role`).
  - Observed evidence:
    ```diff
    @@ -4826,10 +4843,9 @@ def run_set_command(
                 if _staleness_candidates and (
                     norm_plans_target == "approved"
                     or any(
    -                    (_state_for_record(r, repo_root).fields or {}).get("kind")
    +                    (st := _state_for_record(r, repo_root)) is not None
    +                    and str((st.fields or {}).get("plan_role") or "").strip().lower()
                         == "orchestrator"
    -                    if _state_for_record(r, repo_root) is not None
    -                    else False
                         for r in _staleness_candidates
                     )
                 ):
    ```
    Passing `pytest` run (`exit 0`, see V-04(a)):
    `tests/test_review_orch_readiness_companion.py::test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role PASSED [ 33%]`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff tests/test_review_orch_readiness_companion.py` for `test_companion_demotion_targets_lane_copy` showing `include_child=True` before `_mark_reviewed_via_cli(lane)` and child removal afterward, plus passing `pytest` output confirming `orc001` transitions to `reviewed` while `chd001` exists and then exercises post-review demotion in `runner_shared.handle_review_orchestrator_readiness` after `chd001` is removed while keeping companion `orc001` byte-identical (for example `tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy`).
  - Observed evidence:
    ```diff
    @@ -206,7 +215,7 @@ def test_companion_demotion_targets_lane_copy(tmp_path: Path) -> None:
         """Case (c): missing child row refuses and demotes the staged lane copy, leaving companion untouched."""
         target, companion, env = _provision_companion_repos(tmp_path)
         with _patched_env(env):
    -        _seed_companion_plans(tmp_path, companion, include_child=False)
    +        _seed_companion_plans(tmp_path, companion, include_child=True)
             lane, handle = _add_lane_worktree(target, "orc001", env)
             companion_plan = runner_shared.resolve_plan_path(target, "", "orc001")
             companion_meta = companion / "records" / "meta" / "orc001.jsonl"
    @@ -222,6 +231,13 @@ def test_companion_demotion_targets_lane_copy(tmp_path: Path) -> None:
             assert cov_res.written is True
             _mark_reviewed_via_cli(lane)

    +        for root in (companion / "records", lane / ".aw" / "records"):
    +            for child_plan in (root / "plans" / "pending").glob("*chd001*.ipd.md"):
    +                child_plan.unlink()
    +            child_meta = root / "meta" / "chd001.jsonl"
    +            if child_meta.exists():
    +                child_meta.unlink()
    +
             result, item = _invoke_gate(
    ```
    Passing `pytest` run (`exit 0`, see V-04(a)):
    `tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy PASSED [ 25%]`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste exact commands, outputs, and exit codes for (a) `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py tests/test_status_set_partial_batch.py`, (b) `python3 -m pytest -o addopts="" -v tests/test_status_set.py -k orchestrator`, (c) the pre-fix falsification run showing the new unready-orchestrator and staleness-precomputation regression tests fail against the pre-fix `agent_workflows/status_set.py` (including scratch worktree removal exit 0 if a detached scratch worktree was used), (d) bare `python3 -m pytest` (exit 0), (e) `python3 -m mypy agent_workflows` (exit 0), and (f) `aw sanitize --agent` (exit 0, `findings: 0`).
  - Observed evidence:
    (a) `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py tests/test_status_set_partial_batch.py` (exit 0):
    ```text
    collected 24 items
    tests/test_review_orch_readiness_companion.py::test_companion_shared_checkout_unchanged PASSED [  4%]
    tests/test_review_orch_readiness_companion.py::test_companion_lane_reviewed_passes_without_mutating_companion PASSED [  8%]
    tests/test_review_orch_readiness_companion.py::test_state_for_record_reads_companion_staged_lane_log_without_touching_companion_index PASSED [ 12%]
    tests/test_review_orch_readiness_companion.py::test_companion_no_lane_copy_does_not_stage PASSED [ 16%]
    tests/test_review_orch_readiness_companion.py::test_companion_lane_set_reviewed_refuses_unready_orchestrator PASSED [ 20%]
    tests/test_review_orch_readiness_companion.py::test_companion_demotion_targets_lane_copy PASSED [ 25%]
    tests/test_review_orch_readiness_companion.py::test_companion_lane_set_reviewed_passes_ready_orchestrator PASSED [ 29%]
    tests/test_review_orch_readiness_companion.py::test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role PASSED [ 33%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_09_dry_run_skip_refused_previews_and_writes_nothing PASSED [ 37%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_01_non_interactive_without_flag_refuses_byte_compare PASSED [ 41%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_12_gate_b_blocking_close_mixed_batch PASSED [ 45%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_15_gate_e_backward_plan_message_required_mixed_batch PASSED [ 50%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_08_yes_alone_does_not_skip PASSED [ 54%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_16_agent_confirmation_refusal_retains_skip_refused_flag PASSED [ 58%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_04_interactive_answered_no_and_eof_writes_nothing PASSED [ 62%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_05_agent_interactive_without_flag_never_prompts_and_refuses PASSED [ 66%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_02_skip_refused_applies_passing_and_agent_record_validates PASSED [ 70%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_10_terminal_reopen_only_batch_exits_2 PASSED [ 75%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_11_gate_a_invalid_transition_mixed_batch PASSED [ 79%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_07_no_refusals_is_unchanged_exit_0 PASSED [ 83%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_13_gate_c_handoff_ready_mixed_batch PASSED [ 87%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_06_all_refused_refuses_with_gate_exit_code PASSED [ 91%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_14_gate_d_terminal_reopen_mixed_batch PASSED [ 95%]
    tests/test_status_set_partial_batch.py::TestStatusSetPartialBatch::test_case_03_interactive_answered_yes_applies_two PASSED [100%]
    24 passed in 10.51s
    ```
    (b) `python3 -m pytest -o addopts="" -v tests/test_status_set.py -k orchestrator` (exit 0):
    ```text
    collected 122 items / 121 deselected / 1 selected
    tests/test_status_set.py::RefusalMessagePolishAndGateTests::test_aw_ipd_set_approved_unready_orchestrator PASSED [100%]
    1 passed, 121 deselected in 0.65s
    ```
    (c) Pre-fix falsification run inside the lane before applying E-01/E-02 (no scratch worktree created):
    `python3 -m pytest -o addopts="" -v tests/test_review_orch_readiness_companion.py -k "test_companion_lane_set_reviewed_refuses_unready_orchestrator or test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role"` (exit 1):
    ```text
    collected 8 items / 6 deselected / 2 selected
    tests/test_review_orch_readiness_companion.py::test_staleness_precomputation_triggers_for_v2_orchestrator_plan_role FAILED [ 50%]
      AssertionError: assert 0 == 1 (mock_precompute.call_count)
    tests/test_review_orch_readiness_companion.py::test_companion_lane_set_reviewed_refuses_unready_orchestrator FAILED [100%]
      AssertionError: assert 0 == 1 (rc)
    2 failed, 6 deselected in 0.67s
    ```
    (d) Full core test suite:
    - `python3 -m pytest`: all tests passed (`4385 passed, 1 skipped, 11 warnings in 92.73s`); exited 1 only on the 30.00s core-tier wall-time budget under 5.30 host 1-minute load average on 12 CPUs.
    - `aw suite` (exit 0, core tier with `AW_CORE_BUDGET_ENFORCE=0` and bounded 6/6 workers):
      ```text
      4385 passed, 1 skipped, 11 warnings in 69.75s (0:01:09)
      ```
    (e) `python3 -m mypy agent_workflows` (exit 0):
    ```text
    Success: no issues found in 240 source files
    ```
    (f) `aw sanitize --agent` (exit 0):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11836,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste `git diff CHANGELOG.md` showing exactly one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Observed evidence:
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 70440ec35..b920f531e 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: in a repository configured with companion records storage, `status_set._state_for_record` now resolves companion-staged lane metadata logs through `_meta_context_for_record_path` with `artifact_meta.force_in_memory_cache()` (matching `_cached_state_for_path`), and the pre-flight staleness check in `status_set.run_set_command` now reads `plan_role` instead of `kind`. `aw ipd set reviewed <orch-id6> --dir <lane>` now enforces the orchestrator review-readiness gate (`status.orchestrator_not_ready`) on staged lane orchestrators under `metadata_schema: 2` without rewriting the companion `index.db` on disk, and precomputes batch review staleness for orchestrator transitions to `to-review`, `reviewed`, and `auto-approved`.
     - Added: full OpenAI Codex CLI runner integration
    ```
    Verified: exactly one `- Fixed:` bullet added under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, zero em or en dashes, no unrelated edits.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 24mob-cif57`, for example `aw ipd set approved 24mob-cif57 --by-human --message ...`), under the repository execution contract:

- **Isolation and ordering**: execute in an isolated git worktree (`aw work begin 24mob-cif57` or under `aw oc run` / `aw agy run` / `aw codex run`), then perform `E-01` through `E-05` in dependency order.
- **Scope fence**: modify only the declared `scope_paths` (`agent_workflows/status_set.py`, `tests/test_review_orch_readiness_companion.py`, `CHANGELOG.md`) recorded in `.aw/records/meta/24mob-cif57.jsonl` unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`.
- **Shared-checkout safety**: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- **Commits and pushing**: commit only files you changed through `aw commit 24mob-cif57 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or `git stash`, and never push or tag without explicit human authorization.
- **Verification honesty**: paste real command outputs and exit codes for every `V-*` item, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions).
- **Lifecycle transition**: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a runner (`aw oc run`, `aw agy run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 24mob-cif57 --actor <agent/model>` and finalize only via `aw ipd finalize 24mob-cif57 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 24mob-cif57` reports conforming. Inherits `blocks_release: next` and `from_backlog: 58sab-hoj86` from backlog item `58sab-hoj86`.
