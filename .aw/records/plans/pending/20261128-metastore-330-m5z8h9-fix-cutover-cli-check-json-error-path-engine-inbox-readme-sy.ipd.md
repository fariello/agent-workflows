# IPD: Fix cutover CLI check JSON error path, engine inbox README sync, and IPD templates parity

- Date: 2026-11-28
- Kind: child
- Concern: Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) verified three cutover code and documentation-patch parity defects (backlog items `876ozw`, `uxbs0h`, and `65mw7f`). First (`876ozw`), `agent_workflows/cli.py::_run_check` swallows `MetadataSchemaError` in a broad `except Exception:` block and stores raw `pathlib.Path` `repo_root` values inside `CommandResult.data["repo_root"]` across five error and source-check branches, crashing `aw check all --json` on unmigrated schema-1 repositories with `TypeError: Object of type PosixPath is not JSON serializable` (`tests/test_check_severity_tally.py`). Second (`uxbs0h`), `.aw/system/cutover/metastore-docs.cutover.patch` updates `.aw/system/workflows/templates/aw-inbox-README.md` (which `agent_workflows/engine.py::collect_scaffold_members` copies into installed repositories) to post-cutover wording, but omits `.aw/inbox/README.md`, failing byte parity in `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane` (and live core guard test `tests/test_metastore_cutover_patch.py::ALLOWED_EXACT_PATHS` does not yet allow `.aw/inbox/README.md`). Third (`65mw7f`), `.aw/system/cutover/metastore-docs.cutover.patch` added a YAML mirror (matching `artifact_meta.render_in_file_mirror`) plus an extra hand-written `> Manage ... metadata` callout to `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md`, whereas `agent_workflows/ipd_authoring.py::build_skeleton` emits body-only markdown starting at `# IPD:`, breaking `tests/test_ipd_templates.py`. Resolving all three parity defects ahead of unmarked test batches U01 through U10 (`ucz8ng` through `8ath4d`) gives every downstream batch a consistent CLI, installer, and template contract.
- Scope: Work inside an isolated scratch worktree `.aw/state/m5z8h9/scratch` in two clean stacked layers (documentation patch first, then code patch on top of the updated `$DOCS_BASE`), sequenced after runtime-fix plan `3ekfua` (Order 329) and ahead of unmarked conversion batch U01 (`ucz8ng`, Order 331). Fix all three verified defects: (1) `uxbs0h` by syncing `.aw/inbox/README.md` to `.aw/system/workflows/templates/aw-inbox-README.md` inside `.aw/system/cutover/metastore-docs.cutover.patch` and adding `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` in live `tests/test_metastore_cutover_patch.py`; (2) `65mw7f` by removing the extra hand-added `> Manage ... metadata` callout from `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` in `.aw/system/cutover/metastore-docs.cutover.patch` (preserving their `render_in_file_mirror` YAML mirror and `REQUIRED_REWRITE_FILES` membership), keeping `agent_workflows/ipd_authoring.py::build_skeleton` body-only, and updating `tests/test_ipd_templates.py` inside `.aw/system/cutover/metastore-code.cutover.patch` to assert parity against `artifact_meta.render_in_file_mirror(...) + build_skeleton(...)` and pass log `State` to `ipd_lint.lint_text`; and (3) `876ozw` in `agent_workflows/cli.py::_run_check` (serializing `str(repo_root)` across all five `CommandResult.data` sites and handling `MetadataSchemaError` explicitly) plus updating `tests/test_check_severity_tally.py` inside `.aw/system/cutover/metastore-code.cutover.patch`. Verify `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `mypy`, and bare `python3 -m pytest --tb=line` (0 core failures) in scratch, and verify both `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py` in the executing checkout. Make no live edits outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md, .aw/system/cutover/metastore-code.cutover.patch, .aw/system/cutover/metastore-docs.cutover.patch, tests/test_metastore_cutover_patch.py
- Item-Dependencies: executed:3ekfua
- Status: approved
- Review-Depth: complex
- Readiness: go-pending-approval
- From-Spec: 4sd62s
- Work-Kind: bug
- Priority: high
- From-Backlog: 876ozw
- Blocks-Release: next
- Set: metastore
- Order: 330
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: m5z8h9
- Approval: 2026-11-28, recorded via aw ipd set: status set to approved

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-28 approved (aw set): status set to approved
- 2026-11-28 reviewed (aw set): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 /plan-review (antigravity/gemini): APPROVE WITH REVISIONS APPLIED; PR-001, PR-002, PR-003, PR-004, PR-005
- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (carriers `876ozw`, `uxbs0h`, `65mw7f`).

## Goal

Eliminate the three verified cutover CLI, installer, and template-parity defects (backlog items `876ozw`, `uxbs0h`, and `65mw7f`) across the documentation and code cutover patches (and the live documentation-patch guard allowlist) so `aw check all --json`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `tests/test_check_severity_tally.py`, and both patch guard test modules pass with 0 failures.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree (docs layer first)

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/m5z8h9/scratch HEAD`. Inside `.aw/state/m5z8h9/scratch`, record `HEAD_TREE=$(git write-tree)` in F-01 and apply ONLY `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`. Do not apply `.aw/system/cutover/metastore-code.cutover.patch` yet so documentation-patch edits stay isolated from code-patch hunks on `agent_workflows/cli.py`, `agent_workflows/engine.py`, and `agent_workflows/ipd_schema.py`. If the docs patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/m5z8h9/scratch` holds HEAD plus `.aw/system/cutover/metastore-docs.cutover.patch` staged, and F-01 records `$HEAD_TREE`.
  - Execution state: pending

### Task group 2: fix docs-patch parity, CLI JSON check, and IPD template tests (scratch worktree + live docs-patch guard allowlist)

- [ ] E-02 Apply the documentation-patch updates (`uxbs0h` and the template half of `65mw7f`) inside `.aw/state/m5z8h9/scratch`, regenerate `.aw/system/cutover/metastore-docs.cutover.patch`, update the live docs-patch guard allowlist, and stack `.aw/system/cutover/metastore-code.cutover.patch`:
  1. (`uxbs0h`) Copy patched `.aw/system/workflows/templates/aw-inbox-README.md` to `.aw/inbox/README.md` inside `.aw/state/m5z8h9/scratch` so `REPO_ROOT/.aw/inbox/README.md` byte-matches the scaffolded template installed by `agent_workflows/engine.py::collect_scaffold_members`.
  2. (`65mw7f` template half) Inside `.aw/state/m5z8h9/scratch`, remove only the hand-added `> Manage plan metadata ...` / `> Manage orchestrator metadata ...` callout line from `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md`, keeping their spec `4sd62s` Section 4.1 two-key YAML mirror and `<!-- aw-managed: ... -->` banner (exact output of `artifact_meta.render_in_file_mirror("tmp1d6", "ipd", "draft")`) and keeping legacy bullet blocks and `## Workflow history` removed (preserving both files in `tests/test_metastore_cutover_patch.py::REQUIRED_REWRITE_FILES`).
  3. From the executing checkout root, stage scratch (`git -C .aw/state/m5z8h9/scratch add -A`), write `git -C .aw/state/m5z8h9/scratch diff --cached --binary "$HEAD_TREE" > .aw/system/cutover/metastore-docs.cutover.patch`, and record the updated `DOCS_BASE=$(git -C .aw/state/m5z8h9/scratch write-tree)` in F-01.
  4. In the executing checkout's live `tests/test_metastore_cutover_patch.py`, add `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` so `test_patch_touches_only_f08_documentation_set` permits the inbox README sync. Do NOT edit `tests/test_metastore_cutover_patch.py` inside `.aw/state/m5z8h9/scratch` (keeping it out of `.aw/system/cutover/metastore-code.cutover.patch` so the code patch does not conflict with `HEAD`).
  5. Stack `.aw/system/cutover/metastore-code.cutover.patch` onto `.aw/state/m5z8h9/scratch` via `git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch`. If it rejects, stop and report.
  - Depends on: E-01
  - Expected outcome: `.aw/system/cutover/metastore-docs.cutover.patch` includes `.aw/inbox/README.md` and the reconciled assess IPD templates without picking up code-patch hunks; live `tests/test_metastore_cutover_patch.py` allows `.aw/inbox/README.md`; F-01 records `$DOCS_BASE`; and `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on top of `$DOCS_BASE`.
  - Execution state: pending

- [ ] E-03 Apply the code and test fixes (`876ozw` and the test half of `65mw7f`) inside `.aw/state/m5z8h9/scratch`:
  1. (`876ozw`) In `agent_workflows/cli.py::_run_check`, serialize `str(repo_root)` (never a raw `Path`) in all five `CommandResult.data` dicts inside `_run_check` (`--source-citations`, `--source-anchors`, `--source-offsets`, unknown-type `ValueError`, and backend-fallback error paths). Catch `agent_workflows.migrations.chain.MetadataSchemaError` explicitly before the broad `except Exception:` fallback (covering both `ce.check_types` and `ce.check_release_gates`), emitting a valid structured `CommandResult(command="check", status="cannot-run", exit_code=2, summary=str(exc), next_actions=[NextAction(command="aw migrate metadata")], data={"target": norm, "repo_root": str(repo_root)}, verified=True, complete=False)` in JSON/agent modes (or writing the refusal to `stderr` and returning `2` in human mode) instead of misreporting `"'check' is not supported for all."`. Update `tests/test_check_severity_tally.py::_setup_mixed_severity_repo` to build schema-2 log-format fixtures via `RecordBuilder(repo)` (replacing `text_only=True` disk writes) and add a dedicated behavioral regression test asserting `aw check all --json` on an unmigrated schema-1 repository exits `2` with valid JSON pointing at `aw migrate metadata` and no `TypeError`.
  2. (`65mw7f` test half) Keep `agent_workflows/ipd_authoring.py::build_skeleton` body-only (preserving `run_scaffold`, `RecordBuilder.plan`, and core test `tests/test_ipd_log_format.py::test_build_skeleton_post_cutover_shape_child_and_orchestrator`). Update `tests/test_ipd_templates.py` so `TemplateParityTests` asserts exact byte parity of `ipd.md` and `orchestrator-ipd.md` against `artifact_meta.render_in_file_mirror(TEMPLATE_ID, "ipd", "draft") + A.build_skeleton(...)`, and `TemplateLintTests` supplies a conforming post-cutover `artifact_meta.State` to `ipd_lint.lint_text(..., checkpoint="author", directory="pending", state=...)`. Record the reconciliation summary in F-02.
  - Depends on: E-02
  - Expected outcome: `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, and `tests/test_ipd_templates.py` pass with 0 failures inside `.aw/state/m5z8h9/scratch`, and `aw check all --json` on an unmigrated schema-1 repository returns valid JSON (`status: "cannot-run"`, `exit_code: 2`) without `TypeError`.
  - Execution state: pending

