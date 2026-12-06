---
id: 92hib-ter51
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/92hib-ter51.jsonl; use `aw show 92hib-ter51`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 10 candidate production keys for agent_workflows/run_packet.py (396 exclusive lines): StepPacket.to_dict, StepOutcomeEnvelope.to_dict, _compute_packet_digest, BoundRequirement.to_dict, StepPacket.to_json, ... (10 keys).

Details in Set findings doc 73zom-mat56 ## Rollup mutation results and ## Rollup mutation totals.
Reach class and verdict: all 10 keys are unreached at baseline HEAD (reach class unreached, final verdict unguarded-unreached).
Deleted test files to mine: test_host_runner.py, test_run_packet_gates.py at 19313eed^ (see 66sat-soq82 ## Derived properties).
Remedy: restore behavioral test coverage for run_packet.

## Summary

Restore behavioral test coverage for run_packet
