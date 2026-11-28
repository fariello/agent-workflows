# IPD: Fix cutover CLI check JSON error path, engine inbox README sync, and IPD templates parity

- Date: 2026-11-28
- Kind: child
- Concern: Unmarked-tier triage plan `goesob` (Order 328, research report `6wh98r`) verified three additional cutover code and documentation-patch parity defects (`876ozw`, `uxbs0h`, and `65mw7f`). First (`876ozw`), `agent_workflows/cli.py::_run_check` swallows `MetadataSchemaError` in a broad `except Exception:` block and puts a raw `pathlib.Path` `repo_root` into `CommandResult.data["repo_root"]`, crashing `aw check all --json` with `TypeError: Object of type PosixPath is not JSON serializable` (`tests/test_check_severity_tally.py`). Second (`uxbs0h`), `.aw/system/cutover/metastore-docs.cutover.patch` updates `.aw/system/workflows/templates/aw-inbox-README.md` (which `agent_workflows/engine.py::collect_scaffold_members` copies into installed repos) to post-cutover `id:`, `status:`, and metadata-log wording, but omits `.aw/inbox/README.md`, failing byte parity in `tests/test_install_inbox_lane.py::test_fresh_install_inbox_lane`. Third (`65mw7f`), `.aw/system/cutover/metastore-docs.cutover.patch` prepended a YAML frontmatter mirror (`---`) and a `> Manage plan metadata...` callout to `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` whereas `agent_workflows/ipd_authoring.py::build_skeleton` emits body-only markdown starting at `# IPD:`, breaking all four tests in `tests/test_ipd_templates.py`. Resolving these three parity defects ahead of unmarked test batches U01 through U10 (`ucz8ng` through `8ath4d`) ensures every downstream batch runs against a consistent CLI, installer, and template contract.
- Scope: Work strictly inside an isolated scratch worktree `.aw/state/m5z8h9/scratch` with both cutover patches applied, sequenced after Order 329 (`3ekfua`) and ahead of unmarked conversion batch U01 (`ucz8ng`). Fix all three verified defects: (1) `876ozw` in `agent_workflows/cli.py::_run_check` (serialize `str(repo_root)` in `CommandResult.data` and surface `MetadataSchemaError` cleanly instead of misreporting unsupported target); (2) `uxbs0h` in `.aw/inbox/README.md` (packaged in `.aw/system/cutover/metastore-docs.cutover.patch` so `.aw/inbox/README.md` byte-matches the patched `.aw/system/workflows/templates/aw-inbox-README.md` that `agent_workflows/engine.py::collect_scaffold_members` installs); and (3) `65mw7f` (reconcile `.aw/system/workflows/assess/templates/ipd.md` and `orchestrator-ipd.md` with `agent_workflows/ipd_authoring.py::build_skeleton` and `tests/test_ipd_templates.py` so template parity and author-checkpoint linting pass cleanly on the switched tree). Verify `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `tests/test_check_severity_tally.py` (converting its schema-2 temp-repo setup if still legacy while keeping a dedicated regression test for `aw check all --json` on schema-1 repos), and bare `python3 -m pytest --tb=line` (0 core failures). Regenerate `.aw/system/cutover/metastore-docs.cutover.patch` (for `.aw/inbox/README.md` plus any `.aw/system/workflows/assess/templates/` updates) and `.aw/system/cutover/metastore-code.cutover.patch` with zero file overlap between the two patches. Make no live code, test, or template changes outside `- Scope-Paths:`.
- Scope-Paths: .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md, .aw/system/cutover/metastore-code.cutover.patch, .aw/system/cutover/metastore-docs.cutover.patch
- Item-Dependencies: executed:3ekfua
- Status: to-review
- Review-Depth: complex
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

- 2026-11-28 to-review (aw set): Authored review-ready by goesob E-05 from unmarked triage report 6wh98r
- 2026-11-28 draft (antigravity/gemini): scaffolded by `goesob` E-05 from research report `6wh98r` (carriers `876ozw`, `uxbs0h`, `65mw7f`).

## Goal

Eliminate the three verified cutover CLI, installer, and template-parity defects (`876ozw`, `uxbs0h`, and `65mw7f`) across the cutover patches so `aw check all --json`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, and `tests/test_check_severity_tally.py` pass with 0 failures on the switched tree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: scratch worktree

- [ ] E-01 Create the scratch worktree following the SCRATCH PROCEDURE of executed bootstrap plan `2k5t16` (Step 0): run `git worktree add --detach .aw/state/m5z8h9/scratch HEAD`. Inside `.aw/state/m5z8h9/scratch`, record `HEAD_TREE=$(git write-tree)` in F-01, run `git apply --index .aw/system/cutover/metastore-docs.cutover.patch`, record `DOCS_BASE=$(git write-tree)` in F-01, and run `git apply --index .aw/system/cutover/metastore-code.cutover.patch`. If either patch rejects, stop and report.
  - Depends on: none
  - Expected outcome: `.aw/state/m5z8h9/scratch` holds HEAD plus both cutover patches staged, and F-01 records `$HEAD_TREE` and `$DOCS_BASE`.
  - Execution state: pending

### Task group 2: fix CLI JSON check, inbox README docs-patch sync, and IPD templates parity (scratch worktree only)

- [ ] E-02 Fix backlog items `876ozw` and `uxbs0h` inside `.aw/state/m5z8h9/scratch`:
  1. (`876ozw`) In `agent_workflows/cli.py::_run_check`, serialize `str(repo_root)` (never a raw `Path`) inside `CommandResult.data`, and catch `MetadataSchemaError` explicitly before the backend fallback so `aw check all --json` on an unmigrated schema-1 repository emits a valid JSON error payload instead of raising `TypeError: Object of type PosixPath is not JSON serializable` or misreporting `"'check' is not supported for all."`. Add a behavioral regression test for `aw check all --json` on an unmigrated schema-1 repository and update `tests/test_check_severity_tally.py` fixtures to schema-2 log format so all tests in `tests/test_check_severity_tally.py` pass.
  2. (`uxbs0h`) Sync `.aw/inbox/README.md` inside `.aw/state/m5z8h9/scratch` to byte-match the patched `.aw/system/workflows/templates/aw-inbox-README.md` (which `agent_workflows/engine.py::collect_scaffold_members` copies into installed repos), and package that `.aw/inbox/README.md` update in `.aw/system/cutover/metastore-docs.cutover.patch` in E-05 (not in the code patch).
  - Depends on: E-01
  - Expected outcome: `tests/test_check_severity_tally.py` and `tests/test_install_inbox_lane.py` pass completely with 0 failures in scratch, and `aw check all --json` on an unmigrated schema-1 repo returns clean JSON without `TypeError`.
  - Execution state: pending

- [ ] E-03 Fix backlog item `65mw7f` inside `.aw/state/m5z8h9/scratch`:
  1. Inspect `.aw/system/workflows/assess/templates/ipd.md`, `.aw/system/workflows/assess/templates/orchestrator-ipd.md`, `agent_workflows/ipd_authoring.py::build_skeleton`, and `tests/test_ipd_templates.py` to determine the single post-cutover template contract consistent with spec `4sd62s` Section 4.1 (`artifact_meta.create` owns the two-key YAML mirror on disk while `build_skeleton` emits the body, or templates include the rendered mirror via `artifact_meta.render_in_file_mirror`).
  2. Reconcile the templates (updating `.aw/system/cutover/metastore-docs.cutover.patch` if `.aw/system/workflows/assess/templates/*.md` change, keeping docs-only hunks cleanly separated from code-patch hunks) and `tests/test_ipd_templates.py` (supplying log-format `state=` where `TemplateLintTests` calls `ipd_lint.lint_text`) so byte parity with `build_skeleton` and author-checkpoint linting both pass cleanly without weakening assertions. Record the reconciliation choice in F-02.
  - Depends on: E-02
  - Expected outcome: all collected tests in `tests/test_ipd_templates.py` pass with 0 failures, and docs-patch vs code-patch hunk boundaries remain clean.
  - Execution state: pending

- [ ] E-04 Run `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py`, `python3 -m mypy agent_workflows/cli.py agent_workflows/ipd_authoring.py`, and bare `python3 -m pytest --tb=line` (confirming 0 core failures) in `.aw/state/m5z8h9/scratch`. Record the verification summary in F-02.
  - Depends on: E-03
  - Expected outcome: all three target test modules pass completely (`-m ''`, 0 failures), `mypy` exits 0, and bare `python3 -m pytest --tb=line` passes with 0 core failures.
  - Execution state: pending

### Task group 3: package

- [ ] E-05 From the executing checkout root, separate all documentation-only changes (`.aw/inbox/README.md` from E-02 plus any `.aw/system/workflows/assess/templates/*.md` edits from E-03) cleanly from code/test changes: regenerate `.aw/system/cutover/metastore-docs.cutover.patch` cleanly against `HEAD` (containing all prior docs-patch files plus `.aw/inbox/README.md` and any updated assess templates) and re-compute `$DOCS_BASE`, then regenerate `.aw/system/cutover/metastore-code.cutover.patch` against `$DOCS_BASE` with zero file overlap between the two patches. Remove the scratch worktree (`git worktree remove --force .aw/state/m5z8h9/scratch`). Run `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` (and `tests/test_metastore_cutover_docs_patch.py` if present) in the executing checkout. Verify `git status --short` shows only `- Scope-Paths:` modified. Commit through `aw commit m5z8h9 -- .aw/records/plans/pending/20261128-metastore-330-m5z8h9-fix-cutover-cli-check-json-error-path-engine-inbox-readme-sy.ipd.md .aw/system/cutover/metastore-code.cutover.patch .aw/system/cutover/metastore-docs.cutover.patch`; never push.
  - Depends on: E-04
  - Expected outcome: both cutover patches apply cleanly over `HEAD` with zero file overlap, patch guard tests pass, scratch worktree is removed, live files outside `- Scope-Paths:` remain untouched, and one path-scoped commit is created.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Authoritative failure-class triage and minimal reproductions for `876ozw`, `uxbs0h`, and `65mw7f` are recorded in research report `6wh98r` Section 2.
- Cumulative patch scratch procedure follows executed bootstrap plan `2k5t16` (Step 0, OQ-01). Keep documentation-only changes in `.aw/system/cutover/metastore-docs.cutover.patch` and code/test changes in `.aw/system/cutover/metastore-code.cutover.patch` with zero file overlap between the two patches.
- Tests exercise code and assert on observable outcomes (`AGENTS.md` "TEST OUTCOMES, NOT CODE STRUCTURE").
- Cite code by symbol (`path::Symbol`) rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | (written by E-01) | `$HEAD_TREE` and `$DOCS_BASE` tree ids in `.aw/state/m5z8h9/scratch` (plus updated `$DOCS_BASE` if docs patch is regenerated in E-05). |
| F-02 | (written by E-03 and E-04) | Template parity choice for `65mw7f` plus verification summary across `test_check_severity_tally.py`, `test_install_inbox_lane.py`, `test_ipd_templates.py`, `mypy`, and bare core gate (0 core failures). |
| F-03 | Research report `6wh98r` Section 2 and backlog items `876ozw`, `uxbs0h`, `65mw7f` | All three parity defects reproduce cleanly on the post-`rvwuqc` switched tree and must settle before unmarked conversion batches U01 through U10. |

## Proposed changes (ordered, validatable)

1. E-01: Create scratch worktree `.aw/state/m5z8h9/scratch` with both cutover patches staged and record `$HEAD_TREE` and `$DOCS_BASE` in F-01.
2. E-02: Fix `876ozw` (`cli.py::_run_check` JSON `Path` serialization & `MetadataSchemaError` handling) and `uxbs0h` (sync `.aw/inbox/README.md` with patched `.aw/system/workflows/templates/aw-inbox-README.md` for `.aw/system/cutover/metastore-docs.cutover.patch`).
3. E-03: Fix `65mw7f` (reconcile `.aw/system/workflows/assess/templates/ipd.md` & `orchestrator-ipd.md` with `ipd_authoring.py::build_skeleton` and `tests/test_ipd_templates.py`).
4. E-04: Run `test_check_severity_tally.py`, `test_install_inbox_lane.py`, `test_ipd_templates.py`, `mypy`, and bare `python3 -m pytest --tb=line` (0 core failures).
5. E-05: Regenerate `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch`, remove scratch worktree, pass patch guard test(s), and commit path-scoped.

```mermaid
flowchart TD
    E01["E-01: Create scratch worktree with both patches"] --> P{"Patches apply cleanly?"}
    P -->|No| STOP["Stop and report"]
    P -->|Yes| E02["E-02: Fix 876ozw (cli._run_check) and uxbs0h (inbox README docs-patch sync)"]
    E02 --> E03["E-03: Reconcile 65mw7f (IPD templates and build_skeleton)"]
    E03 --> E04["E-04: Run target suites, mypy, and bare core gate"]
    E04 --> E05["E-05: Regenerate docs and code patches, run guard tests, commit"]
```

## Deferred / out of scope (with reason)

- Runtime and check-engine log-format defects (`mquirg`, `vmkwi7`, `jxfxhu`, `0dfbki`, `1aoth6`): prerequisite Order 329 (`3ekfua`).
  - Carrier: 3ekfua
- Mechanical conversion of the 225 unmarked test modules (1,342 class-(b) nodes in research report `6wh98r`): follow-on Orders 331 through 340 (`ucz8ng` through `8ath4d`).
  - Carrier: dx2zh7
- Final exact-spelling audit, `review-pilot` settlement, and final both-tier refusal table F-03: capstone plan `x1mmdp`.
  - Carrier: x1mmdp

## Scope check

- Over-scope: none. No live production, test, or template files are modified outside the declared cutover patch files.
- Under-scope: none. All three verified CLI, installer, and template-parity defects (`876ozw`, `uxbs0h`, `65mw7f`) are resolved and verified.

## Required tests / validation

- `tests/test_check_severity_tally.py`, `tests/test_install_inbox_lane.py`, `tests/test_ipd_templates.py`, `mypy` on modified modules, and bare `python3 -m pytest --tb=line` (0 core failures) in `.aw/state/m5z8h9/scratch` (V-04).
- Cumulative patch guard test `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py` and clean-tree check in the executing checkout (V-05).

## Spec / documentation sync

The `.aw/inbox/README.md` sync (`uxbs0h`) and any `.aw/system/workflows/assess/templates/ipd.md` / `orchestrator-ipd.md` edits from E-03 are packaged solely in `.aw/system/cutover/metastore-docs.cutover.patch` (consistent with spec `4sd62s` Section 4.1 and the one-commit cutover boundary C10a). No live repository docs are modified before cutover.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git worktree add --detach .aw/state/m5z8h9/scratch HEAD` command, both `git apply --index` commands exiting 0, and `$HEAD_TREE` and `$DOCS_BASE` recorded in F-01.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the `git -C .aw/state/m5z8h9/scratch diff --stat` covering `agent_workflows/cli.py`, `tests/test_check_severity_tally.py`, and `.aw/inbox/README.md`, plus the clean JSON output of `aw check all --json` on a schema-1 repo.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the template parity decision in F-02 and the `git -C .aw/state/m5z8h9/scratch diff --stat` covering the reconciled templates / `agent_workflows/ipd_authoring.py` / `tests/test_ipd_templates.py`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste the passing `python3 -m pytest -o addopts="" -m '' tests/test_check_severity_tally.py tests/test_install_inbox_lane.py tests/test_ipd_templates.py` summary output, `mypy` exiting 0, and the bare `python3 -m pytest --tb=line` summary line showing 0 failures.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `git apply --stat .aw/system/cutover/metastore-docs.cutover.patch` and `git apply --stat .aw/system/cutover/metastore-code.cutover.patch`, passing `python3 -m pytest -o addopts="" -v tests/test_metastore_cutover_code_patch.py`, `git worktree list` showing `.aw/state/m5z8h9/scratch` removed, `git status --short` confirming only `- Scope-Paths:` modified, and the `aw commit m5z8h9` output naming the commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:3ekfua` is satisfied; open questions: none open. Edit code, tests, and docs/templates ONLY inside `.aw/state/m5z8h9/scratch`. Scope fence: `- Scope-Paths:` declares this plan, `.aw/system/cutover/metastore-code.cutover.patch`, and `.aw/system/cutover/metastore-docs.cutover.patch`. Honesty rule: you MUST paste the ACTUAL runner output of every command named in V-01 through V-05. Commits: commit only through `aw commit m5z8h9 -- <paths>`; never push. Lifecycle transition: in a managed runner lane, stop after committing the updated plan and let the runner run `aw ipd finalize`; in a hand-run session, run `aw ipd finalize` after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`.
