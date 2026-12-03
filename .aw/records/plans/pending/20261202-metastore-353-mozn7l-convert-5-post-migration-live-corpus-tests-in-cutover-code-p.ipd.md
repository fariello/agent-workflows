# IPD: Convert 5 post-migration live-corpus tests in cutover code patch

- Date: 2026-12-02
- Kind: child
- Concern: During rehearsal plan `5qyba0` (`run-20261202T185923Z-2748870`), 5 live-corpus tests failed in post-migration `make test-all` on the migrated schema-2 clone because they still inspect migrated `.aw/records/` Markdown files for removed legacy inline bullet metadata or `## Workflow history` sections, or pass `REPO_ROOT` whose migrated logs shadow synthetic in-memory fixtures (backlog `wi0btu`): (1) `tests/test_ipd_lint.py::ReadinessRequiredTests.test_every_nonterminal_plan_at_gated_status_carries_readiness` calls `ipd_lint.lint_text` without log state (50 false `IPD-M113` failures); (2) `tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4.test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies` calls `ipd_lint.orchestrator_row_conformance(text)` without log state (`len(res.rows) == 0`) and asserts raw inline `"Item-Dependencies: ..."` text on `h9cbn4`; (3) `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_e05_spec_5_5_table_owner_ids_resolve` (and `test_e05_spec_5_5_checker_rejects_stale_owner`) regex-matches `- Order:` and `- Set:` and reads `loose_status` from raw plan Markdown in `_spec_5_5_owner_problems_scan`; (4) `tests/test_history_order.py::DerivationIsUnchangedTests.test_whole_tree_derivation_is_unchanged` reads `loose_id` and `ipd_lifecycle.derive_plan_status(text)` from raw migrated terminal plan text instead of schema-2 mirror identity and log history; and (5) `tests/test_review_record_classifier.py::TestPerItemRegression` (and `TestClearedNoGoVerdictShapes.test_a3ugp1_and_sibling_shapes_approval_refusals`) passes `REPO_ROOT` to `plan_readiness.approval_refusals(...)`, causing real migrated `.aw/records/meta/<id6>.jsonl` logs (`ycg597.jsonl`, `nwrb0j.jsonl`, `gv36a7.jsonl`, `a3ugp1.jsonl`) in `REPO_ROOT` to shadow synthetic in-memory `plan_text` fixtures.
- Scope: Create an isolated `HEAD`-based scratch worktree (`.aw/state/mozn7l/scratch`) with `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` applied. Update those 5 test modules inside the scratch worktree so each passes on migrated schema-2 repositories without introducing any new pre-migration schema-1 refusal outside `x1mmdp` F-03 during `5qyba0` E-02 and `cxxmyv` E-09. Format and lint all 5 modified files with pre-commit-cache `ruff 0.4.4`, verify both unmigrated schema-1 and migrated schema-2 behavior inside scratch with `AW_NO_REEXEC=1 PYTHONPATH=.`, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, confirm only those 5 test modules changed in the patch diff, and remove the scratch worktree. Finally, verify the cutover patch guards and bare core `pytest` in the executing checkout. Make no live edits to the 5 test modules in the executing checkout.
- Scope-Paths: .aw/records/plans/pending/20261202-metastore-353-mozn7l-convert-5-post-migration-live-corpus-tests-in-cutover-code-p.ipd.md, .aw/system/cutover/metastore-code.cutover.patch
- Item-Dependencies: executed:heujjc
- Status: approved
- Readiness: go-pending-approval
- Review-Depth: standard
- Short-Description: Convert 5 live-corpus tests in metastore-code.cutover.patch to read schema-2 metadata logs under ruff 0.4.4
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: wi0btu
- Blocks-Release: next
- Set: metastore
- Order: 353
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: mozn7l
- Approval: 2026-12-03, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-03 approved (aw set): status set to approved
- 2026-12-03 reviewed (aw set): /plan-review: APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-12-03 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004
- 2026-12-03 to-review (aw set): Authored review-ready metastore closeout prerequisite plan ahead of 5qyba0 and cxxmyv
- 2026-12-03 draft (antigravity/gemini): created.

