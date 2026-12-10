---
id: 39teh-xoj62
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/39teh-xoj62.jsonl; use `aw show 39teh-xoj62`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Gate overlapping dirty tracked paths and HEAD status drift in isolated runner preflight

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent isolated runner worktrees from launching against uncommitted tracked changes in `main` that overlap queued artifacts, their declared `Scope-Paths`, or their known carrier targets, and prevent any isolated worktree from branching off a committed `HEAD` whose artifact status disagrees with the working-tree status that qualified the item for dispatch. Keep the non-refusing warning (`CLEAN_BASE_WARN`) only when dirty tracked paths in `main` are completely disjoint from the queued work, and align specifications `50wuq-buw14` and `76hik-sih74` with this narrowed rule.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Core classification and overlap/HEAD-status rules

- [ ] E-01 Extend `CleanBaseResult` and `evaluate_clean_base` in `agent_workflows/lane_containment.py` with additive `overlapping_paths: tuple[str, ...] = ()` support.
  - Depends on: none
  - Expected outcome: `CleanBaseResult` gains a defaulted `overlapping_paths: tuple[str, ...] = ()` field; `evaluate_clean_base(porcelain, *, shared_tree=False, overlapping_paths=())` intersects normalized `overlapping_paths` with `dirty_paths` (sorted, deduplicated) while keeping `clean` and `dirty_paths` identical for `shared_tree=False` and `shared_tree=True`; `CleanBaseResult.refuses` returns `not self.clean and (self.shared_tree or bool(self.overlapping_paths))`; `CleanBaseResult.reason` adds an isolated-overlap refusal branch that names the overlapping dirty tracked paths and explains the integration `fail-merge` and stale-worktree risk without advising anyone to modify un-owned work, while preserving the existing shared-tree refusal branch and disjoint isolated warning branch.
  - Execution state: pending

