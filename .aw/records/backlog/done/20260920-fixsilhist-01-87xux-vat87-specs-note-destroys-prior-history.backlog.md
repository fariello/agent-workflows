---
id: 87xux-vat87
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/87xux-vat87.jsonl; use `aw show 87xux-vat87`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

aw specs note destroys every prior inline Workflow history record and the sidecar it defers to does not hold them

## Confirmed sibling: `aw specs set` has the identical defect

CONFIRMED by measurement rather than left as a suspicion. `aw specs set` destroys inline history
EXACTLY as `aw specs note` does, because both route through the same `_append_history` helper.
Measured in a throwaway fixture: a spec with three inline records, after
`aw specs set <path> --status to-review --message advance`, retained ZERO of them (3 in, 0
preserved), leaving only the new transition record.

Call sites sharing the helper are `specs.py:642` and `specs.py:852` (the `set` paths) and
`specs.py:878` (the `note` path), so a single fix at `_append_history` covers all three.

THIS WIDENS THE BLAST RADIUS MATERIALLY: every spec status transition in this repository, including
the human-attested approval path, silently deletes the spec's prior amendment provenance. No status
transition was performed on any real spec while measuring; the fixture was a throwaway and has been
removed.
