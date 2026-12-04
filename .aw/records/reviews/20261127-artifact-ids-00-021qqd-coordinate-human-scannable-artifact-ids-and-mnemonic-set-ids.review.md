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
