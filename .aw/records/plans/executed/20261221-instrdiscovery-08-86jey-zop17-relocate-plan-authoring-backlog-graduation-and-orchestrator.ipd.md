---
id: 86jey-zop17
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/86jey-zop17.jsonl; use `aw show 86jey-zop17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate plan-authoring, backlog-graduation, and orchestrator-coverage detail

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate detailed backlog-graduation, Implementation Plan Document (IPD) authoring, attestation anti-forgery, orchestrator-checklist, and specification-amendment prose out of `agent_workflows/engine.py::agents_pointer_prose` into `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md`, while keeping concise triggers, non-negotiable approval and attestation boundaries, and direct procedure links immediately visible in `AGENTS.md` (backlog `40web-nos22` requirements R2 and R3, acceptance items A2 and A3). Synchronize `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py` in the same change.

```mermaid
flowchart LR
    A["AGENTS.md concise plan, backlog, and attestation trigger"] --> B[".aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md (authoring tools, anti-forgery attestation, completion gate)"]
    A --> C[".aw/system/workflows/templates/plans-README.md (backlog graduation, orchestrator checklist, spec amendment)"]
    B --> D["Updated coverage, retirement, and W2/W8/W10 walk-test suites"]
    C --> D
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Relocate detailed plan and graduation rules into shipped destinations

