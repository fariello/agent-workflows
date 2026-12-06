---
id: 82wef-weh32
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/82wef-weh32.jsonl; use `aw show 82wef-weh32`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw install wizard writes to disk mid-interview and mishandles abort, leaving a partial .aw/ on ctrl-c or decline, reporting a false 'nothing changed', accepting a nonexistent companion, and leaving uninstall blind to the partial footprint (fixed by awinstallfix-01)

## Detail (moved verbatim out of the Summary field 2026-09-03)

This item carried its whole description in `- Summary:` at 306 characters against the 300-character
bound (`attention_contract.MAX_DESCRIPTIVE_LEN`), which is why `aw backlog check` reported
`backlog.summary-unsafe`. Original text, preserved unchanged:

> aw install wizard writes to disk mid-interview and mishandles abort: partial .aw/ left on ctrl-c or
> final decline, false 'nothing changed', nonexistent companion silently accepted, uninstall blind to
> partial footprint, final install defaults No (spec 20260809-99seb-had82-01 conformance; fixed by
> awinstallfix-01)

Two facts the shortened Summary drops: the sixth defect, that the final install prompt DEFAULTED TO NO;
and the authority, that this was a conformance gap against spec `20260809-99seb-had82-01`
(`aw-project-layout-storage-wizard-and-state`). Both are recorded here so the shortening cost nothing.
