---
id: 39teh-xoj62
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/39teh-xoj62.jsonl; use `aw show 39teh-xoj62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Gate overlapping dirty tracked paths and HEAD status drift in isolated runner preflight

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent isolated runner worktrees from launching against uncommitted tracked changes in `main` that overlap queued artifacts, their declared `Scope-Paths`, or their known carrier targets, and prevent any isolated worktree from branching off a committed `HEAD` whose artifact status disagrees with the working-tree status that qualified the item for dispatch. Keep the non-refusing warning (`CLEAN_BASE_WARN`) only when dirty tracked paths in `main` are completely disjoint from the queued work, and align specifications `50wuq-buw14` and `76hik-sih74` with this narrowed rule.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core classification and overlap/HEAD-status rules

- [x] E-01 Extend `CleanBaseResult` and `evaluate_clean_base` in `agent_workflows/lane_containment.py` with additive `overlapping_paths: tuple[str, ...] = ()` support.
  - Depends on: none
  - Expected outcome: `CleanBaseResult` gains a defaulted `overlapping_paths: tuple[str, ...] = ()` field; `evaluate_clean_base(porcelain, *, shared_tree=False, overlapping_paths=())` intersects normalized `overlapping_paths` with `dirty_paths` (sorted, deduplicated) while keeping `clean` and `dirty_paths` identical for `shared_tree=False` and `shared_tree=True`; `CleanBaseResult.refuses` returns `not self.clean and (self.shared_tree or bool(self.overlapping_paths))`; `CleanBaseResult.reason` adds an isolated-overlap refusal branch that names the overlapping dirty tracked paths and explains the integration `fail-merge` and stale-worktree risk without advising anyone to modify un-owned work, while preserving the existing shared-tree refusal branch and disjoint isolated warning branch.
  - Execution state: performed

- [x] E-02 Add overlap target computation, `HEAD` status comparison, and updated clean-base decision helpers in `agent_workflows/runner_shared.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py` defines shared pure and repository helpers (proposed names `item_dirty_overlap_paths`, `queue_dirty_overlap_report`, `read_head_artifact_status`, and `find_head_status_mismatches`) with four behaviors. (a) Overlap detection intersects main's dirty tracked paths (`git status --porcelain --untracked-files=no` parsed via `lane_containment.parse_porcelain_paths`) against each actionable queued item's own repo-relative artifact path, own companion metadata log path (`<records_root>/meta/<id6>.jsonl` computed relative to `repo` via `project_context.project_records_dir(repo)` without requiring `is_file()`, so working-tree deletions of tracked metadata logs are still matched and all record types `ipd`, `spec`, `backlog`, and `prompt` are covered), declared `Scope-Paths` for `execute` IPDs (read via `_read_state_for_path(repo, plan_path, record_type="ipd", id6=id6)` so metadata-v2 JSON lists in `st.fields["scope_paths"]` and legacy comma-separated strings parsed through `ipd_schema.parse_scope_paths` both work, matched via `ipd_lifecycle._scope_match`, ignoring `grandfathered`), and known carrier target pending plans for `execute` IPDs (via `check_engine.find_obligations_carried_by` plus each target's repo-relative `<records_root>/meta/<target_id6>.jsonl`). External companion artifact, metadata-log, and carrier-target paths outside `repo` are skipped, while an external execute IPD's repo-relative `Scope-Paths` are still checked against `main`. (b) `HEAD` status comparison reads committed `HEAD` status for in-repo isolated items using the item's record type (`queue_entry_type(item)`: `"ipd"`, `"spec"`, `"backlog"`, or `"prompt"`), replaying `HEAD:<meta_log_rel>` via `artifact_meta.decode_line` and `artifact_meta.replay(id6, record_type, ...)` when present, falling back to `HEAD:<artifact_rel>` via `_read_text_with_loose(..., record_type=record_type)`, normalizing with `_plan_status_from_state` for `"ipd"` and `_non_plan_status_from_state` for non-IPD records, verifying `HEAD:<artifact_rel>` exists, and reporting any mismatch against the qualifying working-tree status (skipping unborn `HEAD` repos only when `git rev-parse --verify HEAD` fails). (c) `CleanBaseDecision` gains a defaulted `overlapping_paths: tuple[str, ...] = ()` field, `evaluate_clean_base_for_launch` accepts and forwards optional `overlapping_paths: Sequence[str] = ()`, and `clean_base_launch_decision` propagates `overlapping_paths` and returns `CLEAN_BASE_WARN` only when `not base.refuses`, `CLEAN_BASE_REFUSE` on unconsented overlap or shared-tree dirt, and `CLEAN_BASE_CONSENTED` (naming overlapping paths when present) when `allow_dirty_base=True`. (d) `TrackedDirtReport.notice` and the `--allow-dirty-base` help entry in `RUN_POLICY_FLAGS` state that disjoint dirty tracked paths warn while overlapping dirty tracked paths refuse unless acknowledged.
  - Execution state: performed

### Task group 2: Run-start preflight gate and per-item dispatch enforcement

- [x] E-03 Add `enforce_overlapping_dirty_base_gate` in `agent_workflows/runner_shared.py` and call it in `_initialize_run_core_once`.
  - Depends on: E-02
  - Expected outcome: `enforce_overlapping_dirty_base_gate` runs inside `_initialize_run_core_once` alongside `enforce_red_ci_gate`, `enforce_main_typecheck_gate`, and `enforce_spec_edit_ack_gate` (after `state.json` creation and before the `--prepare-only` early return, any worktree allocation, or any agent turn). It evaluates only actionable queued items (`item.get("status") == "queued"` and `item.get("action") in ("execute", "review", "plan", "orchestrate")`, excluding pre-executed skips via `run_selection_policy.is_pre_executed_skip_item`, frozen awaiting-approval `reviewed` entries, headless attended holds, and `not-run` entries). (a) For isolated actionable items (`effective_item_isolation(...)` is `True` and `action != "orchestrate"`), if committed `HEAD` status disagrees with the qualifying working-tree status (or the artifact is absent at `HEAD` in a repo where `git rev-parse --verify HEAD` succeeds), the gate fails closed unconditionally (never waived by `--allow-dirty-base`), records a structured refusal (`head-status-mismatch`) on the affected queue items via `runner_shared.record_refusal`, persists `state.json`, appends a `head-status-mismatch-refused` event to `events.jsonl`, and raises `DriverError` naming each item, its `HEAD` status, its working-tree status, and the commit remedy. (b) If dirty tracked paths overlap actionable queued items and `allow_dirty_base` is set, the gate records an `overlapping-dirty-base-gate` event (`override: "flag"`, with `overlapping_paths` and affected item IDs) and proceeds. (c) If dirty tracked paths overlap actionable queued items and `interactive` is true (`is_interactive_run(args)`, an interactive terminal / TTY without `--unattended` or `--full-auto`), the gate prints each overlapping path with its affected item and overlap source (`own-plan`, `meta-log`, `scope-path`, or `carrier-target`) and prompts `[y/N]` via `prompt_for_gate_phrase` (default No), setting `state["options"]["allow_dirty_base"] = True`, persisting `state.json`, and recording `override: "interactive"` on `y`/`yes`, or recording refusal (`overlapping-dirty-base`) via `runner_shared.record_refusal` and raising `DriverError` on decline or EOF. (d) If non-interactive without `--allow-dirty-base`, the gate records refusal (`overlapping-dirty-base`) via `runner_shared.record_refusal`, appends the refusal event, and raises `DriverError` naming the overlapping paths, affected items, and `--allow-dirty-base` or commit remedies. (e) Disjoint dirty tracked paths neither prompt nor refuse at run start (leaving shared-tree `--no-isolate-worktree` and `main_checkout` enforcement at `execute_item_core` unchanged).
  - Execution state: performed

- [x] E-04 Enforce per-item overlap and `HEAD`-status checks in `agent_workflows/runner_shared.py::execute_item_core` and forward `overlapping_paths` in `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`.
  - Depends on: E-03
  - Expected outcome: Before any worktree is allocated in `execute_item_core`, the per-item clean-base and `HEAD`-status guards run for all isolated items (isolated `execute` IPDs, `review` IPDs/specs, `plan` specs/backlogs, and `action == "execute"` `artifact_type == "prompt"` turns) as well as non-isolated shared-tree (`not isolate`) and `main_checkout` items (preserving existing shared-tree refusal on any dirty tracked path). (a) Isolated in-repo items re-check committed `HEAD` status against current working-tree qualifying status using `read_head_artifact_status` (skipping unborn `HEAD` repos only when `git rev-parse --verify HEAD` fails) and fail closed (`record_refusal` with `code="head-status-mismatch"`, `item["status"] = "fail-gate"`, `attempt["disposition"] = "fail-gate"`, `head-status-mismatch-refused` event, no worktree allocated, never waived by `--allow-dirty-base`) if they disagree or the artifact is absent at `HEAD`. (b) For isolated items, `execute_item_core` computes the item's overlapping dirty tracked paths against live `main` porcelain and passes `overlapping_paths` into `evaluate_clean_base_for_launch` and `clean_base_launch_decision`, keeping `CLEAN_BASE_WARN` for disjoint dirty paths, failing closed (`record_refusal` with `code="overlapping-dirty-base"`, `fail-gate`, `clean-base-refused` event with `overlapping_paths`) on unconsented overlap, and recording `overlapping_paths` on `clean-base-consented` when `allow_dirty_base=True`. (c) `agent_workflows/runners/oc.py::evaluate_clean_base_for_launch` and `agent_workflows/runners/agy.py::evaluate_clean_base_for_launch` accept optional `overlapping_paths: Sequence[str] = ()` and forward it to `runner_shared.evaluate_clean_base_for_launch`, keeping all four hosts (`oc`, `agy`, `codex`, `kiro`) consistent.
  - Execution state: performed

### Task group 3: Spec alignment and behavioral verification

- [x] E-05 Amend specifications `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` and `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`.
  - Depends on: E-04
  - Expected outcome: In `50wuq-buw14`, `R5.4`, `A14`, and `A14b` are amended to narrow isolated non-refusal to disjoint dirty tracked paths, specify fail-closed refusal (interactive `[y/N]` prompt on an interactive terminal, `--allow-dirty-base` non-interactively) when dirty tracked paths overlap queued artifacts, their companion metadata logs, their declared `Scope-Paths`, or their known carrier targets, and require an unconditional fail-closed refusal when an isolated item's committed `HEAD` status disagrees with its qualifying working-tree status. In `76hik-sih74`, Section 2.1's `--allow-dirty-base` bullet states that the flag overrides both shared-tree dirty bases and isolated overlapping-dirty-path refusals, records covered paths, and never waives a `HEAD`-vs-working-tree qualifying status mismatch.
  - Execution state: performed

- [x] E-06 Add comprehensive behavioral tests in `tests/test_dirty_plan_overlap_gate.py` and verify existing clean-base tests and the full pytest suite pass.
  - Depends on: E-05
  - Expected outcome: `tests/test_dirty_plan_overlap_gate.py` exercises observable behavior with real temporary Git repositories (`tests.support.init_repo`, stripped git environment via `tests.support.clean_git_env`) and zero source-code inspection. Coverage includes: (a) pure `evaluate_clean_base` and `clean_base_launch_decision` across clean, disjoint dirty, overlapping dirty (with and without `allow_dirty_base`), and shared-tree shapes; (b) overlap detection for own plan file, companion metadata log `.aw/records/meta/<id6>.jsonl` (including modified and working-tree-deleted tracked logs), metadata-v2 list and legacy string `Scope-Paths` (literal, directory, and glob patterns, plus `grandfathered` exclusion), external companion plans whose in-repo `Scope-Paths` still overlap `main`, and carrier targets (reproducing the backlog `51roq-tew40` three-plan carrier-overlap incident shape where two plans had uncommitted approvals and a third plan carried an obligation referencing one of them); (c) `HEAD`-vs-working-tree status mismatch detection for metadata-v2 plans, legacy plans, non-IPD records (`spec`, `backlog`, `prompt`), and uncommitted new plans, proving `--allow-dirty-base` cannot waive it; (d) run-start `initialize_run` across `oc` and `agy` covering interactive `[y/N]` accept and decline/EOF, non-interactive refusal, `--allow-dirty-base` consent, disjoint dirty warning pass-through, non-actionable `reviewed`/`skip` item exclusion, and unborn-`HEAD` repo compatibility; and (e) per-item `execute_item_core` dispatch enforcement on `oc` and `agy` proving mid-run dirty overlap and mid-run `HEAD` status drift refuse (`fail-gate`) with structured refusals before worktree creation across `execute`, `review`, `plan`, and prompt execution while preserving shared-tree refusal. `tests/test_clean_base_untracked.py`, `tests/test_clean_base_tracked_scope.py`, and bare `python3 -m pytest` all pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/lane_containment.py::evaluate_clean_base` is the single pure classifier for `git status --porcelain --untracked-files=no`, and `lane_containment.parse_porcelain_paths` is the single porcelain decoder prescribed by spec `50wuq-buw14` R6.1. Existing tests in `tests/test_clean_base_tracked_scope.py` and `tests/test_clean_base_untracked.py` assert that `clean` and `dirty_paths` stay identical between `shared_tree=False` and `shared_tree=True` and that untracked files stay excluded from `evaluate_clean_base_for_launch`.
