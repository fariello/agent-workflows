---
id: j3qvfz
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/j3qvfz.jsonl; use `aw show j3qvfz`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Implement the Kiro CLI V3 queue driver and lane containment

## Goal

Implement a Kiro CLI V3 queue driver that uses the qualified host contract and shared queue seam to execute, review, verify, recover, and integrate isolated IPD lanes safely.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 Add `KIRO_HOST_LABELS` and `kiro_runipd.py` with parser, initialization, queue binding, review, execute, verification, recovery, stop, integration, and audit entry points.
  - Depends on: none
  - Expected outcome: `aw kiro run` owns a distinct Kiro driver identity and uses the same lifecycle and integration paths as the existing hosts.
  - Execution state: pending
- [ ] E-03 Implement `run_kiro_turn` with a list argv, V3 headless JSON Lines, process `cwd`, stream event classification, session extraction, watchdog progress, and terminal failure handling.
  - Depends on: E-02
  - Expected outcome: A Kiro worker or verifier cannot report completion from only exit zero, missing output, or a terminal Kiro error event.
  - Execution state: pending
- [ ] E-04 Add lane-specific Kiro permissions, custom-agent configuration, `KIRO_HOME` handling, sandbox checks, secret redaction, and cross-worktree session refusal.
  - Depends on: E-03
  - Expected outcome: The runner fails closed for missing required auth, permission, or sandbox capability and never stores credentials in durable run artifacts.
  - Execution state: pending
- [ ] E-05 Add end-to-end fake-Kiro queue tests for isolated execution, fresh verification, error exits, stalls, retries, recovery, and integration.
  - Depends on: E-04
  - Expected outcome: Kiro reaches the same observable lifecycle outcomes as the existing queue hosts without a live paid call.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Isolated turns must not carry a session into another worktree. OpenCode and Antigravity already enforce this rule.
- `host_runner.py` uses argv lists, `shell=False`, bounded timeouts, and evidence redaction. Kiro must preserve this posture.
- `lane_containment.py` owns lane-policy and missing-input behavior. The Kiro driver must consume it rather than duplicate it.

## Findings

Kiro sessions are directory-scoped and one process may hold a session. Kiro headless mode denies operations that need approval. Kiro V3 provides JSON Lines but a terminal `runError` must be parsed independently of process status.

## Proposed changes (ordered, validatable)

1. Add host labels and the Kiro queue module on the shared binding.
2. Add Kiro argv and event parsing with fail-closed terminal classification.
3. Add restricted agent configuration and lane-local state handling.
4. Cover queue behavior through fake-binary end-to-end tests.

## Deferred / out of scope (with reason)

- User-facing profile, command, analytics, and documentation integration is owned by `gct15n`.
  - Carrier: gct15n
- Kiro cloud sessions and Kiro subagent orchestration are excluded.
  - Carrier-Declined: this driver executes local isolated worktree lanes only.

## Scope check

- Over-scope: no profile schema or general CLI dispatch changes.
- Under-scope: none. The driver, isolation, and verification paths are included.

## Required tests / validation

- New fake-Kiro driver tests, existing host parity tests, lane-containment tests, and runner lifecycle tests.
- `python3 -m pytest`, `make test-all`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `pplqzh` if the discovered Kiro V3 event shape or containment behavior changes its stated contract. Product documentation belongs to `gct15n`.

## Open questions

### OQ-01: Does the first release isolate `KIRO_HOME`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The driver uses a per-lane `KIRO_HOME` only when `KIRO_API_KEY` is present and the qualification proves the V3 launch authenticates through that environment. Otherwise it refuses before dispatch. It never silently inherits shared session state as a fallback.

## Validation and cross-check (verify before reporting done)
- [ ] V-02 validates E-02
  - Required evidence: Paste fake-Kiro end-to-end queue output and the redaction and containment assertions for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste fake-Kiro end-to-end queue output and the redaction and containment assertions for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste fake-Kiro end-to-end queue output and the redaction and containment assertions for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste fake-Kiro end-to-end queue output and the redaction and containment assertions for the matching execution item.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The driver and its security boundary must land together to avoid an executable unsecured host.

Execute only after children `ay3ya8` and `rgyb50` are executed and the blocking `KIRO_HOME` decision is resolved. Scope fence: do not expand scope casually; justify required changes outside the declared paths at finalize. Commit only scoped changes with `aw commit j3qvfz -- <paths>`. Do not push. Outside a managed runner lane, finalize only through `aw ipd finalize j3qvfz --actor <agent/model> --message <summary> --apply` after every validation item passes.