## Goal

Update the 5 post-migration live-corpus test modules inside `.aw/system/cutover/metastore-code.cutover.patch` so all 5 pass against migrated schema-2 `.aw/records/meta/<id6>.jsonl` logs without weakening any regression guard and without adding any unlisted pre-migration schema-1 refusal outside `x1mmdp` F-03 during `5qyba0` E-02 and `cxxmyv` E-09.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: prepare scratch worktree and convert the 5 tests

- [ ] E-01 Create a detached scratch worktree at `.aw/state/mozn7l/scratch`: run `git worktree add --detach .aw/state/mozn7l/scratch HEAD`, apply `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index`, record `BASE=$(git write-tree)`, and apply `.aw/system/cutover/metastore-code.cutover.patch` via `git apply --index`.
  - Depends on: none
  - Expected outcome: Scratch worktree cleanly holds `HEAD` + docs patch (`BASE`) + code patch ready for targeted edits.
  - Execution state: pending

- [ ] E-02 Inside `.aw/state/mozn7l/scratch`, update the first 3 live-corpus tests to read schema-2 log metadata through canonical `artifact_meta` and `ipd_lint` APIs while preserving pre-migration schema-1 compatibility for non-F-03 tests:
  1. `tests/test_ipd_lint.py::ReadinessRequiredTests.test_every_nonterminal_plan_at_gated_status_carries_readiness`: check `(migrations_chain.read_metadata_schema(REPO_ROOT) or 1) >= 2` (importing `agent_workflows.migrations.chain` as `migrations_chain` and `agent_workflows.selectors` as `selectors`). When schema >= 2, wrap the loop in `with selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized():` and call `L.lint_file(plan, checkpoint="author", suppress_s408=True)` so `ipd_lint._meta_context_and_state_map` caches the `State` map once and loads `Readiness` from `.aw/records/meta/<id6>.jsonl`. When schema < 2, keep `L.lint_text(text, checkpoint="author", directory=plan.parent.name)` so `5qyba0` E-02 and `cxxmyv` E-09 stay green (this test is not in `x1mmdp` F-03).
  2. `tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4.test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies`: check `(migrations_chain.read_metadata_schema(REPO_ROOT) or 1) >= 2`. When schema >= 2, wrap in `with artifact_meta.scan_once(), artifact_meta.ephemeral_if_uninitialized():` using `ctx = artifact_meta.legacy_context(REPO_ROOT)`; load `parent_state = artifact_meta.read("d1u4sy", project_context=ctx)`, parse `doc = lint.parse(text, state=parent_state, path=parent_path)`, call `lint.orchestrator_row_conformance(text, doc=doc)`, load `child_state = artifact_meta.read("h9cbn4", project_context=ctx)`, and assert `{edge["raw"] for edge in child_state.fields["item_dependencies"]}` equals `{"executed:dpdyed", "executed:r3xk1f", "executed:0xmk4e", "executed:68uhp0"}`. When schema < 2, preserve the legacy `lint.orchestrator_row_conformance(text)` and inline `Item-Dependencies:` check so `5qyba0` E-02 and `cxxmyv` E-09 stay green (this test is not in `x1mmdp` F-03).
  3. `tests/test_fixfirst_end_to_end.py::_spec_5_5_owner_problems_scan`: inside the existing `selectors.scan_once(), _meta.scan_once(), _meta.ephemeral_if_uninitialized()` context, load `plan_state = _meta.read(cited_id, project_context=_meta.legacy_context(repo_root))` and read `plan_state.order_nn` (int), `plan_state.set_id` (str), and `plan_state.status` (str) instead of regex-matching `- Order:` and `- Set:` or reading `loose_status` from raw plan Markdown. This fixes both `test_e05_spec_5_5_table_owner_ids_resolve` and `test_e05_spec_5_5_checker_rejects_stale_owner` (both are already listed in `x1mmdp` F-03 rows 12 and 13 for pre-migration schema-1 refusal).
  - Depends on: E-01
  - Expected outcome: All 3 live-corpus tests read real log metadata (`readiness`, `kind`, `order_nn`, `set_id`, `status`, `item_dependencies`) from `.aw/records/meta/<id6>.jsonl` on a migrated schema-2 tree, while the 2 non-F-03 tests remain green on unmigrated schema-1.
  - Execution state: pending

