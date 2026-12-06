---
id: 70buk-jov71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/70buk-jov71.jsonl; use `aw show 70buk-jov71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align spec 26suj-qic41 with the shipped AGENTS.md writing-standard paragraph and dash ruling

## Concern

Spec `26suj-qic41` R-05 requires a managed `AGENTS.md` paragraph pointing to the writing standard, and a dash rule widened to specs, backlog items, and plans in the execution contract, `GUIDING_PRINCIPLES.md` P13, `CONTRIBUTING.md`, `GEMINI.md`, `prose-style.md`, and `intent-audit.md`. Maintainer commit `0cbfcc706` already shipped the paragraph (`### Technical writing standard` in `engine.agents_pointer_prose`, regenerated into `AGENTS.md`, tested by `tests/test_technical_writing_delivery.py`) and deliberately kept the existing dash split. The maintainer confirmed that ruling on 2026-11-05 (plan `66pih-max52` OQ-02: keep the shipped file and its dash ruling, amend the spec, reconsider Orders 02 and 03). So the original E-items are either done or contradict that ruling. What remains is that spec `26suj-qic41` R-05, AC-03, N1, and N2 still describe the superseded design.

## Scope

Amend spec `26suj-qic41` R-05, AC-03, N1, and N2 to describe the shipped paragraph, the kept dash split, and the shipped standard's scope; confirm the shipped state with the existing delivery test and the block regeneration check. EXCLUDES any change to `engine.py`, `AGENTS.md`, P13, `CONTRIBUTING.md`, `GEMINI.md`, `prose-style.md`, `intent-audit.md`, or DECISIONS (the shipped text already matches the ruling), the spec rows that Order 01 `66pih-max52` amends (R-01, R-02, MD-2, AC-01, AC-02), and R-07 (Order 03).

## Goal

Make spec `26suj-qic41` describe the managed `AGENTS.md` writing-standard paragraph and the dash rule as they shipped in commit `0cbfcc706` and as the maintainer confirmed on 2026-11-05, so later Orders are reviewed against a contract the code satisfies.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: each E-item must address one concern and be executable in one focused pass; split when an E-item names multiple distinct deliverables or independent test-surfaces. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: spec amendment

- [x] E-01 (spec `26suj-qic41` R-05) Amend `.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md`. Make these edits and no others. (1) R-05: replace the requirement text with "The `AGENTS.md` managed block (`engine.agents_pointer_prose`) must contain a `### Technical writing standard` paragraph that tells the agent to read and follow the standard at the path in R-01 before it creates, revises, reviews, or proofreads technical text, to check the complete text against every numbered requirement, and to report the standard as missing rather than claim compliance. The execution contract's dash clause, `GUIDING_PRINCIPLES.md` P13, `CONTRIBUTING.md`, `prose-style.md`, `verify-execution/intent-audit.md`, and `GEMINI.md` keep the existing split: no em or en dashes in user-facing prose; internal artifacts, including specs, plans, and backlog items, are exempt (MD-2 as superseded)." and change its Section column to "3 MD-2 (superseded)". (2) AC-03: replace the criterion with "`python3 -m tools.regen_agents_block --check` reports no drift, and `tests/test_technical_writing_delivery.py` passes: the installed `AGENTS.md` names the standard's path for both install layouts." (3) N1: append "The shipped standard itself also covers user-facing documentation (commit `0cbfcc706`); this non-goal limits only this spec's sweep (R-08) and advisory (R-07)." (4) N2: append the same sentence. Then run `aw specs note .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md --message "R-05, AC-03, N1, N2 aligned with the shipped AGENTS.md paragraph and kept dash split (plan 70buk-jov71; maintainer ruling 66pih-max52 OQ-02)"`. Do not change the spec's `- Status:`.
  - Depends on: none
  - Expected outcome: R-05 and AC-03 describe the shipped state with no widened dash clause; N1 and N2 carry the scope sentence; the spec has one new history line and the same status.
  - Execution state: performed

### Task group 2: confirm and commit

- [x] E-02 Confirm the shipped state the amended spec now describes: run `python3 -m tools.regen_agents_block --check` and `python3 -m pytest -o addopts="" -v tests/test_technical_writing_delivery.py`, then the bare routine gate `python3 -m pytest`, `aw specs check`, and commit the spec.
  - Depends on: E-01
  - Expected outcome: no block drift, the delivery tests pass, the routine gate passes, `aw specs check` reports no error for `26suj-qic41`, and the commit holds only the spec file.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `engine.agents_pointer_prose` is the single source of the managed pointer prose; this repository's block is regenerated with `python3 -m tools.regen_agents_block`, which reported "Up to date" at review.
