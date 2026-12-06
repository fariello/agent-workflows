---
id: 21hoq-far58
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/21hoq-far58.jsonl; use `aw show 21hoq-far58`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED at 283b3c92 while executing plan 95ney-jux46, which changed nothing in either file.

`tests/test_standalone_verify.py::TheAuditCannotTouchTheFinishedPlan` has two failing tests:

  * `test_a_plan_that_has_not_executed_is_refused_rather_than_audited`
  * `test_refusals_are_returned_and_never_raised`

WHY. Both call `runner_shared.plan_audit_target(REPO_ROOT, '35zuz-baj30')` and assert a refusal, on the premise that `35zuz-baj30` is a PENDING plan and so must be refused by an audit verb whose contract is 'this is finished and immutable'. That plan is now EXECUTED (`.aw/records/plans/executed/20260908-reverify-01-35zuz-baj30-...`, finalized in 548b56b3), so `plan_audit_target` correctly returns NO refusal and the assertions fail. Observed: `AssertionError: '' is not true` at tests/test_standalone_verify.py:273.

THE DEFECT IS IN THE TEST, NOT THE PRODUCT. The verb behaves correctly for a plan in the state it is actually in. The test hardcodes a LIVE plan id6 as a fixture and so has a built-in expiry date: any pending plan it names becomes wrong the moment that plan executes. `test_an_unknown_id6_is_refused_with_its_own_code` in the same class is stable precisely because `zzzzzz` can never resolve.

SUGGESTED FIX. Stop using a live plan id as the not-executed fixture: seed a pending plan in a temp records tree, or assert against a plan whose bucket the test itself controls. Naming any real pending id6 reintroduces the same expiry.

FOUND BY: plan 95ney-jux46 (unrelated change to run_cli.py's absent-ledger message). Present in the before-baseline as well as after, so not caused by that work.

## Summary

test_standalone_verify's two refusal tests assume 35zuz-baj30 is still pending, and now fail because it executed
