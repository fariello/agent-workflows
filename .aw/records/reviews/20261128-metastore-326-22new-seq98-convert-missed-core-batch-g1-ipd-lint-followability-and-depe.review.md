---
subject: 22new-seq98
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/22new-seq98.jsonl; use aw show 22new-seq98; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 22new-seq98

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T152149Z-3403443`). The target plan `.aw/records/plans/pending/20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined backlog items `49yar-win94` and `55qer-tar83`; spec `45xew-rij49` (Sections 4.1 through 4.4); `Set: metastore` orchestrator `49hok-bak49` (rows 325 through 328, `E-234..E-237`) and sibling plans `70fod-bef11`, `96rag-wec18`, `99yem-pej42`, and `70pav-qiq66`; both cutover patches (`.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch`, inspected via a read-only temporary git index); post-patch `agent_workflows/ipd_lint.py`, `conftest.py`, `tests/record_builder.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, `tests/test_ipd_dependency_check.py`, and `tests/test_metastore_cutover_code_patch.py`. It found two `HIGH`, one `MEDIUM`, and one `LOW` finding (`PR-001..PR-004`), all `Overall:Low` remediation risk and all fixed in place. No production code or test code was modified.

### Step T

1. Yes; the plan updates `.aw/system/cutover/metastore-code.cutover.patch` (relied on by downstream `metastore` plans `96rag-wec18`, `99yem-pej42`, `70pav-qiq66`, `95jip-sef30`, and `45mih-hop53`), converting four foundational linter and dependency-check regression test suites (`tests/test_ipd_lint.py`, `tests/test_ipd_followability.py`, `tests/test_readers_ipd_lint.py`, `tests/test_ipd_dependency_check.py`).
2. No; the plan converts test fixtures inside the cutover code patch only and does not touch privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups and 1 work `Scope-Path` (`.aw/system/cutover/metastore-code.cutover.patch`), covering 4 tightly related linter and dependency test modules.
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (the plan file itself and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; weakening assertions or converting fixtures incorrectly in `test_ipd_lint.py`, `test_ipd_followability.py`, `test_readers_ipd_lint.py`, or `test_ipd_dependency_check.py` could mask real post-cutover linter or dependency-gate regressions, and regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong base tree id would corrupt the cumulative cutover patch for all downstream `metastore` plans.

AW-TIER: complex

### Step R1

- Checked: every cited artifact, patch, module, and test file: backlog items `49yar-win94` and `55qer-tar83`; spec `45xew-rij49` (Sections 4.1-4.4); orchestrator `49hok-bak49` (rows 325-328, `E-234..E-237`); sibling plans `70fod-bef11`, `96rag-wec18`, `99yem-pej42`, and `70pav-qiq66`; `.aw/system/cutover/metastore-docs.cutover.patch` and `.aw/system/cutover/metastore-code.cutover.patch` (reconstructed in a read-only temporary git index); post-patch `agent_workflows/ipd_lint.py` (`_get_history_events` lines 373-382, `parse` lines 950-956, `lint_text` lines 3160-3181, `lint_file` lines 3452-3476, `_lint_file_impl` lines 3520-3570), `conftest.py` (`pytest_collection_modifyitems` lines 131-163), `tests/record_builder.py` (lines 1-26), `tests/test_ipd_lint.py` (`_conforming_child` lines 126-177, `text_only` sites lines 175, 1687, 3706, `@pytest.mark.livecorpus` tests lines 1012, 2415, 3827, 4031, 4117-4135), `tests/test_ipd_followability.py` (lines 1-102), `tests/test_readers_ipd_lint.py` (lines 1-260, 380-448), `tests/test_ipd_dependency_check.py` (`_plan` lines 82-110, `_spec` lines 113-123, `_doc` lines 602-619, `@pytest.mark.livecorpus` lines 946-962 and 1278-1288, `_plan_from_spec` lines 975-999, `FromSpecSchemaRecognitionTests` lines 1206-1215), and `tests/test_metastore_cutover_code_patch.py`.
- Found: `ipd_lint.lint_text` takes `_history_loader=` (leading underscore, not `history_loader=`), `ipd_lint.parse` takes only `state=`/`path=` (not `_history_loader=`), and `tests/test_readers_ipd_lint.py` calls `lint_file`, `lint_text`, and `run_lint` rather than `parse` (`PR-001`); `tests/test_ipd_dependency_check.py` has five `text_only=True` sites (not only `_plan` and `_spec`) plus unmarked tests executed on explicit-path pytest, and `tests/test_ipd_followability.py` mutates `- Highest E allocated: 01` in text before calling `lint_text` without `state=` (`PR-002`); `conftest.py` skips the `@pytest.mark.core` filter on explicit-path pytest invocations (`PR-003`). All findings fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01..E-05` to `V-01..V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (2 tracked paths), `- Item-Dependencies: executed:70fod-bef11` (consistent with `49hok-bak49` row 326 and `96rag-wec18` depending on `executed:22new-seq98`), re-derivation convention for collected test counts, runtime-demonstration reachability (all `V-01..V-05` demand test runs and git/patch outputs reachable by construction), durable carriers for all deferred items (`70fod-bef11`, `96rag-wec18`, `99yem-pej42`, `70pav-qiq66`), and `## Approval and execution gate` execution contract.
- Found: `E-04`/`V-04` mislabeled explicit-path pytest as a `core`-only run, `V-05` hardcoded `all 3 tests PASSED`, `E-05` lacked explicit `git -C` commands from the executing checkout root, and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-003`). Fixed in place.

### Step R3

- Checked (full form, `complex` tier):
  - Anti-regression / gate-integrity preservation: `E-02`, `E-03`, `E-04`, and `## Approval and execution gate` forbid weakening assertions or editing production code silently; any real production bug in `ipd_lint.py` or `check_engine.py` stops execution and is reported; any rule-4 test deletion requires citing the governing spec `45xew-rij49` clause in `F-02`; any remaining failure in `F-03` must be an allowed `"run aw migrate metadata"` refusal on unmigrated `REPO_ROOT`.
  - Workspace containment and secrets: all test edits occur strictly inside gitignored `.aw/state/22new-seq98/scratch`, removed before commit; no secrets, credentials, or outbound network calls are introduced.

