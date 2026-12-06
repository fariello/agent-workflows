---
id: 48yam-hav98
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/48yam-hav98.jsonl; use `aw show 48yam-hav98`; agents read .aw/AGENT_QUICKSTART.md -->
Measured 2026-10-16 at cb349046d by plan 40zim-wub91 (OQ-01): on a fresh managed install, adding one manifest row (copy of whatnext as mycustomwf) makes gate_workflow_disposition FAIL with "manifest command 'mycustomwf' has no reviewed family assignment (silent omission)", because migration_inventory._COMMAND_FAMILY is this toolkit's own catalog. Once 24beq-bir51 runs aw releases readiness in every repo, this is a false NO-GO a managed-repo maintainer cannot clear. Not an absent input, so outside the 81zaf-kid94 not-applicable ruling. Maintainer to decide whether managed-repo custom workflows are supported and how they are dispositioned.

## Summary

release_readiness: workflow_disposition fails NO-GO in a managed repo whose index.md carries its own workflow rows (no reviewed family assignment)
