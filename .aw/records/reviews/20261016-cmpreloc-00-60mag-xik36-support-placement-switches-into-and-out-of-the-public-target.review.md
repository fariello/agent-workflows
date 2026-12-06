---
subject: 60mag-xik36
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/60mag-xik36.jsonl; use aw show 60mag-xik36; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 60mag-xik36

## Round 1

Reviewed in an isolated review lane after `7562cf9de` (the `15wok-fut56` review). The plan was committed and unchanged since `5901def55`, so no snapshot was needed. `aw ipd lint --phase author --agent` was clean; `aw ipd coverage 60mag-xik36` reported "ready for review" before and after revisions (attempt 1: the revision changed the fingerprint, which surfaced `IPD-S408` at `review-finalize`; re-running coverage recorded a fresh pass and the lint is clean; rows: 3 -> 3).

Re-verified: the three children exist in `pending/` with matching Order, id6 and filename; each child's `- Item-Dependencies:` names the cfgreloc plan OQ-01 cites (`15wok-fut56` `executed:35hud-taq76`, `60vuf-gew81` `executed:15wok-fut56, executed:71zaw-voj12`, `35tuq-bez99` `executed:60vuf-gew81, executed:79yor-yub53`); `project_schema.Preset` has exactly four presets, so "every other preset" is the six pairs `15wok-fut56` enumerates; `35tuq-bez99` owns `make test-all` and `aw sanitize --agent`; `60vuf-gew81` Deferred carries the companion-deletion and history-purge non-goals.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | D. Cross-plan consistency | `15wok-fut56` OQ-03, E-02 (kept `companion-unsupported`, review `7562cf9de`) | Completion criterion 1 required the planner to emit "not `companion-unsupported`" with owner `15wok-fut56`, contradicting `15wok-fut56`'s revised design, in which the blocker stays as an interim gate until `60vuf-gew81` lifts it. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Criterion 1 now says populated plan plus interim blocker (owner `15wok-fut56`); criterion 2 and the Order 02 row assign lifting it to `60vuf-gew81`. |
| PR-002 | LOW | IN-SCOPE | D. Cross-IPD contract | `15wok-fut56` Scope field list | The cross-IPD field list omitted `companion_dir` and `direction="in-place"`, which Order 02 consumes. | Overall:Low | FIXED | Both added. |
| PR-003 | LOW | IN-SCOPE | G. Execution contract | `## Approval and execution gate` | The gate lacked the resolved-questions statement, the paste-actual-output rule, the scope fence, the path-scoped `aw commit` and the conditional runner/by-hand finalize ownership. | Overall:Low | FIXED | Gate rewritten with every element. |
| PR-004 | LOW | IN-SCOPE | E. Evidence consistency | V-01 vs V-02/V-03 | V-01 offered an alternative command the siblings did not. | Overall:Low | FIXED | Uniform `ls .aw/records/plans/executed/` filtered by id6 plus the `- Status: executed` line. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Who owns removing `companion-unsupported`? | `60vuf-gew81`, in the same change as executor support | `15wok-fut56` (unsafe interim, see its PR-001) | `15wok-fut56` OQ-03; `60vuf-gew81` history cross-reference | yes |
