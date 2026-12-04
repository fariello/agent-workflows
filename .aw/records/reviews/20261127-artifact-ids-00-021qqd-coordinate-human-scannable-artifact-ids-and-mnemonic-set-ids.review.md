---
subject: 021qqd
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/021qqd.jsonl; use `aw show 021qqd`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 021qqd

## Subject-Path

.aw/records/plans/pending/20261127-artifact-ids-00-021qqd-coordinate-human-scannable-artifact-ids-and-mnemonic-set-ids.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | Used `MNCuVCu-CuVCuMN` without defining its character classes | Defined `M` (`1-9`), `N` (`0-9`), `Cu` (lowercase ASCII consonant excluding `l`), and `V` (`aeiou`) with example `43bim-tox82` and spec `2aqq1c` R1/R2 | Technical writing standard requirement 1 (explain unfamiliar terms on first use) |
| `## Scope`, Mermaid diagram, `## Approval and execution gate` | Described all three prerequisites (`63ib9r`, `3xwbvs`, `92ujfc`) as unexecuted | Noted `63ib9r` (`metastore`) is already `executed` while `3xwbvs` (`selectors`) and `92ujfc` (`comphome`) remain pending, and noted governing spec `2aqq1c` is currently `to-review` | Factual accuracy (`F-01`) and diagram-text alignment (requirement 12d) |
| `## Validation and cross-check` | Contained two em dashes (`U+2014`) in boilerplate and omitted qualified spec `2aqq1c` citations | Replaced both em dashes with plain punctuation (cleared both `IPD-C802` advisories) and added qualified `2aqq1c` R/AC citations across `E-01..E-04` and `V-01..V-04` | Cleared `IPD-C802` advisories and satisfied post-cutover `from_spec` trace rule (`F-03`) |
| `## Approval and execution gate` | Three-bullet execution contract omitting approval, spec approval, `OQ-01`, scope fence, validation honesty, and standalone finalize fallback | Replaced with five-clause execution contract with conditional runner vs. standalone retirement ownership and post-cutover `scope_paths` | `steps/r2-executability.md` and `steps/s7-finalize.md` execution-contract rules (`F-02`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| P-01 | `## Scope`, `## Child IPDs, sequence, and dependencies`, `## Scope check`, `OQ-01` | Orchestrator claims `Under-scope: none` across spec `2aqq1c` R1-R6 / AC-1-AC-6, while ~28 consumer modules and 5 additional artifact-minting modules across `agent_workflows/` are not owned by any of the four declared children (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) | Maintainer decision on how Set `artifact-ids` should close the ~28 unowned consumer modules and 5 additional minting modules (`F-04` / `OQ-01`) | Add numbered child plan(s) to `021qqd` before `k6s16e`/`1k9mzr` covering the ~28 unowned consumer modules and 5 remaining minting/mnemonic-setid modules (or widen `is_valid_id6`/`mint_id6` and add one focused child plan for custom regexes and `artifact_rename.py`) | medium |

### Step T

Skipped: `021qqd` is an Order-00 orchestrator (`plan_role: orchestrator` in `.aw/records/meta/021qqd.jsonl`), not rated by Check T per spec `k3yx72` Section 5.1 (`--review-depth orchestrator`).

### Step R1

- Checked: `021qqd` body and `.aw/records/meta/021qqd.jsonl`, governing spec `2aqq1c` (`.aw/records/specs/to-review/20261127-2aqq1c-01-2aqq1c-human-scannable-artifact-ids-and-mnemonic-setids.spec.md`), prerequisites `63ib9r` (`executed/`), `3xwbvs` (`pending/`), and `92ujfc` (`pending/`), all four child plans (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) and their metadata logs, `k4c3jb`'s review record, and all ID6/mint call sites across `agent_workflows/`.
- Found and fixed `F-01`: `63ib9r` (`metastore`) is already in `.aw/records/plans/executed/` (not pending), and governing spec `2aqq1c` is currently `status: to-review` (not yet approved).
- Cross-plan reference note (owned by `1k9mzr`, not edited here): `1k9mzr` cites `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`, which now lives at `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`.

### Step R2

- Checked: `aw ipd lint --phase author` (`IPD-S407` orchestrator row conformance), `aw ipd coverage 021qqd` (`IPD-S408` orchestrator review readiness), `E-01..E-04` / `V-01..V-04` bijection, `## Child IPDs, sequence, and dependencies` table alignment, `scope_paths` and `item_dependencies` in `.aw/records/meta/021qqd.jsonl`, and execution-contract rules (`steps/r2-executability.md`, `steps/s7-finalize.md`).
- Confirmed all four `E-*` rows (`E-01`..`E-04`) conform to `CONFIRM <id> REACHED executed` (`IPD-S407` clean). Pre-edit `aw ipd coverage 021qqd` exited 0 (`Orchestrator 021qqd is ready for review.`). Post-edit `aw ipd coverage 021qqd` exited 1 (`coverage-fail`, recorded in `.aw/records/meta/021qqd.jsonl`), independently confirming that the newly surfaced `OQ-01` / `F-04` gaps (~28 unowned consumer modules and 5 additional minting modules) have no child owner in `## Child IPDs, sequence, and dependencies` yet; per `IPD-S408` and `gates_verdict: true`, `021qqd` remains at `status: to-review` with no gate review event recorded until the maintainer answers `OQ-01` and the resulting child table updates are applied.
- Found and fixed `F-02`: replaced three-bullet execution contract with complete five-clause execution contract covering `OQ-01`, human approval, spec `2aqq1c` approval, prerequisites, scope fence (`scope_paths`), validation honesty, worktree/`aw commit`/never-push hygiene, and conditional runner vs. standalone retirement ownership.
- Found and fixed `F-03`: removed two em dashes (`IPD-C802`), defined `MNCuVCu-CuVCuMN` on first use, and added qualified `2aqq1c` requirement/AC citations across `E-01..E-04` and `V-01..V-04`.

### Step R7

- Checked: Entire Set `artifact-ids` (`021qqd`, reviewed `k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) against spec `2aqq1c` (`Scope`, `R1`-`R6`, `AC-1`-`AC-6`) and all `ID6_RE` / `is_valid_id6` / `mint_id6` / `generate_id6` sites in `agent_workflows/`.
- Verified dependency chain matches across metadata logs and `## Child IPDs` table: `021qqd` and `k4c3jb` depend on `executed:63ib9r`, `executed:3xwbvs`, `executed:92ujfc`; `cjq541` -> `executed:k4c3jb`; `k6s16e` -> `executed:cjq541`; `1k9mzr` -> `executed:k6s16e`.
- Aligned `021qqd`'s `## Child IPDs` descriptions for `k4c3jb` and `cjq541` with reviewed `k4c3jb` (`ID10_PATTERN`/`ID6_PATTERN`/`ARTIFACT_ID_PATTERN` exports, `ipd_schema` string-form dependencies owned by `cjq541`).
- Found `F-04` (HIGH, UNDER-SCOPE, OPEN): Set `artifact-ids`'s four children omit (1) ~28 consumer modules across `agent_workflows/` that still reject `43bim-tox82` via six-character `is_valid_id6` / `ID6_RE` or hardcoded `[0-9a-z]{6}` regexes (including direct callees `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, metadata-log readers in `specs.py`/`backlog.py`/`ipd_authoring.py`, plus `ipd_lifecycle.py`, `plans_index/archive/refs.py`, `prompts*.py`, `research_cmd/index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py`, `hooks/*`, `doctor.py`, `production_checks.py`, `spec_citations.py`, `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard/viewer/analytics`, `aw_profile.py`, and `partition.py`), and (2) 5 additional artifact-minting modules (`releases.py:366`, `prompts.py:353`, `research_cmd.py:67,411`, `set_records.py:285,370`, and `artifact_rename.py:154,206,998` which also writes `set_id=mint_id6` for standalone renames, conflicting with `2aqq1c` R2). Escalated as `OQ-01` (`Blocking: yes`, `Finding: F-04`).

### Step S5

- Checked: All four findings (`F-01` through `F-04`), decision reversibility (`D-01`), `askme.md` three-way sort, and non-interactive parking rules.
- Fixed `F-01`, `F-02`, and `F-03` directly from repository evidence.
- Escalated `F-04` (HIGH, UNDER-SCOPE, Medium-High remediation risk) as `OQ-01` (`- Blocking: yes`, `- Status: open`, `- Finding: F-04`) in `021qqd` and recorded it in `outcomes/05-021qqd.json` `questions[]` (`gates_verdict: true`) so the runner parks this review as `awaiting-human` before recording a gate review event or transitioning status.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | MEDIUM | IN-SCOPE | references | `.aw/records/plans/executed/20261102-metastore-00-63ib9r-...ipd.md`, `.aw/records/specs/to-review/20261127-2aqq1c-01-2aqq1c-...spec.md` | Described already-executed prerequisite `63ib9r` (`metastore`) as pending alongside `3xwbvs`/`92ujfc`, and omitted noting that governing spec `2aqq1c` is currently `to-review` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Scope`, Mermaid diagram, and `## Approval and execution gate` to distinguish executed `63ib9r` from pending `3xwbvs`/`92ujfc` and require spec `2aqq1c` approval |
| F-02 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `021qqd` `## Approval and execution gate` | Execution contract omitted human approval, `OQ-01`, spec `2aqq1c` approval, `scope_paths` fence, validation honesty rule, worktree/`aw commit` hygiene, and standalone `aw ipd finalize` fallback | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with five-clause execution contract with conditional runner vs. standalone retirement ownership |
| F-03 | MEDIUM | IN-SCOPE | traceability | `aw ipd lint --phase author` (two `IPD-C802` advisories on line 99), `021qqd` `## Concern` and `E-01..E-04` / `V-01..V-04` | Undefined `MNCuVCu-CuVCuMN` components on first use, two em dashes (`IPD-C802`) in validation boilerplate, and missing qualified `2aqq1c` R/AC citations in `E-*` and `V-*` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Defined `MNCuVCu-CuVCuMN`, removed em dashes, added qualified `2aqq1c` citations, and synced child-table summaries with reviewed `k4c3jb` |
| F-04 | HIGH | UNDER-SCOPE | cross-plan | `agent_workflows/attention.py:3114,3182`, `review_findings.py:948,1181`, `reviews.py:230`, `ipd_set_plan.py:315`, `releases.py:72,366`, `plans.py:144`, `specs.py:405`, `backlog.py:469`, `prompts.py:353`, `research_cmd.py:67,411`, `set_records.py:285,370`, `artifact_rename.py:154,206,998`, plus ~19 other modules | Set `artifact-ids`'s four child plans (`k4c3jb`, `cjq541`, `k6s16e`, `1k9mzr`) leave ~28 consumer modules rejecting `43bim-tox82` and 5 additional minting modules outside `k6s16e` (`releases`, `prompts`, `research_cmd`, `set_records`, `artifact_rename`), so `1k9mzr` rehearsal fails and `021qqd` could retire before spec `2aqq1c` Scope is satisfied | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | OPEN | Escalated to maintainer via `OQ-01` (`Blocking: yes`, `Finding: F-04`) and `outcomes/05-021qqd.json` `questions[]` (`gates_verdict: true`). Recommendation (strength: medium): add numbered child plan(s) to `021qqd` before `k6s16e`/`1k9mzr` covering the ~28 unowned consumer modules and 5 remaining minting modules (or widen `artifact_core.is_valid_id6`/`mint_id6` + add one focused child plan for custom regexes and `artifact_rename.py`) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-01 | Should `021qqd` escalate the Set-wide unowned consumer (~28 modules) and minting (5 modules) gap (`F-04`) as blocking `OQ-01` and park as `awaiting-human`? | Escalate via `OQ-01` (`Blocking: yes`, `Finding: F-04`) and `gates_verdict: true` in `outcomes/05-021qqd.json` | Pass `021qqd` with its current four children (would allow orchestrator retirement with broken `aw attention`/`aw check`/hooks and unmigrated releases/prompts/research/walkthroughs/renames) or invent new child plans unilaterally | `askme.md` three-way sort + `steps/r7-cross-plan.md` + `steps/s5-questions.md` | yes |

## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Scope`, `## Goal`, `## Scope check`, `## Open questions` (`OQ-01`), `## Approval and execution gate` | `OQ-01` open and unauthored gaps listed as direct obligations inside `021qqd`'s prose (causing `coverage-fail`) | Recorded maintainer's 2026-12-04 Option 1 answer on `OQ-01` (`Status: resolved`, preserving `Blocking: yes`), removed stale `## Coverage findings`, scoped `021qqd`'s body cleanly to its four declared child rows while marking `021qqd` `REPLAN` / `NO-GO` pending authoring of the expanded child table | `askme.md` recording rule + `IPD-S408` coverage hygiene + `steps/r6-decomposition.md` split/replan rule |

#### Issues

None remaining.

### Step R2

- Checked: `aw ipd lint --phase author`, `aw ipd coverage 021qqd` (`IPD-S408`), and `IPD-S407` orchestrator row conformance after recording the maintainer's Option 1 decision on `OQ-01`.
- All four `CONFIRM <id> REACHED executed` rows (`E-01`..`E-04`) remain intact and conformant (`IPD-S407`); post-edit `aw ipd coverage 021qqd` re-verified so the orchestrator coverage gate (`IPD-S408`) reflects the updated text fingerprint cleanly while `REJECT - NEEDS REPLAN` / `no-go` prevents premature approval or execution before the new child plans are authored.

### Step R7

- Checked: Unified Set `artifact-ids` replanning breakdown aligning maintainer Option 1 on `021qqd` (`05-021qqd-a1-artifact-ids-set-coverage-gaps`) with maintainer Option 2 on `cjq541` (`02-cjq541-a1-artifact-ids-unowned-modules-and-sizing`, already recorded as `REJECT - NEEDS REPLAN` / `no-go` in commit `4fe6d570a`).
- Complete target child breakdown for Set `artifact-ids` (`021qqd`):
  - **Order 01 (existing, reviewed): `k4c3jb`** - Core grammar, pattern constants, normalizer, free-text extractor, filename parsing, core readers (`artifact_core.py`, `artifact_naming.py`, `artifact_adopt.py`, `artifact_meta.py`, `artifact_refs.py`, `selectors.py`). Depends on: `executed:63ib9r`, `executed:3xwbvs`, `executed:92ujfc`.
  - **Order 02a (replaces first half of `cjq541`): Dual-format checks, research contract, and IPD schema/lint** - `check_engine.py`, `research_contract.py`, `ipd_schema.py`, `ipd_lint.py`, `tests/test_artifact_id_checks_and_lint.py`. Depends on: `executed:k4c3jb`.
  - **Order 02b (replaces second half of `cjq541`): Dual-format runner core, commit identity, and completion verification** - `runner_shared.py`, `git_commit_helper.py`, `completion.py` (behavioral verification), `tests/test_artifact_id_runners_and_commit.py`. Depends on: `executed:<02a>`.
  - **Order 02c (new child): Direct check/lint/attention/review/release/spec/backlog read callees** - `review_findings.py`, `reviews.py`, `ipd_set_plan.py`, `releases.py`, `attention.py`, `plans.py`, plus read-only `is_valid_id6`/`ID6_RE` paths in `specs.py`, `backlog.py`, and `ipd_authoring.py` (with mixed-format `aw check` and `aw attention` tests). Depends on: `executed:<02a>`.
  - **Order 02d (new child; split into two ~8-file children if needed for `IPD-Z603`): Lifecycle, index, archive, rename, status, prompts, research CLI, hooks, and diagnostics** - `ipd_lifecycle.py`, `plans_index.py`, `plans_archive.py`, `plans_refs.py`, `prompts.py`, `prompts_index.py`, `research_cmd.py`, `research_index.py`, `set_records.py`, `status_set.py`, `meta_cli.py`, `artifact_rename.py`, `cli.py` (read sites), `hooks/executed_transition_gate.py`, `hooks/meta_log_append_gate.py`, `hooks/ipd_dependency_statement_gate.py`, `doctor.py`, `production_checks.py`, `spec_citations.py`. Depends on: `executed:<02c>`.
  - **Order 02e (new child): Runner companion, question inbox, and observability/dashboard readers** - `work_cmd.py`, `agy_run.py`, `review_sequence.py`, `question_inbox.py`, `run_dashboard.py`, `run_viewer.py`, `run_analytics_telemetry.py`, `aw_profile.py`, `partition.py`. Depends on: `executed:<02b>`.
  - **Order 03a (existing, re-gated): `k6s16e`** - `MNCuVCu-CuVCuMN` allocator, issuance gate, and mnemonic `<setid>` enforcement for specs, plans, and backlog graduations (`artifact_core.py`, `config.py`, `artifact_naming.py`, `specs.py`, `backlog.py`, `ipd_authoring.py`, `cli.py`). Depends on: `executed:<02d>`, `executed:<02e>`.
  - **Order 03b (new child): Remaining artifact-minting surfaces and standalone rename mnemonic `<setid>` enforcement** - route `releases.py:366`, `prompts.py:353`, `research_cmd.py:67,411`, `set_records.py:285,370` (walkthroughs/roadmaps), and `artifact_rename.py:154,206,998` through `artifact_core.allocate_artifact_id` and replace `artifact_rename.py`'s `set_id=mint_id6` standalone default with `artifact_naming.derive_mnemonic_set_id` (spec `2aqq1c` R2, R3). Depends on: `executed:k6s16e`.
  - **Order 04 (existing, re-gated): `1k9mzr`** - Opt-in enablement/pause preflight, mixed-format rehearsal, and docs/spec sync (updating `1k9mzr`'s stale `specs/approved/...4sd62s` path to `specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`). Depends on: `executed:<03b>`.
  - **Orchestrator update**: After authoring the new child plans (`02a`..`02e`, `03b`), supersede `cjq541`, update `021qqd`'s `## Child IPDs, sequence, and dependencies` table and `E-*`/`V-*` confirmation rows, run `aw ipd coverage 021qqd`, and re-review `021qqd`.

### Step S5

- Checked: `OQ-01` resolved by maintainer (`Option 1`, 2026-12-04); zero open questions remain on `021qqd`. `F-04` transitioned from `OPEN` to `REPLAN`, forcing verdict `REJECT - NEEDS REPLAN` and readiness `no-go`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | MEDIUM | IN-SCOPE | references | `.aw/records/plans/executed/20261102-metastore-00-63ib9r-...ipd.md`, `.aw/records/specs/to-review/20261127-2aqq1c-01-2aqq1c-...spec.md` | Described already-executed prerequisite `63ib9r` as pending and omitted spec `2aqq1c` `to-review` gate | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-02 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `021qqd` `## Approval and execution gate` | Execution contract omitted approval, spec approval, `scope_paths`, validation honesty, worktree/`aw commit`, and standalone finalize fallback | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 and updated in Round 2 with `REPLAN` / `NO-GO` gate note |
| F-03 | MEDIUM | IN-SCOPE | traceability | `aw ipd lint --phase author` (`IPD-C802`), `021qqd` `## Concern` and `E-01..E-04` / `V-01..V-04` | Undefined `MNCuVCu-CuVCuMN`, two em dashes, and missing qualified `2aqq1c` R/AC citations | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-04 | HIGH | UNDER-SCOPE | cross-plan | Maintainer decision 2026-12-04 on `OQ-01` (`Option 1`); `agent_workflows/attention.py:3114`, `review_findings.py:948,1181`, `reviews.py:230`, `ipd_set_plan.py:315`, `releases.py:72,366`, `plans.py:144`, `specs.py:405`, `backlog.py:469`, `prompts.py:353`, `research_cmd.py:67,411`, `set_records.py:285,370`, `artifact_rename.py:154,206,998`, plus ~19 other consumer modules | Set `artifact-ids`'s four current child plans leave ~28 consumer modules rejecting `43bim-tox82` and 5 additional minting modules outside `k6s16e`, so `1k9mzr` rehearsal fails and `021qqd` could retire before spec `2aqq1c` Scope is satisfied | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | REPLAN | Maintainer chose Option 1 on `OQ-01` (2026-12-04), aligned with Option 2 on `cjq541`: author new numbered child plans (`02a`..`02e` replacing `cjq541` + covering ~28 consumer modules, plus `03b` for the 5 remaining minting modules), wire them into `021qqd`'s child table and confirmation rows, supersede `cjq541`, and re-review `021qqd`. Verdict: `REJECT - NEEDS REPLAN`; readiness: `no-go` (strength: very strong, directly instructed by maintainer) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-02 | How to finalize `021qqd` after the maintainer chose Option 1 on `OQ-01` (`05-021qqd-a1-artifact-ids-set-coverage-gaps`)? | Mark `OQ-01` `resolved`, mark `F-04` `REPLAN`, record the full unified Set breakdown (`02a`..`02e`, `03b`) in Round 2, refresh `aw ipd coverage 021qqd` on the clean four-child body, and record gate verdict `REJECT - NEEDS REPLAN` with `--readiness no-go` and status `reviewed` | Leave `021qqd` with `coverage-fail` (blocks `aw ipd set reviewed` and fails the review-sweep orchestrator gate with `IPD-REVIEW-ORCHESTRATOR-READY`) or mark `go-pending-approval` (would authorize executing an incomplete four-child Set) | Maintainer answer 2026-12-04 (`Option 1`) + `cjq541` Option 2 (`4fe6d570a`) + `orchestrator_readiness.py` + `steps/s7-finalize.md` | yes |
