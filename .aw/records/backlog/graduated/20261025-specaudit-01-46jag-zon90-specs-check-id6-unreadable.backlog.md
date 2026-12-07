---
id: 46jag-zon90
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/46jag-zon90.jsonl; use `aw show 46jag-zon90`; agents read .aw/AGENT_QUICKSTART.md -->
At HEAD 5db4791c1, 'aw specs check 62zek-fof27' (and 50wuq-buw14, 52zoy-zeg35, 76hik-sih74, 72wad-nit19) reports attention.unreadable: cannot read/decode spec, while the same specs pass when checked by full path. Other spec verbs accept an id6. Either resolve the id6 selector or refuse with a clear 'expected a path' usage error. User-perceptible: a false error on a valid spec.

## Summary

aw specs check <id6> falsely reports attention.unreadable; it only accepts a file path