- [ ] E-02 Add overlap target computation, `HEAD` status comparison, and updated clean-base decision helpers in `agent_workflows/runner_shared.py`.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/runner_shared.py` defines shared pure/repo helpers (proposed names `item_dirty_overlap_paths`, `queue_dirty_overlap_report`, `read_head_artifact_status`, and `find_head_status_mismatches`) that: (a) intersect main's dirty tracked paths (`git status --porcelain --untracked-files=no` parsed via `lane_containment.parse_porcelain_paths`) against each actionable queued item's own repo-relative artifact path, own companion metadata log path (via `ipd_lifecycle._companion_meta_log_rel`), declared `Scope-Paths` for `execute` IPDs (parsed via `ipd_schema.parse_scope_paths`, matched via `ipd_lifecycle._scope_match`, ignoring `grandfathered`), and known carrier target plans for `execute` IPDs (via `check_engine.find_obligations_carried_by` plus each target's companion metadata log), skipping external companion paths outside `repo`; (b) read committed `HEAD` status for in-repo isolated items (replaying `HEAD:<meta_log_rel>` via `artifact_meta.decode_line` and `artifact_meta.replay` when present, falling back to `HEAD:<artifact_rel>` via `_read_text_with_loose`, and verifying `HEAD:<artifact_rel>` exists) and report any mismatch against the qualifying working-tree status (skipping unborn `HEAD` repos only when `git rev-parse --verify HEAD` fails); (c) forward `overlapping_paths` in `evaluate_clean_base_for_launch` and report overlapping paths in `clean_base_launch_decision` (`CLEAN_BASE_WARN` only when `not base.refuses`, `CLEAN_BASE_REFUSE` when overlapping without consent, `CLEAN_BASE_CONSENTED` when `allow_dirty_base=True`); and (d) update `TrackedDirtReport.notice` and the `--allow-dirty-base` help entry in `RUN_POLICY_FLAGS` so neither claims isolated runs never refuse.
  - Execution state: pending

### Task group 2: Run-start preflight gate and per-item dispatch enforcement

- [ ] E-03 Add `enforce_overlapping_dirty_base_gate` in `agent_workflows/runner_shared.py` and call it in `_initialize_run_core_once`.
  - Depends on: E-02
  - Expected outcome: `enforce_overlapping_dirty_base_gate` runs inside `_initialize_run_core_once` alongside `enforce_red_ci_gate`, `enforce_main_typecheck_gate`, and `enforce_spec_edit_ack_gate` (after `state.json` creation and before the `--prepare-only` early return, any worktree allocation, or any agent turn). For actionable queued items (excluding pre-executed skips via `run_selection_policy.is_pre_executed_skip_item` and non-runnable `not-run` items): (a) if any isolated item's committed `HEAD` status disagrees with its qualifying working-tree status (or the artifact is absent at `HEAD` in a repo with a valid `HEAD`), the gate fails closed unconditionally (never waived by `--allow-dirty-base`), records a structured refusal (`head-status-mismatch`) on the affected queue items via `record_refusal`, persists `state.json`, appends a `head-status-mismatch-refused` event to `events.jsonl`, and raises `DriverError` naming each item, its `HEAD` status, its working-tree status, and the commit remedy; (b) if dirty tracked paths overlap queued items and `allow_dirty_base` is set, the gate records `overlapping-dirty-base-gate` (`override: "flag"`) and proceeds; (c) if dirty tracked paths overlap queued items and `interactive` is true (`is_interactive_run(args)`, an interactive terminal / TTY without `--unattended` or `--full-auto`), the gate prints each overlapping path with its affected item and overlap source (`own-plan`, `meta-log`, `scope-path`, or `carrier-target`) and prompts `[y/N]` via `prompt_for_gate_phrase` (default No), recording `state["options"]["allow_dirty_base"] = True` and `override: "interactive"` on `y`/`yes` or recording refusal (`overlapping-dirty-base`) and raising `DriverError` on decline/EOF; (d) if non-interactive without `--allow-dirty-base`, the gate records refusal (`overlapping-dirty-base`), appends the refusal event, and raises `DriverError` naming the overlapping paths, affected items, and `--allow-dirty-base` or commit remedies; and (e) disjoint dirty tracked paths neither prompt nor refuse.
  - Execution state: pending

- [ ] E-04 Enforce per-item overlap and `HEAD`-status checks in `agent_workflows/runner_shared.py::execute_item_core` and forward `overlapping_paths` in `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`.
  - Depends on: E-03
  - Expected outcome: Before any isolated worktree is allocated in `execute_item_core` (covering isolated `execute`, `review`, `plan`, and `prompt` items as well as `main_checkout` items): (a) isolated items re-check `HEAD` status versus current working-tree qualifying status against live `HEAD` and fail closed (`item["status"] = "fail-gate"`, `attempt["disposition"] = "fail-gate"`, `head-status-mismatch-refused` event, no worktree allocated, never waived by `--allow-dirty-base`) if they disagree; (b) `execute_item_core` computes the item's overlapping dirty tracked paths against live `main` porcelain and passes `overlapping_paths` into `evaluate_clean_base_for_launch` and `clean_base_launch_decision`, keeping `CLEAN_BASE_WARN` for disjoint dirty paths, failing closed (`fail-gate`, `clean-base-refused` event with `overlapping_paths`) on unconsented overlap, and recording `overlapping_paths` on `clean-base-consented` when `allow_dirty_base=True`; and (c) `agent_workflows/runners/oc.py::evaluate_clean_base_for_launch` and `agent_workflows/runners/agy.py::evaluate_clean_base_for_launch` accept optional `overlapping_paths: Sequence[str] = ()` and forward it to `runner_shared.evaluate_clean_base_for_launch`, keeping all four hosts (`oc`, `agy`, `codex`, `kiro`) consistent.
  - Execution state: pending

### Task group 3: Spec alignment and behavioral verification

- [ ] E-05 Amend specifications `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` and `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`.
  - Depends on: E-04
  - Expected outcome: In `50wuq-buw14`, `R5.4` and `A14` are amended to narrow the isolated non-refusal to disjoint dirty tracked paths, specify fail-closed refusal (interactive `[y/N]` prompt on an interactive terminal, `--allow-dirty-base` non-interactively) when dirty tracked paths overlap queued artifacts, their companion metadata logs, their declared `Scope-Paths`, or their known carrier targets, and require an unconditional fail-closed refusal when an isolated item's committed `HEAD` status disagrees with its qualifying working-tree status. In `76hik-sih74`, Section 2.1's `--allow-dirty-base` bullet states that the flag overrides both shared-tree dirty bases and isolated overlapping-dirty-path refusals, records covered paths, and never waives a `HEAD`-vs-working-tree qualifying status mismatch.
  - Execution state: pending

- [ ] E-06 Add comprehensive behavioral tests in `tests/test_dirty_plan_overlap_gate.py` and verify existing clean-base tests and the full pytest suite pass.
  - Depends on: E-05
  - Expected outcome: `tests/test_dirty_plan_overlap_gate.py` exercises observable behavior with real temporary Git repositories (`tests.support.init_repo`, stripped git environment via `tests.support.clean_git_env`) and zero source-code inspection: (a) pure `evaluate_clean_base` and `clean_base_launch_decision` across clean, disjoint dirty, overlapping dirty (with and without `allow_dirty_base`), and shared-tree shapes; (b) overlap detection for own plan file, companion metadata log `.aw/records/meta/<id6>.jsonl`, `Scope-Paths` literal, directory, and glob patterns, `grandfathered` exclusion, and carrier targets (reproducing the `0cjiv5`/`pqcx6o`/`77pdvl` incident shape); (c) `HEAD`-vs-working-tree status mismatch detection for metadata-v2 plans, legacy plans, and uncommitted new plans, proving `--allow-dirty-base` cannot waive it; (d) run-start `initialize_run` across `oc` and `agy` covering interactive `[y/N]` accept and decline/EOF, non-interactive refusal, `--allow-dirty-base` consent, disjoint dirty warning pass-through, and unborn-`HEAD` repo compatibility; and (e) per-item `execute_item_core` dispatch enforcement on `oc` and `agy` proving mid-run dirty overlap and mid-run `HEAD` status drift refuse before worktree creation. `tests/test_clean_base_untracked.py`, `tests/test_clean_base_tracked_scope.py`, and bare `python3 -m pytest` all pass with zero failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/lane_containment.py::evaluate_clean_base` is the single pure classifier for `git status --porcelain --untracked-files=no`, and `lane_containment.parse_porcelain_paths` is the single porcelain decoder prescribed by spec `50wuq-buw14` R6.1. Existing tests in `tests/test_clean_base_tracked_scope.py` and `tests/test_clean_base_untracked.py` assert that `clean` and `dirty_paths` stay identical between `shared_tree=False` and `shared_tree=True` and that untracked files stay excluded from `evaluate_clean_base_for_launch`.
