---
id: 69fem-pek74
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69fem-pek74.jsonl; use `aw show 69fem-pek74`; agents read .aw/AGENT_QUICKSTART.md -->
Measured in plan 18sab-pam85 (Findings F-06): render_stream.render_run_summary_table colors the BLOCKED outcome word cyan, falling into the color-selection's else-branch because no branch names BLOCKED explicitly. The code's own 98xit-miy78 E-02 comment warns that an unhandled outcome word looks deliberate while being wrong. Spec 40guz-bip54 Section 7.2 assigns stage blocked orange 208 rather than cyan.

## Summary

Give the BLOCKED outcome word its own color instead of the cyan else-branch
