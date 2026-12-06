---
id: 81qek-niz27
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/81qek-niz27.jsonl; use `aw show 81qek-niz27`; agents read .aw/AGENT_QUICKSTART.md -->
MEASURED 2026-09-20 at HEAD 96e93f8c by research survey 11juz-gor77 (plan 61rem-zor80), which had to adjudicate between its own plan and that plan review.

WHAT IS WRONG, IN TWO PARTS.

PART 1: THE REVIEW CORRECTION WAS ITSELF WRONG. Plan 61rem-zor80 cited "76hik-sih74 2.1 retry budget" four times. Its /plan-review finding PR-305 declared that citation wrong on the grounds that section 2.1 is "Command grammar", and named section 1.1 plus line 586 as the correct anchors. Measured:
    $ grep -nE "^#{2,4} " <76hik-sih74> | awk -F: "\$1<=211" | tail -3
    162:### 1.4 Resolution of the required revisions
    172:## 2. Selector resolution and mixed-type policy
    174:### 2.1 Command grammar
    $ sed -n "211p" <76hik-sih74>
    - `--retry-budget` is an integer from 0 through 10 inclusive. ...
Line 211 IS inside section 2.1. The PLAN was right and the REVIEW was wrong. Backlog 12cat-yud56 own text also cites "76hik-sih74 section 2.1 (the retry budget)", agreeing with the plan.

PART 2: THE UNDERLYING SPEC STATES ONE BOUND IN FOUR PLACES, which is why all three parties could disagree in good faith. The 0..10 retry-budget bound appears at:
    line  167 -> ### 1.4 Resolution of the required revisions
    line  211 -> ### 2.1 Command grammar
    line  691 -> ### 4.1 Message and recovery conventions
    line 1088 -> ### 5.5 Retry policy
and agent_workflows/run_recovery.py:64 cites it as "spec 2.1 0..10 bound".

WHY THIS IS FILED AS A BUG RATHER THAN A CHORE. The user-perceptible impact is on a reader or agent who follows a citation: the plan review finding is DURABLE, tracked, and wrong, so the next reader who trusts it is sent to the wrong section and may propagate the error, which is precisely what happened once already in this chain. It is low priority because the blast radius is a documentation citation rather than behavior, and it is not a code defect. Per AGENTS.md every live bug gates the next release, so - Blocks-Release: next is set; if the maintainer judges this a `chore` instead, clear the gate with `--blocks-release -` and reclassify.

WHAT TO FIX. (a) Record in plan 61rem-zor80 workflow history that PR-305 was itself incorrect (61rem-zor80 is already executed, so per AGENTS.md this needs a corrective note rather than an in-place edit of the findings table). (b) Decide which section of 76hik-sih74 is the CANONICAL home of the retry-budget bound and make the other three cross-reference it, so the code comment has one true anchor. (b) is the substantive half.

WORTH NOTING. Survey 11juz-gor77 treats this as its strongest single piece of evidence on the 12cat-yud56 question, and it points at the CHEAP answer: a requirement PARSER would not have prevented it (the text carries no requirement id at any of the four sites), while a stable ADDRESSING CONVENTION would. It is an addressing failure, not a coverage-tracking failure.

## Summary

plan 61rem-zor80 review finding PR-305 rejected a correct spec section citation and substituted a wrong one, and the 76hik-sih74 0..10 retry bound is stated in four different sections
