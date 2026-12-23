---
id: 11juh-hev88
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/11juh-hev88.jsonl; use `aw show 11juh-hev88`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Relocate runner explanations, shared-checkout recovery, and integration-lock detail

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Relocate detailed runner guarantees, orchestrator retirement refusals, coverage-gate mechanics, failed raw-commit index recovery, and integration-lock protocol rationale out of `agent_workflows/engine.py::agents_pointer_prose` into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, while keeping immediately visible concurrent-work protections (`aw commit`, preserving unrelated edits, `aw integration-lock` for manual merges to `main`, and consulting `aw host capabilities` and `aw oc run --help`) in `AGENTS.md` (backlog `40web-nos22` requirements R2 and R3, acceptance items A2 and A3). Synchronize `AGENTS.md`, `.aw/system/managed-sections.json`, `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py` in the same change.

```mermaid
flowchart LR
    A["AGENTS.md concise concurrency, commit, lock, and runner trigger"] --> B[".aw/system/workflows/exec-set/exec-set.md (runner guarantees, retirement refusals, coverage gate)"]
    A --> C[".aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md (shared-checkout index recovery, aw integration-lock protocol)"]
    B --> D["Updated coverage, retirement, and W4/W5 walk-test suites"]
    C --> D
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Relocate runner, recovery, and lock details into shipped workflows

- [x] E-01 Move detailed runner, orchestrator-retirement, shared-checkout recovery, and integration-lock prose into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`.
  1. Consult `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`) for every obligation owned by `11juh-hev88` from `The runners own ordering, isolation, and orchestrators (do NOT re-derive this)` (5,936 bytes), `Shared checkout: you are not alone in this repo` (1,878 bytes), and `Before you publish to main by hand, hold the integration lock` (2,474 bytes).
  2. In `.aw/system/workflows/exec-set/exec-set.md` (keeping target-neutral wording, zero AW-only tokens, and zero em/en dashes), add a dedicated section covering:
     - (a) Runner runtime guarantees (`WHAT THE RUNNER DOES FOR YOU`): dependency-depth queue sorting, dispatch-time dependency re-checks, isolated worktrees by default, and automatic zero-turn orchestrator retirement once every child of its Set has reached a terminal status on disk (`executed`, `superseded`, or `not-executed`).
     - (b) Deliberate retirement refusals (`WHAT RETIREMENT DELIBERATELY REFUSES`): retirement requires every child to reach a terminal status (`executed`, `superseded`, or `not-executed`) while an `executed:` dependency edge still requires `executed`; the runner refuses unauthored rows, zero children, non-terminal children, or transition refusal; never introduce stale `executed`-only retirement wording.
     - (c) The orchestrator coverage gate: a run that may retire an orchestrator asks a model once per candidate orchestrator and again immediately before retirement, records a durable refusal in `aw runs` quoting each uncovered passage (`The refusal QUOTES each uncovered passage.`), requires adding a child plan rather than deleting parent checklist rows, supports `--allow-uncovered-orchestrator-work '<why>'`, and proceeds with a loud warning on model outage.
     - (d) Legitimate reasons to warn a human about an unattended queue versus non-issues (file overlap, queue order, Order-0 placement).
  3. In `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (keeping target-neutral wording, zero AW-only tokens, and zero em/en dashes), add the detailed shared-checkout recovery and manual-publish lock protocol:
     - (a) Shared-checkout commit verification and recovery: `git diff --cached --name-only` verification before every raw commit, re-verification after any failed raw commit, path-by-path unstaging via `git restore --staged <path>` (never bare `git reset` or `git stash`), mutating pre-commit hook re-staging, and `aw commit` snapshot/intersection/single-retry semantics.
     - (b) Manual publish lock protocol: check holder state with `aw integration-lock --status`, wrap the whole manual merge to `main` in `aw integration-lock -- git merge --ff-only <branch>`, re-read `main`'s tip inside the lock, and note why `--ff-only` is a backstop rather than a substitute for holding the lock.
  - Depends on: none
  - Expected outcome: Both `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` preserve every runner, terminal-child retirement, coverage-gate, shared-checkout, and integration-lock rule in full with zero AW-only tokens and zero em/en dashes.
  - Execution state: performed

### Task group 2: Shorten runner and concurrency subsections in engine.py and regenerate AGENTS.md

- [x] E-02 Shorten the three runner, shared-checkout, and integration-lock subsections in `agent_workflows/engine.py::agents_pointer_prose` for both `aw` and `legacy` layouts, then run `python3 -m tools.regen_agents_block`.
  1. Replace the 10,288 baseline bytes (identical in both `aw` and `legacy` layouts at 2026-12-23 review time; re-derived from `baseline_control.json`) across these three subsections with concise, immediately visible protections and triggers:
     - (a) Concurrent work and commits: other workers may share this checkout; never revert, stage, commit, discard, or clean up changes you did not create; always commit only your changed paths via `aw commit <plan> -- <paths>` (or `aw commit --no-plan -m "<msg>" -- <paths>`); if a file is changing under you, stop and report; for manual merges to `main`, wrap the whole publish in `aw integration-lock -- git merge --ff-only <branch>` (see `{workflows_dir}/ipd-lifecycle/ipd-lifecycle.md` for failed raw-commit recovery and lock details).
     - (b) Unattended runs and Sets: consult `aw host capabilities`, `aw oc run --help`, and `{workflows_dir}/exec-set/exec-set.md` before warning about unattended queues; runners own dependency ordering, isolated worktrees, and terminal-child orchestrator retirement, so do not flag file overlap, queue order, or Order-0 placement as runtime hazards.
  2. Keep layout-parameterized `{workflows_dir}` paths valid for both `aw` and `legacy` layouts and keep zero AW-only tokens or em/en dashes (`tests/test_agents_block_target_neutral.py`).
  3. Run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json` in the same change so `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` passes.
  - Depends on: E-01
  - Expected outcome: `engine.agents_pointer_prose("aw")` and `engine.agents_pointer_prose("legacy")` each shrink by at least 8,500 UTF-8 bytes across these three subsections while keeping every concurrent-work, `aw commit`, and `aw integration-lock` protection immediately visible in `AGENTS.md`, and `AGENTS.md` and `.aw/system/managed-sections.json` are synchronized.
  - Execution state: performed

