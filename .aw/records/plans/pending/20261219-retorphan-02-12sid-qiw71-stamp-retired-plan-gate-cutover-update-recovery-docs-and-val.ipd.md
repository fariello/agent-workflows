---
id: 12sid-qiw71
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/12sid-qiw71.jsonl; use `aw show 12sid-qiw71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stamp retired-plan gate cutover, update recovery docs, and validate Set retorphan

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Activate `cutovers.retired_plan_gate` in this repository, update the manual rejected-plan recovery procedure, recovery tests, lifecycle documentation, and changelog so both obligations of backlog `93cak-vah64` move from proposed to implemented behavior, and run whole-Set validation against every backlog `93cak-vah64` Acceptance criterion. This plan executes after sibling child `99xak-miq88` (which implements `--supersedes`, `check.superseded-plan-release-gate-dropped`, and `check.ipd-dependency-retired-target`) and after plan `50zuw-hom86` (which creates `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and `tests/test_rejected_review_recovery.py`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Activate cutover in this repository

- [ ] E-01 Stamp `"retired_plan_gate": "2026-12-19"` into `.aw/config/project.json` under `"cutovers"`.
  1. Edit `.aw/config/project.json` to add `"retired_plan_gate": "2026-12-19"` inside the `"cutovers"` object, keeping valid JSON formatting and a single trailing newline.
  2. Run `aw check release-gates --agent` and `aw check all --agent` to confirm that zero `check.superseded-plan-release-gate-dropped` findings and zero `check.ipd-dependency-retired-target` findings appear on this repository (confirming that all 12 historical `2026-08-31` through `2026-11-25` gate-only superseded plans are grandfathered and `not-executed` plans such as `69xaf-fov13` are untouched).
  - Depends on: none
  - Expected outcome: `.aw/config/project.json` contains `"retired_plan_gate": "2026-12-19"` under `"cutovers"`, ends with a trailing newline, and both `aw check release-gates --agent` and `aw check all --agent` report zero findings for either new rule.
  - Execution state: pending

### Task group 2: Update recovery procedure and recovery tests

- [ ] E-02 Update `.aw/system/workflows/plan-review/rejected-plan-recovery.md` (created by prerequisite plan `50zuw-hom86`) per `.aw/system/workflows/technical-writing/technical-writing.md`, using no em or en dashes.
  1. Before editing, run `aw show 99xak-miq88`, `aw show 37juk-joh93`, and `aw show 99rup-tof18` so every Implemented versus Proposed label in the file reflects live repository status.
  2. In Section 1 ("Scope and labels"), remove backlog `93cak-vah64` from the list of open proposed carriers because its behaviors are now implemented (keeping any still-unexecuted carriers from `37juk-joh93` or `99rup-tof18`, or stating that no open proposed carriers remain if all have reached `executed`), and keep the **Implemented** definition aligned with Section 8 (every Implemented claim names the demonstrating test in `tests/test_rejected_review_recovery.py`, and may additionally cite supplementary unit coverage in `tests/test_retired_plan_orphan_checks.py`).
  3. In Section 7 ("Replacement checklist"), add `aw ipd set <status> <repl> --supersedes <orig>` to the replacement commands, stating that it records `supersedes` and inherits `blocks_release` from `<orig>` unless `--blocks-release` is passed explicitly, and noting `--blocks-release -` when explicitly de-gating a superseded plan with no replacement gate.
  4. In Section 8 ("Retiring a plan that carries a gate or dependents"), change the third bullet from **Proposed, carrier `93cak-vah64`** to **Implemented**, naming the exact test function names implemented in `tests/test_rejected_review_recovery.py` by `E-03` (plus supplementary coverage in `tests/test_retired_plan_orphan_checks.py`) that demonstrate both checks:
     - `check.superseded-plan-release-gate-dropped` (in `aw check release-gates` and `aw check all`, gated by `cutovers.retired_plan_gate`) flags a superseded gate-only plan whose `blocks_release` has no live or executed successor via `supersedes` or `split_from`;
     - `check.ipd-dependency-retired-target` (in `aw check plans`, `aw check all`, `aw ipd lint`, runner preflight, and the pre-commit dependency hook) flags a live plan carrying an `executed:<retired id6>` edge to a `superseded` or `not-executed` plan before any run.
  - Depends on: E-01
  - Expected outcome: `.aw/system/workflows/plan-review/rejected-plan-recovery.md` moves both `93cak-vah64` behaviors from Proposed to Implemented, names the exact `tests/test_rejected_review_recovery.py` tests written in `E-03`, documents `--supersedes`, keeps the ten-section order and Mermaid diagram intact, and contains zero em or en dashes.
  - Execution state: pending

