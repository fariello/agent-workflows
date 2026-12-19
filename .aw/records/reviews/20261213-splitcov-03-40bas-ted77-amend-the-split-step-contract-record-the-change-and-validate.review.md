---
subject: 40bas-ted77
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40bas-ted77.jsonl; use `aw show 40bas-ted77`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 40bas-ted77

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `E-01.1`, `E-01.3`, `E-01.4`, `E-02.1` AC-18/AC-19, `V-01`, `V-02` | Allowed `deferred` "only to the carrier it already had"; checked only the original plan file (omitting metadata log); omitted `format: v2` questions, UTF-8 byte bound, `original_part` quote grounding, and `original_id6` check in Coverage and AC-19; omitted explicit step 5/7 text preservation | Matches reviewed siblings `60tay-niz17` (`PR-002`, `PR-005`), `80wip-kot49` (`PR-001`, `PR-002`, `PR-006`), and orchestrator `37juk-joh93` (`PR-004`): own-disposition deferral rule (including Carrier `-` for declined-only or evidence-only rows), original plan and metadata-log unchanged check, 100,000-char/UTF-8-byte excerpt with `format: v2` questions, `original_part` quote grounding, `original_id6` + SHA-256 digest binding, explicit statement that Coverage runs before graph mutation/retirement while preserving step 3 for Section 12 (`D-1`) | Cross-plan contract alignment and spec accuracy (`PR-001`, `PR-005`) |
| `E-01.5`, `V-01` | Stated `review-split-coverage-judged` and `review-split-completed` each carry `coverage_mapping`, omitting `review-split-failed` and `attempt["review_split_coverage_mapping"]` | Names exact shipped event and state keys: `review-split-coverage-judged` carrying `SplitCoverageEvidence` fields (`answer`, `original_id6`, `original_digest`, `host`, `detail`, `quotes`, `mapping`), `review-split-completed` and `review-split-failed` carrying `coverage_mapping`, and both `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]` | Prevents false event-schema text in spec `34var-nim29` Section 10 (`PR-002`) |
| `E-04.3`, `E-04.4`, `V-04` | Omitted declined-only deferral, metadata-log tamper, `format: v2` question in excerpt, and mismatched-`original_id6` cases from the Acceptance map; omitted `git show --stat HEAD` and `--phase pre-transition` lint; assumed whole-repo `aw check meta` has zero unrelated drift | Adds all four cross-plan cases to `E-04.3` and `V-04`, uses `aw check meta --agent` scoped to zero findings on Set `splitcov` and `34var-nim29` (reporting unrelated drift honestly), adds `aw ipd lint --phase pre-transition --agent` and post-commit `git show --stat HEAD` | Satisfies `37juk-joh93` `## Cross-IPD validation` and `V-03` (`PR-003`) |
| `## Approval and execution gate` | Unconditional `aw ipd finalize` instruction; lacked resolved-OQ note, unattended `--ack-spec-edits` note, hard-MUST honesty rule, `--scope-ack`, path-scoped commit, never-push rule, and modern `status: approved` / `item_dependencies` wording | Full execution contract with conditional isolated-worker versus standalone `aw ipd finalize` ownership forbidding raw `git mv`, `--ack-spec-edits` note, implicit `.aw/records/meta/40bas-ted77.jsonl`, and modern metadata terminology | S7 execution contract (`PR-004`) |
| `E-01`, `E-02`, `E-03`, `## Project conventions`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Spec / documentation sync`, `OQ-01` | Bare heading prose and legacy `- Scope-Paths:` / `- Item-Dependencies:` wording | Exact Section 11.1 Markdown heading anchors (`#10. Split step`, `#14. Acceptance criteria`, `CHANGELOG.md#2.0.0 (pending) ...`), modern `scope_paths` / `item_dependencies` wording, and updated diagram | Proofreading and citation consistency (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. The two `IPD-C802` advisories are in the scaffold's standard validation-rule paragraph, which was left unchanged (matching siblings `37juk-joh93`, `60tay-niz17`, and `80wip-kot49`). | None | None | strong |

### Step T

