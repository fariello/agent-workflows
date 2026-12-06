---
subject: 27zuw-hot45
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/27zuw-hot45.jsonl; use aw show 27zuw-hot45; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 27zuw-hot45

## Round 1

Reviewed in the isolated review lane `review-sweep-run-20261004T134544Z-4052083` at HEAD `c6b27962c`.
The target plan was committed and unchanged (byte-identical to the sealed lane input), so no
pre-review snapshot was needed. The plan's first `- Kind:` bullet reads `orchestrator`. `aw ipd lint
--phase author --agent` and `--phase review-finalize --agent` were both clean before revision, with
no `IPD-S407` finding, so the bounded repair loop did not run. After revision `review-finalize`
reports only `IPD-Q501`, which is the intended effect of the blocking OQ-03.

Re-measured: all 13 child files exist in `pending/` at `to-review`, and each child's
`- Item-Dependencies:` matches the table; release `60zop-sep21` is `planned`; `ipd_authoring` already
writes `"- Status: draft"` and the three `TODO` placeholders the Concern quotes;
`build_backlog_production_prompt` / `build_spec_production_prompt` contain no orchestrator or coverage
wording; `ipd_lifecycle.validate_transition('to-review','draft')` returns `ok=False`;
`probe_verdict_store_path` resolves under `.aw/state/runtime/`, matched by `.aw/.gitignore` `/state/`
(`git check-ignore -v`), and `DEFAULT_PROBE_VERDICT_MAX_AGE_DAYS = 30`; `tests.yml` runs
`python -m agent_workflows check plans --agent` fail-closed; `42dim-sih70` E-04 names `63fig-tik40` as the
owner of the final measurement.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | G (accuracy) | 27zuw-hot45 child table row 05; `agent_workflows/ipd_authoring.py:286` `lines.append("- Status: draft")`; 38tuz-foh82 Scope "it already writes `draft` for both kinds" | The table said Order 05 makes the scaffold write `draft`; it already does, and 38tuz-foh82 only pins it. Row 05 also omitted the backward-move work (38tuz-foh82 E-05). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Row 05 and Scope now say "pin" the scaffold default and name the loud backward moves. |
| PR-002 | HIGH | UNDER-SCOPE | Orchestrator coverage (`76hik-sih74` 2.5b) | 27zuw-hot45 `## Cross-IPD validation` "ONE PREDICATE ... Check by driving each surface ..." | The Set's own Scope check claims nothing is parked on the parent, yet the ONE PREDICATE five-surface parity check had no owner. 24fod-sut42 covers only lint/check/coverage parity; no child drives `aw ipd set`, production and retirement against one fixture. On retirement this would be marked complete unperformed, and the probe would (correctly) refuse the parent. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `82dag-feq78` E-05/V-05 (five-surface parity with a mutation); Cross-IPD bullet and Completion criterion 4 name `82dag-feq78` as owner. |
| PR-003 | HIGH | IN-SCOPE | C (sequencing) | 78wah-suc91 `- Item-Dependencies: executed:27kob-kox26`, F-04 "depends on it transitively through Order 08"; chain 27kob-kox26 -> 11wiv-nen26 -> 38zij-cin49 -> 24fod-sut42; 82dag-feq78 deps `61faj-cof29, 81qib-foj41` while Runs B/C assert 58qop-muj91 behavior | Two undeclared edges. 78wah-suc91's `aw ipd set draft --message` needs 38tuz-foh82's backward edges, but 38tuz-foh82 is not in its chain, so a runner could dispatch 78wah-suc91 first and every demotion would refuse. 82dag-feq78 asserts Order 04 behavior with no path to 58qop-muj91. The parent's E-09/E-12 mirrored the gaps. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `executed:38tuz-foh82` to 78wah-suc91 and `executed:58qop-muj91` to 82dag-feq78 (re-scope history lines on both), corrected 78wah-suc91 F-04, and updated parent table, E-09 and E-12 deps and a Cross-IPD bullet. |
| PR-004 | HIGH | IN-SCOPE | A (integrity) | 78wah-suc91 E-01 "every plan under pending/ whose Kind is orchestrator"; E-02 demotes every NOT-ready one | 78wah-suc91 would measure and could demote `27zuw-hot45` itself and its pending children (10 to 13) to `draft` mid-execution, stranding the Set it belongs to. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | 78wah-suc91 Scope, E-01 and E-02 now exclude Set `gradcover` from demotion and stop-and-report if `27zuw-hot45` is not ready; parent Cross-IPD and table say so. |
| PR-005 | MEDIUM | IN-SCOPE | G (execution contract) | 27zuw-hot45 `## Approval and execution gate` | The gate lacked the paste-actual-output rule and the path-scoped commit / never-push rule for a hand executor. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both added to the gate paragraph. |
| PR-006 | HIGH | IN-SCOPE | C/E (design feasibility) | `agent_workflows/runner_shared.py:18391` `probe_verdict_store_path` (`.aw/state/runtime/`, gitignored `/state/`); `DEFAULT_PROBE_VERDICT_MAX_AGE_DAYS = 30`; 10sob-wiq40 D.1 rule 19 "An absent or stale verdict is a finding"; 24fod-sut42 E-04 `check.orchestrator-not-review-ready` severity `error`; `.github/workflows/tests.yml` "aw check plans (plan conformance; fail closed)" | Condition 4 is read from a machine-local, expiring, uncommitted store, yet the model-free consumers make its absence an error. CI, any other clone, and the same machine after 30 days have no verdict, so `aw check plans` fails permanently on every orchestrator at `to-review` or later, and `pre-execution` lint refuses them. 24fod-sut42's Deferred describes only a temporary window, which understates it. | C:Medium-High; U:High; S:Low; F:High; Overall:High | FIXED | RESOLVED 2026-10-04 by maintainer ruling, recorded in the plan's OQ-03 (now `Blocking: no`, `Status: resolved`): the coverage answer is STORED IN THE PLAN (new `76hik-sih74` 2.5e: `Coverage`, `Coverage-Fingerprint`, `Coverage-Checked`, `## Coverage findings`), written only by the tool with a matching history line and refused otherwise by new lint rule `IPD-M112`, excluded from the execution-receipt fingerprint, retiring the gitignored 30-day cache. Every clone and CI read the same record, so an absent or out-of-date record is an error in `aw ipd lint` and `aw check` without CI or freeze-gate breakage. Applied in 10sob-wiq40 (A.2, A.3, A.6, 2.5e, B.2, D.1, rule 20), 66zag-kat16 (E-03, E-06, E-07) and 24fod-sut42 (E-01, E-04, E-06). Previously: Escalated as 27zuw-hot45 OQ-03 (`- Blocking: yes`, `- Finding: PR-006`). Needs a maintainer decision on what guarantee the model-free gates make; the answer amends 10sob-wiq40 (rule 19, 2.5d) and 24fod-sut42 (E-04, V-04). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Who owns the five-surface ONE PREDICATE parity check? | `82dag-feq78` (new E-05) | a new Order 14 child; 24fod-sut42 (too early, the other surfaces do not exist yet); leave on parent | 82dag-feq78 already owns the cross-child end-to-end measurement and depends on every surface; AGENTS.md "ADD A CHILD ... do NOT delete" | yes |
| D-2 | Should 78wah-suc91 skip its own Set? | Measure but never demote Set `gradcover`; stop and report if `27zuw-hot45` fails | demote it like the rest; skip measuring it | demoting a mid-execution Set strands 10 to 13 and the parent; reporting keeps the human in the loop | yes |
| D-3 | Fix the missing edges by adding dependencies or by reordering? | Add `executed:38tuz-foh82` to 78wah-suc91 and `executed:58qop-muj91` to 82dag-feq78 | renumber Orders | runner sorts by dependency depth (`runner_shared.queue_sort_key`); adding edges is the minimal correct change | yes |

