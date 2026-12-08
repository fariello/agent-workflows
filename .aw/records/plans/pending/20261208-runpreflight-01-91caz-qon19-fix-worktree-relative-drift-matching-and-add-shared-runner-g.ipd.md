---
id: 91caz-qon19
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/91caz-qon19.jsonl; use `aw show 91caz-qon19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix worktree-relative drift matching and add shared runner guaranteed-fail-gate preflight module

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix the worktree-path substring matching bug in `agent_workflows/production_checks.py::backlog_cross_tree` that falsely blames clean backlog items for unrelated sibling drift inside isolated lane worktrees, and create a shared deterministic preflight module (`agent_workflows/run_preflight.py`) that evaluates every repo-wide (Category A) and item-level (Category B) pre-existing condition guaranteed to cause a post-transition, finalize, or integration `fail-gate` before any runner creates a lane worktree or spends an agent turn. This plan implements the core detection and remediation foundation for backlog item `87hum-dez85`; child plan `67gaq-zij25` wires it into `agent_workflows/runner_shared.py` across `aw agy run`, `aw oc run`, and `aw kiro run`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Worktree-relative drift matching in `production_checks`

- [ ] E-01 Fix worktree-relative path matching and sentinel attribution in `agent_workflows/production_checks.py::backlog_cross_tree`.
  1. Add a shared pure helper `drift_location_rel_to_repo(location: str, repo: Path) -> str` in `agent_workflows/production_checks.py` (re-exported for `agent_workflows/runner_shared.py` in `67gaq-zij25`) that converts `location` to POSIX slashes, resolves it when it is an absolute path inside `repo.resolve()` (or inside `project_context.project_records_dir(repo).resolve()` or `lane_containment.companion_staged_records_root(repo)` when present), and strips the root prefix so the returned path never contains an isolated worktree directory prefix such as `.aw/worktrees/<item_id6>/`.
  2. Update `agent_workflows/production_checks.py::backlog_cross_tree` to compute `rel_loc = drift_location_rel_to_repo(drift.location, repo)` and evaluate target matching against `rel_loc` (checking `item_id6 in rel_loc`, `any(pid in rel_loc for pid in produced_ids)`, exact membership in `target_paths`, and resolved-path membership in `target_paths`) rather than raw `item_id6 in str(drift.location)`.
  3. Preserve detection of repo-wide release-sentinel errors (`check.release-sentinel-absent` and `check.release-sentinel-ambiguous`, whose `drift.location` is `.aw/records/releases` and contains no item id6): when either sentinel rule fires AND either the target backlog item or any produced plan declares `- Blocks-Release: next`, treat `matches` as `True` so broken `'next'` resolution is reported instead of silently filtered out.
  4. Keep `check.orphaned-live-blocker` advisory-only (stderr warning, never added to `findings`), and keep all existing message templates and `[BACKLOG-CROSS-TREE]` finding tuples unchanged.
  - Depends on: none
  - Expected outcome: Inside an isolated lane worktree `.aw/worktrees/<feature_id6>/`, a pre-existing `check.live-bug-ungated` drift on a sibling open bug no longer false-matches `<feature_id6>`, while drift on `<feature_id6>`, on any produced plan, or on a broken `'next'` sentinel used by `<feature_id6>` or its produced plans still matches accurately.
  - Execution state: pending

### Task group 2: Shared deterministic guaranteed-fail-gate preflight module

- [ ] E-02 Create `agent_workflows/run_preflight.py` with typed finding records, Category A/B/C boundaries, and repo-wide plus item-level evaluators.
  1. Define immutable data structures using standard library types only (matching `agent_workflows/orchestrator_readiness.py` and `agent_workflows/run_selection_policy.py` with function-local first-party imports so no import cycles or host-driver imports are introduced):
     - Constants: `SCOPE_REPO = "repo"` (Category A), `SCOPE_ITEM = "item"` (Category B), `RUN_PREFLIGHT_GATE_TAG = "[RUN-PREFLIGHT-GATE]"`, `RUN_PREFLIGHT_REPO_REFUSAL_CODE = "preflight-repo-gate-failed"`, and `RUN_PREFLIGHT_ITEM_REFUSAL_CODE = "preflight-item-gate-failed"`.
     - `PreflightFinding(NamedTuple)`: `scope` (`"repo"` or `"item"`), `rule` (stable rule id such as `check.live-bug-ungated` or `preflight.foreign-merge`), `item_id` (queued artifact `id6` or `""` for repo-wide), `location` (repo-relative path or `""`), `detail` (plain statement of the problem and why dispatching would guarantee `fail-gate`), and `remedy` (exact actionable CLI command or instruction).
     - `PreflightReport(NamedTuple)`: `findings: tuple[PreflightFinding, ...]`, with properties `ok` (`not self.findings`), `repo_findings`, and `item_findings`.
  2. Implement `evaluate_repo_preflight(repo: Path, queue: Sequence[Mapping[str, Any]], *, host: str = "oc") -> tuple[PreflightFinding, ...]` covering all Category A (repo-wide) guaranteed fail-gates:
     - **Foreign merge in progress (`preflight.foreign-merge`)**: when any queued item has `action in ("execute", "review", "plan")` and `runner_shared.merge_in_progress(repo)` is `True`, emit a repo-wide finding naming the foreign `MERGE_HEAD` commits via `runner_shared.format_foreign_merge_refusal_reason(repo)` and directing the operator to finish or abort the merge on `main` before running.
     - **Release-gate and cross-tree errors (`check_engine.check_release_gates` + `check_engine.check_from_spec_dangling`)**: when the queue contains at least one queued `backlog` item with `action == "plan"`, run `check_engine.check_release_gates(repo)` and `check_engine.check_from_spec_dangling(repo)` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`. Exclude `info`-severity drifts and advisory `check.orphaned-live-blocker`. Emit one `PreflightFinding` per blocking drift, preserving `drift.rule`, relativized `drift.location` (via `production_checks.drift_location_rel_to_repo`), `drift.detail`, and `drift.recovery` (or a rule-specific actionable `aw backlog set` / `aw releases new` / `aw check release-gates` remedy when `drift.recovery` is empty). Attribute findings whose location matches a queued backlog item to `scope=SCOPE_ITEM` with that `item_id`, and attribute repo-wide or sibling-item findings (such as `check.live-bug-ungated` on other open bugs or `check.release-sentinel-absent` / `check.release-sentinel-ambiguous`) to `scope=SCOPE_REPO` so the caller refuses the entire queue and prevents cascading futile dispatches.
     - **Spec release-sentinel errors**: when the queue contains at least one queued `spec` item with `action == "plan"` carrying `- Blocks-Release: next` (and no backlog `plan` item already triggered the full `check_release_gates` scan), check `releases.check_blocks_release(repo)` for `check.release-sentinel-absent` / `check.release-sentinel-ambiguous` and emit `scope=SCOPE_REPO`.
  3. Implement `evaluate_item_preflight(repo: Path, entry: Mapping[str, Any], *, host: str = "oc", release_drifts: Sequence[Any] | None = None, check_live_status: bool = False) -> tuple[PreflightFinding, ...]` covering all Category B (item-level) guaranteed fail-gates:
     - **Duplicate `id6` identity collision (`preflight.duplicate-id`)**: for any queued `backlog`, `spec`, or `ipd` item with `action in ("plan", "review", "execute", "orchestrate")`, resolve `id6` through `selectors.resolve(repo, record_type, id6)` and emit a finding if multiple distinct canonical record paths match that `id6` (which guarantees an exit-2 `UNIQUE_KINDS` collision in `aw backlog set`, `aw specs set`, or `aw ipd finalize`).
     - **Backlog `plan` target preconditions**:
       - When `check_live_status=True` (used on resume and between-item dispatch), read current on-disk status via `artifact_meta`; if the backlog item is no longer `open`, emit `preflight.backlog-status-drifted` (preventing a guaranteed `BACKLOG-GRADUATE-LEGITIMACY` refusal after a wasted turn).
       - If `release_drifts` was not precomputed by `evaluate_repo_preflight`, evaluate target-item `check.live-bug-ungated` and `check.blocks-release-dangling` via `check_engine.check_release_gates(repo)` so single-item dispatch evaluation catches them too.
     - **Spec `plan` target preconditions**:
       - Check `releases.check_blocks_release(repo)` for `check.blocks-release-dangling` matching the queued spec's path/id6 (a dangling concrete `Blocks-Release` cannot be satisfied under `SPEC-PLAN-GATE-CARRY`).
       - When `check_live_status=True`, read current on-disk status; if the spec is outside `("approved", "implementing")`, emit `preflight.spec-status-drifted`.
     - **IPD `execute` / `orchestrate` target preconditions**:
       - **Durable carrier obligation (`check.ipd-uncarried-obligation`)**: for `action == "execute"` ONLY (never `review`, where the reviewer creates carriers), when the plan is not in a terminal directory, invoke `check_engine.evaluate_durable_carrier(repo, plan_path=abs_path, plan_text=text, open_questions=doc.open_questions)` and emit a `PreflightFinding` for every non-`info` (`error`/`warning`) drift, carrying the evaluator's exact `- Carrier:` / `- Carrier-Evidence:` recovery text. Grandfathered pre-cutover `info` drifts MUST NOT emit findings.
       - **Wedged finalize journal (`preflight.finalize-journal-wedged`)**: for `action in ("execute", "orchestrate")`, inspect `ipd_lifecycle.read_finalize_journal(repo, id6)`; if a journal exists with `phase == "unknown-outcome"`, emit a finding referencing `ipd_lifecycle.FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME` and the manual recovery steps.
       - **Orchestrator dirty unowned edit (`preflight.orchestrator-dirty-file`)**: for `action == "orchestrate"`, check `git status --porcelain -- <plan_rel> <meta_log_rel>` on `repo`; if uncommitted edits exist on the orchestrator file or its companion metadata log (which guarantees `ROLLUP_REFUSED_UNOWNED_EDIT` in `ipd_lifecycle.retire_orchestrator`), emit a finding instructing the operator to commit or revert those edits before running.
  - Depends on: E-01
  - Expected outcome: `agent_workflows/run_preflight.py` deterministically detects every Category A and Category B guaranteed fail-gate without falsely flagging any Category C agent-satisfied check or any non-gating `aw check all` advisory.
  - Execution state: pending