1. Yes. The plan amends `## 10. Split step` and `## 14. Acceptance criteria` of specification `34var-nim29` (the normative contract every future plan touching automatic splitting is reviewed against) and adds a user-facing `CHANGELOG.md` entry.
2. No. It edits no guarded security, commit, worktree-isolation, merge-to-main, or sandbox code; it edits only spec `34var-nim29`, its metadata log via `aw specs note`, and `CHANGELOG.md`.
3. No. Four execution items across two task groups touching three `scope_paths`.
4. Yes. `scope_paths` in `.aw/records/meta/40bas-ted77.jsonl` lists `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, `CHANGELOG.md`, and `.aw/records/meta/34var-nim29.jsonl`.
5. Yes (moderate). Writing inaccurate event keys, deferral rules, or step-number references into spec `34var-nim29` Section 10 would mislead future plans and reviewers auditing automatic splits.
- Selected tier: `complex` (amends an active specification contract inside Set `splitcov` with explicit cross-plan duties from orchestrator `37juk-joh93` and reviewed siblings `60tay-niz17` and `80wip-kot49`, warranting full R1-R7 including cross-plan R7).

AW-TIER: complex

### Step R1

- Checked: `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` (`## 10. Split step` lines 514-548: step 2 `"before step 4"` line 523, step 3 `"The original's prerequisites move to the child plans that need them."` line 533, step 4 Retirement line 534, step 5 Failure `"If step 2 or 3 fails"` line 541, step 6 Queue line 543, step 7 Bound line 545, closing `step 3` line 547; Section 12 `Split field moves (Section 10 step 3)` line 606; `## 14. Acceptance criteria` lines 722-774 confirming AC-11, AC-12, and AC-17 as the last AC; all `grep -n "step [0-9]"` matches across the spec), `CHANGELOG.md` (`## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state` lines 7-65 confirming `- Fixed:` bullet format and zero em/en dashes), backlog `27nik-res48` (Problem, Outcome, and all four Acceptance bullets), Set `splitcov` orchestrator `37juk-joh93` and its Round 1 review record (`PR-004` cross-plan duties for `40bas-ted77`), reviewed sibling `60tay-niz17` and its Round 1 review record (`PR-001`, `PR-002`, `PR-005`), reviewed sibling `80wip-kot49` and its Round 1 review record (`PR-001`, `PR-002`, `PR-006`, `PR-008`), `.aw/records/meta/40bas-ted77.jsonl` (`from_backlog: 27nik-res48`, `blocks_release: next`, `work_kind: bug`, `item_dependencies: executed:80wip-kot49`, `scope_paths`), `pyproject.toml` `addopts` (line 228 confirming `-o addopts="" -q -n auto` strips only `-m 'not slow and not livecorpus'`), `aw specs note --help`, and `aw ipd lint --help`.
- Found stale spec-amendment wording (`PR-001`), wrong event key on `review-split-coverage-judged` (`PR-002`), missing Acceptance map cases and validation hardening (`PR-003`), incomplete execution gate (`PR-004`), and citation/renumbering clarity issues (`PR-005`). All fixed in place.

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` to `V-01`..`V-04`, exact 1:1), `scope_paths` (all three work files declared: spec `34var-nim29`, `CHANGELOG.md`, `.aw/records/meta/34var-nim29.jsonl`), `item_dependencies: executed:80wip-kot49` (accurate: runs after both `60tay-niz17` and `80wip-kot49` execute), `from_backlog: 27nik-res48` and `blocks_release: next` (preserving the release gate across the Set; `from_spec` deliberately omitted across all Set `splitcov` plans because Set `splitcov` implements backlog `27nik-res48` rather than spec `34var-nim29`'s `revsteps` breakdown), every `V-*` evidence demand, `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`), no disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- `aw ipd lint --phase author --agent` before edits and `aw ipd lint --phase review-finalize --agent` after edits both returned `outcome: clean`, exit 0, 0 errors, 0 warnings, and 2 info `IPD-C802` advisories in the untouched scaffold validation-rule line.

### Step R3

- Checked (full form): the plan edits only specification `34var-nim29`, its metadata log via `aw specs note` (never hand-edited), and `CHANGELOG.md`. The declared spec edit is listed in `scope_paths`, justified in `## Spec / documentation sync`, and gated by `--ack-spec-edits <justification>` in unattended runner execution (specification `76hik-sih74` Section 2.5c). Validation includes `aw sanitize --agent`, path-scoped `aw commit 40bas-ted77`, and never pushing without explicit human authorization. No security finding.

### Step R4

