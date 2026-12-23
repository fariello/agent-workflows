---
id: 56bik-muh48
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/56bik-muh48.jsonl; use `aw show 56bik-muh48`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve companion-repository spec roots and executed-IPD evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix companion-repository specification root resolution and executed Implementation Plan Document (IPD) evidence resolution for backlog item `24xig-mij58`. After this change, `aw specs set implemented --evidence .aw/records/plans/executed/...` and `agent_workflows/runner_shared.py::process_autoclose` accept executed IPDs stored in companion repositories, commit only touched paths in the companion repository without advancing target-repository `HEAD`, and continue to fail closed on invalid, non-executed, or path-traversing `--evidence` arguments.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Production fixes for companion-repository spec root and evidence resolution

- [x] E-01 Update `agent_workflows/specs.py::_spec_repo_root`, `agent_workflows/specs.py::_review_attestation_refusal`, and `agent_workflows/specs.py::_evidence_resolvable` to accept an optional explicit `repo_root` and resolve logical executed-IPD evidence paths through the companion or home records root.
  1. In `agent_workflows/specs.py::_spec_repo_root(spec_path: Path, *, repo_root: Optional[Path] = None) -> Path`:
     - If `repo_root is not None`, return `Path(repo_root).resolve()`.
     - Otherwise resolve `spec_path` relative to `Path.cwd()` (`(Path.cwd() / spec_path).resolve()`, matching `agent_workflows/specs.py::_repo_root_of`), call `agent_workflows/project_context.py::record_owner_root(resolved)`, and return that owning target repository root when it is not `None`.
     - Retain the ancestor walk over `resolved.parents` for `.git`, `.aw`, or `.agents` (and `Path(".")` fallback) when `record_owner_root` returns `None`.
  2. In `agent_workflows/specs.py::_review_attestation_refusal(spec_path: Path, text: str, *, repo_root: Optional[Path] = None) -> Optional[str]`:
     - Accept optional keyword-only `repo_root: Optional[Path] = None` and pass `repo_root=repo_root` to `_spec_repo_root(spec_path, repo_root=repo_root)`.
  3. In `agent_workflows/specs.py::_evidence_resolvable(spec_path: Path, evidence: str, *, repo_root: Optional[Path] = None) -> bool` (adding `PurePosixPath` to `from pathlib import Path, PurePosixPath` at the top of `agent_workflows/specs.py`):
     - Accept optional keyword-only `repo_root: Optional[Path] = None`.
     - Return `False` if `not evidence` or `not A.is_safe_descriptive(evidence)`.
     - Normalize separators via `norm = evidence.replace("\\", "/").strip()`. Return `False` if `not norm`, `norm.startswith("/")`, `len(norm) >= 2 and norm[1] == ":"` (Windows drive prefix), or `".." in PurePosixPath(norm).parts`.
     - Resolve `eff_repo_root = _spec_repo_root(spec_path, repo_root=repo_root)`.
     - Call `agent_workflows/check_engine.py::resolve_evidence_artifact(eff_repo_root, norm)` and return `False` if it returns `False`.
     - Call `agent_workflows/check_engine.py::_resolve_evidence_candidate(eff_repo_root, norm)` to obtain `(candidate, logical_parts)` resolved through `agent_workflows/project_context.py::project_records_dir(eff_repo_root)` for external backends (companion or home) or inside `eff_repo_root` for in-repo layouts. Return `False` if the call returns `None` or if `not candidate.is_file()`.
     - Return `True` only when `logical_parts` places the file strictly inside an executed plans tree:
       - `len(logical_parts) >= 5 and logical_parts[:4] == (".aw", "records", "plans", "executed")` (covers flat and sharded `YYYYMM/` executed IPDs in in-repo, companion, and home backends), or
       - `len(logical_parts) >= 4 and logical_parts[:3] == (".agents", "plans", "executed")` (bounded legacy compatibility).
     - Remove the direct `(repo_root / evidence).resolve()` join and substring check (`".aw/records/plans/executed" in norm`).
  - Depends on: none
  - Expected outcome: `_spec_repo_root` honors an explicit `repo_root` and otherwise resolves companion and home records via `project_context.record_owner_root`; `_evidence_resolvable` accepts existing flat and sharded executed IPD files stored in companion repositories and fails closed on missing files, directories, non-executed plans, prefix-spoofed directories, absolute paths, `..` traversal, and symlinks escaping `plans/executed/`.
  - Execution state: performed

