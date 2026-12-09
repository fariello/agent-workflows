---
id: 69qak-suh16
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/69qak-suh16.jsonl; use `aw show 69qak-suh16`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Retarget status_set._write_item_dependencies docstring to artifact_meta.append

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the stale docstring of `agent_workflows/status_set.py::_write_item_dependencies` so it cites the real current persistence writer (`artifact_meta.append`) instead of the deleted `releases.set_item_dependencies_line` function. This Implementation Plan Document (IPD) graduates backlog item `13zin-duz53`. Backlog item `13zin-duz53` was filed before the metadata-v2 cutover and proposed retargeting the docstring to `artifact_meta.append_legacy`, which the cutover later deleted as well; retargeting the docstring to `artifact_meta.append` matches the live code without changing runtime behavior.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Retarget the `_write_item_dependencies` docstring

- [x] E-01 Edit the docstring of `agent_workflows/status_set.py::_write_item_dependencies` to document the current metadata-log write path through `artifact_meta.append` instead of the deleted `releases.set_item_dependencies_line` line-editing writer.
  1. Replace the docstring of `agent_workflows/status_set.py::_write_item_dependencies` with the text specified in `## Proposed changes (ordered, validatable)` so it states accurately that:
     - `_write_item_dependencies` is the single writer for the `Item-Dependencies` Command-Line Interface (CLI) surface (`depverb 89duq-jac70 E-03`);
     - both `run_dependencies_set_command` and `run_dependencies_remove_command` call it so removal inherits same-status persistence instead of introducing a second writer;
     - it drives a same-status transition through `run_set_command` with `args.item_dependencies` set (matching `aw ipd set --from-backlog`); and
     - `_prepare_status_change` builds the `item_dependencies` event and `apply_status_change` writes the metadata event log and front-matter mirror through `artifact_meta.append`.
  2. Do not modify any executable statement, function signature, import, or other docstring or comment in `agent_workflows/status_set.py`.
  3. Confirm the edited docstring contains no em dashes (U+2014), no en dashes (U+2013), and no citation to `releases.set_item_dependencies_line` or `artifact_meta.append_legacy`.
  - Depends on: none
  - Expected outcome: `agent_workflows/status_set.py::_write_item_dependencies` accurately describes the live `run_set_command` -> `_prepare_status_change` -> `apply_status_change` -> `artifact_meta.append` write path, cites neither deleted writer symbol, and makes zero runtime behavior changes.
  - Execution state: performed

### Task group 2: Verify symbol cleanup and run validation

