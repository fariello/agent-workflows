---
id: 76cug-nuw70
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/76cug-nuw70.jsonl; use `aw show 76cug-nuw70`; agents read .aw/AGENT_QUICKSTART.md -->
CONSEQUENCE, MEASURED: a non-isolated unattended turn can still be ASKED a permission it has no answerer for. Over the host log's 1,166 driver-attributable permission asks, 45 are on non-isolated turns and 24 of those 45 POSTDATE commit 8a491d4c1 (2026-09-05), the change that landed the deny posture, precisely because that posture does not apply to them. Isolated-turn asks fall 1,102 -> 19 -> 0 across the same boundary while non-isolated asks do not.

WHY IT IS STILL BOUNDED RATHER THAN FATAL: `--auto` auto-approves anything not explicitly denied, and the StallWatchdog (DEFAULT_STALL_TIMEOUT = 900.0, advanced by stdout and by stall_progress's subagent log observer) terminates a silent child. Research 45siz-sav74 measured that all 17 asks in the corpus that were followed by no further stdout at all also had no subagent progress, so the watchdog covers them. So this is RESIDUAL EXPOSURE, not a live hang: no non-isolated deadlock has been observed.

WHAT THE DECISION IS, and why it is not obvious: narrowing a non-isolated turn's permissions could REFUSE THAT TURN'S ORDINARY WORK, which is the opposite failure and a worse one, since a non-isolated turn's whole job is in the main checkout. So the options are (a) leave it, documented, which is today's state; (b) deny only `question` and not `external_directory` for a non-isolated turn, on the reasoning that an unanswerable interactive question is never legitimate while an out-of-checkout path sometimes is; (c) deny nothing and rely on the bounds, documenting that the host layer contributes nothing for this turn class, which is already antigravity's permanent posture per R4.1c. Option (b) looks most promising and is UNMEASURED: nobody has checked whether a non-isolated turn ever legitimately needs `question`.

NOT A RELEASE BLOCKER: Work-Kind is followup, not bug. Nothing is user-perceptibly broken, no deadlock has been observed on this path, and the behavior matches the approved spec. If a real non-isolated deadlock is ever observed, that observation is a bug and should be filed as one with this item as context.

## Summary

A non-isolated unattended opencode turn gets no permission deny posture, so it relies on --auto plus the stall watchdog; 24 of 45 measured non-isolated driver asks postdate the isolated-turn posture
