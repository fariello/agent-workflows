# IPD: Fix cutover code patch defects in artifact_meta, runner_shared, doctor, and placement_switch

- Date: 2026-11-28
- Kind: child
- Concern: Four verified defects inside `.aw/system/cutover/metastore-code.cutover.patch` (or its interaction with `.aw/system/cutover/metastore-docs.cutover.patch`) surfaced during the `x1mmdp` full three-tier test census (run `run-20261128T034644Z-479405`): `ysg51c` (`agent_workflows/artifact_meta.py::append` mypy `no-redef` error on `cur_abs` failing `tests/test_typecheck_gate.py`), `xozued` (`agent_workflows/runner_shared.py::spec_impacts_for_queue` reading only Markdown mirror text instead of log-stored `scope_paths`, dropping pre-run spec-impact announcements on post-cutover plans), `tceuo7` (`agent_workflows/doctor.py::_map_aw_to_legacy` missing the `.aw/records/prompts/pending/` mapping exposed by the docs patch's `prompts-README.md` on `--keep-legacy` installs), and `do9t8w` (`agent_workflows/placement_switch.py::retire_footprint` leaving `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` tracked when relocating a target repository to home, breaking 3 placement-switch tests). Under the maintainer's Option 3 decision on `x1mmdp` `OQ-02`, these four defects are fixed first ahead of the missed-core test batches (`pxg4li`, `rvwuqc`), the unmarked-tier triage (`goesob`), and `x1mmdp`.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/0lt393/scratch` with both cutover patches applied, sequenced after executed plan `x3mig6` (Order 313) and ahead of Order 326 (`pxg4li`). Fix all four defects inside `.aw/system/cutover/metastore-code.cutover.patch` (leaving `.aw/system/cutover/metastore-docs.cutover.patch` unchanged): (1) declare `cur_abs: Optional[Path] = None` once before `if dry_run:` (or use a distinct dry-run local name) in `agent_workflows/artifact_meta.py::append` (`ysg51c`); (2) resolve `artifact_meta.State` via `artifact_meta.read_mirror_id6` and `artifact_meta.read` in `agent_workflows/runner_shared.py::spec_impacts_for_queue` to collect log-stored `scope_paths` with fail-soft skipping on missing or unreadable items (`xozued`); (3) add the `".aw/records/prompts/pending/": ".agents/prompts/pending/"` mapping in `agent_workflows/doctor.py::_map_aw_to_legacy` (`tceuo7`); and (4) template-check and remove unedited `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` (preserving user-edited copies) in `agent_workflows/placement_switch.py::retire_footprint` for `side == "target"` (`do9t8w`). Add focused behavioral regression tests in `tests/test_cutover_log_defects_four.py`, pass the five existing regression modules plus `mypy` / `ruff`, and regenerate `.aw/system/cutover/metastore-code.cutover.patch`. Make no live code or test changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:x3mig6
- Status: to-review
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

- 2026-11-28 to-review (aw set): Authored review-ready per maintainer Option 3 answer to x1mmdp OQ-02 (ysg51c, xozued, tceuo7, do9t8w)
- 2026-11-28 draft (antigravity/gemini): created per maintainer Option 3 answer to run-20261128T034644Z-479405 question 06-x1mmdp-a1-x1mmdp-full-suite-unmarked-split (carriers ysg51c, xozued, tceuo7, do9t8w).

## Goal

Eliminate all four verified production and docs-patch interaction defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`) inside `.aw/system/cutover/metastore-code.cutover.patch` so typechecking, log-backed pre-run spec-impact detection, legacy-layout doctor checks, and target-to-home placement relocation all pass on the post-cutover tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/0lt393/scratch HEAD`; inside `.aw/state/0lt393/scratch`, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/0lt393/scratch` holds HEAD plus both cutover patches staged, and F-01 holds the fresh base tree id.
  - Execution state: pending

### Task group 2: fix the four defects (scratch worktree only)