## Round 2

Re-review in isolated lane `review-sweep-run-20261006T040814Z-944` at HEAD `318b47f25`, after the
2026-10-04 maintainer ruling (coverage answer stored in the plan, `76hik-sih74` 2.5e) and the revision of
every affected child. The target plan was committed and byte-identical to the sealed lane input, so
no pre-review snapshot was needed. `aw ipd lint --phase author --agent` and `--phase review-finalize
--agent` were both `clean` (exit 0) before and after revision; no `IPD-S407` finding, so the bounded
repair loop did not run. OQ-03 now reads `Blocking: no`, `Status: resolved`, `Owner: maintainer`,
which confirms round 1's PR-006 as fixed.

Re-measured: all 13 children exist in `pending/`; every child's `- Item-Dependencies:` matches the
child table (including the round-1 edges `78wah-suc91` -> `38tuz-foh82` and `82dag-feq78` -> `58qop-muj91`); release
`60zop-sep21` reads `- Status: planned`; every child carries `- From-Spec: none`; `82dag-feq78` E-05 owns the
five-surface ONE PREDICATE parity check; `78wah-suc91` E-01/E-02 exclude Set `gradcover` from demotion;
`ipd_lifecycle._LEGAL_BACKWARD_EDGES` still holds only three edges (so Order 05 is required before
Order 09, as declared); `runner_shared.enforce_freeze_time_refusal` lints approved IPDs at
`pre-execution` (`checkpoint = ("pre-execution" if status in ("approved", "auto-approved") else
"author")`). Every Completion criterion names an owning child, and every Cross-IPD bullet either names
an owner or is a constraint on children.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-007 | MEDIUM | UNDER-SCOPE | C (operability, self-gating) | `agent_workflows/runner_shared.py` `enforce_freeze_time_refusal` (the `checkpoint = ("pre-execution" ...` line); 24fod-sut42 E-04 "An ABSENT or OUT-OF-DATE coverage record is an ERROR at `review-finalize` and `pre-execution`"; 24fod-sut42 E-06 rule over `approved` orchestrators | Once Order 03 lands, this orchestrator is itself a pending orchestrator with no coverage record, so `aw check plans` flags it and any NEW run over the approved Set (a resume, or a second `aw oc run gradcover`) is refused whole at freeze time until a record exists. The plan was silent on this window, which an operator resuming mid-Set would hit. Not uncovered work: the remedy is an existing operator command, Order 09 records the answer, and Order 04's retirement re-check asks if none exists. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a Cross-IPD bullet "THIS SET BECOMES SUBJECT TO ITS OWN GATE MID-EXECUTION" naming the refusal, its remedy `aw ipd coverage 27zuw-hot45`, and the owning children (`78wah-suc91`, `58qop-muj91`). |
| PR-008 | LOW | IN-SCOPE | G (evidence accuracy) | 27zuw-hot45 Concern point (4); `42dim-sih70` `## Scope check` names only "Order 04"; `42dim-sih70` `## Required tests / validation` "which Order 04 carries as the last child"; `42dim-sih70` child table row `04 \| 63fig-tik40` | Concern said `42dim-sih70` names `63fig-tik40` in its `Scope check`; the round-1 history line already corrected this but the Concern text was never swept. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Concern now says `42dim-sih70`'s `Required tests / validation` assigns the final measurement to Order 04, which its own child table resolves to `63fig-tik40`. |
| PR-009 | LOW | IN-SCOPE | G (consistency) | 27zuw-hot45 Scope "the four spec amendments (Order 01)" and Completion criterion 10; child table row 01 and 10sob-wiq40 Scope "Edit exactly five spec files" | Count mismatch: Order 01 edits five specs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both places now say five specs. |
| PR-010 | LOW | IN-SCOPE | E (evidence feasibility) | 27zuw-hot45 V-01..V-13 "paste `grep -n '^- Status:' <plan>`"; each child carries `- Status: resolved` lines under `## Open questions` (e.g. 10sob-wiq40 lines 279, 286, 293) | The demanded grep returns the open-question `Status:` lines as well as the plan status, so the pasted evidence would be ambiguous. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | All 13 V-items now demand `grep -m1 -n '^- Status:'`, which returns only the front-matter status. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-4 | Does the self-gating window need a new child, a parent step, or a stated note? | A Cross-IPD note naming the refusal, its remedy and the owning children | a new child that records `27zuw-hot45`'s coverage right after Order 03; a parent E-item; reordering Order 09 earlier | the remedy is an existing operator command and the durable record is already owned by `78wah-suc91`; a parent step would be uncovered work (AGENTS.md "AN ORCHESTRATOR HOLDS ORCHESTRATION"); reordering breaks the declared Order 08/05 dependencies | yes |
