---
id: gct15n
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/gct15n.jsonl; use `aw show gct15n`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Integrate Kiro profiles commands analytics and documentation

## Goal

Expose the qualified Kiro driver as a first-class `aw` runner through profiles, commands, host reports, run observability, completion, and accurate documentation.

## Detailed Implementation Checklist (TODO)

- [ ] E-02 Register Kiro in `runner_profiles.py` and `run_dispatch.py`, including the explicit `--model`, `--agent`, `--effort`, and verification-default contract.
  - Depends on: none
  - Expected outcome: A Kiro profile resolves only to the Kiro driver and host-neutral dispatch preserves the frozen launch identity.
  - Execution state: pending
- [ ] E-03 Register the Kiro CLI namespace, aliases, review and integration routes, command declarations, and shell completion without duplicating the Kiro driver parser.
  - Depends on: E-02
  - Expected outcome: `aw kiro run`, `aw kiro review`, and `aw run as <kiro-profile>` reach the Kiro driver with the same forwarding behavior as existing hosts.
  - Execution state: pending
- [ ] E-04 Extend analytics, dashboards, run viewing, stopping, monitoring, commit attribution, and host-capability reporting for `kiro_runipd`.
  - Depends on: E-03
  - Expected outcome: A recorded Kiro run is attributed to Kiro rather than unknown by every supported reader.
  - Execution state: pending
- [ ] E-05 Update user documentation and behavioral integration tests for profiles, commands, completions, host reports, and run analytics.
  - Depends on: E-04
  - Expected outcome: The public runner surface describes only qualified Kiro behavior and all third-host guard tests pass.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `RunnerSpec` makes validation default and supported launch fields explicit per host.
- `cli.py` forwards host-runner arguments before normal parsing so host flags do not drift.
- `tests/test_hostdedup_third_host.py` requires every real `HostLabels` entry to route through analytics and viewer consumers.

## Findings

Kiro is absent from `RUNNER_REGISTRY`, host dispatch, default host capability reporting, command completion, and analytics generation maps. Existing Kiro adapter and model discovery support do not make it a runner.

## Proposed changes (ordered, validatable)

1. Add the Kiro runner-profile and dispatch entries after the shared profile foundations are available.
2. Add thin CLI routing and completion that delegate to `kiro_runipd.build_parser()`.
3. Add observability and attribution entries for `kiro_runipd`.
4. Update runner documentation and test the complete operator surface.

## Deferred / out of scope (with reason)

- Kiro model discovery changes are excluded unless the existing `oc_models.py` Kiro probe fails the new profile tests.
  - Carrier-Declined: discovery already has Kiro support and should not be changed without evidence.
- Kiro CLI 2.x compatibility remains excluded.
  - Carrier-Declined: this Set implements the V3-only contract.

## Scope check

- Over-scope: no new queue behavior or containment policy.
- Under-scope: none. Every public and reader-facing third-host registration is included.

## Required tests / validation

- Runner profile and dispatch tests, CLI forwarding tests, completion tests, host-dedup tests, dashboard/viewer/analytics tests, and documentation checks.
- `python3 -m pytest`, `make test-all`, `aw attention --check --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `docs/runner-profiles.md`, `docs/host-adapters.md`, the README runner section, and the changelog. Update `pplqzh` if public behavior differs from the specified contract.

## Open questions

### OQ-01: How does Kiro map `--effort` into runner profiles?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Add a distinct per-host effort field only if existing profile foundations cannot represent it without treating effort as an OpenCode variant. The implementation must preserve Kiro's exact `--effort` spelling and test frozen profile replay.

## Validation and cross-check (verify before reporting done)
- [ ] V-02 validates E-02
  - Required evidence: Paste profile, CLI, observability, completion, and documentation validation output for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste profile, CLI, observability, completion, and documentation validation output for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste profile, CLI, observability, completion, and documentation validation output for the matching execution item.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste profile, CLI, observability, completion, and documentation validation output for the matching execution item.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Public registration, attribution, and user documentation must agree in one release.

Execute after child `j3qvfz` and the pending dispatch foundations `m7jcis` and `xocj8i` are executed. Scope fence: do not expand scope casually; justify required changes outside the declared paths at finalize. Commit only scoped changes with `aw commit gct15n -- <paths>`. Do not push. Outside a managed runner lane, finalize only through `aw ipd finalize gct15n --actor <agent/model> --message <summary> --apply` after every validation item passes.