- [x] E-02 Forward `repo_root` into specification validation and evidence helpers in `agent_workflows/status_set.py` and `agent_workflows/autoclose.py`.
  1. In `agent_workflows/status_set.py::validate_transition_allowed`:
     - Pass `repo_root=repo_root` when calling `_specs._review_attestation_refusal(rec.path, rec.raw_text, repo_root=repo_root)`.
     - Pass `repo_root=repo_root` when calling `_specs._evidence_resolvable(rec.path, ev, repo_root=repo_root)`.
  2. In `agent_workflows/autoclose.py::_override_evidence_resolvable`:
     - Pass `repo_root=repo_root` when calling `specs._evidence_resolvable(spec_path, norm, repo_root=repo_root)`.
  3. In `agent_workflows/autoclose.py::evaluate_spec_autoclose`:
     - Pass `repo_root=root` when calling `specs._evidence_resolvable(spec_path, evidence_path, repo_root=root)`.
  - Depends on: E-01
  - Expected outcome: Both Command-Line Interface (CLI) spellings (`aw specs set implemented ...`, `aw specs set <path> --status implemented ...`, `aw set implemented ...`) and deterministic auto-closeout (`autoclose.evaluate_spec_autoclose`, `autoclose.close_spec_autoclose`, `runner_shared.process_autoclose`) pass the known target repository root into `specs._evidence_resolvable` and `specs._review_attestation_refusal`, so unregistered custom companion directories resolve from any working directory.
  - Execution state: performed

### Task group 2: Behavioral tests for companion-repository CLI transitions, auto-closeout, and fail-closed rejection

- [x] E-03 Create `tests/test_companion_spec_evidence.py` with behavioral tests covering `_spec_repo_root`, `_evidence_resolvable`, `aw specs set implemented` on companion repositories, companion-only path-scoped commits, and fail-closed rejection of invalid evidence arguments.
  1. Test `specs._spec_repo_root`:
     - Sibling companion layout (`<target>.aw/records/specs/...`) resolves to `<target>` via `project_context.record_owner_root` even when the working directory is outside `<target>`.
     - Custom non-sibling companion layout (`companion_repo/records/specs/...`, provisioned via `tests/test_companion_runner_integration.py::_provision_companion_repos`) resolves to `<target>` when passed `repo_root=target_repo` from an unrelated working directory.
  2. Test `aw specs set implemented` (both positional `aw specs set implemented <spec_id6> --evidence ... --dir <target> --yes` and flag `aw specs set <spec_path> --status implemented --evidence ... --dir <target> --yes`, plus a sibling `<target>.aw` fixture invoked from target working directory without `--dir`) against real git-backed companion repositories:
     - Assert exit code `0`, spec file relocated to `<companion>/records/specs/implemented/`, and metadata log status recorded as `implemented`.
     - Leave an unrelated untracked file (`unrelated-peer.txt`) in the companion repository and assert that target-repository `HEAD` did not advance, that the companion repository committed only the touched specification and metadata log paths (`git show --name-only HEAD`), and that `unrelated-peer.txt` remains untracked (`git status --porcelain`).
     - Verify a sharded executed IPD citation (`.aw/records/plans/executed/202612/...ipd.md`) also succeeds.
  3. Test fail-closed rejection via both `specs._evidence_resolvable` and `aw specs set implemented` (exit code `1`, spec unchanged in `implementing/`, zero commits in companion or target repository) for:
     - nonexistent executed IPD path;
     - non-executed plan paths (`.aw/records/plans/pending/...`, `.aw/records/plans/superseded/...`) and a specification path (`.aw/records/specs/...`);
     - directory path (`.aw/records/plans/executed`);
     - prefix-spoofed directory path (`.aw/records/plans/executed-fake/...ipd.md`);
     - path-traversing citations (`.aw/records/plans/executed/../pending/...`, `.aw/records/plans/executed/../executed/...`, `../../outside.ipd.md`);
     - physical absolute path to the companion file (`str(companion_plan_path)`);
     - symlink inside `<companion>/records/plans/executed/` pointing to `<companion>/records/plans/pending/...` and symlink pointing outside `<companion>/records/`.
  4. Keep every test behavioral (assert on outputs, exit codes, git state, and filesystem state; no source inspection, Abstract Syntax Tree (AST), or regular-expression pinning) and fast (under 2.0 seconds per test with zero network calls): invoke `aw specs set` in-process via `agent_workflows.cli.main` (matching `tests/test_specs_evidence_gate_parity.py`) instead of spawning repeated Python subprocesses, and follow `AGENTS.md` "CORE-TIER MARKER AUTHORING" by omitting blanket module-level `pytestmark = pytest.mark.core` on git-fixture tests (applying per-test `@pytest.mark.core` at most to 1 fast invariant, or keeping the file in the thorough tier).
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_companion_spec_evidence.py` proves companion-repository CLI transitions, path-scoped companion commits with untouched target `HEAD`, and fail-closed rejection across every invalid evidence class.
  - Execution state: performed

- [x] E-04 Extend `tests/test_autoclose_runner.py` with behavioral tests proving `agent_workflows/runner_shared.py::process_autoclose` closes a companion-repository specification to `implemented` and commits only touched paths in the companion repository without advancing target-repository `HEAD`.
  1. In `tests/test_autoclose_runner.py::RunnerAutocloseTests`, add a behavioral test alongside `test_process_autoclose_companion_records_commits_only_touched_paths_in_companion_repo` using `_provision_companion_repos` and `_patched_env`:
     - Seed a companion-repository specification (starting at `approved`, so auto-closeout executes `approved -> implementing -> implemented`) and a linked executed IPD (`from_spec=<spec_id6>`) in `<companion>/records/plans/executed/`, commit them in `comp_repo`, and place an unrelated untracked file (`unrelated-peer.txt`) in `comp_repo`.
     - Record `target_head_before = _git(target_repo, "rev-parse", "HEAD")` and run `runner_shared.process_autoclose(run_dir, state, item, plan_path=pln, host_label="aw oc run")` with `socket.create_connection` patched to `_no_network`.
     - Assert `process_autoclose` returns `True`, `_meta_status(target_repo, spec_id6) == "implemented"`, the spec file relocated to `<companion>/records/specs/implemented/`, `item["spec_close"]["closed"]` is `True`, `item["spec_close"]["wrote_in"] == "coordinator"`, `item["spec_close"]["commit"]` is a non-empty commit hash, `events.jsonl` contains a `spec-implemented` event, target-repository `HEAD` equals `target_head_before`, `comp_repo` committed only the touched specification and metadata log paths, and `unrelated-peer.txt` remains untracked.
  2. Add a companion negative check confirming that when the linked companion plan remains in `plans/pending/` (not executed), `runner_shared.process_autoclose` leaves the companion specification open and creates no commits in either repository.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_autoclose_runner.py` verifies deterministic specification auto-closeout in a companion-records repository with path-scoped companion commits and untouched target `HEAD`.
  - Execution state: performed

