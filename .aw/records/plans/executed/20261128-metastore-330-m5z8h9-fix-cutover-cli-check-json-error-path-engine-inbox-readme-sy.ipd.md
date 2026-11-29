# IPD: Fix cutover CLI check JSON error path, engine inbox README sync, and IPD templates parity

- Date: 2026-11-28
- Kind: child
- Concern: Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) verified three cutover code and documentation-patch parity defects (backlog items `876ozw`, `uxbs0h`, and `65mw7f`). First (`876ozw`), `agent_workflows/cli.py::_run_check` swallows `MetadataSchemaError` in a broad `except Exception:` block and stores raw `pathlib.Path` `repo_root` values inside `CommandResult.data["repo_root"]` across five error and source-check branches, crashing `aw check all --json` on unmigrated schema-1 repositories with `TypeError: Object of type PosixPath is not JSON serializable` (`tests/test_check_severity_tally.py`). Second (`uxbs0h`), `.aw/system/cutover/metastore-docs.cutover.patch` updates `.aw/system/workflows/templates/aw-inbox-README.md` (which `agent_workflows/engine.py::collect_scaffold_members` copies into installed repositories) to post-cutover wording, but omits `.aw/inbox/README.md`, failing byte parity in `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane` (and live core guard test `tests/test_metastore_cutover_patch.py::ALLOWED_EXACT_PATHS` does not yet allow `.aw/inbox/README.md`). Third (`65mw7f`), `.aw/system/cutover/metastore-docs.cutover.patch` added a YAML mirror (matching `artifact_meta.render_in_file_mirror`) plus an extra hand-written `> Manage ... metadata` callout to `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md`, whereas `agent_workflows/ipd_authoring.py::build_skeleton` emits body-only markdown starting at `# IPD:`, breaking `tests/test_ipd_templates.py`. Resolving all three parity defects ahead of unmarked test batches U01 through U10 (`ucz8ng` through `8ath4d`) gives every downstream batch a consistent CLI, installer, and template contract.
- Scope: Work inside an isolated scratch worktree `.aw/state/m5z8h9/scratch` in two clean stacked layers (documentation patch first, then code patch on top of the updated `$DOCS_BASE`), sequenced after runtime-fix plan `3ekfua` (Order 329) and ahead of unmarked conversion batch U01 (`ucz8ng`, Order 331). Fix all three verified defects: (1) `uxbs0h` by syncing `.aw/inbox/README.md` to `.aw/system/workflows/templates/aw-inbox-README.md` inside `.aw/system/cutover/metastore-docs.cutover.patch` and adding `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` in live `tests/test_metastore_cutover_patch.py`; (2) `65mw7f` by removing the extra hand-added `> Manage ... metadata` callout from `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` in `.aw/system/cutover/metastore-docs.cutover.patch` (preserving their `render_in_file_mirror` YAML mirror and `REQUIRED_REWRITE_FILES` membership), keeping `agent_workflows/ipd_authoring.py::build_skeleton` body-only, and updating `tests/test_ipd_templates.py` inside `.aw/system/cutover/metastore-code.cutover.patch` to assert parity against `artifact_meta.render_in_file_mirror(...) + build_skeleton(...)` and pass log `State` to `ipd_lint.lint_text`; and (3) `876ozw` in `agent_workflows/cli.py::_run_check` (serializing `str(repo_root)` across all five `CommandResult.data` sites and handling `MetadataSchemaError` explicitly) plus updating `tests/test_check_severity_tally.py` inside `.aw/system/cutover/metastore-code.cutover.patch`. Verify `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `mypy`, and bare `python3 -m pytest --tb=line` (0 core failures) in scratch, and verify both `tests/test_metastore_cutover_patch.py` and `tests/test_metastore_cutover_code_patch.py` in the executing checkout. Make no live edits outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md, .aw/system/cutover/metastore-code.cutover.patch, .aw/system/cutover/metastore-docs.cutover.patch, tests/test_metastore_cutover_patch.py
- Scope-Exceeded: .aw/records/backlog/open/20261128-metastore-01-j0ld00-check-release-gates-swallows-schema-error.backlog.md (defect-report backlog carrier j0ld00 filed per runner prompt auto-reconciled by aw agy run)
- Item-Dependencies: executed:3ekfua
- Status: executed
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

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-11-29 executed (aw agy run model=Gemini-4-Neon-High): aw agy run self-finalize: m5z8h9 verified (set metastore, attempt 1). [Scope reconciliation - out-of-scope .aw/records/backlog/open/20261128-metastore-01-j0ld00-check-release-gates-swallows-schema-error.backlog.md: defect-report backlog carrier j0ld00 filed per runner prompt (auto-reconciled by aw agy run)]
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

- [x] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/m5z8h9/scratch HEAD`. Inside `.aw/state/m5z8h9/scratch`, record `HEAD_TREE=$(git write-tree)` in F-01 and apply ONLY `.aw/system/cutover/metastore-docs.cutover.patch` via `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`. Do not apply `.aw/system/cutover/metastore-code.cutover.patch` yet so documentation-patch edits stay isolated from code-patch hunks on `agent_workflows/cli.py`, `agent_workflows/engine.py`, and `agent_workflows/ipd_schema.py`. If the docs patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/m5z8h9/scratch` holds HEAD plus `.aw/system/cutover/metastore-docs.cutover.patch` staged, and F-01 records `$HEAD_TREE`.
  - Execution state: performed

### Task group 2: fix docs-patch parity, CLI JSON check, and IPD template tests (scratch worktree + live docs-patch guard allowlist)

- [x] E-02 Apply the documentation-patch updates (`uxbs0h` and the template half of `65mw7f`) inside `.aw/state/m5z8h9/scratch`, regenerate `.aw/system/cutover/metastore-docs.cutover.patch`, update the live docs-patch guard allowlist, and stack `.aw/system/cutover/metastore-code.cutover.patch`:
  1. (`uxbs0h`) Copy patched `.aw/system/workflows/templates/aw-inbox-README.md` to `.aw/inbox/README.md` inside `.aw/state/m5z8h9/scratch` so `REPO_ROOT/.aw/inbox/README.md` byte-matches the scaffolded template installed by `agent_workflows/engine.py::collect_scaffold_members`.
  2. (`65mw7f` template half) Inside `.aw/state/m5z8h9/scratch`, remove only the hand-added `> Manage plan metadata ...` / `> Manage orchestrator metadata ...` callout line from `.aw/system/workflows/assess/templates/ipd.md` and `.aw/system/workflows/assess/templates/orchestrator-ipd.md`, keeping their spec `4sd62s` Section 4.1 two-key YAML mirror and `<!-- aw-managed: ... -->` banner (exact output of `artifact_meta.render_in_file_mirror("tmp1d6", "ipd", "draft")`) and keeping legacy bullet blocks and `## Workflow history` removed (preserving both files in `tests/test_metastore_cutover_patch.py::REQUIRED_REWRITE_FILES`).
  3. From the executing checkout root, stage scratch (`git -C .aw/state/m5z8h9/scratch add -A`), write `git -C .aw/state/m5z8h9/scratch diff --cached --binary "$HEAD_TREE" > .aw/system/cutover/metastore-docs.cutover.patch`, and record the updated `DOCS_BASE=$(git -C .aw/state/m5z8h9/scratch write-tree)` in F-01.
  4. In the executing checkout's live `tests/test_metastore_cutover_patch.py`, add `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS` so `test_patch_touches_only_f08_documentation_set` permits the inbox README sync. Do NOT edit `tests/test_metastore_cutover_patch.py` inside `.aw/state/m5z8h9/scratch` (keeping it out of `.aw/system/cutover/metastore-code.cutover.patch` so the code patch does not conflict with `HEAD`).
  5. Stack `.aw/system/cutover/metastore-code.cutover.patch` onto `.aw/state/m5z8h9/scratch` via `git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch`. If it rejects, stop and report.
  - Depends on: E-01
  - Expected outcome: `.aw/system/cutover/metastore-docs.cutover.patch` includes `.aw/inbox/README.md` and the reconciled assess IPD templates without picking up code-patch hunks; live `tests/test_metastore_cutover_patch.py` allows `.aw/inbox/README.md`; F-01 records `$DOCS_BASE`; and `.aw/system/cutover/metastore-code.cutover.patch` applies cleanly on top of `$DOCS_BASE`.
  - Execution state: performed

