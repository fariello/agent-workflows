# IPD: Fix cutover code patch defects in artifact_meta, runner_shared, doctor, and placement_switch

- Date: 2026-11-28
- Kind: child
- Concern: Four verified defects inside `.aw/system/cutover/metastore-code.cutover.patch` (or its interaction with `.aw/system/cutover/metastore-docs.cutover.patch`) surfaced during the full three-tier test census in capstone plan `x1mmdp` (run `run-20261128T034644Z-479405`). First, backlog item `ysg51c` reports a `mypy` `[no-redef]` error on `cur_abs` in `agent_workflows/artifact_meta.py::append`, failing `tests/test_typecheck_gate.py`. Second, backlog item `xozued` reports that `agent_workflows/runner_shared.py::spec_impacts_for_queue` reads only Markdown mirror text instead of log-stored `scope_paths`, dropping pre-run spec-impact announcements on post-cutover plans. Third, backlog item `tceuo7` reports that `agent_workflows/doctor.py::_map_aw_to_legacy` omits the `.aw/records/prompts/pending/` mapping exposed by the documentation patch's `prompts-README.md` on `--keep-legacy` installs. Fourth, backlog item `do9t8w` reports that `agent_workflows/placement_switch.py::retire_footprint` leaves `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` tracked when relocating a target repository to home, breaking three placement-switch tests. Under the maintainer's Option 3 decision on `x1mmdp` open question `OQ-02`, these four defects are fixed first ahead of the missed-core test batches (`pxg4li` and `rvwuqc`), the unmarked-tier triage (`goesob`), and capstone plan `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/0lt393/scratch` with both cutover patches applied, sequenced after executed test-conversion plan `x3mig6` (Order 313) and ahead of missed-core batch plan `pxg4li` (Order 326). Fix all four defects inside `.aw/system/cutover/metastore-code.cutover.patch` while leaving `.aw/system/cutover/metastore-docs.cutover.patch` unchanged: (1) for backlog item `ysg51c`, declare `cur_abs: Optional[Path] = None` once before `if dry_run:` (or use a distinct local name in the `dry_run` branch) in `agent_workflows/artifact_meta.py::append`; (2) for backlog item `xozued`, make `agent_workflows/runner_shared.py::spec_impacts_for_queue` reuse `agent_workflows/runner_shared.py::_read_state_for_path` inside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()` and extract `.spec.md` entries from `state.fields.get("scope_paths")` through `agent_workflows/runner_shared.py::declared_spec_paths` (accepting an optional `state` keyword argument) with legacy text fallback and fail-soft skipping on missing or unreadable items; (3) for backlog item `tceuo7`, add the exact-match entry `".aw/records/prompts/pending/": ".agents/prompts/pending/"` to `agent_workflows/doctor.py::_map_aw_to_legacy`; and (4) for backlog item `do9t8w`, extend `agent_workflows/placement_switch.py::retire_footprint` for `side == "target"` (before empty `.aw/` pruning) to check `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` against their UTF-8 template bytes, honoring `preserve_set`, removing unedited copies via `engine._uninstall_remove` with `changed_out` and `actions` updates, and preserving user-edited copies with `PRESERVED` action messages. Add core behavioral regression tests in `tests/test_cutover_log_defects_four.py`, pass the five existing regression modules plus `mypy` and `ruff`, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Scope-Exceeded: .aw/records/backlog/open/20261128-metastore-01-1aoth6-cutover-spec-edit-summary-log-aware.backlog.md (defect-report backlog carrier 1aoth6 filed per runner prompt auto-reconciled by aw agy run)
- Item-Dependencies: executed:x3mig6
- Status: executed
- Review-Depth: complex
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: bug
- Priority: high
- From-Backlog: ysg51c
- Blocks-Release: next
- Set: metastore
- Order: 325
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 0lt393

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: 0lt393 verified (set metastore, attempt 1). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261128-metastore-01-1aoth6-cutover-spec-edit-summary-log-aware.backlog.md: defect-report backlog carrier 1aoth6 filed per runner prompt (auto-reconciled by aw agy run)]
- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (ysg51c, xozued, tceuo7, do9t8w)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (carriers ysg51c, xozued, tceuo7, do9t8w).

## Goal

Eliminate all four verified production and documentation-patch interaction defects (backlog items `ysg51c`, `xozued`, `tceuo7`, and `do9t8w`) inside `.aw/system/cutover/metastore-code.cutover.patch`. After this plan executes, static typechecking, log-backed pre-run spec-impact detection, legacy-layout doctor checks, and target-to-home placement relocation all pass on the post-cutover tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/0lt393/scratch HEAD`. Inside `.aw/state/0lt393/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/0lt393/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: performed

### Task group 2: fix the four defects (scratch worktree only)

- [x] E-02 Fix backlog items `ysg51c` and `xozued` inside `.aw/state/0lt393/scratch`:
  1. In `agent_workflows/artifact_meta.py::append`, eliminate the `mypy` `[no-redef]` error on `cur_abs` by declaring `cur_abs: Optional[Path] = None` once before the `if dry_run:` branch (or using a distinct local variable name in the `dry_run` branch) while keeping runtime behavior identical on both dry-run and non-dry-run paths.
  2. In `agent_workflows/runner_shared.py::declared_spec_paths` and `agent_workflows/runner_shared.py::spec_impacts_for_queue`, make pre-run spec-impact collection log-aware using the existing canonical reader:
     - Extend `declared_spec_paths(text: str = "", *, state: Any = None) -> list[str]` (preserving the single-argument `declared_spec_paths(text)` contract) so that when `state` is supplied it reads `(getattr(state, "fields", None) or {}).get("scope_paths")` instead of calling `artifact_meta.read_text(text, record_type="ipd")`. Keep the exact `.spec.md` type-facet filter (`p and p.lower() not in ("grandfathered", "none") and p.endswith(".spec.md")`) without restricting by directory prefix, so relocated records trees and test paths such as `x/one.spec.md` continue to match.
     - In `spec_impacts_for_queue(repo, queue)`, wrap the queue loop in `with _meta.scan_once(), _meta.ephemeral_if_uninitialized():` (avoiding untracked `.aw/state/index.db` creation on uninitialized repositories). For each queue item with a path, resolve `p` against `repo`, call `_read_state_for_path(repo, p, record_type="ipd", id6=item.get("id6"))` (which handles both home-placed repositories via `resolve_project_context` and local `.aw/records/meta` via `_meta_context_for_repo`, falls back to legacy text parsing when no companion log exists, and returns `(None, None)` on missing or unreadable files), and collect `specs = declared_spec_paths("", state=st)`. Preserve fail-soft skipping on missing, unreadable, or pathless queue items and omit items with empty `specs`.
  - Depends on: E-01
  - Expected outcome: `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` reports zero errors; `spec_impacts_for_queue` returns declared `.spec.md` impacts for both log-backed and legacy-text plans (including non-default spec directories) without creating `.aw/state/index.db` on uninitialized repos, while skipping missing, unreadable, or pathless queue entries.
  - Execution state: performed

- [x] E-03 Fix backlog items `tceuo7` and `do9t8w` inside `.aw/state/0lt393/scratch`:
  1. In `agent_workflows/doctor.py::_map_aw_to_legacy`, add the exact-match dictionary entry `".aw/records/prompts/pending/": ".agents/prompts/pending/"` to `m` (keeping `_map_aw_to_legacy` as an exact-match `m.get(tok)` lookup) so `--keep-legacy` installs resolve the backticked `.aw/records/prompts/pending/` path introduced by `.aw/system/cutover/metastore-docs.cutover.patch` in `prompts-README.md` with zero `doctor.dangling-doc-reference` findings. Leave `.aw/system/cutover/metastore-docs.cutover.patch` untouched.
  2. In `agent_workflows/placement_switch.py::retire_footprint` (for `side == "target"`, before Step 4 empty `.aw/` pruning), add a quickstart template-retirement step matching the existing `.aw/inbox/README.md` and `.aw/workflow-artifacts/README.md` policy: for each `(rel_path, expected_bytes)` in `((engine.AGENT_QUICKSTART_PATH, engine._AGENT_QUICKSTART_TEMPLATE.encode("utf-8")), (engine.QUICKSTART_PATH, engine._QUICKSTART_TEMPLATE.encode("utf-8")))`, if `not engine._is_preserved(rel_path, preserve_set)` and `(repo / rel_path).is_file()`, compare `(repo / rel_path).read_bytes()` against `expected_bytes`. When the bytes match, remove the file via `engine._uninstall_remove(repo, rel_path, use_git)`, append `rel_path` to `changed_out` when `changed_out is not None`, and append `f"removed {rel_path}"` to `actions`. When the bytes differ, leave the file untouched and append `f"PRESERVED {rel_path} (you edited it; left in place)"` to `actions`.
  - Depends on: E-02
  - Expected outcome: `--keep-legacy` fresh installs pass `doctor` with zero dangling doc references; target-to-home placement relocation removes tracked and untracked unmodified `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` via `engine._uninstall_remove` (updating `changed_out` and `actions`), honors `preserve_set`, and preserves user-edited quickstart files with `PRESERVED` action reports.
  - Execution state: performed

- [x] E-04 Add focused behavioral regression tests in `tests/test_cutover_log_defects_four.py` (marked `pytestmark = pytest.mark.core`) inside `.aw/state/0lt393/scratch` covering all four fixes:
  1. `artifact_meta.append` (`ysg51c`): exercise both `dry_run=True` preview and live `dry_run=False` append on a `RecordBuilder` plan, asserting preview text without disk mutation on `dry_run=True` and updated mirror plus persisted log event on `dry_run=False`.
  2. `runner_shared.spec_impacts_for_queue` (`xozued`): exercise log-backed plans built via `RecordBuilder` declaring both `.aw/records/specs/.../*.spec.md` and non-default-directory `x/one.spec.md` paths, code-only plans omitted from output, relative and absolute paths, missing or pathless items skipped fail-soft, and no `.aw/state/index.db` created on an uninitialized repo.
  3. `doctor._map_aw_to_legacy` and `doctor._extract_dangling_references` (`tceuo7`): verify `.aw/records/prompts/pending/` maps to `.agents/prompts/pending/` and produces zero `doctor.dangling-doc-reference` findings on a legacy-layout repository containing `.agents/prompts/pending/`.
  4. `placement_switch.retire_footprint(side="target")` (`do9t8w`): verify in a git repository with tracked quickstarts that unedited `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` are removed from disk and git index (`git ls-files .aw`), recorded in `changed_out` and `actions` (`removed ...`), while a user-edited quickstart survives with a `PRESERVED ...` action and a path listed in `preserve` is left untouched.
  Run all verification suites inside `.aw/state/0lt393/scratch`: `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_four.py tests/test_typecheck_gate.py tests/test_agents_block_target_neutral.py tests/test_placement_switch_execute.py tests/test_placement_switch_retire.py tests/test_placement_switch_cli.py`, plus `python3 -m ruff check --select F agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/doctor.py agent_workflows/placement_switch.py tests/test_cutover_log_defects_four.py`.
  - Depends on: E-03
  - Expected outcome: every new regression test and all five existing test modules pass with exit code 0, and `python3 -m ruff` passes with exit code 0.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/0lt393/scratch add -A`) and write `git -C .aw/state/0lt393/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the base tree id recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/0lt393/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (no live code, test, or documentation-patch edits). Commit through `aw commit 0lt393 -- .aw/records/plans/pending/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` contains all prior changes plus the four defect fixes and regression tests; all collected guard tests in `tests/test_metastore_cutover_code_patch.py` pass; the scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed bootstrap plan `2k5t16` (Step 0, OQ-01). The serial chain after executed batch-F plan `x3mig6` runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257) -> `0zylig` (Order 258).
- Fixing `tceuo7` in `agent_workflows/doctor.py::_map_aw_to_legacy` and `do9t8w` in `agent_workflows/placement_switch.py::retire_footprint` keeps `.aw/system/cutover/metastore-docs.cutover.patch` completely unchanged so the documentation-patch guard tests from executed plan `90iqr1` remain untouched.
- Tests exercise code and assert on observable behavior and outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE"); never write `inspect`, `ast`, regex, or substring code-pinning tests.
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `git write-tree` after `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/0lt393/scratch` from HEAD `d64b529487511932b1863a6eed6841f4f680bb69`. | Base tree id `BASE=333510ae18f30b8cbc6623ab37d11953ffe38426`. |
| F-02 | `x1mmdp` attempt-1 census (run `run-20261128T034644Z-479405`), backlog items `ysg51c` and `xozued` | `agent_workflows/artifact_meta.py::append` triggers `mypy` `[no-redef]` on `cur_abs` in `tests/test_typecheck_gate.py::TypecheckGateTests.test_typecheck_gate_clean_exit`; `agent_workflows/runner_shared.py::spec_impacts_for_queue` reads only Markdown mirror text via `declared_spec_paths` instead of `state.fields["scope_paths"]`, failing `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue.test_impacts_are_collected_across_the_queue_and_bad_items_are_skipped`. |
| F-03 | `x1mmdp` attempt-1 census (run `run-20261128T034644Z-479405`), backlog items `tceuo7` and `do9t8w` | `.aw/system/cutover/metastore-docs.cutover.patch` backticks `.aw/records/prompts/pending/` in `prompts-README.md` (unmapped in `agent_workflows/doctor.py::_map_aw_to_legacy`, failing `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests.test_fresh_install_doctor_zero_dangling_doc_references`) and ensures `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` via `agent_workflows/engine.py::ensure_quickstarts` (unretired in `agent_workflows/placement_switch.py::retire_footprint`, failing three placement-switch slow tests). |
| F-04 | Review static audit of post-patch `agent_workflows/artifact_meta.py::State`, `agent_workflows/runner_shared.py::declared_spec_paths`, `agent_workflows/runner_shared.py::_read_state_for_path`, `agent_workflows/doctor.py::_map_aw_to_legacy`, and `agent_workflows/placement_switch.py::retire_footprint` | `artifact_meta.State` stores `scope_paths` in `state.fields["scope_paths"]` (not `state.scope_paths`); `declared_spec_paths` identifies specs by `.spec.md` suffix rather than directory prefix; `runner_shared._read_state_for_path` already handles home-placed and local `artifact_meta` contexts plus legacy text fallback; `doctor._map_aw_to_legacy` is an exact-match dict lookup; and `placement_switch.retire_footprint` Steps 2/2b enforce `engine._is_preserved`, `engine._uninstall_remove`, `changed_out`, and `actions` reporting before Step 4 empty-dir pruning. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/0lt393/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Fix `agent_workflows/artifact_meta.py::append` (`ysg51c`) and `agent_workflows/runner_shared.py::declared_spec_paths` / `spec_impacts_for_queue` (`xozued`).
3. E-03: Fix `agent_workflows/doctor.py::_map_aw_to_legacy` (`tceuo7`) and `agent_workflows/placement_switch.py::retire_footprint` (`do9t8w`).
4. E-04: Add core regression tests in `tests/test_cutover_log_defects_four.py` and run all six verification test modules plus `ruff`.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass `tests/test_metastore_cutover_code_patch.py`, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Fix artifact_meta append and runner_shared spec_impacts_for_queue"]
    E02 --> E03["E-03: Fix doctor _map_aw_to_legacy and placement_switch retire_footprint"]
    E03 --> E04["E-04: Add regression tests and run verification suites"]
    E04 --> E05["E-05: Regenerate code patch, run guard test, commit"]
```

## Deferred / out of scope (with reason)

- Converting the 15 missed core-tier test modules (including `tests/test_runner_shared_restored_behavior.py`'s `text_only=True` fixture) and 2 unconverted slow-tier test modules (backlog item `dx2zh7`): split into follow-on Orders 326 (`pxg4li`) and 327 (`rvwuqc`) per maintainer Option 3 decision.
  - Carrier: pxg4li
  - Carrier: rvwuqc
- Triaging the 234 unmarked failing test modules across `make test-all` (backlog item `dx2zh7`): split into Order 328 (`goesob`) per maintainer Option 3 decision.
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp
- Applying the cutover patches on the real tree: owned by attended cutover commit plan `cxxmyv`.
  - Carrier: cxxmyv

## Scope check

- Over-scope: none. No live code, test, or documentation-patch files are modified outside `- Scope-Paths:`.
- Under-scope: none. Every one of the four verified defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`) has an explicit code fix in E-02/E-03 and behavioral verification in E-04/V-04.

## Required tests / validation

- Targeted `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` and `tests/test_typecheck_gate.py` in `.aw/state/0lt393/scratch` (V-02, V-04).
- `tests/test_cutover_log_defects_four.py`, `tests/test_agents_block_target_neutral.py`, `tests/test_placement_switch_execute.py`, `tests/test_placement_switch_retire.py`, `tests/test_placement_switch_cli.py`, and `python3 -m ruff check --select F` in `.aw/state/0lt393/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1, 4.2, 4.3, and 4.5a already define installer-emitted quickstarts, log-backed fields, `artifact_meta.py`, and `scope_paths`, and `.aw/system/cutover/metastore-docs.cutover.patch` already carries the post-cutover documentation and quickstart templates.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/0lt393/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
    - Executed `git worktree add --detach .aw/state/0lt393/scratch HEAD` (detached HEAD `d64b52948`, exit 0).
    - Executed inside `.aw/state/0lt393/scratch`:
      - `git -C .aw/state/0lt393/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch` -> `DOCS_APPLY_EXIT=0`
      - `BASE=$(git -C .aw/state/0lt393/scratch write-tree)` -> `333510ae18f30b8cbc6623ab37d11953ffe38426` (recorded in F-01)
      - `git -C .aw/state/0lt393/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` -> `CODE_APPLY_EXIT=0`
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` inside `.aw/state/0lt393/scratch` confirming single `cur_abs` declaration (or distinct dry-run local) and log-aware `declared_spec_paths` / `spec_impacts_for_queue` via `_read_state_for_path` inside `scan_once()` and `ephemeral_if_uninitialized()` preserving `.spec.md` facet filtering, plus `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` exiting 0 with zero issues.
  - Observed evidence:
    - `git diff agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` inside `.aw/state/0lt393/scratch`:
      ```diff
      diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
      index b3cf2c67b..fff351ba9 100644
      --- a/agent_workflows/artifact_meta.py
      +++ b/agent_workflows/artifact_meta.py
      @@ -6762,6 +6762,7 @@ def append(
                   old_path = prior.path or state.path

               scan_repo = _scan_repo_root(ctx, records_root)
      +        cur_abs: Optional[Path] = None

               # Dry run check
               if dry_run:
      @@ -6796,7 +6797,7 @@ def append(
               # After step 1: Change is recorded. Subsequent steps are best effort/recovery
               try:
                   # Step 2: In-file mirror, on the file where it is now.
      -            cur_abs: Optional[Path] = None
      +            cur_abs = None
                   if old_path:
                       cur_abs = source_path(old_path, records_root, scan_repo)
                       if cur_abs.exists():
      diff --git a/agent_workflows/runner_shared.py b/agent_workflows/runner_shared.py
      index 28d38ddf5..f316d5fd8 100644
      --- a/agent_workflows/runner_shared.py
      +++ b/agent_workflows/runner_shared.py
      @@ -592,16 +592,22 @@ def _run_git(
           return proc.returncode, proc.stdout, proc.stderr


      -def declared_spec_paths(text: str) -> list[str]:
      +def declared_spec_paths(text: str = "", *, state: Any = None) -> list[str]:
           """The SPEC files a plan's `- Scope-Paths:` says it will change, in declared order.

           A spec is identified by the `.spec.md` type facet of the uniform artifact-naming grammar, not by
           directory, so a spec is still recognized if the records tree is relocated. `grandfathered` and an
           empty value yield `[]`.
      +
      +    When ``state`` (an ``artifact_meta.State``) is supplied, ``scope_paths`` is read from
      +    ``state.fields`` rather than re-parsing ``text``.
           """
      -    from agent_workflows import artifact_meta as _meta
      +    if state is not None:
      +        st = state
      +    else:
      +        from agent_workflows import artifact_meta as _meta

      -    st = _meta.read_text(text, record_type="ipd")
      +        st = _meta.read_text(text, record_type="ipd")
           raw_val = (getattr(st, "fields", None) or {}).get("scope_paths")
           if not raw_val:
               return []
      @@ -624,32 +630,42 @@ def spec_impacts_for_queue(
       ) -> list[dict]:
           """Per queued item, the spec files it DECLARES it will change (for the pre-run announcement).

      -    Reads each item's plan file from disk rather than trusting anything cached in run state, so the
      -    announcement reflects the plan as it stands at dispatch. An unreadable plan is skipped rather than
      -    failing the run: this is an advisory surface, and refusing to start a run because an announcement
      -    could not be built would be a worse failure than a missing line of output.
      +    Reads each item's plan metadata from disk (preferring its companion ``artifact_meta`` log with
      +    legacy text fallback) rather than trusting anything cached in run state, so the announcement
      +    reflects the plan as it stands at dispatch. An unreadable plan is skipped rather than failing
      +    the run: this is an advisory surface, and refusing to start a run because an announcement could
      +    not be built would be a worse failure than a missing line of output.
           """
      +    from agent_workflows import artifact_meta as _meta
      +
           impacts: list[dict] = []
      -    for item in queue:
      -        raw = item.get("path") or item.get("plan_path") or ""
      -        if not raw:
      -            continue
      -        p = Path(raw)
      -        if not p.is_absolute():
      -            p = repo / p
      -        try:
      -            text = p.read_text(encoding="utf-8")
      -        except OSError:
      -            continue
      -        specs = declared_spec_paths(text)
      -        if specs:
      -            impacts.append(
      -                {
      -                    "id6": item.get("id6"),
      -                    "setid": item.get("setid"),
      -                    "specs": specs,
      -                }
      -            )
      +    with _meta.scan_once(), _meta.ephemeral_if_uninitialized():
      +        for item in queue:
      +            raw = item.get("path") or item.get("plan_path") or ""
      +            if not raw:
      +                continue
      +            p = Path(raw)
      +            if not p.is_absolute():
      +                p = repo / p
      +            raw_id6 = item.get("id6")
      +            id6_arg = raw_id6 if isinstance(raw_id6, str) else None
      +            try:
      +                st, _raw_text = _read_state_for_path(
      +                    repo, p, record_type="ipd", id6=id6_arg
      +                )
      +            except OSError:
      +                continue
      +            if st is None:
      +                continue
      +            specs = declared_spec_paths("", state=st)
      +            if specs:
      +                impacts.append(
      +                    {
      +                        "id6": item.get("id6"),
      +                        "setid": item.get("setid"),
      +                        "specs": specs,
      +                    }
      +                )
           return impacts
      ```
    - `python3 -m mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` inside `.aw/state/0lt393/scratch` (exit 0):
      ```text
      Success: no issues found in 2 source files
      ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/doctor.py agent_workflows/placement_switch.py` inside `.aw/state/0lt393/scratch` confirming `.aw/records/prompts/pending/` maps to `.agents/prompts/pending/` in `_map_aw_to_legacy` and `retire_footprint(side="target")` template-checks `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md`, honors `preserve_set`, removes unmodified copies via `engine._uninstall_remove` (updating `changed_out` and `actions`), and preserves user-edited copies with `PRESERVED` action messages.
  - Observed evidence:
    - `git diff agent_workflows/doctor.py agent_workflows/placement_switch.py` inside `.aw/state/0lt393/scratch`:
      ```diff
      diff --git a/agent_workflows/doctor.py b/agent_workflows/doctor.py
      index c11857360..a26567616 100644
      --- a/agent_workflows/doctor.py
      +++ b/agent_workflows/doctor.py
      @@ -806,6 +806,7 @@ def _map_aw_to_legacy(tok: str) -> Optional[str]:
               ".aw/system/workflows/": ".agents/workflows/",
               ".aw/records/plans/": ".agents/plans/",
               ".aw/records/prompts/": ".agents/prompts/",
      +        ".aw/records/prompts/pending/": ".agents/prompts/pending/",
               ".aw/records/prompt-library/": ".agents/docs/prompts/",
               ".aw/records/research/README.md": ".agents/docs/research/README.md",
               ".aw/records/prompts/untracked/": ".agents/prompts/untracked/",
      diff --git a/agent_workflows/placement_switch.py b/agent_workflows/placement_switch.py
      index 014ebca73..419d722c7 100644
      --- a/agent_workflows/placement_switch.py
      +++ b/agent_workflows/placement_switch.py
      @@ -1512,6 +1512,33 @@ def retire_footprint(
                               f"PRESERVED {wf_readme_rel} (you edited it; left in place)"
                           )

      +        # 2c. .aw/AGENT_QUICKSTART.md and .aw/QUICKSTART.md template-check and removal
      +        for qs_rel, expected_bytes in (
      +            (
      +                engine.AGENT_QUICKSTART_PATH,
      +                engine._AGENT_QUICKSTART_TEMPLATE.encode("utf-8"),
      +            ),
      +            (
      +                engine.QUICKSTART_PATH,
      +                engine._QUICKSTART_TEMPLATE.encode("utf-8"),
      +            ),
      +        ):
      +            qs_path = repo / qs_rel
      +            if (
      +                not engine._is_preserved(qs_rel, preserve_set)
      +                and qs_path.is_file()
      +            ):
      +                actual_bytes = qs_path.read_bytes()
      +                if actual_bytes == expected_bytes:
      +                    engine._uninstall_remove(repo, qs_rel, use_git)
      +                    if changed_out is not None:
      +                        changed_out.append(qs_rel)
      +                    actions.append(f"removed {qs_rel}")
      +                else:
      +                    actions.append(
      +                        f"PRESERVED {qs_rel} (you edited it; left in place)"
      +                    )
      +
               # 3. .aw/inbox/ and .aw/workflow-artifacts/ directories are pruned ONLY when empty
               for d_rel in (".aw/inbox", ".aw/workflow-artifacts"):
                   d_path = repo / d_rel
      ```
    - `python3 -m mypy agent_workflows/doctor.py agent_workflows/placement_switch.py` inside `.aw/state/0lt393/scratch` (exit 0):
      ```text
      Success: no issues found in 2 source files
      ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_four.py tests/test_typecheck_gate.py tests/test_agents_block_target_neutral.py tests/test_placement_switch_execute.py tests/test_placement_switch_retire.py tests/test_placement_switch_cli.py` output (all collected tests PASSED, 0 failed) and `python3 -m ruff check --select F agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/doctor.py agent_workflows/placement_switch.py tests/test_cutover_log_defects_four.py` exiting 0 in `.aw/state/0lt393/scratch`.
  - Observed evidence:
    - Combined pytest verification run inside `.aw/state/0lt393/scratch` (exit 0):
      ```text
      Using --randomly-seed=2983832209
      collected 39 items

      tests/test_agents_block_target_neutral.py .....                          [ 12%]
      tests/test_placement_switch_execute.py .........                         [ 35%]
      tests/test_typecheck_gate.py .                                           [ 38%]
      tests/test_placement_switch_retire.py .......                            [ 56%]
      tests/test_placement_switch_cli.py .........                             [ 79%]
      tests/test_cutover_log_defects_four.py ......                            [ 94%]
      tests/test_typecheck_gate.py ..                                          [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ======================== 39 passed in 70.02s (0:01:10) =========================
      ```
    - `python3 -m ruff check --select F agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/doctor.py agent_workflows/placement_switch.py tests/test_cutover_log_defects_four.py` inside `.aw/state/0lt393/scratch` (exit 0):
      ```text
      All checks passed!
      ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` run with all collected guard tests PASSED (0 failed, 0 skipped, exit 0, confirming the cumulative patch applies cleanly over `HEAD` plus the documentation patch, touches files, and rejects a broken patch), `git worktree list` showing `.aw/state/0lt393/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit 0lt393` output naming the commit hash.
  - Observed evidence:
    - `git apply --stat .aw/system/cutover/metastore-code.cutover.patch` (all five 0lt393-touched files plus cumulative totals):
      ```text
      agent_workflows/artifact_meta.py                   | 3569 +++-----------------
      agent_workflows/doctor.py                          |    1
      agent_workflows/placement_switch.py                |   34
      agent_workflows/runner_shared.py                   | 1103 +++++-
      tests/test_cutover_log_defects_four.py             |  363 ++
      168 files changed, 31670 insertions(+), 20689 deletions(-)
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` in executing checkout (exit 0):
      ```text
      Using --randomly-seed=2668003348
      collected 3 items

      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [ 33%]
      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [ 66%]
      tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================

      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 3 passed in 0.50s ===============================
      ```
    - `git worktree list` after `git worktree remove --force .aw/state/0lt393/scratch`: only `[main]` and `[aw/lane/0lt393]` remain (`.aw/state/0lt393/scratch` removed).
    - `git status --short` before committing patch: ` M .aw/system/cutover/metastore-code.cutover.patch` (only declared `- Scope-Paths:` modified; zero live code, test, or documentation-patch edits).
    - `aw commit 0lt393 -m "metastore(0lt393): fix ysg51c, xozued, tceuo7, and do9t8w in cutover code patch" -- .aw/system/cutover/metastore-code.cutover.patch` (exit 0):
      ```text
      aw commit: committed 1 path(s): 7ff896db7703de4d6c1b4885d0b401fa1ead676f
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:x3mig6` is satisfied; open questions: none open. Edit code and tests ONLY inside `.aw/state/0lt393/scratch`. Scope fence: `- Scope-Paths:` declares this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never modify `.aw/system/cutover/metastore-docs.cutover.patch` or live source files outside the scratch worktree, and justify any out-of-scope edit with `--scope-reason` or any declared-but-unmodified path with `--scope-ack` at `aw ipd finalize`. Stop and report if a patch hunk rejects or an unexpected failure appears on unmodified code. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit 0lt393 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