- [ ] E-03 Inside `.aw/state/mozn7l/scratch`, update the remaining 2 test modules:
  1. `tests/test_history_order.py::_compare_plan_derivations`: check `(migrations_chain.read_metadata_schema(root) or 1) >= 2` (reusing the existing `migrations_chain` import). When schema >= 2, wrap the scan in `with artifact_meta.scan_once(), artifact_meta.ephemeral_if_uninitialized():` with `ctx = artifact_meta.legacy_context(root)`, resolve each terminal plan's `id6` via `artifact_meta.read_mirror_id6(text) or artifact_meta.read_text(text).id6 or None`, read `events = artifact_meta.history(id6, project_context=ctx)`, reconstruct the migrated legacy history lines (`[str(ev["line"]) for ev in events if ev.get("op") == "legacy" and ev.get("source") == "history" and ev.get("line")]`) through `il._plan_status_events("## Workflow history\n\n" + "\n".join(legacy_lines) + "\n")` (preserving newest-first reversal), append any post-migration `op == "transition"` events as `(str(ev.get("at") or "")[:10], str(ev.get("to") or ""), str(ev.get("actor") or ""))`, and pass the oldest-first `(date, status, actor)` list to `il.derive_status_from_events(...)`. When schema < 2, keep `id6 = artifact_meta.read_text(text).loose_id` and `derived = il.derive_plan_status(text)` so `5qyba0` E-02 and `cxxmyv` E-09 stay green (this test is not in `x1mmdp` F-03). Preserve the `>= 700` baseline floor and `>= 95%` coverage check in `test_whole_tree_derivation_is_unchanged`.
  2. `tests/test_review_record_classifier.py::TestPerItemRegression` (`test_ycg597_tooled_line_does_not_shadow_a_reject`, `test_nwrb0j_review_word_label_on_a_non_review_act_is_not_a_verdict`, and `test_gv36a7_out_of_vocab_verdict_is_unknown_not_negative`) and `TestClearedNoGoVerdictShapes.test_a3ugp1_and_sibling_shapes_approval_refusals`: pass an isolated empty `Path(td)` from `tempfile.TemporaryDirectory()` instead of `REPO_ROOT` to `plan_readiness.approval_refusals(...)`. Because `plan_readiness._read_readiness_and_review` falls back to inline `newest_verdict(plan_text)` when `meta/<id6>.jsonl` does not exist in `repo_root`, an empty temp directory prevents real migrated backlog logs in `REPO_ROOT/.aw/records/meta/` (`ycg597.jsonl`, `nwrb0j.jsonl`, `gv36a7.jsonl`, and `a3ugp1.jsonl`) from shadowing synthetic in-memory fixtures on both schema-1 and schema-2 repositories.
  - Depends on: E-01
  - Expected outcome: Both `tests/test_history_order.py` and `tests/test_review_record_classifier.py` pass on both unmigrated schema-1 and migrated schema-2 repositories with all regression assertions intact.
  - Execution state: pending

### Task group 2: verify under `ruff 0.4.4` and dual-schema probes, regenerate code patch, and validate

