---
id: 83rez-nim45
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/83rez-nim45.jsonl; use `aw show 83rez-nim45`; agents read .aw/AGENT_QUICKSTART.md -->
Spec 94van-duw76 R1a defines the typed child-tracking row and plan 42fap-nob10 landed the rule (ipd_lint.orchestrator_row_conformance, IPD-S407). Measured 2026-09-22 while executing 42fap-nob10: ipd_authoring.build_skeleton(kind='orchestrator', ...) emits the checklist row '- [ ] E-01 TODO one observable action.' and the prose placeholder 'TODO: child IPD table (Order | File | What it does | Depends on).' where the child table goes, so a FRESHLY SCAFFOLDED orchestrator does not conform to the rule the same toolkit now enforces.

CONSEQUENCE, which is why this is filed rather than merely noted. aw ipd begin gates on the pre-execution lint (ipd_lifecycle.begin -> lint_file(checkpoint='pre-execution')). 42fap-nob10 therefore had to EXCLUDE pre-execution from _ORCH_ROW_BLOCKING_CHECKPOINTS, because including it refused every freshly scaffolded orchestrator at begin: it broke tests/test_orchestrator_retirement.py::TheHumanFacingGateIsUNCHANGED::test_the_ordinary_finalize_still_refuses_an_orchestrator, whose fixture is built from the REAL scaffold. The rule still fires at review-finalize (where R5's repair loop lives) and at pre-transition, so nothing is ungated; the gap is that begin cannot be gated while the scaffold itself violates the rule.

REMEDY: teach build_skeleton to emit a conforming orchestrator skeleton (a typed row plus a child table carrying an Id column), which is also spec 94van-duw76 OQ-01's proposed direction (render the authoring skeleton from the same grammar the rule enforces, so the instruction and the check cannot disagree). Then pre-execution can be added back to _ORCH_ROW_BLOCKING_CHECKPOINTS as a one-line change.

WHY 42fap-nob10 DID NOT DO IT: agent_workflows/ipd_authoring.py is not in that plan's - Scope-Paths:. tests/test_orchestrator_row_grammar.py::TheRuleActuallyFires::test_the_SHIPPED_SCAFFOLD_is_not_conforming_which_is_why_begin_is_not_gated pins the current state and FAILS LOUDLY when the scaffold is fixed, pointing the reader here.

## Summary

aw ipd scaffold emits a non-conforming orchestrator checklist row, so the typed-row rule cannot gate aw ipd begin
