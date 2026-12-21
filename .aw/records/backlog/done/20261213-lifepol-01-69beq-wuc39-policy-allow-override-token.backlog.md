---
id: 69beq-wuc39
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/69beq-wuc39.jsonl; use `aw show 69beq-wuc39`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found executing lifepol 73gon-zom99 (decision 1-73gon-zom99-D2). An effective --policy-allow <tok> (spec 96neb-muh63 Criterion 7) must be recorded in history. artifact_meta.SUPPORTED_OVERRIDES has no policy token and artifact_meta.py was outside that plan's scope, so the opening is recorded only as prose: folded into the transition actor (', --policy-allow <tok>') and appended to the message as '[lifecycle policy override: --policy-allow <tok>]'. The record is durable and human-readable, but no event_overrides entry is written, so a consumer must parse the message to find policy openings. Fix: add a policy-allow override token (carrying the opened key) to SUPPORTED_OVERRIDES, write it from status_set.evaluate_status_policy and the ipd_lifecycle finalize/rollup policy gate, and keep the message note for readers. Classified followup rather than bug because the attestation exists today and no user-visible outcome is wrong.