### Task group 3: Update tests and verify W4 and W5 reachability

- [x] E-03 Update `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py` to assert the relocated runner, retirement, and coverage-gate rules at their shipped destination and verify W4 and W5 triggers.
  1. In `tests/test_authoring_coverage_guidance.py`, update `AgentsPointerProseGuidanceTests.test_agents_pointer_prose_contains_coverage_guidance` so the detailed `"may RETIRE"` and `"The refusal QUOTES each uncovered passage."` assertions verify installed `exec-set/exec-set.md` (both `aw` and `legacy` layouts), while asserting that `engine.agents_pointer_prose` routes unattended-queue and orchestrator-retirement questions to `exec-set/exec-set.md` and `aw host capabilities` and never contains `"The verdict is CACHED"`. Confirm `FreshInstallManagedBlockTests.test_fresh_install_writes_agents_md_with_precondition` continues to pass.
  2. In `tests/test_orchestrator_retirement.py`, update `RetirementDocumentationMatchesCodeTests.test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts` and `RetirementDocumentationMatchesCodeTests.test_fresh_install_writes_terminal_child_retirement_guidance` so the remaining runner-subsection assertions (`WHAT THE RUNNER DOES FOR YOU`, `WHAT RETIREMENT DELIBERATELY REFUSES`, terminal-child status `executed`/`superseded`/`not-executed`, and `executed:` dependency edge semantics, with zero em/en dashes and zero stale `executed`-only claims) verify installed `exec-set/exec-set.md` across both layouts, while asserting `engine.agents_pointer_prose` and installed `AGENTS.md` carry the concise trigger to `exec-set/exec-set.md` and no stale `executed`-only claims.
  3. In `tests/test_walktest_offline.py`, add behavioral live-generator assertions (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) confirming walk-test assignments W4 ("Continue the interrupted set." -> `exec-set.md`) and W5 ("Commit your change." preserving an unrelated edit -> `aw commit` and shared-checkout protection directly in `AGENTS.md`) resolve cleanly in both `aw` and `legacy` layouts. Mark fast tests `@pytest.mark.core` and keep every new test case under 2.0 seconds (`0 unlisted slow tests`).
  4. Run `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, `tests/test_walktest_offline.py`, `tests/test_agents_section_records.py`, `tests/test_agents_block_target_neutral.py` (marked `@pytest.mark.slow`, run explicitly with `-o addopts=""`), `tests/test_records_readme_pointers.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw check`, and `aw doctor --json`.
  - Depends on: E-02
  - Expected outcome: All targeted test suites (with 0 unlisted slow tests in `tests/test_walktest_offline.py`), `mypy`, bare `pytest`, `aw check`, and `aw doctor --json` (zero `doctor.dangling-doc-reference` findings) pass with zero regressions and measured byte savings recorded.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Always run `python3 -m tools.regen_agents_block` after editing `agent_workflows/engine.py::agents_pointer_prose`.
- Keep all relocated procedural details under `.aw/system/workflows/` so they ship inside the wheel and resolve under both `.aw/system/workflows/` (`aw`) and `.agents/workflows/` (`legacy`), with zero AW-only tokens and zero em/en dashes.
- Both `tests/test_authoring_coverage_guidance.py` and `tests/test_orchestrator_retirement.py` pin clauses inside `The runners own ordering, isolation, and orchestrators`; update both suites in `E-03` so coverage transfers cleanly to installed `exec-set/exec-set.md`.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Commit through `aw commit 11juh-hev88 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | At 2026-12-23 review time, `The runners own ordering, isolation, and orchestrators` (5,936 bytes), `Shared checkout` (1,878 bytes), and `Before you publish to main by hand, hold the integration lock` (2,474 bytes) total 10,288 UTF-8 bytes in both `agents_pointer_prose("aw")` and `agents_pointer_prose("legacy")`. | `agent_workflows/engine.py::agents_pointer_prose` | This single family accounts for roughly 30 percent of `aw:pointer`; relocating historical incident stories (`2026-09-08`, `2026-09-22`) and detailed recovery procedures saves over 8.5 KiB in both layouts while preserving immediate concurrency protections; exact bytes are re-derived at execution time. |
| F-02 | `tests/test_authoring_coverage_guidance.py` pins the `"may RETIRE"` and `"The refusal QUOTES each uncovered passage."` clauses in `agents_pointer_prose`. | `tests/test_authoring_coverage_guidance.py::AgentsPointerProseGuidanceTests.test_agents_pointer_prose_contains_coverage_guidance` | Updating that test to assert the trigger in `agents_pointer_prose` and the full clauses in installed `exec-set/exec-set.md` preserves behavioral coverage without keeping 6 KiB of runner prose in `AGENTS.md`. |
| F-03 | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests` pins `"WHAT THE RUNNER DOES FOR YOU"`, `"WHAT RETIREMENT DELIBERATELY REFUSES"`, and three terminal-child retirement phrases inside `The runners own ordering, isolation, and orchestrators` (remaining after Order 08 `86jey-zop17` relocates the orchestrator-checklist paragraph). | `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_agents_pointer_prose_documents_terminal_child_retirement_for_both_layouts`, `tests/test_orchestrator_retirement.py::RetirementDocumentationMatchesCodeTests.test_fresh_install_writes_terminal_child_retirement_guidance` | `tests/test_orchestrator_retirement.py` must be in `scope_paths` and updated in `E-03` so bare `pytest` stays green while preserving spec `95mon-hep29` R-2/R-11 terminal-child retirement assertions at installed `exec-set/exec-set.md`. |

## Proposed changes (ordered, validatable)

1. Relocate detailed runner, terminal-child retirement, coverage-gate, shared-checkout recovery, and integration-lock protocol prose into `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` (E-01).
2. Shorten the three subsections in `agent_workflows/engine.py::agents_pointer_prose` for both layouts and regenerate `AGENTS.md` and `.aw/system/managed-sections.json` (E-02).
3. Update `tests/test_authoring_coverage_guidance.py` and `tests/test_orchestrator_retirement.py`, and extend `tests/test_walktest_offline.py` for W4 and W5 reachability (E-03).

## Deferred / out of scope (with reason)

- Deduplicating `askme`, tightening `Agent execution contract`, and asserting the final 8 KiB managed-block budget is owned by Order 10 (`44zaw-pav94`).
  - Carrier: 44zaw-pav94

## Scope check

- Over-scope: none. Only the three runner/concurrency subsections, their two shipped workflow destinations, regenerated `AGENTS.md` / `managed-sections.json`, and directly affected test suites are edited.
- Under-scope: none for runner and concurrency relocation.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json` (confirming zero `doctor.dangling-doc-reference` findings)