- [ ] E-03 Add queue-level aggregation, single-item dispatch entry point, companion-records support, and actionable message formatting to `agent_workflows/run_preflight.py`.
  1. Implement `evaluate_queue_preflight(repo: Path, queue: Sequence[Mapping[str, Any]], *, host: str = "oc") -> PreflightReport` that runs inside one `selectors.scan_once()`, `artifact_meta.scan_once()`, and `artifact_meta.ephemeral_if_uninitialized()` scope, calls `evaluate_repo_preflight` once (caching `check_release_gates` / `check_from_spec_dangling` results so the tree is walked at most once per run), then calls `evaluate_item_preflight` for each actionable queued entry (`action in ("plan", "review", "execute", "orchestrate")` and `status == "queued"`), deduplicating findings by `(scope, rule, item_id, location, detail)` in deterministic order.
  2. Implement `evaluate_dispatch_preflight(repo: Path, entry: Mapping[str, Any], *, queue: Sequence[Mapping[str, Any]] = (), host: str = "oc") -> PreflightReport` for pre-dispatch checks inside `run_queue_core` (with `check_live_status=True`), returning repo-wide findings first (for circuit-breaking the whole queue) followed by item-level findings for `entry`.
  3. Handle companion-records repositories cleanly: resolve artifact paths through `runner_shared.queue_artifact_path` and `project_context.project_records_dir(repo)`, and run orchestrator dirty-file git checks against `project_context.record_git_root(plan_path) or repo` so companion-backed records are checked in the records repo rather than the target code repo.
  4. Implement `format_preflight_findings(report: PreflightReport, *, host: str = "oc", color: bool | None = None) -> list[str]` producing operator-clear blocks prefixed with `[RUN-PREFLIGHT-GATE]`, grouping repo-wide findings separately from item-level findings, naming the exact rule id, offending artifact(s), why dispatching would guarantee `fail-gate`, and concrete fix commands (consistent with `runner_shared.enforce_freeze_time_refusal` styling).
  - Depends on: E-02
  - Expected outcome: Callers can invoke `evaluate_queue_preflight`, `evaluate_dispatch_preflight`, and `format_preflight_findings` in both standard and companion-records repositories with one shared scan pass and deterministic, actionable error messages.
  - Execution state: pending