- [x] E-01 Move detailed plan-authoring, backlog-graduation, attestation, orchestrator-ownership, and specification-amendment obligations into `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md`.
  1. Consult `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) for every obligation owned by `86jey-zop17` from `Acting on a backlog item (graduate / implement / execute)` (1,642 bytes) and `Authoring and executing IPDs` (5,765 bytes in `aw` layout, 5,754 bytes in `legacy` layout).
  2. In `.aw/system/workflows/templates/plans-README.md` (installed verbatim to `.aw/records/plans/README.md` in `aw` targets and `.agents/plans/README.md` in `legacy` targets; keep target-neutral with zero AW-only tokens and zero em/en dashes), add complete, authoritative coverage of:
     - (a) The five-step backlog graduation contract: spec approval attestation (`aw specs set <path> --status approved --by-human --message ...`), review-ready `to-review` plans with `E-*`/`V-*` bijection and concrete `V-*` evidence, `--from-backlog` / `--blocks-release` provenance inheritance, resolving blocking open questions from repository evidence, and setting `graduated` (never `done`) only once every plan is `to-review` or later, lints, and, for an orchestrator, passes `aw ipd coverage <id6>` (`aw backlog set graduated` refuses otherwise).
     - (b) The orchestrator checklist and retirement rule (`AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN`): an Order-0 orchestrator carries `CONFIRM <child-id6> REACHED <status>` rows and no childless work; the runner retires an orchestrator once every child has reached a terminal status (`executed`, `superseded`, or `not-executed`) and skips the pre-transition E/V checkpoint; add a child plan rather than deleting parent checklist rows; never introduce stale `executed`-only retirement claims.
     - (c) The specification-amendment contract (`A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT`): list every touched `.spec.md` file in `Scope-Paths` (announced pre-run and reconciled at run end by both runners) and explain why in `## Spec / documentation sync`.
  3. In `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (keeping zero em/en dashes and zero AW-only tokens), add complete, authoritative coverage of:
     - (a) Tool-owned authoring (`aw ipd scaffold`, `aw ipd sync`, `aw ipd lint`).
     - (b) The anti-forgery attestation contract: never write `readiness` by hand or hand-edit `.aw/records/meta/<id6>.jsonl` (repair drift only via `aw meta repair <id6>`), and never forge `approval` (`aw ipd set approved <id6> --by-human`), `V-*` `Observed evidence`, or `Execution state: performed`.
     - (c) The completion gate requiring `aw ipd lint --phase pre-transition` conformance and pasted validation evidence before claiming done or moving a plan to `executed/`.
  - Depends on: none
  - Expected outcome: Both `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` carry every relocated obligation cleanly in both `aw` and `legacy` installs with zero em/en dashes, zero AW-only tokens, and zero loss of obligation strength.
  - Execution state: performed

### Task group 2: Shorten plan/backlog subsections in engine.py and regenerate AGENTS.md

- [x] E-02 Replace the verbose `Acting on a backlog item` and `Authoring and executing IPDs` prose in `agent_workflows/engine.py::agents_pointer_prose` with concise triggers and hard prohibitions, then run `python3 -m tools.regen_agents_block`.
  1. Retain immediately visible prohibitions and positive commands in `agents_pointer_prose` (replacing 7,407 baseline bytes in `aw` layout and 7,396 baseline bytes in `legacy` layout; re-derived from `baseline_control.json`):
     - (a) Backlog graduation and plan authoring: when graduating a backlog item or authoring plans and specs, use `aw ipd scaffold --from-backlog <id6>`, write review-ready `to-review` plans with `aw ipd sync` and `aw ipd lint`, run `aw ipd coverage <id6>` on orchestrators, set `graduated` (not `done`) only once every plan is `to-review` or later and passes lint and coverage, and read `{plans_dir}/README.md` before drafting.
     - (b) Plan execution, attestation, and spec edits: before executing or transitioning a plan, follow `{workflows_dir}/ipd-lifecycle/ipd-lifecycle.md`; never forge `readiness`, human `approval`, `Observed evidence`, or `Execution state: performed`; put all Set work in child plans; declare any `.spec.md` edits in `Scope-Paths`.
  2. Preserve layout-parameterized paths (`{workflows_dir}`, `{plans_dir}`) for both `aw` and `legacy` layouts, keep the `The runners own ordering, isolation, and orchestrators` subsection untouched (owned by Order 09 `11juh-hev88`), and keep zero AW-only tokens or em/en dashes (`tests/test_agents_block_target_neutral.py`).
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` in the same change so `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` passes.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose("aw")` shrinks by at least 6,000 UTF-8 bytes across these two subsections (with equivalent >= 6,000-byte reduction in `legacy` layout) while keeping every approval, attestation, graduation, and orchestrator trigger visible in `AGENTS.md`, and `AGENTS.md` and `.aw/system/managed-sections.json` are synchronized.
  - Execution state: performed

### Task group 3: Update delivery tests and verify W2, W8, and W10 offline reachability

- [x] E-03 Update `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py` to verify both the compact entry triggers and the relocated authoritative rules across both layouts.
  1. In `tests/test_authoring_coverage_guidance.py`, update `AgentsPointerProseGuidanceTests.test_agents_pointer_prose_contains_coverage_guidance` and `FreshInstallManagedBlockTests.test_fresh_install_writes_agents_md_with_precondition` so they assert: (a) the concise `aw ipd coverage <id6>` and `graduated` trigger remains in `engine.agents_pointer_prose` and installed `AGENTS.md` for both `aw` and `legacy` layouts (and `"The verdict is CACHED"` remains absent), and (b) the full graduation precondition is present in installed `plans/README.md` (keeping the runner-subsection `"may RETIRE"` and `"The refusal QUOTES each uncovered passage."` assertions intact until Order 09 `11juh-hev88` relocates them).
  2. In `tests/test_orchestrator_retirement.py`, update `RetirementDocumentationMatchesCodeTests.test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts` and `RetirementDocumentationMatchesCodeTests.test_fresh_install_writes_terminal_child_retirement_guidance` so the relocated `"AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN"` paragraph and its `"the runner RETIRES an orchestrator once every child has reached a terminal status (\`executed\`, \`superseded\`, or \`not-executed\`)"` clause are asserted against installed `plans/README.md` (with zero em/en dashes and zero stale `executed`-only wording), while preserving the two runner-subsection assertions (`WHAT THE RUNNER DOES FOR YOU` and `WHAT RETIREMENT DELIBERATELY REFUSES`) on `agents_pointer_prose` until Order 09 (`11juh-hev88`) relocates them.
  3. In `tests/test_walktest_offline.py`, add behavioral live-generator assertions (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) confirming W2 (plan review trigger and role boundary), W8 (broken procedure detection), and W10 (backlog-to-plan trigger and link to `plans/README.md` and `ipd-lifecycle.md`) resolve cleanly in both `aw` and `legacy` layouts. Mark fast tests `@pytest.mark.core` and keep every new test case under 2.0 seconds (`0 unlisted slow tests`).
  4. Run `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, `tests/test_walktest_offline.py`, `tests/test_agents_section_records.py`, `tests/test_agents_block_target_neutral.py` (marked `@pytest.mark.slow`, run explicitly with `-o addopts=""`), `tests/test_records_readme_pointers.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check`, and `aw doctor --json`.
  - Depends on: E-02
  - Expected outcome: Every updated test suite (with 0 unlisted slow tests in `tests/test_walktest_offline.py`), `mypy`, bare `pytest`, `aw check`, and `aw doctor --json` (zero `doctor.dangling-doc-reference` findings) pass with zero regressions and measured byte savings recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_authoring_coverage_guidance.py` and `tests/test_orchestrator_retirement.py` assert substrings across BOTH the subsections relocated here (`Acting on a backlog item` and `Authoring and executing IPDs`) and the runner subsection owned by Order 09 (`11juh-hev88`). Update only the assertions for this plan's relocated paragraphs and leave the runner-subsection assertions intact for `11juh-hev88`.
- Always run `python3 -m tools.regen_agents_block` after editing `agent_workflows/engine.py::agents_pointer_prose`.
- `.aw/system/workflows/templates/plans-README.md` is installed verbatim into target repos (both `aw` and `legacy`) and is distinct from this repository's expanded `.aw/records/plans/README.md`; keep `templates/plans-README.md` and `ipd-lifecycle.md` target-neutral with zero AW-only tokens and zero em/en dashes.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Commit through `aw commit 86jey-zop17 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | At 2026-12-23 review time, `Acting on a backlog item` (1,642 bytes) and `Authoring and executing IPDs` (5,765 bytes in `aw`, 5,754 bytes in `legacy`) total 7,407 UTF-8 bytes in `aw` layout and 7,396 UTF-8 bytes in `legacy` layout. | `agent_workflows/engine.py::agents_pointer_prose` | Relocating procedural detail and historical defect stories (`2026-09-06`, `'46 of 130'`, `23cok-mih99`) to `templates/plans-README.md` and `ipd-lifecycle.md` saves over 6 KiB in both layouts while keeping approval and anti-forgery guards visible at startup; exact bytes are re-derived at execution time. |
| F-02 | `.aw/system/workflows/templates/plans-README.md` (11,402 bytes) is installed into target repos for both `aw` (`.aw/records/plans/README.md`) and `legacy` (`.agents/plans/README.md`) layouts via `agent_workflows/engine.py`, distinct from this repo's expanded `.aw/records/plans/README.md` (31,493 bytes). | `agent_workflows/engine.py`, `.aw/system/workflows/templates/plans-README.md` | Placing relocated authoring, graduation, orchestrator-checklist, and spec-amendment rules in `templates/plans-README.md` guarantees clean delivery in both layouts and packaged wheels without touching `.aw/records/plans/README.md`. |
| F-03 | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests` pins `"AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN"` and `"the runner RETIRES an orchestrator once every child has reached a terminal status (\`executed\`, \`superseded\`, or \`not-executed\`)"` in `agents_pointer_prose` and fresh installs. | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts`, `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_fresh_install_writes_terminal_child_retirement_guidance` | `tests/test_orchestrator_retirement.py` must be in `scope_paths` and updated in `E-03` alongside `tests/test_authoring_coverage_guidance.py` so bare `pytest` stays green while preserving spec `95mon-hep29` R-2/R-11 terminal-child retirement coverage at the relocated destination. |

