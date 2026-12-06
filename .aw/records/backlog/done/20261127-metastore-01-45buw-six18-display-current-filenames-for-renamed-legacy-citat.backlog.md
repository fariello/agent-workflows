---
id: 45buw-six18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/45buw-six18.jsonl; use `aw show 45buw-six18`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Spec 45xew-rij49 AC-41 case 4 and OQ-28 require that every raw imported history line citing an old legacy-timestamp filename is recovered byte for byte and that `aw show --history` displays it with the current clustered filename. Plan `90pak-fox29` E-02 deferred this display mapping to `71xug-hej68`, and `71xug-hej68` deferred it to `45mih-hop53`, but neither `agent_workflows/meta_cli.py` (`render_history_human` / `show_history`), `agent_workflows/artifact_meta.py` (`history`), nor `.aw/system/cutover/metastore-code.cutover.patch` implements the display resolution. Implement current-name annotation in `aw show --history` (using `artifact_paths` / rename mappings) and add behavioral tests so AC-41 case 4 passes on migrated repositories.

## Summary

Display current filenames for renamed legacy citations in aw show --history (spec 45xew-rij49 AC-41 case 4)
