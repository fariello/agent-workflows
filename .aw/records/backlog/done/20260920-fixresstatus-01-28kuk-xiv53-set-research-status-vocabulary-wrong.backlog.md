---
id: 28kuk-xiv53
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/28kuk-xiv53.jsonl; use `aw show 28kuk-xiv53`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-20 while executing plan `98doy-rax27` (which touched the same function for an unrelated reason).

`status_set.TYPE_STATUSES["research"]` is `{'active', 'done', 'open', 'parked'}`, but the OWNING contract `research_contract.STATUSES` is `{'active', 'archive', 'reference', 'todo'}`. Only `active` is in both. So the setter:

1. REFUSES every real research status but one. Measured:

       $ aw set reference 17kan-cog57 --dry-run
       FAIL  Validation error ...: Status 'reference' is not valid for research
             (valid: ['active', 'done', 'open', 'parked']). Refusing before making changes.

2. ACCEPTS three words that are NOT research statuses and writes them into the front matter. Measured:

       $ aw set done 17kan-cog57 --dry-run
       -    research    20260726-awdeliv-00-17kan-cog57  draft -> done  (dry-run)

USER-PERCEPTIBLE: a maintainer cannot promote a research doc to `reference` or `archive` through `aw set` at all, and can silently write an invalid status that `aw check` and the research readers will not recognize. That is a wrong answer, not an inefficiency, hence `bug`.

FIX SHAPE: derive the research row from `research_contract.STATUSES` (+ `STATUS_NORMALIZATIONS`) the way the `backlog` row already derives from `backlog.STATUSES` (`status_set.py:79`, 'identical by construction (GUIDING_PRINCIPLES P8)'). Decide explicitly whether the three non-vocabulary words stay as accepted ALIASES (`done`->`reference`? `parked`->`archive`? `open`->`todo`?) or are dropped; do not guess, because any existing doc already carrying one needs a migration answer.

NOT FIXED IN `98doy-rax27`: that plan's scope is lifecycle PRESENTATION (spec `40guz-bip54`), and this is a transition-validation vocabulary defect with a migration question attached.

## Summary

aw set accepts done/open/parked for research and refuses the real todo/reference/archive vocabulary