### Task group 3: Full validation, hygiene checks, and scoped commit

- [x] E-05 Run targeted tests, full test suite, pinscan, repository checks, and commit scoped changes.
  1. Run targeted test suites with verbose timing:
     `python3 -m pytest -v --durations=0 tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py tests/test_specs_verbs.py tests/test_companion_record_owner_root.py`
  2. Run the full test suite bare (`python3 -m pytest`) and confirm 0 failures and 0 unlisted slow tests.
  3. Run `python3 -m tests.tools.pinscan --json` and confirm 0 candidates in `tests/test_companion_spec_evidence.py` and `tests/test_autoclose_runner.py`.
  4. Run `aw check --agent` and `aw sanitize --agent` and confirm exit 0.
  5. Verify `git diff --cached --name-only` and commit only this plan's five changed files via `aw commit 56bik-muh48 -- agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/autoclose.py tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All targeted and full test suites pass with zero unlisted slow tests and zero pinscan hits, `aw check` and `aw sanitize` exit 0, and only the five declared scope paths are committed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/project_context.py::record_owner_root` already maps companion records back to their owning target repository via three ordered candidates: working-directory project root, sibling `<target>.aw/records` convention, and `registry.json` `target_paths`. By documented design (pinned in `tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd`), an unregistered custom-named companion directory resolved from an unrelated working directory returns `None`.
