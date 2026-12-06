---
id: 54viv-fis99
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/54viv-fis99.jsonl; use `aw show 54viv-fis99`; agents read .aw/AGENT_QUICKSTART.md -->
Needed to measure the plan-review redesign (spec 34var-nim29 Section 13) and to make review cost visible. The full request, with the facts measured on 2026-10-17 (1,311 OpenCode review attempts, 16.05B tokens, 98.8 percent cache reads, $10,528), is prompt 45yew-zom72 at .aw/records/prompts/pending/20261018-revsteps-02-45yew-zom72-runs-analyze-review-cost.prompt.md. Done when every question in that prompt's Section 3 is answerable with an aw runs query command, or its missing data is listed.

## Summary

aw runs analyze: break review cost down by token type, steps, context, session reuse, tool use, run commit and label, model, and redo counts