- [x] E-03 Apply the code and test fixes (`876ozw` and the test half of `65mw7f`) inside `.aw/state/m5z8h9/scratch`:
  1. (`876ozw`) In `agent_workflows/cli.py::_run_check`, serialize `str(repo_root)` (never a raw `Path`) in all five `CommandResult.data` dicts inside `_run_check` (`--source-citations`, `--source-anchors`, `--source-offsets`, unknown-type `ValueError`, and backend-fallback error paths). Catch `agent_workflows.migrations.chain.MetadataSchemaError` explicitly before the broad `except Exception:` fallback (covering both `ce.check_types` and `ce.check_release_gates`), emitting a valid structured `CommandResult(command="check", status="cannot-run", exit_code=2, summary=str(exc), next_actions=[NextAction(command="aw migrate metadata")], data={"target": norm, "repo_root": str(repo_root)}, verified=True, complete=False)` in JSON/agent modes (or writing the refusal to `stderr` and returning `2` in human mode) instead of misreporting `"'check' is not supported for all."`. Update `tests/test_check_severity_tally.py::_setup_mixed_severity_repo` to build schema-2 log-format fixtures via `RecordBuilder(repo)` (replacing `text_only=True` disk writes) and add a dedicated behavioral regression test asserting `aw check all --json` on an unmigrated schema-1 repository exits `2` with valid JSON pointing at `aw migrate metadata` and no `TypeError`.
  2. (`65mw7f` test half) Keep `agent_workflows/ipd_authoring.py::build_skeleton` body-only (preserving `run_scaffold`, `RecordBuilder.plan`, and core test `tests/test_ipd_log_format.py::test_build_skeleton_post_cutover_shape_child_and_orchestrator`). Update `tests/test_ipd_templates.py` so `TemplateParityTests` asserts exact byte parity of `ipd.md` and `orchestrator-ipd.md` against `artifact_meta.render_in_file_mirror(TEMPLATE_ID, "ipd", "draft") + A.build_skeleton(...)`, and `TemplateLintTests` supplies a conforming post-cutover `artifact_meta.State` to `ipd_lint.lint_text(..., checkpoint="author", directory="pending", state=...)`. Record the reconciliation summary in F-02.
  - Depends on: E-02
  - Expected outcome: `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, and `tests/test_ipd_templates.py` pass with 0 failures inside `.aw/state/m5z8h9/scratch`, and `aw check all --json` on an unmigrated schema-1 repository returns valid JSON (`status: "cannot-run"`, `exit_code: 2`) without `TypeError`.
  - Execution state: performed

- [x] E-04 Inside `.aw/state/m5z8h9/scratch`, run `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py`, `python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py`, and bare `python3 -m pytest --tb=line` (confirming 0 core failures). Record the verification summary in F-02.
  - Depends on: E-03
  - Expected outcome: all collected tests in all three target test modules pass (`-m ''`, 0 failures), `mypy` exits 0, and bare `python3 -m pytest --tb=line` passes with 0 core failures.
  - Execution state: performed

### Task group 3: package

- [x] E-05 From the executing checkout root, stage all scratch changes (`git -C .aw/state/m5z8h9/scratch add -A`) and write `git -C .aw/state/m5z8h9/scratch diff --cached --binary "$DOCS_BASE" > .aw/system/cutover/metastore-code.cutover.patch` using the `$DOCS_BASE` recorded in F-01. Remove the scratch worktree (`git worktree remove --force .aw/state/m5z8h9/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified (this plan, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `tests/test_metastore_cutover_patch.py`). Commit through `aw commit m5z8h9 -- .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md .aw/system/cutover/metastore-code.cutover.patch .aw/system/cutover/metastore-docs.cutover.patch tests/test_metastore_cutover_patch.py`; never push.
  - Depends on: E-04
  - Expected outcome: both cutover patches apply cleanly over `HEAD` in sequence (`metastore-docs.cutover.patch` then `metastore-code.cutover.patch`), both guard test modules pass with 0 failures, scratch worktree is removed, no live files outside `- Scope-Paths:` are modified, and one path-scoped commit is created.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Authoritative failure-class triage and minimal reproductions for `876ozw`, `uxbs0h`, and `65mw7f` are recorded in research report `6wh98r` Section 2.
