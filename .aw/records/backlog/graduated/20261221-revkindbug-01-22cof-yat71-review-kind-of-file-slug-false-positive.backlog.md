---
id: 22cof-yat71
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/22cof-yat71.jsonl; use `aw show 22cof-yat71`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

agent_workflows/artifact_meta.py::review_kind_of_file classifies a review file as refinement whenever the substring 'refinement' appears anywhere in its path ('refinement' in p). This false-positives on any plan whose descriptive slug contains the English word 'refinement' (for example 20261219-awsynth-08-32fir-xak20-add-aw-synth-refinement-loops-unit-splitting-and-assembly-an.review.md), causing review_findings._attestation_review_kinds and aw review / aw ipd set reviewed to reject a valid gate review with ipd-review-missing-attestation ('every review record naming 32fir-xak20 is a REFINEMENT review'). Observed blocking Set awsynth (32fir-xak20 and its four dependents) in run-20261221T073158Z-1916288. Fix review_kind_of_file and callers so review kind reads logged review events from artifact metadata when present and falls back to explicit refinement markers (such as spec-refinement or dedicated refinement kind facets/paths) rather than matching arbitrary slug words, with behavioral regression tests.
