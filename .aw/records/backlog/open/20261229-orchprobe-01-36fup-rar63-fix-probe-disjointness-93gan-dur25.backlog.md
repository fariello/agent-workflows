---
id: 36fup-rar63
status: open
---
<!-- aw-managed: metadata lives in .aw/records/meta/36fup-rar63.jsonl; use `aw show 36fup-rar63`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus.test_corpus_group_c_identity_and_disjointness fails on main (AssertionError: 1 != 0 on shared_cells_over_25 across 155 orchestrators) because pending orchestrator 93gan-dur25 (.aw/records/plans/pending/20261229-findcodes-00-93gan-dur25-coordinate-set-findcodes-bind-or-retire-finding-codes-and-re.ipd.md, authored in Set findcodes) repeats its 44-character Depends on table cell ('executed:29huc-saj30, executed:49qed-zoz47' in backticks) verbatim inside its Cross-IPD validation section. Resolve either by excluding dependency-reference table cells from the prose-duplication heuristic in tests/test_orchestrator_probe_payload.py::TestProbePayloadLiveCorpus.test_corpus_group_c_identity_and_disjointness (if repeating dependency tokens in Cross-IPD validation is valid) or by rewording Cross-IPD validation in 93gan-dur25. Discovered during Set testeff6 Order 07 (50kiw-pah77) make test-all verification.