### Task group 3: Behavioral tests and repository verification

- [ ] E-04 Add behavioral unit tests in `tests/test_run_preflight.py` covering `backlog_cross_tree` worktree-relative matching and all Category A, Category B, and Category C preflight rules.
  1. Write behavioral tests only (no production source inspection via `inspect`, `ast`, regex, or line counting, per `GUIDING_PRINCIPLES.md` P16). Use real temporary Git repositories via `tests/record_builder.py::RecordBuilder` and `git worktree add` to test real filesystem paths.
  2. Test `agent_workflows/production_checks.py::backlog_cross_tree` and `drift_location_rel_to_repo`:
     - In a real isolated worktree `.aw/worktrees/ftr001/`, a sibling open `Work-Kind: bug` backlog item (`bug001`) missing `- Blocks-Release:` produces zero `[BACKLOG-CROSS-TREE]` findings for clean feature `ftr001`.
     - In the same worktree, `bug001` itself (when targeted) still produces `[BACKLOG-CROSS-TREE]` with `check.live-bug-ungated`.
     - When `ftr001` or its produced plan carries `- Blocks-Release: next` and zero planned releases exist, `backlog_cross_tree` reports `check.release-sentinel-absent`.
  3. Test `agent_workflows/run_preflight.py::evaluate_queue_preflight` and `evaluate_dispatch_preflight` on Category A (repo-wide):
     - Concrete `87hum-dez85` scenario: a backlog Set containing 3 open ungated `Work-Kind: bug` items plus 3 clean `feature` items yields `check.live-bug-ungated` findings (and when only a clean feature is queued while sibling bugs remain ungated on `main`, yields a `SCOPE_REPO` `check.live-bug-ungated` finding).
     - Broken release sentinel (`check.release-sentinel-absent` with 0 planned releases and `check.release-sentinel-ambiguous` with 2 planned releases) yields `SCOPE_REPO` for backlog `plan` queues and for spec `plan` queues carrying `Blocks-Release: next`.
     - Active `MERGE_HEAD` (`merge_in_progress`) yields `SCOPE_REPO` `preflight.foreign-merge`.
  4. Test Category B (item-level):
     - Ungated live bug backlog item (both with a planned release present and with no planned release present) yields `check.live-bug-ungated`, while a bug carrying `- Blocks-Release: next` (with one planned release) OR a valid `- Release-Exempt-Kind:` / `- Release-Exempt-Ref:` passes cleanly.
     - Backlog item or spec with dangling concrete `- Blocks-Release: bogus9` yields `check.blocks-release-dangling`.
     - Post-cutover approved `execute` IPD with an uncarried deferred item or a carrier that already reached `done`/`executed` yields `check.ipd-uncarried-obligation` with actionable remedy; a grandfathered pre-cutover IPD with `info`-severity carrier drift passes cleanly; a `to-review` IPD queued for `review` passes cleanly (Category C).
     - `execute` IPD with a wedged `unknown-outcome` finalize journal yields `preflight.finalize-journal-wedged`.
     - Duplicate `id6` across two files yields `preflight.duplicate-id`.
     - `orchestrate` IPD with uncommitted edits to its plan file on `main` yields `preflight.orchestrator-dirty-file`.
     - `evaluate_dispatch_preflight` (`check_live_status=True`) flags a backlog item moved out of `open` (`preflight.backlog-status-drifted`) and a spec moved out of `approved`/`implementing` (`preflight.spec-status-drifted`).
  5. Test Category C (MUST NOT block preflight):
     - Clean `open` feature backlog item with zero linked plans yet passes `evaluate_queue_preflight` cleanly (agent authors plans).
     - Clean `approved` spec with zero linked plans yet passes `evaluate_queue_preflight` cleanly.
     - Clean `to-review` IPD with uncarried deferred rows and no review record yet passes `evaluate_queue_preflight` cleanly.
     - Clean `approved` `execute` IPD with all `E-*` pending and `V-*` pending passes `evaluate_queue_preflight` cleanly.
     - Repo with non-gating advisories (for example `check.orphaned-live-blocker` or a missing `.aw/system/layout.json`) passes `evaluate_queue_preflight` cleanly.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_run_preflight.py` executes cleanly with zero failures and proves every Category A, B, and C boundary plus the `backlog_cross_tree` worktree fix.
  - Execution state: pending

- [ ] E-05 Run static type checking, targeted tests, the bare full pytest suite, and leak scanning, then commit path-scoped via `aw commit 91caz-qon19 -- <changed paths>`.
  1. Run `python3 -m mypy agent_workflows/production_checks.py agent_workflows/run_preflight.py`.
  2. Run `python3 -m pytest tests/test_run_preflight.py tests/test_backlog_production.py`.
  3. Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
  4. Run `aw sanitize --agent` (or `python3 -m agent_workflows check-local-leaks --agent`).
  5. Commit only this plan's changed paths via `aw commit 91caz-qon19 -- agent_workflows/production_checks.py agent_workflows/run_preflight.py tests/test_run_preflight.py`.
  - Depends on: E-04
  - Expected outcome: Type checks, targeted suites, bare full pytest suite, and leak check all pass with zero failures, and one path-scoped commit lands in the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Single shared preflight implementation (`tools/runner_fork_scan.py`)**: All runner logic is shared across `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/kiro.py` through shared modules; host drivers must never duplicate preflight logic or import each other (`tests/test_runner_delegation_and_host_independence.py`).
- **Lazy first-party imports (`agent_workflows/orchestrator_readiness.py`, `agent_workflows/run_selection_policy.py`)**: Shared runner policy modules keep first-party imports function-local to stay import-light and avoid circular dependencies with `agent_workflows/runner_shared.py`.
- **Single-pass scanning (`selectors.scan_once()`, `artifact_meta.scan_once()`)**: Startup preflight paths execute inside `scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` so metadata caches and record walks are shared (`tests/test_startup_preflight_perf_behavior.py`).
- **Exit-code severity rule (`agent_workflows/artifact_core.py::drift_exit_code`)**: Both `"error"` and `"warning"` (and empty `""`) severities fail exit checks; only `"info"` is advisory/non-failing.
- **No source-pinning tests (`GUIDING_PRINCIPLES.md` P16)**: Tests must assert on observable outputs, return values, files, and exit codes using real temporary Git repos (`tests/record_builder.py::RecordBuilder`), never AST or regex inspection of production source.
- **Keep `ipd_lint._CARRIER_CHECKPOINTS` intact**: `agent_workflows/ipd_lint.py::_CARRIER_CHECKPOINTS` is pinned to `("review-finalize", "pre-transition")` by existing lint tests; checking `check_engine.evaluate_durable_carrier` inside `run_preflight.py` for `execute` IPDs closes the pre-execution gap without breaking `ipd_lint`'s contract.
- **Code citations (`IPD-C801`)**: Cite code by path and symbol (`module.py::symbol`), never bare line numbers.

## Findings

Audit of all deterministic post-turn, post-transition, merge-and-revalidate, and handoff gates across `agent_workflows/runner_shared.py`, `agent_workflows/runners/{agy,oc,kiro}.py`, `agent_workflows/production_checks.py`, `agent_workflows/check_engine.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/specs.py`, `agent_workflows/status_set.py`, and `agent_workflows/attention.py` identified these root causes and classification boundaries:

1. **Root cause of cascading `BACKLOG-CROSS-TREE` failures on clean feature items (`q3bll1`)**: `agent_workflows/production_checks.py::backlog_cross_tree` checks `item_id6 in str(drift.location)` against absolute paths produced by `check_engine.check_live_bug_gate` inside an isolated worktree `<repo>/.aw/worktrees/<item_id6>/`. Every repo-wide drift path under `.aw/worktrees/<item_id6>/` contains `<item_id6>`, causing unrelated sibling `check.live-bug-ungated` errors to fail every queued backlog item. The identical substring bug exists in `agent_workflows/runner_shared.py::execute_item_core` for `release_gate_warnings` (fixed in sibling plan `67gaq-zij25`).
2. **Root cause of guaranteed `fail-gate` on ungated live bugs (`6hp1zu`)**: `runner_shared.py::enforce_freeze_time_refusal` validates backlog items only with `backlog.py::validate_item`, which omits `check_engine.py::check_release_gates` (`check.live-bug-ungated`, `check.blocks-release-dangling`, `check.release-sentinel-absent`, `check.release-sentinel-ambiguous`, `check.from-backlog-gate-mismatch`). When an ungated live bug graduates, either `status_set` -> `backlog.py::decide_gate_default` auto-stamps `- Blocks-Release: next` (causing `check.from-backlog-gate-mismatch` against the authored plans) or, when `'next'` does not resolve, `check_live_bug_gate` fires `check.live-bug-ungated`. Both guarantee `[BACKLOG-CROSS-TREE]` `fail-gate` + rollback after burning an entire turn.
3. **Additional deterministic pre-existing guaranteed fail-gates uncovered by codebase audit**:
   - **Foreign merge in progress (`runner_shared.py::merge_in_progress`)**: Checked only inside `integrate_lane_branch` after a full agent turn; guarantees integration refusal on every isolated lane.
   - **Pre-existing `check.ipd-uncarried-obligation` on approved `execute` IPDs**: `ipd_lint.py::_merge_durable_carrier` skips `checkpoint="pre-execution"`, so approved post-cutover plans with missing carriers or carriers that already moved to `done`/`executed` pass freeze-time preflight and `aw ipd begin`, run a full turn, and then fail at `ipd_lifecycle.py::finalize_precheck` (`checkpoint="pre-transition"`).
   - **Wedged finalize journal (`ipd_lifecycle.py::FINDING_FINALIZE_JOURNAL_UNKNOWN_OUTCOME`)**: Checked in `finalize_precheck`, not in freeze-time preflight or `begin`.
   - **Dangling concrete `- Blocks-Release:` on queued `backlog` or `spec` items**: Missed by `backlog.validate_item` and `specs.validate_spec`, guaranteed to fail `BACKLOG-CROSS-TREE` / `BACKLOG-GATE-HANDOFF` / `SPEC-PLAN-GATE-CARRY`.
   - **Duplicate `id6` on queued `backlog`/`spec`/`ipd` items**: `enforce_dependency_preflight` only scans IPDs with dependencies; duplicate `id6` on a backlog or spec item causes `status_set.py::run_set_command` (`UNIQUE_KINDS`) to fail with exit 2 after a full production turn.
   - **Uncommitted dirty edits to a queued `orchestrate` plan or its metadata log**: Guaranteed to fail `ipd_lifecycle.py::retire_orchestrator` with `ROLLUP_REFUSED_UNOWNED_EDIT`.
   - **Drifted backlog/spec status on resume or between items**: A backlog item no longer `open` or a spec outside `approved`/`implementing` guarantees `BACKLOG-GRADUATE-LEGITIMACY` or `SPEC-TRANSITION-FAILED`.
   - **Non-`conforming` `ipd_lint` dispositions (`quarantined`/`legacy`)**: `enforce_freeze_time_refusal` checks only `lint_res.disposition == "error"`, while `ipd_lifecycle.begin` requires `lint_res.passing` (closed in sibling plan `67gaq-zij25`).

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Q["Queued items + repo state"] --> A{"Category A: Repo-wide checks\n(merge_in_progress, check_release_gates\nfor backlog queues, sentinel for spec 'next')"}
    A -->|Violation found| StopAll["Emit SCOPE_REPO PreflightFinding\n(refuse whole queue; no turns spent)"]
    A -->|Clean| B{"Category B: Item-level checks\n(duplicate id6, item release gate,\nexecute durable carrier, wedged journal,\norchestrator dirty file, drifted status)"}
    B -->|Violation found| StopItem["Emit SCOPE_ITEM PreflightFinding\n(refuse at freeze or skip item pre-dispatch)"]
    B -->|Clean| C["Category C: Agent-satisfied checks\n(plan authoring, review records, E/V completion)\nNOT blocked at preflight -> proceed to dispatch"]
```

