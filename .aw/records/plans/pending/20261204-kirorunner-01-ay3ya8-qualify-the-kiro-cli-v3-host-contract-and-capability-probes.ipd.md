---
id: ay3ya8
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/ay3ya8.jsonl; use `aw show ay3ya8`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Qualify the Kiro CLI V3 host contract and capability probes

## Goal

Establish the Kiro CLI V3 contract that the queue driver may trust. The driver must refuse an unqualified host rather than infer support from installed files or an adapter row.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 Define Kiro V3 version, headless, stream, session, permission, and sandbox capability probes in `host_capability_registry.py`, `host_sandbox_profile.py`, `host_adapters.py`, `host_cmd.py`, and `host_matrix.json`.
  - Depends on: none
  - Expected outcome: Kiro is reported as unsupported or unverified until its V3 contract has current positive and fail-closed negative evidence.
  - Execution state: pending
- [ ] E-03 Add a fake `kiro-cli` fixture and behavioral tests that exercise version detection, stream JSON argv, `--resume-id`, terminal error classification, and the unsupported V2 path without making a paid host call.
  - Depends on: E-02
  - Expected outcome: Tests prove the Kiro probe observes real driver argv and refuses unknown or incomplete contracts.
  - Execution state: pending
- [ ] E-04 Complete and review spec `pplqzh` with the qualification evidence, supported-version decision, authentication policy, and capability definitions.
  - Depends on: E-03
  - Expected outcome: The spec records the V3-only boundary and the qualification evidence before Kiro execution code is approved.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `HostCapabilityRegistry` treats unproven and expired evidence as unverified.
- `host_sandbox_profile.detect_host_capabilities` uses executed probes, not host-name assertions.
- `host_matrix.json` currently supplies Kiro with `--dir`, which the observed local Kiro 2.21 help does not support.

## Findings

Research `ne7vef` records that the available local Kiro is 2.21.0 while the requested contract requires V3. Official Kiro documentation describes `--v3`, `--no-interactive`, `--output-format stream-json`, `--resume-id`, and optional `--sandbox`.

## Proposed changes (ordered, validatable)

1. Add the Kiro V3 capability vocabulary and live probe recipe.
2. Correct Kiro command templates to use subprocess `cwd` instead of an unproven directory flag.
3. Add fake-host fixtures and behavior tests.
4. Update `pplqzh` with the evidence and acceptance criteria.

## Deferred / out of scope (with reason)

- Implementing `aw kiro run` is owned by child `j3qvfz`.
  - Carrier: j3qvfz
- Supporting Kiro CLI 2.x is excluded because its V3 stream and containment contract is not qualified.
  - Carrier-Declined: the maintainer selected a V3-only runner.

## Scope check

- Over-scope: no production queue-driver implementation.
- Under-scope: none. The qualification and evidence needed before production dispatch are included.

## Required tests / validation

- Focused host-capability and sandbox-profile tests using the fake Kiro CLI.
- `python3 -m pytest`.
- `aw host capabilities kiro --agent` and `aw check all --agent`.

## Spec / documentation sync

Update spec `pplqzh` in the same change because this child defines the implementation contract. Update `docs/host-adapters.md` only after a current live probe can truthfully advertise Kiro support.

## Open questions

### OQ-01: What is the supported Kiro CLI V3 version floor?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The first release uses a capability floor, not a numeric version floor. It requires a CLI that passes the recorded V3 flag, stream, session, permission, and sandbox probes. The capability report names the observed version, and an unsupported version remains refused.

## Validation and cross-check (verify before reporting done)
- [ ] V-02 validates E-02
  - Required evidence: Paste fake-Kiro capability test output and the capability report, including the observed unsupported and qualified outcomes.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste fake-Kiro capability test output and the capability report, including the observed unsupported and qualified outcomes.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste fake-Kiro capability test output and the capability report, including the observed unsupported and qualified outcomes.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: This child owns qualification only.

Execute only after `pplqzh` is approved and the blocking version-floor question is resolved. Scope fence: do not expand scope casually; justify required changes outside the declared paths at finalize. Commit only this plan's scoped changes with `aw commit ay3ya8 -- <paths>`. Do not push. Outside a managed runner lane, finalize only through `aw ipd finalize ay3ya8 --actor <agent/model> --message <summary> --apply` after every validation item passes.