### Step R4

- Checked: correctness, data integrity, architecture, anti-regression, testing/verification, KISS, right-sizing/conceptual density per E-item, and `## Spec / documentation sync`.
- Found:
  - Wrong `history_loader=` parameter name on `ipd_lint.lint_text` and invalid parameter assumption on `ipd_lint.parse` (`PR-001`).
  - Three omitted `text_only=True` sites in `tests/test_ipd_dependency_check.py` (`_doc`, `_plan_from_spec`, `FromSpecSchemaRecognitionTests`) and string-only mutation trap in `tests/test_ipd_followability.py` (`PR-002`).
  - Misleading core-tier label on explicit-path pytest, hardcoded `all 3 tests PASSED` bar in `V-05`, scratch-directory patch-write ambiguity in `E-05`, and missing finalize scope-fence wording in gate (`PR-003`).
  - Technical writing polish and `F-05` static-audit anchor (`PR-004`).
- Right-sizing check: 5 E-items across 3 task groups, 1 work `Scope-Path` (`.aw/system/cutover/metastore-code.cutover.patch`). Splitting the 15 missed core modules into batch G1 (4 lint/dependency modules, 49 core failures) and batch G2 (`96rag-wec18`, 11 smaller core modules + 2 slow modules) keeps `22new-seq98` tightly cohesive around `ipd_lint` and `check_engine` dependency checks. Cleanly executable in one focused pass with no further split needed.
- Spec and documentation sync check: verified spec `45xew-rij49` Sections 4.1, 4.2, 4.3, and 4.4 already govern log-backed plan metadata and linter readers; no spec or doc change is required.

### Step R5