- `agent_workflows/check_engine.py::_resolve_evidence_candidate` already maps logical `.aw/records/<rest>` citations through `agent_workflows/project_context.py::project_records_dir` when records live outside the target repository, enforces strict containment and symlink resolution, and returns `(candidate_path, logical_parts)`.
- `agent_workflows/status_set.py::_offer_self_commit` already buckets touched paths by `agent_workflows/project_context.py::record_git_root` and commits companion-repository files in the companion git root without touching the target repository.
- `agent_workflows/runner_shared.py::process_autoclose` already sets `commit_mode="defer"` for companion-records contexts and commits `ac_res.touched_paths` relative to `record_git_root` in the companion repository without touching target `HEAD`.
- All tests must be behavioral (no `inspect`, `ast`, regex, or line-counting source-pinning tests; checked by `python3 -m tests.tools.pinscan --json`) and run bare via `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).

## Findings

| Component | Current behavior | Defect |
| --- | --- | --- |
| `agent_workflows/specs.py::_spec_repo_root` | Accepts only `spec_path`; calls `project_context.record_owner_root(spec_path.resolve())`, then walks up `resolved.parents` for `.git`/`.aw`/`.agents`. | Cannot accept an explicit `repo_root` from callers that already hold the target repository root. For unregistered custom companion directories (such as `companion_repo` in `tests/test_companion_runner_integration.py::_provision_companion_repos`) invoked from another working directory, `record_owner_root` returns `None` and the ancestor walk stops at `<companion>/.git`, returning the companion repository root instead of the target repository root. |
| `agent_workflows/specs.py::_evidence_resolvable` | Calls `check_engine.resolve_evidence_artifact(repo_root, evidence)`, then joins `(repo_root / evidence).resolve()` directly and checks `".aw/records/plans/executed" in norm`. | Fails when `_spec_repo_root` returns `<companion>` (because `<companion>/.aw/records/...` does not exist; records live at `<companion>/records/...`). Even when `repo_root` is `<target>`, joining `(target / evidence).resolve()` does not follow symlinks inside `<companion>/records/`, allows directories (`exists()` instead of `is_file()`), and uses a substring match that accepts prefix-spoofed paths such as `.aw/records/plans/executed-fake/plan.ipd.md`. |
| `agent_workflows/status_set.py::validate_transition_allowed` | Receives `repo_root: Path | None = None` from `run_set_command`, but omits `repo_root` when calling `_specs._evidence_resolvable` and `_specs._review_attestation_refusal`. | Forces both helpers to re-derive `repo_root` from `rec.path`, breaking `--dir <target>` invocations on unregistered custom companion directories. |
| `agent_workflows/autoclose.py::evaluate_spec_autoclose` and `_override_evidence_resolvable` | Hold `root` / `repo_root` directly, but omit `repo_root` when calling `specs._evidence_resolvable`. | Refuses companion-repository specifications during deterministic auto-closeout (`runner_shared.process_autoclose`) with `is not a resolvable executed IPD path`. |

## Proposed changes (ordered, validatable)

The resolution flow across `agent_workflows/status_set.py`, `agent_workflows/autoclose.py`, `agent_workflows/specs.py`, `agent_workflows/project_context.py`, and `agent_workflows/check_engine.py` follows the diagram below:

```mermaid
flowchart TD
    Caller["Caller (status_set, autoclose, or direct specs call)"] --> CheckSafe{"Safe relative path with no '..'?"}
    CheckSafe -->|No| Reject["Fail closed (return False)"]
    CheckSafe -->|Yes| RootBranch{"Explicit repo_root provided?"}
    RootBranch -->|Yes| TargetRoot["Use Path(repo_root).resolve()"]
    RootBranch -->|No| OwnerLookup["project_context.record_owner_root(resolved spec_path)"]
    OwnerLookup -->|Found| TargetRoot
    OwnerLookup -->|None| WalkFallback["Walk parents for .git / .aw / .agents"]
    WalkFallback --> TargetRoot
    TargetRoot --> SharedGate["check_engine.resolve_evidence_artifact + _resolve_evidence_candidate"]
    SharedGate -->|None or escapes root| Reject
    SharedGate -->|"(candidate, logical_parts)"| FileCheck{"candidate.is_file() and logical_parts under executed plans?"}
    FileCheck -->|No| Reject
    FileCheck -->|Yes| Accept["Accept executed-IPD evidence (return True)"]
