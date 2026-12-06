---
subject: 12fed-fuf45
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/12fed-fuf45.jsonl; use aw show 12fed-fuf45; agents read .aw/AGENT_QUICKSTART.md -->
# Review: Coordinate companion repo and AW_HOME bug fixes

## Subject-Path

.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md

## Round 1

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements):

### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Findings` | Informal short module names (e.g. `engine`, `install_wizard`, `cli`) omitting `project_context.py`, `project_schema.py`, `placement_switch.py` (`79yok-goh99`), `ipd_authoring.py` (`80cix-juv94`), and `attention.py` (`16kuf-fet40`) | Canonical `agent_workflows/<mod>.py` citations matching all six reviewed child `Scope-Paths` | Technical Writing Reqs 1, 2, 7 and cross-plan consistency |
| `## Deferred / out of scope (with reason)` | Pointed `artifact_meta.check_freshness` `ReleaseResolution` mismatch to `- Carrier: 88tus-jaw51` despite `88tus-jaw51` declining it | Filed open backlog item `31bed-fub55` and updated `- Carrier: 31bed-fub55` with canonical `agent_workflows/artifact_meta.py::check_freshness` and `agent_workflows/releases.py::ReleaseResolution` citations | `steps/s5-questions.md` carrier integrity and Technical Writing Req 7 |
| `E-06`, `## Child IPDs`, `## Project conventions`, `## Spec / documentation sync`, `## Approval and execution gate` | `E-06` omitted `E-01`; `IPD-Z603` note claimed no size exceptions; `Spec / documentation sync` gave tentative `79yok-goh99` note; abbreviated gate line | Aligned `E-06` (`E-01, E-03, E-05`), updated child table/size/doc-sync facts to match all six reviewed children, and added the complete execution contract | `steps/r7-cross-plan.md` and `steps/s7-finalize.md` |

### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step T

