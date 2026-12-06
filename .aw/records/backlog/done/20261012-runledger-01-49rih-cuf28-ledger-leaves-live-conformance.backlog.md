---
id: 49rih-cuf28
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/49rih-cuf28.jsonl; use `aw show 49rih-cuf28`; agents read .aw/AGENT_QUICKSTART.md -->
tests/conformance_matrix.py EXEMPTION_REGISTRY carries eight runs leaves (decisions, evidence, next, questions, resume, show, status, verify-ledger) as reason_kind not_runnable with the reason 'Requires an on-disk hash-chained ledger.jsonl file which is not present in the workspace.' and MUTATION_EXEMPTION_REGISTRY carries run start/record/cancel/finalize as arg_fixture_needed. Once plan 52buf-teg82 ships aw run init, a harness fixture can create a real ledger, so those exemptions stop being true for the ledger readers and could become live scenario rows. Out of 52buf-teg82's scope because it is a test-harness redesign (fixture lifecycle in the conformance harness and its session template), not ledger creation. Depends on 52buf-teg82 being executed.

## Summary

Make the eight ledger-reading runs leaves live conformance rows once aw run init (plan 52buf-teg82) can create a ledger fixture
