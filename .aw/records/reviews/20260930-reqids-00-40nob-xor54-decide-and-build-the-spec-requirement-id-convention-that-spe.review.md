---
subject: 40nob-xor54
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40nob-xor54.jsonl; use aw show 40nob-xor54; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 40nob-xor54

## Round 1

Reviewed in an isolated review lane at HEAD `b66eb5f9`. The plan file was committed and byte-identical to
the lane input (`diff` reported no difference), so no pre-review snapshot was needed. Structural preflight
`aw ipd lint --phase author --agent` reported `clean` (exit 0, zero findings) BEFORE semantic review, and
`--phase review-finalize` reports `clean` with zero findings after revision, on this plan and on both
children I edited.

THE `IPD-S407` CHECK APPLIED AND PASSED. This plan's own first `- Kind:` bullet reads `orchestrator`, so
the typed child-tracking row check ran rather than being skipped; it reported no violation, so the bounded
repair loop never engaged and no attempt log is owed.

THE ORCHESTRATOR COVERAGE QUESTION IS THE ONE THAT MATTERS MOST FOR A PARENT, AND IT PASSES. I mapped
every one of the eight completion criteria onto a named child item rather than trusting the plan's claim
to carry orchestration only: the new spec to `42qoz-sic39` E-03 through E-09; the `grep` inversion, the sibling
verifier, the cutover key registration, the production wiring and both test surfaces to `49cod-cab33` E-03
through E-08; and the citation-not-implementation honesty to `42qoz-sic39` E-07 (contract) plus `49cod-cab33` E-05
(code). Nothing is parked on the parent, both `E-*` items are confirmations of a child's terminal state
rather than work, and the child checklist is present. So the runner may legitimately retire this plan
without an agent turn, which is exactly the premise the skipped pre-transition checkpoint rests on.

MOST OF THE PLAN'S FACTUAL BASE RE-VERIFIES. `rg -rn 'SPEC-PLAN-TRACE' agent_workflows/` returns nothing,
inverting-to-be as the plan says and matching what executed plan `85niz-xez46` recorded. `76hik-sih74` 4.8's TRACE
row exists with exactly the quoted pass criterion, message template and `RETRY, then FAIL ITEM` Action.
`52zoy-zeg35` 4.4 carries the deferral and the words "a produced plan MUST NOT be described as trace-verified"
verbatim. The three sibling verifiers (`spec_plan_count`, `spec_plan_conformance`, `spec_plan_gate_carry`)
exist in `production_checks.py` and are all three called at one site in `runner_shared.py`, so "a fourth
sibling beside three shipped ones" is an accurate description of the landing site.
`config.KNOWN_FEATURE_CUTOVERS` is a real registry and `resolve_cutover_date` does return `None` for an
unregistered key, so E-06's stated failure mode is real. The maintainer's 2026-09-26 ruling exists in both
`52zoy-zeg35` OQ-02 and backlog `17jug-kox43`, and it does postdate research `11juz-gor77` (2026-09-20). The "other NINE
unbuilt codes" is arithmetically consistent with `52zoy-zeg35` 4.4's "THIRTEEN codes" minus the four
`SPEC-PLAN-*`.

THE DOMINANT FINDING IS THAT THE PLAN ARGUED AWAY A GUARD THE REPOSITORY ALREADY SHIPS. The plan states
the dependency grammar offers "`executed:`/`exists:`/`state:` edges over plans", concludes `executed:42qoz-sic39`
"CANNOT express 'and a human approved it'", and tells a reader the approval "no runner can perform or
detect for them". The first half is right and important: a runner must never perform a `--by-human`
approval. The second half is false, and the falsehood has a cost, because it is used to justify leaving
the Set's single human gate to an executing agent's self-discipline. Measured four ways:

- `76hik-sih74` Section 2.7's grammar reads `state-edge = "state:" target-type ":" status ":" id6` with
  `target-type = "ipd" | "spec" | "backlog"`, so a spec is a first-class edge target.
