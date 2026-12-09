---
id: 79dow-qek56
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/79dow-qek56.jsonl; use `aw show 79dow-qek56`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

`agent_workflows/status_set.py::_retry_command` duplicates the target status as both a positional token and a `--status` flag when refusing a flag-spelling `aw specs set` or `aw backlog set` command, so re-executing the emitted retry command fails.

## Observed behavior

When a caller runs the flag spelling without `--yes` in machine mode, for example `aw specs set sp0010 --status to-review --message m --json`, `agent_workflows/specs.py::run_set` prepends `status` to `cmd_args` (`["to-review", "sp0010"]`) while `args.status` stays `"to-review"`. `agent_workflows/status_set.py::_retry_command` then emits both `raw_args` (`to-review sp0010`) and `--status to-review` from `_RETRY_FLAG_ALLOWLIST`:

```text
aw specs set to-review sp0010 --message m --status to-review --yes
```

Re-executing that emitted command exits `2` with `No specs artifact matched 'to-review'.`, because `specs.run_set` sees `--status to-review` and treats the positional `to-review` token as an artifact selector. `agent_workflows/backlog.py::run_set` constructs `cmd_args` in the same way.

## Expected behavior

`_retry_command` must emit one runnable spelling (either positional `<status> <selector>` without `--status`, or `<selector> --status <status>` without duplicating `<status>` in `raw_args`) so re-executing `next_actions[0]["command"]` exits `0`.