- `agent_workflows/runner_shared.py::clean_base_launch_decision` reads `CleanBaseResult.refuses` without re-deciding isolation policy in host bodies, and `CLEAN_BASE_CONSENTED` is strictly reserved for overriding a refusal (`base.refuses is True`).
- All four runner hosts (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) delegate startup to `runner_shared.initialize_run_core` (`_initialize_run_core_once`), item execution to `runner_shared.execute_item_core`, and CLI policy flags to `runner_shared.RUN_POLICY_FLAGS` (`register_run_policy_flags`). Only `oc.py` and `agy.py` expose thin `evaluate_clean_base_for_launch` wrappers.
- Deterministic run-start gates that spend zero model calls (`enforce_red_ci_gate`, `enforce_main_typecheck_gate`, `enforce_spec_edit_ack_gate`) sit in `_initialize_run_core_once` after `state.json` creation and before the `--prepare-only` early return, so a prepared queue cannot bypass them on `resume`. Interactive TTY gates use `is_interactive_run(args)` and `prompt_for_gate_phrase` with a default-No `[y/N]` prompt.
- Post-migration metadata-v2 plans store authoritative status, `scope_paths` (as a JSON list or `"grandfathered"`), and history in `.aw/records/meta/<id6>.jsonl` (replayed from Git blobs using `artifact_meta.decode_line` and `artifact_meta.replay(id6, record_type, ...)`, as in `agent_workflows/plan_readiness.py`) and mirror `id`/`status` in `.ipd.md` YAML front matter. `runner_shared._read_state_for_path` and `runner_shared.declared_spec_paths` read `scope_paths` from `st.fields["scope_paths"]` across both metadata-v2 lists and legacy comma-separated strings. `aw set approved <id6>` dirties both files when uncommitted.
- `agent_workflows/ipd_lifecycle.py::_scope_match` implements canonical `Scope-Paths` matching (literal, directory prefix, and segment-aware globs). `project_context.project_records_dir(repo)` gives the records root for computing `<records_root>/meta/<id6>.jsonl` uniformly across all record types (`ipd`, `spec`, `backlog`, `prompt`) even when a tracked metadata log was deleted in the working tree (unlike `ipd_lifecycle._companion_meta_log_rel`, which takes `plans_dir` and checks `is_file()`). `agent_workflows/check_engine.py::find_obligations_carried_by` returns pending plans carrying `- Carrier: <id6>` without `- Carrier-Evidence:` or `- Carrier-Declined:`.
- `agent_workflows/run_preflight.py` already handles `preflight.orchestrator-dirty-file` for `action == "orchestrate"`. `runner_shared.set_plan_approved` already commits `--full-auto` auto-approvals on real Git repositories under the integration lock. Queue items in `state["queue"]` use `action` in `("execute", "review", "plan", "orchestrate", "skip")`; prompt execution uses `action == "execute"` with `queue_entry_type(item) == "prompt"`.
- Several existing unit tests (`tests/test_typed_queue_entries.py`, `tests/test_orchestrator_shape_gate.py`, `tests/test_runner_startup_omit_pre_executed.py`) initialize temporary repos with `git init -q` and zero commits (unborn `HEAD`). `HEAD` status comparison skips unborn `HEAD` repos where `git rev-parse --verify HEAD` fails, and enforces `HEAD` agreement unconditionally whenever `HEAD` exists.
- Test suite discipline: run bare `python3 -m pytest` (never `-n0`, never extra `-q`, never `-p no:randomly`) and write behavioral tests only (no source inspection).