- `runner_shared.parse_dependency_token("state:spec:approved:abc123")` returns
  `ItemDependency(kind='state', target_type='spec', status='approved', id6='abc123')`, while
  `state:spec:bogus:abc123` returns `None`, so the status token is validated too.
- `runner_shared.edge_satisfied`'s `state:` branch resolves the artifact and refuses with
  `"<tok>: spec <id6> is <actual>, needs exactly 'approved'"` until the status matches, and its own
  comment notes a `spec` target is never mutated by the runner, which is precisely why the edge is safe
  here.
- `aw ipd dependencies set 49cod-cab33 executed:42qoz-sic39 state:spec:approved:96neb-muh63 --dry-run --yes` validated and
  reported `unchanged (dry-run)`, proving the two-edge statement is writable by a shipped verb that
  canonicalizes order and refuses a dangling or ambiguous target before writing.

So the runner CAN hold Order 02 until the spec is genuinely `approved`. The fix had one real wrinkle I had
to resolve rather than hand-wave: the spec's id6 is MINTED by Order 01's E-03 (`aw specs new`), so Order 02
cannot declare the edge at authoring time, which is the legitimate reason it was absent. The edge therefore
has to be written DURING Order 01, so I put the obligation on `42qoz-sic39` E-09, the item that already performs
the handoff, and added the verification to this parent's V-02. Order 02's E-01 refusal stays as the second
layer, because the edge proves the status FIELD says `approved` while only the spec's history proves a
human attested it with `--by-human`. I also corrected `49cod-cab33`'s F-10, which stated the same false claim.

I ALSO CORRECTED MY OWN FIRST ATTEMPT AT THAT FIX, which is worth recording because it would have shipped
a command that does not exist. I initially wrote the instruction as `aw ipd set ... --item-dependencies
'...'`; `aw ipd set --help` and `aw specs set --help` carry no such flag. The real writer is the dedicated
`aw ipd dependencies set <selector> <edge...>` verb, which I then exercised with `--dry-run` before leaving
the instruction in the plan. An executor handed the first version would have been blocked at a
nonexistent flag.

THE SURVEY RECONCILIATION IS STRONGER THAN THE PLAN CLAIMS, which I record because the plan names this as
"the reviewer's sharpest question" and invites exactly this scrutiny. Research `11juz-gor77` recommendation #3
is a flat "Do NOT build: a requirement parser", and this Set builds one, so the reconciliation carries real
weight. The plan's argument (the survey's decisive objection was a missing plan-to-spec edge, which does
not reach a check inside the dispatcher) is sound as far as it goes, but it understates the position: the
survey's own "single most important structural finding" was FILED as backlog `11kiv-koz61`, that item is now
`done`, discharged by executed plan `40qad-ked18`, and the survey's recommendation #2 ("add ONE `aw check` rule
on the JOIN EDGE, not on requirement ids") SHIPPED as `check.plan-spec-link-missing`, which fires on 34
plans in the live tree. The survey's worked example moved with it: `62zek-fof27` had 0 of 37 plans carrying
`- From-Spec:` at survey time and 1 of 71 now, with a live checker nagging the rest. So #3 rested on a
blocker that #2 was written to remove, and #2 is done. I was careful to write this into the plan as a
strengthening and NOT as licence to skip re-measurement, because the survey's cost arguments against a
corpus-wide retrofit are untouched and are what this Set still correctly defers.

