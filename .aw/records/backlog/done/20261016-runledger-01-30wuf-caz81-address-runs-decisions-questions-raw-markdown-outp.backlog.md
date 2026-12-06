---
id: 30wuf-caz81
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30wuf-caz81.jsonl; use `aw show 30wuf-caz81`; agents read .aw/AGENT_QUICKSTART.md -->
Two measured machine-surface gaps pinned by 91nuv-mos59:

1. (F-07) `runs decisions` and `runs questions` print raw markdown projections under both `--agent` and `--json` modes instead of structured JSON envelopes or dicts. Under `--agent` and `--json`, stdout cannot be parsed by `json.loads`.

2. (F-08) `runs evidence --agent` and `runs evidence --json` emit an absolute path for the "ledger" property, e.g. `{"chain_clean": true, "ledger": "/path/to/ledger.jsonl"}`. Additionally, `runs verify-ledger` prints `Ledger: /path/to/ledger.jsonl` in human mode. These absolute paths violate clean path relative conventions (D92).

## Summary

Address runs decisions/questions raw markdown output and runs evidence/verify-ledger absolute path leaks