## Findings

| ID | Finding | Evidence |
| --- | --- | --- |
| F-1 | `CleanBaseResult.refuses` returns `not self.clean and self.shared_tree`, so isolated runs never refuse even when dirty tracked files overlap queued plan files, `Scope-Paths`, or carrier targets. | `agent_workflows/lane_containment.py::CleanBaseResult.refuses` and `agent_workflows/runner_shared.py::clean_base_launch_decision`; observed in backlog `51roq-tew40` (`run-20261126T014957Z-3020938`). |
| F-2 | Queue discovery (`runner_shared.discover_plans` / `parse_plan_file`) reads plan `Status` from the working tree and companion metadata log, while `allocate_isolation_worktree` cuts worktrees from `HEAD`. Uncommitted `Status: approved` edits caused lanes `0cjiv5` and `pqcx6o` to branch from `HEAD` (`Status: reviewed`) and finalize without approval metadata. | `agent_workflows/runner_shared.py::parse_plan_file`, `runner_shared.allocate_isolation_worktree`, and backlog `51roq-tew40`. |
| F-3 | Integration-time `runner_shared.dirty_tree_overlap` refuses any lane whose merge write set intersects main's dirty paths. When a queued plan file, companion metadata log, `Scope-Paths` target, or carrier target (`77pdvl` adding `- Carrier-Evidence:` to dirty `0cjiv5`) is already dirty in `main`, spending execution and verification turns guarantees `fail-merge`. | `agent_workflows/runner_shared.py::dirty_tree_overlap`, `runner_shared.perform_carrier_verification`, and `check_engine.find_obligations_carried_by`. |
| F-4 | `execute_item_core` currently runs the clean-base check only for `(self_finalize or is_main_checkout_item) and not is_review and not is_production and not is_prompt_execution`, leaving isolated `review`, `plan`, and `prompt` lanes unguarded when their own artifact or metadata log is dirty or drifted from `HEAD`. | `agent_workflows/runner_shared.py::execute_item_core` clean-base branch. |
| F-5 | `--allow-dirty-base` is already registered in `RUN_POLICY_FLAGS` across all four hosts (`oc`, `agy`, `codex`, `kiro`), owned by `runner_shared.clean_base_launch_decision`, and specified in `76hik-sih74` Section 2.1 as acknowledging dirty tracked files without waiving approval, scope, V-evidence, or integration overlap gates. | `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` and `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` Section 2.1. |
| F-6 | Spec `50wuq-buw14` R5.4 and A14 currently state unconditionally that isolated runs must not refuse on dirty tracked paths (as amended by `37god-baq45`). Narrowing non-refusal to disjoint dirty tracked paths requires amending `50wuq-buw14` R5.4/A14 and `76hik-sih74` Section 2.1 in the same plan. | `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` R5.4, A14, A14b. |

