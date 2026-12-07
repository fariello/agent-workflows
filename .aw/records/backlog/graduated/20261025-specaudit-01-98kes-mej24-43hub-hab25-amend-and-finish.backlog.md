---
id: 98kes-mej24
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/98kes-mej24.jsonl; use `aw show 98kes-mej24`; agents read .aw/AGENT_QUICKSTART.md -->
Audit 2026-10-25 at HEAD 5db4791c1. Drift: A-12 and Section 6 say a populated role map routes no model; false for verify (resolve() returns verify_with from roles.verify, provenance role-map, and oc_runipd.py ~1885 launches the verifier on it). Section 4.5 says the verdict store does not exist; coverage_record.py now provides it, and R-7 holds in practice (fingerprint is content-only, model recorded) but has no test for retention across a preference change. Open: R-6b (model unavailable at launch: warn, fall back, record; no code, plan 96fub-git25 declined A-8) and R-8 (schema bump to 3 with the first consumer; SCHEMA_VERSION is still 2, and docs/runner-profiles.md never mentions roles). OC-only; set_role has no CLI caller.

## Summary

Amend spec 43hub-hab25: verify role already routes a model, verdict store exists; finish R-6b and R-8
