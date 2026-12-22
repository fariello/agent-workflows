---
id: 69vah-qum94
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/69vah-qum94.jsonl; use `aw show 69vah-qum94`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Empirical history audit while authoring plan 39dom-dos82 (for backlog 32xud-wab29) found that agent_workflows/engine.py::RETIRED_RESEARCH_README_HASHES is missing two historical hashes of .aw/system/workflows/templates/agents-docs-research-README.md: f3dc0c407c8852af4e0abc6f4f936c66d82b802e762e80131d9cffa13cb8c377 (commit 5079765c0) and 8fe74769b9d4e48aafc8736039111fd64619c7c9eb5ac3d6167da30288e0a0cb (commit 1ddfb7f91). Backfill those omitted hashes and extend the fast core-tier retired README hash guard to cover the sibling top-level constants (RETIRED_RECORDS_ROOT_README_HASHES, RETIRED_AW_RECORDS_ROOT_README_HASHES, RETIRED_RESEARCH_README_HASHES, RETIRED_SPECS_README_HASHES, and RETIRED_COMMS_README_HASHES where applicable).
