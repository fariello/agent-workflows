---
id: a4tjxc
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/a4tjxc.jsonl; use `aw show a4tjxc`; agents read .aw/AGENT_QUICKSTART.md -->
tests/conformance_matrix.py EXEMPTION_REGISTRY carries eight runs leaves (decisions, evidence, next, questions, resume, show, status, verify-ledger) as reason_kind not_runnable with the reason 'Requires an on-disk hash-chained ledger.jsonl file which is not present in the workspace.' and MUTATION_EXEMPTION_REGISTRY carries run start/record/cancel/finalize as arg_fixture_needed. Once plan v47z9u ships aw run init, a harness fixture can create a real ledger, so those exemptions stop being true for the ledger readers and could become live scenario rows. Out of v47z9u's scope because it is a test-harness redesign (fixture lifecycle in the conformance harness and its session template), not ledger creation. Depends on v47z9u being executed.

## Summary

Make the eight ledger-reading runs leaves live conformance rows once aw run init (plan v47z9u) can create a ledger fixture