- [ ] E-02 Fix `ysg51c` and `xozued` inside `.aw/state/0lt393/scratch`:
  1. In `agent_workflows/artifact_meta.py::append`, eliminate the mypy `[no-redef]` error on `cur_abs` by declaring `cur_abs: Optional[Path] = None` once before the `if dry_run:` branch (or using a distinct local variable name in the `dry_run` branch) while keeping runtime behavior identical.
  2. In `agent_workflows/runner_shared.py::spec_impacts_for_queue`, make pre-run spec-impact collection log-aware: for each queue item whose plan path exists on disk, read its `id6` via `artifact_meta.read_mirror_id6` (or `item.get("id6")`), load `artifact_meta.State` via `artifact_meta.read(..., project_context=artifact_meta.legacy_context(repo_root))` (deriving `repo_root` from the `repo` parameter or locating the repository root from the plan path), extract declared spec paths from `state.scope_paths` (filtering to `.aw/records/specs/` / `.agents/specs/` spec paths consistent with `declared_spec_paths`), and fall back cleanly to `declared_spec_paths(text)` only when no companion log exists; preserve fail-soft skipping on missing, unreadable, or malformed items.
  - Depends on: E-01
  - Expected outcome: `mypy` reports zero errors on `agent_workflows/artifact_meta.py` and `agent_workflows/runner_shared.py`, and `spec_impacts_for_queue` returns declared spec impacts for log-format plans while skipping malformed or missing queue entries.
  - Execution state: pending

- [ ] E-03 Fix `tceuo7` and `do9t8w` inside `.aw/state/0lt393/scratch`:
  1. In `agent_workflows/doctor.py::_map_aw_to_legacy`, add the legacy mapping `".aw/records/prompts/pending/": ".agents/prompts/pending/"` (placed before the shorter `".aw/records/prompts/"` prefix if ordered longest-first) so `--keep-legacy` installs resolve the backticked `.aw/records/prompts/pending/` path introduced by `.aw/system/cutover/metastore-docs.cutover.patch` in `prompts-README.md` with zero `doctor.dangling-doc-reference` findings, leaving `.aw/system/cutover/metastore-docs.cutover.patch` untouched.
  2. In `agent_workflows/placement_switch.py::retire_footprint` (for `side == "target"`), extend the scaffolded README template-retirement step so it also checks `.aw/AGENT_QUICKSTART.md` (`engine.AGENT_QUICKSTART_PATH`) and `.aw/QUICKSTART.md` (`engine.QUICKSTART_PATH`) against `engine._AGENT_QUICKSTART_TEMPLATE` and `engine._QUICKSTART_TEMPLATE`: delete each file only when its bytes match the unmodified template, and preserve user-edited quickstart files untouched (matching the existing `.aw/inbox/README.md` and `.aw/workflow-artifacts/README.md` policy).
  - Depends on: E-02
  - Expected outcome: `--keep-legacy` fresh installs pass `doctor` with zero dangling doc references, and target-to-home placement relocation retires unmodified `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` while preserving user-edited copies.
  - Execution state: pending

