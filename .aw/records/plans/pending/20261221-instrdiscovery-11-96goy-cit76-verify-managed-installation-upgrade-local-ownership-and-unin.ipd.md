---
id: 96goy-cit76
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/96goy-cit76.jsonl; use `aw show 96goy-cit76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Verify managed installation, upgrade, local ownership, and uninstall behavior

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prove that the shortened `aw:block` preserves every installation, upgrade, local-ownership, opt-out, native-mirror, and uninstall invariant required by backlog `40web-nos22` R3 and A4, and verify that deferred instruction cost was not silently restored into command shims or runner prompts.

```mermaid
flowchart TD
    A["Seed target repo (fresh, long baseline, customized, declined, native mirrors)"] --> B["Run engine.install_into_repo or uninstall_repo in-process"]
    B --> C["Verify user-owned bytes before == after"]
    B --> D["Verify every moved path reference resolves on disk"]
    B --> E["Verify repeat unchanged install produces zero diffs"]
    B --> F["Verify command shims and runner prompts did not absorb moved pointer prose"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Test installation, upgrade, local ownership, and uninstall matrices

- [ ] E-01 Create `tests/test_instrdiscovery_install_upgrade.py` covering fresh install, upgrade from the frozen long baseline block, idempotent repeat install, dry-run preview, local modification, missing section, prior opt-out, native instruction files, and uninstall.
  1. Drive `agent_workflows/engine.py::install_into_repo`, `update_agents_pointer`, `merge_aw_block`, and `uninstall_repo` in-process on temporary Git repos (keeping individual test cases fast and under 2 seconds).
  2. Test all eight R3 lifecycle transitions: (a) **fresh install** writes the compact `aw:block` (<= 8,192 bytes) and every relocated workflow/template/quickstart destination resolves on disk; (b) **upgrade from long block** seeds a repo with the frozen 36.8 KiB baseline from `tests/fixtures/instrdiscovery/baseline_control.json` plus matching manifest hashes and user prose both BEFORE and AFTER `aw:block`, runs upgrade, asserts user-owned bytes before and after are byte-identical (user instructions are never moved to make AW fit), `aw:block` shrinks to <= 8,192 bytes, and every moved destination resolves; (c) **repeat unchanged install** produces zero file diffs; (d) **dry-run preview** makes zero filesystem writes; (e) **local modification** inside `aw:pointer` or `aw:reporting` (manifest hash mismatch) preserves the user's edited section and emits a warning without touching the sibling section; (f) **missing section** (only `aw:pointer` or only `aw:reporting` on disk without a tombstone) restores only the missing section while keeping user prose intact; (g) **prior opt-out** (`manifest.mark_declined("AGENTS.md#aw:pointer")` or `"AGENTS.md#aw:reporting"`) honors the tombstone across upgrades while still updating the non-declined sibling; and (h) **native instruction files (`CLAUDE.md`, `GEMINI.md`) and uninstall** mirror updates only when those files already exist (never creating absent native files) and `uninstall_repo` removes only the AW-managed block while leaving user-owned bytes identical.
  - Depends on: none
  - Expected outcome: All eight installation, upgrade, ownership, opt-out, native-mirror, and uninstall cases are covered by fast behavioral tests in `tests/test_instrdiscovery_install_upgrade.py`.
  - Execution state: pending

### Task group 2: Verify zero hidden cost restoration in shims and runner prompts

- [ ] E-02 Add behavioral assertions in `tests/test_instrdiscovery_install_upgrade.py` proving deferred pointer text was not copied into generated command shims, runner prompts, or IPD scaffolds.
  1. Inspect all generated command shims (`.opencode/commands/*.md`, `.claude/commands/*.md`) produced by a fresh install and verify they still end with the compact `reporting_contract.shim_pointer_line()` and remain small (no inlined pointer subsections).
  2. Inspect runner prompt builders in `agent_workflows/runner_shared.py` and verify they do not inject the relocated pointer prose into every worker prompt, and verify `aw ipd scaffold` skeletons do not duplicate relocated pointer essays.
  3. Run `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_installer.py`, `tests/test_section_consent.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_instrdiscovery_install_upgrade.py` and existing installer suites passes, zero unlisted slow tests are reported, and `mypy`, bare `pytest`, and `aw check` exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; keep per-test runtime under 2.0 seconds (`conftest.py` `AW_SLOW_REPORT_SECONDS`) by invoking `engine.install_into_repo` and `engine.uninstall_repo` in-process instead of spawning heavy subprocesses per case.
- Reuse `tests/fixtures/instrdiscovery/baseline_control.json` (Order 01 `80hup-nib34`) for the exact long-block upgrade fixture.
- Commit through `aw commit 96goy-cit76 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `engine.merge_aw_block` and `engine._apply_section_consent` maintain independent ownership of `AGENTS.md#aw:pointer` and `AGENTS.md#aw:reporting` via `.aw/system/managed-sections.json`. | `agent_workflows/engine.py::merge_aw_block` | Tests must verify both sections independently across upgrade, local edit, missing section, and prior decline tombstone cases. |
| F-02 | `engine.update_agents_pointer` updates `CLAUDE.md` and `GEMINI.md` only when those files already exist. | `agent_workflows/engine.py::update_agents_pointer` | Upgrade and uninstall tests must verify existing native mirrors receive the shortened block without creating missing native files. |

## Proposed changes (ordered, validatable)

1. Add `tests/test_instrdiscovery_install_upgrade.py` exercising all eight R3 install/upgrade/ownership/opt-out/native/uninstall scenarios against the frozen baseline and shortened block (E-01).
2. Add shim, runner-prompt, and IPD-scaffold non-bloat checks to `tests/test_instrdiscovery_install_upgrade.py` and run full validation (E-02).

## Deferred / out of scope (with reason)

- Testing packaged wheel resolution and legacy, companion, and clean-delta install layouts is owned by Order 12 (`60rub-foq30`).
  - Carrier: 60rub-foq30

## Scope check

- Over-scope: none. This plan adds only `tests/test_instrdiscovery_install_upgrade.py` (no production code edits unless a defect is discovered, in which case stop and report or follow defect routing).
- Under-scope: none for R3 installation, upgrade, local ownership, opt-out, native mirrors, uninstall, and non-bloat verification.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_section_consent.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan adds automated verification tests; operator documentation is updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Every R3 install/upgrade/ownership test case is explicitly enumerated in backlog `40web-nos22` R3.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py -v` listing all eight install/upgrade/ownership/opt-out/native/uninstall test cases passing with 0 unlisted slow tests.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of the shim/runner-prompt/scaffold non-bloat tests in `tests/test_instrdiscovery_install_upgrade.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 96goy-cit76 -- <paths>` and finalize via `aw ipd finalize 96goy-cit76`.