## Proposed changes (ordered, validatable)

1. Relocate full backlog-graduation, attestation, orchestrator-checklist (including terminal-child retirement wording), and spec-amendment rules into `.aw/system/workflows/templates/plans-README.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (E-01).
2. Shorten `Acting on a backlog item` and `Authoring and executing IPDs` in `agent_workflows/engine.py::agents_pointer_prose` for both layouts and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-02).
3. Update `tests/test_authoring_coverage_guidance.py` and `tests/test_orchestrator_retirement.py`, and extend `tests/test_walktest_offline.py` for W2, W8, and W10 reachability (E-03).

## Deferred / out of scope (with reason)

- Relocating `The runners own ordering, isolation, and orchestrators`, `Shared checkout`, and `integration-lock` prose (and the remaining runner-subsection assertions in `test_authoring_coverage_guidance.py` and `test_orchestrator_retirement.py`) is owned by Order 09 (`11juh-hev88`).
  - Carrier: 11juh-hev88
- Deduplicating `askme` and asserting the final 8 KiB managed-block budget is owned by Order 10 (`44zaw-pav94`).
  - Carrier: 44zaw-pav94

## Scope check

- Over-scope: none. Only the two plan/backlog subsections, their two shipped destinations, regenerated `AGENTS.md` / `managed-sections.json`, and directly affected test suites are modified.
- Under-scope: none for plan-authoring, backlog-graduation, and orchestrator-checklist relocation.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json` (confirming zero `doctor.dangling-doc-reference` findings)

