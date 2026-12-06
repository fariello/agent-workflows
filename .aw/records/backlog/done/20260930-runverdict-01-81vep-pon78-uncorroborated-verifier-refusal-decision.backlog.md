---
id: 81vep-pon78
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/81vep-pon78.jsonl; use `aw show 81vep-pon78`; agents read .aw/AGENT_QUICKSTART.md -->
FILED as the durable carrier for a decision two pending plans (`57jef-wud42` Order 08, `68cim-yop26` Order 09, both from backlog `35pox-zim82`) deliberately DO NOT make, so the question survives their execution instead of vanishing when they class `done`.

THE QUESTION. Those two plans make it computable whether a verifier's claimed `tests_run` commands are corroborated by the tool calls its own verifier-turn session log shows it made, and they RECORD and RENDER the three-state answer (`corroborated` / `uncorroborated` / `indeterminate`). Neither refuses, downgrades, or changes any disposition on it. So after both execute, a verifier that writes a plausible command string having run nothing is still recorded `verified` and its lane still integrates; the only change is that the discrepancy is now VISIBLE. Should it eventually BLOCK integration?

THE CASE AGAINST REFUSING, which is why the plans do not. The maintainer ruled twice (2026-09-08 and 2026-09-20, recorded in spec `76hik-sih74` Section 5.1 and restated with four reasons in `runner_shared`'s pre-work-suite-baseline comment block) that no programmatic gate may refuse a verdict on derived suspicion of dishonesty: "You cannot build a pre-test that detects deception ... We're mitigating sloppiness, not malice." Reason 3 of that block applies to a corroboration module verbatim: a genuinely malicious agent has write access to the file and would rewrite the gate. Separately, plan `57jef-wud42`'s F-5 measures FOUR mechanisms by which a GENUINE test run is invisible or unmatchable (subagent delegation, which emits nothing into the parent session log; `make test` indirection; command chaining; and claim truncation at 120 characters or prose wrapping), so an `uncorroborated` verdict is not yet trustworthy enough to strand a verified lane on.

THE CASE FOR. Spec `76hik-sih74` Section 5.1 already declares a verifier's self-report INADMISSIBLE as completion evidence ("an agent-authored summary or checklist without captured evidence", "a verifier's opinion") while declaring captured tool events ADMISSIBLE ("hash-bound argv-list tool events with exit codes and captured-output digests"), and Section 4.2 closes that captured tool events are admissible "because they are structured, hash-bound repository evidence, not agent narration". Refusing on a contradiction between the two arguably enforces a rule the spec already states.

WHAT WOULD MAKE IT DECIDABLE: an observed false-positive rate for `uncorroborated` over real runs. Plan `57jef-wud42`'s E-06 measures it, but `.aw/records/runs/` is gitignored and absent from every lane worktree, so a lane-executed run will produce a zero-row table and the real-corpus calibration will still be outstanding. The honest sequencing is therefore: ship the record (both plans), accumulate verdicts across real runs, then revisit this item with the observed rate in hand.

IF THE ANSWER IS YES, it is a NEW plan consuming the field `68cim-yop26` adds, and it would OWE a spec `76hik-sih74` amendment, because it changes the authority under which a verified verdict may be recorded.

## Summary

Decide whether an uncorroborated verifier turn (claimed tests_run unmatched by its own session log) should ever refuse integration
