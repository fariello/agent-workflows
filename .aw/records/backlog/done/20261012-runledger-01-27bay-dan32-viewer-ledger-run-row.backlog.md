---
id: 27bay-dan32
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/27bay-dan32.jsonl; use `aw show 27bay-dan32`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-10-12 at HEAD a3084a234 in lane worktree 58viz-tuv85: with a conformant kind=run header appended at state_root(repo)/run-abcdef1234/ledger.jsonl in a scratch git repo, bare 'aw runs' printed the row 'run-abcdef1234' followed by '  0 steps: 0 steps'. run_viewer.discover_run_dirs admits every 'run-*' directory under state_root, and the viewer then renders it with the driver-run model (state.json absent). After plan 52buf-teg82 ships aw run init writing exactly there, every ledger run will appear this way. Options: classify a ledger-only directory and render it with the ledger model (run_cli already reconstructs it), or skip it in the driver viewer and point at 'aw runs status'. Not a 52buf-teg82 item because run_viewer is a separate surface with its own contract. Depends on 52buf-teg82 being executed.

## Summary

aw runs viewer lists a ledger-only run directory as a driver run with '0 steps', once aw run init (plan 52buf-teg82) creates one under the runs root