- [ ] E-04 Add focused behavioral regression tests in `tests/test_cutover_log_defects_four.py` inside `.aw/state/0lt393/scratch` covering: (a) `runner_shared.spec_impacts_for_queue` collecting declared spec paths from log-backed plans built via `RecordBuilder` and skipping missing/bad items; (b) `doctor._map_aw_to_legacy` mapping `.aw/records/prompts/pending/` to `.agents/prompts/pending/`; and (c) `placement_switch.retire_footprint(side="target")` removing unedited `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` while preserving a user-edited copy. Run all verification suites in `.aw/state/0lt393/scratch`: `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_four.py tests/test_typecheck_gate.py tests/test_agents_block_target_neutral.py tests/test_placement_switch_execute.py tests/test_placement_switch_retire.py tests/test_placement_switch_cli.py`, plus `ruff check --select F agent_workflows/artifact_meta.py agent_workflows/runner_shared.py agent_workflows/doctor.py agent_workflows/placement_switch.py tests/test_cutover_log_defects_four.py`.
  - Depends on: E-03
  - Expected outcome: every new regression test and all five existing test modules pass with exit code 0, and `ruff` passes cleanly.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 In `.aw/state/0lt393/scratch`, run `git add -A` and write `git diff --cached --binary $BASE` over `.aw/system/cutover/metastore-code.cutover.patch` in the executing checkout; remove the scratch worktree (`git worktree remove --force .aw/state/0lt393/scratch`); run `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` in the executing checkout; verify `git status --short` shows only `- Scope-Paths:` modified (no live code, test, or docs-patch edits); and commit through `aw commit 0lt393 -- .aw/records/plans/pending/20261128-metastore-325-0lt393-fix-cutover-code-patch-defects-in-artifact-meta-runner-share.ipd.md .aw/system/cutover/metastore-code.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` contains all prior changes plus the four defect fixes and regression tests; `tests/test_metastore_cutover_code_patch.py` passes; the scratch worktree is removed; no live files outside `- Scope-Paths:` are modified; one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- The scratch procedure and cumulative code patch are defined in executed plan `2k5t16` (Step 0, OQ-01). The serial chain after `x3mig6` runs `x3mig6` -> `0lt393` (Order 325) -> `pxg4li` (Order 326) -> `rvwuqc` (Order 327) -> `goesob` (Order 328) -> `x1mmdp` (Order 257) -> `0zylig` (Order 258).