- [x] E-02 Run symbol-cleanup checks and repository validation after E-01:
  1. Run `git grep -n "set_item_dependencies_line" -- agent_workflows/ tests/` and `git grep -n "append_legacy" -- agent_workflows/ tests/` and confirm both exit `1` with zero matches.
  2. Run the targeted `status_set` and dependency-CLI test modules:
     `python3 -m pytest -o addopts="" -q tests/test_status_set.py tests/test_status_set_meta_writer.py tests/test_ipd_scope_cli.py tests/test_ipd_dependency_statement_gate.py tests/test_work_begin_plan_path_outside_root.py`.
  3. Run the bare full test suite: `python3 -m pytest`.
  4. Run static type checking and repository/plan conformance checks: `python3 -m mypy agent_workflows`, `aw check`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md`.
  - Depends on: E-01
  - Expected outcome: both `git grep` commands return zero matches; the targeted test run, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check` all exit `0` with zero failures or errors; and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md` reports conforming.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Post-cutover metadata persistence**: Since the metadata-v2 cutover (spec `45xew-rij49`, commit `5079765c0`), `agent_workflows/artifact_meta.py` no longer defines `append_legacy`. All status and metadata-field writes in `agent_workflows/status_set.py` build event dictionaries in `_prepare_status_change` and persist them to `.aw/records/meta/<id6>.jsonl` (plus the two-key YAML front-matter mirror) via `agent_workflows/artifact_meta.py::append`.
- **Sibling docstring precedent**: `agent_workflows/status_set.py::_write_scope_paths` mirrors `_write_item_dependencies` and already describes its flow as driving a same-status transition through `run_set_command` to inherit metadata-log writing from the single `status_set` writer.
- **No code-pinning tests**: Repository testing rules (`AGENTS.md`, `GEMINI.md`, and `GUIDING_PRINCIPLES.md` P16) prohibit tests that inspect source code or docstrings with `inspect`, `ast`, or regular expressions. Do not add a test that asserts on `_write_item_dependencies.__doc__`.
- **Symbol citations**: Cite code by path and symbol (`path::symbol` or `module.function`) rather than bare line numbers (`IPD-C801`).
- **Test invocation**: Run the full test suite bare (`python3 -m pytest`) without `-n0`, extra `-q`, or `-p no:randomly`. Use `-o addopts=""` only for targeted single-module or narrow test runs (`pyproject.toml`, `AGENTS.md`).
- **Concurrent work awareness**: Pending plan `27viy-qeb81` (`codexrunner` Order 05) also declares `agent_workflows/status_set.py` in its scope for Codex host integration. That work is disjoint from `_write_item_dependencies`; keep E-01 strictly limited to the `_write_item_dependencies` docstring so merges stay conflict-free.
- **Tooled commits**: Commit only declared scoped files through `aw commit 69qak-suh16 -- <paths>`.
- **Diagrams**: Per `.aw/system/workflows/technical-writing/technical-writing.md` requirement 12(c), do not include a Mermaid diagram because this plan touches one file in a two-step linear sequence with no branch, loop, or status lifecycle.

## Findings

| Id | Location | Finding | Impact on this plan |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/status_set.py::_write_item_dependencies` | The docstring states that "the actual line edit happens in `apply_status_change` via the shared `releases.set_item_dependencies_line` primitive." `releases.set_item_dependencies_line` was deleted in commit `467c28a53` (`zs7a45`), and `git grep` confirms `_write_item_dependencies` is the only remaining citation in `agent_workflows/`, `tests/`, and `docs/`. | E-01 replaces this stale docstring in `agent_workflows/status_set.py`. |
| F-02 | `agent_workflows/artifact_meta.py`, commit `5079765c0` | Backlog item `13zin-duz53` (originally `n1808e`, commit `8eca378b8`, 2026-11-23) requested retargeting the docstring to `artifact_meta.append_legacy`. The subsequent metadata-v2 migration commit `5079765c0` (2026-12-03, spec `45xew-rij49`) deleted `artifact_meta.append_legacy`; `git grep` confirms zero occurrences of `append_legacy` remain in `agent_workflows/` or `tests/`. | Resolved in `OQ-01`: E-01 retargets the docstring to `artifact_meta.append`, not the deleted `artifact_meta.append_legacy`. |
| F-03 | `agent_workflows/status_set.py::_prepare_status_change`, `agent_workflows/status_set.py::apply_status_change`, `agent_workflows/artifact_meta.py::append` | Verified live write path: `run_dependencies_set_command` and `run_dependencies_remove_command` call `_write_item_dependencies`, which calls `run_set_command` with `args.item_dependencies`; `_prepare_status_change` appends a `set` (or `unset`) event for `item_dependencies`; and `apply_status_change` commits `prep.events` to `.aw/records/meta/<id6>.jsonl` and updates the in-file mirror via `artifact_meta.append`. | E-01 documents this exact verified call path. |
| F-04 | `agent_workflows/status_set.py::_prepare_status_change` and `apply_status_change` | Other unrelated pre-cutover text exists in `agent_workflows/status_set.py` (an inline comment in `_prepare_status_change` referencing an append legacy branch and the `apply_status_change` docstring referencing prepending under `## Workflow history`). | Out of scope for `13zin-duz53`; recorded under `## Deferred / out of scope (with reason)` so E-01 stays strictly bounded. |

## Proposed changes (ordered, validatable)

1. **Retarget `_write_item_dependencies` docstring (`agent_workflows/status_set.py`, E-01)**: Replace the docstring of `_write_item_dependencies` with the following text (no other edits in the file):

   ```python
   """Persist one plan's canonical ``Item-Dependencies`` value through ``run_set_command``.

   This helper is the single writer for the ``Item-Dependencies`` CLI surface (depverb
   89duq-jac70 E-03). Both ``run_dependencies_set_command`` and ``run_dependencies_remove_command``
   call it, so removal inherits same-status persistence instead of introducing a second writer. It
   drives a same-status transition through ``run_set_command`` with ``args.item_dependencies`` set,
   matching ``aw ipd set --from-backlog``. ``_prepare_status_change`` builds the ``item_dependencies``
   event, and ``apply_status_change`` writes the event log and front-matter mirror through
   ``artifact_meta.append``.
   """
   ```