- A plan may amend a spec and must list it in `- Scope-Paths:` (`AGENTS.md`, "A PLAN MAY AMEND A SPEC").
- Order 01 `66pih-max52` E-01 edits the same spec file (R-01, R-02, MD-2, AC-01, AC-02); this plan's `executed:66pih-max52` edge serializes the two.

## Findings

- `engine.agents_pointer_prose` already renders `### Technical writing standard` with the read-and-follow, check-every-requirement, preserve, report-ambiguity, and report-missing clauses (`agent_workflows/engine.py` "### Technical writing standard"); `AGENTS.md` carries it; `tests/test_technical_writing_delivery.py` asserts it for both layouts and in an installed repository (2 passed at review).
- The shipped standard says "This standard adds no dash rule of its own" and defers to the execution contract. The maintainer kept that ruling (`66pih-max52` OQ-02, 2026-11-05). Widening the dash clause and P13, `CONTRIBUTING.md`, `GEMINI.md`, `prose-style.md`, and `intent-audit.md` (the original E-02, E-05, E-06) and recording a DECISIONS entry for it (the original E-07) would reverse that ruling, so they are removed.
- Spec `26suj-qic41` N1 and N2 exclude user-facing prose and other record types, but the shipped standard covers both. They stay true as limits on this spec's sweep and advisory, so E-01 qualifies them rather than deleting them.

## Proposed changes (ordered, validatable)

1. Amend spec `26suj-qic41` R-05, AC-03, N1, N2 (E-01).
2. Confirm the shipped state and commit (E-02).

## Deferred / out of scope (with reason)

- The orchestrator `36pan-qib80` child-table row for Order 02 and its AC-03 completion criterion still describe the widened dash rule. They belong to the orchestrator and are fixed in its own re-review.
  - Carrier: 36pan-qib80
- Sweep Orders 07 to 09 (`98juc-mec69`, `24kum-quv38`, `77fus-woz20`) and the dash advisory Order 03 (`12ruw-yiv58`) rest on the widened dash rule; their own re-reviews decide their scope under the kept ruling.
  - Carrier: 36pan-qib80

## Scope check

- Over-scope: none.
- Under-scope: none. The managed paragraph and its install test already exist.

## Required tests / validation

`python3 -m tools.regen_agents_block --check`, `tests/test_technical_writing_delivery.py` (spec `26suj-qic41` AC-03), `aw specs check`, and the routine gate (V-02).

## Spec / documentation sync

This plan amends spec `26suj-qic41` (E-01), listed in `- Scope-Paths:`. Why: the maintainer ruled on 2026-11-05 (`66pih-max52` OQ-02) that the standard and its dash ruling stand as shipped by `0cbfcc706`, so R-05 and AC-03 must stop requiring a widened dash clause, and N1 and N2 must stop implying the standard excludes documentation. No user-facing documentation changes, so no CHANGELOG entry.

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: (spec `26suj-qic41` AC-03) paste `git diff` of the spec showing only the four edits and one history line, and `grep -n -- '- Status:'` on the spec showing it unchanged.
  - Observed evidence:
```diff
diff --git a/.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md b/.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
index 41ba86de4..8ab0fc91d 100644
--- a/.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
+++ b/.aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
@@ -13,6 +13,7 @@

 ## Workflow history

+- 2026-11-07 note (aw specs): R-05, AC-03, N1, N2 aligned with the shipped AGENTS.md paragraph and kept dash split (plan 70buk-jov71; maintainer ruling 66pih-max52 OQ-02)
 - 2026-11-07 note (aw specs): R-01, R-02, MD-2, AC-01, AC-02 amended to the standard shipped by 0cbfcc706 (plan 66pih-max52, OQ-02 answer)
 - 2026-10-26 to-review (aw specs): authored review-ready from backlog 79rak-xog13

@@ -58,8 +59,8 @@ The maintainer supplied a draft standard on 2026-10-25. Backlog item `79rak-xog13` re

 ### 2.2 Non-goals

-- N1. User-facing prose (READMEs, CHANGELOG, docs, UI and CLI text). The existing rules in `prose-style.md` and the execution contract continue to govern it.
-- N2. Other record types (research, walkthroughs, prompts, reviews, run records). A later spec may extend the standard to them.
+- N1. User-facing prose (READMEs, CHANGELOG, docs, UI and CLI text). The existing rules in `prose-style.md` and the execution contract continue to govern it. The shipped standard itself also covers user-facing documentation (commit `0cbfcc706`); this non-goal limits only this spec's sweep (R-08) and advisory (R-07).
+- N2. Other record types (research, walkthroughs, prompts, reviews, run records). A later spec may extend the standard to them. The shipped standard itself also covers user-facing documentation (commit `0cbfcc706`); this non-goal limits only this spec's sweep (R-08) and advisory (R-07).
 - N3. Terminal artifacts: plans under `executed/`, `superseded/`, or `not-executed/`; specs that are `implemented` or `superseded`; backlog items that are `done`. The execution contract forbids rewriting what an executed plan records.
 - N4. Automated judgement of clarity, completeness, or diagram need. Automated checks cover only mechanical defects (R-07).
 - N5. Enforcing the ASD-STE100 controlled dictionary.
@@ -155,7 +156,7 @@ This table is the canonical declaration of this spec's requirements.
 | R-02 | The standard must contain its scope statement, the eleven numbered language requirements, the concision paragraph, and the statement that automated checks do not establish clarity, as shipped by commit `0cbfcc706`. | 3, 4 |
 | R-03 | The standard must contain a proofreading procedure section that carries the substance of prompt `33kuq-hot28` sections 1 to 7. After this, `33kuq-hot28` must be a pointer to that section, so one source holds the procedure. | 1, 4 |
 | R-04 | The standard must contain a twelfth numbered requirement on diagrams. It must say: (a) add a Mermaid `erDiagram` or class diagram when an artifact introduces or changes three or more related entities, records, files, or components; (b) add a Mermaid `flowchart` or `stateDiagram-v2` when an artifact describes a process of three or more steps with a branch, a loop, or a status lifecycle; (c) do not add a diagram for a single entity or a linear process of fewer than three steps; (d) the text is normative, and a diagram that disagrees with the text is a defect that the author corrects; (e) a diagram must name entities and steps with the same terms as the text. | 2.1 G3, 4, 5 |
-| R-05 | The `AGENTS.md` managed block must contain a "Technical artifact writing" paragraph with the substance of the draft's "Required agent instruction", pointing to the path in R-01. The execution contract's dash clause must state that the dash rule also applies to specs, plans, and backlog items. `GUIDING_PRINCIPLES.md` P13, `CONTRIBUTING.md`, `prose-style.md`, `verify-execution/intent-audit.md`, and `GEMINI.md` must state the same scope. | 3 MD-2 |
+| R-05 | The `AGENTS.md` managed block (`engine.agents_pointer_prose`) must contain a `### Technical writing standard` paragraph that tells the agent to read and follow the standard at the path in R-01 before it creates, revises, reviews, or proofreads technical text, to check the complete text against every numbered requirement, and to report the standard as missing rather than claim compliance. The execution contract's dash clause, `GUIDING_PRINCIPLES.md` P13, `CONTRIBUTING.md`, `prose-style.md`, `verify-execution/intent-audit.md`, and `GEMINI.md` keep the existing split: no em or en dashes in user-facing prose; internal artifacts, including specs, plans, and backlog items, are exempt (MD-2 as superseded). | 3 MD-2 (superseded) |
 | R-06 | Each of these surfaces must direct the agent to the standard before it writes, reviews, or revises a spec, backlog item, or plan: the `spec`, `spec-review`, `plan-review` (its step files once `17wuj-buc76` executes), `plan-review-long`, and `ipd-lifecycle` workflow bodies; the `advise` `spec-editor` persona; the `assess` IPD templates; the skeletons written by `aw ipd scaffold`, `aw specs new`, and `aw backlog new`; and the runner's authoring and review prompts. | 2.1 G2, 4 |
 | R-07 | `aw ipd lint`, `aw specs check`, and `aw backlog check` (and `aw check` through them) must report an em dash (U+2014) or en dash (U+2013) in authored prose as an advisory of severity `info`. The advisory must never change a disposition or an exit status. It must ignore fenced code, indented code, block quotes, inline code spans, and front-matter values. Retired code `IPD-D701` must not be reused. | 3 MD-2 |
 | R-08 | A one-time sweep must proofread every live artifact against the standard and add diagrams per R-04. Live means: specs in `draft`, `to-review`, `reviewed`, `approved`, `implementing`, `deferred`, `parked`; backlog items in `open`, `blocked`, `graduated`, `parked`; plans in `pending/` and `reusable/`. The sweep must not change any status, approval, `Readiness`, `Blocks-Release`, identity, or provenance field. Each swept artifact must get one history line through its owner verb (`aw specs note`, `aw backlog note`, or a plan `## Workflow history` line) that says it was proofread per the standard and that its meaning is unchanged. | 3 MD-3 to MD-5 |
