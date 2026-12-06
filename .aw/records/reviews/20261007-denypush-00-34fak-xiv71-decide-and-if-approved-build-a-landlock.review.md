---
subject: 34fak-xiv71
subject_type: ipd
ref: 20261007-denypush-00
---
<!-- aw-managed: review metadata lives in .aw/records/meta/34fak-xiv71.jsonl; use aw show 34fak-xiv71; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 34fak-xiv71

## Round 1

Reviewed in lane `review-sweep-run-20261007T165339Z-456282` at HEAD `0fffb48f8`. The plan was committed and byte-identical to the sealed lane input rev-2 (sha256 `e1d439bc...7fecb`), so no snapshot was needed. `- Kind: orchestrator`. `aw ipd lint --phase author` was conforming. A prior review round exists (2026-09-30, `.aw/records/reviews/20260930-denypush-00-...review.md`); this is a re-review after two coverage round trips.

Re-measured at this HEAD:
- `83mez-zus27` is in `executed/`, `Status: executed`, with V-items `Result: pass`.
- Spec `76hik-sih74`: `grep -c "deny push-capable"` = 2 (5.2 bullet at the requirement list; 6.1 limit 4 "No-push and hook guarantees require control of execution"). 5.2 carries the `83mez-zus27` "MEASURED FEASIBILITY AND BOUNDS" paragraph, which calls the credential half "strictly bounded rather than complete" (environment-carried tokens not withheld; hardened mode opt-in and Linux-only).
- `host_sandbox_profile.ACTION_CLASSES == (ACTION_READ_ONLY,)`. `len(run_evidence.RUN_FINDING_CODES) == 12`, no PUSH code. `supports_deny_push`, `CAP_DENY_PUSH` and `supports_deny_tcp_port` are absent from `agent_workflows/`. `DenyPushRemovedTests` is present.
- Backlog: `23geg-reg69` is `open`. `20jof-pid94` is `graduated` (graduated by `31key-dip44`, which is in `not-executed/` after REJECT - NEEDS REPLAN). `30qiw-baw41` is `open` (reopened 2026-10-06 by the coverage return).
- `aw host capabilities opencode`: 0 refused, no deny row.
- `96wur-yiy40` OQ-01 is `resolved` (keep `supports_deny_tcp_port`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | G executability / evidence | child table row 01 path `.aw/records/plans/pending/20260929-denypush-01-83mez-zus27-...`; actual `.aw/records/plans/executed/...` | Child 01's path in the table was stale: `83mez-zus27` has executed and moved. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Row path points at `executed/`. |
| PR-002 | MEDIUM | IN-SCOPE | Honest documentation | Completion criterion 2 and child row 01: "the credential half of its bullet is already shipped in hardened mode"; spec 5.2 "protection is strictly bounded rather than complete" | The orchestrator overclaimed the credential half, contradicting the shipped spec amendment. That is the very overclaim this Set audits for. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Both sites now say BOUNDED, naming the env-credential and opt-in limits. |
| PR-003 | MEDIUM | IN-SCOPE | G ownership / coverage | Completion criteria all read "[Owner: 83mez-zus27, 96wur-yiy40 and 88sij-xay22, each in its own V-items; 88sij-xay22 last]" | A blanket owner on every criterion named no performing item, so a criterion such as `ACTION_CLASSES` had no specific checker. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Each criterion names its owning child E/V items (88sij-xay22 E-01..E-04 sub-checks, 96wur-yiy40 E-02/E-03/E-07, 83mez-zus27). |
| PR-004 | MEDIUM | IN-SCOPE | E evidence feasibility | V-03 "measured at review, `30qiw-baw41` is ALREADY `graduated`"; gate "`20jof-pid94` (verified `open`)" | Both status claims are false today (`30qiw-baw41` open, `20jof-pid94` graduated by a rejected plan). The V-03 guidance rested on a stale premise. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-03 now says not to use `30qiw-baw41` status as evidence and to state `20jof-pid94`'s status. The gate records the `31key-dip44` rejection and how to reopen. |
| PR-005 | LOW | IN-SCOPE | Consistency | Cross-IPD "Order 02's OQ-01 leaves the exact spelling open"; `96wur-yiy40` OQ-01 `Status: resolved` | The name question was resolved at review, so the claim was stale. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Reworded to RESOLVED, with `20jof-pid94` still available. |
| PR-006 | LOW | UNDER-SCOPE | G execution contract | gate "Move each child to `.aw/records/plans/executed/`" | The gate had no scope fence or conditional runner/executor finalize ownership, and its wording invites a hand move. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Full execution contract added: scope fence, honesty rule, commit/never-push, conditional finalize, no hand `git mv`. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Should `20jof-pid94` be reopened from `graduated` as part of this review? | No; record the drift in the plan and leave the backlog transition to the maintainer | Reopen via `aw backlog set` (outside the review's plans-only remit) | plan-review "Review plans only"; `31key-dip44` workflow history "rejected at review" | yes |