- [ ] E-04 Inside `.aw/state/mozn7l/scratch`:
  1. Locate the pre-commit-cache `ruff 0.4.4` binary matching `.pre-commit-config.yaml` (`rev: v0.4.4`; bare `ruff` on `PATH` is newer and MUST NOT be used), confirm `"$RUFF" --version` prints `ruff 0.4.4`, and verify `check`, `check --select F811 --target-version py312`, `format --check`, end-of-file newline, and trailing-whitespace all pass with 0 findings on all 5 modified test files.
  2. With `AW_NO_REEXEC=1 PYTHONPATH=.` inside `.aw/state/mozn7l/scratch`, verify BOTH schema regimes:
     - **Unmigrated schema-1 check (`5qyba0` E-02 / `cxxmyv` E-09 invariant):** run `pytest -o addopts="" -m ""` on `tests/test_ipd_lint.py`, `tests/test_orchestrator_shape_composed.py`, `tests/test_history_order.py`, and `tests/test_review_record_classifier.py` (confirming 0 failures across all 4 modules, including the live-corpus tests), and confirm `tests/test_fixfirst_end_to_end.py` fails only on the 2 expected `x1mmdp` F-03 `MetadataSchemaError` tests (`test_e05_spec_5_5_table_owner_ids_resolve` and `test_e05_spec_5_5_checker_rejects_stale_owner`).
     - **Migrated schema-2 probe:** run a focused verification against a temporary migrated schema-2 repository/subset (with `metadata_schema: 2` and real `m0001_convert`-generated `.aw/records/meta/<id6>.jsonl` logs, without mutating `REPO_ROOT`) confirming all 5 updated tests (plus `test_e05_spec_5_5_checker_rejects_stale_owner` and `test_a3ugp1_and_sibling_shapes_approval_refusals`) exercise their schema-2 branches and pass with 0 failures.
  3. Stage all scratch changes (`git -C .aw/state/mozn7l/scratch add -A`), regenerate `.aw/system/cutover/metastore-code.cutover.patch` via `git -C .aw/state/mozn7l/scratch diff --cached --binary "$BASE" > .aw/system/cutover/metastore-code.cutover.patch`, verify `git diff -- .aw/system/cutover/metastore-code.cutover.patch` touches only hunks for the 5 named test files, and remove `.aw/state/mozn7l/scratch` via `git worktree remove --force .aw/state/mozn7l/scratch`.
  - Depends on: E-02, E-03
  - Expected outcome: Regenerated `.aw/system/cutover/metastore-code.cutover.patch` passes `ruff 0.4.4`, passes unmigrated schema-1 and migrated schema-2 verification for all 5 test modules, modifies only those 5 test files in the patch diff, and `.aw/state/mozn7l/scratch` is removed.
  - Execution state: pending

- [ ] E-05 In the executing checkout, confirm `git status --short` shows only `- Scope-Paths:` modified, run `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`, and run the bare core test suite (`python3 -m pytest`).
  - Depends on: E-04
  - Expected outcome: Both cutover patch guard suites and bare core pytest exit 0 with 0 failures.
  - Execution state: pending

## Project conventions discovered (Step 0)