1. **`agent_workflows/production_checks.py`** (E-01): Add `drift_location_rel_to_repo(location, repo)` and fix `backlog_cross_tree` to match relativized paths and include release-sentinel drifts when the target item or a produced plan references `- Blocks-Release: next`.
2. **`agent_workflows/run_preflight.py`** (E-02, E-03): Create the shared deterministic preflight module exporting `SCOPE_REPO`, `SCOPE_ITEM`, `RUN_PREFLIGHT_GATE_TAG`, `RUN_PREFLIGHT_REPO_REFUSAL_CODE`, `RUN_PREFLIGHT_ITEM_REFUSAL_CODE`, `PreflightFinding`, `PreflightReport`, `evaluate_repo_preflight`, `evaluate_item_preflight`, `evaluate_queue_preflight`, `evaluate_dispatch_preflight`, and `format_preflight_findings`.
3. **`tests/test_run_preflight.py`** (E-04): Add comprehensive behavioral tests exercising real temporary Git repos, isolated worktrees, companion-records layout, and every Category A, B, and C boundary.

## Deferred / out of scope (with reason)

- Wiring `run_preflight` into `agent_workflows/runner_shared.py::enforce_freeze_time_refusal`, `run_queue_core`, and `execute_item_core` (plus fixing the twin advisory loop substring bug in `execute_item_core`): owned by sibling child plan `67gaq-zij25` in Set `runpreflight`.
  - Carrier: 67gaq-zij25
