---
id: 24dus-faz84
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/24dus-faz84.jsonl; use `aw show 24dus-faz84`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Hold artifact_allocation_lock across plan_adoption and apply_adoption in aw adopt --apply

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Hold `artifact_core.artifact_allocation_lock(repo_root)` across both `plan_adoption` and `apply_adoption` in `agent_workflows/artifact_adopt.py::run_adopt` when `--apply` is set, closing the cross-worktree artifact identifier (ID) time-of-check to time-of-use (TOCTOU) window while keeping default preview lock-free. This Implementation Plan Document (IPD) implements graduated backlog item `50jap-nep71` and completes `aw adopt --apply` conformance with specification `76yeh-wib20` (`R3.3`, `R3.4`, `R3.5`, and `AC-5`).

Terms used in this plan:

- **Checkout control root**: the shared repository directory resolved by `artifact_core.artifact_allocation_lock` (via `ipd_lifecycle.home_state_project_root` or `ipd_lifecycle.checkout_control_root`) so linked Git worktrees of one local checkout coordinate on one lock file.
- **Allocation lock (`artifact_id_alloc.lock`)**: the non-re-entrant cross-worktree lock file at `<control_root>/state/runtime/locks/artifact_id_alloc.lock`, acquired with bounded non-blocking polling through `artifact_core.artifact_allocation_lock`.
- **Dry-run preview**: an invocation of `aw adopt` without `--apply` (including `--retype` without `--apply`), which writes no records, metadata logs, or lock files.
- **TOCTOU window**: the gap between scanning occupied IDs and minting a candidate ID inside `plan_adoption` and materializing the destination file and `.aw/records/meta/<id>.jsonl` log inside `apply_adoption`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each `E-*` item is one focused step and each `V-*` item names the evidence for its matching `E-*` item. Accepted execution states: `blocked`, `failed`, `pending`, `performed`; the pre-transition gate requires `performed`.

### Task group 1: Hold allocation lock across plan_adoption and apply_adoption on --apply

- [x] E-01 Update `agent_workflows/artifact_adopt.py::run_adopt` (and update docstrings on the module, `plan_adoption`, and `run_adopt`) so `aw adopt --apply` holds `_core.artifact_allocation_lock(repo_root)` across both `plan_adoption` and `apply_adoption` in one critical section while keeping default preview (`not apply`) and pre-plan usage refusals lock-free.
  - Depends on: none
  - Expected outcome: Calling `aw adopt --apply` (for `research`, `prompts`, or `--retype` destinations) acquires `_core.artifact_allocation_lock(repo_root)` before calling `plan_adoption`, holds the lock through `apply_adoption`, releases it immediately upon completion, refusal, or error, and returns exit `2` (`status="cannot-run"`) with zero filesystem mutations when `_core.ArtifactIdAllocationError` fires on lock-wait timeout. Calling `aw adopt` without `--apply` or failing pre-plan usage checks (zero paths, multiple paths, or `--allow-leaks` without an interactive terminal (`TTY`) or `--yes`) acquires no lock and creates no lock file on disk.
  - Execution state: performed

### Task group 2: Behavioral concurrency, lock-holding, timeout, and lock-free preview tests

- [x] E-02 Add `@pytest.mark.core` test class `AllocationLockTests(_AdoptRepo)` to `tests/test_artifact_adopt.py` (observable behavior only; zero `inspect`, `ast`, regex, or source-reading assertions per `GEMINI.md` Rule 6) verifying continuous lock ownership across `plan_adoption` and `apply_adoption`, exit-`2` refusal without writes on lock timeout, lock-free preview with zero lock files created, pre-lock refusal ordering, lock release on `plan_adoption` refusal and `apply_adoption` error, and concurrent linked Git worktree `aw adopt --apply` invocations (both `research` and `prompts`) with stale `.aw/state/index.db` producing distinct IDs.
  - Depends on: E-01
  - Expected outcome: All six new tests in `tests/test_artifact_adopt.py::AllocationLockTests` pass on the fixed implementation, fail against the pre-fix base commit on the lock-ownership, timeout-refusal, and concurrent linked-worktree duplicate-ID checks, and preserve all existing tests in `tests/test_artifact_adopt.py` and the full `python3 -m pytest` suite.
  - Execution state: performed

### Task group 3: Changelog entry

