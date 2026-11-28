# Review findings: ipd qh6a6q

- Subject-Id: qh6a6q
- Subject-Type: ipd
- Reviewed-At: 2026-11-28
- Reviewer: antigravity/gemini
- Verdict: APPROVE WITH REVISIONS APPLIED

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261128T192515Z-4014176`). The target plan `.aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings). The review examined research report `6wh98r` (Sections 1, 3, and 4); spec `4sd62s` Sections 4.1 through 4.4; backlogs `dx2zh7` and `ldfefd`; executed bootstrap plan `2k5t16` Step 0; `Set: metastore` orchestrator `63ib9r` (`E-243`, `V-243`, Order 334 table row), prerequisites `3ekfua` (Order 329) and `g1hcns` (Order 333), and successor `5chdxb` (Order 335); all 23 Batch U04 test modules on disk plus `.aw/system/cutover/metastore-code.cutover.patch` (including detailed inspection of `tests/test_handoff_ready_gate.py`, `tests/test_freeze_time_refusal.py`, `tests/test_explicit_dir_subdir_resolution.py`, `tests/test_history_block_bounding.py`, and `tests/test_finalize_disregarded_record.py`); and cross-module imports across `tests/` (including `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py`). It found one `HIGH`, one `MEDIUM`, and one `LOW` finding (`PR-001`, `PR-002`, `PR-003`), all `Overall:Low` remediation risk and all fixed in place. No `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed, and a full sweep confirmed no superseded wording remained (`AW-REVIEW: DONE`). No production code or test code was modified.

### Step T

1. No; the plan converts 23 unmarked test modules strictly inside `.aw/system/cutover/metastore-code.cutover.patch` without changing any spec, CLI option, output format, file format, or production contract.
2. No; the plan edits only test files inside gitignored `.aw/state/qh6a6q/scratch` and packages `.aw/system/cutover/metastore-code.cutover.patch`, without touching privacy, commit-lock, worktree-isolation, merge-to-main, or sandbox guard modules.
3. No; bounded to 5 execution items across 3 task groups covering 23 cohesive alphabetical test modules (145 class-(b) nodes plus pre-cutover `bkprev`/`spprev` fixtures in `tests/test_handoff_ready_gate.py`).
4. Yes; `- Scope-Paths:` declares both tracked files modified by this plan (this plan file and `.aw/system/cutover/metastore-code.cutover.patch`).
5. Yes; regenerating `.aw/system/cutover/metastore-code.cutover.patch` against the wrong `$BASE`, weakening assertions, misdiagnosing the `3ekfua`-handed-off `bkprev`/`spprev` fixtures in `tests/test_handoff_ready_gate.py`, or breaking exported helpers `_init_repo`/`_write_plan` in `tests/test_freeze_time_refusal.py` (imported by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` in Batch U08 `q0vo0y`) would break downstream batches or capstone `x1mmdp`.

AW-TIER: standard

### Step R1

- Checked: every cited artifact and all 23 Batch U04 test modules plus cross-module imports across `tests/`: research report `6wh98r` (Sections 1, 3, and 4 rows 65-88 excluding row 66 `tests/test_family_root_agent_conformance.py` owned by `x1mmdp` F-03); spec `4sd62s` Sections 4.1 through 4.4; backlogs `dx2zh7` and `ldfefd`; executed plans `2k5t16` Step 0 and `89mtbl` F-02; orchestrator `63ib9r` (`E-243`, `V-243`), reviewed prerequisite `3ekfua` (Order 329, `Scope` and Step 0 conventions), prerequisite `g1hcns` (Order 333), and successor `5chdxb` (Order 335, `- Item-Dependencies: executed:qh6a6q`); `tests/test_metastore_cutover_code_patch.py`; and all 23 test modules (`tests/test_explicit_dir_subdir_resolution.py` through `tests/test_history_consumers_shared_reader.py`), confirming none carry `@pytest.mark.core`, `@pytest.mark.slow`, or `@pytest.mark.livecorpus`, and `REPO_ROOT` in `tests/test_explicit_dir_subdir_resolution.py` is used strictly for `PYTHONPATH`.
- Found: (1) cross-plan contradiction with reviewed prerequisite `3ekfua` over `tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule` pre-cutover `bkprev`/`spprev` fixtures (`PR-001`); (2) unflagged cross-module helper contract on `tests/test_freeze_time_refusal.py::_init_repo` and `_write_plan` imported by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` (`PR-002`). Both fixed in place.

### Step R2

- Checked: E/V bijection (`5/5`: `E-01` through `E-05` to `V-01` through `V-05`, `- Highest E allocated: 05`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04 -> E-05`), `- Scope-Paths:` (this plan and `.aw/system/cutover/metastore-code.cutover.patch`), `- Item-Dependencies: executed:g1hcns`, concrete per-item evidence in `V-01` through `V-05`, no hardcoded collected test counts, runtime-demonstration reachability (all `V-*` items demand pytest/git/commit outputs reachable by construction via `E-01` through `E-05`), durable pending carriers for all deferred items (`3ekfua`, `m5z8h9`, `5chdxb`, `x1mmdp`), and `## Approval and execution gate` execution contract.
- Found: `Scope` omitted that Batch U04 has zero `REPO_ROOT` schema-1 refusals, and `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures" / allowed-refusal boilerplate; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U04 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording (`PR-002`). Fixed in place.

### Step R3

- Checked (full form, `standard` tier):
  - Workspace containment and pre-cutover boundary: all test edits run strictly inside gitignored `.aw/state/qh6a6q/scratch`, removed in `E-05` before committing; `.aw/system/cutover/metastore-docs.cutover.patch` and all live source/test files remain untouched; production code is never modified silently.
  - Secrets and external calls: none introduced; all tests run against local temporary repositories.

### Step R4

- Checked: correctness and data integrity, architecture and operability, anti-regression and domain invariants (including the `3ekfua` handoff on `tests/test_handoff_ready_gate.py` and the `tests/test_freeze_time_refusal.py` cross-module helper contract), testing and verification, KISS and principles, right-sizing and conceptual density per E-item (12 modules / 65 nodes in `E-02`, 11 modules / 80 nodes in `E-03`), and `## Spec / documentation sync`.
- Found: cross-plan handoff contradiction with `3ekfua` (`PR-001`), unflagged cross-module helper contract, hedged non-live-repo wording on a zero-live-repo batch, inaccurate mixed-tier core phrasing in `E-04`, and incomplete gate finalize scope-fence wording (`PR-002`); prose polish, singular/plural grammar on 1-failure bullets, and missing `F-05` static-audit anchor (`PR-003`). Fixed in place.
- Spec and documentation sync check: verified spec `4sd62s` Sections 4.1 through 4.4 already define the log-backed metadata format; no spec or documentation edit is needed.

