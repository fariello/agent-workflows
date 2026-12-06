---
id: 84dih-ben43
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/84dih-ben43.jsonl; use `aw show 84dih-ben43`; agents read .aw/AGENT_QUICKSTART.md -->
Across all aw subparsers and subcommands (such as aw set, aw partition, aw specs, etc.), optional flags (such as --dir, -y, -m, -s, -t) placed between or after positional arguments cause standard argparse to halt positional argument consumption and fail with unrecognized arguments. The CLI argument parsing should support options anywhere among positional arguments regardless of ordering across all subcommands.

## Summary

Allow options anywhere among positional arguments across all aw commands
