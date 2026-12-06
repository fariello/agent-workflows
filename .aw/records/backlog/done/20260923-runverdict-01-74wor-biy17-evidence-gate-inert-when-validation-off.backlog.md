---
id: 74wor-biy17
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/74wor-biy17.jsonl; use `aw show 74wor-biy17`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED while executing plan `14sos-qoq82` (runverdict Order 05), by calling the real `runner_shared.integration_is_earned` rather than reasoning about it.

WHAT IS WRONG. `14sos-qoq82` makes a VERIFIED verdict with no test activity record as `unverified`, which correctly refuses integration on the validation-ON path. But the validation-OFF branch of `integration_is_earned` NEVER READS `verify_disp` at all, so the new refusal is inert there:

    validate=True,  verify_disp='unverified', suite=None      -> earned=False signal=verifier-declined
    validate=False, verify_disp='unverified', suite=PASSING   -> earned=True  signal=driver-run-suite

WHY IT MATTERS. `runner_profiles.RUNNER_REGISTRY['oc'].validate_default` is False while `['agy']` is True, so on OC'S SHIPPED DEFAULT an item whose verification showed no evidence still integrates on the suite signal. The guarantee holds on agy's default and on oc only under `--validate`.

WHY IT WAS NOT FIXED IN `14sos-qoq82`. It is arguably CORRECT as it stands: when validation is off no verifier ran, so there is no verdict to honor and the driver-run suite is the intended trust signal. Changing it would widen that plan into the integration gate, which its own scope fence forbids. `14sos-qoq82` therefore claims no guarantee broader than measured (in-tree comment at the gate, plus `IntegrationInteractionTests::test_validation_off_ignores_the_verdict_entirely`, whose docstring states it pins the TRUE behavior and not the desirable one).

THE REAL QUESTION FOR A HUMAN, which is why this is `followup` and not `bug`: should an item whose verifier PRODUCED an outcome that failed the evidence check be treated differently from an item where NO verifier ran at all? Today both are invisible to the validation-OFF branch. A defensible fix is to refuse when a verification was ATTEMPTED and failed its evidence check, while leaving the no-verifier-ran case on the suite signal. That distinction is already available in state: `verify_evidence_absent` is set only in the first case.

NOT A DEFECT INTRODUCED BY `14sos-qoq82`: this is pre-existing behavior of `integration_is_earned` (plan F-17 measured it at review and it reproduced at execution unchanged).

## Summary

The verifier-evidence gate has no effect when validation is OFF, which is oc's shipped default
