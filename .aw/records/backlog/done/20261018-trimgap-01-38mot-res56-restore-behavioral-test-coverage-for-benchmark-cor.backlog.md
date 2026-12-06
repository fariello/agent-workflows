---
id: 38mot-res56
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/38mot-res56.jsonl; use `aw show 38mot-res56`; agents read .aw/AGENT_QUICKSTART.md -->
Carries 2 candidate production keys for agent_workflows/benchmark_corpus.py with remedy shape 'restore behavioral coverage'.

Details in Set findings doc 30kar-dus97 ## Probe queue, ## Budget probe results, and ## Filing plan.

Keys covered:
- SeededTask.workspace_seed_path (verdict: unguarded, operator: return-none, control: tests/test_benchmark_corpus.py)
- load_corpus (verdict: unguarded, operator: return-none, control: tests/test_benchmark_corpus.py)

Deleted test files to mine: the queue's control files (tests/test_benchmark_corpus.py) plus 66sat-soq82 ## Derived properties; source 19313eed^.
Remedy: restore behavioral coverage.
Carried from 38fow-qok99 via plan 78jog-hoz87.

## Summary

Restore behavioral test coverage for benchmark_corpus