- Checked (all eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`):
  - QA/QC: caught the `TypeError` from passing `history_loader=` instead of `_history_loader=` to `ipd_lint.lint_text` (`PR-001`) and the three omitted `text_only=True` sites in `tests/test_ipd_dependency_check.py` (`PR-002`).
  - Testing and regression: caught the `conftest.py` explicit-path test-selection rule (running unmarked tests alongside `core` tests in `tests/test_ipd_dependency_check.py`), the `tests/test_ipd_followability.py` `_with_items` state-mutation requirement, and the hardcoded `all 3 tests PASSED` bar in `V-05` (`PR-002`, `PR-003`).
  - Architect: preserved reader parity (`lint_file` vs `lint_text` with `state=` and `_history_loader=`) and the `query_calls <= 2` single-scan invariant in `tests/test_readers_ipd_lint.py` (`PR-001`).
  - Software engineer: specified explicit `git -C .aw/state/22new-seq98/scratch` commands from the executing checkout root in `E-05` (`PR-003`).
  - UI/UX / Power user / Novice / Stakeholder: clarified `Concern`, `Scope`, and `Project conventions` with plain-language explanations for all first-use IDs (`PR-004`).

### Step R6

- Checked: decomposition and splitting criteria across all 5 E-items and 4 test modules.
- Conclusion: no split needed. Batch G1 is already the bounded 4-module lint/dependency split of backlog item `49yar-win94` (separated from `70fod-bef11` production fixes, `96rag-wec18` batch G2, and `99yem-pej42` unmarked triage). `E-02` pairs `test_ipd_lint.py` with `test_ipd_followability.py` (which imports `_conforming_child` from `test_ipd_lint.py`), and `E-03` pairs `test_readers_ipd_lint.py` with `test_ipd_dependency_check.py`.

### Step R7

- Checked: `Set: metastore` cross-plan consistency across orchestrator `49hok-bak49` (rows 325-328, `E-234..E-237`), reviewed predecessor `70fod-bef11` (Order 325), pending successors `96rag-wec18` (Order 327, `- Item-Dependencies: executed:22new-seq98`), `99yem-pej42` (Order 328, `- Item-Dependencies: executed:96rag-wec18`), and `70pav-qiq66` (Order 257, includes `executed:22new-seq98` in `- Item-Dependencies:`).
- Conclusion: dependency ordering (`53rot-fuh82 -> 70fod-bef11 -> 22new-seq98 -> 96rag-wec18 -> 99yem-pej42 -> 70pav-qiq66 -> 95jip-sef30 -> 45mih-hop53`), scope partitioning (zero overlap with `70fod-bef11`'s production fixes or `96rag-wec18`'s 11 core + 2 slow modules), and backlog carrier link (`49yar-win94` graduated to `22new-seq98`, `96rag-wec18`, `99yem-pej42`) are consistent across the Set.

### Step S5

- Checked: `## Open questions` (`None open`). All four findings (`PR-001..PR-004`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (post-patch `agent_workflows/ipd_lint.py`, `conftest.py`, `tests/record_builder.py`, the four batch G1 test files, and workflow contracts). Three reversible review decisions are recorded in `### Decisions` (`D-1..D-3`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.

### Pass 2

- Re-checked the complete revised plan: front matter (`- Status: reviewed`, `- Review-Depth: complex`, `- Readiness: go-pending-approval`), `## Workflow history`, `## Goal`, `E-01..E-05`, `## Project conventions discovered (Step 0)`, `## Findings` (`F-01..F-05`), `## Proposed changes` and Mermaid `flowchart TD`, `## Deferred / out of scope` (carriers `70fod-bef11`, `96rag-wec18`, `99yem-pej42`, `70pav-qiq66`), `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-05`, and `## Approval and execution gate`.
- Swept for superseded wording (zero remaining `history_loader=` without underscore, zero claim that `ipd_lint.parse` accepts `_history_loader=` or that `tests/test_readers_ipd_lint.py` calls `parse`, zero hardcoded `all 3 tests PASSED` bar).
- Verified `5/5` E/V bijection, unchanged `- Scope-Paths:` and `- Item-Dependencies:`, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R4 / `ipd_lint.lint_text` (`_history_loader=`) and `ipd_lint.parse` signatures | post-patch agent_workflows/ipd_lint.py:373-382,950-956,3160-3171,3520-3523 (`_get_history_events`, `parse`, `lint_text`, `_lint_file_impl`); post-patch tests/test_readers_ipd_lint.py:150-151,249-250,387-388,442; .aw/records/plans/pending/20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md:46,54,75 | `E-02(1)`, `E-03(1)`, and `Project conventions` instruct passing `history_loader=` to `ipd_lint.lint_text` and `ipd_lint.parse`, but `lint_text`'s parameter is `_history_loader=` (leading underscore), `ipd_lint.parse` accepts only `state=` and `path=`, and `tests/test_readers_ipd_lint.py` invokes `lint_file`, `lint_text`, and `run_lint` (never `parse`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `E-02(1)`, `E-03(1)`, `Project conventions`, and `F-05` to name `_history_loader=` on `ipd_lint.lint_text`, state that `ipd_lint.parse` accepts `state=`/`path=` only, and align `E-03(1)` with `lint_file`, `lint_text`, and `run_lint` (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R4 / Omitted `text_only=True` sites in `tests/test_ipd_dependency_check.py` and `tests/test_ipd_followability.py` state wiring | post-patch tests/test_ipd_dependency_check.py:106,119,602-619,975-999,1206-1215 (`_plan`, `_spec`, `_doc`, `_plan_from_spec`, `FromSpecSchemaRecognitionTests`); post-patch tests/test_ipd_followability.py:20-39,65,99-102 (`_post_cutover`, `_with_items`); conftest.py:142-163; .aw/records/plans/pending/20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md:47,55 | `E-03(2)` named only `_plan` and `_spec` in `tests/test_ipd_dependency_check.py`, omitting three more `text_only=True` sites (`_doc`, `_plan_from_spec`, and inline `FromSpecSchemaRecognitionTests`) whose unmarked tests run under explicit-path pytest; `E-02(2)` implied a string-returning `_conforming_child` suffices for `tests/test_ipd_followability.py`, whereas `_with_items` mutates `- Highest E allocated: 01` in text and calls `lint_text` without `state=`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02(2)`, `E-03(2)`, `Scope check`, and `F-05` to cover all five `text_only=True` sites in `tests/test_ipd_dependency_check.py` (both `core` and unmarked tests) and to require `state=` or `RecordBuilder(repo)` + `lint_file` for `tests/test_ipd_followability.py` (`D-2`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 / R4 / S7 / Explicit-path pytest tier label, `V-05` hardcoded test count, `E-05` `git -C` patch write, and gate scope fence | conftest.py:142-163; .aw/system/workflows/plan-review/steps/r2-executability.md:57-65; .aw/system/workflows/plan-review/steps/s7-finalize.md:31-46; .aw/records/plans/pending/20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md:60,67,152,156,165 | `E-04`/`V-04` labeled explicit-path `pytest` a `core`-only run even though `conftest.py` applies the `core` filter only on bare `TESTPATHS` runs; `V-05` hardcoded `all 3 tests PASSED`; `E-05` lacked explicit `git -C` commands from the executing checkout root; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified default explicit-path vs all-tiers runs in `E-04`/`V-04`, rewrote `V-05` to demand all collected guard tests pass with `-v` aligned in `E-05`/`V-05`, used explicit `git -C .aw/state/22new-seq98/scratch` commands in `E-05`, and completed the finalize scope-fence clause in `## Approval and execution gate` (`D-3`). Recommendation strength: very strong. |
| PR-004 | LOW | IN-SCOPE | P / Technical writing standard clarity, first-use ID explanations, and spec sync precision | .aw/system/workflows/technical-writing/technical-writing.md (Requirements 1, 2, 5, 11); .aw/records/plans/pending/20261128-metastore-326-22new-seq98-convert-missed-core-batch-g1-ipd-lint-followability-and-depe.ipd.md:5-6,30,80-87,129 | `Concern` and `Scope` packed unexplained internal IDs into dense sentences; `## Spec / documentation sync` cited Sections 4.1-4.7 broadly instead of Sections 4.1, 4.2, 4.3, and 4.4; and `## Findings` lacked a static-audit anchor (`F-05`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split run-on sentences in `Concern`, `Scope`, and `E-01..E-05`, explained first-use IDs in plain language, narrowed spec sync to Sections 4.1, 4.2, 4.3, and 4.4, and added `F-05`. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `## Project conventions` | Dense sentences with unexplained internal IDs; referenced `history_loader=` on `lint_text` and `parse` | Clear direct sentences explaining first-use IDs; names `_history_loader=` on `lint_text` and `state=` on `parse`; clarifies explicit-path coverage of core and unmarked tests | PR-001, PR-003, PR-004 |
| `E-02`, `E-03`, `E-04`, `E-05`, `V-02`, `V-03`, `V-04`, `V-05` | `history_loader=` on `lint_text`/`parse`; only `_plan`/`_spec` named in `test_ipd_dependency_check.py`; string-only `_conforming_child` hint for `test_ipd_followability.py`; mislabeled core-tier run; hardcoded `all 3 tests PASSED` in `V-05` | Correct `_history_loader=` / `state=` signatures; all five `text_only=True` sites in `test_ipd_dependency_check.py`; explicit `state=` or `lint_file` for `test_ipd_followability.py`; accurate explicit-path vs all-tiers description; explicit `git -C` commands; re-derived guard-test bar | PR-001..PR-003 |
| `## Findings`, `## Spec / documentation sync`, `## Approval and execution gate` | 4 findings (`F-01..F-04`); broad Sections 4.1-4.7 sync claim; gate omitted `--scope-reason`/`--scope-ack` | Added `F-05` static audit, narrowed spec sync to Sections 4.1, 4.2, 4.3, 4.4, and completed finalize scope-fence wording in gate | PR-003, PR-004 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Which parameter names should `E-02(1)` and `E-03(1)` specify for pure `ipd_lint` calls? | Specify `state=` and `_history_loader=` on `ipd_lint.lint_text` and `state=`/`path=` only on `ipd_lint.parse`, and focus `tests/test_readers_ipd_lint.py` on its actual calls (`lint_file`, `lint_text`, `run_lint`). | Keep `history_loader=` on both `lint_text` and `parse` (rejected: raises `TypeError` at runtime against post-patch `agent_workflows/ipd_lint.py`). | Post-patch `agent_workflows/ipd_lint.py:373-382,950-956,3160-3171,3520-3523`; `tests/test_readers_ipd_lint.py:150-151,442`. | yes |
| D-2 | Should `E-03(2)` convert all five `text_only=True` sites in `tests/test_ipd_dependency_check.py` (including unmarked test classes) instead of only `_plan` and `_spec`? | Convert all five `text_only=True` sites (`_plan`, `_spec`, `_doc`, `_plan_from_spec`, and `FromSpecSchemaRecognitionTests`) while leaving the two `livecorpus` `REPO_ROOT` tests untouched for `F-03`. | Convert only `_plan` and `_spec` and leave `_doc`, `_plan_from_spec`, and `FromSpecSchemaRecognitionTests` for `99yem-pej42` (rejected: `conftest.py` runs all non-slow, non-livecorpus tests on explicit file paths, so `E-04`'s explicit-path run would fail immediately if those three sites stayed unconverted). | Post-patch `tests/test_ipd_dependency_check.py:106,119,602-619,975-999,1206-1215`; `conftest.py:142-163`. | yes |
| D-3 | How should `E-04`/`V-04` label the two pytest invocations over the four batch G1 modules? | Label `python3 -m pytest <4 files>` as the default explicit-path suite (all `core` and unmarked non-slow, non-livecorpus tests) and `-o addopts="" -m '' <4 files>` as the all-tiers suite (adding `livecorpus`). | Keep calling `python3 -m pytest <4 files>` the "core-tier run" (rejected: factually inaccurate per `conftest.py:147-151` because explicit paths bypass the bare-invocation `core` filter). | Post-patch `conftest.py:131-163`; `pyproject.toml:201-227`. | yes |
