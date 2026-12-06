---
subject: 84toq-seh68
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/84toq-seh68.jsonl; use aw show 84toq-seh68; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 84toq-seh68

## Round 1

Reviewed at lane HEAD `ad22ff70a`. The plan was committed and byte-identical to the sealed lane input
(`diff` empty), so no pre-review snapshot was needed. `aw ipd lint --phase author --agent` and
`--phase review-finalize --agent` were clean before revision; `aw ipd coverage 84toq-seh68` reported ready.
After revision the coverage record was stale (`IPD-S408 coverage-record-stale`), `aw ipd coverage
--no-commit 84toq-seh68` re-recorded `Coverage: pass`, and `review-finalize` returned clean (attempt 1 of 2).

Re-measured at review: every child's `- Status:`/`- Item-Dependencies:` line; carrier state of every
id6 the plan names (`find`/`grep '^- Id:'` under `.aw/records`); the overlapping `setdispgate` plans'
front matter and gate prose.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | UNDER-SCOPE | C. Duplicate paths / release gates | `.aw/records/plans/pending/20261002-setdispgate-01-75nej-yat30-...ipd.md:15` `- From-Backlog: 41ziv-ciz46`, `:8` `Item-Dependencies: none`; `...setdispgate-02-26xic-yoy47-...ipd.md:15` `- From-Backlog: 31niq-tan28`, `:10` `Status: approved`; `...setdisp-03-56xoz-kij74-...ipd.md:14` `- From-Backlog: 88nen-jiq52` | The orchestrator never mentions that the two release-gated bypasses child 03 fixes already have their own ungated carrier plans (`75nej-yat30`, `26xic-yoy47`), which are the only plans carrying the `41ziv-ciz46`/`31niq-tan28` gates and will likely execute before `56xoz-kij74`. E-03/V-03 demanded `56xoz-kij74` close both items via the SATISFIED route, which may be impossible or produce a second copy of each refusal. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03, V-03, child-sequence prose, completion criteria and cross-IPD partial-close check now name the overlap, accept HANDOFF or SATISFIED, require exactly one implementation observed behaviorally, and allow `56xoz-kij74` retirement; OQ-02 added and resolved. |
| PR-002 | MEDIUM | IN-SCOPE | G. Sequencing / stale evidence | `.aw/records/plans/executed/20260930-histlabel-01-14vad-yom31-...ipd.md`; `.aw/records/plans/executed/20260929-ipdsetback-01-23sus-kod91-...ipd.md`; `...95wog-fir11-01-27hun-kez24-...ipd.md:9` `Status: approved`; `...setdisp-04-23rag-kut30-...ipd.md:8` (no `27hun-kez24` edge), `:255` "Plan `27hun-kez24` must also have landed" | "Three live artifacts must land before 04 and 05" was stale: `14vad-yom31` and `23sus-kod91` are executed and `27hun-kez24` is `approved`, not `to-review`. The remaining real prerequisite (`27hun-kez24` before `23rag-kut30`) is enforced by no dependency edge and checked by no item. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Paragraph rewritten with re-derived states and a re-derive-at-execution instruction; E-04 expected outcome and V-04 evidence now require `27hun-kez24` executed before `23rag-kut30`, with commit dates. |
| PR-003 | MEDIUM | IN-SCOPE | G. Executability | plan Completion criteria "All five children"; Approval gate "ALL FIVE children"; child table row 06 `16fiv-tec99` | After Order 06 was added, two completion statements still counted five children, so the Set could be declared done with the audit child unrun. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both changed to six; Scope line names the audit child. |
| PR-004 | LOW | IN-SCOPE | G. Live-artifact criteria | `.aw/records/backlog/done/*43qaf-fid18*`, `*76vup-bik20*`, `*13ciy-sav29*`, `*18ras-ben30*`, `*86qin-koy93*` all `- Status: done` | Completion criterion "every Section 7 axis remains OPEN under its own carrier" is already false for five carriers closed by their own work, so it was unsatisfiable; the `aw prompts set` deferral described a still-dead verb whose carrier is done. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Criterion restated as a property (live, or closed by its own carrier, never by this Set without measured COMPLETE), with re-derivation; `86qin-koy93` bullet updated. |
| PR-005 | LOW | UNDER-SCOPE | G. Execution contract | plan "Approval and execution gate" Post-gate lifecycle | Gate did not state runner-vs-hand ownership of the orchestrator's terminal transition. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added: runner rollup retires it; a hand executor verifies V-01..V-06 then uses `aw ipd finalize`, never a hand `git mv`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Which plan owns the `41ziv-ciz46`/`31niq-tan28` fixes? | Keep all three; whichever lands first owns each refusal, the other consumes it; `56xoz-kij74` may be retired by a maintainer | Retire `75nej-yat30`/`26xic-yoy47` and move their gates to `56xoz-kij74`; retire `56xoz-kij74` now | `75nej-yat30` gate "Whichever of the two executes SECOND must consume"; `26xic-yoy47` gate "whichever executes second must REBASE ONTO the first"; both carry the items' `From-Backlog` | yes |
| D-2 | Add an `executed:27hun-kez24` edge to `23rag-kut30`? | No; the orchestrator's E-04/V-04 check the ordering instead | Edit child `23rag-kut30` front matter (outside this review's scope) | `23rag-kut30` gate prose already requires it; plan-review edits only the reviewed plan | yes |