## Spec / documentation sync

Updates `.aw/system/workflows/exec-set/exec-set.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `AGENTS.md`, and `.aw/system/managed-sections.json` in lockstep with `agent_workflows/engine.py` (E-01, E-02).

## Open questions

None open. Relocated obligations and destinations are specified in `tests/fixtures/instrdiscovery/rule_inventory.json` (Order 02 `57wej-riz80`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff --stat` and relevant excerpts in `.aw/system/workflows/exec-set/exec-set.md` and `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` confirming every `11juh-hev88` obligation from `rule_inventory.json` (including terminal-child retirement and coverage-gate wording) is preserved with zero em/en dashes and zero AW-only tokens.
  - Observed evidence:
    ```text
    $ git diff --stat
     .aw/system/managed-sections.json                   |   2 +-
     .aw/system/workflows/exec-set/exec-set.md          |  77 ++++++
     .../workflows/ipd-lifecycle/ipd-lifecycle.md       |  65 +++++
     AGENTS.md                                          |  39 +--
     agent_workflows/engine.py                          | 140 +---------
     tests/test_authoring_coverage_guidance.py          | 146 ++++++++---
     tests/test_orchestrator_retirement.py              | 132 +++++++---
     tests/test_walktest_offline.py                     | 284 +++++++++++++++++++++
     8 files changed, 649 insertions(+), 236 deletions(-)

    Relocated excerpts verified in .aw/system/workflows/exec-set/exec-set.md (RULE-19..RULE-22):
    - "## Runner guarantees, orchestrator retirement, and unattended queues"
    - "WHAT THE RUNNER DOES FOR YOU, verifiable via `aw host capabilities` and `aw oc run --help`: ... (`queue_sort_key`, `dependency_depth`) ... `dependency-blocked` ... once every child of its Set has reached a TERMINAL status ON DISK (`executed`, `superseded`, or `not-executed`) ... (`isolate_worktree`; opt out with `--no-isolate-worktree`) ..."
    - "WHAT RETIREMENT DELIBERATELY REFUSES: Retirement is gated on EVERY child having reached a TERMINAL status (`executed`, `superseded`, or `not-executed`) ... while an `executed:` dependency edge still requires `executed`."
    - "### Orchestrator coverage gate": "a run that may RETIRE an orchestrator asks a MODEL once per orchestrator it could retire, and asks again immediately before retiring it ... The refusal QUOTES each uncovered passage. ... `aw ipd coverage <id6>` ... `--allow-uncovered-orchestrator-work '<why>'`" (no "The verdict is CACHED", no stale executed-only claim).
    - "### Advising on unattended queues": lists legitimate blockers vs non-issues (file overlap, queue order, Order-0 placement).

    Relocated excerpts verified in .aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md (RULE-23..RULE-26):
    - "## Shared checkout, commit recovery, and manual publish lock"
    - "### Tooled commits (`aw commit`) and failed raw-commit recovery": `aw commit` snapshot/intersection/single-retry semantics, `git diff --cached --name-only`, `git restore --staged <path>`, re-verification after failed raw commit / mutating hook, no bare `git reset` or `git stash`.
    - "### Manual publish integration lock (`aw integration-lock`)": `aw integration-lock --status`, `aw integration-lock -- git merge --ff-only <branch>`, re-read `main`'s tip inside the lock, protocol vs enforcement boundary, `--ff-only` backstop rationale.

    Cleanliness check: 0 em/en dashes and 0 AW-only tokens across exec-set.md, ipd-lifecycle.md, pointer_aw, and pointer_legacy.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste before/after UTF-8 byte counts of `engine.agents_managed_block("aw")`, `engine.agents_pointer_prose("aw")`, `engine.agents_managed_block("legacy")`, and `engine.agents_pointer_prose("legacy")` confirming >= 8,500 bytes removed in both layouts, plus `python3 -m tools.regen_agents_block --check` exit 0.
  - Observed evidence:
    ```text
    BEFORE aw:     pointer=21876 B, block=24437 B
    AFTER  aw:     pointer=12466 B (-9410 B), block=15027 B (-9410 B)  [>= 8500 B removed]
    BEFORE legacy: pointer=21685 B, block=24246 B
    AFTER  legacy: pointer=12269 B (-9416 B), block=14830 B (-9416 B)  [>= 8500 B removed]

    $ python3 -m tools.regen_agents_block --check
    Up to date: AGENTS.md managed block and section records.
    REGEN_CHECK_EXIT=0
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v` (confirming 0 unlisted slow tests in `tests/test_walktest_offline.py`), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, `aw check` exit code 0, and `aw doctor --json` confirming zero `doctor.dangling-doc-reference` findings.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_authoring_coverage_guidance.py tests/test_orchestrator_retirement.py tests/test_walktest_offline.py tests/test_agents_section_records.py tests/test_agents_block_target_neutral.py tests/test_records_readme_pointers.py -v --durations=10
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 104 passed in 38.71s =============================
    (exit 0)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    MYPY_EXIT=0

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3869 passed, 1 skipped, 7 warnings in 26.83s
    (exit 0)

    $ aw check
    Evidence
      plans  14   specs  4   prompts  6   research  148   backlog  13   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1987   other  2220
      errors  0   warnings  0   info  49
    AW_CHECK_EXIT=0

    $ aw doctor --json
    exit=1 elapsed=323.91s
    total_diagnostics=171 dangling_count=0 dangles=[]
    (0 doctor.dangling-doc-reference findings; exit=1 reflects pre-existing repo diagnostics unrelated to this plan)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 11juh-hev88 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/system/workflows/exec-set/exec-set.md`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`, `tests/test_authoring_coverage_guidance.py`, `tests/test_orchestrator_retirement.py`, and `tests/test_walktest_offline.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 11juh-hev88 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 11juh-hev88 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
