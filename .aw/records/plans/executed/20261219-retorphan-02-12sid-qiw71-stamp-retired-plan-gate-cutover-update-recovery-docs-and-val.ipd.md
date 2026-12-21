---
id: 12sid-qiw71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12sid-qiw71.jsonl; use `aw show 12sid-qiw71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stamp retired-plan gate cutover, update recovery docs, and validate Set retorphan

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Activate `cutovers.retired_plan_gate` in this repository, update the manual rejected-plan recovery procedure, recovery tests, lifecycle documentation, and changelog so both obligations of backlog `93cak-vah64` move from proposed to implemented behavior, and run whole-Set validation against every backlog `93cak-vah64` Acceptance criterion. This plan executes after sibling child `99xak-miq88` (which implements `--supersedes`, `check.superseded-plan-release-gate-dropped`, and `check.ipd-dependency-retired-target`) and after plan `50zuw-hom86` (which creates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Activate cutover in this repository

- [x] E-01 Stamp `"retired_plan_gate": "2026-12-19"` into `.aw/config/project.json` under `"cutovers"`.
  1. Edit `.aw/config/project.json` to add `"retired_plan_gate": "2026-12-19"` inside the `"cutovers"` object, keeping valid JSON formatting and a single trailing newline.
  2. Run `aw check release-gates --agent` and `aw check all --agent` to confirm that zero `check.superseded-plan-release-gate-dropped` findings and zero `check.ipd-dependency-retired-target` findings appear on this repository (confirming that all 12 historical `2026-08-31` through `2026-11-25` gate-only superseded plans are grandfathered and `not-executed` plans such as `69xaf-fov13` are untouched).
  - Depends on: none
  - Expected outcome: `.aw/config/project.json` contains `"retired_plan_gate": "2026-12-19"` under `"cutovers"`, ends with a trailing newline, and both `aw check release-gates --agent` and `aw check all --agent` report zero findings for either new rule.
  - Execution state: performed

### Task group 2: Update recovery procedure and recovery tests

- [x] E-02 Update `.aw/system/workflows/plan-review/rejected-plan-recovery.md` (created by prerequisite plan `50zuw-hom86`) per `.aw/system/workflows/technical-writing/technical-writing.md`, using no em or en dashes.
  1. Before editing, run `aw show 99xak-miq88`, `aw show 37juk-joh93`, and `aw show 99rup-tof18` so every Implemented versus Proposed label in the file reflects live repository status.
  2. In Section 1 ("Scope and labels"), remove backlog `93cak-vah64` from the list of open proposed carriers because its behaviors are now implemented (keeping any still-unexecuted carriers from `37juk-joh93` or `99rup-tof18`, or stating that no open proposed carriers remain if all have reached `executed`), and keep the **Implemented** definition aligned with Section 8 (every Implemented claim names the demonstrating test in `tests/test_rejected_review_recovery.py`, and may additionally cite supplementary unit coverage in `tests/test_retired_plan_orphan_checks.py`).
  3. In Section 7 ("Replacement checklist"), add `aw ipd set <status> <repl> --supersedes <orig>` to the replacement commands, stating that it records `supersedes` and inherits `blocks_release` from `<orig>` unless `--blocks-release` is passed explicitly, and noting `--blocks-release -` when explicitly de-gating a superseded plan with no replacement gate.
  4. In Section 8 ("Retiring a plan that carries a gate or dependents"), change the third bullet from **Proposed, carrier `93cak-vah64`** to **Implemented**, naming the exact test function names implemented in `tests/test_rejected_review_recovery.py` by `E-03` (plus supplementary coverage in `tests/test_retired_plan_orphan_checks.py`) that demonstrate both checks:
     - `check.superseded-plan-release-gate-dropped` (in `aw check release-gates` and `aw check all`, gated by `cutovers.retired_plan_gate`) flags a superseded gate-only plan whose `blocks_release` has no live or executed successor via `supersedes` or `split_from`;
     - `check.ipd-dependency-retired-target` (in `aw check plans`, `aw check all`, `aw ipd lint`, runner preflight, and the pre-commit dependency hook) flags a live plan carrying an `executed:<retired id6>` edge to a `superseded` or `not-executed` plan before any run.
  - Depends on: E-01
  - Expected outcome: `.aw/system/workflows/plan-review/rejected-plan-recovery.md` moves both `93cak-vah64` behaviors from Proposed to Implemented, names the exact `tests/test_rejected_review_recovery.py` tests written in `E-03`, documents `--supersedes`, keeps the ten-section order and Mermaid diagram intact, and contains zero em or en dashes.
  - Execution state: performed

- [x] E-03 Update `tests/test_rejected_review_recovery.py` (created by prerequisite plan `50zuw-hom86`) to assert the implemented orphan-check behavior instead of the superseded known-gap characterization.
  1. Add `"retired_plan_gate": "2026-01-01"` to the fixture's `.aw/config/project.json` `cutovers` object.
  2. Update `test_known_gap_gate_only_plan_leaves_release_blockers` (updating its docstring and assertions, or renaming it to match the implemented claim named in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` Section 8) so it verifies that:
     - superseding a plan carrying only `blocks_release: next` removes it from `aw attention` release-blockers AND causes `aw check all` to exit non-zero naming the plan ID, `next`, and `check.superseded-plan-release-gate-dropped`;
     - linking a live replacement via `aw ipd set to-review <repl> --supersedes <orig>` inherits `blocks_release: next`, shows `<repl>` in `aw attention` release-blockers, and makes `aw check all` conform.
  3. Add a test in `tests/test_rejected_review_recovery.py` verifying that a live dependent carrying `executed:<orig01>` causes `aw check all` to fail with `check.ipd-dependency-retired-target` before any run once `<orig01>` is retired (`superseded` or `not-executed`), and that retargeting via `aw ipd dependencies set <dep> executed:<repl>` makes `aw check all` conform.
  - Depends on: E-02
  - Expected outcome: Every test in `tests/test_rejected_review_recovery.py` passes with 0 failures, 0 errors, and 0 skips, and every Implemented claim in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` names an existing passing test.
  - Execution state: performed

### Task group 3: Lifecycle docs, changelog, and whole-Set validation

- [x] E-04 Update `docs/artifact-lifecycles.md` and `CHANGELOG.md` per `.aw/system/workflows/technical-writing/technical-writing.md`, using no em or en dashes.
  1. In `docs/artifact-lifecycles.md`, under `## 1. Plans (Implementation Plan Documents, .ipd.md)` -> `### Each step in detail` -> Step 6 ("Retire"), add one concise paragraph documenting that operators replacing a plan by hand link the replacement with `aw ipd set <status> <replacement-id6> --supersedes <original-id6>` (which inherits `blocks_release` unless overridden), and that `aw check` flags both a superseded gate-only plan without a live or executed successor (`check.superseded-plan-release-gate-dropped`) and any live plan with an `executed:` edge to a `superseded` or `not-executed` plan (`check.ipd-dependency-retired-target`).
  2. In `CHANGELOG.md` under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, add one `- Added:` bullet naming `--supersedes` (with `blocks_release` inheritance), `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, `cutovers.retired_plan_gate`, and backlog `93cak-vah64`. If the `50zuw-hom86` changelog bullet states that those cases remain open under `93cak-vah64`, leave that historical bullet intact or cross-reference the new bullet without removing `50zuw-hom86`'s entry.
  - Depends on: E-02
  - Expected outcome: Both `docs/artifact-lifecycles.md` and `CHANGELOG.md` accurately describe the implemented behavior and contain zero em or en dashes on any added or edited line.
  - Execution state: performed

- [x] E-05 Run whole-Set validation against every backlog `93cak-vah64` Acceptance criterion and commit path-scoped with `aw commit 12sid-qiw71 -- <paths>`.
  1. Run `aw show 99xak-miq88` and `aw show 50zuw-hom86` to confirm both prerequisites reached `executed`.
  2. Run `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_rejected_review_recovery.py` and `python3 -m pytest -o addopts="" -q -n auto tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_workflow_bodies_writing_standard.py tests/test_install_config_trailing_newline.py`.
  3. Run bare `python3 -m pytest`, `aw check release-gates --agent`, `aw check all --agent`, and `aw sanitize --agent`.
  4. Verify zero em or en dashes in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and on added lines of `git diff -U0 -- docs/artifact-lifecycles.md CHANGELOG.md`.
  5. Verify `git diff --cached --name-only` is clean of unrelated paths, then commit only the declared `scope_paths` plus this plan via `aw commit 12sid-qiw71 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every targeted and full-suite test passes with 0 failures; every backlog `93cak-vah64` Acceptance item maps to passing behavioral evidence; `aw check release-gates --agent` and `aw check all --agent` report zero findings for either new rule; `aw sanitize --agent` reports `outcome: clean`; one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `.aw/config/project.json` holds stamped per-repository boundaries under `"cutovers"` and is tested for trailing-newline preservation by `tests/test_install_config_trailing_newline.py`.
