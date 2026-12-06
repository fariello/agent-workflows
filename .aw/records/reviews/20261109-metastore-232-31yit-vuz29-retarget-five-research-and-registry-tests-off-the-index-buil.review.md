---
subject: 31yit-vuz29
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/31yit-vuz29.jsonl; use aw show 31yit-vuz29; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 31yit-vuz29

## Round 1

This review ran at HEAD `3599a2219` in an isolated non-interactive runner review-sweep lane worktree. The tracked plan `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md` was committed and unmodified, so no pre-review snapshot was needed. Before edits, `aw ipd lint --phase author --agent` returned clean (0 findings). Baseline gate tests passed on unmodified code: `python3 -m pytest tests/test_model_vocab.py tests/test_research_priority.py tests/test_research_unsafe_field.py tests/test_research_set_assign_date_containment.py tests/test_drift_rule_registration.py` printed `59 passed in 4.44s`. After revisions and status progression, `aw ipd lint --phase review-finalize --agent` returned clean with 0 findings.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Front matter | `- Status: to-review`, lacked `- Readiness:` and `- Review-Depth:` | Updated `- Status: reviewed`, added `- Readiness: go-pending-approval` and `- Review-Depth: standard` | MD-15, Section 7.2 |
| Blockquote line 20 | Authoring template prompt blockquote | Replaced with standard technical writing compliance blockquote | Requirement 12, standard compliance |
| `## Workflow history` | Bullets from split and draft creation | Added newest-first review history entry with verdict and findings PR-001..PR-004 | MD-15, Section 7.2 |
| PIN RULE and `E-01` | Assumed `.aw/state/31yit-vuz29/` directory exists before saving outcome list | Added explicit `mkdir -p .aw/state/31yit-vuz29 && ` to PIN RULE and E-01 baseline capture instruction | PR-002 |
| `## Proposed changes` | Ordered list of 1 step, no diagram | Ordered list plus Mermaid `flowchart TD` diagram | PR-001 (Requirement 12b) |
| `## Open questions` | OQ-01 had `- Owner: none` | Updated `- Owner: plan author (carried from 19bip-xat53)` | PR-003 |
| `## Approval and execution gate` | Lacked explicit hand-mv prohibition, conditional finalize ownership, scope-ack clause, and prerequisite safety stop | Added narrow safety stop if prerequisite metastore symbols from `90pak-fox29`, `95man-vuv22`, `36koq-piq50`, `71xug-hej68`, `33reh-nuq85`, `80xut-tec30`, `64bot-hey12`, or `30foh-yen29` are absent, hand-mv prohibition ("never a hand `git mv`"), scope fence `--scope-ack` clarification, and conditional runner/executor finalize clause | PR-004 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. No. Modifies test suites only, retargeting five modules off deprecated index builders onto surviving check_drift and find surfaces.
2. No. Modifies tests under `tests/`, touching no isolation, security, commit hook, or sandboxing code.
3. No. Compact plan with 5 execution items across 1 task group and 5 test Scope-Paths.
4. Yes. `- Scope-Paths:` explicitly declares all files to modify.
5. Yes. Flawed test retargeting could mask regressions in research indexing or registry drift detection.

AW-TIER: standard

### Step R1

- Checked: `tests/test_model_vocab.py`, `tests/test_research_priority.py`, `tests/test_research_unsafe_field.py`, `tests/test_research_set_assign_date_containment.py`, `tests/test_drift_rule_registration.py`; spec `45xew-rij49` (Section 4.5, C10a); prerequisite plans `90pak-fox29`, `95man-vuv22`, `36koq-piq50`, `71xug-hej68`, `33reh-nuq85`, `80xut-tec30`, `64bot-hey12`, `30foh-yen29`; origin plan `19bip-xat53`.
- Verified that all prerequisite references, symbol citations, and split heritage resolve correctly.

### Step R2

- Checked: 1:1 bijection between E-01..E-05 and V-01..V-05; `- Scope-Paths:` completeness; `- Item-Dependencies: executed:90pak-fox29, executed:95man-vuv22, executed:36koq-piq50, executed:71xug-hej68, executed:33reh-nuq85, executed:80xut-tec30, executed:64bot-hey12, executed:30foh-yen29`; and verification reachability.
- Verified that V-01..V-05 demand concrete verifiable evidence (per-test line count and outcome diffs, grep confirmation of index builder removal, pytest runs per module, and git show --stat).