```

1. **Step 1 (`E-01`)**: Update `agent_workflows/specs.py::_spec_repo_root`, `agent_workflows/specs.py::_review_attestation_refusal`, and `agent_workflows/specs.py::_evidence_resolvable` to accept optional `repo_root: Optional[Path] = None` and resolve executed-IPD evidence through `agent_workflows/check_engine.py::_resolve_evidence_candidate` with strict `is_file()`, traversal, absolute-path, and logical-segment checks.
2. **Step 2 (`E-02`)**: Pass `repo_root` from `agent_workflows/status_set.py::validate_transition_allowed`, `agent_workflows/autoclose.py::_override_evidence_resolvable`, and `agent_workflows/autoclose.py::evaluate_spec_autoclose` into the `specs` helpers.
3. **Step 3 (`E-03`)**: Add behavioral companion-repository CLI, commit-isolation, helper, and fail-closed negative tests in `tests/test_companion_spec_evidence.py`.
4. **Step 4 (`E-04`)**: Add behavioral companion-repository specification auto-closeout tests in `tests/test_autoclose_runner.py`.
5. **Step 5 (`E-05`)**: Run targeted pytest suites, bare `python3 -m pytest`, `pinscan`, `aw check --agent`, and `aw sanitize --agent`, then commit only the five scope paths with `aw commit`.

## Deferred / out of scope (with reason)

- Changing `agent_workflows/project_context.py::record_owner_root` to discover unregistered non-sibling companion directories from an unrelated working directory without a registry entry.
  - Carrier-Declined: intentional design boundary pinned by `tests/test_companion_record_owner_root.py::test_custom_companion_dir_from_target_cwd`; callers that hold `--dir <target>` or `state["repo"]` pass `repo_root` explicitly instead.

## Scope check

- Over-scope: none. Only the three production modules directly on the specification root and evidence resolution path (`agent_workflows/specs.py`, `agent_workflows/status_set.py`, `agent_workflows/autoclose.py`) and the two behavioral test files (`tests/test_companion_spec_evidence.py`, `tests/test_autoclose_runner.py`) are declared.
- Under-scope: none. Both CLI spellings (`aw specs set implemented` and `aw specs set <path> --status implemented`), `aw set implemented`, deterministic `runner_shared.process_autoclose`, sibling and custom companion layouts, companion-only commit isolation, and all fail-closed negative evidence classes are covered.

## Required tests / validation

- Targeted behavioral suites with per-test timing (`--durations=0`):
  `python3 -m pytest -v --durations=0 tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py tests/test_specs_verbs.py tests/test_companion_record_owner_root.py`
- Full repository test suite run bare: `python3 -m pytest` (0 failures, 0 unlisted slow tests).
- Behavioral-test hygiene: `python3 -m tests.tools.pinscan --json` reports 0 candidates in `tests/test_companion_spec_evidence.py` and `tests/test_autoclose_runner.py`.
- Repository validation: `aw check --agent` and `aw sanitize --agent` exit 0.

## Spec / documentation sync

N/A: this bug fix aligns runtime behavior with the existing companion-records storage contract and specification transition evidence gate without changing CLI flags, record schemas, or documented user-facing contracts.

## Open questions

- None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/specs.py` showing (a) `PurePosixPath` imported from `pathlib` and `_spec_repo_root(spec_path: Path, *, repo_root: Optional[Path] = None) -> Path` returning `Path(repo_root).resolve()` when `repo_root` is provided and otherwise resolving via `project_context.record_owner_root`, (b) `_review_attestation_refusal` forwarding `repo_root=repo_root`, and (c) `_evidence_resolvable` accepting `repo_root: Optional[Path] = None`, rejecting absolute and `..`-containing paths, delegating `norm` to `check_engine.resolve_evidence_artifact` and `check_engine._resolve_evidence_candidate`, verifying `candidate.is_file()`, and checking exact logical `plans/executed` segments with no direct `(repo_root / evidence).resolve()` substring check.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/specs.py b/agent_workflows/specs.py
    index 1c3ec018b..8ca1eed1a 100644
    --- a/agent_workflows/specs.py
    +++ b/agent_workflows/specs.py
    @@ -18,7 +18,7 @@ from __future__ import annotations
     import datetime as _dt
     import re
     import sys
    -from pathlib import Path
    +from pathlib import Path, PurePosixPath
     from typing import Any, Dict, List, Optional, Sequence

     from agent_workflows import artifact_core as core
    @@ -1902,11 +1902,17 @@ def run_new(args) -> int:
         return 0


    -def _spec_repo_root(spec_path: Path) -> Path:
    -    """The repo root for a spec file: walk up until a `.git`/`.aw`/`.agents` marker (bklggrad
    -    67tam-vom76: factored out of `_evidence_resolvable` so the shared resolver can reuse it).
    -    Routes through project_context.record_owner_root first to map records under AW_HOME to their owning repository (backlog 84xug-zov18)."""
    -    resolved = spec_path.resolve()
    +def _spec_repo_root(spec_path: Path, *, repo_root: Optional[Path] = None) -> Path:
    +    """Return the owning target repository root for a specification file.
    +
    +    Uses ``repo_root`` when provided; otherwise resolves ``spec_path`` through
    +    ``project_context.record_owner_root`` (mapping companion and ``AW_HOME`` records back
    +    to their owning repository) before falling back to walking ancestor markers.
    +    """
    +    if repo_root is not None:
    +        return Path(repo_root).resolve()
    +
    +    resolved = (Path.cwd() / spec_path).resolve()
         from agent_workflows import project_context

         owner = project_context.record_owner_root(resolved)
    @@ -1923,7 +1929,9 @@ def _spec_repo_root(spec_path: Path) -> Path:
         return Path(".")


    -def _review_attestation_refusal(spec_path: Path, text: str) -> Optional[str]:
    +def _review_attestation_refusal(
    +    spec_path: Path, text: str, *, repo_root: Optional[Path] = None
    +) -> Optional[str]:
         """The refusal MESSAGE for a `->reviewed` transition with no conforming review record, or None.

         revsweep `27xuw-yag50` E-04. TWO SURFACES SHARE THIS FUNCTION, and that is the whole point: `run_set`
    @@ -1944,9 +1952,9 @@ def _review_attestation_refusal(spec_path: Path, text: str) -> Optional[str]:
         from agent_workflows import review_findings as _rf

         id6 = _meta.read_mirror_id6(text or "") or _meta.read_loose_id(text or "") or ""
    -    repo_root = _spec_repo_root(spec_path)
    +    eff_repo_root = _spec_repo_root(spec_path, repo_root=repo_root)
         try:
    -        missing = _rf.review_attestation_missing(repo_root, id6, "spec")
    +        missing = _rf.review_attestation_missing(eff_repo_root, id6, "spec")
         except Exception as exc:  # pragma: no cover - defensive; see docstring
             missing = "the reviews tree could not be read ({0})".format(exc)
         if missing is None:
    @@ -1963,30 +1971,44 @@ def _review_attestation_refusal(spec_path: Path, text: str) -> Optional[str]:
         )


    -def _evidence_resolvable(spec_path: Path, evidence: str) -> bool:
    +def _evidence_resolvable(
    +    spec_path: Path, evidence: str, *, repo_root: Optional[Path] = None
    +) -> bool:
         """`implemented` evidence must be a resolvable citation: an existing executed-IPD path.

    -    bklggrad 67tam-vom76 E-03: this now DELEGATES the shared safety + containment + existence check to
    -    `check_engine.resolve_evidence_artifact` (the generalized resolver reused by the backlog
    -    close-legitimacy predicate) and then applies specs' OWN stricter requirement that the artifact
    -    live under an `executed/` plans tree. Behavior is UNCHANGED: a safe, in-tree, existing
    -    executed-IPD path passes; anything else is rejected.
    -
    -    Layout-aware: the executed-IPD tree is `.agents/plans/executed/` (legacy) or
    -    `.aw/records/plans/executed/` (after the physical-layout migration).
    +    Delegates safety, containment, and external-records-root resolution to
    +    ``check_engine.resolve_evidence_artifact`` and ``check_engine._resolve_evidence_candidate``,
    +    then enforces that the resolved target is an existing file strictly under an executed
    +    plans tree (``.aw/records/plans/executed/`` or legacy ``.agents/plans/executed/``).
         """
         from agent_workflows import check_engine as _ce

    -    if not A.is_safe_descriptive(evidence):
    +    if not evidence or not A.is_safe_descriptive(evidence):
             return False
    -    repo_root = _spec_repo_root(spec_path)
    -    # shared safety/containment/existence + in-tree-records gate:
    -    if not _ce.resolve_evidence_artifact(repo_root, evidence):
    +    norm = evidence.replace("\\", "/").strip()
    +    if (
    +        not norm
    +        or norm.startswith("/")
    +        or (len(norm) >= 2 and norm[1] == ":")
    +        or ".." in PurePosixPath(norm).parts
    +    ):
    +        return False
    +    eff_repo_root = _spec_repo_root(spec_path, repo_root=repo_root)
    +    if not _ce.resolve_evidence_artifact(eff_repo_root, norm):
    +        return False
    +    resolved = _ce._resolve_evidence_candidate(eff_repo_root, norm)
    +    if resolved is None:
             return False
    -    # specs' STRICTER requirement (unchanged): must be an executed IPD.
    -    candidate = (repo_root / evidence).resolve()
    -    norm = str(candidate).replace("\\", "/")
    -    return ".agents/plans/executed" in norm or ".aw/records/plans/executed" in norm
    +    candidate, logical_parts = resolved
    +    if not candidate.is_file():
    +        return False
    +    return (
    +        len(logical_parts) >= 5
    +        and logical_parts[:4] == (".aw", "records", "plans", "executed")
    +    ) or (
    +        len(logical_parts) >= 4
    +        and logical_parts[:3] == (".agents", "plans", "executed")
    +    )
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/status_set.py agent_workflows/autoclose.py` showing `repo_root=repo_root` forwarded in `status_set.validate_transition_allowed` (to `_specs._review_attestation_refusal` and `_specs._evidence_resolvable`) and in `autoclose._override_evidence_resolvable` and `autoclose.evaluate_spec_autoclose` (to `specs._evidence_resolvable`), with zero unrelated edits.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/autoclose.py b/agent_workflows/autoclose.py
    index 7619729ec..63f8d076a 100644
    --- a/agent_workflows/autoclose.py
    +++ b/agent_workflows/autoclose.py
    @@ -899,7 +899,7 @@ def _override_evidence_resolvable(
         ):
             return False

    -    if specs._evidence_resolvable(spec_path, norm):
    +    if specs._evidence_resolvable(spec_path, norm, repo_root=repo_root):
             return True

         if lane_repo is not None:
    @@ -1386,7 +1386,9 @@ def evaluate_spec_autoclose(
                         lane_repo=eff_lane_repo,
                     )
                 else:
    -                ev_ok = specs._evidence_resolvable(spec_path, evidence_path)
    +                ev_ok = specs._evidence_resolvable(
    +                    spec_path, evidence_path, repo_root=root
    +                )
                 if not ev_ok:
                     msg = (
                         f"spec {norm_id} evidence {evidence_path!r} is not a resolvable "
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index 79e5332f8..864ea9b74 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -1755,7 +1755,9 @@ def validate_transition_allowed(
                 if ac.TRANSITION_AUTHORITY.get(f"->{norm_status}", {}).get("review_record"):
                     from agent_workflows import specs as _specs

    -                reason = _specs._review_attestation_refusal(rec.path, rec.raw_text)
    +                reason = _specs._review_attestation_refusal(
    +                    rec.path, rec.raw_text, repo_root=repo_root
    +                )
                     if reason is not None:
                         return False, reason
                 # gateparity 75nej-yat30 E-01: the `->implemented` EVIDENCE GATE, on THIS surface too. The
    @@ -1768,7 +1770,9 @@ def validate_transition_allowed(
                     from agent_workflows import specs as _specs

                     ev = getattr(args, "evidence", None)
    -                if not ev or not _specs._evidence_resolvable(rec.path, ev):
    +                if not ev or not _specs._evidence_resolvable(
    +                    rec.path, ev, repo_root=repo_root
    +                ):
                         return (
                             False,
                             f"{old_status} -> {norm_status} requires a resolvable --evidence citation "
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste (a) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_companion_spec_evidence.py` confirming every test passes with 0 skips and all call durations under 2.0 seconds (covering sibling and custom companion `_spec_repo_root`, positional and `--status` `aw specs set implemented` with companion-only commits and unchanged target `HEAD`, sharded executed IPDs, and every fail-closed negative case including nonexistent, pending, superseded, spec file, directory, prefix-spoofed directory, `..` traversal, physical absolute companion path, and symlinks escaping `plans/executed/`), and (b) `git diff --stat -- tests/test_companion_spec_evidence.py` (or `wc -l tests/test_companion_spec_evidence.py` for the new file).
  - Observed evidence:
    ```text
    6 workers [5 items]
    .....                                                                    [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.45s call     tests/test_companion_spec_evidence.py::CompanionSpecEvidenceTests::test_aw_specs_set_implemented_positional_custom_companion_commits_only_companion
    0.43s call     tests/test_companion_spec_evidence.py::CompanionSpecEvidenceTests::test_aw_specs_set_implemented_status_flag_custom_companion_commits_only_companion
    0.42s call     tests/test_companion_spec_evidence.py::CompanionSpecEvidenceTests::test_fail_closed_invalid_evidence_rejected_by_helper_and_cli
    0.36s call     tests/test_companion_spec_evidence.py::CompanionSpecEvidenceTests::test_aw_specs_set_implemented_sibling_companion_no_dir_and_sharded_evidence
    0.09s call     tests/test_companion_spec_evidence.py::CompanionSpecEvidenceTests::test_spec_repo_root_resolves_sibling_and_explicit_custom_companion

    (10 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 5 passed in 2.21s ===============================

    wc -l tests/test_companion_spec_evidence.py:
    617 tests/test_companion_spec_evidence.py
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste (a) verbose pytest output from `python3 -m pytest -v --durations=0 tests/test_autoclose_runner.py -k companion` confirming both the existing companion backlog test and the new companion specification auto-closeout tests (closing to `implemented` with companion-only commit and untouched target `HEAD`, plus leaving open on non-executed plan) pass with 0 skips and durations under 2.0 seconds, and (b) `git diff --stat -- tests/test_autoclose_runner.py`.
  - Observed evidence:
    ```text
    6 workers [3 items]
    ...                                                                      [100%]
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    0.33s call     tests/test_autoclose_runner.py::RunnerAutocloseTests::test_process_autoclose_companion_spec_closes_and_commits_only_touched_paths_in_companion_repo
    0.29s call     tests/test_autoclose_runner.py::RunnerAutocloseTests::test_process_autoclose_companion_records_commits_only_touched_paths_in_companion_repo
    0.11s call     tests/test_autoclose_runner.py::RunnerAutocloseTests::test_process_autoclose_companion_spec_stays_open_when_linked_plan_is_pending

    (6 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================== 3 passed in 2.25s ===============================

    git diff --stat -- tests/test_autoclose_runner.py:
     tests/test_autoclose_runner.py | 163 +++++++++++++++++++++++++++++++++++++++++
     1 file changed, 163 insertions(+)
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste (a) pass summary from `python3 -m pytest -v --durations=0 tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py tests/test_specs_verbs.py tests/test_companion_record_owner_root.py`, (b) summary line and slow-tests report from bare `python3 -m pytest` confirming 0 failures and 0 unlisted slow tests, (c) `python3 -m tests.tools.pinscan --json` result filtered to `tests/test_companion_spec_evidence.py` and `tests/test_autoclose_runner.py` showing 0 candidates, (d) exit-0 output of `aw check --agent` and `aw sanitize --agent`, and (e) `git diff --cached --name-only` immediately before `aw commit 56bik-muh48` plus the resulting commit hash confirming only the five declared scope paths were committed.
  - Observed evidence:
    ```text
    (a) python3 -m pytest -v --durations=0 tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py tests/test_specs_evidence_gate_parity.py tests/test_specs_set_gate_parity.py tests/test_specs_verbs.py tests/test_companion_record_owner_root.py:
    6 workers [79 items]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 79 passed in 11.16s ==============================

    (b) bare python3 -m pytest (exit 0):
    NOTE: 11966 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3981 passed, 1 skipped, 7 warnings in 29.06s

    (c) python3 -m tests.tools.pinscan --json (filtered to tests/test_companion_spec_evidence.py and tests/test_autoclose_runner.py):
    {"filtered_count": 0, "candidates": []}

    (d) aw check --agent (exit 0) and aw sanitize --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49},"evidence":["inventory","rules"],...}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12618,"findings":0,"evidence":["leak-scan"],"next":null}

    (e) git diff --cached --name-only before commit: (empty)
    aw commit 56bik-muh48 -m "fix(compspec): resolve companion spec roots and executed-IPD evidence (56bik-muh48)" -- agent_workflows/specs.py agent_workflows/status_set.py agent_workflows/autoclose.py tests/test_companion_spec_evidence.py tests/test_autoclose_runner.py:
    aw commit: committed 5 path(s): 7ca698fb43c7b1fe94e572f667f077f47eca8200
    git show --name-only --pretty=format: 7ca698fb43c7b1fe94e572f667f077f47eca8200:
    agent_workflows/autoclose.py
    agent_workflows/specs.py
    agent_workflows/status_set.py
    tests/test_autoclose_runner.py
    tests/test_companion_spec_evidence.py
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
- Declared scope fence (inspect with `aw show 56bik-muh48`): `agent_workflows/specs.py`, `agent_workflows/status_set.py`, `agent_workflows/autoclose.py`, `tests/test_companion_spec_evidence.py`, and `tests/test_autoclose_runner.py`, plus this plan. Do not expand scope casually; if execution genuinely requires an edit outside the fence, make the edit and justify it with `--scope-reason` (and acknowledge any declared-but-unmodified path with `--scope-ack`) during two-way scope reconciliation at finalize.
- Open questions: none blocking.
- Honesty rule: paste actual command output for every `V-*` item. Never claim that an unrun check passed. If any required test or check fails or cannot run, paste the observed output and mark that `V-*` item `failed` or `blocked`.
- Commit and push rule: inspect `git diff --cached --name-only` before committing and commit only this plan's changed files through `aw commit 56bik-muh48 -- <paths>`. Never push without explicit human instruction.
- Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), complete `E-01` through `E-05`, record all `V-01` through `V-05` evidence, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` reports conforming and every `V-*` reads `pass`, run `aw ipd finalize 56bik-muh48 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
