---
id: 82kik-nej39
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/82kik-nej39.jsonl; use `aw show 82kik-nej39`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

When a HostLabels descriptor declares a single argv token (for example KIRO_HOST_LABELS with argv_tokens=('kiro',)), runner_shared.resolve_cli_host and execute_item_core check len(argv_tokens) > 1 and fall back to host_labels.id ('kiro_runipd') instead of argv_tokens[0] ('kiro'). As a result, capability detection and RUN-HOST-CAPABILITY recovery messages receive the driver id rather than the CLI noun unless host_sandbox_profile normalizes it. Update resolve_cli_host and execute_item_core to use argv_tokens[-1] (which yields 'opencode' for ('oc', 'opencode'), 'antigravity' for ('agy', 'antigravity'), and 'kiro' for ('kiro',)).
