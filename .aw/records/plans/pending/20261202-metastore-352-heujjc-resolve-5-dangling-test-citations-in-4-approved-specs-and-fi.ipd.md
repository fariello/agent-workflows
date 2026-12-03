# IPD: Resolve 5 dangling test citations in 4 approved specs and fix check_spec_test_citations_for_text

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), `tests/test_check_engine_test_citation.py::TestCheckEngineTestCitation::test_live_repository_is_clean` failed on the migrated clone with 5 `check.test-citation-dangling` findings across 4 approved specs (backlog `lern3a`): `6m4kow` citing deleted `tests/test_run_flag_surface.py`, `w15vzb` citing deleted `tests/test_runner_profiles_e2e.py`, `r07vma` citing deleted `tests/test_orchestrator_probe.py`, and `llbr2b` citing deleted `tests/test_lane_tool_identity.py` and `tests/test_runner_item_dependencies.py` (all 5 test files were removed in commit `19313eed7`). Before migration, `agent_workflows/check_engine.py::check_spec_test_citations_for_text` called `artifact_meta.split_history_section(text)[0]`, which truncated everything below each spec's top-of-file `## Workflow history` heading and hid these 5 citations; once `m0001` removes inline `## Workflow history` sections, the full normative bodies are scanned.
- Scope: First, update the 5 deleted `tests/test_*.py` citations in the 4 approved specs (`6m4kow`, `w15vzb`, `r07vma`, `llbr2b`) to verified surviving test files (`tests/test_spec_review_attestation.py` for `6m4kow`, `tests/test_runner_profiles.py` or honest retired-suite prose for `w15vzb`, and `tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, `tests/test_orchestrator_probe_quotes.py` for `r07vma`) or honest retired-test prose (`llbr2b`) without changing normative obligations, and record a dated history note on each spec via `aw specs note`. Second, fix `agent_workflows/check_engine.py::check_spec_test_citations_for_text` to scan both `hist_section.before_heading` and `hist_section.block.body` from `artifact_meta.split_history_section(text)` (exempting only the `## Workflow history` section rather than discarding everything after it). Third, add a behavioral regression test in `tests/test_check_engine_test_citation.py` exercising `check_spec_test_citations_for_text` directly on spec text with a top-of-file `## Workflow history` followed by `## Requirements` so it runs identically on schema-1 `main` and switched schema-2 trees. Fourth, verify pre-commit-cache `ruff 0.4.4`, `mypy`, and targeted tests, commit the 6 `main` files, reconcile `.aw/system/cutover/metastore-code.cutover.patch` in scratch, and run final validation.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-352-heujjc-resolve-5-dangling-test-citations-in-4-approved-specs-and-fi.ipd.md, .aw/records/specs/approved/20260904-6m4kow-01-6m4kow-cross-type-review.spec.md, .aw/records/specs/approved/20260912-w15vzb-01-w15vzb-per-action-model-selection.spec.md, .aw/records/specs/approved/20260919-r07vma-01-r07vma-orchestrator-conformance-parser-and-repair-loop.spec.md, .aw/records/specs/approved/20260920-llbr2b-01-llbr2b-lifecycle-automation-policy.spec.md, agent_workflows/check_engine.py, tests/test_check_engine_test_citation.py, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:k40g6i
- Status: approved
- Review-Depth: standard
- Readiness: go-pending-approval
- Short-Description: Resolve 5 dangling test-file citations in specs 6m4kow, w15vzb, r07vma, and llbr2b and strip only Workflow history in check_spec_test_citations_for_text
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: lern3a
- Blocks-Release: next
- Set: metastore
- Order: 352
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: heujjc
- Approval: 2026-12-03, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003 FIXED
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Clear all 5 pre-existing dangling test-file citations in approved specs `6m4kow`, `w15vzb`, `r07vma`, and `llbr2b` and fix `check_spec_test_citations_for_text` to exclude only the `## Workflow history` section via `artifact_meta.split_history_section`, so `tests/test_check_engine_test_citation.py` passes cleanly on both `main` and migrated schema-2 clones.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: update the 5 stale citations in the 4 approved specs

- [ ] E-01 Update the 5 deleted `tests/test_*.py` citations in the 4 approved specs (preserving every normative requirement and recording an `aw specs note` on each spec):
  1. `.aw/records/specs/approved/20260904-6m4kow-01-6m4kow-cross-type-review.spec.md` (line 43, R-15 table row): replace the deleted `tests/test_run_flag_surface.py::TypeScopedReviewSweepTests` citation with the verified surviving test file `tests/test_spec_review_attestation.py` (which tests `sweep_review_candidates_for_type`) and honest retired-test prose if noting `TypeScopedReviewSweepTests` (retired in `19313eed7`), with zero nonexistent `tests/test_*.py` paths.
  2. `.aw/records/specs/approved/20260912-w15vzb-01-w15vzb-per-action-model-selection.spec.md` (line 115): replace the deleted `tests/test_runner_profiles_e2e.py` citation with the verified surviving module `tests/test_runner_profiles.py` (or honest retired-test prose naming the retired runner-profiles end-to-end suite without a nonexistent `tests/test_*.py` path).
  3. `.aw/records/specs/approved/20260919-r07vma-01-r07vma-orchestrator-conformance-parser-and-repair-loop.spec.md` (line 441): replace the deleted `tests/test_orchestrator_probe.py` citation with the three verified surviving split probe test modules (`tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, and `tests/test_orchestrator_probe_quotes.py`).
  4. `.aw/records/specs/approved/20260920-llbr2b-01-llbr2b-lifecycle-automation-policy.spec.md` (lines 217 and 721): replace the two deleted historical-note citations (`tests/test_lane_tool_identity.py` and `tests/test_runner_item_dependencies.py`, both removed in `19313eed7`) with honest historical prose (for example "the retired lane-tool-identity test suite" and "the retired runner-item-dependencies test suite") so they no longer match `_TEST_PATH_RE`.
  5. Record a factual note via `aw specs note <path> --message "Sync retired test-file citation(s) (lern3a / heujjc)"` on each of the 4 specs (note: `aw specs note` has no `--no-commit` flag and does not auto-commit).
  - Depends on: none
  - Expected outcome: Zero dangling `tests/test_*.py` paths remain anywhere outside `## Workflow history` across all tracked `.spec.md` files, and `aw specs check` passes cleanly.
  - Execution state: pending

### Task group 2: fix `check_spec_test_citations_for_text` and add regression test

- [ ] E-02 Update `agent_workflows/check_engine.py::check_spec_test_citations_for_text` to reuse the canonical fence-aware `artifact_meta.split_history_section(text)` result (`hist_section = _meta.split_history_section(text)` and `normative_body = hist_section.before_heading + "\n" + hist_section.block.body`) instead of taking only `[0]` (`before_heading`), so the `## Workflow history` section alone is excluded while every normative section before and after it is scanned.
  - Depends on: E-01
  - Expected outcome: `check_spec_test_citations_for_text` scans the full normative body both before and after `## Workflow history`, while keeping dated notes inside `## Workflow history` exempt via the canonical `artifact_meta` history grammar.
  - Execution state: pending

- [ ] E-03 Update `tests/test_check_engine_test_citation.py` to add a behavioral test invoking `check_engine.check_spec_test_citations_for_text(repo, spec_path, spec_text)` on explicit spec Markdown containing a top-of-file `## Workflow history` section followed by a normative `## Requirements` section (passing explicit text so the test exercises inline `## Workflow history` identically on schema-1 `main` and on switched schema-2 trees where `RecordBuilder` writes history to `meta/<id6>.jsonl`) proving that:
  1. A nonexistent `tests/test_missing_after_history.py` cited in `## Requirements` after `## Workflow history` IS flagged with `check.test-citation-dangling` (`severity == "error"`).
  2. A nonexistent `tests/test_only_in_history.py` cited strictly inside `## Workflow history` remains exempt.
  3. Verify pre-commit-cache `ruff 0.4.4` (matching `.pre-commit-config.yaml` `rev: v0.4.4`, not venv `ruff 0.16.3` on `PATH`) `check`, `check --select F811 --target-version py312`, and `format --check` on `agent_workflows/check_engine.py` and `tests/test_check_engine_test_citation.py`, plus `python3 -m mypy agent_workflows`; run `python3 -m pytest -m "" tests/test_check_engine_test_citation.py` and `aw specs check` (0 failed); then commit the 6 `main` files via `aw commit heujjc -- .aw/records/specs/approved/20260904-6m4kow-01-6m4kow-cross-type-review.spec.md .aw/records/specs/approved/20260912-w15vzb-01-w15vzb-per-action-model-selection.spec.md .aw/records/specs/approved/20260919-r07vma-01-r07vma-orchestrator-conformance-parser-and-repair-loop.spec.md .aw/records/specs/approved/20260920-llbr2b-01-llbr2b-lifecycle-automation-policy.spec.md agent_workflows/check_engine.py tests/test_check_engine_test_citation.py` so `HEAD` holds E-01 through E-03 before E-04 reconciles `.aw/system/cutover/metastore-code.cutover.patch`.
  - Depends on: E-01, E-02
  - Expected outcome: Pre-commit-cache `ruff 0.4.4`, `mypy`, all citation tests (including `test_live_repository_is_clean`), and `aw specs check` pass on `main`, and the 6 `main` files are committed to `HEAD`.
  - Execution state: pending

### Task group 3: reconcile cutover code patch and final validation

- [ ] E-04 Reconcile `.aw/system/cutover/metastore-code.cutover.patch` against `HEAD` inside `.aw/state/heujjc/scratch`:
  1. Run `git worktree add --detach .aw/state/heujjc/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index` (reconciling any line-offset shift in `agent_workflows/check_engine.py`).
  2. Inside `.aw/state/heujjc/scratch`, verify pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) passes on `agent_workflows/check_engine.py` and `tests/test_check_engine_test_citation.py`, and run `(cd .aw/state/heujjc/scratch && AW_NO_REEXEC=1 PYTHONPATH=. python3 -m pytest -o addopts="" -m "" -v tests/test_check_engine_test_citation.py)` (0 failed).
  3. Stage scratch changes (`git -C .aw/state/heujjc/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/heujjc/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, confirm `git diff -- .aw/system/cutover/metastore-code.cutover.patch` updates only `agent_workflows/check_engine.py` patch headers/hunks (no unintended file drift), and remove `.aw/state/heujjc/scratch` via `git worktree remove --force .aw/state/heujjc/scratch`.
  - Depends on: E-03
  - Expected outcome: `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on `HEAD` plus docs patch with only `check_engine.py` hunks updated, `tests/test_check_engine_test_citation.py` passes on the switched tree, and `.aw/state/heujjc/scratch` is removed.
  - Execution state: pending

- [ ] E-05 Run `python3 -m pytest -m "" tests/test_check_engine_test_citation.py`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, `aw specs check`, and the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: All targeted tests, `aw specs check`, both cutover patch guard suites, and bare core `pytest` exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Full-corpus scan of all `.aw/records/specs/**/*.spec.md` files via `artifact_meta.split_history_section(text)` (`before_heading + "\n" + block.body`) confirmed these 5 citations across `6m4kow`, `w15vzb`, `r07vma`, and `llbr2b` are the ONLY dangling test-file citations in the entire repository.
- All 5 cited files (`tests/test_run_flag_surface.py`, `tests/test_runner_profiles_e2e.py`, `tests/test_orchestrator_probe.py`, `tests/test_lane_tool_identity.py`, `tests/test_runner_item_dependencies.py`) were deleted in commit `19313eed7`. Verified surviving replacements exist on disk for `6m4kow` (`tests/test_spec_review_attestation.py` covering `sweep_review_candidates_for_type`), `w15vzb` (`tests/test_runner_profiles.py`), and `r07vma` (`tests/test_orchestrator_probe_payload.py`, `tests/test_orchestrator_probe_scope.py`, and `tests/test_orchestrator_probe_quotes.py`).
- `artifact_meta.split_history_section(text)` already returns `HistorySection(before_heading, block, has_heading)` where `block.body` holds everything after `## Workflow history` using the canonical fence-aware grammar (and remains available in `.aw/system/cutover/metastore-code.cutover.patch`).
- `aw specs note <path> --message "..."` writes to the spec file (and gitignored `.aw/records/history.jsonl`), does not auto-commit, and has no `--no-commit` option.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (cached in the local pre-commit cache, distinct from `ruff 0.16.3` on `PATH`) and runs `static-type-gate-commit` (`mypy`) on staged `agent_workflows/*.py`.
- `tests/test_check_engine_test_citation.py` has no `pytestmark` (it is not `pytest.mark.core`), so bare `python3 -m pytest` deselects it per `conftest.py::pytest_collection_modifyitems`; verifying it requires naming the file explicitly (for example `python3 -m pytest -m "" tests/test_check_engine_test_citation.py`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `lern3a`) and `agent_workflows/check_engine.py::check_spec_test_citations_for_text:10489-10527` | `split_history_section(text)[0]` discarded `block.body` below top-of-file `## Workflow history`, masking 5 deleted `tests/test_*.py` citations in specs `6m4kow`, `w15vzb`, `r07vma`, and `llbr2b` until `m0001` stripped inline `## Workflow history`. |

## Proposed changes (ordered, validatable)

1. E-01: Update the 5 stale test citations in specs `6m4kow`, `w15vzb`, `r07vma`, and `llbr2b` and append an `aw specs note` to each.
2. E-02: Fix `agent_workflows/check_engine.py::check_spec_test_citations_for_text` to scan `hist_section.before_heading + "\n" + hist_section.block.body` from `artifact_meta.split_history_section(text)`.
3. E-03: Add regression test in `tests/test_check_engine_test_citation.py`, verify pre-commit-cache `ruff 0.4.4`, `mypy`, citation tests, and `aw specs check` on `main`, and commit the 6 `main` files to `HEAD`.
4. E-04: Reconcile `.aw/system/cutover/metastore-code.cutover.patch` in `.aw/state/heujjc/scratch` under pre-commit-cache `ruff 0.4.4`, verify `tests/test_check_engine_test_citation.py` in scratch and minimal patch diff, and remove scratch.
5. E-05: Run targeted tests, `aw specs check`, both cutover patch guards, and bare core `pytest`.

```mermaid
flowchart TD
    A["check_spec_test_citations_for_text calls artifact_meta.split_history_section"] --> B["Join before_heading + block.body (skip only ## Workflow history)"]
    B --> C{"_TEST_PATH_RE matches tests/test_*.py?"}
    C -->|File missing on disk| D["Emit check.test-citation-dangling (error)"]
    C -->|File exists on disk| E["No finding"]
    C -->|No match| E
```

## Deferred / out of scope (with reason)

- Converting 5 post-migration live-corpus tests inside `.aw/system/cutover/metastore-code.cutover.patch` (Order 353, `mozn7l`, backlog `wi0btu`).
  - Carrier: mozn7l

## Scope check

- Over-scope: none. Updates only the 5 stale citations in the 4 cited specs, the `check_spec_test_citations_for_text` history-strip bug, its test module, and the code-patch rebase.
- Under-scope: none. Confirmed by full-corpus scan via `split_history_section` that zero other specs have dangling test citations.

## Required tests / validation

- On `main` (E-03): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`), `python3 -m mypy agent_workflows`, `python3 -m pytest -m "" tests/test_check_engine_test_citation.py`, and `aw specs check`
- Inside `.aw/state/heujjc/scratch` (E-04): pre-commit-cache `ruff 0.4.4` (`check`, `check --select F811 --target-version py312`, `format --check`) and `AW_NO_REEXEC=1 PYTHONPATH=. python3 -m pytest -o addopts="" -m "" -v tests/test_check_engine_test_citation.py`
- Final validation (E-05): `python3 -m pytest -m "" tests/test_check_engine_test_citation.py`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, `aw specs check`, and bare `python3 -m pytest`

## Spec / documentation sync

- Updates 4 approved specifications (`6m4kow`, `w15vzb`, `r07vma`, `llbr2b`) solely to repair 5 deleted test-file citations (with `aw specs note` history records) and preserves all normative requirements.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/approved/` (or `git show HEAD -- .aw/records/specs/approved/`) showing all 5 stale citations repaired and `aw specs note` entries added on `6m4kow`, `w15vzb`, `r07vma`, and `llbr2b`, plus `aw specs check` output (exit 0).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` (or `git show HEAD -- agent_workflows/check_engine.py`) showing `check_spec_test_citations_for_text` scanning `hist_section.before_heading + "\n" + hist_section.block.body` via `artifact_meta.split_history_section(text)`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pre-commit-cache `ruff --version` (`0.4.4`), `ruff check`, `ruff check --select F811 --target-version py312`, and `ruff format --check` outputs (exit 0), `python3 -m mypy agent_workflows` output (exit 0), `python3 -m pytest -m "" tests/test_check_engine_test_citation.py -v` output (0 failed) showing both the new top-of-file-history test and `test_live_repository_is_clean` passing, `aw specs check` output (exit 0), plus the intermediate 6-file `aw commit heujjc` output and `git log -1 --stat`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `BASE`, pre-commit-cache `ruff --version` (`0.4.4`) `check`/`F811`/`format --check` outputs inside scratch (exit 0), scratch-tree `tests/test_check_engine_test_citation.py` output (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` confirming only `agent_workflows/check_engine.py` hunks updated, and `git worktree list` confirming `.aw/state/heujjc/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest -m "" tests/test_check_engine_test_citation.py`, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, `aw specs check`, and bare `python3 -m pytest` (or `aw suite`) summary outputs (all 0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:k40g6i` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` declares this plan, the 4 approved specs (`6m4kow`, `w15vzb`, `r07vma`, `llbr2b`), `agent_workflows/check_engine.py`, `tests/test_check_engine_test_citation.py`, and `.aw/system/cutover/metastore-code.cutover.patch`; justify any necessary out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` at finalize. Perform switched-tree verification strictly inside `.aw/state/heujjc/scratch`. Never weaken an existing test assertion. Honesty rule: paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit heujjc -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
