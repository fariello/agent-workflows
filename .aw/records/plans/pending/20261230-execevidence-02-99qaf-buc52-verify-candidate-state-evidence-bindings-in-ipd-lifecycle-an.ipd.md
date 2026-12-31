---
id: 99qaf-buc52
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99qaf-buc52.jsonl; use `aw show 99qaf-buc52`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Verify candidate-state evidence bindings in ipd_lifecycle and scaffold Action receipt in ipd_authoring

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Wire candidate-state verification for `E-*` action receipts and `V-*` evidence bindings into `agent_workflows/ipd_lifecycle.py::finalize_precheck` (verifying cited commits and repo-relative paths against the candidate checkout and `finalize_changed_paths`) and update `agent_workflows/ipd_authoring.py` so newly scaffolded child Implementation Plan Documents (IPDs) emit `- Action receipt:` and `aw ipd sync` preserves populated receipts.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Candidate-state verification in `ipd_lifecycle` and scaffold updates in `ipd_authoring`

- [ ] E-01 Add `verify_candidate_evidence_bindings` and call it in `agent_workflows/ipd_lifecycle.py::finalize_precheck`
  - Depends on: none
  - Expected outcome: `agent_workflows/ipd_lifecycle.py` exports `verify_candidate_evidence_bindings(repo_root: Path, plan_text: str, *, base_head: str, changed_paths: Sequence[Mapping[str, Any]], state: Optional[Any] = None, path: Optional[Path] = None) -> List[str]` (proposed) and invokes it inside `agent_workflows/ipd_lifecycle.py::finalize_precheck` for post-cutover (or undated) non-orchestrator plans after `ipd_lint.lint_file(plan_path, checkpoint="pre-transition")`:
    1. Skips pre-cutover dated plans (`< ipd_lint.EXEC_EVIDENCE_CUTOVER_DATE`) and orchestrator plans (`plan_role == "orchestrator"`).
    2. Parses `plan_text` via `agent_workflows/ipd_lint.py::parse` and extracts structured tokens via `parse_action_receipt_tokens` (proposed in `agent_workflows/ipd_schema.py` by prerequisite `81poq-zav89`) from every `E-*` leaf's `Action receipt` / `Artifact binding` field and every `V-*` leaf's optional `Evidence binding` / `Evidence ID` / `Evidence ref` field.
    3. For every `("commit", sha)` token: runs `git rev-parse --verify <sha>^{commit}` in `repo_root` and emits an `IPD-S409` (for `E-*`) or `IPD-S410` (for `V-*`) diagnostic string if the commit does not resolve in the candidate repository.
    4. For every `("path", relpath)` token on an `E-*` leaf (stripping any trailing `::Symbol` or `#Heading` anchor before path lookup): verifies that `(repo_root / relpath).exists()` OR `relpath` appears in `changed_paths` (matching either `entry["path"]` or `entry.get("from_path")`, so deleted or renamed files remain valid bindings). Emits an `IPD-S409` diagnostic string naming the unresolved path otherwise.
    5. When `verify_candidate_evidence_bindings` returns one or more findings, `finalize_precheck` appends them to `evidence["pre_transition"]["diagnostics"]`, sets `evidence["pre_transition"]["disposition"] = "error"`, and returns `EXIT_FINDINGS` with summary `"pre-transition gate did NOT conform (error); plan left unmoved."` and those `IPD-S409`/`IPD-S410` findings so `agent_workflows/runner_shared.py::finalize_refusal_is_retryable` classifies the refusal as retryable (`RETRY, then FAIL ITEM`).
  - Execution state: pending

- [ ] E-02 Scaffold `- Action receipt:` on child `E-*` leaves and preserve receipt fields in `agent_workflows/ipd_authoring.py`
  - Depends on: none
  - Expected outcome: In `agent_workflows/ipd_authoring.py`:
    1. `agent_workflows/ipd_authoring.py::_exec_placeholder_leaf` emits `  - Action receipt:\n` immediately before `  - Execution state: pending\n` when `kind != S.KIND_ORCHESTRATOR` (leaving orchestrator typed `CONFIRM` rows unchanged and keeping `"  - Execution state: pending\n\n"` intact at the end of the block).
    2. `agent_workflows/ipd_authoring.py::run_sync` preserves any populated `Action receipt:`, `Artifact binding:`, `Evidence binding:`, `Evidence ID:`, or `Evidence ref:` sub-fields on existing leaves without overwriting or stripping them, and treats a leaf carrying a populated `Action receipt:` as non-empty manual content (never auto-removing its matching `V-*` row).
  - Execution state: pending

### Task group 2: End-to-end candidate-state and authoring tests

