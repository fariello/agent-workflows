---
id: 16tig-qep76
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/16tig-qep76.jsonl; use `aw show 16tig-qep76`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found during /plan-review of 66foj-rad46 on 2026-12-01. agent_workflows/migrations/m0001_convert.py::build_record_log classifies the Status bullet as kind 'status' and keeps only its first token (status = toks[0].lower()); the rest of the bullet, for example the parenthetical in the 7 legacy executed plans 71nat-juq34, 12jax-dum64, 48vot-viq61, 23xiz-vab98, 92pez-pah72, 26vim-weq10 and 23peg-zuy12 ('DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44) ...'), is written nowhere: a read-only probe of build_record_log on 71nat-juq34 found 'D44' in neither the events nor the body sections. A grep of .aw/records finds 34 records whose Status bullet carries text after the token. m0001_verify.verify_round_trip compares only the token, so step 6 does not notice. Spec 45xew-rij49 AC-10 requires that every legacy field value is recoverable. A likely fix mirrors the existing Date-Note body section (build_record_log keeps a date annotation as a 'Date-Note' body section and verify_round_trip checks it verbatim): keep the remainder as a 'Status-Note' body section and verify it. Not part of 66foj-rad46, whose scope is the 21 aw check meta findings.

## Summary

m0001 drops the text after the status token in legacy Status bullets (for example 'DONE (executed 2026-07-11; see DECISIONS D47)') for 34 records, losing legacy field text that spec 45xew-rij49 AC-10 requires be kept