- `agent_workflows/runner_shared.py::clean_base_launch_decision` reads `CleanBaseResult.refuses` without re-deciding isolation policy in host bodies, and `CLEAN_BASE_CONSENTED` is strictly reserved for overriding a refusal (`base.refuses is True`).
- All four runner hosts (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) delegate startup to `runner_shared.initialize_run_core` (`_initialize_run_core_once`), item execution to `runner_shared.execute_item_core`, and CLI policy flags to `runner_shared.RUN_POLICY_FLAGS` (`register_run_policy_flags`). Only `oc.py` and `agy.py` expose thin `evaluate_clean_base_for_launch` wrappers.
- Deterministic run-start gates that spend zero model calls (`enforce_red_ci_gate`, `enforce_main_typecheck_gate`, `enforce_spec_edit_ack_gate`) sit in `_initialize_run_core_once` after `state.json` creation and before the `--prepare-only` early return, so a prepared queue cannot bypass them on `resume`. Interactive TTY gates use `is_interactive_run(args)` and `prompt_for_gate_phrase` with a default-No `[y/N]` prompt.
- Post-migration metadata-v2 plans store authoritative status and history in `.aw/records/meta/<id6>.jsonl` (replayed from Git blobs using `artifact_meta.decode_line` and `artifact_meta.replay`, as in `agent_workflows/plan_readiness.py`) and mirror `id`/`status` in `.ipd.md` YAML front matter. `aw set approved <id6>` dirties both files when uncommitted.
- `agent_workflows/ipd_lifecycle.py::_scope_match` implements canonical `Scope-Paths` matching (literal, directory prefix, and segment-aware globs), `ipd_lifecycle._companion_meta_log_rel` resolves a plan's companion metadata log path, and `agent_workflows/check_engine.py::find_obligations_carried_by` returns pending plans carrying `- Carrier: <id6>` without `- Carrier-Evidence:` or `- Carrier-Declined:`.
- `agent_workflows/run_preflight.py` already handles `preflight.orchestrator-dirty-file` for `action == "orchestrate"`. `runner_shared.set_plan_approved` already commits `--full-auto` auto-approvals on real Git repositories under the integration lock.
- Several existing unit tests (`tests/test_typed_queue_entries.py`, `tests/test_orchestrator_shape_gate.py`, `tests/test_runner_startup_omit_pre_executed.py`) initialize temporary repos with `git init -q` and zero commits (unborn `HEAD`). `HEAD` status comparison at run start must skip unborn `HEAD` repos where `git rev-parse --verify HEAD` fails, while `execute_item_core` enforces `HEAD` agreement whenever an isolated worktree is about to branch from `HEAD`.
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
    HeadCheck -->|"Matches or external/unborn at start"| OverlapCheck["Intersect main dirty tracked paths with own artifact, meta log, Scope-Paths, carrier targets"]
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
        +50wuq-buw14 R5.4 and A14
        +76hik-sih74 Section 2.1
    }
    runner_shared --> CleanBaseResult : constructs and evaluates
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
   - Add overlap computation helpers (`item_dirty_overlap_paths`, `queue_dirty_overlap_report`) that map each actionable queued item to its overlap sources against main's dirty tracked paths:
     - Own repo-relative artifact path (for `execute`, `review`, `plan`, `prompt`, `orchestrate`).
     - Own companion metadata log path `.aw/records/meta/<id6>.jsonl` via `ipd_lifecycle._companion_meta_log_rel` (when in-repo).
     - Declared `Scope-Paths` for `execute` IPDs (parsed via `ipd_schema.parse_scope_paths`, matched via `ipd_lifecycle._scope_match`, skipping `grandfathered`).
     - Known carrier target pending plans for `execute` IPDs (via `check_engine.find_obligations_carried_by(repo, id6)` -> repo-relative `plan_path` and each target's companion metadata log).
   - Add committed `HEAD` status helpers (`read_head_artifact_status`, `find_head_status_mismatches`) that check `git rev-parse --verify HEAD`, verify `HEAD:<artifact_rel>` exists, read committed status from `HEAD:<meta_log_rel>` via `artifact_meta.decode_line` + `artifact_meta.replay` (falling back to `HEAD:<artifact_rel>` via `_read_text_with_loose`), and flag any isolated in-repo actionable item whose committed `HEAD` status disagrees with its qualifying working-tree status.
   - Extend `evaluate_clean_base_for_launch` with optional `overlapping_paths: Sequence[str] = ()`. Update `clean_base_launch_decision` so `CLEAN_BASE_CONSENTED` names overlapping paths when applicable, `TrackedDirtReport.notice` states that disjoint dirty paths warn while overlapping dirty paths refuse unless acknowledged, and `RUN_POLICY_FLAGS`'s `--allow-dirty-base` help reflects the narrowed rule.
   - Add `enforce_overlapping_dirty_base_gate` and wire it into `_initialize_run_core_once` right beside `enforce_spec_edit_ack_gate` (before `--prepare-only` early return). Fail closed unconditionally on `HEAD` status mismatch; prompt `[y/N]` interactively on TTY or require `--allow-dirty-base` non-interactively on overlapping dirty tracked paths; record structured events and refusals in `events.jsonl` and `state.json`.
   - Wire live per-item `HEAD` status verification and overlapping dirty-path evaluation into `execute_item_core` right before worktree allocation (for isolated `execute`, `review`, `plan`, and `prompt` items, plus existing `main_checkout` / shared-tree items), recording `overlapping_paths` on refusal or consent events and keeping `CLEAN_BASE_WARN` for disjoint dirty paths.
3. `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (E-04):
   - Add optional `overlapping_paths: Sequence[str] = ()` to `evaluate_clean_base_for_launch` in both modules and forward it to `runner_shared.evaluate_clean_base_for_launch`.
4. `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md` and `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (E-05):
   - Amend `50wuq-buw14` R5.4 and A14 to distinguish disjoint vs overlapping dirty tracked paths on isolated runs and document the unconditional `HEAD`-status-mismatch refusal.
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
- Verify `aw check specs 50wuq-buw14 76hik-sih74` passes cleanly after E-05.

## Spec / documentation sync

- `.aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`: amend R5.4 and A14 in E-05 so the spec accurately reflects the split between disjoint dirty tracked paths (warn) and overlapping dirty tracked paths or `HEAD` status drift (fail closed).
- `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`: update Section 2.1 `--allow-dirty-base` in E-05 to document overlapping isolated dirty-path consent and explicit non-waiver of `HEAD` status drift.
- `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` (`--allow-dirty-base` help text) and `TrackedDirtReport.notice`: updated in E-02 so CLI `--help` and run-start notices stay accurate.

## Open questions

### OQ-01: Reuse existing `--allow-dirty-base` flag vs adding a new `--allow-overlapping-dirty-base` flag

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Backlog `51roq-tew40` mentions "an explicit CLI flag such as `--allow-dirty-base` / `--allow-overlapping-dirty-base`". Repository evidence settles this cleanly in favor of reusing `--allow-dirty-base`: `agent_workflows/runner_shared.py::RUN_POLICY_FLAGS` already registers `--allow-dirty-base` across all four hosts (`oc`, `agy`, `codex`, `kiro`) with `owner="runner_shared.clean_base_launch_decision"`, and spec `76hik-sih74` Section 2.1 already defines `--allow-dirty-base` as acknowledging dirty tracked files in the base without waiving approval, scope, V-evidence, or integration overlap gates. Because isolated runs with disjoint dirty paths keep `base.refuses == False`, `--allow-dirty-base` triggers `CLEAN_BASE_CONSENTED` only when an actual refusal (shared-tree dirt or overlapping isolated dirt) is overridden, avoiding flag proliferation while preserving clean audit semantics.

### OQ-02: Whether `--allow-dirty-base` may override a `HEAD`-vs-working-tree qualifying plan Status mismatch

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Spec `76hik-sih74` Section 2.1 explicitly states that `--allow-dirty-base` "does not waive the approval gate", and backlog `51roq-tew40` separately requires preventing worktrees from branching from a `HEAD` whose plan `Status` disagrees with the working-tree `Status` that qualified the item for dispatch. Branching a worktree from `HEAD` where a plan is still `reviewed` (or absent) while the working tree reads `approved` causes the lane to execute and finalize without its `Approval:` metadata or `approved` history event. Therefore, `HEAD`-vs-working-tree qualifying status disagreement is enforced as a hard, non-overridable fail-closed refusal for isolated worktrees, remediated by committing the status transition in `main` before launching.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `git diff agent_workflows/lane_containment.py` showing `CleanBaseResult.overlapping_paths`, updated `evaluate_clean_base`, `refuses`, and `reason`, plus pasted `python3 -m pytest tests/test_clean_base_tracked_scope.py tests/test_clean_base_untracked.py -v` output confirming all existing clean-base tests pass unchanged and pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "clean_base" -v` output confirming disjoint dirty returns `refuses=False` while overlapping dirty returns `refuses=True` with identical `clean`/`dirty_paths` across `shared_tree=False` and `shared_tree=True`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `git diff --stat agent_workflows/runner_shared.py` and pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "overlap or head_status or launch_decision" -v` output demonstrating: (1) overlap detection for own plan file, companion `.aw/records/meta/<id6>.jsonl`, `Scope-Paths` literal/directory/glob, `grandfathered` skip, and carrier target via `check_engine.find_obligations_carried_by`; (2) `HEAD` status comparison for metadata-v2, legacy, and uncommitted-new plans; (3) `clean_base_launch_decision` returning `CLEAN_BASE_WARN` for disjoint dirt, `CLEAN_BASE_REFUSE` for unconsented overlap, and `CLEAN_BASE_CONSENTED` for consented overlap; and (4) updated `TrackedDirtReport.notice` and `RUN_POLICY_FLAGS` `--allow-dirty-base` help text.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "initialize or preflight" -v` output exercising `initialize_run` across both `oc` and `agy` (created by E-03 and tested by E-06) showing: (1) hard refusal on `HEAD`-vs-working-tree status mismatch even with `--allow-dirty-base`, recording `head-status-mismatch-refused` in `events.jsonl` and `head-status-mismatch` refusal in `state.json`; (2) interactive TTY `[y/N]` prompt declining on empty/No/EOF and proceeding with recorded `override: "interactive"` on `y`; (3) non-interactive refusal without `--allow-dirty-base` and consent with `--allow-dirty-base`; (4) disjoint dirty tracked paths proceeding without prompting or refusing; and (5) unborn-`HEAD` repo compatibility.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `git diff agent_workflows/runners/oc.py agent_workflows/runners/agy.py` showing `overlapping_paths` forwarding, plus pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py -k "execute_item or dispatch" -v` output exercising `execute_item_core` across `oc` and `agy` (created by E-04 and tested by E-06) proving that mid-run overlapping dirty paths and mid-run `HEAD` status drift set `fail-gate` and emit `clean-base-refused` / `head-status-mismatch-refused` before any worktree is allocated, while disjoint dirty paths record `CLEAN_BASE_WARN` and proceed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `git diff .aw/records/specs/implemented/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md .aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` showing the R5.4, A14, and Section 2.1 amendments, plus pasted `aw check specs 50wuq-buw14 76hik-sih74` output exiting 0.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `python3 -m pytest tests/test_dirty_plan_overlap_gate.py tests/test_clean_base_untracked.py tests/test_clean_base_tracked_scope.py -v` output showing all tests passing, plus the pasted summary line of a bare `python3 -m pytest` run across the entire repository with zero failures.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed (`/plan-review`) and explicitly approved by a human before execution begins. During execution, run `aw ipd begin 39teh-xoj62 --actor <actor>` before editing any scoped file, perform `E-01` through `E-06` in order, collect pasted verification evidence for `V-01` through `V-06` in a separate validation pass, commit only declared `Scope-Paths` via `aw commit 39teh-xoj62 -- <paths>`, and complete the terminal transition via `aw ipd finalize 39teh-xoj62 --actor <actor> -m "<summary>" --apply` (moving the plan to `.aw/records/plans/executed/` as a post-gate transaction, never as an `E-*` checklist item).
