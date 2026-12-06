---
id: 50dub-few63
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/50dub-few63.jsonl; use `aw show 50dub-few63`; agents read .aw/AGENT_QUICKSTART.md -->
FOUND 2026-09-25 renaming specs 76hik-sih74 and 10naf-vim64 (d6b2fa00). artifact_core.SCAN_ROOTS lists plans, specs, research, walkthroughs, roadmaps, prompt-library, backlog and releases but NOT .aw/records/reviews/, so 9 tracked review records kept the old spec names and had to be fixed by hand. tests/ is not scanned either (no test cited these two specs, so no harm this time).

TWO FURTHER DEFECTS IN THE SAME REWRITE, both measured on that rename:
1. The legacy-prefix stem rewrite turns a SHORT handle (e.g. spec `20260826-0718-01`) into the full new stem (`20260826-76hik-sih74-01-76hik-sih74-aw-run-...-verify.spec`), which reads as a broken filename. Two occurrences (backlog 32yuv-juv94, plan 13qud-bej32) were hand-restored. A short handle should map to the new short handle (`20260826-76hik-sih74-01`).
2. A quoted command transcript ('--- would rename A -> B ---') inside an executed plan is rewritten like any citation, falsifying what the command printed. Two occurrences (plans 88div-fin86, 35gic-teh45) were hand-restored in d6b2fa00/084689ef.

Fix direction: add .aw/records/reviews to SCAN_ROOTS (check why it was omitted first); map legacy short handles to the new short handle; leave text inside fenced code blocks and quoted transcripts alone, as the permalink masking in artifact_refs already does for pinned links.

## Summary

aw rename never rewrites citations under .aw/records/reviews/ or tests/, so renaming a cited artifact leaves tracked reviews and test fixtures pointing at a file that no longer exists
