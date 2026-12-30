---
id: 62yub-xeq40
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/62yub-xeq40.jsonl; use `aw show 62yub-xeq40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build reusable IPD instance record, pre-execution schema support, and non-terminalization guards

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Build the core reusable Implementation Plan Document (IPD) execution primitives required by specification `76hik-sih74` Section 4.7 (graduating backlog item `75kef-gas64`):

1. Admit `reusable` status at the `pre-execution` lint checkpoint without widening `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` or altering `pre-transition`.
2. Extend `agent_workflows/ipd_lifecycle.py::begin` to freeze exact raw-byte Secure Hash Algorithm 256-bit (SHA-256) digests, source path, and pre-instance dependency state for standing plans under `.aw/records/plans/reusable/`.
3. Enforce the `IPD-REUSE-NO-TERMINAL-MOVE` guard across `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/artifact_meta.py::validate_transition_edge`, and `agent_workflows/hooks/executed_transition_gate.py`.
4. Implement the separate frozen instance execution record (stored atomically under `<runs root>/<run-id>/instances/<id6>.json`) and all three deterministic Section 4.7 verification predicates (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE`) in `agent_workflows/reusable_ipd.py` (proposed), backed by behavioral tests.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Pre-execution schema support and begin-receipt source freezing

- [x] E-01 Admit `reusable` status at `pre-execution` in `agent_workflows/ipd_schema.py` and update `tests/test_ipd_schema.py`
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_schema.py::checkpoint_allows_status` returns `True` for `checkpoint == "pre-execution"` when `status in READY_TO_EXECUTE or status in STANDING` (`{"approved", "auto-approved", "reusable"}`). `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` remains strictly `frozenset(("approved", "auto-approved"))` so approval-gated checks in `agent_workflows/status_set.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/lifecycle_policy.py`, and `tests/test_transition_authority_extension.py` do not change, and `pre-transition` remains `status not in TERMINAL` so `tests/test_finidem_reusable_not_finalized.py` stays green. `tests/test_ipd_schema.py` updates its exhaustive `pre-execution` status set to `{"approved", "auto-approved", "reusable"}` and explains why `STANDING` is admitted at `pre-execution`.
  - Execution state: performed

- [x] E-02 Extend `agent_workflows/ipd_lifecycle.py::begin` for standing reusable plans and enforce `IPD-REUSE-NO-TERMINAL-MOVE` in `finalize` and `_finalize_precheck_impl`
  - Depends on: E-01
  - Expected outcome: `agent_workflows/ipd_lifecycle.py` implements four behaviors:
    1. When `begin` runs on a plan whose status is `reusable` or whose bucket (`agent_workflows/runner_shared.py::plan_bucket`) is `reusable`, it verifies the plan lives in `reusable/` with status `reusable` (failing closed on mismatch).
    2. It validates and checks pre-instance dependencies in two steps before writing a receipt: first running `agent_workflows/check_engine.py::evaluate_ipd_dependencies(repo_root, phase="pre-execution", plans=[(plan_path, plan_text)])` for syntax, unresolved, dangling, or cycle errors; then passing the parsed canonical dependency tokens in a synthetic item (`{"id6": plan_id, "action": "execute", "dependencies": parsed_tokens, "setid": set_id}`) and empty-queue state (`{"repo": str(repo_root), "queue": []}`) to `agent_workflows/runner_shared.py::dependency_status_detailed` so any unsatisfied dependency fails closed against on-disk and federated authority.
    3. It computes the exact raw-byte SHA-256 of the file on disk (`source_bytes_sha256` from `plan_path.read_bytes()`) and writes `is_reusable: True`, `source_path` (repo-relative), `source_status: "reusable"`, `source_bytes_sha256`, `run_id` (the explicit `run_id` argument or `None` when invoked standalone), `item_dependencies`, and `dependencies_satisfied_at_start: True` into the atomic begin receipt alongside `frozen_region_digest`, `requirement_digest`, `scope_paths`, and `base_head`.
    4. In `finalize`, after worker-role, holder, actor/message/enum, and file-exists validation and BEFORE calling `finalize_precheck`, any plan in `reusable/` or with status `reusable` is unconditionally refused with `EXIT_FINDINGS` and finding code `IPD-REUSE-NO-TERMINAL-MOVE` (whether a receipt exists, no receipt exists, or `--without-receipt` is passed without an `approved` commit) before creating any journal, status change, file move, or commit. In `_finalize_precheck_impl`, when `receipt is None` and `without_receipt is None`, step 1 still returns `FINDING_RECEIPT_NEVER_ISSUED` (keeping `tests/test_finidem_reusable_not_finalized.py` green); when a receipt exists OR `without_receipt` is supplied on a `reusable` plan, `_finalize_precheck_impl` refuses with `EXIT_FINDINGS` and `IPD-REUSE-NO-TERMINAL-MOVE`. Also export `consume_begin_receipt(repo_root, plan_id)` so verified reusable instance completion can remove a consumed begin receipt without running `finalize`.
  - Execution state: performed

### Task group 2: Metadata transition and pre-commit non-terminalization guards

- [x] E-03 Refuse `reusable -> executed` transitions in `agent_workflows/artifact_meta.py::validate_transition_edge` and `agent_workflows/hooks/executed_transition_gate.py`
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::validate_transition_edge` explicitly refuses `from_status == "reusable"` and `to_status == "executed"` with an actionable message citing `IPD-REUSE-NO-TERMINAL-MOVE` (replacing the generic `missing predecessor` fall-through while continuing to allow `reusable -> superseded`, `reusable -> not-executed`, and `pending -> reusable`). In `agent_workflows/hooks/executed_transition_gate.py`, `_staged_plan_executed_transitions`, `_staged_log_only_executed_transitions`, and `check` detect any staged move from `reusable/` into `executed/` or any staged `reusable -> executed` status transition (both mirror and metadata-log branches, including a staged log-only tamper whose replay fails with `corrupt` when HEAD is `reusable` rather than silently skipping it) and short-circuit to an `IPD-REUSE-NO-TERMINAL-MOVE` refusal before checking `_log_executed_append_verdict`, `_finalize_evidence_ok`, or `_intree_finalize_evidence_ok`.
  - Execution state: performed