- Plan `50zuw-hom86` (`status: reviewed` at authoring time) creates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py`, labeling the two `93cak-vah64` gaps as Proposed in Section 1 and Section 8 and characterizing the gate-only gap in `test_known_gap_gate_only_plan_leaves_release_blockers`. Declaring `Item-Dependencies: executed:99xak-miq88, executed:50zuw-hom86` guarantees both files and both new checks exist on disk before this plan executes.
- `GEMINI.md` Rule 3 and `.aw/system/workflows/technical-writing/technical-writing.md` forbid em and en dashes in user-facing prose (`docs/artifact-lifecycles.md`, `CHANGELOG.md`, and `.aw/system/workflows/plan-review/rejected-plan-recovery.md`).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

All rows were measured on 2026-12-19 at authoring base `4a2c2bdcc` (ancestor of reviewed `HEAD` `1371c414d`, unchanged on all scope files) in this repository.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `aw show 50zuw-hom86 --history` | Plan `50zuw-hom86` is currently `reviewed` in `plans/pending/`. Its E-01 creates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and its E-04 creates `tests/test_rejected_review_recovery.py` with `test_known_gap_gate_only_plan_leaves_release_blockers`. |
| F-02 | `.aw/config/project.json` | Currently stamps eight cutover keys (`spec_id6`, `dependency_schema`, `carrier_obligations`, `prompt_id6`, `walkthrough_id6`, `setid_length`, `release_gate_at_rest`, `graduation_ready`). Adding `"retired_plan_gate": "2026-12-19"` grandfathers all 12 historical `20260831`..`20261125` gate-only superseded plans while enforcing the rule on all new supersessions. |
| F-03 | `docs/artifact-lifecycles.md#Each step in detail` (under `## 1. Plans (Implementation Plan Documents, .ipd.md)`, Step 6 "Retire") | Currently documents `aw ipd set superseded` and `aw ipd set not-executed` without mentioning `--supersedes` or the two retired-plan orphan checks. |

