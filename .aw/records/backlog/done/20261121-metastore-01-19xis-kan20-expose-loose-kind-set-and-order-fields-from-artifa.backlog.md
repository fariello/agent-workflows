---
id: 19xis-kan20
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19xis-kan20.jsonl; use `aw show 19xis-kan20`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During IPD 78woz-rog60 execution, artifact_meta.read_text parsed loose leading whitespace bullets (loose_bullets) for Id, Status, Blocks-Release, and six reference keys, but omitted Kind (plan_role), Set, and Order. runner_shared.parse_plan_file worked around this by normalizing loose bullet prefixes before calling artifact_meta.read_text to preserve D-4 tolerance without widening scope into artifact_meta.read_text. Expose those loose fields directly in artifact_meta.read_text so callers need no pre-normalization helper.

## Summary

Expose loose Kind, Set, and Order fields from artifact_meta.read_text for D-4 callers
