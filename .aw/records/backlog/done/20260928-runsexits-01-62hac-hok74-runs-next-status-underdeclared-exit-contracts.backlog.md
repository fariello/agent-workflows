---
id: 62hac-hok74
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/62hac-hok74.jsonl; use `aw show 62hac-hok74`; agents read .aw/AGENT_QUICKSTART.md -->
Measured at plan review of 18kik-cut36 (2026-09-28) by driving all three sibling verbs over identical fixtures.

THE MATRIX, observed through the real CLI:

  next     {clean: 3, absent: 2, notaledger: 7, seqgap: 5}
  resume   {clean: 0, absent: 2, notaledger: 7, seqgap: 5}
  status   {clean: 1, absent: 2, notaledger: 7, seqgap: 5}

Declared today: `runs next` = (0, 3); `runs status` = (0, 1, 3, 5).

So `runs next` omits reachable 2, 5 and 7, and `runs status` omits reachable 2 and 7. Both under-declare; NEITHER is misclassified (both are already `command_class="read"`), which is why plan 18kik-cut36 fenced them out: it corrects the one leaf backlog item 42qup-vod67 reported.

WHY THIS IS A SEPARATE ITEM RATHER THAN A WIDENING OF 18kik-cut36. The reachability evidence is per-leaf and ASYMMETRIC: exit 3 IS reachable on `runs next` (a step-less run exits 3, measured) while it is UNREACHABLE on `runs resume` (see item 70bah-cuy93), so a single diff would both remove and retain the same code, which a reviewer cannot check quickly. And `runs status` declares 1 while `resume` does not, so its `required_scenarios` already includes `domain_failure` and widening its contract has a different coverage consequence.

SUGGESTED FIX: measure each leaf's own reachability matrix, then widen `next` to include 2, 5, 7 and `status` to include 2, 7. Retain 3 on `next` (reachable) and re-measure whether 3 is genuinely reachable on `status`. Add a per-leaf test in the shape of `tests/test_run_cli_declarations.py` (created by 18kik-cut36) rather than reviving the deleted conformance harness.

NOTE THE NEIGHBOUR: pending plan 90ceh-zer47 (set 72cim-got30) moves `runs show|evidence|verify-ledger` from exit 2 to exit 5 on a corrupt ledger. It does not touch next/status/resume, but whoever executes THIS item should re-measure rather than trust this matrix if 90ceh-zer47 has landed.

CARRIER FOR: plan 18kik-cut36's OQ-02 and its second Deferred row.

## Summary

runs next and runs status under-declare their exit contracts: reachable codes 2, 5 and 7 are missing