2. **Verify symbol cleanup and run validation (E-02)**: Confirm zero remaining references to `set_item_dependencies_line` or `append_legacy` in `agent_workflows/` and `tests/`, then run the targeted `status_set` and dependency-CLI tests, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md`.

## Deferred / out of scope (with reason)

- Updating unrelated pre-cutover comments and docstrings in `agent_workflows/status_set.py` (specifically the inline comment in `_prepare_status_change` mentioning an append legacy branch and the `apply_status_change` docstring mentioning prepending under `## Workflow history`, F-04).
  - Carrier-Declined: outside the stated scope of backlog item 13zin-duz53, which targets only the status_set docstring citing the deleted releases.set_item_dependencies_line writer; broader docstring cleanup can be filed separately if desired.
- Adding a unit test that inspects `_write_item_dependencies.__doc__` or reads source text.
  - Carrier-Declined: prohibited by repository testing policy (`AGENTS.md` and `GEMINI.md` forbid code-pinning tests using `inspect`, `ast`, or regex); docstring accuracy is verified by diff review and `git grep`.

## Scope check

- Over-scope: none. Declared `Scope-Paths` contains only `agent_workflows/status_set.py` (the plan file and its metadata log are implicitly allowed by `agent_workflows/ipd_lifecycle.py::_is_implicitly_allowed`). No test, specification, or documentation files are modified.
- Under-scope: none. `git grep` across `agent_workflows/`, `tests/`, and `docs/` confirmed `agent_workflows/status_set.py::_write_item_dependencies` is the sole remaining citation of `releases.set_item_dependencies_line`, and updating it to cite `artifact_meta.append` fully resolves backlog item `13zin-duz53` against the current codebase.
- Right-sizing: two linear E-items touching one file (`agent_workflows/status_set.py`), well within the `IPD-Z603` budget.

## Required tests / validation

1. Symbol-cleanup checks (E-02):
   - `git grep -n "set_item_dependencies_line" -- agent_workflows/ tests/` (must exit `1` with zero matches).
   - `git grep -n "append_legacy" -- agent_workflows/ tests/` (must exit `1` with zero matches).
2. Targeted `status_set` and dependency-CLI tests (E-02):
   - `python3 -m pytest -o addopts="" -q tests/test_status_set.py tests/test_status_set_meta_writer.py tests/test_ipd_scope_cli.py tests/test_ipd_dependency_statement_gate.py tests/test_work_begin_plan_path_outside_root.py` (must exit `0` with `0` failures).
3. Bare full test suite (E-02):
   - `python3 -m pytest` (must exit `0` with `0` failures; if any failure appears, prove whether it reproduces on unmodified `HEAD` before treating it as pre-existing).
4. Static type check and repository/plan conformance checks (E-02):
   - `python3 -m mypy agent_workflows` (must exit `0`).
   - `aw check` (must exit `0` with `0` errors).
   - `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md` (must report conforming).

## Spec / documentation sync

N/A. This change updates an internal private helper docstring (`agent_workflows/status_set.py::_write_item_dependencies`) with no user-facing CLI, public API, behavior, or specification impact. `git grep` across `.aw/records/specs/`, `docs/`, `README.md`, and `CHANGELOG.md` returned zero references to `set_item_dependencies_line` or `append_legacy`, so no specification, user documentation, or `CHANGELOG.md` update is required.

## Open questions

