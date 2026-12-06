---
id: 35wah-keb41
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/35wah-keb41.jsonl; use `aw show 35wah-keb41`; agents read .aw/AGENT_QUICKSTART.md -->
Measured 2026-10-15: after a maintainer answered 95hip-gek61 OQ-01 (an answer that inverted the plan), 'aw oc run --action review 95hip-gek61' and 'aw oc review 95hip-gek61' both refused: '--action review is illegal ... (status reviewed -> action execute)'. Spec 76hik-sih74 2.6 and its legality table row 'reviewed, --action review: Re-review; keep reviewed; append a review receipt' require this to work; runner_shared.enforce_requested_action rejects any item whose derived action != the requested one. The only workaround is a manual 'aw ipd set to-review <id6>' demotion plus commit, which is untooled ceremony and was itself blocked by a stale index.lock. Need: a first-class re-review for reviewed (and approved, withdrawing approval explicitly) plans, from the runner and from 'aw ipd' / plan-review.

## Summary

aw oc/agy review refuses to re-review a reviewed or approved plan, contradicting spec 76hik-sih74 2.6; there is no first-class re-review verb
