---
id: 16sar-ref44
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/16sar-ref44.jsonl; use `aw show 16sar-ref44`; agents read .aw/AGENT_QUICKSTART.md -->
SPLIT OFF from `75yuz-gig48`, which is now `done`. That item's agent-side cause is fixed (the shared execute
prompt now tells the agent to run result-bearing commands in the FOREGROUND and never to end a turn
while waiting on one). Its fix sketch had three parts; parts 2 and 3 are DRIVER-side and are recorded
here rather than closed silently, because a prompt instruction is guidance and not a guarantee: the next
agent that ends a turn early for some other reason produces the same cascade.

MEASURED, run `run-20260918T045802Z-2547360`, item `18qov-pac72` (`nobugship-01`):

    02 18qov-pac72 nobugship execute     partial              36s   <- did no work, wrote no outcome
    03 27zav-diy29 nobugship orchestrate dependency-blocked    -
    04 46qeb-guw92 nobugship execute     dependency-blocked    -
    05 11cij-qiv81 nobugship execute     dependency-blocked    -

Run outcome `BLOCKED`, 1 of 5 items executed. The turn used 36s of a 600s stall budget, exited 0, and
the host reported `status: SUCCESS`. No bound fired and none could have.

## Summary

Tell the agent its remaining turn budget, and retry a turn that provably attempted nothing instead of letting one partial block a whole Set

## CORRECTION 2026-09-22: the cause above is wrong, and the agent was not at fault

Written by plan `16dat-zez82` E-05 as a REVIEW-TIME CORRECTION of the record, not a status transition. This
item inherited its framing from `75yuz-gig48`, whose history states verbatim that "18qov-pac72 ran python3 -m
pytest as a background task and polled it with schedule", and that explanation is FALSIFIED by the
session evidence. `75yuz-gig48`'s own entries are deliberately left unmodified: it is a terminal record, and
editing it to match a later finding would destroy the provenance of what was believed when.

WHAT ACTUALLY HAPPENED. The agent issued a plain FOREGROUND command with no background parameter
(`run_command {"CommandLine":"python3 -m pytest"}`, session
`run-20260918T193638Z-2963696/sessions/02-18qov-pac72-attempt-1.jsonl` step 6). THE HOST converted it to a
background task, announced `root agent idle; waiting up to 5s for 2 background task(s)`, then
`terminating 2 background task(s) on exit`, and closed the turn `{"status":"SUCCESS","duration_seconds":
47.46}` with process exit 0. Reproduced on a second Set in a second run
(`run-20260918T190723Z-2697256/sessions/02-49bah-vox50-attempt-1.jsonl`, turn 28.2s, same two lines), so it
is systematic rather than a one-off. The agent's later `schedule`/`manage_task` polling is a SYMPTOM,
not the cause: those polls all FOLLOW the host's own idle line, which precedes them.

THE FOREGROUND PROMPT INSTRUCTION WAS PRESENT AND WAS OBEYED. `75yuz-gig48`'s shared-prompt fix ("Run every
command you need the RESULT of in the FOREGROUND and wait for it to finish") was verbatim in this
turn's prompt (`prompts/02-18qov-pac72-exec-attempt-1.md`). The MEASURED section above ended "the agent
chose to stop" until this correction removed that clause, because it is not what the evidence shows,
and no prompt wording can fix this: the host detached a command the agent had asked to run in the
foreground.

CONSEQUENCE FOR THIS ITEM. Item B (retry a turn that provably attempted nothing) is unaffected in
substance and remains correct, but its trigger is a HOST truncation rather than an agent choice, so the
signal is now recorded durably by `16dat-zez82` as `attempt["host_truncation"]` plus a `host-truncated-turn`
event, and `86cun-tej34` consumes it to decide the retry. Item A (tell the agent its remaining turn budget)
is still worth doing but would NOT have prevented the measured incident. Note the cited run directories
are gitignored and absent from a fresh clone; plan `16dat-zez82` is the in-tree provenance record for these
line forms.

## What is still missing

**A. THE AGENT IS NOT TOLD HOW MUCH TURN IT HAS LEFT.** The driver knows `stall_timeout` (600s here) and
`MAX_TURN_TIMEOUT`, and the agent knows neither. So an agent cannot decide whether a ~130-second suite
run fits before starting it; it discovers the bound by being killed. Stating the remaining budget in the
prompt is cheap and turns a guess into an arithmetic decision.

**B. A ZERO-WORK TURN IS TERMINAL WHEN IT COULD BE RETRYABLE.** `18qov-pac72` performed no E-item, wrote no
outcome file, and left a clean tree at the same HEAD it started from (`starting_head` ==
`ending_head` == `7c233993`, `git status` clean, lane holds 0 commits). That is DISTINGUISHABLE from a
turn that genuinely attempted the work and fell short, and `_reset_item_for_retry` already exists. A
`partial` that blocks three siblings should require evidence that something was attempted.

Suggested predicate for "nothing was attempted", all already recorded on the attempt: no outcome file
written, `starting_head == ending_head`, no commits on the lane branch, and a clean worktree. When all
hold, retry the item rather than marking it `partial`, bounded by the existing retry budget so a
deterministically-failing item cannot loop.

## Why the cascade itself is CORRECT and must not be "fixed"

`27zav-diy29` is an orchestrator requiring all three children `executed`, and `46qeb-guw92`/`11cij-qiv81` declare
`executed:` edges. Blocking on an unmet prerequisite is exactly right, and loosening it would dispatch a
dependent against a base lacking the commits it depends on. The defect is the TRIGGER (a turn that did
nothing being treated as a terminal attempt), never the propagation.

## Honest limit on B

A retry costs a full turn's tokens and wall time, and an item that fails identically twice has burned
two. That is why the predicate must be NARROW (provably nothing attempted) rather than "the item did not
reach executed", and why the existing retry budget must bound it. If the budget is already spent, the
current terminal `partial` is the right outcome.