- Preflight gating for uncommitted tracked changes on `main` overlapping queued plan files or their declared `Scope-Paths`: already tracked as dedicated open backlog item `51roq-tew40` (`dirtyplanov`).
  - Carrier: 51roq-tew40
- Fixing `check_engine.stale_record_scope_paths` false positives on net-new literal files under `.aw/records/` (already refused zero-turn at item dispatch in `execute_item_core`): already tracked as dedicated open backlog item `32saq-nid92` (`stalegatefix`).
  - Carrier: 32saq-nid92
- Adding bounded correction turns for post-turn `BACKLOG-GRADUATE-IPD` failures and aligning `BACKLOG-GRADUATE-COUNT`/`IPD` remedies: already tracked as dedicated open backlog item `64nov-jep56` (`fixipdremedy`).
  - Carrier: 64nov-jep56
- Running whole-tree `aw check all`, `aw attention --check`, `check-local-leaks`, or synchronous `python3 -m pytest` inside startup preflight: declined because `aw check all` takes ~16s and exits 1 on non-gating warnings (such as `check.system-layout-missing` inside worktrees), `aw attention --check` fails on unrelated historical `attention.lane-stranded` items needed during recovery runs, `check-local-leaks` is an opt-in ~3s local git hook, and `pytest` baselines are already governed by `enforce_red_ci_gate` and `suite_baseline`.
  - Carrier-Declined: running slow or non-gating whole-tree sweeps in startup preflight would cause false-positive refusals and violate startup performance budgets; only deterministic checks that guarantee a runner `fail-gate` belong in `run_preflight`.

