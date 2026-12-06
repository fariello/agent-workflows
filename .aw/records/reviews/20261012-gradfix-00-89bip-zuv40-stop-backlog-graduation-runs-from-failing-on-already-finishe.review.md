---
subject: 89bip-zuv40
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89bip-zuv40.jsonl; use aw show 89bip-zuv40; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 89bip-zuv40

## Round 1

Reviewed at HEAD `bad917edc` in an isolated review lane. The plan was committed and unchanged (lane input sha256 `c55f0ac1...` matches the tracked file), so no snapshot was needed.
`aw ipd lint --phase author --agent` was clean before semantic review. After revisions the first `--phase review-finalize` reported `IPD-S408` (coverage fingerprint stale after the edits); see the coverage attempt log below. The second run was clean.

Re-verified:
- Children `53kiy-buw79` (reviewed, go-pending-approval, `Blocks-Release: next`) and `75joz-pod46` (to-review) exist in `plans/pending/` and match the child table.
- All ten items are in `backlog/open/` (`41kap-yah27` also has a `graduated/` sibling file `34yaj-vat99`, a different id6).
- `17jug-kox43` spec carrier `.aw/records/specs/approved/20261001-reqidconv-01-72wad-nit19-spec-requirement-id-convention-and-trace-contract.spec.md` reads `- Status: approved`, `- From-Backlog: 17jug-kox43`.
- `run_selection_policy._BACKLOG_ACTIONS["open"] = ACTION_PLAN`; `runner_shared.evaluate_backlog_close` "this run executed none of its carriers, so the close was not earned"; `production_checks.backlog_graduate_count` "[BACKLOG-GRADUATE-COUNT] ... produced 0 linked IPDs" / "linking a different item or none"; commit `02bfc7618` "reopen(backlog): reopen 13 backlog items and record note on 41kap-yah27".
- Cause 2 commits: `1feee61ca` (lane base, merge-base of `aw/lane/90ziy-dej16`) contains `13soc-per61`, `29gud-xik14`; `97959e3fa` contains neither. `8538be828` (merge-base of `aw/lane/27heh-mit31`) contains `64sop-zay89`; `c56c5cf0b` does not. `aw/lane/90ziy-dej16` diff vs base is one plan (`89boy-heg87`); `aw/lane/27heh-mit31` adds five `27heh-mit31` plans. None of those plans is on HEAD.
- `aw lanes list`: both lanes "keep: no run record". `runner_shared.allocate_isolation_worktree` docstring: attempt-scoped lane "when the existing lane holds work"; `runner_shared.integrate_stranded_lanes` selects from the current run's `state`.
- `check_engine.evaluate_durable_carrier` on the plan: `check.ipd-uncarried-obligation` (error), "2 obligation(s) name no durable carrier: deferred row 1, deferred row 2".
- Release `60zop-sep21` (2.0.0) is the single `planned` release; child `53kiy-buw79` carries `Blocks-Release: next`, the orchestrator did not.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | HIGH | IN-SCOPE | A. Correctness / cross-plan consistency | `.aw/records/plans/pending/20261012-gradfix-01-53kiy-buw79-close-a-backlog-item-whose-carriers-are-all-executed-instead.ipd.md` F-01, E-07, Deferred "Closing `17jug-kox43`"; spec `72wad-nit19` `- Status: approved` | Goal, E-01 Expected outcome, Completion criteria and V-01 required all eight Cause-1 items (including `17jug-kox43`) under `backlog/done/`. The reviewed child explicitly does NOT close `17jug-kox43` because its spec carrier is not `implemented`, so E-01/V-01 were unsatisfiable and would have blocked retirement or forced a false close. They also used a live-artifact count as the bar. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal, E-01, Completion criteria and V-01 now require the property (every item `53kiy-buw79` reports `COMPLETE` closed, every `NOT_COMPLETE` item left `open` with its reason), re-derived from `53kiy-buw79`'s recorded evidence; the eight-item list is context only. |
| PR-002 | MEDIUM | UNDER-SCOPE | G. Honesty / follow-up | `53kiy-buw79` Deferred "Closing `17jug-kox43`"; `run_selection_policy._BACKLOG_ACTIONS["open"]`; `production_checks.backlog_graduate_count` | Under-scope claimed every failure is fixed, but `17jug-kox43` stays `open`, is dispatched again, and can fail `BACKLOG-GRADUATE-COUNT` again if the agent again finds nothing to plan. The residual recurrence was unstated. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added a Deferred row stating the consequence, carried by `- Carrier: 17jug-kox43` (open backlog item); Scope check updated. |
| PR-003 | MEDIUM | IN-SCOPE | A. Correctness / evidence | `runner_shared.allocate_isolation_worktree` docstring; `runner_shared.integrate_stranded_lanes`; `aw lanes list` "keep: no run record" | Goal said the concurrency victims' "lanes hold correct plans that graduate on the next run". The next run does not reuse those lanes: allocation attempt-scopes a new lane when the old one holds work, and stranded-lane integration only covers the current run's state. The items are re-graduated from scratch; the old lanes are orphaned evidence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Goal corrected; Deferred row added for the two preserved lanes with `Carrier-Declined` (re-graduation loses nothing; integrating or pruning them is the maintainer's choice). |
| PR-004 | HIGH | IN-SCOPE | Repository rule `check.ipd-uncarried-obligation` | `check_engine.evaluate_durable_carrier` -> "2 obligation(s) name no durable carrier: deferred row 1, deferred row 2" (severity error) | Both Deferred rows lacked `Carrier`/`Carrier-Evidence`/`Carrier-Declined`, an error-severity finding in `aw check all`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `Carrier-Declined` with the reason to both rows. Re-run of `evaluate_durable_carrier` returns `[]`. |
| PR-005 | MEDIUM | IN-SCOPE | Release gate | AGENTS.md "Every live bug gates the next release"; `53kiy-buw79` front matter `- Blocks-Release: next`; release `60zop-sep21` `- Status: planned` | A live `Work-Kind: bug` plan without `- Blocks-Release:`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Blocks-Release: next` (resolves to `60zop-sep21`). |
| PR-006 | MEDIUM | IN-SCOPE | G. Execution contract | plan-review Step 4 execution-contract bullet; plan `## Approval and execution gate` | The gate lacked the human-approval line, OQ status, scope-as-declaration wording, the MUST-paste rule, path-scoped `aw commit` and never-push, and conditional finalize ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Gate rewritten with every element; runner retirement is named as the owner under `aw oc run`/`aw agy run`, `aw ipd finalize 89bip-zuv40` by hand. |
| PR-007 | LOW | IN-SCOPE | E. Verification strength | plan V-02 | V-02 demanded only the child's status line, not evidence that its concurrent-merge test passed, which E-02's Expected outcome requires. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-02 now also demands `75joz-pod46`'s V-03 pasted passing test output. |

### Coverage attempts (IPD-S408)

- Attempt 1: `aw ipd lint --phase review-finalize --agent` reported `IPD-S408` after the edits changed the coverage-relevant text (recorded fingerprint `28b24ac4...` stale). Ran `aw ipd coverage 89bip-zuv40`: "Orchestrator 89bip-zuv40 is ready for review." and it re-recorded `- Coverage: pass`, fingerprint `3a4f6e35...`. No checklist rows changed (rows: 2 -> 2). Re-run of `review-finalize` clean.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should the orchestrator require `17jug-kox43` to be closed for the Set to be done? | No: the bar is "every item `53kiy-buw79` reports `COMPLETE` is closed"; `17jug-kox43` is carried as an open follow-up. | Require all eight closed (contradicts the reviewed child and would force a false close); add a child to drive `72wad-nit19` to `implemented` (an agent may not set `implemented` without cited evidence, and the spec's implementation is not this Set's concern). | `53kiy-buw79` E-02/E-07 and Deferred; AGENTS.md "may NOT set `implemented` (needs cited evidence)"; spec `76hik-sih74` 3.4 per `53kiy-buw79` review PR-007. | yes |
| D-2 | Should this Set integrate the preserved lanes `aw/lane/90ziy-dej16` / `aw/lane/27heh-mit31`? | No; recorded as maintainer's choice with `Carrier-Declined`. | Add a child to integrate them (duplicates the next run's re-graduation and acts on unreviewed lane content). | `aw lanes list` "keep: no run record"; `runner_shared.integrate_stranded_lanes` scope. | yes |
