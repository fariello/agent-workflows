---
id: 73pac-tuf15
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/73pac-tuf15.jsonl; use `aw show 73pac-tuf15`; agents read .aw/AGENT_QUICKSTART.md -->

# Kiro review sweep session isolation

## Question and scope

Backlog item `39dam-gud72` records a live Kiro review sweep in which the first review completed and later attempts reported a missing session. Its comparison logs are not tracked and were not available for this investigation. This finding tests one possible cause with the repository's offline fake host; it does not establish why the live run failed.

## Observed behavior

The shared review sweep in `agent_workflows/runner_shared.py` carries one session across review items in the same worktree. The Kiro runner's `_lane_kiro_paths` chooses its isolated `KIRO_HOME` using the current item ID. The fake Kiro host in `tests/fake_kiro_cli.py` stores sessions in `KIRO_HOME`.

An isolated experiment used a temporary Git repository, a qualified fake Kiro host, and two `run_kiro_turn` calls. Both calls used the same worktree and run. The second call supplied the first call's session ID and a different review item ID. The output was:

```text
first review exit: 0
second review exit: 1
second review classification: run_error
second review error: Unknown session kiro-ses-0001
session reused: True
```

This reproduces the session failure under the fake host because the second item uses a different isolated home. The experiment did not exercise the full multi-review queue, unavailable-session recovery, or a live Kiro installation. It does not establish where the live Kiro version stores its sessions.

## Implications

The plan for `39dam-gud72` should test the full review queue and preserve isolation while aligning the session's storage with its actual ownership. An unavailable session must not silently drop independent reviews. A fresh session does not preserve earlier context, so any recovery must report the loss and avoid claiming continuity. Verify the original live cause only if the retained comparison evidence or a controlled live reproduction becomes available.