THE STALE CO-EDITOR CLAIM IS A SMALL FINDING WITH A REAL LESSON. The plan names five pending plans
(`10tej-faj89`, `81bad-wuy34`, `47giw-gos49`, `96ruh-tor56`, `87gek-bag43`) queuing `76hik-sih74` edits "measured at HEAD `764442f7`".
Re-measured: `10tej-faj89` has since executed (as `37net-guh71`/`10tej-faj89`), and `47giw-gos49` and `96ruh-tor56` declare no
`76hik-sih74` path at all. I checked the cited HEAD before calling it drift, and they did not declare it there
either, so two of the five were wrong when written rather than merely stale. Thirteen pending plans declare
one today. This is the live-artifact re-derivation convention exactly: a count of pending plans is a
drifting population and belongs in prose as context, never as a claim an executor relies on. The claim
that actually matters is unaffected and I kept it: this Set declares no `.spec.md` edit at all, so it
cannot collide with any of them whatever the number.

ONE THING I CHECKED AND DELIBERATELY DID NOT FLAG. The parent's `- Scope-Paths:` names only itself, which
looks under-declared for a plan whose V-items read two children and a spec. It is correct: those are READS,
and the scope fence governs what the plan WRITES. Flagging it would have pushed the executor toward
declaring paths it must not modify.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-101 | HIGH | IN-SCOPE | Rubric A/C (correctness, use existing canonical mechanisms) | Plan "Cross-IPD validation" SECOND point and "Scope check" under-scope row; `.aw/records/specs/approved/20260826-76hik-sih74-...spec.md` Section 2.7 dependency grammar; `runner_shared.parse_dependency_token`; `runner_shared.edge_satisfied` `state:` branch; `49cod-cab33` F-10 | The plan asserts the dependency grammar offers edges only "over plans", that no edge can express "a human approved it", and that the approval is something "no runner can perform or detect". The detect half is FALSE: `state:spec:approved:<id6>` is a legal, parsed, and runner-enforced edge. The consequence is not cosmetic: the Set's ONLY human gate was left to Order 02's own first item (an agent's self-discipline) when the runner could refuse dispatch outright. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Parent's Cross-IPD SECOND point rewritten with the four measurements and the correction labelled; "Scope check" under-scope row corrected; a new completion criterion added; V-02 now requires the edge be pasted and `aw check` show it non-dangling. Owning child `42qoz-sic39` E-09 now writes the edge with `aw ipd dependencies set 49cod-cab33 executed:42qoz-sic39 state:spec:approved:<id6> --yes` (verified by `--dry-run` at review), with the id6-minting reason stated; dependent child `49cod-cab33` F-10 corrected to match. Order 02's E-01 refusal retained as the second layer. |
| PR-102 | MEDIUM | IN-SCOPE | Rubric G (execution contract), AGENTS.md agent execution contract | Plan "Approval and execution gate"; `rg -c "ACTUAL"` -> 0, `rg -c "never push"` -> 0 (only a bare "Never push") | The gate lacked three required execution-contract elements: the hard-MUST honesty rule (paste the ACTUAL output), a path-scoped commit instruction with the staged-set verification, and conditional finalize OWNERSHIP (it said "through the tooled transition" but never distinguished runner-owned from hand-run, so an agent in a managed lane could wrongly invoke `aw ipd finalize`). For a parent whose entire deliverable is verifying its children, the missing paste rule is the load-bearing one. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a PASTE ACTUAL OUTPUT paragraph stating that an unpasted claim verifies nothing; a COMMIT PATH AND SCOPE paragraph (`aw commit <plan> -- <paths>`, never `git add -A`/`-a`, never push, verify with `git diff --cached --name-only`, and the scope line as a DECLARATION with `--scope-reason` rather than a stop); and rewrote POST-GATE LIFECYCLE with conditional ownership plus the rule that a retirement refusal is reported, never fixed by deleting a checklist or child row. |
| PR-103 | MEDIUM | IN-SCOPE | Rubric G, live-artifact re-derivation convention | Plan "Cross-IPD validation" THIRD point; `aw find plans 10tej-faj89` -> `executed`; `rg -n '^- Scope-Paths:' ` on `47giw-gos49` and `96ruh-tor56`; `git show 764442f7:<path>` for all five | The named five-plan `76hik-sih74` co-editor population is a LIVE artifact count used as a claim. It is partly false and now stale: `10tej-faj89` has executed, and `47giw-gos49` and `96ruh-tor56` declare no `76hik-sih74` path, including at the cited HEAD `764442f7`, so two were wrong when written. Thirteen pending plans declare one today. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the hardcoded list with the PROPERTY plus a re-derivation command (`rg -l '^- Scope-Paths:.*76hik-sih74' .aw/records/plans/pending/`), kept the measurements as dated context, and restated the claim that actually matters (this Set declares no `.spec.md` edit, so it cannot collide whatever the count). |
| PR-104 | LOW | IN-SCOPE | Rubric D (evidence strength), honest reconciliation | `.aw/records/research/20260920-specreq-00-11juz-gor77-...survey.md` recommendations #2 and #3; `.aw/records/backlog/done/20260920-11kiv-koz61-...backlog.md`; `check_engine` `check.plan-spec-link-missing`; live count 34; `62zek-fof27` edge census 1 of 71 | The plan's reconciliation of the survey's "Do NOT build a requirement parser" understates its own case. The survey's decisive objection (the missing plan-to-spec edge) was filed as backlog `11kiv-koz61`, which is `done`, and the survey's recommendation #2 shipped as `check.plan-spec-link-missing`. So #3 rested on a blocker #2 was written to remove. The plan argues only that the objection does not REACH the dispatcher. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a paragraph to the gate recording the discharge with its measurements, explicitly bounded so no child may cite it as licence to skip its own re-measurement, and noting the survey's retrofit cost arguments remain untouched and still correctly deferred. |
| PR-105 | LOW | IN-SCOPE | Rubric E (expected evidence) | Plan V-01's `grep -nE '^- (Approval\|Readiness):' <spec>` | V-01 requires a command whose PASS is an empty result and a nonzero exit, which an executor can easily misread as a broken command and "fix" by weakening. Verified at review on a real `to-review` spec: exit 1, no output. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-01 now states that an empty result IS the pass and was confirmed at review against a real `to-review` spec, so the absence of output is not read as a failed command. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | The plan says no dependency edge can express the human spec approval. Is that true, and if not, must the Set use one? | False, and the Set must use one: add `state:spec:approved:<spec-id6>` beside `executed:42qoz-sic39`. | (a) Leave the claim and rely on Order 02's E-01 refusal alone. REJECTED: that is an agent's self-discipline standing in for a gate the runner can enforce, and the plan's own framing ("no runner can detect") would have taught future readers a false limit. (b) Replace `executed:42qoz-sic39` with the `state:` edge. REJECTED: the two prove different things (Order 01's work landed vs the spec reached `approved`), so both are needed. | `76hik-sih74` 2.7 grammar (`target-type = "ipd" \| "spec" \| "backlog"`); `parse_dependency_token` returning a valid edge and `None` for a bad status; `edge_satisfied`'s `state:` refusal message; `aw ipd dependencies set ... --dry-run` validating the two-edge statement. | yes |
| D-2 | Which plan owns writing that edge, given the spec id6 does not exist until Order 01 runs? | Order 01's E-09, the existing handoff item. | (a) Declare it in Order 02's front matter now. IMPOSSIBLE: `aw specs new` mints the id6 during Order 01 E-03, so there is nothing to name, which is the legitimate reason it was absent. (b) Put it on the parent. REJECTED: the parent must carry orchestration only; a write parked there is performed by nobody because the runner retires an orchestrator without an agent turn or an E/V checkpoint. | `42qoz-sic39` E-03 (`aw specs new --apply` mints the id6) and E-09 (already performs the handoff); the orchestrator-coverage rule in AGENTS.md. | yes |
| D-3 | Which command writes `Item-Dependencies`? | `aw ipd dependencies set <selector> <edge...>`. | `aw ipd set --item-dependencies`, which I wrote FIRST and then refuted: no such flag exists on `aw ipd set` or `aw specs set`. Caught by reading `--help` and by locating `status_set.run_ipd_dependencies_set`. | `aw ipd dependencies set --help` (documents all three edge kinds and pre-write validation); a successful `--dry-run` of the exact two-edge statement. | yes |
| D-4 | Should the stale five-plan `76hik-sih74` co-editor list be corrected to today's 13, or replaced? | Replaced with the property plus a re-derivation command, keeping the numbers as dated context. | Update the count to 13. REJECTED: that re-commits the same error one day later, since a pending-plan population drifts daily; the rubric's live-artifact convention requires the property be the bar and the count be context. | Measured drift (`10tej-faj89` executed; `47giw-gos49`/`96ruh-tor56` never declared the path, checked at `764442f7` too); the live-artifact vs stable-code-fact convention in the plan-review rubric. | yes |
| D-5 | Is the plan's departure from research `11juz-gor77`'s "Do NOT build a requirement parser" acceptable? | Yes, and it is better supported than the plan argues; recorded as a strengthening rather than reopened. | Treat the survey as controlling and flag the Set as REPLAN. REJECTED: the maintainer's 2026-09-26 ruling postdates the survey and directs exactly this work, backlog `17jug-kox43` records it, and the survey's decisive objection has since been discharged (`11kiv-koz61` `done`, `check.plan-spec-link-missing` live on 34 plans). The survey's retrofit cost arguments stand and remain deferred. | `17jug-kox43` history line quoting the ruling; `52zoy-zeg35` OQ-02 REVISED 2026-09-26; `11juz-gor77` sections 3.2 and 5; `11kiv-koz61` closure evidence; live checker count. | yes |
| D-6 | May this review edit the two child plans, which were not the named target? | Yes, for the one cross-plan finding, fixing it in the OWNING plan and cross-referencing the dependent. | Record the finding only against the parent. REJECTED: the workflow directs a cross-plan finding be fixed in the owning plan, and the parent cannot write Order 02's dependency field; leaving `49cod-cab33` F-10 asserting the false claim would also strand a contradiction in an unedited sibling. Checked first that no concurrent lane input names `42qoz-sic39` or `49cod-cab33`. | Plan-review Step 2.4 ("fix it in the owning plan and cross-reference it from dependent plans"); `ls .aw/state/lane-inputs/*/` showing no lane holds either child. | yes |

No decision in this round is `Reversible: no`, so none requires escalation beyond this record. No finding
was left `OPEN` or `DEFERRED`, so no `- Blocking: yes` escalation is owed under the gate threshold.

## Round 2

Re-review on 2026-10-07 in isolated review lane at HEAD `ad22ff70a` by opencode/its_direct/pt3-claude-opus-5.5-1m-us, after
the plan was demoted (gradcover `78wah-suc91`) and returned to `to-review` with owner annotations. Plan was byte-identical
to the lane input and committed, so no pre-review snapshot. Preflight `aw ipd lint --phase author --agent`: `clean`, exit 0.
`IPD-S407`: no violation. `aw ipd coverage 40nob-xor54` (S408): ready before edits, and re-run with a fresh model probe after
edits (`ready: true`, `finding_codes: []`, new fingerprint written). Re-verified live state: `42qoz-sic39` is in `executed/`
with `- Status: executed`; spec `72wad-nit19` is in `specs/reviewed/` (`- Status: reviewed`) with blocking OQ-04/OQ-05 open
and no `- Approval:`/`- Readiness:` line (grep exit 1); `49cod-cab33` carries `- Item-Dependencies: executed:42qoz-sic39, state:spec:approved:72wad-nit19`;
backlog `17jug-kox43` is `open`; `rg 'SPEC-PLAN-TRACE' agent_workflows/` is still empty.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-201 | MEDIUM | IN-SCOPE | Rubric G, Step 2.4 sweep rule | Plan "Approval and execution gate", paragraph "THE SET CANNOT RUN STRAIGHT THROUGH UNATTENDED": "depends on a human approval that no dependency edge can express"; `runner_shared.edge_satisfied` `state:` branch; `49cod-cab33` front matter line 8 | Round 1's PR-101 refuted the "no edge can express the approval" claim in Cross-IPD SECOND and Scope check but left the same claim in the gate paragraph, the section a human approver reads. The plan contradicted itself on its one human gate. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Paragraph rewritten: runner cannot perform approval but enforces it through `state:spec:approved:72wad-nit19`, Order 02 goes `dependency-blocked` until approved, and E-01 refusal is the second layer. Correction dated in place. |
| PR-202 | MEDIUM | IN-SCOPE | Rubric G, live-artifact re-derivation; evidence feasibility | E-01 Expected outcome "ONE new spec sitting at `- Status: to-review`"; V-01 "showing `to-review`"; spec `72wad-nit19` `- Status: reviewed` in `specs/reviewed/` | E-01/V-01 demanded the spec's CURRENT status be `to-review`, a live state that has already moved (spec-review on 2026-10-03) and must move again to `approved` before E-02 can ever be confirmed. As written V-01 was unsatisfiable on the normal path, inviting an executor to either fail the parent or misreport. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Bar restated as a property: the spec's own history records the `to-review` handoff by `42qoz-sic39`, no agent-written attestation exists, and any `approved` line carries `--by-human`; current status may be `to-review`, `reviewed` or `approved`. |
| PR-203 | LOW | IN-SCOPE | Rubric G (traceability) | `## Child IPDs` row 01 File column `.aw/records/plans/pending/...42qoz-sic39...`; `ls .aw/records/plans/executed/` shows it there | Child table pointed at a path that no longer exists. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Path updated to `executed/`. |
| PR-204 | LOW | IN-SCOPE | Rubric G (ownership clarity) | Deferred entry "CLOSING BACKLOG `17jug-kox43` AS `done`": "The runner sets the item `graduated` on verification"; Goal says the item closes through the runner's backlog close; `runner_shared.evaluate_backlog_close`, `process_backlog_close` | The entry conflated the graduation transition with the `done` close and did not name who closes the item, which is the very obligation that got this plan demoted on 2026-10-06. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Entry names both actors: the graduating run sets `graduated`; `process_backlog_close` closes `done` only when every `From-Backlog: 17jug-kox43` carrier (`40nob-xor54`, `42qoz-sic39`, `49cod-cab33`) is `executed`. |
| PR-205 | LOW | UNDER-SCOPE | Rubric G (what a human is approving) | Spec `72wad-nit19` OQ-04/OQ-05 "(OPEN, BLOCKING, raised at review SR-003/SR-002)" | The plan did not tell an approver that the Set's remaining human act now includes answering two blocking spec questions, not only signing the spec. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a dated "STATE AT 2026-10-07 REVIEW" note under Scope check, framed as context to re-derive, not as a bar. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should V-01 still require the spec to read `to-review`? | No; require the handoff as recorded history plus the no-forged-attestation property. | Keep `to-review` literal. REJECTED: unsatisfiable once the spec moves, which it must for E-02. | Spec `72wad-nit19` history lines 13-16; rubric G live-artifact convention. | yes |
| D-2 | Is the spec's open blocking OQ-04/OQ-05 a blocker on THIS plan? | No; it is held by `49cod-cab33`'s `state:spec:approved:72wad-nit19` edge and by spec approval, not by the parent. | Raise a `Blocking: yes` OQ here. REJECTED: would duplicate the spec's own questions in a second place and block a parent that performs no work. | `49cod-cab33` line 8; plan OQ-01 rationale ("two places for one answer"). | yes |

No decision is `Reversible: no`. No finding was left `OPEN` or `DEFERRED`.