## Proposed changes (ordered, validatable)

1. `E-01`: Stamp `"retired_plan_gate": "2026-12-19"` in `.aw/config/project.json` and confirm zero findings from either new rule on this repository.
2. `E-02`: Update `.aw/system/workflows/plan-review/rejected-plan-recovery.md` Sections 1, 7, and 8 to document `--supersedes` and move both `93cak-vah64` behaviors from Proposed to Implemented.
3. `E-03`: Update `tests/test_rejected_review_recovery.py` to stamp `retired_plan_gate` in its fixture and verify both implemented checks.
4. `E-04`: Update `docs/artifact-lifecycles.md` (`### Each step in detail`, Step 6 "Retire") and add the `CHANGELOG.md` `- Added:` bullet.
5. `E-05`: Run whole-Set validation, verify every backlog `93cak-vah64` Acceptance item against passing tests and updated docs, and commit path-scoped.

```mermaid
flowchart LR
    C1["99xak-miq88 executed (--supersedes + two checks)"] --> C2["12sid-qiw71 E-01 stamp cutover"]
    P50["50zuw-hom86 executed (recovery procedure + tests)"] --> C2
    C2 --> E2["E-02 update rejected-plan-recovery.md"]
    E2 --> E3["E-03 update test_rejected_review_recovery.py"]
    E2 --> E4["E-04 update artifact-lifecycles.md + CHANGELOG.md"]
    E3 --> E5["E-05 whole-Set validation and commit"]
    E4 --> E5
```

## Deferred / out of scope (with reason)

- Implementation of `--supersedes`, `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, and `tests/test_retired_plan_orphan_checks.py`: owned by prerequisite sibling child `99xak-miq88`.
  - Carrier: 99xak-miq88
  - Carrier-Evidence: .aw/records/plans/executed/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md
- Authoring `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py`: owned by prerequisite plan `50zuw-hom86`.
  - Carrier: 50zuw-hom86
  - Carrier-Evidence: .aw/records/plans/executed/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md

## Scope check

- Over-scope: none. Every listed file is either the repository cutover config, the recovery procedure and test suite created by `50zuw-hom86`, the user-facing lifecycle guide, or the changelog.
- Under-scope: none. Together with prerequisite `99xak-miq88`, every Outcome and Acceptance item of backlog `93cak-vah64` is implemented, documented, and validated.
- Overlap: `docs/artifact-lifecycles.md` and `CHANGELOG.md` are shared documentation files; each edit is one additive paragraph or bullet that the runner's merge-and-revalidate gate reconciles cleanly.

## Required tests / validation

- `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_rejected_review_recovery.py` (`V-03`, `V-05`, with `pytest-randomly` enabled).
- `python3 -m pytest -o addopts="" -q -n auto tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_workflow_bodies_writing_standard.py tests/test_install_config_trailing_newline.py` (`V-05`).
- Bare `python3 -m pytest`, `aw check release-gates --agent`, `aw check all --agent`, and `aw sanitize --agent` (`V-01`, `V-05`).

## Spec / documentation sync

- Updates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` (Sections 1, 7, and 8), `docs/artifact-lifecycles.md#Each step in detail` (under `## 1. Plans (Implementation Plan Documents, .ipd.md)`, Step 6 "Retire"), and `CHANGELOG.md` (`2.0.0 (pending)`).
- Specs: none. Backlog `93cak-vah64` introduces no specification amendment (`34var-nim29` Section 10 governs only the automatic split, owned by Set `splitcov`).