## Scope check

- Over-scope: none. Touches only `agent_workflows/production_checks.py`, the new module `agent_workflows/run_preflight.py`, and `tests/test_run_preflight.py`.
- Under-scope: none for Order 01. Runner wiring and multi-host end-to-end verification across `aw agy run`, `aw oc run`, and `aw kiro run` are cleanly assigned to dependent sibling `67gaq-zij25`.

## Required tests / validation

- Static typing: `python3 -m mypy agent_workflows/production_checks.py agent_workflows/run_preflight.py` (0 errors).
- Targeted behavioral suites: `python3 -m pytest tests/test_run_preflight.py tests/test_backlog_production.py` (all pass).
- Full test suite: bare `python3 -m pytest` (all pass; no `-n0`, no extra `-q`, no `-p no:randomly`).
- Local leak scan: `aw sanitize --agent` / `python3 -m agent_workflows check-local-leaks --agent` (clean, exit 0).

## Spec / documentation sync

N/A for Order 01: `agent_workflows/run_preflight.py` implements the deterministic preflight contract for backlog bug `87hum-dez85` without changing CLI flags, public specs, or `AGENTS.md` pointer prose. If user-facing preflight error codes later warrant a spec amendment, that is outside this bug fix's scope.

## Open questions

### OQ-01: Should `check.ipd-uncarried-obligation` be added to `ipd_lint._CARRIER_CHECKPOINTS` at `pre-execution` or evaluated inside `run_preflight.py`?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Repository evidence in `agent_workflows/ipd_lint.py` explicitly documents why `_CARRIER_CHECKPOINTS` is pinned to `("review-finalize", "pre-transition")` and warns against widening `ipd_lint` to `pre-execution` because standalone `aw ipd lint` callers rely on that boundary. Evaluating `check_engine.evaluate_durable_carrier` (non-`info` drifts only) inside `run_preflight.py` for `action == "execute"` closes the wasted-turn gap before `begin` while preserving every existing `ipd_lint` contract and test.