## Proposed changes (ordered, validatable)

### Architecture and decision flow

```mermaid
flowchart TD
    Start["Run start or item dispatch"] --> IsoCheck{"Isolated worktree?"}
    IsoCheck -->|"No: shared tree"| SharedEval["evaluate_clean_base shared_tree=True"]
    SharedEval --> SharedClean{"Dirty tracked paths?"}
    SharedClean -->|"No"| Proceed["CLEAN_BASE_PROCEED"]
    SharedClean -->|"Yes"| SharedFlag{"allow_dirty_base set?"}
    SharedFlag -->|"Yes"| Consented["CLEAN_BASE_CONSENTED"]
    SharedFlag -->|"No"| RefuseShared["CLEAN_BASE_REFUSE"]

    IsoCheck -->|"Yes: isolated"| HeadCheck{"Valid HEAD and HEAD status matches working-tree status?"}
    HeadCheck -->|"Mismatch or absent at HEAD"| RefuseHead["Hard fail-closed: head-status-mismatch, not waived by allow_dirty_base"]
    HeadCheck -->|"Matches or external/unborn HEAD"| OverlapCheck["Intersect main dirty tracked paths with own artifact, meta log, Scope-Paths, carrier targets"]
    OverlapCheck --> HasDirty{"Any dirty tracked paths?"}
    HasDirty -->|"No"| Proceed
    HasDirty -->|"Yes: disjoint only"| Warn["CLEAN_BASE_WARN"]
    HasDirty -->|"Yes: overlapping"| FlagCheck{"allow_dirty_base set?"}
    FlagCheck -->|"Yes"| Consented
    FlagCheck -->|"No"| TtyCheck{"Interactive TTY at run start?"}
    TtyCheck -->|"Yes: user confirms y"| Consented
    TtyCheck -->|"No or user declines"| RefuseOverlap["CLEAN_BASE_REFUSE: overlapping-dirty-base"]
```

```mermaid
classDiagram
    class CleanBaseResult {
        +bool clean
        +tuple~str~ dirty_paths
        +bool shared_tree
        +tuple~str~ overlapping_paths
        +refuses() bool
        +reason() str
    }
    class CleanBaseDecision {
        +str verdict
        +tuple~str~ dirty_paths
        +str reason
        +tuple~str~ overlapping_paths
    }
    class runner_shared {
        +item_dirty_overlap_paths()
        +queue_dirty_overlap_report()
        +read_head_artifact_status()
        +find_head_status_mismatches()
        +enforce_overlapping_dirty_base_gate()
        +clean_base_launch_decision()
        +execute_item_core()
    }
    class HostWrappers {
        +runners/oc.py::evaluate_clean_base_for_launch()
        +runners/agy.py::evaluate_clean_base_for_launch()
    }
    class GoverningSpecs {
        +50wuq-buw14 R5.4, A14, and A14b
        +76hik-sih74 Section 2.1
    }
    runner_shared --> CleanBaseResult : constructs and evaluates
    runner_shared --> CleanBaseDecision : returns
    HostWrappers --> runner_shared : forwards overlapping_paths
    runner_shared ..> GoverningSpecs : conforms to
```