## Open questions

None open on this plan. Implementation shape (`OQ-01` through `OQ-03`) is settled on sibling child `99xak-miq88`, and the recovery procedure layout is settled on prerequisite plan `50zuw-hom86`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste `git diff -- .aw/config/project.json` showing `"retired_plan_gate": "2026-12-19"` under `"cutovers"`, plus `aw check release-gates --agent` and `aw check all --agent` summaries confirming zero `check.superseded-plan-release-gate-dropped` and zero `check.ipd-dependency-retired-target` findings on this repository. Code path: `config.resolve_cutover_date`, `check_engine.check_retired_plan_release_gates`, and `check_engine.evaluate_ipd_dependencies` shipped by prerequisite `99xak-miq88`.
  - Observed evidence:
    ```text
    # git diff -- .aw/config/project.json (valid JSON, single trailing newline verified):
    diff --git a/.aw/config/project.json b/.aw/config/project.json
    index dbd2cc30c..f028ce39a 100644
    --- a/.aw/config/project.json
    +++ b/.aw/config/project.json
    @@ -34,7 +34,8 @@
         "walkthrough_id6": "2026-09-27",
         "setid_length": "2026-10-01",
         "release_gate_at_rest": "2026-10-01",
    -    "graduation_ready": "2026-10-06"
    +    "graduation_ready": "2026-10-06",
    +    "retired_plan_gate": "2026-12-19"
       },
       "ci_checkup_interval_commits": 250,
       "ci_red_exempt_sets": [

    # aw check release-gates --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"release-gates","findings":0,"evidence":["inventory","rules"],"next":"aw releases list"}

    # aw check all --agent (exit 1 due to 3 unrelated pre-existing errors; 0 findings for either new rule):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":60,"findings_by_severity":{"error":3,"warning":0,"info":57},"evidence":["inventory","rules"],...}
    check.superseded-plan-release-gate-dropped findings: 0
    check.ipd-dependency-retired-target findings: 0
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste `git diff -- .aw/system/workflows/plan-review/rejected-plan-recovery.md` showing Section 1, Section 7 (`--supersedes`), and Section 8 moved from Proposed (`93cak-vah64`) to Implemented with passing test names, plus `aw show` status lines for `99xak-miq88`, `37juk-joh93`, and `99rup-tof18`, and `grep -c -P '[\x{2013}\x{2014}]' .aw/system/workflows/plan-review/rejected-plan-recovery.md` printing `0` (`grep -c` exits 1 on zero matches).
  - Observed evidence:
    ```text
    # aw show status lines before editing:
    99xak-miq88: .aw/records/plans/executed/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md (id: 99xak-miq88, status: executed)
    37juk-joh93: .aw/records/plans/pending/20261212-splitcov-00-37juk-joh93-coordinate-set-splitcov-so-an-automatic-split-cannot-retire.ipd.md (id: 37juk-joh93, status: approved; children: 60tay-niz17 executed, 80wip-kot49 approved, 40bas-ted77 reviewed)
    99rup-tof18: .aw/records/plans/pending/20261211-revattention-01-99rup-tof18-expose-review-context-for-plans-in-attention.ipd.md (id: 99rup-tof18, status: reviewed)

    # git diff -- .aw/system/workflows/plan-review/rejected-plan-recovery.md:
    diff --git a/.aw/system/workflows/plan-review/rejected-plan-recovery.md b/.aw/system/workflows/plan-review/rejected-plan-recovery.md
    index 08dbf8a46..2cf9ce851 100644
    --- a/.aw/system/workflows/plan-review/rejected-plan-recovery.md
    +++ b/.aw/system/workflows/plan-review/rejected-plan-recovery.md
    @@ -4,7 +4,7 @@
     ## Scope and labels
    -This procedure applies to a pending Implementation Plan Document (IPD) whose newest review verdict is `REJECT - NEEDS REPLAN` or whose readiness is `no-go`, when the automatic plan split (specification `34var-nim29` Section 10, `review_split.check_split_eligibility`) did not run or refused. Every behavior claim in this file carries one of two labels. **Implemented** means the behavior exists in the toolkit today and names the test in `tests/test_rejected_review_recovery.py` that demonstrates it. **Proposed** means the behavior is not yet built and names the carrier that owns it: backlog `93cak-vah64`, Set `splitcov` (`37juk-joh93`, `60tay-niz17`, `80wip-kot49`, `40bas-ted77`), or plan `99rup-tof18`.
    +This procedure applies to a pending Implementation Plan Document (IPD) whose newest review verdict is `REJECT - NEEDS REPLAN` or whose readiness is `no-go`, when the automatic plan split (specification `34var-nim29` Section 10, `review_split.check_split_eligibility`) did not run or refused. Every behavior claim in this file carries one of two labels. **Implemented** means the behavior exists in the toolkit today and names the test in `tests/test_rejected_review_recovery.py` that demonstrates it (and may also cite supplementary unit coverage in `tests/test_retired_plan_orphan_checks.py`). **Proposed** means the behavior is not yet built and names the still-open carrier that owns it: Set `splitcov` (`37juk-joh93`, `80wip-kot49`, `40bas-ted77`; child `60tay-niz17` is executed) or plan `99rup-tof18`.
    @@ -94,7 +94,8 @@ This checklist applies to **Redesign** and to a hand **Split**. Complete every i
    -   - If the original carried a release gate that was not inherited from its source, run `aw ipd set <status> <repl> --blocks-release <release>`.
    +   - Link the replacement to the original with `aw ipd set <status> <repl> --supersedes <orig>` (or `aw set <status> <repl> --supersedes <orig>`). This command records `supersedes: <orig>` in the replacement metadata log and inherits `blocks_release` from `<orig>` automatically unless the replacement already carries a release gate or you pass `--blocks-release` explicitly (**Implemented**, demonstrated by `test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes` in `tests/test_rejected_review_recovery.py`, with supplementary unit coverage in `tests/test_retired_plan_orphan_checks.py`).
    +   - If you need a different release gate or want to override inheritance, pass `--blocks-release <release>` (or `--blocks-release -` to clear the gate) explicitly.
    @@ -102,7 +103,7 @@ This checklist applies to **Redesign** and to a hand **Split**. Complete every i
    -   (**Implemented**, demonstrated by `test_manual_replacement_stays_traceable_until_it_ships` in `tests/test_rejected_review_recovery.py`.)
    +   (**Implemented**, demonstrated by `test_manual_replacement_stays_traceable_until_it_ships` in `tests/test_rejected_review_recovery.py`.) When retiring a gate-only superseded plan with no replacement gate, de-gate it explicitly with `aw ipd set superseded <orig> --blocks-release - --message "<reason>"` so `check.superseded-plan-release-gate-dropped` does not report a dropped gate.
    @@ -110,15 +111,15 @@ This checklist applies to **Redesign** and to a hand **Split**. Complete every i
    -**Proposed** (carrier backlog `93cak-vah64`): a single-step transfer verb or `--supersedes` setter that moves links and writes the registered `supersedes` metadata field does not exist yet. Run the commands above in order until `93cak-vah64` ships.
    -
     ## Retiring a plan that carries a gate or dependents
    -3. **Proposed** (carrier backlog `93cak-vah64`; current behavior characterized by **Implemented** tests `test_known_gap_gate_only_plan_leaves_release_blockers` and `test_manual_replacement_stays_traceable_until_it_ships` in `tests/test_rejected_review_recovery.py`): ...
    +3. **Implemented** (`test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes` and `test_retired_dependency_target_is_flagged_until_dependent_retargets` in `tests/test_rejected_review_recovery.py`, with supplementary unit coverage in `tests/test_retired_plan_orphan_checks.py`): two error-level checks guard plans that carry only a release gate or have downstream dependents:
    +   - `check.superseded-plan-release-gate-dropped` (in `aw check release-gates` and `aw check all`, gated by `cutovers.retired_plan_gate`) flags a superseded gate-only plan whose `blocks_release` has no live or executed successor linked through `supersedes` or `split_from`. Link the replacement with `aw ipd set <status> <repl> --supersedes <orig>` (which inherits `blocks_release` automatically unless overridden), or de-gate the superseded plan explicitly with `aw ipd set superseded <orig> --blocks-release - --message "<reason>"` when no replacement gate applies.
    +   - `check.ipd-dependency-retired-target` (in `aw check plans`, `aw check all`, `aw ipd lint`, runner preflight, and the pre-commit dependency hook) flags any live plan carrying an `executed:<retired id6>` edge to a `superseded` or `not-executed` plan before any run. Retarget each affected dependent with `aw ipd dependencies set <dependent> <edges>`.
    @@ -134,4 +135,4 @@
    -... **Proposed** (carrier Set `splitcov`: `37juk-joh93`, `60tay-niz17`, `80wip-kot49`, `40bas-ted77`): ...
    +... **Proposed** (carrier Set `splitcov`: `37juk-joh93`, `80wip-kot49`, `40bas-ted77`; child `60tay-niz17` is executed): ...

    # grep -c -P '[\x{2013}\x{2014}]' .aw/system/workflows/plan-review/rejected-plan-recovery.md:
    0
    exit=1
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the full `python3 -m pytest -o addopts="" -v tests/test_rejected_review_recovery.py` output (with `pytest-randomly` seed visible) showing 0 failures, 0 errors, and 0 skips, including the updated gate-only supersession test (`check.superseded-plan-release-gate-dropped` then cleared via `--supersedes`) and the live dependent retired-target test (`check.ipd-dependency-retired-target` then cleared via `aw ipd dependencies set`), and confirming that every test function name cited in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` Section 8 appears as `PASSED`. Code path: `tests/test_rejected_review_recovery.py` driving `agent_workflows.cli.main` via `tests.support.run_cli_inproc`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v --durations=5 tests/test_rejected_review_recovery.py
    Using --randomly-seed=3951360335
    collected 9 items

    tests/test_rejected_review_recovery.py::test_rollback_restores_the_original_as_a_release_blocker PASSED [ 11%]
    tests/test_rejected_review_recovery.py::test_manual_replacement_stays_traceable_until_it_ships PASSED [ 22%]
    tests/test_rejected_review_recovery.py::test_source_closes_once_the_replacement_is_executed PASSED [ 33%]
    tests/test_rejected_review_recovery.py::test_unavailable_record_is_reported_not_guessed PASSED [ 44%]
    tests/test_rejected_review_recovery.py::test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes PASSED [ 55%]
    tests/test_rejected_review_recovery.py::test_retired_dependency_target_is_flagged_until_dependent_retargets PASSED [ 66%]
    tests/test_rejected_review_recovery.py::test_only_a_new_review_clears_a_rejected_plan PASSED [ 77%]
    tests/test_rejected_review_recovery.py::test_superseding_the_original_does_not_close_its_source PASSED [ 88%]
    tests/test_rejected_review_recovery.py::test_abandonment_keeps_the_gate_visible PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    9 passed in 3.59s (exit 0)

    # All Section 8 cited tests appear as PASSED:
    # - test_superseding_the_original_does_not_close_its_source
    # - test_abandonment_keeps_the_gate_visible
    # - test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes
    # - test_retired_dependency_target_is_flagged_until_dependent_retargets
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste `git diff -- docs/artifact-lifecycles.md CHANGELOG.md` showing the Retire paragraph and the `- Added:` bullet naming `93cak-vah64`, `--supersedes`, `check.superseded-plan-release-gate-dropped`, and `check.ipd-dependency-retired-target`, plus `git diff -U0 -- docs/artifact-lifecycles.md CHANGELOG.md | grep -E '^\+' | grep -c -P '[\x{2013}\x{2014}]'` printing `0` (`grep -c` exits 1 on zero matches).
  - Observed evidence:
    ```text
    diff --git a/CHANGELOG.md b/CHANGELOG.md
    index 5484fa660..bc5b68f8f 100644
    --- a/CHANGELOG.md
    +++ b/CHANGELOG.md
    @@ -24,6 +24,8 @@ now under way. The direction of the 2.x line (in progress, not all shipped in th
     Major storage-layout boundary. The logical model (D126-D129) was superseded by the PHYSICAL `.aw/` hierarchy specified in `20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md` (D130, D134-D137), which the framework now implements and has migrated its own repository onto:

    +- Added: `--supersedes <id6|->` on `aw ipd set` and `aw set` (with atomic pre-flight validation and automatic `blocks_release` inheritance unless overridden or already set) plus two error-level retired-plan orphan checks: `check.superseded-plan-release-gate-dropped` (in `aw check release-gates` and `aw check all`, gated by `cutovers.retired_plan_gate` stamped in `.aw/config/project.json`) flags a superseded gate-only plan whose release gate has no live or executed successor via `supersedes` or `split_from` unless explicitly de-gated with `--blocks-release -`, and `check.ipd-dependency-retired-target` (in `aw check plans`, `aw check all`, `aw ipd lint`, runner preflight, and the pre-commit dependency hook) flags any live plan carrying an `executed:` edge to a `superseded` or `not-executed` plan before any run. Updates `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `tests/test_rejected_review_recovery.py`, and `docs/artifact-lifecycles.md` to move both checks from proposed to implemented behavior (resolving backlog `93cak-vah64`, Set `retorphan`: plans `99xak-miq88` and `12sid-qiw71`).
    +
     - Added: manual recovery procedure for rejected plan reviews outside the automatic split in `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, ...

    diff --git a/docs/artifact-lifecycles.md b/docs/artifact-lifecycles.md
    index 70413bbca..47a621196 100644
    --- a/docs/artifact-lifecycles.md
    +++ b/docs/artifact-lifecycles.md
    @@ -196,6 +196,18 @@ while the plan still reads `approved`.
        which append the transition event, update the front-matter mirror, and move the file. Never file
        an un-run plan under `executed/`.

    +   When you replace a plan by hand, link the replacement with
    +   `aw ipd set <status> <replacement-id6> --supersedes <original-id6>` (or
    +   `aw set <status> <replacement-id6> --supersedes <original-id6>`). This command records
    +   `supersedes` in the replacement metadata log and inherits `blocks_release` from `<original-id6>`
    +   unless the replacement already sets a release gate or you pass `--blocks-release` explicitly
    +   (use `--blocks-release -` on the superseded plan when de-gating with no replacement gate).
    +   `aw check` reports two error rules for orphaned obligations:
    +   `check.superseded-plan-release-gate-dropped` flags a post-cutover superseded gate-only plan
    +   (`blocks_release` without `from_backlog`) that has no live or executed successor via `supersedes`
    +   or `split_from`, and `check.ipd-dependency-retired-target` flags any live plan carrying an
    +   `executed:` dependency edge to a `superseded` or `not-executed` plan before any run.
    +

    # git diff -U0 -- docs/artifact-lifecycles.md CHANGELOG.md | grep -E '^\+' | grep -c -P '[\x{2013}\x{2014}]':
    0
    exit=1
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the `aw show` status lines confirming `99xak-miq88` and `50zuw-hom86` are `executed`; a table mapping all three backlog `93cak-vah64` Acceptance items to passing tests and updated docs (re-derived from `-v` output); the targeted pytest summary lines; the bare `python3 -m pytest` summary line (0 failures); `aw check release-gates --agent` and `aw check all --agent` confirming zero findings for either new rule; `aw sanitize --agent` (`outcome: clean`); `git diff --cached --name-only` taken before `aw commit 12sid-qiw71`; and `git show --stat HEAD` showing only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/12sid-qiw71.jsonl`.
  - Observed evidence:
    | Backlog `93cak-vah64` Acceptance criterion | Passing behavioral tests (from `-v` output) | Updated docs / config |
    |---|---|---|
    | 1. Superseding a gate-only (`blocks_release`) plan produces a finding naming the plan and dropped gate unless a live successor carries the gate | `tests/test_rejected_review_recovery.py::test_superseded_gate_only_plan_is_flagged_until_replacement_links_with_supersedes` (`PASSED`); `tests/test_retired_plan_orphan_checks.py::test_superseded_gate_only_plan_flags_dropped_release_gate`, `test_supersedes_inherits_release_gate_and_satisfies_check`, `test_untyped_aw_set_supersedes_inherits_release_gate`, `test_shipped_successor_keeps_superseded_origin_clean`, `test_chained_supersession_and_subsequent_gate_loss`, `test_supersedes_cycle_terminates_and_flags_dropped_gate`, `test_explicit_degate_and_split_from_and_exemptions`, `test_cutover_grandfathering_and_sync_cutovers_on_install`, `test_supersedes_clear_override_and_validation_refusals` (`PASSED`) | `.aw/config/project.json` (`cutovers.retired_plan_gate: "2026-12-19"`), `.aw/system/workflows/plan-review/rejected-plan-recovery.md` (Sections 1, 7, 8), `docs/artifact-lifecycles.md` (Step 6 "Retire"), `CHANGELOG.md` |
    | 2. A live plan with an `executed:` edge to a `superseded` or `not-executed` plan produces a finding before any run | `tests/test_rejected_review_recovery.py::test_retired_dependency_target_is_flagged_until_dependent_retargets` (`PASSED`); `tests/test_retired_plan_orphan_checks.py::test_retired_dependency_target_detected_across_all_surfaces` (`PASSED`) | `.aw/system/workflows/plan-review/rejected-plan-recovery.md` (Sections 1, 8), `docs/artifact-lifecycles.md` (Step 6 "Retire"), `CHANGELOG.md` |
    | 3. `docs/` or the recovery procedure written by `50zuw-hom86` moves these items from proposed to implemented behavior | Verified via `V-02`, `V-04`, and zero em/en dashes in `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `docs/artifact-lifecycles.md`, and `CHANGELOG.md` | `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `docs/artifact-lifecycles.md`, `CHANGELOG.md` |

    ```text
    # 1. Prerequisite status confirmation (aw show):
    99xak-miq88: .aw/records/plans/executed/20261219-retorphan-01-99xak-miq88-add-supersedes-flag-and-checks-for-dropped-release-gates-and.ipd.md (id: 99xak-miq88, status: executed)
    50zuw-hom86: .aw/records/plans/executed/20261213-revrecover-01-50zuw-hom86-define-and-test-the-manual-recovery-procedure-for-a-rejected.ipd.md (id: 50zuw-hom86, status: executed)

    # 2. Targeted pytest suites:
    $ python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_rejected_review_recovery.py
    Using --randomly-seed=2025028276
    collected 19 items
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    19 passed in 6.39s (exit 0)

    $ python3 -m pytest -o addopts="" -q -n auto tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_workflow_bodies_writing_standard.py tests/test_install_config_trailing_newline.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    111 passed in 5.48s (exit 0)

    # 3. Bare full pytest suite (exit 0, within 30.00s core wall-time budget):
    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3651 passed, 1 skipped, 7 warnings in 24.24s (exit 0)

    # 4. aw check release-gates --agent and aw check all --agent:
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"release-gates","findings":0,"evidence":["inventory","rules"],"next":"aw releases list"}
    {"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"findings","exit":1,"verified":true,"complete":true,"target":"all","findings":60,"findings_by_severity":{"error":3,"warning":0,"info":57},"evidence":["inventory","rules"],...}
    check.superseded-plan-release-gate-dropped findings: 0
    check.ipd-dependency-retired-target findings: 0

    # 5. aw sanitize --agent (exit 0):
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12357,"findings":0,"evidence":["leak-scan"],"next":null}

    # 6. Pre-commit staged check before aw commit 12sid-qiw71:
    git diff --cached --name-only: (empty)

    # 7. Post-commit git show --stat HEAD (work commit 0a021fe69f6ea0a2a24433f396a372c81fe82f04):
    0a021fe69f6ea0a2a24433f396a372c81fe82f04 Stamp retired_plan_gate cutover, update recovery docs and tests, and sync lifecycle docs (12sid-qiw71)
     .aw/config/project.json                            |   3 +-
     .../plan-review/rejected-plan-recovery.md          |  15 +-
     CHANGELOG.md                                       |   2 +
     docs/artifact-lifecycles.md                        |  12 ++
     tests/test_rejected_review_recovery.py             | 156 +++++++++++++++++++--
     5 files changed, 171 insertions(+), 17 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 12sid-qiw71`) or an authorized automated clear (`status: auto-approved`), and after both prerequisites `99xak-miq88` and `50zuw-hom86` reach `executed` (recorded in `item_dependencies`). Open questions: none open on this plan. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 12sid-qiw71`): `.aw/config/project.json`, `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `tests/test_rejected_review_recovery.py`, `docs/artifact-lifecycles.md`, `CHANGELOG.md`, plus this plan (and implicitly `.aw/records/meta/12sid-qiw71.jsonl`). Justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim a check passed without running it. Commit exclusively through `aw commit 12sid-qiw71 -- <paths>`; never push without explicit human instruction. Lifecycle ownership: when running inside an isolated runner lane (`AW_EXECUTION_ROLE=worker`), mark `E-*` performed, record `V-*` pass with pasted evidence, commit, and stop so the runner owns `aw ipd finalize`; in a standalone hand-run session, run `aw ipd begin 12sid-qiw71 --actor <agent/model>` before editing and finalize via `aw ipd finalize 12sid-qiw71 --actor <agent/model> --message "<summary>" --apply` after `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
