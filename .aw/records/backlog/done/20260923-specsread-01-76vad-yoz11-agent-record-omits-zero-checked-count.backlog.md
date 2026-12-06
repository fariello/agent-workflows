---
id: 76vad-yoz11
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/76vad-yoz11.jsonl; use `aw show 76vad-yoz11`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-23 while executing IPD `46vec-hon61`. `result_types.py` builds the count from `self.data.get('checked') or self.data.get('total_checked')`, and a falsy `0` fails that `or`, so the emitted `aw.agent/v1` record OMITS the `checked` key ENTIRELY when the count is zero. Observed side by side: a zero-spec repo emitted `{\"schema\":\"aw.agent/v1\",...,\"outcome\":\"clean\",\"exit\":0,...,\"findings\":0,...}` with no `checked` key, while this repository emitted `\"checked\":36`. The human branch prints no count at all, so `--json` is the ONLY surface that reports it.

WHY THIS IS A DEFECT AND NOT A COSMETIC GAP: the omission lands in exactly the dangerous case. A checker that examined ZERO artifacts and reported `clean` is the failure mode `46vec-hon61` exists to prevent, and an agent consuming `--agent` cannot distinguish it from a genuinely clean tree, because the one field that would reveal it is absent precisely when it is zero. A test written against `--agent` to assert the count therefore passes VACUOUSLY, which is the same silent-success shape as the bug it would be trying to catch. `46vec-hon61`'s own tests had to be routed to `--json` to avoid this.

SCOPE WARNING, which is why `46vec-hon61` deferred it rather than fixing it in passing: that expression is shared by EVERY command emitting a count, so changing its falsy-`0` semantics is a cross-cutting output-contract change with its own blast radius (every consumer that currently sees no key would begin seeing `0`). It needs its own plan, an audit of the emitting commands, and contract-test coverage asserting `0` is emitted as `0` rather than dropped. The narrow fix is an explicit `is not None` test instead of `or`.

## Summary

The --agent record omits the checked count at ZERO, hiding the exact case a validated-nothing verdict occurs
