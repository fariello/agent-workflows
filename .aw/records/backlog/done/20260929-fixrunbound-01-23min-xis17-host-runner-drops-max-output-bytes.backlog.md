---
id: 23min-xis17
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/23min-xis17.jsonl; use `aw show 23min-xis17`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-29 while authoring the plan graduating backlog 73net-miq96, at lane HEAD a5b36500.

`host_runner.TaskPacket` carries a `max_output_bytes` field, and `host_runner.run_worker_process` NEVER
FORWARDS IT to `run_evidence.capture_command`, which takes a `max_output_bytes=` keyword. So the bound a
caller declares on the packet has NO EFFECT.

MEASUREMENT: a packet with `max_output_bytes=100` running `python3 -c "print('A'*50000)"` returns a
`RawWorkerResult` whose `len(stdout)` is 50001, not 100.

WHY IT IS A BUG AND NOT A CHORE: the field exists precisely to bound what a worker's output can cost
downstream (that text is redacted, classified and can reach a durable record), so an unenforced bound is a
silently broken safety control rather than a tidiness issue. It is filed SEPARATELY from 73net-miq96 because it is
a distinct defect at a different call site: 73net-miq96 is about the output text being ABSENT, this is about the
output BOUND being ignored. Fixing it means deciding whether the packet default (None) should stay unbounded,
which is a scope decision 73net-miq96 does not own.

## Summary

run_worker_process silently ignores TaskPacket.max_output_bytes, so a worker's output bound is unenforced
