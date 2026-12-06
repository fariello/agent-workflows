---
subject: 43ruc-vep99
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/43ruc-vep99.jsonl; use aw show 43ruc-vep99; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: plan 43ruc-vep99

## Round 1

Reviewed at lane HEAD `e643abfd5`. The plan was committed and unchanged, so no pre-review snapshot was needed. `aw ipd lint --phase author --agent` was clean and `aw ipd coverage 43ruc-vep99` was ready before revision.

Re-measured at review:
- Children `12def-koc97`, `51jag-ted34` and `49niw-reb52` are all `to-review` in `pending/`. Their `Item-Dependencies` are `none`, then `executed:12def-koc97`, then `executed:51jag-ted34`, which matches the table. All three carry `From-Backlog: 45rag-fuf93` and `Blocks-Release: next`. No child's `Scope-Paths` names a `.spec.md`.
- Plan `53fuh-wus22` is in `executed/` (`- Status: executed`), not pending.
- Backlog `56zuv-gan11` is `done`. Open backlog `32qum-fat48` (`Blocks-Release: next`) carries "aw index --agent emits bare human text instead of an aw.agent/v1 record on its write path".
- Backlog `45rag-fuf93` is `- Status: open`. Its 2026-10-06 history says "re-run graduation to complete the handoff".
- `aw index all --json` still exits 1, which is consistent with the Deferred row.
- `49niw-reb52` V-04 covers strict parseability, the human-surface removal, the manifest `Change`, the commit path-set, the two index verbs and the headline `plans` commands. The no-double-emit count for `aw research mv` lives in `51jag-ted34` V-05(a). Byte-equality composition is spread across `12def-koc97` V-02(d)/V-03(d), `51jag-ted34` E-06(f) and `49niw-reb52` V-01(b)/V-02(c). The doc-diff check is `51jag-ted34` V-01(a).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|----|----------|-------|------|----------|---------|------------------|----------|------------|
| PR-001 | MEDIUM | IN-SCOPE | G. Orchestrator ownership | Cross-IPD preamble "Each check below is performed by Order 03 `49niw-reb52` ... as part of its V-04"; `49niw-reb52` V-04 (a)-(g) | Several cross-IPD checks (research-mv single emit, byte-equality composition, doc diff, research commit path-set) are not in `49niw-reb52` V-04, so the stated single owner is false and a reader could treat them as parent-owned work. | all Low | FIXED | Each bullet now names its real owning child V-item. |
| PR-002 | LOW | IN-SCOPE | C. Evidence currency | Cross-IPD bullet and gate say "pending plan `53fuh-wus22` ... approved"; `53fuh-wus22` is in `executed/` | The shared-file hazard was presented as concurrent, but the change is already on the base. | all Low | FIXED | Both mentions now record that `53fuh-wus22` is executed and part of the base. |
| PR-003 | LOW | IN-SCOPE | G. Carrier accuracy | Deferred `index` row and OQ-02 cite "open item `56zuv-gan11`"; `56zuv-gan11` `Status: done`; `32qum-fat48` open | The declined-carrier rationale relied on an item that is now closed. The real carrier for `index`'s payload defect is `32qum-fat48`. | all Low | FIXED | `32qum-fat48` is now cited as the carrier, and `56zuv-gan11` is marked done. |
| PR-004 | LOW | IN-SCOPE | G. Lifecycle / provenance | Goal: "closed by the runner's normal backlog close"; `45rag-fuf93` `Status: open` | The plan did not record that the coverage demotion reopened `45rag-fuf93`. | all Low | FIXED | Added a state note that re-graduation is a backlog-tier act outside this Set. |
| PR-005 | LOW | UNDER-SCOPE | G. Execution contract | Approval gate | The scope-fence declaration wording was missing. | all Low | FIXED | Added. |

### Coverage repair log (`IPD-S408`)
- Attempt 1: after the PR-001 edits, `aw ipd coverage --no-commit 43ruc-vep99` reported `coverage-fail`: "uncovered obligation: Confirm no `.spec.md` file is in any child's `- Scope-Paths:`". Change made: the spec bullet was restated as a re-measured authored fact enforced by the finalize scope gate, with the doc check owned by `51jag-ted34` V-01(a).
- Attempt 2: `aw ipd coverage --no-commit 43ruc-vep99` reported "Orchestrator 43ruc-vep99 is ready for review." `review-finalize` was clean.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|----|----------|--------|-------------------------|-------|------------|
| D-1 | Keep V-02(b)/V-03(b)'s live re-derivations on the parent? | Keep | Replace with quotations of child evidence | Both are duplicated by child checks (`51jag-ted34` E-06(a)/(e), `49niw-reb52` V-04(e)), so no work exists only on the parent; under a hand execution they are a cheap independent re-check, and under runner retirement nothing is lost | yes |
| D-2 | Is the `index`/`archive` exclusion still correctly carried? | Yes, via `32qum-fat48` for `index`; `archive` declares no machine flag | File a new carrier | `32qum-fat48` summary and `Blocks-Release: next`; plan OQ-02 | yes |
