---
id: 93foq-yim52
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/93foq-yim52.jsonl; use `aw show 93foq-yim52`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED by the verifier on run run-20260924T165302Z-1635336 (verdict BLOCKED), and the refusal is CORRECT: the work is quarantined on aw/lane/17mox-xoc89 and was never merged.

WHAT THE PLAN GOT RIGHT. Inside its declared fence the implementation is sound: 'python3 -m pytest tests/test_plan_priority_required.py tests/test_work_kind.py tests/test_ipd_priority.py tests/test_ipd_templates.py' -> 52 passed, exit 0.

WHAT IT MISSED. The full suite fails: 175 failed, 8686 passed. The failures span 21 test files, of which 17mox-xoc89 declares THREE. Worst offenders: tests/test_ipd_lifecycle_cli.py (49), tests/test_finalize_scope_ownership.py (23), tests/test_receipt_requirement_digest.py (17), tests/test_finalize_exact_attribution.py (12), tests/test_begin_dirty_gate_scope.py (11), tests/test_finidem_double_finalize.py (11).

CAUSE. Making Priority and Work-Kind REQUIRED at the ready-to-execute gate invalidates shared test helpers (_ready_plan_text, _plan_text and siblings) that construct approved / pre-execution plans without those fields. Every test building a plan through those helpers now trips the new gate. This is a fixture-contract change disguised as a gate change, and the blast radius is the whole lifecycle suite rather than the three files the plan fenced.

WHY IT IS FILED RATHER THAN FIXED HERE. The fix is a judgement about the gate's reach: either (a) widen Scope-Paths to the 21 files and update every helper to emit the two fields, which is a large mechanical sweep the plan never budgeted, or (b) grandfather existing fixtures and enforce only on NEWLY authored plans, matching how the setid-length and id6 rules were introduced. Those are materially different products and the choice belongs to the maintainer.

CONSEQUENCE WHILE OPEN. planprio orchestrator 88rem-riv45 is dependency-blocked on 17mox-xoc89 and cannot retire, so the Set stays open. 17mox-xoc89 remains 'partial' with its lane preserved; its E/V bookkeeping is also unpopulated, but that is downstream of the scope decision and should not be ticked until the gate's reach is settled.

## Summary

planprio 17mox-xoc89 under-declares its scope: enforcing Priority and Work-Kind at the ready-to-execute gate breaks 175 tests across 21 undeclared test files, so the verifier correctly refused it