- [ ] E-04 Inside `.aw/state/m5z8h9/scratch`, run `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py`, `python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py`, and bare `python3 -m pytest --tb=line` (confirming 0 core failures). Record the verification summary in F-02.
  - Depends on: E-03
  - Expected outcome: all collected tests in all three target test modules pass (`-m ''`, 0 failures), `mypy` exits 0, and bare `python3 -m pytest --tb=line` passes with 0 core failures.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/m5z8h9/scratch add -A`) and write `git -C .aw/state/m5z8h9/scratch diff --cached --binary "$DOCS_BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the `$DOCS_BASE` recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/m5z8h9/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (this plan, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `tests/test_metastore_cutover_patch.py`). Commit through `aw commit m5z8h9 -- .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md .aw/system/cutover/metastore-code.cutover.patch .aw/system/cutover/metastore-docs.cutover.patch tests/test_metastore_cutover_patch.py`; never push.
  - Depends on: E-04
  - Expected outcome: both cutover patches apply cleanly over `HEAD` in sequence (`metastore-docs.cutover.patch` then `metastore-code.cutover.patch`), both guard test modules pass with 0 failures, scratch worktree is removed, no live files outside `- Scope-Paths:` are modified, and one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Authoritative failure-class triage and minimal reproductions for `876ozw`, `uxbs0h`, and `65mw7f` are recorded in research report `6wh98r` Section 2.
