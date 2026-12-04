---
id: rgyb50
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/rgyb50.jsonl; use `aw show rgyb50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extract the host-neutral queue-driver adapter seam

## Goal

Create the smallest shared adapter seam that lets a third queue host use the existing lifecycle and integration engine without copying host-neutral runner logic.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 Define a typed host-turn binding in `runner_shared.py` for launch, event parsing, session extraction, host labels, and host-specific launch options.
  - Depends on: none
  - Expected outcome: Queue orchestration receives explicit host callbacks and never imports a host driver.
  - Execution state: pending
- [ ] E-03 Refactor the OpenCode and Antigravity drivers to supply the binding while preserving their argv, parser, lifecycle, retry, stop, review, audit, and integration behavior.
  - Depends on: E-02
  - Expected outcome: Existing hosts retain their observable command behavior and record their own host identity.
  - Execution state: pending
- [ ] E-04 Add behavior tests for binding injection, host-label attribution, queue dispatch, and driver independence.
  - Depends on: E-03
  - Expected outcome: A third host can use the shared queue core without a third fork of the orchestration loop.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `runner_shared.py` must not import `oc_runipd.py` or `agy_runipd.py`.
- The current drivers already share lifecycle, worktree, integration, retry, and report primitives but still own queue dispatch and turn launch.
- `tests/test_hostdedup_third_host.py` proves a `HostLabels` descriptor alone cannot execute an item.

## Findings

A new Kiro module that copies `execute_item` and `run_queue` would add a third divergent driver. A broad rewrite is unnecessary. The seam must only move host-neutral queue control flow and accept host-specific callbacks.

## Proposed changes (ordered, validatable)

1. Define the injected binding and shared queue entry points.
2. Route existing OpenCode and Antigravity drivers through those entry points.
3. Preserve public parser and host module APIs with thin wrappers.
4. Add behavioral parity tests before Kiro consumes the seam.

## Deferred / out of scope (with reason)

- Changing Kiro-specific argv or permissions is owned by `j3qvfz`.
  - Carrier: j3qvfz
- Rewriting unrelated one-shot host runners is excluded.
  - Carrier-Declined: this set only needs the queue-driver seam.

## Scope check

- Over-scope: no new user-facing command.
- Under-scope: none. Existing host parity coverage and the shared seam are both included.

## Required tests / validation

- Focused runner-shared, OpenCode, Antigravity, host-dedup, stop, and integration tests.
- `python3 -m pytest` and `python3 -m mypy` on changed runner modules.
- `aw sanitize --agent`.

## Spec / documentation sync

Amend `pplqzh` only if the delivered seam differs from the contract. No user documentation changes are required for an internal refactor.

## Open questions

### OQ-01: Must existing drivers adopt the seam before Kiro ships?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. The seam is not accepted until both existing drivers exercise it, because otherwise the new abstraction has no behavioral parity evidence and Kiro would create a third implementation path.

## Validation and cross-check (verify before reporting done)
- [ ] V-02 validates E-02
  - Required evidence: Paste focused existing-host parity test output and the shared-driver dispatch results.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste focused existing-host parity test output and the shared-driver dispatch results.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste focused existing-host parity test output and the shared-driver dispatch results.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The shared queue seam is one bounded refactor with existing-host regression coverage.

Execute after child `ay3ya8` has qualified the Kiro contract. Scope fence: do not expand scope casually; justify required changes outside the declared paths at finalize. Commit only scoped changes with `aw commit rgyb50 -- <paths>`. Do not push. Outside a managed runner lane, finalize only through `aw ipd finalize rgyb50 --actor <agent/model> --message <summary> --apply` after every validation item passes.
