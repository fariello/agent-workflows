---
id: 12hor-boh54
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/12hor-boh54.jsonl; use `aw show 12hor-boh54`; agents read .aw/AGENT_QUICKSTART.md -->
DEFERRED FROM PLAN 57sap-tav20 OQ-03, which closes the ADJACENT defect (a present-but-unparseable - Date: value escaping aw ipd lint) and deliberately does not reach this one.

THE GAP. Nothing compares a plan's FILENAME date against the plan's own - Date: metadata, so the two can disagree indefinitely with no finding. Measured at authoring: a plan whose filename says 20260101 while nothing else does passes 'aw check plans' with rc 0 and no date finding. The corpus contains exactly one such file today, '.aw/records/plans/executed/20260101-instsafe-07-26zov-tad66-clean-delta-and-tracking-modes-design-spec.ipd.md', whose real date is 20260723 (repairing that one record is 24bug-tuy54; this item is about DETECTING the class).

WHY IT IS A SEPARATE RULE, not a widening of 57sap-tav20's check. Its subject is a DISAGREEMENT between two sources that are each individually well-formed, whereas 57sap-tav20's subject is a single value that cannot be parsed at all. They have different false-positive profiles, which is the whole difficulty.

THE DESIGN QUESTION A HUMAN MUST SETTLE FIRST, and the reason this is filed 'followup' rather than 'bug': a naive equality rule would MISFIRE on legitimate records. Spec 'agents-artifact-organization' Section 4.2 defines the leading YYYYMMDD as 'the SET's canonical date, shared by all members', so a regroup may legitimately give a member a different leading date from its own - Date:. Measured over the live corpus by plan 26kec-mix28: 31 of 589 clustered Sets already carry members with differing leading dates. So the rule needs a stated exemption for set-canonical dates (or must be scoped to a single-member Set, or must be advisory only), and whether it should exist at all is undecided.

WHAT WOULD MAKE IT A BUG: a measurement showing a disagreement that is NOT explained by set-canonical grouping and that a consumer acts on. 57sap-tav20's F-03 enumerates the five date consumers; all read front matter, so a wrong FILENAME date is currently cosmetic plus self-perpetuating (26kec-mix28 F-13) rather than load-bearing. That is why this is a followup and carries no release gate.

## Summary

No checker reports a plan whose filename date disagrees with its own - Date: metadata, so a wrong filename date is silent even after the value itself is validated
