---
id: 50zuh-kip28
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/50zuh-kip28.jsonl; use `aw show 50zuh-kip28`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-10-09: one 'aw partition -t plans -n 3' produced the three parallel runs run-20261009T013333Z-334392, run-20261009T024714Z-1667714 and run-20261009T030837Z-2088618. Five orchestrators were placed in a different shard from all of their children (42dim-sih70/dirsilent shard 0 vs children shard 1; 78nug-xiw26/runwire 0 vs 1; 90pez-tac26/lifegate 0 vs 2; 60tuh-rat89/netnsfilter 0 vs 2; 34fak-xiv71/denypush 2 vs 1), and each ended fail-depend children-not-in-this-run. Cause: agent_workflows/partition.py clusters only by declared Item-Dependencies (in_selection_edges, components); an orchestrator is joined to its children by Set membership, not by an edge, and all five declare 'Item-Dependencies: none'. Second defect: partition does not check that an admitted orchestrator's unfinished children are themselves runnable, so 60tuh-rat89 was admitted while children 70koy-jic50 and 93fik-wus90 were to-review and could not execute in any shard. Required behavior: (1) an orchestrator and every unfinished child of its Set land in the SAME shard (cluster like a dependency); (2) an orchestrator whose Set has an unfinished child that is not runnable or not selectable is EXCLUDED with a stated reason rather than emitted to fail. Membership is available from runner_shared.read_set_membership.

## Summary

aw partition splits an orchestrator from its Set's children and admits orchestrators whose children cannot run, so every shard holding one ends fail-depend