### Task group 3: Frozen instance execution record module and Section 4.7 verification predicates

- [x] E-04 Implement `agent_workflows/reusable_ipd.py` (proposed) with frozen instance record storage and all three Section 4.7 predicates
  - Depends on: E-01, E-02, E-03
  - Expected outcome: New pure-stdlib module `agent_workflows/reusable_ipd.py` defines:
    1. Constants `REUSABLE_INSTANCE_SCHEMA_VERSION = 1`, `CODE_REUSE_SOURCE_STABLE = "IPD-REUSE-SOURCE-STABLE"`, `CODE_REUSE_INSTANCE = "IPD-REUSE-INSTANCE"`, and `CODE_REUSE_NO_TERMINAL_MOVE = "IPD-REUSE-NO-TERMINAL-MOVE"`, plus typed result structures (`ReuseFinding`, `ReuseCheckResult`).
    2. Storage and serialization helpers: `instance_record_path(run_dir, plan_id)` validating `plan_id` via `agent_workflows/artifact_core.py::is_valid_artifact_id` (preventing path traversal) and returning `<run_dir>/instances/<plan_id>.json` (where `<run_dir>` is `<runs root>/<run-id>`, gitignored per `DECISIONS.md` D92 and spec `76hik-sih74` Section 6.2 bullet 1); `build_reusable_instance_record(...)` emitting the canonical JSON fields (`schema_version`, `run_id`, `plan_id`, `source_path`, `source_bytes_sha256`, `frozen_region_digest`, `base_head`, `e_items`, `v_items`, `scope_delta`, `commits`, `verifier_verdict`, `recorded_at`); `write_reusable_instance_record(run_dir, record)` (atomic temp-file + `os.replace`, enforcing `is_valid_artifact_id(plan_id)`, repo-relative path validation with no absolute/`..` traversal on `source_path` and `scope_delta`, and leak-sanitizer validation on `scope_delta` reasons and `commits`); `read_reusable_instance_record(run_dir, plan_id)`; and `list_reusable_instance_records(run_dir)`.
    3. `verify_reusable_source_stable(repo_root, plan_id, receipt, *, target_dir=None, dep_satisfied_at_start=None)` enforcing `IPD-REUSE-SOURCE-STABLE`: verifies the canonical plan remains at `receipt["source_path"]` under `.aw/records/plans/reusable/`, its metadata log status and front-matter mirror status remain `reusable`, `Item-Dependencies` was resolved and satisfied at instance start (checking `receipt["dependencies_satisfied_at_start"]` and re-verifying statement syntax), exact raw file bytes SHA-256 on disk and at candidate `HEAD` equal `receipt["source_bytes_sha256"]`, and no uncommitted modification exists on the standing source path.
    4. `verify_reusable_instance_record(repo_root, run_dir, plan_id, receipt, *, plan_path=None, expected_commits=None, target_dir=None)` enforcing `IPD-REUSE-INSTANCE`: verifies the separate instance JSON file exists at `<run_dir>/instances/<plan_id>.json`, parses cleanly, matches `run_id`, `plan_id`, `source_path`, `source_bytes_sha256`, and `frozen_region_digest` against the begin receipt and standing source, verifies E/V bijection (`agent_workflows/ipd_schema.py::bijection_errors`) against the standing source plan's parsed `E-*` and `V-*` IDs, verifies every `E-*` entry has `execution_state == "performed"`, verifies every `V-*` entry has `result == "pass"`, non-empty concrete `observed_evidence`, and at least one structured `evidence_bindings` entry (command/tool/artifact/verifier provenance with non-empty identifier/digest), verifies `scope_delta` (`in_scope_paths`, `out_of_scope_paths`, `widened_paths`, `scope_result`) is present and reconciled without unexplained out-of-scope edits, and verifies `commits` matches the run-owned commit set (`expected_commits` when supplied plus `agent_workflows/ipd_lifecycle.py::verify_run_commit_contents` path-ownership verification when commits exist).
    5. `verify_reusable_no_terminal_move(repo_root, plan_id, receipt, *, target_dir=None)` enforcing `IPD-REUSE-NO-TERMINAL-MOVE`: inspects git diff (`base_head..HEAD` plus working tree/index via `git diff --name-status -M`) and `.aw/records/meta/<plan_id>.jsonl` events appended after the begin baseline to prove no move or copy to `executed/` occurred and no `transition` event to `executed` occurred.
    6. Exact failure-message formatter matching specification `76hik-sih74` Section 4.7 templates for all three codes.
  - Execution state: performed

