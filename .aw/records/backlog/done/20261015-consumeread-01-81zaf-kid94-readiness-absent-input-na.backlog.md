---
id: 81zaf-kid94
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/81zaf-kid94.jsonl; use `aw show 81zaf-kid94`; agents read .aw/AGENT_QUICKSTART.md -->
Maintainer decision 2026-10-15 on 24beq-bir51 OQ-03: release-review in every repo runs aw releases readiness; a gate whose producer/input is absent (docs/, host_matrix.json, workflow catalog bookkeeping, workflow.yaml packages, CHANGELOG) reports not-applicable and does not force NO-GO. In this repository all inputs exist, so every gate runs in full. Known risk accepted: a repo that deleted an input by mistake sees not-applicable rather than failure; report the N/A gates prominently. Plan 24beq-bir51 depends on this.

## Summary

release_readiness: report a gate whose input files are absent as not-applicable instead of failing, so installed release-review is usable in managed repos
