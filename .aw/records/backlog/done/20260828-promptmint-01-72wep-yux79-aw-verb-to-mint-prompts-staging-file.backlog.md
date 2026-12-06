---
id: 72wep-yux79
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/72wep-yux79.jsonl; use `aw show 72wep-yux79`; agents read .aw/AGENT_QUICKSTART.md -->
GAP: There is no 'aw' verb that creates a conforming file in the operational prompt STAGING lane .aw/records/prompts/pending/. 'aw research new' creates a durable research DOCUMENT under .aw/records/research/ (the results home, research grammar with <id6>), which is a DIFFERENT home (see .aw/records/prompts/README.md, 'the prompt -> results convention'). The staging lane wants YYYYMMDD-HHMM-NN-<slug>.prompt.md with a leading '<!-- aw-prompt: Kind: research | Status: pending | ... -->' metadata comment (see .aw/system/workflows/research-prompt/research-prompt.md Step 3-4 and .aw/records/prompts/README.md naming).

IMPACT: The /aw research producer workflow (research-prompt.md) instructs the agent to HAND-NAME the file and HAND-WRITE the front-matter/metadata, which violates the house rule 'use aw verbs to create conforming artifacts; do not hand-name or hand-maintain files'. Every research-prompt run currently creates an untooled artifact.

DESIRED: an 'aw' verb (candidate: 'aw prompt new --kind research --slug ... [--targets ... --concerns ... --status pending]') that (a) computes the YYYYMMDD-HHMM-NN sequence for the minute, (b) writes the leading aw-prompt HTML-comment metadata line, (c) lands the file in .aw/records/prompts/pending/ with Status: pending, (d) is dry-run by default with --apply (mirroring 'aw backlog new'/'aw research new'), and (e) does NOT auto-stage/commit. Consider whether this unifies under 'aw research' or is its own 'aw prompt' noun (the two homes are deliberately distinct per the prompts README). Update research-prompt.md Step 4 to call the verb instead of hand-writing.

OPEN DESIGN QUESTION (resolve during execution, not an external gate): the verb naming and home - a standalone 'aw prompt new' noun vs. extending 'aw research' - given the two prompt homes (.aw/records/prompts/ staging vs .aw/records/research/ results) are deliberately distinct per the prompts README.

DISCOVERED: while running /aw research to produce a research prompt about a user-extensible workflow-step mechanism; there was no aw verb to tool the staged-prompt file creation.

## Summary

Add an aw verb to mint a conforming prompts/ staging-lane file (YYYYMMDD-HHMM-NN-<slug>.prompt.md + aw-prompt metadata) so the /aw research producer workflow does not hand-name/hand-write staged prompt files
