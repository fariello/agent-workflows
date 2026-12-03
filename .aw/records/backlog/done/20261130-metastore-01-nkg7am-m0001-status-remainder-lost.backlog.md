- Id: nkg7am
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: m0001 drops the text after the status token in legacy Status bullets (for example 'DONE (executed 2026-07-11; see DECISIONS D47)') for 34 records, losing legacy field text that spec 4sd62s AC-10 requires be kept
- Short-Description: m0001 drops the text after the status token in legacy Status bullets (for example 'DONE (executed 2026-07-11; see DECISIONS D47)') for 34 records, losing legacy field text that spec 4sd62s AC-10 requires be kept
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-03 done (aw backlog): closed by aw agy run: IPD 4kxuec executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261202-metastore-350-4kxuec-preserve-legacy-status-bullet-remainder-as-status-note-body.ipd.md); evidence .aw/records/plans/executed/20261202-metastore-350-4kxuec-preserve-legacy-status-bullet-remainder-as-status-note-body.ipd.md
- 2026-12-03 graduated (aw set): Graduated to metastore Order 350 (4kxuec)
- 2026-12-01 created (aw backlog): m0001 drops the text after the status token in legacy Status bullets (for example 'DONE (executed 2026-07-11; see DECISIONS D47)') for 34 records, losing legacy field text that spec 4sd62s AC-10 requires be kept

Found during /plan-review of n8c11t on 2026-12-01. agent_workflows/migrations/m0001_convert.py::build_record_log classifies the Status bullet as kind 'status' and keeps only its first token (status = toks[0].lower()); the rest of the bullet, for example the parenthetical in the 7 legacy executed plans qhh6mb, px86eh, 4025ak, scowgo, 5by84z, g3wg0d and o7ilfm ('DONE (approved + plan-reviewed twice + executed 2026-07-06; see DECISIONS D44) ...'), is written nowhere: a read-only probe of build_record_log on qhh6mb found 'D44' in neither the events nor the body sections. A grep of .aw/records finds 34 records whose Status bullet carries text after the token. m0001_verify.verify_round_trip compares only the token, so step 6 does not notice. Spec 4sd62s AC-10 requires that every legacy field value is recoverable. A likely fix mirrors the existing Date-Note body section (build_record_log keeps a date annotation as a 'Date-Note' body section and verify_round_trip checks it verbatim): keep the remainder as a 'Status-Note' body section and verify it. Not part of n8c11t, whose scope is the 21 aw check meta findings.