## Spec / documentation sync

Updates `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/templates/plans-README.md`, `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01, E-02).

## Open questions

None open. Relocated obligations and destinations are specified in `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff --stat` and key relocated sections in `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` and `.aw/system/workflows/templates/plans-README.md` confirming every `86jey-zop17` rule from `rule_inventory.json` (including terminal-child retirement wording) is preserved with zero em/en dashes and zero AW-only tokens.
  - Observed evidence:
    ```text
    $ git diff --stat
     .aw/system/managed-sections.json                   |   2 +-
     .../workflows/ipd-lifecycle/ipd-lifecycle.md       |  31 +++
     .aw/system/workflows/templates/plans-README.md     |  69 ++++-
     AGENTS.md                                          |  12 +-
     agent_workflows/engine.py                          |  96 +------
     tests/test_authoring_coverage_guidance.py          |  72 ++++-
     tests/test_orchestrator_retirement.py              |  85 +++++-
     tests/test_walktest_offline.py                     | 304 +++++++++++++++++++++
     8 files changed, 550 insertions(+), 121 deletions(-)

    Dash and AW-only token audit:
      .aw/system/workflows/templates/plans-README.md: em=0 en=0 aw_only=[]
      .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md: em=0 en=0 aw_only=[]
    ```
    - `.aw/system/workflows/templates/plans-README.md` (and registered prior revision hash `276b653078a81421d94f066d5d625684f7662ba74aa74026660777f1421badfd` in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans"]` so upgrades overwrite prior shipped copies cleanly):
      - `## Acting on a backlog item (graduate, implement, or execute)` (RULE-17, RULE-18): five-step one-pass graduation contract covering spec approval attestation (`aw specs set <path> --status approved --by-human --message ...`), review-ready `to-review` plans with `E-*`/`V-*` bijection and concrete `V-*` evidence, `--from-backlog` / `--blocks-release` provenance inheritance, evidence-first open-question resolution, and setting `graduated` (NOT `done`) `"only once every plan you wrote is \`to-review\` or later, lints, and, for an orchestrator, passes \`aw ipd coverage <id6>\`: \`aw backlog set graduated\` refuses otherwise."`
      - `## Orchestrator plans (orchestration checklist and retirement)` (RULE-41): `"AN ORCHESTRATOR HOLDS ORCHESTRATION, NOT WORK OF ITS OWN."`, `CONFIRM <child-id6> REACHED <status>` rows, no childless work on parent, `"the runner RETIRES an orchestrator once every child has reached a terminal status (\`executed\`, \`superseded\`, or \`not-executed\`)"` (skipping pre-transition E/V checkpoint; `executed:` edges still require `executed`), add a child plan rather than deleting parent checklist rows, and `aw ipd coverage <id6>` gate.
      - `## Amending specifications in a plan` (RULE-42): `"A PLAN MAY AMEND A SPEC, AND MUST DECLARE IT."`, declare every `.spec.md` file in `Scope-Paths` (announced pre-run, reconciled at finalize, and reported at run end by both `aw oc run` and `aw agy run`), and explain why in `## Spec / documentation sync`.
    - `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`:
      - `## Authoring tools and anti-forgery attestation contract` (RULE-39, RULE-40): tool-owned authoring (`aw ipd scaffold`, `aw ipd sync`, `aw ipd lint`), `"NEVER WRITE ANOTHER ROLE'S ATTESTATION."`, never write `readiness` by hand (only `/aw-plan-review` via `aw meta log-review`), never hand-edit `.aw/records/meta/<id6>.jsonl` (repair drift only via `aw meta repair <id6>`), and never forge human approval (`aw ipd set approved <id6> --by-human`), `V-*` `Observed evidence`, or `Execution state: performed`.
      - `## Checkpoint 2: pre-transition gate` (RULE-39): explicit completion gate requiring `aw ipd lint --phase pre-transition` conformance and pasted concrete validation evidence before claiming done or moving a plan to `executed/`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste before/after UTF-8 byte counts of `engine.agents_managed_block("aw")`, `engine.agents_pointer_prose("aw")`, `engine.agents_managed_block("legacy")`, and `engine.agents_pointer_prose("legacy")` confirming >= 6,000 bytes removed in both layouts, plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
    ```text
    === BEFORE (HEAD 8bc733c06) ===
    aw:
      engine.agents_pointer_prose("aw"): 28616 bytes
      engine.agents_managed_block("aw") (no trailing NL): 31177 bytes
      Acting on a backlog item (1642 B) + Authoring and executing IPDs (5765 B): 7407 bytes
    legacy:
      engine.agents_pointer_prose("legacy"): 28421 bytes
      engine.agents_managed_block("legacy") (no trailing NL): 30982 bytes
      Acting on a backlog item (1642 B) + Authoring and executing IPDs (5754 B): 7396 bytes

    === AFTER ===
    aw:
      engine.agents_pointer_prose("aw"): 21876 bytes (removed 6740 B; >= 6000 required)
      engine.agents_managed_block("aw") (no trailing NL): 24437 bytes (removed 6740 B)
      Acting on a backlog item (355 B) + Authoring and executing IPDs (312 B): 667 bytes
    legacy:
      engine.agents_pointer_prose("legacy"): 21685 bytes (removed 6736 B; >= 6000 required)
      engine.agents_managed_block("legacy") (no trailing NL): 24246 bytes (removed 6736 B)
      Acting on a backlog item (351 B) + Authoring and executing IPDs (309 B): 660 bytes

    $ python3 -m tools.regen_agents_block --check
    Up to date: AGENTS.md managed block and section records.
    (exit 0)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v` (confirming 0 unlisted slow tests in `tests/test_walktest_offline.py`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, `aw check` exit code 0, and `aw doctor --json` confirming zero `doctor.dangling-doc-reference` findings.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 100 passed in 34.74s =============================
    (exit 0)

    $ python3 -m pytest -o addopts="" tests/test_retired_scaffold_readme_hashes.py -v
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 0.56s ===============================
    (exit 0)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3865 passed, 1 skipped, 7 warnings in 24.16s
    (exit 0)

    $ aw check
    ✓ CONFORMS  4435 all checked
      errors  0   warnings  0   info  49
    (exit 0)

    $ aw doctor --json
    dangling_count: 0 dangles: []
    (0 doctor.dangling-doc-reference findings on this checkout and on fresh aw/legacy target installs verified by test_agents_block_target_neutral.py and test_walktest_offline.py)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 86jey-zop17 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `.aw/system/workflows/templates/plans-README.md`, `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 86jey-zop17 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 86jey-zop17 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