- Checked: skipped per spec `34var-nim29` Section 5.1 (Order-00 orchestrator; `- Kind: orchestrator`, `- Review-Depth: orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md`, all six Set `comphome` child IPDs (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`), existing carrier plan `28reh-guc14` (`.aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md`), `agent_workflows/artifact_meta.py::check_freshness:4974-4995`, and `agent_workflows/releases.py::ReleaseResolution` / `resolve_release_outcome`.
- Confirmed the `ReleaseResolution` attribute mismatch (`rel_outcome.status`/`rel_outcome.candidates` vs `outcome`/`paths`) is real and uncarried after `88tus-jaw51:179-180` explicitly declined carrying it -> `PR-001`.

### Step R2

- Checked: `IPD-S407` (`E-01..E-06` `CONFIRM <id6> REACHED executed` rows match all six children 1:1), `IPD-S408` (`aw ipd coverage 12fed-fuf45 --no-commit` verified semantic coverage pass with refreshed fingerprint), `E-01..E-06` <-> `V-01..V-06` bijection, `- Item-Dependencies:` (all six children listed), `- Scope-Paths:` (orchestrator plan file only), carrier integrity, and execution-contract completeness.
- Fixed missing execution-contract clauses in `## Approval and execution gate` -> `PR-003`.

### Step R7

- Checked: cross-plan consistency between `12fed-fuf45` and all six reviewed children (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`: all `Status: reviewed`, `Readiness: go-pending-approval`, `Review-Depth: complex`), dependency DAG acyclicity (`88tus-jaw51` -> `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`; `{88tus-jaw51, 15nar-jad44, 16kuf-fet40}` -> `75yov-gej68`), and carrier ownership for deferred items (`28reh-guc14` and newly filed `31bed-fub55`).
- Reconciled `E-06` `Depends on: E-01, E-03, E-05`, child module lists (`79yok-goh99`, `80cix-juv94`, `16kuf-fet40`), `IPD-Z603` size-exception accounting, and `## Spec / documentation sync` against the six reviewed children -> `PR-002`.

### Step S5

- Checked: both `OQ-01` and `OQ-02` are already `Status: resolved` by the maintainer (`2026-11-24`). All three findings (`PR-001..PR-003`) have Low Remediation Risk and were resolved directly from repository evidence and reviewed child plans. Zero open questions or unfixed `HIGH`/`BLOCKER` findings remain; both recorded decisions (`D-1..D-2`) are `Reversible: yes`.

### Pass 2

- Checked: re-read the entire revised `12fed-fuf45` end-to-end (`Concern`, `Scope`, `E-01..E-06`, `## Child IPDs` table + Mermaid flowchart, `## Completion criteria`, `## Cross-IPD validation`, `## Project conventions`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-06`, and `## Approval and execution gate`). Verified `IPD-S407` rows preserved verbatim, `aw ipd coverage 12fed-fuf45 --no-commit` passing with current fingerprint, `aw ipd lint --phase review-finalize` clean, zero em/en dashes, and valid `- Readiness: go-pending-approval` and `- Review-Depth: orchestrator`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | High | in-scope | Cross-Plan Carrier Integrity | `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:138-139`; `.aw/records/plans/pending/20261124-comphome-01-88tus-jaw51-fix-companion-and-aw-home-core-storage-context-placement-swi.ipd.md:179-180`; `agent_workflows/artifact_meta.py:4976-4984`; `agent_workflows/releases.py` (`ReleaseResolution`) | `12fed-fuf45` pointed the verified backend-agnostic `artifact_meta.py::check_freshness` `ReleaseResolution` attribute mismatch (`status`/`candidates` vs `outcome`/`paths`) to `- Carrier: 88tus-jaw51`, but `88tus-jaw51` explicitly declined carrying it and does not touch `agent_workflows/artifact_meta.py`, leaving the bug with a broken carrier pointer. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | Filed open backlog item `31bed-fub55` via `aw backlog new --apply` and updated `12fed-fuf45` to `- Carrier: 31bed-fub55` (recommendation strength: very strong). |
| PR-002 | Medium | in-scope | Cross-Plan Consistency | `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:65,74-78,112,118-123,152`; all six reviewed Set `comphome` child IPDs | After the six child reviews completed, `12fed-fuf45` drifted slightly from its children: `E-06` listed `Depends on: E-03, E-05` (omitting `E-01`, which appears in the child table, diagram, and `75yov-gej68`), `Step 0` implied no child carried an `IPD-Z603` exception (5 of 6 carry `exception`), `## Findings` and the child table omitted added scope modules (`project_context.py`/`project_schema.py`/`placement_switch.py` in `79yok-goh99`, `ipd_authoring.py` in `80cix-juv94`, `attention.py` in `16kuf-fet40`), and `## Spec / documentation sync` gave a tentative `79yok-goh99` doc note that `79yok-goh99` had already verified unnecessary. | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | Reconciled `E-06`, child table summaries, `Step 0`, `## Findings` canonical module paths, and `## Spec / documentation sync` to match all six reviewed children exactly (recommendation strength: strong). |
| PR-003 | Medium | in-scope | Execution Contract & Prose | `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:204-209` | `## Approval and execution gate` contained only a one-line retirement sentence and omitted the required execution-contract clauses (scope fence, hard-MUST paste-actual-output validation honesty rule, path-scoped commit and never-push rule, and conditional runner automatic retirement vs standalone `aw ipd finalize 12fed-fuf45` with no hand-rolled `git mv`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | fixed | Added the complete five-point execution contract in `## Approval and execution gate` and standardized code citations to canonical `agent_workflows/<mod>.py` form (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `12fed-fuf45` re-home the deferred `agent_workflows/artifact_meta.py::check_freshness` `ReleaseResolution` attribute mismatch after `88tus-jaw51` declined carrying it? | File a dedicated open backlog item (`31bed-fub55`) via `aw backlog new --apply` and cite `- Carrier: 31bed-fub55` in `12fed-fuf45`. | Use `- Carrier-Declined:` (rejected: `artifact_meta.py:4976-4984` vs `releases.py::ReleaseResolution` is a confirmed live bug silently swallowing `AttributeError`, so dropping it loses a real defect) or assign to `15nar-jad44` (rejected: out of companion/`~/.aw/` scope and would rewrite an already-reviewed sibling). | `agent_workflows/artifact_meta.py:4976-4994`; `agent_workflows/releases.py::ReleaseResolution`; `.aw/system/workflows/plan-review/steps/s5-questions.md:84-85` | yes |
| D-2 | Should `12fed-fuf45` keep its existing six-child Set `comphome` layout and Mermaid diagram after reconciling child scope updates? | Keep the six-child layout (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) and existing Mermaid DAG unchanged while updating `E-06` `Depends on:` and module summaries to match the reviewed children. | Re-partition children into smaller plans (rejected: all six children already passed `complex`-tier `/plan-review` with justified `IPD-Z603` assessments and clean dependency ordering). | All six reviewed Set `comphome` child IPDs (`Status: reviewed`, `Readiness: go-pending-approval`) | yes |

## Round 2

### Proofreading

Checked against `.aw/system/workflows/technical-writing/technical-writing.md` (all 12 requirements) on HEAD after `m0001` (`metadata_schema: 2`, commit `5079765c0`) and Round-2 reviews of all six Set `comphome` child IPDs (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`):

### Changes
| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Spec / documentation sync`, `## Deferred / out of scope` | Bare line-number citations `ARCHITECTURE.md:91`, `README.md:138`, and `at lines 4976-4984` (drifted to lines 86, 131, and 4982-4990 on HEAD) | Durable anchors `ARCHITECTURE.md#Storage Policies and Presets`, `README.md#Placement Presets and Storage Backends` (matching Round-2 `79yok-goh99`), and `agent_workflows/artifact_meta.py::check_freshness` | `PR-201`, clears both `IPD-C801` advisories, Spec Section 11.1 |
| `## Child IPDs`, `## Completion criteria`, `## Findings`, `## Required tests / validation` | Omitted `m0001` (`5079765c0`) retirement of `artifact_meta.py::write_legacy`/`load_legacy_artifact` in `15nar-jad44`, omitted `-m ""` slow suites (`88tus-jaw51`/`79yok-goh99`) and bare core-tier `python3 -m pytest`, and used bare `aw sanitize` | Noted `m0001` retirement in `15nar-jad44` bug 9 (`_git_target_root` live), aligned validation criteria with all six Round-2 children (`-m ""` slow suites where marked, bare core-tier `python3 -m pytest`, `mypy`, `aw sanitize --agent`) | `PR-202`, cross-plan consistency |
| `## Completion criteria`, `## Approval and execution gate` | Legacy pre-`m0001` `Status: approved`, `Status: executed`, and `- Scope-Paths:` wording | Post-`m0001` metadata-v2 `status: approved` (`aw ipd set approved 12fed-fuf45 --by-human`), `status: executed`, and `scope_paths` (recorded in `.aw/records/meta/12fed-fuf45.jsonl`, inspected with `aw show 12fed-fuf45`) | `PR-203`, metadata-v2 consistency |

### Issues
| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step T

- Checked: skipped per spec `34var-nim29` Section 5.1 (Order-00 orchestrator; `plan_role: orchestrator`, `--review-depth orchestrator`).

### Step R1

- Checked: `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md`, `.aw/records/meta/12fed-fuf45.jsonl`, all six Round-2 Set `comphome` child IPDs and their metadata logs (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`: all `status: reviewed`, `readiness: go-pending-approval`), deferred carriers `28reh-guc14` (`status: to-review`) / `76wuk-xij49` (`status: graduated`) and `31bed-fub55` (`status: open`), `ARCHITECTURE.md#Storage Policies and Presets` (line 86), `README.md#Placement Presets and Storage Backends` (line 131), and `agent_workflows/artifact_meta.py::check_freshness:4982-4990` (confirming `rel_outcome.status`/`rel_outcome.candidates` mismatch remains live).
- Found: two drifted bare line-number citations triggering `IPD-C801` (`ARCHITECTURE.md:91`, `README.md:138`) plus drifted `4976-4984` on `artifact_meta.py::check_freshness` -> `PR-201`.

### Step R2

- Checked: `IPD-S407` (`E-01..E-06` `CONFIRM <id6> REACHED executed` rows preserved verbatim matching all six children 1:1), `IPD-S408` (`aw ipd coverage 12fed-fuf45` passed before and after edits, refreshing the coverage attestation in `.aw/records/meta/12fed-fuf45.jsonl`), `6/6` E/V bijection, `item_dependencies` (all six children listed), `scope_paths` (orchestrator plan file only), carrier integrity (`28reh-guc14` and `31bed-fub55` live and non-terminal), and metadata-v2 execution contract -> `PR-203`.

### Step R7

- Checked: cross-plan consistency across the entire Set `comphome` (`12fed-fuf45` and all six Round-2 `reviewed` children `88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`), verifying acyclic dependency DAG (`88tus-jaw51` -> `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`; `{88tus-jaw51, 15nar-jad44, 16kuf-fet40}` -> `75yov-gej68`; all six -> `12fed-fuf45`), child `- Size assessment:` alignment (`standard` for `15nar-jad44`, `exception` for the other five), `m0001` retirement of `write_legacy`/`load_legacy_artifact` in `15nar-jad44`, and uniform Round-2 validation bars (`-m ""` slow suites where marked, bare core-tier `python3 -m pytest`, `mypy`, `aw sanitize --agent`) -> `PR-202`.

### Step S5

- Checked: both `OQ-01` and `OQ-02` remain resolved by the maintainer (`2026-11-24`). All three Round-2 findings (`PR-201..PR-203`) have `Overall:Low` remediation risk and were fixed directly from verified repository evidence and Round-2 child plans. One reversible decision is recorded (`D-1`). Zero human questions remain; lane outcome JSON records `{"questions": []}`.

### Pass 2

- Checked: re-read the complete revised `12fed-fuf45` end to end. Verified `IPD-S407` rows preserved verbatim, `6/6` E/V bijection, zero em/en dashes, refreshed `aw ipd coverage 12fed-fuf45` passing (`Orchestrator 12fed-fuf45 is ready for review.`), and clean `aw ipd lint --phase review-finalize --agent` (exit 0, 0 findings; both `IPD-C801` advisories cleared).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | MEDIUM | IN-SCOPE | R1 / IPD-C801 Stale bare line-number citations | .aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:127,141; ARCHITECTURE.md:86; README.md:131; agent_workflows/artifact_meta.py:4982-4990 (`check_freshness`) | `## Spec / documentation sync` cited bare line numbers `ARCHITECTURE.md:91` and `README.md:138`, triggering two `IPD-C801` advisories (and both had already drifted to lines 86 and 131 on HEAD), and `## Deferred / out of scope` cited drifted lines `4976-4984` for `artifact_meta.py::check_freshness` (now lines 4982-4990). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced bare line-number citations with durable heading/symbol anchors (`ARCHITECTURE.md#Storage Policies and Presets`, `README.md#Placement Presets and Storage Backends` matching Round-2 `79yok-goh99`, and `agent_workflows/artifact_meta.py::check_freshness`). Recommendation strength: very strong. |
| PR-202 | MEDIUM | IN-SCOPE | R7 / Cross-plan alignment with post-m0001 Round-2 children | .aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:64,89,109,137; Round-2 child plans `88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68` | After `m0001` (`5079765c0`) and Round-2 child reviews, `12fed-fuf45` did not note `m0001`'s retirement of `artifact_meta.py::write_legacy`/`load_legacy_artifact` in `15nar-jad44` (bug 9) or the Round-2 validation bar (bare core-tier `python3 -m pytest`, `-m ""` for `slow`-marked suites in `88tus-jaw51`/`79yok-goh99`, and `aw sanitize --agent`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Child IPDs`, `## Completion criteria`, `## Findings`, and `## Required tests / validation` to match all six Round-2 children (`D-1`). Recommendation strength: strong. |
| PR-203 | LOW | IN-SCOPE | R2 / Legacy pre-m0001 metadata syntax | .aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md:88,199-200 | `## Completion criteria` and `## Approval and execution gate` retained pre-`m0001` `Status: approved`, `Status: executed`, and `- Scope-Paths:` wording instead of metadata-v2 (`status: approved`, `status: executed`, `scope_paths` in `.aw/records/meta/12fed-fuf45.jsonl`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Completion criteria` and `## Approval and execution gate` to post-`m0001` metadata-v2 terminology matching all six Round-2 children. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `12fed-fuf45` reconcile its Round-1 summaries against the six Round-2 `reviewed` children after `m0001` (`5079765c0`)? | Keep the six-child DAG and `IPD-S407` rows intact, note the `m0001` retirement of `write_legacy`/`load_legacy_artifact` in `15nar-jad44`, align validation criteria to include the bare core-tier `python3 -m pytest` merge gate, `-m ""` slow suites, and `aw sanitize --agent`, replace bare line-number citations with durable heading/symbol anchors, and refresh `aw ipd coverage 12fed-fuf45`. | Leave Round-1 text unchanged (rejected: leaves two `IPD-C801` advisories with already-drifted line numbers and omits post-`m0001` child validation and retirement facts). | All six Round-2 `reviewed` Set `comphome` child IPDs (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`); `aw ipd lint --phase author`. | yes |