- Fixing `tceuo7` in `agent_workflows/doctor.py::_map_aw_to_legacy` and `do9t8w` in `agent_workflows/placement_switch.py::retire_footprint` keeps `.aw/system/cutover/metastore-docs.cutover.patch` completely unchanged so the `90iqr1` docs-patch tests remain untouched.
- Tests exercise code and assert on observable behavior and outcomes (AGENTS.md "TEST OUTCOMES, NOT CODE STRUCTURE"); never write `inspect`, `ast`, regex, or substring code-pinning tests.
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | Base tree id (`git write-tree`) after applying `.aw/system/cutover/metastore-docs.cutover.patch` in `.aw/state/0lt393/scratch`. |
| F-02 | `x1mmdp` attempt-1 census (run `run-20261128T034644Z-479405`), backlog `ysg51c` and `xozued` | `agent_workflows/artifact_meta.py::append` triggers mypy `[no-redef]` on `cur_abs` in `tests/test_typecheck_gate.py::TypecheckGateTests::test_typecheck_gate_clean_exit`; `agent_workflows/runner_shared.py::spec_impacts_for_queue` reads only Markdown mirror text via `declared_spec_paths` instead of `artifact_meta.State.scope_paths`, failing `tests/test_runner_shared_restored_behavior.py::TestSpecImpactsForQueue::test_impacts_are_collected_across_the_queue_and_bad_items_are_skipped`. |
| F-03 | `x1mmdp` attempt-1 census (run `run-20261128T034644Z-479405`), backlog `tceuo7` and `do9t8w` | `.aw/system/cutover/metastore-docs.cutover.patch` backticks `.aw/records/prompts/pending/` in `prompts-README.md` (unmapped in `agent_workflows/doctor.py::_map_aw_to_legacy`, failing `tests/test_agents_block_target_neutral.py::AgentsBlockTargetNeutralTests::test_fresh_install_doctor_zero_dangling_doc_references`) and ensures `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` via `agent_workflows/engine.py::ensure_quickstarts` (unretired in `agent_workflows/placement_switch.py::retire_footprint`, failing 3 placement-switch slow tests). |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/0lt393/scratch` with both cutover patches staged and record `$BASE` in F-01.
2. E-02: Fix `agent_workflows/artifact_meta.py::append` (`ysg51c`) and `agent_workflows/runner_shared.py::spec_impacts_for_queue` (`xozued`).
3. E-03: Fix `agent_workflows/doctor.py::_map_aw_to_legacy` (`tceuo7`) and `agent_workflows/placement_switch.py::retire_footprint` (`do9t8w`).
4. E-04: Add `tests/test_cutover_log_defects_four.py` and run all six verification test modules plus `ruff`.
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

- Converting the 15 missed core-tier test modules (including `tests/test_runner_shared_restored_behavior.py`'s `text_only=True` fixture) and 2 unconverted slow-tier test modules (`dx2zh7`): split into follow-on Orders 326 (`pxg4li`) and 327 (`rvwuqc`) per maintainer Option 3 decision.
  - Carrier: pxg4li
  - Carrier: rvwuqc
- Triaging the 234 unmarked failing test modules across `make test-all` (`dx2zh7`): split into Order 328 (`goesob`) per maintainer Option 3 decision.
  - Carrier: goesob
- Final exact-spelling audit (`rdg0qv` F-29), `review-pilot` settlement, and final both-tier refusal list: owned by capstone plan `x1mmdp`.
  - Carrier: x1mmdp
- Applying the cutover patches on the real tree: owned by attended cutover commit `cxxmyv`.
  - Carrier: cxxmyv

## Scope check

- Over-scope: none. No live code, test, or docs-patch files are modified outside `- Scope-Paths:`.
- Under-scope: none. Every one of the four verified defects (`ysg51c`, `xozued`, `tceuo7`, `do9t8w`) has an explicit code fix in E-02/E-03 and behavioral verification in E-04/V-04.

## Required tests / validation

- Targeted `mypy` on `agent_workflows/artifact_meta.py` and `agent_workflows/runner_shared.py`, plus `tests/test_typecheck_gate.py` (V-02, V-04).
- `tests/test_cutover_log_defects_four.py`, `tests/test_agents_block_target_neutral.py`, `tests/test_placement_switch_execute.py`, `tests/test_placement_switch_retire.py`, `tests/test_placement_switch_cli.py`, and `ruff check --select F` in `.aw/state/0lt393/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` and `git status --short` clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

No spec or documentation change is needed. Spec `4sd62s` Sections 4.1 through 4.7 already define log-backed `scope_paths`, and `.aw/system/cutover/metastore-docs.cutover.patch` already carries the post-cutover documentation and quickstart templates.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/0lt393/scratch HEAD` command, both `git apply --index` commands with exit status 0, and the base tree id recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` inside `.aw/state/0lt393/scratch` plus `mypy agent_workflows/artifact_meta.py agent_workflows/runner_shared.py` exiting 0 with zero issues.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/doctor.py agent_workflows/placement_switch.py` inside `.aw/state/0lt393/scratch` confirming `.aw/records/prompts/pending/` maps to `.agents/prompts/pending/` and `retire_footprint(side="target")` template-checks and removes unmodified `.aw/AGENT_QUICKSTART.md` and `.aw/QUICKSTART.md` while preserving user-edited copies.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_cutover_log_defects_four.py tests/test_typecheck_gate.py tests/test_agents_block_target_neutral.py tests/test_placement_switch_execute.py tests/test_placement_switch_retire.py tests/test_placement_switch_cli.py` output (all PASSED, 0 failed) and `ruff check --select F` output exiting 0 in `.aw/state/0lt393/scratch`.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the `python3 -m pytest -o addopts="" tests/test_metastore_cutover_code_patch.py` run with all 3 tests PASSED, `git worktree list` showing `.aw/state/0lt393/scratch` removed, `git status --short` confirming no live edits outside `- Scope-Paths:`, and the `aw commit 0lt393` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:x3mig6` is satisfied; open questions: none open. Edit code and tests ONLY inside `.aw/state/0lt393/scratch`. Scope fence: `- Scope-Paths:` names this plan and `.aw/system/cutover/metastore-code.cutover.patch`; never touch `.aw/system/cutover/metastore-docs.cutover.patch` or live source files outside the scratch worktree. Stop and report if a patch hunk rejects or an unexpected failure appears on unmodified code. Honesty rule: paste the ACTUAL output of every command named in V-01 through V-05. Commits: commit only through `aw commit 0lt393 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