- [ ] E-03 Extend `tests/test_ipd_exec_evidence_checks.py` with candidate-state `finalize_precheck` and `finalize` tests
  - Depends on: E-01
  - Expected outcome: `tests/test_ipd_exec_evidence_checks.py` adds end-to-end git-repository tests driving `agent_workflows/ipd_lifecycle.py::begin`, `agent_workflows/ipd_lifecycle.py::finalize_precheck`, and `agent_workflows/ipd_lifecycle.py::finalize` to prove:
    1. A post-cutover plan whose `E-*` `Action receipt:` cites a real commit SHA (`commit:<head>`) and a real repo-relative path (including a path deleted in the lane commit and present in `finalize_changed_paths`) passes `finalize_precheck` and finalizes cleanly.
    2. A post-cutover plan whose `E-*` `Action receipt:` cites an unknown commit SHA (`commit:deadbee`) or a nonexistent repo-relative path (`agent_workflows/no_such_module.py`) fails `finalize_precheck` with `EXIT_FINDINGS`, an `IPD-S409` diagnostic, and `runner_shared.finalize_refusal_is_retryable(...) == True`.
    3. A post-cutover plan whose `V-*` `Evidence binding:` cites an unknown commit SHA fails `finalize_precheck` with `EXIT_FINDINGS`, an `IPD-S410` diagnostic, and `runner_shared.finalize_refusal_is_retryable(...) == True`.
    4. Adding and populating `- Action receipt:` and `- Evidence binding:` after `aw ipd begin` leaves `ipd_lifecycle.receipt_is_current(...)` equal to `True` (no stale begin receipt).
    5. A pre-cutover dated plan (`< 2026-12-30`) remains grandfathered through `finalize_precheck`.
  - Execution state: pending

- [ ] E-04 Add scaffold and sync tests in `tests/test_ipd_authoring.py` and verify `tests/test_ipd_lifecycle_cli.py`
  - Depends on: E-02, E-03
  - Expected outcome:
    1. `tests/test_ipd_authoring.py` includes behavioral tests proving `aw ipd scaffold --plan-role child` emits `  - Action receipt:` before `  - Execution state: pending`, `aw ipd scaffold --plan-role orchestrator` omits `Action receipt:`, and `aw ipd sync --apply` preserves populated `Action receipt:` and `Evidence binding:` fields while keeping the plan `conforming` at `author`.
    2. Targeted pytest run over `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_authoring.py`, and `tests/test_ipd_lifecycle_cli.py` exits `0` with zero failures (updating any post-cutover test helper in `tests/test_ipd_lifecycle_cli.py` only if needed for dynamic today-dated scaffolds).
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_lifecycle.py::finalize_precheck` already computes `finalize_changed_paths` (via `agent_workflows/ipd_lifecycle.py::_compute_finalize_changed_paths`, including `path` and rename `from_path`) before calling `agent_workflows/ipd_lint.py::lint_file(plan_path, checkpoint="pre-transition")`.
- `agent_workflows/ipd_lifecycle.py::receipt_is_current` compares `agent_workflows/ipd_lifecycle.py::frozen_region_digest`, which excludes all indented `- Key: value` sub-fields on `E-*` and `V-*` leaves.
- `tests/test_ipd_authoring.py` locates the end of the scaffolded `E-01` block using `"  - Execution state: pending\n"`, so inserting `  - Action receipt:\n` immediately before `  - Execution state: pending\n` preserves existing sync test fixtures cleanly.
- `agent_workflows/run_evidence.py::prove_predicate_reachability` computes transitive reachability from runner entrypoints (`runners.oc`, `runners.agy`, `runner_shared`); calling `verify_candidate_evidence_bindings` directly from `finalize_precheck` makes it statically `reachable` for Order 03 (`25moy-rex59`) to bind.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/ipd_lint.py::check_checkpoint` | Pure linting cannot query git or the filesystem, so a typo in a cited commit SHA (`commit:deadbee`) or nonexistent repo-relative file path (`agent_workflows/no_such_module.py`) passes pure syntax validation unless `finalize_precheck` verifies candidate-state resolution. |
| F-02 | `agent_workflows/ipd_authoring.py::_exec_placeholder_leaf` | Child IPD scaffolds currently emit only `Depends on`, `Expected outcome`, and `Execution state`, so authors and executing agents receive no scaffold prompt to record `- Action receipt:` (contrary to `GUIDING_PRINCIPLES.md` P3). |
| F-03 | `agent_workflows/ipd_lifecycle.py::finalize_precheck` | `finalize_precheck` already has `repo_root`, `base_head`, `finalize_changed_paths`, and `plan_state`, making it the exact single choke point for candidate-state receipt/binding verification without adding any new CLI command or state file. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Precheck["ipd_lifecycle.finalize_precheck"] --> PureLint["ipd_lint.lint_file at pre-transition"]
    PureLint --> PureOK{"Pure lint passing?"}
    PureOK -- "No" --> Refuse["Return EXIT_FINDINGS with retryable IPD-S40x lines"]
    PureOK -- "Yes" --> Candidate["ipd_lifecycle.verify_candidate_evidence_bindings"]
    Candidate --> CommitCheck{"Cited commit:<sha> resolves in git?"}
    CommitCheck -- "No" --> Refuse
    CommitCheck -- "Yes" --> PathCheck{"Cited E-item path exists on disk or in changed_paths?"}
    PathCheck -- "No" --> Refuse
    PathCheck -- "Yes" --> Continue["Proceed to scope audit and commit_contents check"]
