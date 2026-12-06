---
id: 40cor-cor54
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/40cor-cor54.jsonl; use `aw show 40cor-cor54`; agents read .aw/AGENT_QUICKSTART.md -->
Filed by /plan-review of plan 24hez-kag40 (backlog 81kig-noq73). That plan restores ONLY the delegation and host-independence properties and defers the rest of the 2703 lines that 19313eed deleted from tests/test_runner_backlog_close.py: shutdown reporting, signal-handler safety, SIGINT/SIGTERM exit codes, the child-kill escalation path, and the committed-tree integrity self-check. Its deferred row named 71yur-set87 as the carrier, but 71yur-set87 is done and its census plan 25dux-baz13 treated this file as already OWNED by 81kig-noq73, so it filed nothing for it. The residual was therefore owned by no one, and this item carries it. ALSO OWNS the sibling dangling-guard claims in runner_shared.py that cite deleted guards for the re-homed host-neutral block: 'which is what tests/test_runner_layering.py now freezes' and tests/test_runner_shared.py::ReHomedHostNeutralNameTests, neither of which exists. THE WORK: recover the file from 19313eed^, list the behavioral properties it asserted, check each against live coverage, and mutation-test any that look unguarded; and correct the two stale runner_shared.py claims. Restore behavioral outcomes only. Code, AST and text pins stay deleted per GUIDING_PRINCIPLES P16 and the 71yur-set87 maintainer ruling.

## Summary

Triage the behavioral coverage tests/test_runner_backlog_close.py held beyond the delegation guard (shutdown report, signal safety, exit codes, child kill)
