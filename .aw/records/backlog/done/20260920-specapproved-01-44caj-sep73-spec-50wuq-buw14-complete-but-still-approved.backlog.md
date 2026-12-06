---
id: 44caj-sep73
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/44caj-sep73.jsonl; use `aw show 44caj-sep73`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-20 at HEAD 96e93f8c by research survey 11juz-gor77 (plan 61rem-zor80), which was surveying requirement addressability and found this as a side effect.

WHAT IS WRONG. Spec 50wuq-buw14 (.aw/records/specs/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md) carries `- Status: approved`. Its implementing Set `lanectn` is COMPLETE: all 8 plans (10rub-kiy41 order 0, 10zif-ruz32, 43qeb-fip42, 39ror-suw71, 63tes-sec10, 92vuf-rav62, 25zuw-vic93, 21ren-wif52) are in .aw/records/plans/executed/. All 42 of the spec R<n>.<n> requirement ids are cited by those executed plans (0 cited by no plan at all), and plan 21ren-wif52 V-09 records the verification verbatim: "all 31 live acceptance criteria PASS with pasted output at HEAD e299a9a5" and "THE EXPLICIT SET VERDICT: the Set IS demonstrably complete against spec 50wuq-buw14 Section 4".

WHY IT MATTERS. `attention_contract._SPEC_MAP` maps spec `approved` -> READY, so `aw attention` reports a spec whose work is finished as work waiting to START. 21ren-wif52 finalized 2026-09-17, so this has been true for at least 3 days.

THIS IS NOT A TOOL BUG. Plan 21ren-wif52 deliberately did NOT transition the spec, and it was right not to: an agent may not set a spec `implemented`, that transition needs a cited evidence citation and is the maintainer decision. So the fix is a human act, not code.

RECOMMENDED ACTION. The maintainer reviews 21ren-wif52 evidence and, if satisfied, runs `aw specs set <50wuq-buw14> --status implementing` then `--status implemented --evidence <path to 21ren-wif52>` (or whatever the transition table requires from `approved`). If the maintainer is NOT satisfied, the honest outcome is to name which criteria are outstanding, which is information nothing currently records.

WORTH NOTING FOR THE 12cat-yud56 QUESTION. Survey 11juz-gor77 treats this as the strongest single instance of the harm backlog 12cat-yud56 describes, AND as evidence that a requirement-coverage mechanism would have bought little here: the coverage WAS computable from existing citations with no new mechanism, and what blocked closure was the human transition, which no mechanism replaces.

## Summary

spec 50wuq-buw14 is approved while all 42 of its requirements are implemented by 8 executed plans, so attention reports a finished spec as not-started