```

1. **Candidate-state binding verifier (`agent_workflows/ipd_lifecycle.py`)**: add `verify_candidate_evidence_bindings` and invoke it in `finalize_precheck` for post-cutover non-orchestrator plans, returning retryable `IPD-S409` / `IPD-S410` findings on unresolved commit SHAs or nonexistent paths.
2. **Child scaffold and sync (`agent_workflows/ipd_authoring.py`)**: emit `  - Action receipt:` before `  - Execution state: pending` for child plans and preserve populated receipt/binding fields during `run_sync`.
3. **Behavioral tests (`tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_authoring.py`, `tests/test_ipd_lifecycle_cli.py`)**: verify real git commit resolution, existing and deleted file bindings, unknown commit/path refusal with retryable classification, `frozen_region_digest` stability, and scaffold/sync parity.

## Deferred / out of scope (with reason)

- Promoting `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` to `BOUND` in `agent_workflows/run_evidence.py`, updating finding-code registry tests, and amending specs `76hik-sih74`, `41tav-mey84`, and documentation (performed on combined `HEAD` after both Orders 01 and 02 land).
  - Carrier: 25moy-rex59

## Scope check

- Over-scope: none. Touches only `agent_workflows/ipd_lifecycle.py`, `agent_workflows/ipd_authoring.py`, `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_authoring.py`, and `tests/test_ipd_lifecycle_cli.py` (5 declared `scope_paths`).
- Under-scope: none for Order 02. Pure schema/linter/retry rules are owned by prerequisite `81poq-zav89`, and finding-code binding + spec/doc sync are owned by successor `25moy-rex59`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_cli.py`

## Spec / documentation sync

Spec `76hik-sih74`, spec `41tav-mey84`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/assess/templates/ipd.md`, and `docs/artifact-lifecycles.md` are synced in successor child plan `25moy-rex59` (Order 03).

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual pytest output from `tests/test_ipd_exec_evidence_checks.py` proving `ipd_lifecycle.verify_candidate_evidence_bindings` and `finalize_precheck` accept resolved commits and existing/deleted repo-relative paths, reject unknown commits and nonexistent paths with `IPD-S409` / `IPD-S410` and `EXIT_FINDINGS`, and skip pre-cutover dated plans and orchestrators.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual pytest output from `tests/test_ipd_authoring.py` proving `aw ipd scaffold --plan-role child` emits `  - Action receipt:` before `  - Execution state: pending`, orchestrator scaffolds omit it, and `aw ipd sync --apply` preserves populated `Action receipt:` and `Evidence binding:` fields.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual pytest output from `tests/test_ipd_exec_evidence_checks.py` proving end-to-end `begin` -> edit `Action receipt:` / `Evidence binding:` -> `receipt_is_current == True` -> `finalize_precheck` / `finalize` behavior, including `runner_shared.finalize_refusal_is_retryable(...) == True` on candidate-state binding refusals.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual `python3 -m pytest tests/test_ipd_exec_evidence_checks.py tests/test_ipd_authoring.py tests/test_ipd_lifecycle_cli.py` output (exit 0) with zero failures.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute until status is `approved` or `auto-approved` and prerequisite `81poq-zav89` is `executed`):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/ipd_lifecycle.py`, `agent_workflows/ipd_authoring.py`, `tests/test_ipd_exec_evidence_checks.py`, `tests/test_ipd_authoring.py`, and `tests/test_ipd_lifecycle_cli.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Run every required validation command and paste the actual runner output in `Observed evidence:`; never claim un-run tests passed. Populate `- Action receipt:` on every `E-*` item and concrete `Observed evidence:` on every `V-*` item before finalize (`IPD-S409` and `IPD-S410` are active from `81poq-zav89`).
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 99qaf-buc52 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human direction.
5. **Lifecycle transition:** After all `E-*` items are `performed` with valid `- Action receipt:` entries and all `V-*` items are `pass` with concrete `Observed evidence:`, run `aw ipd finalize 99qaf-buc52 --actor <agent/model> --message "<summary>" --apply` (in a managed lane, commit product work and report completion so the driver runs finalize). Never hand-move this file with `git mv`.