- Checked: correctness (Section 10 text now matches every shipped detail of `60tay-niz17` and `80wip-kot49`, including own-disposition deferrals, metadata-log tamper checks, `format: v2` questions in the excerpt, 100,000 char/UTF-8-byte bound, `original_part` quote grounding, `original_id6` + SHA-256 digest binding, and exact event/state keys), anti-regression (Section 12 `step 3` cross-reference preserved by keeping Graph changes at step 3 and numbering Coverage as step 4 while explicitly stating Coverage runs before graph mutation/retirement; AC-11 and AC-12 preserved), testing (whole-Set targeted pytest run, complete Acceptance map covering every backlog `27nik-res48` bullet plus all four Set `splitcov` cross-plan cases, bare `python3 -m pytest`, `aw check meta --agent`, `aw sanitize --agent`, `aw ipd lint`), KISS and right-sizing (4 focused E-items across 2 task groups, 3 `scope_paths`), and spec/doc sync (`34var-nim29` and `CHANGELOG.md` are the exact deliverables).

### Step R5

- Checked (eight personas): QA/QC and testing/regression caught the missing Acceptance map cases (`PR-003`) and the pre-existing `aw check meta` drift handling; architect and software engineer caught the `coverage_mapping` vs `mapping` event-key mismatch (`PR-002`), the Section 12 `step 3` preservation (`D-1`), and the missing `original_id6` and metadata-log tamper contract details (`PR-001`); UI/UX, power user, novice, and stakeholder views confirmed the `CHANGELOG.md` bullet stays concise with zero em or en dashes and the spec explicitly states that structural lint and new-orchestrator coverage are not proof of original coverage.

### Step R6

- Checked: whether `40bas-ted77` should be split further. It is already Order 03 (final child) of Set `splitcov`, containing 4 small, cohesive documentation and whole-Set validation items across 3 work files.
- Split-Recommended: no

### Step R7

- Checked: Set `splitcov` orchestrator `37juk-joh93` (and its Round 1 review `PR-004` + `## Cross-IPD validation` + `V-03`), reviewed child 01 `60tay-niz17` (and its Round 1 review `PR-001`, `PR-002`, `PR-005`), and reviewed child 02 `80wip-kot49` (and its Round 1 review `PR-001`, `PR-002`, `PR-006`, `PR-008`).
- Alignment: every cross-plan obligation assigned to `40bas-ted77` by `37juk-joh93` `## Cross-IPD validation` and `V-03`, `60tay-niz17` `## Spec / documentation sync`, and `80wip-kot49` is now satisfied verbatim in `40bas-ted77` (`PR-001`, `PR-002`, `PR-003`).

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, consistent with `AGENTS.md` declared spec-amendment rule and spec `76hik-sih74` Section 2.5c) and all five findings (`PR-001`..`PR-005`).
- All five findings had Low remediation risk across all axes and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero blocking open questions remain.
- One reversible design choice (`D-1`: keeping Graph changes as Section 10 step 3 and inserting Coverage as step 4 while stating explicitly that Coverage runs before graph mutation/retirement) was resolved from repository evidence and recorded in `### Decisions`. Outcome JSON records `"questions": []`.

### Step S6

