---
id: gm9saf
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/gm9saf.jsonl; use `aw show gm9saf`; agents read .aw/AGENT_QUICKSTART.md -->
aw run init --agent --fields <field> emits the full unprojected record containing 'ledger' and 'run_id' rather than projecting the requested fields and preserving envelope keys. Measured by test_fields_flag_honored_mutation[run init].

## Summary

run init --agent does not honor --fields projection