- [x] E-05 Add behavioral tests in `tests/test_reusable_ipd_records.py` (proposed) and run validation
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_reusable_ipd_records.py` tests observable outcomes using real temporary git repositories (`RecordBuilder` / `git` commits / real `aw` calls, zero source-inspection code-pinning per `AGENTS.md`):
    - `pre-execution` lint and `ipd_lifecycle.begin` pass on a conformant standing `reusable/` plan (both with an explicit `run_id` and standalone with `run_id=None`) and freeze `source_bytes_sha256`, `source_path`, `is_reusable: True`, and `dependencies_satisfied_at_start: True`, while refusing unresolved or unsatisfied `Item-Dependencies`;
    - `ipd_lifecycle.finalize` refuses to terminalize a `reusable` plan with `IPD-REUSE-NO-TERMINAL-MOVE` (with receipt, without receipt, and with `--without-receipt` even when no `approved` commit exists), and `finalize_precheck` refuses with `IPD-REUSE-NO-TERMINAL-MOVE` when a receipt or `--without-receipt` is present while leaving `tests/test_finidem_reusable_not_finalized.py` green when neither exists;
    - `artifact_meta.validate_transition_edge` refuses `reusable -> executed` citing `IPD-REUSE-NO-TERMINAL-MOVE` while allowing `reusable -> superseded` and `reusable -> not-executed`;
    - `hooks/executed_transition_gate.check` refuses a staged `git mv` from `reusable/` to `executed/`, a staged `reusable -> executed` mirror flip, and a staged log-only `.aw/records/meta/<id6>.jsonl` `reusable -> executed` tamper with `IPD-REUSE-NO-TERMINAL-MOVE`;
    - `instance_record_path` and `write_reusable_instance_record` reject invalid `plan_id` path traversal and absolute/`..` `source_path` or `scope_delta` paths;
    - `verify_reusable_source_stable` passes when source is unchanged and fails with `IPD-REUSE-SOURCE-STABLE` on single-byte mutation, line-ending edit, status flip, directory move, or unsatisfied start dependencies;
    - `verify_reusable_instance_record` passes on a complete written instance record (with and without product commits) and fails with `IPD-REUSE-INSTANCE` on missing file, wrong `run_id`, stale `source_bytes_sha256` or `frozen_region_digest`, missing or failing V-item, empty `observed_evidence`, missing `evidence_bindings`, unexplained out-of-scope path, or commit-set mismatch;
    - `verify_reusable_no_terminal_move` passes on clean execution and fails with `IPD-REUSE-NO-TERMINAL-MOVE` on a committed or staged move to `executed/` or a `transition` to `executed` in `.aw/records/meta/<id6>.jsonl`.
    All targeted suites, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` pass.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_schema.py::READY_TO_EXECUTE` is pinned to `frozenset(("approved", "auto-approved"))` by `tests/test_transition_authority_extension.py` and consumed by `agent_workflows/status_set.py` and `agent_workflows/ipd_lint.py` to gate approval/readiness attestations. Adding `reusable` directly to `READY_TO_EXECUTE` would break those contracts; `checkpoint_allows_status` must instead admit `READY_TO_EXECUTE | frozenset(STANDING)` specifically at `pre-execution`.
- `tests/test_finidem_reusable_not_finalized.py::ReusablePlanIsNotAlreadyFinalized` asserts that `agent_workflows/ipd_lifecycle.py::finalize_precheck` on a receiptless `reusable` plan returns `EXIT_FINDINGS` containing `FINDING_RECEIPT_NEVER_ISSUED` (and not `FINDING_RECEIPT_ALREADY_FINALIZED`) and that `ipd_lint.lint_file(reusable_plan, checkpoint="pre-transition")` returns `conforming`. Non-terminalization checks in `_finalize_precheck_impl` must therefore leave the `receipt is None and without_receipt is None` branch returning `FINDING_RECEIPT_NEVER_ISSUED`, while `finalize` refuses any `reusable` plan directly before delegating to `finalize_precheck`, and `pre-transition` remains `status not in TERMINAL`.
- `agent_workflows/ipd_lifecycle.py::begin` already records `plan_content_digest` and `frozen_region_digest`, but `plan_content_digest` hashes decoded text rather than raw file bytes and does not record `is_reusable`, `source_path`, `run_id`, or pre-instance dependency satisfaction. Because `agent_workflows/runner_shared.py::dependency_status_detailed` takes `(item, state)` rather than raw paths, `begin` passes a synthetic execute item and empty-queue state (`{"repo": str(repo_root), "queue": []}`) after `agent_workflows/check_engine.py::evaluate_ipd_dependencies`.
- Specification `76hik-sih74` Section 6.2 bullet 1 and `DECISIONS.md` D92 place run-ID-keyed ledgers and execution records under the gitignored `<runs root>/<run-id>/` directory (`agent_workflows/runner_shared.py::state_root`), keeping recurring instance records off git history and free of local-leak risk.

### Reusable IPD instance record entities and verification flow

```mermaid
erDiagram
    STANDING_REUSABLE_IPD ||--o{ BEGIN_RECEIPT : "frozen at instance start"
    BEGIN_RECEIPT ||--|| REUSABLE_INSTANCE_RECORD : "binds digest and base_head"
    REUSABLE_INSTANCE_RECORD ||--|{ EVIDENCE_BINDING : "links passing V-items"
    STANDING_REUSABLE_IPD {
        string id6 PK "Stable artifact id"
        string path "plans/reusable/<fname>.ipd.md (immutable)"
        string status "reusable (never executed)"
        string bytes_sha256 "Raw file SHA-256"
    }
    BEGIN_RECEIPT {
        string plan_id FK "Target reusable id6"
        string run_id "Run identifier"
        string source_bytes_sha256 "Pre-instance raw bytes digest"
        string frozen_region_digest "Requirements + Scope-Paths digest"
        string base_head "Starting git commit SHA"
        bool dependencies_satisfied_at_start "Pre-instance dependency check"
    }
    REUSABLE_INSTANCE_RECORD {
        string run_id PK "Keyed by run ID"
        string plan_id PK "Target reusable id6"
        string source_bytes_sha256 "Frozen plan digest"
        json e_items "All E-* items performed"
        json v_items "All V-* items pass + observed_evidence"
        json scope_delta "In-scope / out-of-scope / widened paths"
        json commits "Verified run-owned commit SHAs"
    }
    EVIDENCE_BINDING {
        string v_id FK "Validation item id"
        string kind "command | artifact | verifier"
        string ref "Tool event, artifact path, or verifier verdict"
        string sha256 "Content digest"
    }
```

```mermaid
flowchart TD
    Start["aw ipd begin on reusable/ IPD"] --> PreLint{"pre-execution lint + Item-Dependencies satisfied?"}
    PreLint -->|No| RefuseBegin["Refuse begin; no receipt written"]
    PreLint -->|Yes| Freeze["Write begin receipt with source_bytes_sha256 and base_head"]
    Freeze --> Guard{"Attempted aw ipd finalize or reusable -> executed?"}
    Guard -->|Yes| RefuseTerm["Refuse with IPD-REUSE-NO-TERMINAL-MOVE"]
    Guard -->|No| CheckTerm["verify_reusable_no_terminal_move (git diff + meta log)"]
    CheckTerm -->|Fail| FailTerm["Emit IPD-REUSE-NO-TERMINAL-MOVE"]
    CheckTerm -->|Pass| CheckStable["verify_reusable_source_stable (path, status, deps, raw bytes)"]
    CheckStable -->|Fail| FailStable["Emit IPD-REUSE-SOURCE-STABLE"]
    CheckStable -->|Pass| CheckInst["verify_reusable_instance_record (run_id record, E/V, bindings, scope, commits)"]
    CheckInst -->|Fail| FailInst["Emit IPD-REUSE-INSTANCE"]
    CheckInst -->|Pass| Verified["Verified reusable instance; source stays in reusable/"]
```

## Findings

- `agent_workflows/ipd_schema.py::checkpoint_allows_status` rejects `reusable` at `pre-execution`, blocking `aw ipd begin` on every standing reusable plan.
- `agent_workflows/ipd_lifecycle.py::finalize` has no non-terminalization guard for `reusable` plans; once a receipt exists, it would move the standing plan to `executed/` and append `transition: executed`, and calling `finalize(..., without_receipt=...)` without a direct reusable guard would fall into `derive_baseline` looking for `- Status: approved` and return `FINDING_RECEIPT_NEVER_ISSUED` instead of `IPD-REUSE-NO-TERMINAL-MOVE`.
- `agent_workflows/artifact_meta.py::validate_transition_edge` currently rejects `reusable -> executed` only via a generic `missing predecessor` fall-through (since `reusable` is not in `_PLAN_STATUS_RANKS`) rather than an explicit `IPD-REUSE-NO-TERMINAL-MOVE` error, and `agent_workflows/hooks/executed_transition_gate.py::_staged_log_only_executed_transitions` skips any staged log where `staged.kind != "ok"` (which would silently pass a corrupt/illegal `reusable -> executed` staged log once `validate_transition_edge` refuses it).
- No reusable instance execution record format, writer, or Section 4.7 verification predicate exists in `agent_workflows/`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/ipd_schema.py` and `tests/test_ipd_schema.py`**:
   - Admit `STANDING` (`reusable`) alongside `READY_TO_EXECUTE` in `checkpoint_allows_status` for `checkpoint == "pre-execution"` only.
   - Update `tests/test_ipd_schema.py` exhaustive checkpoint matrix for `pre-execution`.
2. **`agent_workflows/ipd_lifecycle.py`**:
   - Detect standing reusable plans in `begin()`, verify path/status agreement and pre-instance dependency satisfaction (`check_engine.evaluate_ipd_dependencies` plus `runner_shared.dependency_status_detailed` with a synthetic execute item and empty-queue state), and freeze `is_reusable`, `source_path`, `source_status`, `source_bytes_sha256`, `run_id`, `item_dependencies`, and `dependencies_satisfied_at_start` in the begin receipt.
   - Refuse finalizing a `reusable` plan directly in `finalize` before `finalize_precheck` (including with or without receipt and with `--without-receipt`) and in `_finalize_precheck_impl` (preserving `FINDING_RECEIPT_NEVER_ISSUED` when `receipt is None and without_receipt is None`) with `IPD-REUSE-NO-TERMINAL-MOVE`.
   - Export `consume_begin_receipt(repo_root, plan_id)` for post-verification reusable instance cleanup.
3. **`agent_workflows/artifact_meta.py` and `agent_workflows/hooks/executed_transition_gate.py`**:
   - Explicitly refuse `reusable -> executed` with `IPD-REUSE-NO-TERMINAL-MOVE` in `artifact_meta.validate_transition_edge` while keeping `reusable -> superseded` and `reusable -> not-executed` legal.
   - Refuse staged moves from `reusable/` to `executed/`, staged `reusable -> executed` mirror/log flips, and staged log-only `reusable -> executed` tampers in `_staged_plan_executed_transitions`, `_staged_log_only_executed_transitions`, and `check` with `IPD-REUSE-NO-TERMINAL-MOVE` before journal/merge-commit exemptions.
4. **`agent_workflows/reusable_ipd.py` (proposed)**:
   - Implement frozen instance record builders, `is_valid_artifact_id` path validation, atomic JSON persistence under `<run_dir>/instances/<id6>.json`, readers, and the three deterministic predicates `verify_reusable_source_stable`, `verify_reusable_instance_record`, and `verify_reusable_no_terminal_move`.
5. **`tests/test_reusable_ipd_records.py` (proposed)**:
   - Add behavioral unit and integration tests covering every positive and negative path across `ipd_schema`, `ipd_lifecycle`, `artifact_meta`, `hooks/executed_transition_gate`, and `reusable_ipd`.

## Deferred / out of scope (with reason)

- Wiring reusable IPD prompt instructions, non-finalizing runner execution, containment/retry handling, and `aw runs show` inspection: owned by sibling child plan `43kim-mis86` (Order 02).
  - Carrier: 43kim-mis86
- Promoting `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` from `UNBOUND_BY_DEPENDENCY` to `BOUND` and amending specification `76hik-sih74` Section 4.7 and docs: owned by sibling child plan `92pig-ser24` (Order 03).
  - Carrier: 92pig-ser24

## Scope check

- Over-scope: none. Touches only the five core/hook modules and two test modules (7 declared `scope_paths`).
- Under-scope: none. Delivers every data structure, schema rule, freeze field, non-terminalization guard, and deterministic predicate needed by Orders 02 and 03.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py tests/test_ipd_schema.py tests/test_finidem_reusable_not_finalized.py tests/test_ipd_lifecycle_cli.py tests/test_executed_transition_gate.py tests/test_artifact_meta_replay.py tests/test_transition_authority_extension.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`

## Spec / documentation sync

N/A in this child plan: specification `76hik-sih74` Section 4.7 and reusable-plan documentation updates are deferred to child plan `92pig-ser24` (Order 03) once runner wiring in `43kim-mis86` (Order 02) also lands, so docs and spec bindings reflect the complete verified feature.

## Open questions

No open questions. Every schema invariant, receipt preservation constraint (`tests/test_finidem_reusable_not_finalized.py`), storage location (`<runs root>/<run-id>/instances/<id6>.json` per spec `76hik-sih74` Section 6.2 bullet 1 and `DECISIONS.md` D92), and predicate pass criterion is fixed by specification `76hik-sih74` Section 4.7 and existing repository tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_ipd_schema.py tests/test_transition_authority_extension.py tests/test_finidem_reusable_not_finalized.py` confirming `checkpoint_allows_status("pre-execution", "reusable")` is `True`, `READY_TO_EXECUTE` stays `{"approved", "auto-approved"}`, and `pre-transition` behavior is preserved.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_ipd_schema.py tests/test_transition_authority_extension.py tests/test_finidem_reusable_not_finalized.py` (seed 961498512) -> `49 passed in 5.82s` (exit 0; 0 unlisted slow tests).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py tests/test_finidem_reusable_not_finalized.py tests/test_ipd_lifecycle_cli.py` confirming `begin` freezes `source_bytes_sha256` and `dependencies_satisfied_at_start`, `finalize` and `finalize_precheck` refuse reusable terminalization with `IPD-REUSE-NO-TERMINAL-MOVE`, and receiptless `reusable` plans still emit `FINDING_RECEIPT_NEVER_ISSUED`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py tests/test_finidem_reusable_not_finalized.py tests/test_ipd_lifecycle_cli.py` (seed 1741408805) -> `88 passed in 28.07s` (exit 0; 0 unlisted slow tests).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py tests/test_artifact_meta_replay.py tests/test_executed_transition_gate.py` confirming `reusable -> executed` is refused by both `artifact_meta.validate_transition_edge` and `hooks/executed_transition_gate.check`, while `reusable -> superseded` and `reusable -> not-executed` still succeed.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py tests/test_artifact_meta_replay.py tests/test_executed_transition_gate.py` (seed 213320178) -> `42 passed in 2.77s` (exit 0; 0 unlisted slow tests).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py` confirming atomic round-trip of `<run_dir>/instances/<id6>.json` and positive/negative test coverage for `verify_reusable_source_stable`, `verify_reusable_instance_record`, and `verify_reusable_no_terminal_move`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_reusable_ipd_records.py` (seed 420081298) -> `12 passed in 1.98s` (exit 0; 0 unlisted slow tests).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Pasted output of bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` showing all tests pass, zero mypy errors, and zero check errors.
  - Observed evidence: Ran bare `python3 -m pytest` -> `3980 passed, 1 skipped, 7 warnings in 26.63s` (exit 0, within 30.00s core budget; 0 unlisted slow tests); ran `python3 -m mypy agent_workflows` -> `Success: no issues found in 269 source files` (exit 0); ran `aw check --agent` -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}` (exit 0).
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 62yub-xeq40 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `scope_paths` are `agent_workflows/reusable_ipd.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/executed_transition_gate.py`, `tests/test_ipd_schema.py`, and `tests/test_reusable_ipd_records.py`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 62yub-xeq40 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing and validating all `E-*` and `V-*` items, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and a worker must not call it; in a standalone session, run `aw ipd finalize 62yub-xeq40 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