- Checked: review edits did not add or remove any `E-*` or `V-*` item, and did not change `scope_paths` or `item_dependencies`. Re-read the full revised plan and confirmed zero stale wording (`"only to the carrier it already had"`, `"each carrying coverage_mapping"`, `"Status: approved"`, `"- Item-Dependencies"`, unconditional finalize) remains across all sections, and `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings. One pass is sufficient.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Cross-plan spec contract accuracy (R1/R4/R7) | `.aw/records/plans/pending/20261212-splitcov-00-37juk-joh93-coordinate-set-splitcov-so-an-automatic-split-cannot-retire.ipd.md` `## Cross-IPD validation` (`PR-004`); `60tay-niz17` `E-01.5`, `E-03.1`; `80wip-kot49` `E-01.1`, `E-01.4`, `E-03.1`; `40bas-ted77` `E-01.1`, `E-01.3`, `E-02.1` | `40bas-ted77` predated the reviews of `60tay-niz17`, `80wip-kot49`, and `37juk-joh93`: `E-01.1` omitted the own-disposition deferral rule (Carrier `-` for declined-only/evidence-only rows, re-homing refused) and the original metadata-log tamper check; `E-01.3` and AC-19 omitted `format: v2` questions in the excerpt, the 100,000-UTF-8-byte bound, `original_part` quote grounding, `original_id6` binding, and the statement that Coverage runs before graph mutation commits. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Goal`, `E-01.1`, `E-01.3`, `E-01.4`, `E-02.1` (AC-18 and AC-19), `E-03`, `V-01`, and `V-02` to match every reviewed contract detail of `60tay-niz17`, `80wip-kot49`, and `37juk-joh93` (`D-1`). |
| PR-002 | HIGH | IN-SCOPE | Shipped event and state key accuracy (R1/R4/R7) | `40bas-ted77` `E-01.5`; `80wip-kot49` `E-01.4`, `E-02.3` (`PR-008`); `60tay-niz17` `E-03.3`; `37juk-joh93` `PR-004` | `E-01.5` claimed `review-split-coverage-judged` and `review-split-completed` each carry `coverage_mapping`, whereas `review-split-coverage-judged` actually carries `SplitCoverageEvidence.to_dict()` (key `mapping`), `review-split-completed` and `review-split-failed` carry `coverage_mapping`, and run state carries both `attempt["review_split_coverage"]` and `attempt["review_split_coverage_mapping"]`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01.5` and `V-01` to document the exact shipped event names, payload keys (`mapping` vs `coverage_mapping`), and both run-state keys. |
| PR-003 | MEDIUM | UNDER-SCOPE | Acceptance map and whole-Set validation completeness (R2/R4/R7) | `37juk-joh93` `## Cross-IPD validation` and `V-03`; `80wip-kot49` `E-04.1`/`E-04.4`; `40bas-ted77` `E-04.3`, `E-04.4`, `V-04` | `E-04.3` omitted the declined-only deferral, metadata-log tamper, `format: v2` question in excerpt, and mismatched-`original_id6` cases required by `37juk-joh93` and `80wip-kot49`; `E-04.4`/`V-04` assumed zero unrelated pre-existing `aw check meta` drift and omitted `--phase pre-transition` lint and post-commit `git show --stat HEAD`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all four cases to `E-04.3` and `V-04`, scoped `aw check meta --agent` to zero Set `splitcov`/`34var-nim29` findings (reporting unrelated drift honestly), and added `--phase pre-transition` lint and `git show --stat HEAD`. |
| PR-004 | MEDIUM | IN-SCOPE | Execution contract and spec-edit gate (R2/S7) | `40bas-ted77` `## Approval and execution gate`; `steps/s7-finalize.md`; spec `76hik-sih74` Section 2.5c | Gate unconditionally instructed `aw ipd finalize`, omitted conditional worker versus standalone ownership forbidding raw `git mv`, omitted resolved-OQ status, `--ack-spec-edits`, hard-MUST honesty wording, `--scope-ack`, implicit `.aw/records/meta/40bas-ted77.jsonl`, path-scoped commit, and never-push rule, and used legacy `Status: approved` / `- Item-Dependencies` wording. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Extended `## Approval and execution gate` with the complete execution contract, conditional worker versus standalone finalize ownership, unattended `--ack-spec-edits` note, and modern metadata terminology. |
| PR-005 | LOW | IN-SCOPE | Proofreading, renumbering clarity, and citations (P/R1) | `40bas-ted77` `E-01`, `E-02`, `E-03`, `## Project conventions`, `## Findings`, `## Proposed changes`, Mermaid diagram, `## Spec / documentation sync` | `E-01.4` omitted explicit preservation notes for new steps 5 and 7 and Section 12's `step 3` reference; citations used bare heading prose and legacy `- Scope-Paths:` wording instead of Section 11.1 Markdown anchors and `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit step 5/7 and Section 12 `step 3` notes in `E-01.4`, normalized heading anchors per Section 11.1, updated `scope_paths`/`item_dependencies` wording, and synchronized the Mermaid diagram. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `E-01` keep Graph changes as Section 10 step 3 and insert Coverage as step 4, or put Coverage at step 3 before Graph changes? | Keep Graph changes as step 3 and insert Coverage as step 4 while stating explicitly in step 4 that Coverage runs after Authoring validation and before the graph-changes-and-retirement transaction mutates any record. | Insert Coverage as step 3 and renumber Graph changes to step 4 (breaks Section 12 line 606 `Split field moves (Section 10 step 3)` and the closing Section 10 note line 547). | Spec `34var-nim29` Section 10 line 547 and Section 12 line 606 both reference `step 3` for Graph changes; keeping step 3 avoids cross-section churn while the explicit timing sentence prevents misreading mutation order. | yes |