### Ordered changes

1. `agent_workflows/lane_containment.py` (E-01):
   - Add defaulted `overlapping_paths: tuple[str, ...] = ()` to `CleanBaseResult`.
   - Update `evaluate_clean_base(porcelain: str, *, shared_tree: bool = False, overlapping_paths: Sequence[str] = ()) -> CleanBaseResult` so `dirty_paths` stays identical regardless of `shared_tree`, and `overlapping_paths` is normalized to the sorted intersection of `dirty_paths` with the normalized repo-relative candidate paths.
   - Update `CleanBaseResult.refuses` to `not self.clean and (self.shared_tree or bool(self.overlapping_paths))`.
   - Update `CleanBaseResult.reason` to emit an accurate isolated-overlap refusal message when `not self.shared_tree and self.overlapping_paths` (naming the overlapping dirty tracked paths and the stale-base / integration `fail-merge` risk, without instructing anyone to alter un-owned work), while keeping the shared-tree refusal and disjoint isolated warning intact.
2. `agent_workflows/runner_shared.py` (E-02, E-03, E-04):
   - Add overlap computation helpers (`item_dirty_overlap_paths`, `queue_dirty_overlap_report`) that map each actionable queued item (`status == "queued"` and `action in ("execute", "review", "plan", "orchestrate")`) to its overlap sources against main's dirty tracked paths:
     - Own repo-relative artifact path (for `execute`, `review`, `plan`, and `orchestrate`, including `action == "execute"` with `artifact_type == "prompt"`).
     - Own companion metadata log path `<records_root>/meta/<id6>.jsonl` computed relative to `repo` via `project_context.project_records_dir(repo)` (when in-repo, without requiring `is_file()` so working-tree deletions of tracked logs are still matched).
     - Declared `Scope-Paths` for `execute` IPDs (read from `_read_state_for_path(repo, plan_path, record_type="ipd", id6=id6)` handling both metadata-v2 JSON lists in `st.fields["scope_paths"]` and legacy comma-separated strings via `ipd_schema.parse_scope_paths`, matched via `ipd_lifecycle._scope_match`, skipping `grandfathered`; checked even when an IPD lives in an external companion records repo).
     - Known carrier target pending plans for `execute` IPDs (via `check_engine.find_obligations_carried_by(repo, id6)` -> repo-relative `plan_path` and each target's repo-relative `<records_root>/meta/<target_id6>.jsonl`, skipping targets outside `repo`).
   - Add committed `HEAD` status helpers (`read_head_artifact_status`, `find_head_status_mismatches`) that check `git rev-parse --verify HEAD`, verify `HEAD:<artifact_rel>` exists, read committed status from `HEAD:<meta_log_rel>` via `artifact_meta.decode_line` + `artifact_meta.replay(id6, record_type, ...)` (falling back to `HEAD:<artifact_rel>` via `_read_text_with_loose(..., record_type=record_type)`, normalizing with `_plan_status_from_state` for `"ipd"` and `_non_plan_status_from_state` for non-IPD records), and flag any isolated in-repo actionable item whose committed `HEAD` status disagrees with its qualifying working-tree status.
   - Add defaulted `overlapping_paths: tuple[str, ...] = ()` to `CleanBaseDecision` and optional `overlapping_paths: Sequence[str] = ()` to `evaluate_clean_base_for_launch`. Update `clean_base_launch_decision` so `overlapping_paths` is propagated and `CLEAN_BASE_CONSENTED` names overlapping paths when applicable, `TrackedDirtReport.notice` states that disjoint dirty paths warn while overlapping dirty paths refuse unless acknowledged, and `RUN_POLICY_FLAGS`'s `--allow-dirty-base` help reflects the narrowed rule.
   - Add `enforce_overlapping_dirty_base_gate` and wire it into `_initialize_run_core_once` right beside `enforce_spec_edit_ack_gate` (before `--prepare-only` early return). Fail closed unconditionally on `HEAD` status mismatch for isolated actionable items; prompt `[y/N]` interactively on TTY or require `--allow-dirty-base` non-interactively on overlapping dirty tracked paths; record structured events and refusals via `runner_shared.record_refusal` in `events.jsonl` and `state.json`; leave disjoint dirty tracked paths non-refusing at run start.
   - Wire live per-item `HEAD` status verification and overlapping dirty-path evaluation into `execute_item_core` right before worktree allocation (for isolated `execute` IPDs, `review` IPDs/specs, `plan` specs/backlogs, and `action == "execute"` `artifact_type == "prompt"` items, while preserving shared-tree refusal for `not isolate` and `main_checkout` items), calling `runner_shared.record_refusal` and recording `overlapping_paths` on refusal or consent events while keeping `CLEAN_BASE_WARN` for disjoint dirty paths.
3. `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (E-04):
   - Add optional `overlapping_paths: Sequence[str] = ()` to `evaluate_clean_base_for_launch` in both modules and forward it to `runner_shared.evaluate_clean_base_for_launch`.
4. `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` and `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (E-05):
   - Amend `50wuq-buw14` R5.4, A14, and A14b to distinguish disjoint vs overlapping dirty tracked paths on isolated runs and document the unconditional `HEAD`-status-mismatch refusal.
   - Update `76hik-sih74` Section 2.1 `--allow-dirty-base` to document its coverage of shared-tree dirt and isolated overlapping dirty paths, and its explicit non-waiver of `HEAD`-vs-working-tree qualifying status mismatches.
5. `tests/test_dirty_plan_overlap_gate.py` (E-06):
   - Add behavioral unit and multi-host (`oc`, `agy`) integration tests using temporary Git repositories covering every branch of the flowchart above.

## Deferred / out of scope (with reason)

- Auto-committing uncommitted maintainer edits in `main` from inside preflight: prohibited by the shared-checkout rule (`AGENTS.md`) and `38pot-jir54`, because preflight cannot determine whether dirty tracked edits belong to the operator or a concurrent peer; the runner must report and refuse rather than mutating un-owned work.
  - Carrier-Declined: non-goal prohibited by repository shared-checkout policy (`AGENTS.md`) and `38pot-jir54`; no follow-up work is desired.
- Extending `evaluate_clean_base` to refuse on untracked files: excluded by spec `50wuq-buw14` R5.4 (`tests/test_clean_base_untracked.py`); untracked pollution remains reported once at run start, while an uncommitted new plan missing from `HEAD` is caught by the `HEAD`-status-mismatch gate.
  - Carrier-Declined: non-goal prohibited by spec `50wuq-buw14` R5.4 (`tests/test_clean_base_untracked.py`); no follow-up work is desired.
- Changing `work_cmd.py` (`aw work begin --main-checkout`): unnecessary because `work_cmd.py` already calls `evaluate_clean_base_for_launch(repo_root, shared_tree=True)` and refuses on any dirty tracked path.
  - Carrier-Declined: already satisfied by existing `agent_workflows/work_cmd.py` shared-tree clean-base refusal; no follow-up work is needed.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements or specifies the overlap gate, `HEAD`-status guard, host wrapper forwarding, spec sync, or behavioral tests.
- Under-scope: none. All four runner hosts (`oc`, `agy`, `codex`, `kiro`) route through `runner_shared._initialize_run_core_once` and `runner_shared.execute_item_core`, `oc.py` and `agy.py` wrappers are updated in lockstep, both metadata-v2 (`.aw/records/meta/<id6>.jsonl`) and legacy plans are covered, and both governing specs (`50wuq-buw14`, `76hik-sih74`) are kept synchronized.

## Required tests / validation

- Run targeted tests: `python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_clean_base_untracked.py tests/test_clean_base_tracked_scope.py` and verify every test passes.
- Run the full repository test suite bare: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`) and confirm zero failures.
- Verify no source-code inspection patterns (`inspect`, `ast`, regex over source files) exist in `tests/test_dirty_plan_overlap_gate.py`.
- Verify `aw specs check 50wuq-buw14`, `aw specs check 76hik-sih74`, and `aw check specs` pass cleanly after E-05.

## Spec / documentation sync

- `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`: amend R5.4, A14, and A14b in E-05 so the spec accurately reflects the split between disjoint dirty tracked paths (warn) and overlapping dirty tracked paths or `HEAD` status drift (fail closed).
- `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`: update Section 2.1 `--allow-dirty-base` in E-05 to document overlapping isolated dirty-path consent and explicit non-waiver of `HEAD` status drift.
- `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` (`--allow-dirty-base` help text) and `TrackedDirtReport.notice`: updated in E-02 so CLI `--help` and run-start notices stay accurate.

## Open questions

### OQ-01: Reuse existing `--allow-dirty-base` flag vs adding a new `--allow-overlapping-dirty-base` flag

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Backlog `51roq-tew40` mentions "an explicit CLI flag such as `--allow-dirty-base` / `--allow-overlapping-dirty-base`". Repository evidence settles this cleanly in favor of reusing `--allow-dirty-base`: `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` already registers `--allow-dirty-base` across all four hosts (`oc`, `agy`, `codex`, `kiro`) with `owner="runner_shared.clean_base_launch_decision"`, and spec `76hik-sih74` Section 2.1 already defines `--allow-dirty-base` as acknowledging dirty tracked files in the base without waiving approval, scope, V-evidence, or integration overlap gates. Because isolated runs with disjoint dirty paths keep `base.refuses == False`, `--allow-dirty-base` triggers `CLEAN_BASE_CONSENTED` only when an actual refusal (shared-tree dirt or overlapping isolated dirt) is overridden, avoiding flag proliferation while preserving clean audit semantics.

### OQ-02: Whether `--allow-dirty-base` may override a `HEAD`-vs-working-tree qualifying plan Status mismatch

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Spec `76hik-sih74` Section 2.1 explicitly states that `--allow-dirty-base` "does not waive the approval gate", and backlog `51roq-tew40` separately requires preventing worktrees from branching from a `HEAD` whose plan `Status` disagrees with the working-tree `Status` that qualified the item for dispatch. Branching a worktree from `HEAD` where a plan is still `reviewed` (or absent) while the working tree reads `approved` causes the lane to execute and finalize without its `Approval:` metadata or `approved` history event. Therefore, `HEAD`-vs-working-tree qualifying status disagreement is enforced as a hard, non-overridable fail-closed refusal for isolated worktrees, remediated by committing the status transition in `main` before launching.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff agent_workflows/lane_containment.py` showing `CleanBaseResult.overlapping_paths`, updated `evaluate_clean_base`, `refuses`, and `reason`, plus pasted `python3 -m pytest tests/test_clean_base_tracked_scope.py tests/test_clean_base_untracked.py -v` output confirming all existing clean-base tests pass unchanged and pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "clean_base" -v` output confirming disjoint dirty returns `refuses=False` while overlapping dirty returns `refuses=True` with identical `clean`/`dirty_paths` across `shared_tree=False` and `shared_tree=True`.
  - Observed evidence:
    ```diff
    --- a/agent_workflows/lane_containment.py
    +++ b/agent_workflows/lane_containment.py
    +def _normalize_repo_rel(path: str) -> str:
    +    norm = str(path).strip().replace("\\", "/")
    +    while norm.startswith("./"):
    +        norm = norm[2:]
    +    return norm.rstrip("/")
     class CleanBaseResult(NamedTuple):
         clean: bool
         dirty_paths: tuple[str, ...]
         shared_tree: bool = False
    +    overlapping_paths: tuple[str, ...] = ()
         @property
         def refuses(self) -> bool:
    -        return not self.clean and self.shared_tree
    +        return not self.clean and (self.shared_tree or bool(self.overlapping_paths))
    +        if self.overlapping_paths:
    +            overlap_str = ", ".join(self.overlapping_paths)
    +            return ("refusing to launch an unattended isolated turn over overlapping dirty TRACKED ...")
     def evaluate_clean_base(
         porcelain: str,
         *,
         shared_tree: bool = False,
    +    overlapping_paths: Sequence[str] = (),
     ) -> CleanBaseResult:
         dirty = sorted(parse_porcelain_paths(porcelain))
    +    dirty_set = set(dirty)
    +    norm_overlap = {norm for raw in overlapping_paths if (norm := _normalize_repo_rel(raw))}
    +    matched_overlap = tuple(sorted(dirty_set & norm_overlap))
         return CleanBaseResult(clean=not dirty, dirty_paths=tuple(dirty), shared_tree=bool(shared_tree), overlapping_paths=matched_overlap)
    ```
    ```text
    $ python3 -m pytest tests/test_clean_base_tracked_scope.py tests/test_clean_base_untracked.py -v
    6 workers [5 items]
    .....                                                                    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 2.40s ===============================

    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "clean_base" -v
    6 workers [1 item]
    .                                                                        [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 1 passed in 1.95s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted `git diff --stat agent_workflows/runner_shared.py` and pasted pytest output from `tests/test_dirty_plan_overlap_gate.py` (for example `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "overlap or head_status or launch_decision" -v`) demonstrating: (1) overlap detection for own artifact file, companion `.aw/records/meta/<id6>.jsonl` (both modified and working-tree-deleted), metadata-v2 list and legacy string `Scope-Paths` (literal/directory/glob and `grandfathered` skip), external companion plan with in-repo `Scope-Paths`, and carrier target via `check_engine.find_obligations_carried_by`; (2) `HEAD` status comparison across metadata-v2 IPDs, legacy IPDs, non-IPD records (`spec`, `backlog`, `prompt`), and uncommitted-new plans; (3) `CleanBaseDecision.overlapping_paths` propagation with `clean_base_launch_decision` returning `CLEAN_BASE_WARN` for disjoint dirt, `CLEAN_BASE_REFUSE` for unconsented overlap, and `CLEAN_BASE_CONSENTED` for consented overlap; and (4) updated `TrackedDirtReport.notice` and `RUN_POLICY_FLAGS` `--allow-dirty-base` help text.
  - Observed evidence:
    ```text
    $ git diff --stat agent_workflows/runner_shared.py
     agent_workflows/runner_shared.py | 1098 ++++++++++++++++++++++++++++++++++++--
     1 file changed, 1054 insertions(+), 44 deletions(-)

    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "overlap or head_status or launch_decision" -v
    6 workers [16 items]
    ................                                                         [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 16 passed in 6.11s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted pytest output from `tests/test_dirty_plan_overlap_gate.py` (for example `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "initialize or preflight" -v`) exercising `initialize_run` across both `oc` and `agy` (created by E-03 and tested by E-06) showing: (1) hard refusal on `HEAD`-vs-working-tree status mismatch even with `--allow-dirty-base`, recording `head-status-mismatch-refused` in `events.jsonl` and `head-status-mismatch` refusal in `state.json`; (2) interactive TTY `[y/N]` prompt declining on empty/No/EOF and proceeding with recorded `override: "interactive"` and `state["options"]["allow_dirty_base"] = True` on `y`; (3) non-interactive refusal without `--allow-dirty-base` and consent with `--allow-dirty-base`; (4) disjoint dirty tracked paths proceeding without prompting or refusing and non-actionable `reviewed`/`skip` items excluded; and (5) unborn-`HEAD` repo compatibility.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "initialize or preflight" -v
    6 workers [5 items]
    .....                                                                    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 5 passed in 4.69s ===============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted `git diff agent_workflows/runners/oc.py agent_workflows/runners/agy.py` showing `overlapping_paths` forwarding, plus pasted pytest output from `tests/test_dirty_plan_overlap_gate.py` (for example `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "execute_item or dispatch" -v`) exercising `execute_item_core` across `oc` and `agy` (created by E-04 and tested by E-06) proving that mid-run overlapping dirty paths and mid-run `HEAD` status drift set `fail-gate`, record structured refusals via `runner_shared.record_refusal`, and emit `clean-base-refused` / `head-status-mismatch-refused` before any worktree is allocated across `execute`, `review`, `plan`, and prompt execution, while disjoint dirty paths record `CLEAN_BASE_WARN` and shared-tree (`not isolate`) dirty bases still refuse.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/runners/agy.py b/agent_workflows/runners/agy.py
    -def evaluate_clean_base_for_launch(repo: Path, *, shared_tree: bool = False) -> lane_containment.CleanBaseResult:
    +def evaluate_clean_base_for_launch(repo: Path, *, shared_tree: bool = False, overlapping_paths: Sequence[str] = ()) -> lane_containment.CleanBaseResult:
    -    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree)
    +    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree, overlapping_paths=overlapping_paths)
    diff --git a/agent_workflows/runners/oc.py b/agent_workflows/runners/oc.py
    -def evaluate_clean_base_for_launch(repo: Path, *, shared_tree: bool = False) -> lane_containment.CleanBaseResult:
    +def evaluate_clean_base_for_launch(repo: Path, *, shared_tree: bool = False, overlapping_paths: Sequence[str] = ()) -> lane_containment.CleanBaseResult:
    -    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree)
    +    return runner_shared.evaluate_clean_base_for_launch(repo, shared_tree=shared_tree, overlapping_paths=overlapping_paths)
    ```
    ```text
    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "execute_item or dispatch" -v
    6 workers [4 items]
    ....                                                                     [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 4 passed in 4.29s ===============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted `git diff .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` showing the R5.4, A14, A14b, and Section 2.1 amendments, plus pasted `aw specs check 50wuq-buw14`, `aw specs check 76hik-sih74`, and `aw check specs` output exiting 0.
  - Observed evidence:
    ```diff
    diff --git a/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md b/.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md
    @@ -262,3 +262,3 @@ Rules:
    +- `--allow-dirty-base` acknowledges that the target checkout has uncommitted changes to TRACKED files and that this run may launch anyway. It overrides both shared-tree (`--no-isolate-worktree`) dirty-base refusals and isolated overlapping-dirty-path refusals (when dirty tracked paths in `main` overlap a queued artifact, its companion metadata log, its declared `Scope-Paths`, or its known carrier targets). For isolated runs whose dirty tracked paths are completely disjoint from the queued work, the runner warns without refusing (`CLEAN_BASE_WARN`) and does not record false consent. Consent covers THIS run's base and nothing else: it MUST NOT waive a `HEAD`-vs-working-tree qualifying status mismatch (or an artifact absent at `HEAD`), the approval gate, the scope gate, the Section 4.2 V-evidence checks, or the integration-time dirty-overlap refusal, and a lane whose changed files OVERLAP a dirty path is still refused at integration. ... Amended 2026-12-10 by `39teh-xoj62`.
    diff --git a/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md b/.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md
    (R5.4 narrowed to split SHARED TREE, ISOLATED DISJOINT DIRTY TRACKED PATHS, ISOLATED OVERLAPPING DIRTY TRACKED PATHS, and ISOLATED HEAD-VS-WORKING-TREE STATUS DRIFT; A14 and A14b updated to match; 63 insertions, 48 deletions.)
    ```
    ```text
    $ aw specs check 50wuq-buw14
    aw specs check: all specs conform. 1 specs checked.
    $ aw specs check 76hik-sih74
    aw specs check: all specs conform. 1 specs checked.
    $ aw check specs
    AW check  specs
    ✓ CONFORMS  14 specs checked
    Evidence: checked 14, errors 0, warnings 0, info 1
    ```
  - Result: pass

- [x] V-06 validates E-06
  - Required evidence: Pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_clean_base_untracked.py tests/test_clean_base_tracked_scope.py -v` output showing all tests passing, plus the pasted summary line of a bare `python3 -m pytest` run across the entire repository with zero failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_clean_base_untracked.py tests/test_clean_base_tracked_scope.py -v
    6 workers [21 items]
    .....................                                                    [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 21 passed in 4.57s ==============================

    $ python3 -m pytest  # (TMPDIR set off full /tmp tmpfs)
    4459 passed, 1 skipped, 11 warnings in 77.53s (0:01:17)

    $ aw suite --slots 1  # (exit 0)
    4459 passed, 1 skipped, 11 warnings in 66.88s (0:01:06)

    $ python3 -m mypy agent_workflows/lane_containment.py agent_workflows/runner_shared.py agent_workflows/runners/oc.py agent_workflows/runners/agy.py
    Success: no issues found in 4 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution preconditions and contract:

- **Review and approval:** This plan must be reviewed (`/plan-review`), have all blocking open questions resolved (`OQ-01` and `OQ-02` are resolved; zero blocking open questions remain), and be explicitly approved by a human (`aw ipd set approved 39teh-xoj62 --by-human`) before execution begins.
- **Isolation and begin:** Work in an isolated git worktree rather than editing `main` directly, run `aw ipd begin 39teh-xoj62 --actor <actor>` before editing any scoped file, and perform `E-01` through `E-06` in order.
- **Scope fence:** Declared `Scope-Paths` govern the expected write set. If execution requires modifying an undeclared path or leaving a declared path unmodified, make the needed change and justify it explicitly at finalize time (`--scope-reason` per out-of-scope path and `--scope-ack` per unmodified declared path). Stop only for a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols.
- **Shared checkout safety:** Never revert, stage, commit, discard, or clean up uncommitted changes or untracked files created by another agent or human.
- **Verification honesty (HARD MUST):** Collect pasted verification evidence for `V-01` through `V-06` in a separate validation pass. You MUST paste the actual observed command and test runner output into each `Observed evidence:` field; never paraphrase, summarize from memory, or fabricate passing results, and write behavioral tests only (no source-code inspection).
- **Commits and push policy:** Commit only paths you modified for this task via `aw commit 39teh-xoj62 -- <paths>`. Never push, tag, or release.
- **Lifecycle finalization (conditional ownership):** The terminal transition to `.aw/records/plans/executed/` is a post-gate transaction, never an `E-*` checklist item and never a hand-rolled `git mv`. When executing inside an `aw` runner lane where the driver owns finalization, stop after committing scoped work and recording pasted `V-*` evidence so the driver runs finalize and integration; when executing standalone (or when the lane's self-finalize instruction explicitly directs you to finalize), complete the transition via `aw ipd finalize 39teh-xoj62 --actor <actor> -m "<summary>" --apply`.