- Cumulative patch scratch procedure follows executed bootstrap plan `2k5t16` (Step 0, OQ-01). `.aw/system/cutover/metastore-code.cutover.patch` stacks on top of `HEAD + .aw/system/cutover/metastore-docs.cutover.patch` (the two patches intentionally overlap on `agent_workflows/cli.py`, `agent_workflows/engine.py`, and `agent_workflows/ipd_schema.py` where docs-patch help/doc rewrites sit under code-patch behavior changes); therefore, updates to docs-patch-only files (`.aw/inbox/README.md`, `.aw/system/workflows/assess/templates/ipd.md`, and `orchestrator-ipd.md`) must be staged and written to `.aw/system/cutover/metastore-docs.cutover.patch` BEFORE applying `.aw/system/cutover/metastore-code.cutover.patch`.
- Live `@pytest.mark.core` guard test `tests/test_metastore_cutover_patch.py` enforces `REQUIRED_REWRITE_FILES` (which includes `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md`) and `ALLOWED_EXACT_PATHS` (which must include `".aw/inbox/README.md"` once `.aw/inbox/README.md` is added to the docs patch).
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | E-01 and E-02, 2026-11-28: `git write-tree` in `.aw/state/m5z8h9/scratch` at HEAD `014f9d6a7409712279a60d4a18f1c97168a267fc` before docs patch and after E-02 docs-patch edits | `$HEAD_TREE`: `b7c5dc5afb342f59ba3d62f0a500fa2f52314de0`; updated `$DOCS_BASE`: `1c3b63e77bce18b860ea0624b4861b132c6b62f1`. |
| F-02 | E-03 and E-04, 2026-11-28: template parity check, targeted tests, `mypy`, and bare core pytest in `.aw/state/m5z8h9/scratch` | Both patched templates (`.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md`) byte-match `artifact_meta.render_in_file_mirror("tmp1d6", "ipd", "draft") + ipd_authoring.build_skeleton(...)` with `build_skeleton` kept body-only, and both lint `conforming` with post-cutover `artifact_meta.State`. Targeted suite passed (`19 passed in 5.62s` across `test_check_severity_tally.py`, `test_install_inbox_lane.py`, and `test_ipd_templates.py`), `mypy` passed (`Success: no issues found in 2 source files`), and bare core gate passed with 0 failures (`3005 passed, 1 skipped, 11 warnings in 226.47s`). Adjacent defect noted during verification: `agent_workflows/check_engine.py::check_release_gates` catches `except Exception: pass` around all four release-gate sub-checks and therefore swallows `MetadataSchemaError` on unmigrated schema-1 repositories instead of propagating it to `cli.py::_run_check`. |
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

