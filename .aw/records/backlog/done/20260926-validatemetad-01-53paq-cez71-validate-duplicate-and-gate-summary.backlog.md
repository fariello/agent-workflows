---
id: 53paq-cez71
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/53paq-cez71.jsonl; use `aw show 53paq-cez71`; agents read .aw/AGENT_QUICKSTART.md -->
Carrier for plan 96yiw-non64 deferred row 4 (review PR-002/PR-003). validate_item returns [] for a duplicated metadata bullet and for a Gate-Summary on a non-blocked item (96yiw-non64 F-7, F-8), so neither is caught anywhere. 96yiw-non64 makes its own renderer never produce them; the validator rules belong here. The live tree carried none of these shapes when filed.

## Summary

validate_item: flag duplicate metadata bullets and a Gate-Summary on a non-blocked backlog item