- Cumulative patch scratch procedure follows executed bootstrap plan `2k5t16` (Step 0, OQ-01). `.aw/system/cutover/metastore-code.cutover.patch` stacks on top of `HEAD + .aw/system/cutover/metastore-docs.cutover.patch` (the two patches intentionally overlap on `agent_workflows/cli.py`, `agent_workflows/engine.py`, and `agent_workflows/ipd_schema.py` where docs-patch help/doc rewrites sit under code-patch behavior changes); therefore, updates to docs-patch-only files (`.aw/inbox/README.md`, `.aw/system/workflows/assess/templates/ipd.md`, and `orchestrator-ipd.md`) must be staged and written to `.aw/system/cutover/metastore-docs.cutover.patch` BEFORE applying `.aw/system/cutover/metastore-code.cutover.patch`.
- Live `@pytest.mark.core` guard test `tests/test_metastore_cutover_patch.py` enforces `REQUIRED_REWRITE_FILES` (which includes `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md`) and `ALLOWED_EXACT_PATHS` (which must include `".aw/inbox/README.md"` once `.aw/inbox/README.md` is added to the docs patch).
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01 and E-02) | `$HEAD_TREE` (before docs patch) and updated `$DOCS_BASE` (after E-02 docs-patch edits and regeneration) tree ids in `.aw/state/m5z8h9/scratch`. |
| F-02 | (written by E-03 and E-04) | Template parity verification for `65mw7f` plus verification summary across `test_check_severity_tally.py`, `test_install_inbox_lane.py`, `test_ipd_templates.py`, `mypy`, and bare core gate (0 core failures). |
| F-03 | Research report `6wh98r` Section 2 and backlog items `876ozw`, `uxbs0h`, `65mw7f` | All three parity defects reproduce cleanly on the post-`rvwuqc` switched tree and must settle before unmarked conversion batches U01 through U10. |
| F-04 | Post-patch static audit during `/plan-review` (`tests/test_metastore_cutover_patch.py::REQUIRED_REWRITE_FILES`, `ALLOWED_EXACT_PATHS`; `git apply --numstat` on both patches; `agent_workflows/cli.py::_run_check`; `agent_workflows/ipd_authoring.py::build_skeleton`; `agent_workflows/artifact_meta.py::render_in_file_mirror`; `tests/test_ipd_log_format.py::test_build_skeleton_post_cutover_shape_child_and_orchestrator`; `tests/test_ipd_templates.py`) | Verified four review constraints: (1) live `@pytest.mark.core` `tests/test_metastore_cutover_patch.py` rejects `.aw/inbox/README.md` unless added to `ALLOWED_EXACT_PATHS`, and requires both assess IPD templates to stay in `REQUIRED_REWRITE_FILES`; (2) docs and code patches already overlap on `cli.py`, `engine.py`, and `ipd_schema.py`, so docs-patch edits must be regenerated BEFORE stacking `metastore-code.cutover.patch`; (3) `cli.py::_run_check` has five raw `"repo_root": repo_root` `Path` sites plus `ce.check_release_gates` `MetadataSchemaError` exposure; (4) patched assess IPD templates match `render_in_file_mirror("tmp1d6", "ipd", "draft") + build_skeleton(...)` except for one extra `> Manage ... metadata` callout line, while `build_skeleton` must remain body-only for `run_scaffold`, `RecordBuilder.plan`, and `test_ipd_log_format.py`. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/m5z8h9/scratch` at `HEAD`, record `$HEAD_TREE`, and apply ONLY `.aw/system/cutover/metastore-docs.cutover.patch`.
2. E-02: Sync `.aw/inbox/README.md` (`uxbs0h`) and remove the extra `> Manage ... metadata` callout from both assess IPD templates (`65mw7f`), regenerate `.aw/system/cutover/metastore-docs.cutover.patch`, record `$DOCS_BASE`, add `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` in live `tests/test_metastore_cutover_patch.py`, and stack `.aw/system/cutover/metastore-code.cutover.patch`.
3. E-03: Fix `876ozw` (`cli.py::_run_check` all five `str(repo_root)` sites, explicit `MetadataSchemaError` handling, and `tests/test_check_severity_tally.py`) and the test half of `65mw7f` (`tests/test_ipd_templates.py` asserting `render_in_file_mirror + build_skeleton` parity and supplying post-cutover `State` to `lint_text`).
4. E-04: Run `test_check_severity_tally.py`, `test_install_inbox_lane.py`, `test_ipd_templates.py`, `mypy`, and bare `python3 -m pytest --tb=line` (0 core failures) in scratch.
5. E-05: Regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$DOCS_BASE`, remove scratch worktree, pass `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py`, and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with docs patch only"] --> P1{"Docs patch applies?"}
    P1 -->|No| STOP["Stop and report"]
    P1 -->|Yes| E02["E-02: Fix uxbs0h and templates, regenerate docs patch, update live guard, apply code patch"]
    E02 --> P2{"Code patch applies on new DOCS_BASE?"}
    P2 -->|No| STOP
    P2 -->|Yes| E03["E-03: Fix 876ozw (cli._run_check) and test_ipd_templates.py"]
    E03 --> E04["E-04: Run target suites, mypy, and bare core gate"]
    E04 --> E05["E-05: Regenerate code patch, run both guard tests, commit"]
