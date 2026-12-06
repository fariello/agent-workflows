---
id: 22bih-teh29
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/22bih-teh29.jsonl; use `aw show 22bih-teh29`; agents read .aw/AGENT_QUICKSTART.md -->
Pre-release taxonomy cleanup; MUST block the release (see spec 20260817-2124-01). Three problems: (A) workflow run-artifacts (assess-*/verify/verify-execution/release-review/advise-*) at the .aw/records/ root instead of one obvious runs home; (B) duplicate prompts name (.aw/records/prompts staging vs .aw/records/docs/prompts library); (C) flatten .aw/records/docs/{research,specs,walkthroughs,roadmaps} to .aw/records/. PRE-RELEASE framing: only legacy->final migration needed, NO intermediate .aw/records/docs->final hop. Gated on the spec being approved+implemented. Surfaced by release-review run 20260817-153418; maintainer designated it a release blocker.

## Summary

RELEASE BLOCKER: clean up .aw/records/ taxonomy (run-artifacts home, dup prompts, flatten docs/) before release
