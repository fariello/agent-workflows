---
id: 12sej-sef30
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/12sej-sef30.jsonl; use `aw show 12sej-sef30`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Post-release-1 multi-synthesizer feature moved from specification 37jip-mej96 R-45 per maintainer authorization. When invoked with `--synthesizers a,b`, `aw synth` MUST produce one alternative synthesis per named participant; one selector dispatch, or the maintainer with `aw synth decide`, then chooses exactly one. The unselected synthesis serves as a candidate-level source only for the matrix of the selected synthesis. Release 1 ships the R-45 refusal (`--synthesizers` exits 2 `deferred-feature` naming R-45; AC-64).
