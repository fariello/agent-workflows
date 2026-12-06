---
subject: 72pid-ras65
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/72pid-ras65.jsonl; use aw show 72pid-ras65; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 72pid-ras65

## Round 1

Reviewed in an isolated review lane after the `79yej-qug83` review commit `d2e525084`. The plan was committed and unchanged, so no pre-review snapshot was taken. The plan is an orchestrator (first `- Kind:` bullet). `aw ipd lint --phase author --agent`: `clean`, zero findings (no `IPD-S407`). `aw ipd coverage 72pid-ras65`: "Orchestrator 72pid-ras65 is ready for review." (no `IPD-S408` findings; no repair loop needed).

Verified:
- Child table matches the three children on disk: `79yej-qug83` (Order 1), `52fan-cit98` (Order 2), `90kex-pep28` (Order 3), each `- Set: rbswitch`, `- From-Backlog: 70kik-fez56`, `- Blocks-Release: next`, matching this plan's gate.
- Depends-on column matches each child's `- Item-Dependencies:` exactly (`executed:52nov-rew44`; `executed:79yej-qug83, executed:71zaw-voj12`; `executed:52fan-cit98, executed:79yor-yub53`).
- Completion criteria and cross-IPD owners resolve: `52fan-cit98` E-05 case (8) is the mode-blocking journal test; `52fan-cit98` V-01 demands the `records_root_switch` call in `plan_records_root_switch`; `90kex-pep28` V-05 demands `make test-all`.
- OQ-01 evidence: `21waf-jic34` Deferred lists "A `--records-backend` change on an installed repo that keeps the config placement ... distinct root cause" with `Carrier: 70kik-fez56`.
- E-items are orchestration only (confirm each child executed); `aw find plans 79yej-qug83` currently prints the `pending/` path, so V-01 is correctly pending.
- Gate carries an execution contract with conditional runner/by-hand finalize ownership and no hand `git mv`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | LOW | IN-SCOPE | Cross-plan consistency | `.aw/records/reviews/20261016-rbswitch-01-79yej-qug83-refuse-a-records-root-switch-at-every-install-entry-point-an.review.md` PR-001; this plan "Companion records backends (a second git repository is involved); they keep refusing." | After the `79yej-qug83` review count-gated the companion refusal (a companion change with nothing to orphan is a plain policy update), the orchestrator's unconditional "they keep refusing" overstated the Set's behavior. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Deferred bullet reworded: a companion records move refuses whenever the current root holds records and proceeds only when nothing would be orphaned; carrier `70woz-cij24` unchanged. |

`aw ipd lint --phase review-finalize --agent` after revisions: `clean`. `aw ipd coverage 72pid-ras65` after revisions: ready for review.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Keep the Set separate from `cfgreloc`? | Yes, as the plan's OQ-01 decided. | Add children to `cfgreloc` (rejected: reopens six approved plans and `21waf-jic34` already defers `70kik-fez56` as a distinct root cause). | `21waf-jic34` Deferred `Carrier: 70kik-fez56`; cross-Set `Item-Dependencies` re-checked at dispatch. | yes |
