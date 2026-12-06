---
id: 91seg-xak83
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/91seg-xak83.jsonl; use `aw show 91seg-xak83`; agents read .aw/AGENT_QUICKSTART.md -->
FILED AS THE CARRIER for the positional-spelling row in plan `61map-sum98` (Set `11xez-per52`), which guards the `--status` spelling of `aw specs set` and `aw specs note` but cannot reach the positional one. It is the SAME residue that executed plan `68gev-woh89` deferred for the backlog tree in its finding F-15, so this item replaces that plan's carrier pointer at `11xez-per52` with a durable owner of its own.

WHY ONE ITEM RATHER THAN ONE PER TREE: the positional spelling dispatches to the SHARED cross-tree setter `status_set.run_set_command` rather than to each tree's own `run_set`, so there is exactly one unguarded call site and it serves plans, specs, releases, prompts and backlog at once. `agent_workflows/runner_shared.py` already documents this dispatch split at length for a different reason ("THE `--status` SPELLING IS DELIBERATE AND LOAD-BEARING ... positional dispatches to `status_set.run_set_command`, which does NOT run the shared release-gate close predicate").

MEASURED FOR THE BACKLOG TREE 2026-09-28 (`68gev-woh89` F-15, driven through the real CLI in a fresh `git init` fixture): `python3 -m agent_workflows backlog set parked <id6> --message $'note\n- Blocks-Release: next'` exited **0** and wrote `- Blocks-Release: next` as a history line at zero `validate_item` drift. THE OTHER FOUR TREES ARE INFERRED FROM THE SHARED DISPATCH AND HAVE NOT BEEN DRIVEN; whoever fixes this MUST measure each tree rather than trusting the inference, and should expect the harm to be provenance forgery (a fabricated `approved ... --by-human` history record) rather than a smuggled metadata bullet, since the value lands in the history body.

WHY IT WAS DEFERRED TWICE RATHER THAN FOLDED INTO EITHER FIX: a guard in the shared setter changes behavior for five trees in one edit, and a length bound shaped for one tree would regress the others. The per-tree measurement of committed history-record messages over the 300-character `MAX_DESCRIPTIVE_LEN` bound is: specs 59/146 (40.4%), backlog 531/1483 (35.8%), plans 1549/3990 (38.8%), max 5667 characters. So the correct fix is LINE INTEGRITY ONLY (newline, carriage return, control characters; NOT length), which is the `bound_length=False` mode both shipped helpers already implement. Closing it is a cross-tree contract decision about whether the shared setter bounds a message at all, plus one uniform guard.

## Summary

The positional aw <tree> set <status> <selector> spelling writes an unvalidated --message into a record history, so a newline in it forges a workflow history record on every tree the shared setter serves