```

## Deferred / out of scope (with reason)

- Runtime and check-engine log-format defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`): prerequisite Order 329 (`3ekfua`).
  - Carrier: 3ekfua
  - Carrier-Evidence: .aw/records/plans/executed/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md
- Mechanical conversion of the 225 unmarked test modules (1,342 class-(b) nodes in research report `6wh98r`): follow-on Orders 331 through 340 (`ucz8ng` through `8ath4d`, tracked under orchestrator `63ib9r`).
  - Carrier: 63ib9r
- Final exact-spelling audit, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live production code or documentation files are modified outside the cutover patches; the only live test edit is adding `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` in guard test `tests/test_metastore_cutover_patch.py` (declared in `- Scope-Paths:`), required so the updated docs patch passes the core guard test on `main`.
- Under-scope: none. All three verified CLI, installer, and template-parity defects (`876ozw`, `uxbs0h`, `65mw7f`) and the live docs-patch guard allowlist are resolved and verified.

## Required tests / validation

- `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `mypy` on `agent_workflows/cli.py` and `agent_workflows/ipd_authoring.py`, and bare `python3 -m pytest --tb=line` (0 core failures) in `.aw/state/m5z8h9/scratch` (V-04).
- Cumulative patch guard tests `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

The `.aw/inbox/README.md` sync (`uxbs0h`) and `.aw/system/workflows/assess/templates/ipd.md` / `orchestrator-ipd.md` cleanup (`65mw7f`) are packaged solely in `.aw/system/cutover/metastore-docs.cutover.patch` (consistent with spec `4sd62s` Section 4.1 and the one-commit cutover boundary C10a). Updating `ALLOWED_EXACT_PATHS` in `tests/test_metastore_cutover_patch.py` changes no live documentation, production code, or on-disk metadata format.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/m5z8h9/scratch HEAD` command, `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` exiting 0, and `$HEAD_TREE` recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the diff covering `.aw/inbox/README.md` and `.aw/system/workflows/assess/templates/{ipd,orchestrator-ipd}.md` in `.aw/system/cutover/metastore-docs.cutover.patch`, `$DOCS_BASE` recorded in F-01, the `git diff tests/test_metastore_cutover_patch.py` adding `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS`, and `git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exiting 0.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git -C .aw/state/m5z8h9/scratch diff --stat` covering `agent_workflows/cli.py`, `tests/test_check_severity_tally.py`, and `tests/test_ipd_templates.py`, the clean JSON output (`status: "cannot-run"`, `exit_code: 2`) of `aw check all --json` on an unmigrated schema-1 repository, and the template-parity note in F-02.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py` summary output (0 failures), `python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py` exiting 0, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-docs.cutover.patch` and `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/m5z8h9/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit m5z8h9` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:3ekfua` is satisfied; open questions: none open. Edit production code, docs/templates, and patched tests ONLY inside `.aw/state/m5z8h9/scratch`; edit only `tests/test_metastore_cutover_patch.py` (guard allowlist) and the two cutover patch files in the executing checkout. Scope fence: `- Scope-Paths:` declares this plan, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `tests/test_metastore_cutover_patch.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or leave live files outside `- Scope-Paths:` modified. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit m5z8h9 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
