---
id: 11kiv-koz61
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/11kiv-koz61.jsonl; use `aw show 11kiv-koz61`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-20 at HEAD 96e93f8c by research survey 11juz-gor77 (plan 61rem-zor80). This is that survey SINGLE most important structural finding and it was not previously filed anywhere.

WHAT IS WRONG. The plan-to-spec join edge (`- From-Spec: <id6>`) is absent on the plans of exactly the specs whose partial implementation causes pain.

  spec 62zek-fof27 (implementing, - Blocks-Release: next, 23 requirement ids):
    plans MENTIONING the id6 anywhere:  37
    plans carrying `- From-Spec: 62zek-fof27`: 0
  spec 21bis-mex58 (approved, 42 requirement ids):
    plans carrying `- From-Spec: 21bis-mex58`: 0
  spec 50wuq-buw14 (approved, 42 requirement ids):
    plans carrying `- From-Spec: 50wuq-buw14`: 8   -> and 42/42 requirements are attributable TODAY

Reproduce with:
    rg -l -- 62zek-fof27 .aw/records/plans | wc -l
    rg -l "^- From-Spec: 62zek-fof27" .aw/records/plans | wc -l

WHY IT MATTERS. check.from-spec-dangling (check_engine.py:129-131, predicate :3817) validates only that a PRESENT From-Spec resolves. Nothing notices an ABSENT one. The consequence, measured: for 50wuq-buw14, where the edge exists, requirement coverage is computable today with no new mechanism at all. For 62zek-fof27, no requirement parser however good could ever compute coverage, because there is no edge to compute over. So the missing edge, not a missing requirement parser, is the real blocker on the backlog 12cat-yud56 question, and no prior artifact names it as the cause. Note plan 99sur-pad41 declined the already-implemented verdict citing three gaps and did NOT name this one.

CANDIDATE FIX (a design question, not settled here). Add a deterministic aw check rule that flags a plan whose Concern or Scope cites a spec id6 while carrying no `- From-Spec:`. Deterministic, unambiguous fix, and it would surface 62zek-fof27 37 edge-less plans. HONEST LIMIT: a prose mention is not always a graduation, so the rule would need to avoid firing on plans that merely reference a spec, which is exactly the judgement that makes it a design question. Survey 11juz-gor77 section 5 recommends it as step 2 of its recommendation and flags that it is NOT one of 12cat-yud56 five questions, so it needs the maintainer assent rather than being smuggled in.

RELATED. Backlog 12cat-yud56 (graduated, the requirement-tracking open question) and research 11juz-gor77 (the survey). Not a duplicate of either: 12cat-yud56 asks about REQUIREMENT-level tracking, this is about the ARTIFACT-level edge one level up.

## Summary

plans cite a spec id6 in prose without carrying - From-Spec:, so coverage is uncomputable for the specs where it matters: 37 plans mention 62zek-fof27 and 0 carry the edge