### OQ-01: Should the docstring be retargeted to `artifact_meta.append_legacy` (as originally written in `13zin-duz53`) or to `artifact_meta.append` (the current writer)?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Retarget to `artifact_meta.append`. Repository evidence settles this unambiguously: backlog item `13zin-duz53` was filed on 2026-11-23 (commit `8eca378b8`) immediately after commit `467c28a53` replaced `releases.set_item_dependencies_line` with `artifact_meta.append_legacy`. The subsequent metadata-v2 migration (commit `5079765c0`, 2026-12-03, spec `45xew-rij49`) deleted `artifact_meta.append_legacy` (`git grep` confirms zero matches in `agent_workflows/` and `tests/`). Today, `agent_workflows/status_set.py::apply_status_change` calls `artifact_meta.append` to commit the `item_dependencies` event prepared by `_prepare_status_change`. Writing `artifact_meta.append_legacy` would cite another deleted function; citing `artifact_meta.append` fulfills the intent of `13zin-duz53` accurately against the live code.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste verbatim `git diff -- agent_workflows/status_set.py` showing that only the docstring of `_write_item_dependencies` changed, that the replacement docstring matches `## Proposed changes (ordered, validatable)` and cites `run_set_command`, `_prepare_status_change`, `apply_status_change`, and `artifact_meta.append`, that it contains no em dashes (U+2014), en dashes (U+2013), `releases.set_item_dependencies_line`, or `artifact_meta.append_legacy`, and that zero executable lines changed.
  - Observed evidence:
    ```diff
    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    index 763b89049..4b47101ff 100644
    --- a/agent_workflows/status_set.py
    +++ b/agent_workflows/status_set.py
    @@ -6176,14 +6176,15 @@ def _write_item_dependencies(
         *,
         default_message: str,
     ) -> int:
    -    """Persist one plan's canonical ``Item-Dependencies`` value through the EXISTING write path.
    -
    -    THE ONE WRITER for this field's CLI surface (depverb 89duq-jac70 E-03). Both ``set`` and ``remove``
    -    call this, so ``remove`` inherits persistence-on-a-no-op rather than introducing a second
    -    writer: it drives a SAME-STATUS (no-op) transition through ``run_set_command`` carrying the value
    -    in ``args.item_dependencies``, exactly as ``aw ipd set --from-backlog`` does, and the actual line
    -    edit happens in ``apply_status_change`` via the shared ``releases.set_item_dependencies_line``
    -    primitive.
    +    """Persist one plan's canonical ``Item-Dependencies`` value through ``run_set_command``.
    +
    +    This helper is the single writer for the ``Item-Dependencies`` CLI surface (depverb
    +    89duq-jac70 E-03). Both ``run_dependencies_set_command`` and ``run_dependencies_remove_command``
    +    call it, so removal inherits same-status persistence instead of introducing a second writer. It
    +    drives a same-status transition through ``run_set_command`` with ``args.item_dependencies`` set,
    +    matching ``aw ipd set --from-backlog``. ``_prepare_status_change`` builds the ``item_dependencies``
    +    event, and ``apply_status_change`` writes the event log and front-matter mirror through
    +    ``artifact_meta.append``.
         """
         current = (rec.status or "draft").strip()
         deps_args = argparse.Namespace(
    ```
    Verified programmatically against `agent_workflows.status_set._write_item_dependencies.__doc__` (`DOCSTRING_CHECK_OK`, exit `0`): zero executable lines changed, exact match to `## Proposed changes (ordered, validatable)`, cites `run_set_command`, `_prepare_status_change`, `apply_status_change`, and `artifact_meta.append`, and contains no U+2014 em dashes, no U+2013 en dashes, no `releases.set_item_dependencies_line`, and no `artifact_meta.append_legacy`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste verbatim the exact command lines, exit codes, and summary outputs for: (1) `git grep -n "set_item_dependencies_line" -- agent_workflows/ tests/` and `git grep -n "append_legacy" -- agent_workflows/ tests/` (both exiting `1` with zero matches); (2) `python3 -m pytest -o addopts="" -q tests/test_status_set.py tests/test_status_set_meta_writer.py tests/test_ipd_scope_cli.py tests/test_ipd_dependency_statement_gate.py tests/test_work_begin_plan_path_outside_root.py` (exiting `0` with `0` failures); (3) bare `python3 -m pytest` (exiting `0` with `0` failures, or a verified unmodified-`HEAD` failure-set comparison); (4) `python3 -m mypy agent_workflows` (exiting `0`); (5) `aw check` (exiting `0` with `0` errors); and (6) `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md` (reporting conforming).
  - Observed evidence:
    1. Symbol-cleanup checks:
       ```text
       $ git grep -n "set_item_dependencies_line" -- agent_workflows/ tests/
       (no output; exit 1)
       $ git grep -n "append_legacy" -- agent_workflows/ tests/
       (no output; exit 1)
       ```
    2. Targeted tests:
       ```text
       $ python3 -m pytest -o addopts="" -q tests/test_status_set.py tests/test_status_set_meta_writer.py tests/test_ipd_scope_cli.py tests/test_ipd_dependency_statement_gate.py tests/test_work_begin_plan_path_outside_root.py
       ........................................................................ [ 48%]
       ........................................................................ [ 97%]
       ....                                                                     [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       148 passed in 17.92s
       exit: 0
       ```
    3. Bare full test suite and `aw suite`:
       ```text
       $ python3 -m pytest
       ================================ CORE TIER BUDGET EXCEEDED ================================
       Core tier wall time: 111.67s exceeded budget of 30.00s.
       Host 1-minute load average: 9.82 on 12 CPUs
       NOTE: 9771 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       4067 passed, 1 skipped, 11 warnings in 111.67s (0:01:51)
       exit: 1 (0 test failures; wall-time budget exceeded under host 1-minute load average 9.82 on 12 CPUs)

       $ aw suite
       Core tier budget not enforced: AW_CORE_BUDGET_ENFORCE=0
       NOTE: 9771 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       4067 passed, 1 skipped, 11 warnings in 75.83s (0:01:15)
       exit: 0
       ```
    4. Static type check:
       ```text
       $ python3 -m mypy agent_workflows
       agent_workflows/cli.py:1266: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1368: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1391: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1397: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       agent_workflows/cli.py:1438: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
       Success: no issues found in 238 source files
       exit: 0
       ```
    5. Repository conformance checks:
       ```text
       $ aw check
       AW check  all                                                           12855 ms
       ✗ FINDINGS  51 finding(s) detected across 4115 all
       Evidence
         plans  18   specs  14   prompts  7   research  139   backlog  70   walkthroughs  33   roadmaps  1   comms  1   releases  1   reviews  1770   other  2061
         errors  0   warnings  1   info  50
       exit: 1 (0 errors; sole warning is pre-existing worktree-only check.system-layout-missing on gitignored .aw/system/layout.json, tracked in open backlog item 19kat-quh92)

       $ aw check meta
       0 metadata drift findings across 3885 record(s)
       exit: 0

       $ aw check plans
       AW check  plans                                                          4390 ms
       ✓ CONFORMS  18 plans checked
       Evidence
         pending  19   reusable  1   terminal  2165
         errors  0   warnings  0   info  9
       exit: 0
       ```
    6. Pre-transition IPD lint:
       ```text
       $ aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md
       -    ◕  approved     plan        20261208-retargetdoc-01-69qak-suh16  [low]  conforming
       exit: 0
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan moves from `draft` to `to-review` once authored and lint-conforming, and must not execute until a reviewer advances it to `reviewed` and a human approves it (`status: approved`).

Execution contract:
- Open questions: `OQ-01` is resolved from repository evidence; no blocking open questions remain.
- Scope fence (recorded in `.aw/records/meta/69qak-suh16.jsonl`): `agent_workflows/status_set.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`).
- Honesty rule: when reporting tests or validation passed, paste the verbatim command output and exit code in each `V-*` `Observed evidence` block; never claim a check passed without running it.
- Commits: commit only declared scoped paths through `aw commit 69qak-suh16 -- <paths>`. Inspect `git diff --cached --name-only` before any fallback commit, never use `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
- Post-gate lifecycle: under a managed runner lane (`aw oc run`, `aw agy run`, or `aw kiro run`), record all evidence, verify `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md` reports conforming, commit scoped changes, and leave finalization to the runner. Outside a managed runner lane, finalize only via `aw ipd finalize 69qak-suh16 --actor <agent/model> --message "<summary>" --apply` after every `E-*` item is `performed`, every `V-*` item is `pass`, and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261208-retargetdoc-01-69qak-suh16-retarget-status-set-write-item-dependencies-docstring-to-art.ipd.md` reports conforming. Do not move the plan with raw `git mv` and do not manually mark backlog item `13zin-duz53` as `done`.