- All 5 test files (`tests/test_ipd_lint.py`, `tests/test_orchestrator_shape_composed.py`, `tests/test_fixfirst_end_to_end.py`, `tests/test_history_order.py`, `tests/test_review_record_classifier.py`) already have hunks in `.aw/system/cutover/metastore-code.cutover.patch`. These specific live-corpus and in-memory regression methods were missed during pre-migration testing because `REPO_ROOT` is still schema 1 before `cxxmyv`.
- `5qyba0` E-02 and `cxxmyv` E-09 run `make test-all` on the switched, unmigrated schema-1 tree and permit ONLY the 25 `MetadataSchemaError` failures listed in `x1mmdp` F-03. Of these 5 modules, only `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_e05_spec_5_5_table_owner_ids_resolve` and `test_e05_spec_5_5_checker_rejects_stale_owner` appear in `x1mmdp` F-03 (rows 12 and 13). The other 4 modules must pass on both schema 1 and schema 2; use `(migrations_chain.read_metadata_schema(root) or 1) >= 2` because `agent_workflows/migrations/chain.py::read_metadata_schema` returns `None` when `metadata_schema` is absent on schema 1.
- `agent_workflows/ipd_lint.py::parse(text, *, state=..., path=...)` and `lint_file(path, ...)` load metadata from `artifact_meta` logs when `state` is supplied or `lint_file` is used; `ipd_lint._meta_context_and_state_map` caches the repo-wide IPD `State` map in `selectors.current_scan_cache()`, so multi-plan loops using `lint_file` must open `selectors.scan_once()` alongside `artifact_meta.scan_once()` and `artifact_meta.ephemeral_if_uninitialized()`.
- `agent_workflows/migrations/m0001_convert.py` stores migrated `## Workflow history` lines verbatim in file order as `{"op": "legacy", "source": "history", "position": pos, "line": raw_line}` events and stores `- Item-Dependencies:` in `fields["item_dependencies"]` as edge dicts containing `"raw"`. `agent_workflows/plan_readiness.py::_read_readiness_and_review` falls back to inline `newest_verdict(plan_text)` when `meta/<id6>.jsonl` does not exist in `repo_root`.
- `.pre-commit-config.yaml` pins `ruff-pre-commit` at `rev: v0.4.4` (bare `ruff` on `PATH` is newer). Every edited test file inside `.aw/system/cutover/metastore-code.cutover.patch` must be linted and formatted with the pre-commit-cache `ruff 0.4.4` binary. Scratch Python/pytest invocations must set `AW_NO_REEXEC=1 PYTHONPATH=.` so Python imports the patched `agent_workflows` from scratch rather than the unpatched checkout.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `5qyba0` rehearsal run `run-20261202T185923Z-2748870` (`183-5qyba0.json`, backlog `wi0btu`), `tests/test_orchestrator_shape_composed.py::TestSetBaselineAndCriterion4.test_parent_d1u4sy_rows_conform_and_coexist_with_cross_child_dependencies:391-395`, `tests/test_review_record_classifier.py::TestPerItemRegression:45-128`, `tests/test_review_record_classifier.py::TestClearedNoGoVerdictShapes.test_a3ugp1_and_sibling_shapes_approval_refusals:219-232` | Five live-corpus test modules failed or shadowed fixtures on the migrated schema-2 clone because they parsed migrated `.ipd.md` text directly for legacy inline bullets or history (`test_ipd_lint.py`, `test_orchestrator_shape_composed.py` including `h9cbn4`'s inline `Item-Dependencies:` check, `test_fixfirst_end_to_end.py`, `test_history_order.py`) or passed `REPO_ROOT` whose migrated backlog logs (`ycg597.jsonl`, `nwrb0j.jsonl`, `gv36a7.jsonl`, `a3ugp1.jsonl`) shadowed synthetic in-memory fixtures (`test_review_record_classifier.py`). |

## Proposed changes (ordered, validatable)

1. E-01: Build `.aw/state/mozn7l/scratch` on `HEAD` + docs patch (`BASE`) + code patch.
2. E-02: Update `tests/test_ipd_lint.py`, `tests/test_orchestrator_shape_composed.py`, and `tests/test_fixfirst_end_to_end.py` in scratch to read schema-2 log metadata through `lint_file` / `artifact_meta.read` while preserving schema-1 compatibility on non-F-03 tests.
3. E-03: Update `tests/test_history_order.py` and `tests/test_review_record_classifier.py` in scratch for schema-2 mirror/history derivation (with schema-1 compatibility) and empty temp-directory fixture isolation across `TestPerItemRegression` and `TestClearedNoGoVerdictShapes`.
4. E-04: Verify pre-commit-cache `ruff 0.4.4`, unmigrated schema-1 compatibility, and migrated schema-2 behavior in scratch with `AW_NO_REEXEC=1 PYTHONPATH=.`, regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$BASE`, confirm only the 5 test files changed in the patch diff, and remove scratch.
5. E-05: Verify `git status --short`, both cutover patch guards, and bare core `pytest` in the executing checkout.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with docs (BASE) and code patches"] --> E02["E-02: Update test_ipd_lint, test_orchestrator_shape_composed, test_fixfirst_end_to_end"]
    E01 --> E03["E-03: Update test_history_order and test_review_record_classifier"]
    E02 --> E04["E-04: Verify ruff 0.4.4, schema-1 and schema-2 probes"]
    E03 --> E04
    E04 --> G{"All checks clean and only 5 test files changed?"}
    G -->|No| FIX["Fix in scratch and re-verify"]
    FIX --> E04
    G -->|Yes| REGEN["Regenerate code patch against BASE and remove scratch"]
    REGEN --> E05["E-05: Run cutover patch guards and bare core pytest in executing checkout"]
```

## Deferred / out of scope (with reason)

- Adapting `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` for post-cutover schema-2 `REPO_ROOT` (Order 354, `830ru9`, backlog `g2x1a4`).
  - Carrier: 830ru9
- Full clone cutover rehearsal verifying 0 post-migration `make test-all` failures (Order 260, `5qyba0`).
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Edits only `.aw/system/cutover/metastore-code.cutover.patch` (the 5 named test modules) and this plan.
- Under-scope: none. Covers all 5 post-migration live-corpus test failures reported in backlog `wi0btu` plus the adjacent `h9cbn4` inline-bullet assertion and `a3ugp1` log-shadowing fixture in the same test modules.

## Required tests / validation

- Inside `.aw/state/mozn7l/scratch` (E-04): pre-commit-cache `ruff 0.4.4` (`--version`, `check`, `check --select F811 --target-version py312`, `format --check`), plus `AW_NO_REEXEC=1 PYTHONPATH=.` `pytest` verification on both the unmigrated schema-1 scratch tree (0 failures on the 4 non-F-03 modules; only the 2 F-03 refusals on `test_fixfirst_end_to_end.py`) and migrated schema-2 log-backed fixtures for all 5 updated tests
- In the executing checkout (E-05): `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and bare `python3 -m pytest`

## Spec / documentation sync

- N/A: Test-only cutover patch updates aligning 5 live-corpus test modules with spec `4sd62s` schema-2 metadata storage.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the recorded `BASE` tree id and `git -C .aw/state/mozn7l/scratch status --short` confirming both patches applied cleanly in scratch.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git -C .aw/state/mozn7l/scratch diff -- tests/test_ipd_lint.py tests/test_orchestrator_shape_composed.py tests/test_fixfirst_end_to_end.py` showing schema-2 log metadata reads (`lint_file` inside `selectors.scan_once()` + `_meta.scan_once()`, `artifact_meta.read` for `d1u4sy` and `h9cbn4`, `artifact_meta.read` in `_spec_5_5_owner_problems_scan`) and schema-1 preservation for the 2 non-F-03 tests.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git -C .aw/state/mozn7l/scratch diff -- tests/test_history_order.py tests/test_review_record_classifier.py` showing schema-2 mirror/history derivation (with schema-1 preservation) in `_compare_plan_derivations` and isolated empty temp `repo_root` in both `TestPerItemRegression` and `TestClearedNoGoVerdictShapes`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste pre-commit-cache `ruff --version` (`ruff 0.4.4`) and check/F811/format outputs (exit 0), `AW_NO_REEXEC=1 PYTHONPATH=.` scratch-tree unmigrated schema-1 test output (0 failed on the 4 non-F-03 modules; only the 2 F-03 refusals on `test_fixfirst_end_to_end.py`), migrated schema-2 probe output for all 5 updated tests (0 failed), `git diff --stat -- .aw/system/cutover/metastore-code.cutover.patch` and patch-diff file list confirming only the 5 named test files changed in the code patch, and `git worktree list` confirming `.aw/state/mozn7l/scratch` was removed.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `git status --short` confirming only `- Scope-Paths:` changed, `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` output (0 failed), and bare `python3 -m pytest` (or `aw suite`) summary output (0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:heujjc` is satisfied; open questions: none open. Scope fence: `- Scope-Paths:` is a declaration naming only this plan and `.aw/system/cutover/metastore-code.cutover.patch`; any needed edit outside `- Scope-Paths:` must be justified at finalize with `--scope-reason` and any declared path left unmodified acknowledged with `--scope-ack`. Perform all test edits strictly inside `.aw/state/mozn7l/scratch`, never modifying the 5 test files or `.aw/system/cutover/metastore-docs.cutover.patch` in the executing checkout. Never weaken an existing regression assertion (keep the `>= 700` baseline floor and `>= 95%` coverage check in `tests/test_history_order.py`). Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit mozn7l -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, in a managed runner lane stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session run `aw ipd finalize` (never use a raw `git mv` to `executed/`).