- [x] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/m5z8h9/scratch HEAD` command, `git apply --index .aw/system/cutover/metastore-docs.cutover.patch` exiting 0, and `$HEAD_TREE` recorded in F-01.
  - Observed evidence:
    ```text
    $ git worktree add --detach .aw/state/m5z8h9/scratch HEAD
    Preparing worktree (detached HEAD 014f9d6a7)
    HEAD is now at 014f9d6a7 integrate(aw agy run): merge verified lane 3ekfua to main
    WORKTREE_EXIT=0
    $ HEAD_TREE=$(git -C .aw/state/m5z8h9/scratch write-tree)
    HEAD_TREE=b7c5dc5afb342f59ba3d62f0a500fa2f52314de0
    $ git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-docs.cutover.patch
    DOCS_APPLY_EXIT=0
     59 files changed, 1964 insertions(+), 1266 deletions(-)
    ```
    F-01 records `$HEAD_TREE` `b7c5dc5afb342f59ba3d62f0a500fa2f52314de0`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the diff covering `.aw/inbox/README.md` and `.aw/system/workflows/assess/templates/{ipd,orchestrator-ipd}.md` in `.aw/system/cutover/metastore-docs.cutover.patch`, `$DOCS_BASE` recorded in F-01, the `git diff tests/test_metastore_cutover_patch.py` adding `".aw/inbox/README.md"` to `ALLOWED_EXACT_PATHS`, and `git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch` exiting 0.
  - Observed evidence:
    ```text
    DOCS_BASE=1c3b63e77bce18b860ea0624b4861b132c6b62f1

    $ git diff .aw/system/cutover/metastore-docs.cutover.patch (hunks for .aw/inbox/README.md and assess IPD templates)
    +diff --git a/.aw/inbox/README.md b/.aw/inbox/README.md
    +index da260c97e..6cba7e6e6 100644
    +--- a/.aw/inbox/README.md
    ++++ b/.aw/inbox/README.md
    +@@ -15,10 +15,10 @@ aw adopt .aw/inbox/<file>.md --apply    # adopt it
    + ## The four rules
    +
    + 1. AN INBOX FILE IS NOT A RECORD. It has no `<id6>`, no status, and no lifecycle. Never cite it as
    +-   provenance, never count it in a status view, and never act on an `- Id:` or `id:` line found
    +-   inside it. Such a line is almost always a QUOTED EXAMPLE, and honoring it would forge an identity
    +-   claim that collides with a real artifact. `aw adopt` therefore always mints a FRESH id6 and
    +-   reports any id6 the body mentions as present-but-not-adopted.
    ++   provenance, never count it in a status view, and never act on an `id:`, `status:`, or quoted legacy
    ++   `- Id:` line found inside it. Such a line is almost always a QUOTED EXAMPLE, and honoring it would
    ++   forge an identity claim that collides with a real artifact. `aw adopt` therefore always mints a
    ++   FRESH id6 and reports any id6 the body mentions as present-but-not-adopted.
    +@@ -32,9 +32,9 @@ aw adopt .aw/inbox/<file>.md --apply    # adopt it
    +-writes the destination type's starter front matter, preserves the dropped body VERBATIM (an external
    ++writes the destination type's metadata log and front-matter mirror, preserves the dropped body VERBATIM (an external
    + document keeps its own punctuation and formatting), records that the document came from here and
    +-when, refreshes the type's index, and removes this copy only after all of that has succeeded. If any
    ++when, refreshes the local metadata cache, and removes this copy only after all of that has succeeded. If any

     diff --git a/.aw/system/workflows/assess/templates/ipd.md b/.aw/system/workflows/assess/templates/ipd.md
    -index 7d3ae6800..fcd07eb08 100644
    +index 7d3ae6800..e2592b9d4 100644
    -+> Manage plan metadata (including `plan_role: child`) and lifecycle status with commands (`aw ipd scaffold`, `aw ipd set`, `aw ipd dependencies set`, `aw ipd sync`) and inspect them with `aw show <id6>` and `aw show <id6> --history`; never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter mirror.

     diff --git a/.aw/system/workflows/assess/templates/orchestrator-ipd.md b/.aw/system/workflows/assess/templates/orchestrator-ipd.md
    -index 44255149e..94616d2cd 100644
    +index 44255149e..bbaf45039 100644
    -+> Manage orchestrator metadata (including `plan_role: orchestrator`), coverage, and lifecycle status with commands (`aw ipd scaffold`, `aw ipd set`, `aw ipd dependencies set`, `aw ipd coverage`, `aw ipd sync`) and inspect them with `aw show <id6>` and `aw show <id6> --history`; never hand-edit `.aw/records/meta/<id6>.jsonl` or the front-matter mirror.

    $ git diff tests/test_metastore_cutover_patch.py
    diff --git a/tests/test_metastore_cutover_patch.py b/tests/test_metastore_cutover_patch.py
    index c441d181b..5644004fb 100644
    --- a/tests/test_metastore_cutover_patch.py
    +++ b/tests/test_metastore_cutover_patch.py
    @@ -90,6 +90,7 @@ ALLOWED_EXACT_PATHS: frozenset[str] = frozenset(
             "README.md",
             ".aw/AGENT_QUICKSTART.md",
             ".aw/QUICKSTART.md",
    +        ".aw/inbox/README.md",
             ".aw/system/managed-sections.json",
             ".aw/records/specs/implemented/20260726-1340-01-ipd-spec.spec.md",
             ".aw/records/specs/implemented/20260802-1904-01-ipd-structure-and-linting.spec.md",

    $ git -C .aw/state/m5z8h9/scratch apply --index .aw/system/cutover/metastore-code.cutover.patch
    CODE_APPLY_EXIT=0
    ```
    F-01 records `$DOCS_BASE` `1c3b63e77bce18b860ea0624b4861b132c6b62f1`.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `git -C .aw/state/m5z8h9/scratch diff --stat` covering `agent_workflows/cli.py`, `tests/test_check_severity_tally.py`, and `tests/test_ipd_templates.py`, the clean JSON output (`status: "cannot-run"`, `exit_code: 2`) of `aw check all --json` on an unmigrated schema-1 repository, and the template-parity note in F-02.
  - Observed evidence:
    ```text
    $ git -C .aw/state/m5z8h9/scratch diff --stat -- agent_workflows/cli.py tests/test_check_severity_tally.py tests/test_ipd_templates.py
     agent_workflows/cli.py             |  40 ++++++++++----
     tests/test_check_severity_tally.py | 106 +++++++++++++++++++++++++++----------
     tests/test_ipd_templates.py        |  42 ++++++++++++---
     3 files changed, 145 insertions(+), 43 deletions(-)

    Schema-1 probe (aw check all --json on unmigrated schema-1 repo in .aw/state/m5z8h9/scratch):
    EXIT=2
    {
      "schema": "aw.agent/v1",
      "command": "check",
      "status": "cannot-run",
      "exit_code": 2,
      "summary": "Repository metadata schema is 1 (current is 2); run `aw migrate metadata` before reading metadata.",
      "verified": true,
      "complete": false,
      "diagnostics": [],
      "changes": [],
      "evidence": [],
      "next_actions": [
        {
          "command": "aw migrate metadata"
        }
      ],
      "data": {
        "target": "all",
        "repo_root": "/tmp/tmpifl_03bf"
      }
    }

    Template parity check (recorded in F-02):
    CHILD PARITY: True
    ORCH PARITY: True
    CHILD: conforming []
    ORCH: conforming []
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py` summary output (0 failures), `python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py` exiting 0, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py
    collected 19 items
    tests/test_check_severity_tally.py .....                                 [ 26%]
    tests/test_ipd_templates.py ..........                                   [ 78%]
    tests/test_install_inbox_lane.py ....                                    [100%]
    ============================== 19 passed in 5.62s ==============================
    TARGET_PYTEST_EXIT=0

    $ python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py
    agent_workflows/cli.py:1142: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 2 source files
    MYPY_EXIT=0

    $ python3 -m pytest --tb=line
    3005 passed, 1 skipped, 11 warnings in 226.47s (0:03:46)
    CORE_PYTEST_EXIT=0
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-docs.cutover.patch` and `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, the passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` run (all collected guard tests passing with 0 failures), `git worktree list` showing `.aw/state/m5z8h9/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit m5z8h9` output naming the commit hash.
  - Observed evidence:
    ```text
    $ git apply --stat .aw/system/cutover/metastore-docs.cutover.patch | grep -E "inbox/README|assess/templates/(orchestrator-)?ipd\.md|files changed"
     .aw/inbox/README.md                                |   12 -
     .aw/system/workflows/assess/templates/ipd.md       |   24 -
     .../workflows/assess/templates/orchestrator-ipd.md |   24 -
     60 files changed, 1968 insertions(+), 1272 deletions(-)

    $ git apply --stat .aw/system/cutover/metastore-code.cutover.patch | grep -E "agent_workflows/cli\.py|test_check_severity_tally\.py|test_ipd_templates\.py|files changed"
     agent_workflows/cli.py                             |  147 +
     tests/test_check_severity_tally.py                 |  106 -
     tests/test_ipd_templates.py                        |   42
     188 files changed, 35122 insertions(+), 21723 deletions(-)

    $ python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py
    collected 6 items
    tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_applies_cleanly_to_head PASSED [ 16%]
    tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_covers_all_f03_rewrite_files PASSED [ 33%]
    tests/test_metastore_cutover_patch.py::MetastoreCutoverPatchGuardTests::test_patch_touches_only_f08_documentation_set PASSED [ 50%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_check_refuses_a_patch_that_no_longer_applies PASSED [ 66%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_touches_files PASSED [ 83%]
    tests/test_metastore_cutover_code_patch.py::MetastoreCutoverCodePatchGuardTests::test_code_patch_applies_after_docs_patch PASSED [100%]
    ============================== 6 passed in 0.78s ===============================
    GUARD_PYTEST_EXIT=0

    $ git worktree list (sanitized; 0 scratch entries remaining)
    <repo>                    014f9d6a7 [main]
    <lane>                    014f9d6a7 [aw/lane/m5z8h9]

    $ git status --short (before work commit)
     M .aw/system/cutover/metastore-code.cutover.patch
     M .aw/system/cutover/metastore-docs.cutover.patch
     M tests/test_metastore_cutover_patch.py

    $ aw commit m5z8h9 -m "fix(metastore): fix cutover CLI check JSON error path, inbox README sync, and IPD templates parity (m5z8h9)" -- .aw/system/cutover/metastore-code.cutover.patch .aw/system/cutover/metastore-docs.cutover.patch tests/test_metastore_cutover_patch.py
    aw commit: committed 3 path(s): b69efaf5ad52517382f7b7a10d74575b9c1933f0
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:3ekfua` is satisfied; open questions: none open. Edit production code, docs/templates, and patched tests ONLY inside `.aw/state/m5z8h9/scratch`; edit only `tests/test_metastore_cutover_patch.py` (guard allowlist) and the two cutover patch files in the executing checkout. Scope fence: `- Scope-Paths:` declares this plan, `.aw/system/cutover/metastore-code.cutover.patch`, `.aw/system/cutover/metastore-docs.cutover.patch`, and `tests/test_metastore_cutover_patch.py` (any out-of-scope edit requires a `--scope-reason` at finalize, and any declared-but-unmodified path requires a `--scope-ack`); never weaken test assertions or leave live files outside `- Scope-Paths:` modified. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit m5z8h9 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
