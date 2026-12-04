---
id: wt8vnk
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/wt8vnk.jsonl; use `aw show wt8vnk`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Deliver the Kiro CLI V3 runner

## Goal

Coordinate the Kiro CLI V3 runner Set so capability qualification, the shared queue seam, the Kiro driver, and public integration complete in a safe dependency order.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 CONFIRM ay3ya8 REACHED executed
  - Depends on: none
  - Expected outcome: A Kiro runner cannot be approved from static adapter metadata or the local V2 installation alone.
  - Execution state: pending
- [ ] E-03 CONFIRM rgyb50 REACHED executed
  - Depends on: E-02
  - Expected outcome: Kiro does not create a third queue-orchestration fork.
  - Execution state: pending
- [ ] E-04 CONFIRM j3qvfz REACHED executed
  - Depends on: E-03
  - Expected outcome: Public Kiro dispatch is not available before its execution and safety behavior is tested.
  - Execution state: pending
- [ ] E-05 CONFIRM gct15n REACHED executed
  - Depends on: E-04
  - Expected outcome: The operator surface and observability records identify the completed Kiro host.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | Purpose | Depends on |
|---|---|---|---|---|
| 01 | `ay3ya8` | `20261204-kirorunner-01-ay3ya8-qualify-the-kiro-cli-v3-host-contract-and-capability-probes.ipd.md` | Qualifies V3 capability, stream, permissions, and spec contract. | none |
| 02 | `rgyb50` | `20261204-kirorunner-02-rgyb50-extract-the-host-neutral-queue-driver-adapter-seam.ipd.md` | Extracts shared queue-driver bindings. | 01 |
| 03 | `j3qvfz` | `20261204-kirorunner-03-j3qvfz-implement-the-kiro-cli-v3-queue-driver-and-lane-containment.ipd.md` | Adds Kiro execution, verification, and containment. | 01, 02 |
| 04 | `gct15n` | `20261204-kirorunner-04-gct15n-integrate-kiro-profiles-commands-analytics-and-documentation.ipd.md` | Registers public, profile, analytics, and documentation surfaces. | 03 |

## Completion criteria (the whole Set is done only when)

- The Kiro V3 capability contract is supported only by current probe evidence. Owner: `ay3ya8`.
- Existing host behavior remains covered by the shared queue seam. Owner: `rgyb50`.
- Kiro execution and verification use isolated lanes and fail closed on terminal or permission failures. Owner: `j3qvfz`.
- Every operator and observability surface identifies `kiro_runipd` consistently. Owner: `gct15n`.

## Cross-IPD validation

- The fake Kiro CLI qualification fixture used by `ay3ya8` must drive the Kiro queue tests in `j3qvfz`. Owner: `j3qvfz`.
- The Kiro profile argv accepted by `gct15n` must match the launch parser implemented by `j3qvfz`. Owner: `gct15n`.
- The analytics identity added by `gct15n` must resolve `KIRO_HOST_LABELS` added by `j3qvfz`. Owner: `gct15n`.

## Deferred / out of scope (with reason)

- Kiro CLI 2.x support, cloud sessions, and Kiro subagent orchestration.
  - Carrier-Declined: the approved scope is local Kiro CLI V3 queue execution only.

## Scope check

- Over-scope: this orchestrator owns no implementation work.
- Under-scope: every delivery obligation is assigned to a child row.

## Required tests / validation

Child `gct15n` runs the whole-Set suite, host capability report, observability tests, and leak scan after all children land.

## Open questions

### OQ-01: Are all Set obligations assigned to children?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The completion and cross-IPD checks name `ay3ya8`, `rgyb50`, `j3qvfz`, or `gct15n`; the parent contains coordination only.

## Validation and cross-check (verify before reporting the Set complete)
- [ ] V-02 validates E-02
  - Required evidence: Paste the focused command output named in Required tests, including test names, exit code, and the final passed summary.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste the focused command output named in Required tests, including test names, exit code, and the final passed summary.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste the focused command output named in Required tests, including test names, exit code, and the final passed summary.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: TODO falsifiable evidence.
  - Observed evidence:
  - Result: pending



## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage wt8vnk` records that every parent obligation is child-covered. Scope fence: do not expand scope casually; justify required changes outside the declared paths at finalize. Commit only scoped changes with `aw commit wt8vnk -- <paths>`. Do not push. The runner retires this orchestrator only after all children are executed.
