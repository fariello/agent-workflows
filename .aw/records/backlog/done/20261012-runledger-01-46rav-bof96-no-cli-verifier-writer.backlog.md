---
id: 46rav-bof96
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/46rav-bof96.jsonl; use `aw show 46rav-bof96`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-10-12 at HEAD a3084a234 in lane worktree 58viz-tuv85: with a hand-appended kind=run header at <runs-root>/run-abcdef1234/ledger.jsonl, 'aw run start ... --step S-01 --workflow wf.json' exits 0 and 'aw run record ... --state performed' exits 0, but 'aw runs verify-ledger' reports Completion Predicates UNSATISFIED with 'no frozen requirements defined', and 'runs status' exits 1. run_evidence.evaluate_completion needs a requirement_set record and a verifier_decision per requirement; RunEngine.record_verifier_decision exists but run_cli has no leaf that calls it, and nothing in run_cli writes a requirement_set (run_freeze.requirement_set_record builds one but mints M-NN ids that do not match a workflow's R-NN ids). Plan 52buf-teg82 deliberately stops at the header record (the item's stated minimum). Depends on 52buf-teg82 being executed. Not filed as bug: no operator path reaches this today, so there is no user-perceptible failure until 52buf-teg82 ships.

## Summary

No CLI writer of requirement_set or verifier_decision records exists, so aw run finalize can never reach complete on an operator-created ledger