- [ ] E-03 Update `tests/test_rejected_review_recovery.py` (created by prerequisite plan `50zuw-hom86`) to assert the implemented orphan-check behavior instead of the superseded known-gap characterization.
  1. Add `"retired_plan_gate": "2026-01-01"` to the fixture's `.aw/config/project.json` `cutovers` object.
  2. Update `test_known_gap_gate_only_plan_leaves_release_blockers` (updating its docstring and assertions, or renaming it to match the implemented claim named in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` Section 8) so it verifies that:
     - superseding a plan carrying only `blocks_release: next` removes it from `aw attention` release-blockers AND causes `aw check all` to exit non-zero naming the plan ID, `next`, and `check.superseded-plan-release-gate-dropped`;
     - linking a live replacement via `aw ipd set to-review <repl> --supersedes <orig>` inherits `blocks_release: next`, shows `<repl>` in `aw attention` release-blockers, and makes `aw check all` conform.
  3. Add a test in `tests/test_rejected_review_recovery.py` verifying that a live dependent carrying `executed:<orig01>` causes `aw check all` to fail with `check.ipd-dependency-retired-target` before any run once `<orig01>` is retired (`superseded` or `not-executed`), and that retargeting via `aw ipd dependencies set <dep> executed:<repl>` makes `aw check all` conform.
  - Depends on: E-02
  - Expected outcome: Every test in `tests/test_rejected_review_recovery.py` passes with 0 failures, 0 errors, and 0 skips, and every Implemented claim in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` names an existing passing test.
  - Execution state: pending

### Task group 3: Lifecycle docs, changelog, and whole-Set validation

- [ ] E-04 Update `docs/artifact-lifecycles.md` and `CHANGELOG.md` per `.aw/system/workflows/technical-writing/technical-writing.md`, using no em or en dashes.
  1. In `docs/artifact-lifecycles.md`, under `## 1. Plans (Implementation Plan Documents, .ipd.md)` -> `### Each step in detail` -> Step 6 ("Retire"), add one concise paragraph documenting that operators replacing a plan by hand link the replacement with `aw ipd set <status> <replacement-id6> --supersedes <original-id6>` (which inherits `blocks_release` unless overridden), and that `aw check` flags both a superseded gate-only plan without a live or executed successor (`check.superseded-plan-release-gate-dropped`) and any live plan with an `executed:` edge to a `superseded` or `not-executed` plan (`check.ipd-dependency-retired-target`).
  2. In `CHANGELOG.md` under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`, add one `- Added:` bullet naming `--supersedes` (with `blocks_release` inheritance), `check.superseded-plan-release-gate-dropped`, `check.ipd-dependency-retired-target`, `cutovers.retired_plan_gate`, and backlog `93cak-vah64`. If the `50zuw-hom86` changelog bullet states that those cases remain open under `93cak-vah64`, leave that historical bullet intact or cross-reference the new bullet without removing `50zuw-hom86`'s entry.
  - Depends on: E-02
  - Expected outcome: Both `docs/artifact-lifecycles.md` and `CHANGELOG.md` accurately describe the implemented behavior and contain zero em or en dashes on any added or edited line.
  - Execution state: pending

- [ ] E-05 Run whole-Set validation against every backlog `93cak-vah64` Acceptance criterion and commit path-scoped with `aw commit 12sid-qiw71 -- <paths>`.
  1. Run `aw show 99xak-miq88` and `aw show 50zuw-hom86` to confirm both prerequisites reached `executed`.
  2. Run `python3 -m pytest -o addopts="" -v tests/test_retired_plan_orphan_checks.py tests/test_rejected_review_recovery.py` and `python3 -m pytest -o addopts="" -q -n auto tests/test_check_engine_release_gate.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py tests/test_severity_tier_contract.py tests/test_check_engine_spec_criteria.py tests/test_workflow_bodies_writing_standard.py tests/test_install_config_trailing_newline.py`.
  3. Run bare `python3 -m pytest`, `aw check release-gates --agent`, `aw check all --agent`, and `aw sanitize --agent`.
  4. Verify zero em or en dashes in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` and on added lines of `git diff -U0 -- docs/artifact-lifecycles.md CHANGELOG.md`.
  5. Verify `git diff --cached --name-only` is clean of unrelated paths, then commit only the declared `scope_paths` plus this plan via `aw commit 12sid-qiw71 -- <paths>`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every targeted and full-suite test passes with 0 failures; every backlog `93cak-vah64` Acceptance item maps to passing behavioral evidence; `aw check release-gates --agent` and `aw check all --agent` report zero findings for either new rule; `aw sanitize --agent` reports `outcome: clean`; one path-scoped commit lands in the lane worktree.
  - Execution state: pending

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

- [ ] V-01 validates E-01
  - Required evidence: Paste `git diff -- .aw/config/project.json` showing `"retired_plan_gate": "2026-12-19"` under `"cutovers"`, plus `aw check release-gates --agent` and `aw check all --agent` summaries confirming zero `check.superseded-plan-release-gate-dropped` and zero `check.ipd-dependency-retired-target` findings on this repository. Code path: `config.resolve_cutover_date`, `check_engine.check_retired_plan_release_gates`, and `check_engine.evaluate_ipd_dependencies` shipped by prerequisite `99xak-miq88`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste `git diff -- .aw/system/workflows/plan-review/rejected-plan-recovery.md` showing Section 1, Section 7 (`--supersedes`), and Section 8 moved from Proposed (`93cak-vah64`) to Implemented with passing test names, plus `aw show` status lines for `99xak-miq88`, `37juk-joh93`, and `99rup-tof18`, and `grep -c -P '[\x{2013}\x{2014}]' .aw/system/workflows/plan-review/rejected-plan-recovery.md` printing `0` (`grep -c` exits 1 on zero matches).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste the full `python3 -m pytest -o addopts="" -v tests/test_rejected_review_recovery.py` output (with `pytest-randomly` seed visible) showing 0 failures, 0 errors, and 0 skips, including the updated gate-only supersession test (`check.superseded-plan-release-gate-dropped` then cleared via `--supersedes`) and the live dependent retired-target test (`check.ipd-dependency-retired-target` then cleared via `aw ipd dependencies set`), and confirming that every test function name cited in `.aw/system/workflows/plan-review/rejected-plan-recovery.md` Section 8 appears as `PASSED`. Code path: `tests/test_rejected_review_recovery.py` driving `agent_workflows.cli.main` via `tests.support.run_cli_inproc`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste `git diff -- docs/artifact-lifecycles.md CHANGELOG.md` showing the Retire paragraph and the `- Added:` bullet naming `93cak-vah64`, `--supersedes`, `check.superseded-plan-release-gate-dropped`, and `check.ipd-dependency-retired-target`, plus `git diff -U0 -- docs/artifact-lifecycles.md CHANGELOG.md | grep -E '^\+' | grep -c -P '[\x{2013}\x{2014}]'` printing `0` (`grep -c` exits 1 on zero matches).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste the `aw show` status lines confirming `99xak-miq88` and `50zuw-hom86` are `executed`; a table mapping all three backlog `93cak-vah64` Acceptance items to passing tests and updated docs (re-derived from `-v` output); the targeted pytest summary lines; the bare `python3 -m pytest` summary line (0 failures); `aw check release-gates --agent` and `aw check all --agent` confirming zero findings for either new rule; `aw sanitize --agent` (`outcome: clean`); `git diff --cached --name-only` taken before `aw commit 12sid-qiw71`; and `git show --stat HEAD` showing only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/12sid-qiw71.jsonl`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 12sid-qiw71`) or an authorized automated clear (`status: auto-approved`), and after both prerequisites `99xak-miq88` and `50zuw-hom86` reach `executed` (recorded in `item_dependencies`). Open questions: none open on this plan. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths`, inspect with `aw show 12sid-qiw71`): `.aw/config/project.json`, `.aw/system/workflows/plan-review/rejected-plan-recovery.md`, `tests/test_rejected_review_recovery.py`, `docs/artifact-lifecycles.md`, `CHANGELOG.md`, plus this plan (and implicitly `.aw/records/meta/12sid-qiw71.jsonl`). Justify any edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; never claim a check passed without running it. Commit exclusively through `aw commit 12sid-qiw71 -- <paths>`; never push without explicit human instruction. Lifecycle ownership: when running inside an isolated runner lane (`AW_EXECUTION_ROLE=worker`), mark `E-*` performed, record `V-*` pass with pasted evidence, commit, and stop so the runner owns `aw ipd finalize`; in a standalone hand-run session, run `aw ipd begin 12sid-qiw71 --actor <agent/model>` before editing and finalize via `aw ipd finalize 12sid-qiw71 --actor <agent/model> --message "<summary>" --apply` after `aw ipd lint --phase pre-transition` conforms (never use raw `git mv` to `executed/`).