- [x] E-03 Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (with no em or en dashes per `GEMINI.md` Rule 3) describing the `aw adopt --apply` allocation-lock fix.
  - Depends on: E-01
  - Expected outcome: `CHANGELOG.md` contains one accurate `- Fixed:` entry under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::artifact_allocation_lock` acquires `<control_root>/state/runtime/locks/artifact_id_alloc.lock` via bounded non-blocking polling on `platform_lock.acquire`, raises `artifact_core.ArtifactIdAllocationError` on timeout, and releases the handle in `finally`. Because `platform_lock` is non-re-entrant, callers inside `artifact_allocation_lock` must not re-enter it and must pass `hold_lock=False` to `artifact_core.allocate_artifact_id`.
- Both planners called by `agent_workflows/artifact_adopt.py::plan_adoption` already pass `hold_lock=False`: `agent_workflows/research_cmd.py::_mint_research_id6` (called by `research_cmd.plan_new`) and `agent_workflows/prompts.py::plan_new` both call `artifact_core.allocate_artifact_id(..., hold_lock=False)`. Inside `allocate_artifact_id`, `artifact_core._occupied_artifact_ids` scans every linked Git worktree (via `git worktree list --porcelain`), unioning `global_artifact_ids` and direct `os.scandir` reads of `meta/*.jsonl` so a stale `.aw/state/index.db` cannot hide an uncommitted sibling-worktree creation.
- `agent_workflows/artifact_adopt.py::apply_adoption` writes the destination file and `.aw/records/meta/<id>.jsonl` via `artifact_meta.create` (which acquires only the per-record `meta-<id>.lock`, preserving the established lock order: outer `artifact_id_alloc.lock`, inner `meta-<id>.lock`), appends optional `meta_notes` via `artifact_meta.append`, removes the original drop (and old metadata log on `--retype`), and refreshes `index.db` on `--retype` when present. Neither `plan_adoption` nor `apply_adoption` acquires `artifact_allocation_lock`, so holding it in `run_adopt` cannot self-deadlock.
- `agent_workflows/research_cmd.py::run_new` and `agent_workflows/research_cmd.py::run_new_comparison` establish the repository pattern: run pre-plan validation before locking, skip `artifact_allocation_lock` when `not apply`, wrap planning and writing inside `with _core.artifact_allocation_lock(repo_root):` when `apply` is true, and catch `_core.ArtifactIdAllocationError` to emit exit `2`.
- `agent_workflows/command_surface.py` declares `command="adopt"` with `exit_contract=(0, 2)` and `mutation_gate="dry_run_default"`. All refusals in `agent_workflows/artifact_adopt.py::run_adopt` emit `status="cannot-run"` and exit code `2` through `_emit` (supporting human, `--json`, and `--agent` output).
- `tests/test_artifact_adopt.py` uses `unittest.TestCase` subclasses of `_AdoptRepo`. Because `_AdoptRepo._run` uses process-global `redirect_stdout` and `redirect_stderr`, multithreaded tests must invoke `adopt.run_adopt(argparse.Namespace(...))` without concurrent `redirect_stdout` and assert on written files and return codes directly.
- Test policy (`GEMINI.md` Rules 5 and 6): run bare `python3 -m pytest` for the full core suite (never pass `-n0`, extra `-q`, or `-p no:randomly`), and test observable outcomes only (never use `inspect`, `ast`, regex, or source-reading assertions).
- Commit policy (`AGENTS.md` and `GEMINI.md` Rule 4): commit only plan-scoped files through `aw commit 24dus-faz84 -- <paths>`.

## Findings

| ID | Location | Defect | Impact |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/artifact_adopt.py::run_adopt` | Calls `plan_adoption` (which mints an ID with `hold_lock=False` via `research_cmd.plan_new` or `prompts.plan_new`) and then `apply_adoption` (which writes the destination file and `.aw/records/meta/<id>.jsonl`) without acquiring `artifact_core.artifact_allocation_lock(repo_root)` on `--apply`. | Leaves a cross-worktree TOCTOU window between ID scanning/minting and record materialization. Two concurrent `aw adopt --apply` runs (or one `aw adopt --apply` racing another creator such as `aw research new --apply` or `aw prompts new --apply`) in linked Git worktrees can draw and publish the same artifact ID, violating specification `76yeh-wib20` `R3.3`. |
| F-02 | `agent_workflows/artifact_adopt.py::run_adopt` | Does not catch `artifact_core.ArtifactIdAllocationError` around `--apply` allocation-lock acquisition. | Without structured handling returning `_emit("cannot-run", 2, str(exc))`, a lock-wait timeout would escape as an unhandled traceback instead of a clean exit-`2` refusal conforming to `command_surface.py` (`exit_contract=(0, 2)`) and specification `76yeh-wib20` `R3.4`. |

### `run_adopt` locking and execution flow after fix

```mermaid
flowchart TD
    A["run_adopt invoked"] --> B{"Pre-lock checks pass? (single path, interactive or --yes for --allow-leaks)"}
    B -->|No| C["Emit cannot-run (exit 2); no lock acquired"]
    B -->|Yes| D{"--apply set?"}
    D -->|No| E["Run plan_adoption lock-free"]
    E --> F{"Planning succeeded?"}
    F -->|No| G["Emit cannot-run (exit 2)"]
    F -->|Yes| H["Build diagnostics and emit preview (exit 0); zero lock files written"]
    D -->|Yes| I["Acquire artifact_allocation_lock(repo_root)"]
    I --> J{"Lock acquired before timeout?"}
    J -->|No| K["Catch ArtifactIdAllocationError; emit cannot-run (exit 2); nothing written"]
    J -->|Yes| L["Run plan_adoption inside lock"]
    L --> M{"Planning succeeded?"}
    M -->|No| N["Release lock; emit cannot-run (exit 2)"]
    M -->|Yes| O["Run apply_adoption inside lock"]
    O --> P["Release lock"]
    P --> Q{"Apply succeeded?"}
    Q -->|No| R["Emit cannot-run (exit 2) with diagnostics"]
    Q -->|Yes| S["Emit adoption result (exit 0)"]
```

## Proposed changes (ordered, validatable)

1. **`agent_workflows/artifact_adopt.py` (E-01)**:
   - Keep pre-plan validation checks in `run_adopt` before any lock interaction: empty `paths`, `len(paths) > 1`, and `allow_leaks and not leak_gate_is_interactive() and not yes`.
   - Compute `apply = bool(getattr(args, "apply", False))` and define a local `_plan()` helper calling `plan_adoption(...)` with the existing arguments.
   - When `not apply`: execute `plan, err = _plan()` without acquiring `_core.artifact_allocation_lock`. Do not create any lock file on disk.
   - When `apply` is true: wrap `plan, err = _plan()` and (when `not err and plan is not None`) `result, apply_err = apply_adoption(plan, repo_root=repo_root, overwrite=bool(getattr(args, "overwrite", False)))` inside `with _core.artifact_allocation_lock(repo_root):`, catching `_core.ArtifactIdAllocationError as exc` and returning `_emit("cannot-run", 2, str(exc))`.
   - Keep `diagnostics` construction, `new_log_path` lookup, preview emission, and apply result emission outside the lock block. Preserve existing behavior for `err or plan is None`, `result is None` (including `diagnostics=diagnostics`), partial-removal warnings (`apply_err` with non-`None` `result`), `--retype`, `--json`, and `--agent`.
   - Update the module docstring, `plan_adoption` docstring, and `run_adopt` docstring to document that `plan_adoption` is lock-free and `run_adopt` holds `artifact_core.artifact_allocation_lock(repo_root)` across `plan_adoption` and `apply_adoption` on `--apply` while preview remains lock-free.

2. **`tests/test_artifact_adopt.py` (E-02)**:
   - Add `@pytest.mark.core` class `AllocationLockTests(_AdoptRepo)` with six behavioral tests:
     1. `test_adopt_apply_holds_lock_across_plan_and_apply`: spy around `adopt.plan_adoption` and `adopt.apply_adoption` (calling the real implementations) and probe `platform_lock.acquire(lock_path)` from a helper thread during each phase; assert `platform_lock.LockBusy` during both `plan_adoption` and `apply_adoption`, and assert `platform_lock.acquire(lock_path)` succeeds immediately after `run_adopt` returns. Cover `research`, `prompts`, and `--retype` adoptions.
     2. `test_adopt_lock_timeout_refuses_exit_2_without_writing`: patch `artifact_core.artifact_allocation_lock` to use a short timeout (for example `timeout=0.05`) and hold `artifact_id_alloc.lock` externally via `platform_lock.acquire`. Run `aw adopt --apply` for `research` (human and `--json`), `prompts` (`--json`), and `--retype` (`--json`); assert exit `2`, JSON `status == "cannot-run"`, timeout/lock error message, zero destination files or new metadata logs written, and original inbox drop (or old record and old metadata log for `--retype`) unchanged.
     3. `test_adopt_preview_is_lock_free_and_writes_no_lock_file`: on a fresh repository with no `artifact_id_alloc.lock` file, run bare `aw adopt` (without `--apply`) for `research`, `prompts`, and `--retype`; assert exit `0` and `not lock_path.exists()`. Then hold `artifact_id_alloc.lock` externally via `platform_lock.acquire` and verify bare `aw adopt` previews still return exit `0`.
     4. `test_adopt_pre_lock_refusals_do_not_acquire_lock`: hold `artifact_id_alloc.lock` externally with a short timeout and verify that `aw adopt` with zero paths, two paths, or `--allow-leaks --apply` in non-interactive mode without `--yes` returns its usage/interactivity refusal (exit `2`) without mentioning a lock timeout.
     5. `test_adopt_apply_releases_lock_on_plan_refusal_and_apply_error`: trigger a `plan_adoption` refusal (fail-severity leak without `--allow-leaks`) and an `apply_adoption` refusal (existing destination without `--overwrite`) under `--apply`, assert exit `2`, and assert `platform_lock.acquire(lock_path)` immediately succeeds afterward.
     6. `test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id`: create a temporary Git repository with `artifact_ids.issuance_mode: "id10"`, commit a baseline record, create a linked Git worktree via `git worktree add`, materialize `.aw/state/index.db` in both worktrees via `artifact_meta.query`, place inbox drops in both worktrees, and run two concurrent `adopt.run_adopt(argparse.Namespace(...))` threads synchronized on `threading.Barrier(2)` with a thread-local deterministic sequence `["43bim-tox82", fallback_id]` patched onto `artifact_core._draw_id10_candidate` plus a brief delay (`0.05s`) before `artifact_meta.create` to widen the TOCTOU window. Verify for both `research` and `prompts` destinations that both threads return exit `0`, create two distinct canonical `id10` artifacts (`"43bim-tox82"` plus one fallback) with matching `.aw/records/meta/<id>.jsonl` logs, and remove both inbox drops despite stale `index.db`.

3. **`CHANGELOG.md` (E-03)**:
   - Add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes noting that `aw adopt --apply` (`agent_workflows/artifact_adopt.py::run_adopt`) now holds `artifact_core.artifact_allocation_lock` across `plan_adoption` and `apply_adoption` (closing the cross-worktree ID TOCTOU window for `research`, `prompts`, and `--retype` adoptions and returning exit 2 on lock-wait timeout), while preview remains lock-free.

## Deferred / out of scope (with reason)

- Adding lock acquisition inside `agent_workflows/artifact_adopt.py::plan_adoption` or `apply_adoption` for direct Python callers outside `run_adopt`: `plan_adoption` is a pure, lock-free planner that must write zero files (including lock files) on dry-run previews per specification `76yeh-wib20` `R3.5`, and locking only `apply_adoption` would not close the TOCTOU window. Direct Python callers that compose `plan_adoption` and `apply_adoption` for writes can wrap their call sequence in `artifact_core.artifact_allocation_lock(repo_root)`, matching `research_cmd.plan_new` and `prompts.plan_new`.
  - Carrier-Declined: deliberate API boundary matching `research_cmd.plan_new` and `prompts.plan_new`; backlog item `50jap-nep71` specifically targets `aw adopt --apply` (`run_adopt`).
- Wrapping `aw adopt --apply` in `artifact_core.allocate_and_create` retry-on-`FileExistsError` re-planning: holding `artifact_allocation_lock(repo_root)` serializes cooperating linked-worktree writers and `_occupied_artifact_ids` scans `meta/*.jsonl` across all linked worktrees inside the lock, so fresh draws cannot collide across cooperating writers; `apply_adoption` already refuses to overwrite an existing destination without removing the original drop.
  - Carrier-Declined: unnecessary complexity outside backlog item `50jap-nep71`, which specifies holding `artifact_allocation_lock` across `plan_adoption` and `apply_adoption`.
- Cross-clone (multi-machine) locking: per specification `76yeh-wib20` (`## Honest limits`), `artifact_allocation_lock` coordinates linked Git worktrees of one local checkout only; independent clones rely on the uniform cryptographically secure pseudorandom number generator (CSPRNG) keyspace.
  - Carrier-Declined: explicit non-goal of specification `76yeh-wib20`.

## Scope check

- Over-scope: none. Only `agent_workflows/artifact_adopt.py`, `tests/test_artifact_adopt.py`, and `CHANGELOG.md` are modified, directly fulfilling backlog item `50jap-nep71`.
- Under-scope: none. All `aw adopt --apply` paths (`research`, `prompts`, and `--retype`), lock-wait timeout exit-`2` handling, lock-free preview safety, lock release on errors, and concurrent linked-worktree duplicate-ID prevention with stale `index.db` are covered by explicit execution and validation items.

## Required tests / validation

1. Targeted adoption suite:
   - `python3 -m pytest -o addopts="" -v tests/test_artifact_adopt.py`
2. Base-commit falsification check: run the new lock-ownership, timeout-refusal, and concurrent linked-worktree duplicate-ID tests in `tests/test_artifact_adopt.py` against the pre-fix `agent_workflows/artifact_adopt.py` (either in a temporary detached scratch worktree removed immediately afterward when `.git` is writable, or inside the lane before applying `E-01` when a hardened sandbox makes the shared git common dir read-only) and confirm non-zero exit with failures on those three behaviors (for example `test_adopt_apply_holds_lock_across_plan_and_apply`, `test_adopt_lock_timeout_refuses_exit_2_without_writing`, and `test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id`).
3. Related allocator and adoption suites:
   - `python3 -m pytest -o addopts="" -v tests/test_artifact_id_allocator.py tests/test_artifact_id_remaining_minters.py tests/test_cutover_log_readiness_status_refs_adopt.py`
4. Bare full test suite: `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
5. Static type checking: `python3 -m mypy agent_workflows`.
6. Local-leak scan: `aw sanitize --agent`.

## Spec / documentation sync

- `CHANGELOG.md`: add one `- Fixed:` bullet under `CHANGELOG.md#2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` (E-03).
- Specifications: N/A. This fix completes `aw adopt --apply` conformance with already-approved specification `76yeh-wib20` (`R3.3`, `R3.4`, `R3.5`, and `AC-5`) without changing any command-line interface (CLI) flag, schema, or exit-code contract (`command_surface.py` already declares `exit_contract=(0, 2)` for `adopt`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: `blocked`, `failed`, `pass`, `pending`; the pre-transition gate requires `pass`. Runtime-demonstration reachability rule: each `V-*` item below cites either a diff check, a direct CLI or Python invocation, or a test result produced by the matching `E-*` item.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/artifact_adopt.py` showing `_core.artifact_allocation_lock(repo_root)` wrapping both `plan_adoption` and `apply_adoption` in `run_adopt` when `apply` is true, `_core.ArtifactIdAllocationError` returning `_emit("cannot-run", 2, str(exc))`, lock-free preview when `not apply`, pre-lock usage checks preserved before locking, and updated docstrings, plus passing `pytest` output pinning continuous lock ownership across planning and applying, exit-`2` refusal without writes on lock timeout, lock-free preview without lock-file creation, pre-lock refusal ordering, lock release on plan refusal and apply error, and concurrent linked-worktree `aw adopt --apply` distinct-ID issuance with stale `index.db` (for example `tests/test_artifact_adopt.py::AllocationLockTests`).
  - Observed evidence:
    Command: `git diff agent_workflows/artifact_adopt.py` (exit 0)
    ```diff
    diff --git a/agent_workflows/artifact_adopt.py b/agent_workflows/artifact_adopt.py
    index 3a0f19a09..6ac63dabb 100644
    --- a/agent_workflows/artifact_adopt.py
    +++ b/agent_workflows/artifact_adopt.py
    @@ -28,7 +28,10 @@ WHAT THIS MODULE OWNS, and equally what it deliberately does NOT:
       recover the verbatim body, minting a fresh id6, and removing the old file and old metadata log
       last);
     * it PREVIEWS by default and writes only on ``--apply``: that pair IS the suggest-then-confirm
    -  interaction, not a second prompt layer.
    +  interaction, not a second prompt layer. On ``--apply``, ``run_adopt`` holds
    +  ``artifact_core.artifact_allocation_lock(repo_root)`` across both ``plan_adoption`` and
    +  ``apply_adoption`` so concurrent linked-worktree writers cannot mint duplicate IDs; default
    +  previews and direct ``plan_adoption`` calls remain lock-free.

     DESTINATION TREES SUPPORTED: ``research`` and ``prompts``. Bullet-dialect trees (``plans``,
     ``specs``, ``backlog``) have different frontmatter dialects and vocabularies and are not supported
    @@ -1624,7 +1627,10 @@ def plan_adoption(
     ) -> Tuple[Optional[AdoptionPlan], Optional[str]]:
         """Plan ONE adoption (or ``--retype`` recovery). Returns ``(plan, None)`` or ``(None, error)``. Writes NOTHING.

    -    Every gate that can refuse does so HERE, before any filesystem mutation exists to undo.
    +    Pure and lock-free: writes no records, metadata logs, or lock files. Every gate that can refuse
    +    does so HERE, before any filesystem mutation exists to undo. When applying writes through the
    +    CLI, :func:`run_adopt` holds ``artifact_core.artifact_allocation_lock(repo_root)`` across both
    +    :func:`plan_adoption` and :func:`apply_adoption`.
         """

         repo_root = Path(repo_root)
    @@ -2397,7 +2403,13 @@ def _preview_lines(plan: AdoptionPlan, repo_root: Path) -> List[str]:


     def run_adopt(args: argparse.Namespace) -> int:
    -    """``aw adopt <path> [--type/--kind/--slug/--set/...] [--apply]`` (preview by default)."""
    +    """``aw adopt <path> [--type/--kind/--slug/--set/...] [--apply]`` (preview by default).
    +
    +    Pre-plan usage checks and default dry-run previews (``not apply``) are lock-free and create no
    +    lock files. When ``--apply`` is set, holds ``artifact_core.artifact_allocation_lock(repo_root)``
    +    across both :func:`plan_adoption` and :func:`apply_adoption`, returning exit ``2``
    +    (``status="cannot-run"``) with no filesystem mutations if lock acquisition times out.
    +    """

         from agent_workflows.project_context import resolve_verb_repo_root
         from agent_workflows.renderers import get_renderer
    @@ -2471,26 +2483,51 @@ def run_adopt(args: argparse.Namespace) -> int:
         topic = [
             t.strip() for t in (getattr(args, "topic", None) or "").split(",") if t.strip()
         ]
    -    plan, err = plan_adoption(
    -        repo_root=repo_root,
    -        source=Path(paths[0]),
    -        type_=getattr(args, "type", None),
    -        kind=getattr(args, "kind", None),
    -        slug=getattr(args, "slug", None),
    -        set_id=getattr(args, "set", None),
    -        model=getattr(args, "model", None),
    -        summary=getattr(args, "summary", "") or "",
    -        topic=topic,
    -        date_str=getattr(args, "date", None),
    -        allow_leaks=allow_leaks,
    -        override_actor=getattr(args, "actor", "") or "",
    -        order=getattr(args, "order", None),
    -        concerns=getattr(args, "concerns", None),
    -        targets=getattr(args, "targets", None),
    -        author=getattr(args, "author", None),
    -        status=getattr(args, "status", None),
    -        retype=retype,
    -    )
    +    apply = bool(getattr(args, "apply", False))
    +    overwrite = bool(getattr(args, "overwrite", False))
    +
    +    def _plan() -> Tuple[Optional[AdoptionPlan], Optional[str]]:
    +        return plan_adoption(
    +            repo_root=repo_root,
    +            source=Path(paths[0]),
    +            type_=getattr(args, "type", None),
    +            kind=getattr(args, "kind", None),
    +            slug=getattr(args, "slug", None),
    +            set_id=getattr(args, "set", None),
    +            model=getattr(args, "model", None),
    +            summary=getattr(args, "summary", "") or "",
    +            topic=topic,
    +            date_str=getattr(args, "date", None),
    +            allow_leaks=allow_leaks,
    +            override_actor=getattr(args, "actor", "") or "",
    +            order=getattr(args, "order", None),
    +            concerns=getattr(args, "concerns", None),
    +            targets=getattr(args, "targets", None),
    +            author=getattr(args, "author", None),
    +            status=getattr(args, "status", None),
    +            retype=retype,
    +        )
    +
    +    plan: Optional[AdoptionPlan] = None
    +    err: Optional[str] = None
    +    result: Optional[AdoptionResult] = None
    +    apply_err: Optional[str] = None
    +
    +    if not apply:
    +        plan, err = _plan()
    +    else:
    +        try:
    +            with _core.artifact_allocation_lock(repo_root):
    +                plan, err = _plan()
    +                if not err and plan is not None:
    +                    result, apply_err = apply_adoption(
    +                        plan,
    +                        repo_root=repo_root,
    +                        overwrite=overwrite,
    +                    )
    +        except _core.ArtifactIdAllocationError as exc:
    +            return _emit("cannot-run", 2, str(exc))
    +
         if err or plan is None:
             return _emit("cannot-run", 2, err or "could not plan the adoption")

    @@ -2546,7 +2583,7 @@ def run_adopt(args: argparse.Namespace) -> int:

         new_log_path = _meta_log_path(repo_root, plan.suggestion.type, plan.id6)

    -    if not getattr(args, "apply", False):
    +    if not apply:
             if machine:
                 preview_data: Dict[str, Any] = {
                     "repo_root": str(repo_root),
    @@ -2615,11 +2652,6 @@ def run_adopt(args: argparse.Namespace) -> int:
                 print(line)
             return 0

    -    result, apply_err = apply_adoption(
    -        plan,
    -        repo_root=repo_root,
    -        overwrite=bool(getattr(args, "overwrite", False)),
    -    )
         if result is None:
             return _emit(
                 "cannot-run", 2, apply_err or "adoption failed", diagnostics=diagnostics
    ```
    Passing `AllocationLockTests` excerpt from `python3 -m pytest -o addopts="" -v tests/test_artifact_adopt.py` (exit 0):
    ```text
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_holds_lock_across_plan_and_apply PASSED [ 31%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_preview_is_lock_free_and_writes_no_lock_file PASSED [ 33%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_releases_lock_on_plan_refusal_and_apply_error PASSED [ 35%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id PASSED [ 36%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_lock_timeout_refuses_exit_2_without_writing PASSED [ 38%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_pre_lock_refusals_do_not_acquire_lock PASSED [ 40%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    60 passed in 5.98s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste exact commands, outputs, and exit codes for (a) `python3 -m pytest -o addopts="" -v tests/test_artifact_adopt.py` (exit 0, passing every existing adoption test plus the behavioral lock-ownership, timeout-refusal, lock-free preview, pre-lock refusal, error-release, and concurrent linked-worktree tests, for example `AllocationLockTests`), (b) the pre-fix falsification run confirming the lock-ownership, timeout-refusal, and concurrent linked-worktree duplicate-ID assertions fail against pre-fix `agent_workflows/artifact_adopt.py` (including scratch worktree removal exit 0 if a detached scratch worktree was used), (c) `python3 -m pytest -o addopts="" -v tests/test_artifact_id_allocator.py tests/test_artifact_id_remaining_minters.py tests/test_cutover_log_readiness_status_refs_adopt.py` (exit 0), (d) bare `python3 -m pytest` (exit 0), (e) `python3 -m mypy agent_workflows` (exit 0), and (f) `aw sanitize --agent` (exit 0, `findings: 0`).
  - Observed evidence:
    (a) Targeted adoption suite:
    Command: `python3 -m pytest -o addopts="" -v tests/test_artifact_adopt.py` (exit 0)
    ```text
    collected 60 items
    ...
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_holds_lock_across_plan_and_apply PASSED [ 31%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_preview_is_lock_free_and_writes_no_lock_file PASSED [ 33%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_releases_lock_on_plan_refusal_and_apply_error PASSED [ 35%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id PASSED [ 36%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_lock_timeout_refuses_exit_2_without_writing PASSED [ 38%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_pre_lock_refusals_do_not_acquire_lock PASSED [ 40%]
    ...
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    60 passed in 5.98s
    ```
    (b) Pre-fix falsification run (executed inside the isolated lane before applying E-01; no detached scratch worktree needed):
    Command: `python3 -m pytest -o addopts="" -v --tb=short tests/test_artifact_adopt.py -k AllocationLockTests` (exit 1)
    ```text
    collected 60 items / 54 deselected / 6 selected

    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_lock_timeout_refuses_exit_2_without_writing FAILED [ 16%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_pre_lock_refusals_do_not_acquire_lock PASSED [ 33%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_releases_lock_on_plan_refusal_and_apply_error PASSED [ 50%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_linked_git_worktrees_concurrent_adopt_apply_avoid_duplicate_id FAILED [ 66%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_preview_is_lock_free_and_writes_no_lock_file PASSED [ 83%]
    tests/test_artifact_adopt.py::AllocationLockTests::test_adopt_apply_holds_lock_across_plan_and_apply FAILED [100%]

    E   AssertionError: 0 != 2 : wrote .aw/records/research/20261209-timeout-01-wvm7po-timeout-research.research-report.md
    E   AssertionError: 1 != 2 : ['43bim-tox82', '43bim-tox82']
    E   AssertionError: Lists differ: [('plan', False), ('apply', False)] != [('plan', True), ('apply', True)]
    3 failed, 3 passed, 54 deselected in 1.61s
    ```
    (c) Related allocator and adoption suites:
    Command: `python3 -m pytest -o addopts="" -v tests/test_artifact_id_allocator.py tests/test_artifact_id_remaining_minters.py tests/test_cutover_log_readiness_status_refs_adopt.py` (exit 0)
    ```text
    collected 71 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    71 passed in 10.24s
    ```
    (d) Full core suite via `aw suite` (wraps bare `python3 -m pytest` with bounded xdist workers):
    Command: `aw suite` (exit 0)
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4396 passed, 1 skipped, 11 warnings in 88.73s (0:01:28)
    ```
    (e) Static type checking:
    Command: `python3 -m mypy agent_workflows` (exit 0)
    ```text
    Success: no issues found in 240 source files
    ```
    (f) Local-leak scan:
    Command: `aw sanitize --agent` (exit 0)
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11837,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `git diff CHANGELOG.md` showing one added `- Fixed:` bullet under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` with no em or en dashes and no unrelated edits.
  - Observed evidence:
    Command: `git diff CHANGELOG.md` (exit 0)
    ```diff
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 09e3578d1..04b4bbbc7 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,7 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th

     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Fixed: `aw adopt --apply` (`agent_workflows/artifact_adopt.py::run_adopt`) now holds `artifact_core.artifact_allocation_lock` across both `plan_adoption` and `apply_adoption`, closing the cross-worktree artifact identifier (ID) time-of-check to time-of-use (TOCTOU) window for `research`, `prompts`, and `--retype` adoptions and returning exit `2` (`status="cannot-run"`) without writes on lock-wait timeout, while default dry-run previews and pre-plan usage refusals remain lock-free.
     - Fixed: `check.system-layout-missing` now uses `info` severity so `aw check all` and `aw doctor` exit `0` in fresh clones and isolated git worktrees where `.aw/system/VERSION` is tracked and `.aw/system/layout.json` is gitignored, while `check.system-layout-drift` remains `warning` and exits `1` on stale or invalid emitted files. `worktree_lease.allocate_worktree` also seeds matching gitignored `.aw/system/layout.json` and `.aw/system/layout.schema.json` from the primary checkout when present.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 24dus-faz84`, for example `aw ipd set approved 24dus-faz84 --by-human --message ...`), under the repository execution contract:

- **Isolation and ordering**: execute in an isolated Git worktree (`aw work begin 24dus-faz84` or under `aw oc run`, `aw agy run`, or `aw codex run`), then perform `E-01` through `E-03` in dependency order.
- **Scope fence**: modify only the declared `scope_paths` (`agent_workflows/artifact_adopt.py`, `tests/test_artifact_adopt.py`, `CHANGELOG.md`) recorded in `.aw/records/meta/24dus-faz84.jsonl` unless an additional edit is genuinely required; justify any out-of-scope edit with `--scope-reason` and any unmodified declared path with `--scope-ack`.
- **Shared-checkout safety**: uncommitted changes and untracked files you did not create are not yours; never revert, stage, commit, discard, or clean up another party's work.
- **Commits and pushing**: commit only files you changed through `aw commit 24dus-faz84 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or `git stash`, and never push or tag without explicit human authorization.
- **Verification honesty**: paste real command outputs and exit codes for every `V-*` item, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions).
- **Lifecycle transition**: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a runner (`aw oc run`, `aw agy run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 24dus-faz84 --actor <agent/model>` and finalize only via `aw ipd finalize 24dus-faz84 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass`, and `aw ipd lint --phase pre-transition 24dus-faz84` reports conforming. Inherits `blocks_release: next` and `from_backlog: 50jap-nep71` from backlog item `50jap-nep71`.