### Step R3

- Checked: Security and privacy. Retargeting test fixtures and verification surfaces touches no private data, secret management, or authorization gates.

### Step R4

- Checked: Engineering rubric, right-sizing, anti-regression, and conceptual density.
- Sized cleanly (5 items, 1 task group, 5 work paths). Retargeting tests ahead of builder deletion prevents gate breakage during downstream 19bip-xat53 deletions.

### Step S5

- Checked: Open questions. OQ-01 resolved and attributed. Review decisions (D-1..D-4) recorded and verified (`Reversible: yes`). No blocking questions remain.

### Pass 2

- Re-read all revised sections of `31yit-vuz29`. Confirmed exact 1:1 E/V mapping, valid Mermaid diagram, zero em or en dashes, and verified `aw ipd lint --phase review-finalize --agent` returned clean (0 findings).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Proofreading / Technical Writing | `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md:20` | Authoring template prompt blockquote present; missing front-matter metadata (`- Review-Depth: standard`, `- Readiness: go-pending-approval`); `Proposed changes` lacked a Requirement 12 Mermaid diagram. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced template prompt blockquote with standard compliance blockquote, added `- Review-Depth: standard` and `- Readiness: go-pending-approval` to front matter, and added `flowchart TD` Mermaid diagram to `Proposed changes`. |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / Environment | `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md:36` | PIN RULE and E-01 baseline command save outcome list to `.aw/state/31yit-vuz29/<E>-before.txt` without ensuring directory exists, which fails with `No such file or directory` in fresh isolated worktrees. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `mkdir -p .aw/state/31yit-vuz29 && ` to PIN RULE and E-01 baseline capture instruction. |
| PR-003 | LOW | IN-SCOPE | S5 Questions & Governance | `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md:111` | Resolved open question OQ-01 carried `- Owner: none`, leaving ownership unattributed despite being marked resolved, violating Check S5 guidance. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `- Owner:` on OQ-01 to `plan author (carried from 19bip-xat53)`. |
| PR-004 | MEDIUM | IN-SCOPE | R2 / S7 / Approval and execution gate | `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md:147` | Approval and execution gate omitted explicit hand-mv prohibition ("never a hand `git mv`"), lacked conditional runner/executor finalize ownership clause, lacked `--scope-ack` clause, and lacked a narrow safety stop if prerequisite metastore symbols from dependencies are absent. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added narrow safety stop for prerequisite metastore symbols, hand-mv prohibition, scope fence `--scope-ack` clarification, and conditional runner/executor finalize clause to execution gate. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should the plan satisfy Technical Writing Standard Requirement 12 (Diagrams)? | Add a Mermaid `flowchart TD` in `Proposed changes` illustrating the five module retargeting steps and validation | Omit diagram (violates Requirement 12b) | `.aw/system/workflows/technical-writing/technical-writing.md:40-46` Requirement 12 | yes |
| D-2 | How should directory creation for `.aw/state/31yit-vuz29/` be handled in fresh isolated worktrees? | Prepend `mkdir -p .aw/state/31yit-vuz29 && ` to the baseline capture instruction in PIN RULE and E-01 | Assume `.aw/state/31yit-vuz29/` exists from earlier tasks | `.aw/records/plans/pending/20261109-metastore-232-31yit-vuz29-retarget-five-research-and-registry-tests-off-the-index-buil.ipd.md:36` | yes |
| D-3 | How should OQ-01's owner field be attributed? | Update `- Owner: plan author (carried from 19bip-xat53)` | Leave `- Owner: none` (violates Check S5 attribution guidance) | `.aw/system/workflows/plan-review/steps/s5-questions.md:20-22` | yes |
| D-4 | How should lifecycle transition ownership and prerequisite safety stops be specified in the execution gate? | Add conditional runner/executor finalize ownership ("never a hand `git mv`", "When `aw oc run` or `aw agy run` executes the plan, the runner performs the finalize; a hand executor runs `aw ipd finalize 31yit-vuz29` itself"), clarify scope fence declaration with `--scope-ack`, and add a narrow safety stop if prerequisite metastore symbols are absent | Leave unconditional finalize instruction and omit prerequisite safety stop | `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46` | yes |