### OQ-02: Should repo-wide `check.live-bug-ungated` on unrelated sibling bugs refuse non-backlog runs (such as pure IPD `execute` or `review` runs)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Codebase audit confirmed that `check_release_gates` is invoked by `production_checks.py::backlog_cross_tree` during `backlog` `plan` graduation, and is NOT invoked by IPD `execute` finalization or `review` integration. Scoping the repo-wide `check_release_gates` preflight refusal to queues containing `backlog` `plan` items (plus sentinel checks when a queued `spec` `plan` carries `Blocks-Release: next`) stops every cascading futile dispatch in backlog Sets while avoiding false-positive refusals on unrelated IPD `execute`/`review` runs and existing test suites.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m pytest tests/test_run_preflight.py -k backlog_cross_tree` and `python3 -m pytest tests/test_backlog_production.py` output showing worktree-relative matching passes (clean feature in `.aw/worktrees/<id6>/` is not falsely flagged by a sibling ungated bug, while target bug and broken `'next'` sentinel are still reported). Reachability: `agent_workflows/production_checks.py::backlog_cross_tree` and `drift_location_rel_to_repo` implemented by E-01 and exercised by E-04.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest tests/test_run_preflight.py -k "repo_preflight or item_preflight or category_c"` output proving Category A (`check.live-bug-ungated`, release sentinel, `merge_in_progress`) and Category B (target ungated bug, dangling `Blocks-Release`, `execute` `check.ipd-uncarried-obligation`, wedged finalize journal, duplicate `id6`, orchestrator dirty file, drifted status) emit structured findings with remedies while Category C agent-satisfied cases and pre-cutover `info` advisories pass cleanly. Reachability: `agent_workflows/run_preflight.py::evaluate_repo_preflight` and `evaluate_item_preflight` created by E-02 and exercised by E-04.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_run_preflight.py -k "queue_preflight or dispatch_preflight or companion or format"` output proving `evaluate_queue_preflight`, `evaluate_dispatch_preflight`, companion-records handling, and `format_preflight_findings` return deterministic grouped messages with `[RUN-PREFLIGHT-GATE]` and actionable fix commands. Reachability: `agent_workflows/run_preflight.py::evaluate_queue_preflight`, `evaluate_dispatch_preflight`, and `format_preflight_findings` created by E-03 and exercised by E-04.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste full `python3 -m pytest tests/test_run_preflight.py` pass summary showing all behavioral test cases pass with zero failures and zero skipped assertions.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste actual command output from `python3 -m mypy agent_workflows/production_checks.py agent_workflows/run_preflight.py`, bare `python3 -m pytest` summary line, `python3 -m agent_workflows check-local-leaks --agent`, and `git show --stat HEAD` confirming one path-scoped commit via `aw commit 91caz-qon19`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`) or authorized automated clearance (`status: auto-approved`). EXECUTION CONTRACT: (1) All open questions (`OQ-01`, `OQ-02`) are resolved above. (2) Scope fence: declared `scope_paths` is `agent_workflows/production_checks.py`, `agent_workflows/run_preflight.py`, and `tests/test_run_preflight.py`; do not expand scope casually, and if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` for out-of-scope edits, `--scope-ack` for unmodified declared paths). (3) Hard MUST honesty rule: paste actual observed command output into `V-01` through `V-05`; never claim validation you did not run. (4) Commit only this plan's changed files path-scoped through `aw commit 91caz-qon19 -- <paths>`; never run raw `git commit`, `git add -A`, or `git push`. (5) On completion, once every `E-*` reads `performed`, every `V-*` reads `pass` with pasted evidence, and `aw ipd lint --phase pre-transition` conforms, run `aw ipd finalize 91caz-qon19 --actor <agent/model> --message "<summary>" --apply` to move the plan to `executed/`.