@@ -169,7 +170,7 @@ This table is the canonical declaration of this spec's requirements.
 | --- | --- | --- |
 | AC-01 | A test installs the toolkit into a temporary repository and finds `.aw/system/workflows/technical-writing/technical-writing.md` with the same bytes as the source (`tests/test_technical_writing_delivery.py`). | R-01 |
 | AC-02 | The standard contains numbered requirements 1 to 12 and a proofreading procedure section. `33kuq-hot28` points to the standard. | R-02 to R-04 |
-| AC-03 | `python3 -m tools.regen_agents_block --check` reports no drift, and the regenerated `AGENTS.md` contains the "Technical artifact writing" paragraph and the widened dash clause. | R-05 |
+| AC-03 | `python3 -m tools.regen_agents_block --check` reports no drift, and `tests/test_technical_writing_delivery.py` passes: the installed `AGENTS.md` names the standard's path for both install layouts. | R-05 |
 | AC-04 | A plan created by `aw ipd scaffold`, a spec created by `aw specs new`, and a backlog item created by `aw backlog new` each name the standard's path. Each still passes its own lint or check. | R-06 |
 | AC-05 | A test lints a plan, a spec, and a backlog item that each contain an em dash and an en dash in prose and in a fenced block. It observes one `info` advisory per prose dash, none for the fenced dashes, and an unchanged exit status. | R-07 |
 | AC-06 | After the sweep, `aw ipd lint`, `aw specs check`, and `aw backlog check` report no dash advisory on any swept artifact, except inside quotations and recorded evidence. Each swept artifact carries the history line of R-08. `aw check all` reports no new error. | R-08 |
```
```
$ grep -n -- '- Status:' .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
4:- Status: to-review
```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: (spec `26suj-qic41` AC-03) paste the `regen_agents_block --check` output, the `tests/test_technical_writing_delivery.py` run with every test PASSED, the summary line of bare `python3 -m pytest`, the `aw specs check` result for `26suj-qic41`, and the `aw commit` output listing the committed path.
  - Observed evidence:
```
$ python3 -m tools.regen_agents_block --check
Up to date: AGENTS.md managed block and section records.
```
```
$ python3 -m pytest -o addopts="" -v tests/test_technical_writing_delivery.py
============================= test session starts ==============================
platform linux -- Python 3.14.6, pytest-8.2.2, pluggy-1.6.0 -- <venv>/bin/python3
cachedir: .pytest_cache
Using --randomly-seed=210762786
rootdir: /mnt/md1/VC/agent-workflows/.aw/worktrees/70buk-jov71
configfile: pyproject.toml
plugins: anyio-4.14.1, randomly-4.1.0, cov-7.1.0, xdist-3.8.0
collecting ... collected 2 items

tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests::test_install_delivers_the_standard_and_the_agents_rule PASSED [ 50%]
tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests::test_pointer_prose_names_the_installed_standard_for_both_layouts PASSED [100%]
============================== SLOW TESTS REPORT ===============================

WARNING: 1 test(s) exceeded 2s and are not listed in tests/slow_allowlist.txt:
    2.84s  tests/test_technical_writing_delivery.py::TechnicalWritingDeliveryTests::test_install_delivers_the_standard_and_the_agents_rule
============================== 2 passed in 3.64s ===============================
```
Summary line of bare `python3 -m pytest`:
```
1861 passed, 11 warnings in 64.41s (0:01:04)
```
```
$ aw specs check .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
aw specs check: all specs conform. 1 specs checked.
```
```
$ aw commit 70buk-jov71 -- .aw/records/specs/to-review/20261025-writestd-01-26suj-qic41-writing-standard.spec.md
aw commit: committed 1 path(s): f1580359ad9449ecf8873292ca6bb21ae16a42e8
```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`Status: approved`) and after Order 01 `66pih-max52` is `executed` (its edge enforces this; both plans edit spec `26suj-qic41`). Before editing the spec, read `.aw/system/workflows/technical-writing/technical-writing.md`. Scope fence: `- Scope-Paths:` is a declaration, not a stop condition; a needed file outside it is edited and justified (`aw ipd finalize` requires `--scope-reason PATH=WHY` per out-of-scope path and `--scope-ack` per declared-but-unmodified path). Commit only through `aw commit 70buk-jov71 -- <paths>`, never `git add -A`, never push. You MUST paste the ACTUAL runner output for every `V-*`; never claim a test passed that you did not run. Lifecycle: after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, the plan reaches `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`; under `aw oc run` / `aw agy run` the runner performs that transition, and only an executor running by hand invokes `aw ipd finalize 70buk-jov71` itself.