### Step S5

- Checked: `## Open questions` (`None open`). All three findings (`PR-001`, `PR-002`, `PR-003`) have `Overall:Low` remediation risk and are settled by authoritative repository evidence (`3ekfua`, `6wh98r`, the 23 Batch U04 modules, cross-module importers in `tests/`, `s7-finalize.md`, and `technical-writing.md`). Two reversible review decisions are recorded in `### Decisions` (`D-1`, `D-2`). No blocking or human-owned question remains; outcome JSON records `{"questions": []}`.
- Sweep & re-review check (`s6-rereview.md`): no `E-*`/`V-*` items, `- Scope-Paths:`, or `- Item-Dependencies:` changed; full re-read confirmed `5/5` E/V bijection, zero bare `file:line` citations in the plan, zero em or en dashes, and clean `aw ipd lint --phase review-finalize --agent`.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R4 / Cross-plan handoff contradiction on `tests/test_handoff_ready_gate.py` (`3ekfua` vs `qh6a6q`) | `.aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md:6,80`; `tests/test_handoff_ready_gate.py:682-776`; `.aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md:6,72,98` | `qh6a6q` stated that prerequisite `3ekfua` (`0dfbki`) resolves all 3 `TestGraduationIncompleteCheckRule` failures in `tests/test_handoff_ready_gate.py`, leaving only `TestPredicateUnit::test_failure_kind_3_plan_lint_failing`. Reviewed prerequisite `3ekfua` explicitly hands off converting the pre-cutover `bkprev` and `spprev` fixtures in `TestGraduationIncompleteCheckRule` (both pass `when="2026-10-06"` with legacy `history=["- 2026-10-01 ..."]` strings that `RecordBuilder` emits as `op == "note"` rather than pre-cutover `observed_day` events) to Batch U04 (`qh6a6q`). Leaving this contradiction unfixed would mislead the executor into treating `bkprev`/`spprev` failures as a production regression. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reconciled `Scope`, `E-03` (#9), `Project conventions`, and `F-05` with `3ekfua`: `3ekfua` fixes production `op == "create"` / `observed_day` date reading while Batch U04 converts both `TestPredicateUnit::test_failure_kind_3_plan_lint_failing` and the pre-cutover `bkprev`/`spprev` fixtures in `TestGraduationIncompleteCheckRule` (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / R2 / R4 / S7 / Unflagged cross-module helper contract, hedged live-repo failure bar, inaccurate mixed-tier phrasing, and incomplete finalize scope-fence wording | `.aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md:52-67`; `tests/test_attended_session.py:68`; `tests/test_run_proposal_channel.py:1075`; `tests/test_freeze_time_refusal.py:28-120`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:37-46`; `.aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md:6,31,46-85,165-187` | `tests/test_freeze_time_refusal.py` exports `_init_repo` and `_write_plan` imported directly by `tests/test_attended_session.py` and `tests/test_run_proposal_channel.py` (Batch U08 `q0vo0y`), unflagged in the plan; `Scope` omitted that Batch U04 has zero `REPO_ROOT` schema-1 refusals while `Goal`, `Scope`, `E-02`..`E-04`, `V-02`..`V-04`, and `F-03` hedged with "0 non-live-repo failures"; `E-04` referred to `@pytest.mark.core` tests inside mixed-tier modules when U04 has zero `@pytest.mark.core` modules; `V-05` omitted "all collected guard tests passing with 0 failures"; and `## Approval and execution gate` omitted `--scope-reason`/`--scope-ack` finalize scope-fence wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flagged `tests/test_freeze_time_refusal.py::_init_repo` and `_write_plan` in `Scope`, `E-03`, and `Project conventions`, tightened `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04` to strict 0 failures (exit 0) and `F-03` to expected `none`, corrected `E-04` core-gate phrasing, tightened `V-05` guard-test wording, and completed finalize scope-fence wording in `## Approval and execution gate` (`D-2`). Recommendation strength: very strong. |
| PR-003 | LOW | IN-SCOPE | P / Technical writing clarity, singular/plural grammar, first-use ID explanations, and `F-05` static-audit anchor | `.aw/system/workflows/technical-writing/technical-writing.md` (Requirements 1, 2, 5, 11); `.aw/records/plans/pending/20261128-metastore-334-qh6a6q-convert-unmarked-test-batch-u04-23-modules-explicit-dir-subd.ipd.md:5-6,47,58,68,72,102-110` | `Concern` and `Scope` packed unexplained internal IDs (`g1hcns`, `ldfefd`, `m0001`, `F-02`, `0dfbki`) into dense parentheticals, four 1-failure module bullets in `E-02` and `E-03` read `1 class-(b) failures`, and `## Findings` lacked a static-audit row (`F-05`) verifying all 23 module paths, counts, markers, handoff details, and cross-module contracts. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `Concern`, `Scope`, and `Goal` with plain-language first-use explanations, fixed singular/plural grammar on the four 1-failure bullets, and added `F-05` static-audit row. Recommendation strength: strong. |

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter (`Concern`, `Scope`), `## Goal`, `E-02` through `E-04`, `Project conventions`, `## Findings`, `V-02` through `V-05`, `## Approval and execution gate` | Claimed `3ekfua` resolves all 3 `TestGraduationIncompleteCheckRule` failures without mentioning `bkprev`/`spprev` fixture handoff; unflagged `tests/test_freeze_time_refusal.py` helper contract; hedged "0 non-live-repo failures" on a zero-live-repo batch; inaccurate mixed-tier core phrasing in `E-04`; plural `1 class-(b) failures`; no `F-05` static-audit row; gate omitted `--scope-reason`/`--scope-ack` | Reconciled `tests/test_handoff_ready_gate.py` `bkprev`/`spprev` fixture handoff with `3ekfua`; flagged `tests/test_freeze_time_refusal.py::_init_repo` and `_write_plan`; strict 0 failures (exit 0) bar across `Goal`, `Scope`, `E-02`..`E-04`, and `V-02`..`V-04`; corrected `E-04` core-gate phrasing and singular/plural grammar; clarified first-use IDs; added `F-05`; completed finalize scope-fence wording in gate | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should Batch U04 (`qh6a6q`) explicitly include converting the pre-cutover `bkprev`/`spprev` fixtures in `tests/test_handoff_ready_gate.py::TestGraduationIncompleteCheckRule`? | Yes; reconcile `qh6a6q` with reviewed prerequisite `3ekfua`, which fixes production `op == "create"` / `observed_day` reading and leaves those legacy-`history` test fixtures to Batch U04. | Leave `qh6a6q` claiming `3ekfua` resolves all 3 `TestGraduationIncompleteCheckRule` failures (rejected: contradicts reviewed `3ekfua` and would mislead the U04 executor into stopping on a false-positive production-bug report). | `.aw/records/plans/pending/20261128-metastore-329-3ekfua-fix-cutover-log-format-defects-in-status-set-artifact-meta-r.ipd.md:6,80`; `tests/test_handoff_ready_gate.py:708-719,751-760`. | yes |
| D-2 | Should Batch U04 enforce a strict 0-failures (exit 0) bar and explicitly flag the `tests/test_freeze_time_refusal.py` cross-module helper contract? | Yes; enforce 0 failures (exit 0) across all 23 modules (no live-repo refusals exist in U04 per `6wh98r` Section 1) and flag `_init_repo`/`_write_plan` in `Scope`, `E-03`, `Project conventions`, and `F-05`. | Keep generic "0 non-live-repo failures" boilerplate and leave cross-module imports undocumented (rejected: weakens the acceptance bar on a zero-live-repo batch and risks breaking `tests/test_attended_session.py` and Batch U08 `q0vo0y`). | `.aw/records/research/20261128-metastore-01-6wh98r-unmarked-cutover-failure-triage.research-report.md:52-67`; `tests/test_attended_session.py:68`; `tests/test_run_proposal_channel.py:1075`. | yes |
