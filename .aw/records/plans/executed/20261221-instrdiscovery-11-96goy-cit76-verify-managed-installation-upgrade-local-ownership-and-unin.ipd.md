---
id: 96goy-cit76
status: executed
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

- [x] E-01 Create `tests/test_instrdiscovery_install_upgrade.py` covering fresh install, upgrade from the frozen long baseline block, idempotent repeat install, dry-run preview, local modification, missing section, prior opt-out, native instruction files, and uninstall.
  1. Drive `agent_workflows/engine.py::install_into_repo`, `agent_workflows/engine.py::update_agents_pointer`, `agent_workflows/engine.py::merge_aw_block`, and `agent_workflows/engine.py::uninstall_repo` in-process on temporary Git repositories. Pass `register=False` (and isolate `AW_HOME` and `HOME` to temporary directories) on every install call so tests never mutate the host's `$AW_HOME/config/registry.json`. Put each scenario in its own `@pytest.mark.core` test method keeping individual runtime under 2.0 seconds (`0 unlisted slow tests`).
  2. Cover all eight backlog `40web-nos22` R3 lifecycle transitions with behavioral assertions (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`):
     - (a) **Fresh install:** writes the compact `aw:block` (`<= 8,192` UTF-8 bytes excluding the trailing newline per R1, or the documented A2 ceiling from `44zaw-pav94` if an exception was recorded), every relocated workflow, template, and quickstart destination resolves on disk, and `agent_workflows/doctor.py::probe_installed_doc_references` returns zero dangling references.
     - (b) **Upgrade from long block:** seeds a target repo with the frozen overweight baseline block loaded dynamically from `tests/fixtures/instrdiscovery/baseline_control.json` (`managed_blocks["aw"]`, 37,865 bytes at 2026-12-23 review time) plus matching section manifest hashes and user prose both before and after `aw:block`; runs upgrade; asserts user-owned bytes before and after `aw:block` are byte-identical (user instructions are never moved to make AW fit), `aw:block` shrinks to `<= 8,192` bytes (or the documented A2 ceiling), every moved destination resolves, and `doctor.probe_installed_doc_references` returns zero findings.
     - (c) **Repeat unchanged install:** re-running `install_into_repo` produces zero file byte diffs and zero preservation warnings.
     - (d) **Dry-run preview:** running `install_into_repo(..., dry_run=True, register=False)` makes zero filesystem writes in the target repo.
     - (e) **Local modification:** modifying `aw:pointer` or `aw:reporting` on disk (creating a manifest hash mismatch) preserves the user's edited section and emits a warning naming that section key without disturbing the untouched sibling section.
     - (f) **Missing section:** keeping only `aw:pointer` or only `aw:reporting` on disk with no decline tombstone restores only the missing section while leaving user-owned bytes intact.
     - (g) **Prior opt-out:** calling `agent_workflows/manifest.py::Manifest.mark_declined` on the `aw:pointer` or `aw:reporting` section key for `AGENTS.md` honors the decline tombstone across upgrades while still updating the non-declined sibling section.
     - (h) **Native instruction files and uninstall:** verifies `engine.NATIVE_AGENT_FILES` (`CLAUDE.md` and `GEMINI.md`) receive mirrored managed-block updates only when they already exist (never creating absent native files), and `engine.uninstall_repo` removes only the AW-managed block while leaving user-owned bytes in `AGENTS.md` and existing native files byte-identical.
  - Depends on: none
  - Expected outcome: All eight installation, upgrade, ownership, opt-out, native-mirror, and uninstall cases are covered by fast `@pytest.mark.core` behavioral tests in `tests/test_instrdiscovery_install_upgrade.py` with zero host-registry side effects.
  - Execution state: performed

### Task group 2: Verify zero hidden cost restoration in shims and runner prompts

- [x] E-02 Add behavioral assertions in `tests/test_instrdiscovery_install_upgrade.py` proving deferred pointer text was not copied into generated command shims, runner prompts, or IPD scaffolds.
  1. Call `engine.install_into_repo(..., register=False)` into a temporary repository, read all generated command shims under `.opencode/commands/*.md` and `.claude/commands/*.md`, and assert each shim ends with `agent_workflows/reporting_contract.py::shim_pointer_line`, remains compact, and contains none of the relocated pointer prose essays (such as the moved orchestrator-retirement, shared-checkout recovery, integration-lock rationale, or duplicate `askme` blocks).
  2. Call the real prompt and scaffold functions (`agent_workflows/runner_shared.py::build_prompt`, `agent_workflows/runner_shared.py::build_review_prompt`, `agent_workflows/runner_shared.py::build_verifier_prompt`, and `agent_workflows/ipd_authoring.py::build_skeleton`) directly in tests (never inspecting production source code per `GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) and assert their returned outputs do not inject or duplicate the relocated pointer essays. Mark all fast tests `@pytest.mark.core` and keep every test method under 2.0 seconds (`0 unlisted slow tests`).
  3. Run `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_installer.py`, `tests/test_section_consent.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01
  - Expected outcome: Every test in `tests/test_instrdiscovery_install_upgrade.py`, `tests/test_installer.py`, and `tests/test_section_consent.py` passes with 0 unlisted slow tests, and `mypy`, bare `pytest`, and `aw check` exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; keep per-test runtime under 2.0 seconds (`conftest.py` `AW_SLOW_REPORT_SECONDS`) by invoking `engine.install_into_repo(..., register=False)` and `engine.uninstall_repo` in-process and giving each scenario its own `@pytest.mark.core` test method.
- Always pass `register=False` (and isolate `AW_HOME`/`HOME`) when calling `engine.install_into_repo` in tests so ephemeral temporary repositories are never written to `$AW_HOME/config/registry.json`.
- Reuse `tests/fixtures/instrdiscovery/baseline_control.json` (Order 01 `80hup-nib34`) for the exact long-block upgrade fixture rather than hardcoding historical byte counts.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Commit through `aw commit 96goy-cit76 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `agent_workflows/engine.py::merge_aw_block` and `agent_workflows/engine.py::_apply_section_consent` maintain independent ownership of the `aw:pointer` and `aw:reporting` sections of `AGENTS.md` via `.aw/system/managed-sections.json` and `agent_workflows/manifest.py::Manifest.mark_declined`. | `agent_workflows/engine.py::merge_aw_block`, `agent_workflows/engine.py::_apply_section_consent`, `agent_workflows/manifest.py::Manifest.mark_declined` | Tests must verify both sections independently across upgrade, local edit, missing section, and prior decline tombstone cases. |
| F-02 | `agent_workflows/engine.py::update_agents_pointer` mirrors `aw:block` into `agent_workflows/engine.py::NATIVE_AGENT_FILES` (`CLAUDE.md`, `GEMINI.md`) only when those files already exist, and `engine.install_into_repo` writes to `$AW_HOME/config/registry.json` unless `register=False` is passed. | `agent_workflows/engine.py::update_agents_pointer`, `agent_workflows/engine.py::install_into_repo` | Upgrade and uninstall tests must verify existing native mirrors receive updates without creating absent native files, and every test install must pass `register=False` with isolated `AW_HOME`/`HOME`. |

## Proposed changes (ordered, validatable)

1. Add `tests/test_instrdiscovery_install_upgrade.py` exercising all eight R3 install, upgrade, ownership, opt-out, native-mirror, and uninstall scenarios against the frozen baseline from `baseline_control.json` and the shortened block with `register=False` (E-01).
2. Add behavioral shim, runner-prompt, and IPD-scaffold non-bloat checks to `tests/test_instrdiscovery_install_upgrade.py` and run targeted and full validation (E-02).

## Deferred / out of scope (with reason)

- Testing packaged wheel resolution and legacy, companion, and clean-delta install layouts is owned by Order 12 (`60rub-foq30`).
  - Carrier: 60rub-foq30

## Scope check

- Over-scope: none. This plan adds only `tests/test_instrdiscovery_install_upgrade.py`; if a genuine production defect is discovered in `agent_workflows/engine.py` during execution, either fix it with `--scope-reason` at finalize or file a follow-up bug via `aw backlog new`.
- Under-scope: none for R3 installation, upgrade, local ownership, opt-out, native mirrors, uninstall, and non-bloat verification.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_installer.py tests/test_section_consent.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan adds automated verification tests; operator documentation is updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Every R3 install/upgrade/ownership test case is explicitly enumerated in backlog `40web-nos22` R3.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py -v` showing all eight install, upgrade, ownership, opt-out, native-mirror, and uninstall test cases pass (including zero dangling doc references and `register=False` isolation) with 0 unlisted slow tests.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py -v
    collected 15 items
    tests/test_instrdiscovery_install_upgrade.py::test_missing_section_without_tombstone_restores_only_absent_section[reporting] PASSED [  6%]
    tests/test_instrdiscovery_install_upgrade.py::test_missing_section_without_tombstone_restores_only_absent_section[pointer] PASSED [ 13%]
    tests/test_instrdiscovery_install_upgrade.py::test_dry_run_preview_makes_zero_filesystem_writes PASSED [ 20%]
    tests/test_instrdiscovery_install_upgrade.py::test_local_modification_preserves_edited_section_and_upgrades_untouched_sibling[pointer] PASSED [ 26%]
    tests/test_instrdiscovery_install_upgrade.py::test_prior_opt_out_honors_decline_tombstone_across_upgrades[pointer] PASSED [ 33%]
    tests/test_instrdiscovery_install_upgrade.py::test_fresh_install_compact_block_resolves_destinations_and_zero_dangles PASSED [ 40%]
    tests/test_instrdiscovery_install_upgrade.py::test_upgrade_from_frozen_long_baseline_preserves_user_bytes_and_shrinks_block PASSED [ 46%]
    tests/test_instrdiscovery_install_upgrade.py::test_local_modification_preserves_edited_section_and_upgrades_untouched_sibling[reporting] PASSED [ 53%]
    tests/test_instrdiscovery_install_upgrade.py::test_repeat_unchanged_install_produces_zero_diffs_and_zero_warnings PASSED [ 60%]
    tests/test_instrdiscovery_install_upgrade.py::test_command_shims_remain_compact_and_do_not_absorb_relocated_pointer_prose PASSED [ 66%]
    tests/test_instrdiscovery_install_upgrade.py::test_native_instruction_files_mirror_only_when_present PASSED [ 73%]
    tests/test_instrdiscovery_install_upgrade.py::test_uninstall_strips_only_managed_block_and_leaves_user_bytes_identical PASSED [ 80%]
    tests/test_instrdiscovery_install_upgrade.py::test_prior_opt_out_honors_decline_tombstone_across_upgrades[reporting] PASSED [ 86%]
    tests/test_instrdiscovery_install_upgrade.py::test_runner_prompts_and_ipd_scaffolds_do_not_absorb_relocated_pointer_prose PASSED [ 93%]
    tests/test_instrdiscovery_install_upgrade.py::test_uninstall_keeps_absent_native_files_absent_and_preserves_agents_user_bytes PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 15 passed in 3.36s ==============================
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_installer.py tests/test_section_consent.py -v` showing the behavioral shim, runner-prompt, and IPD-scaffold non-bloat tests pass with 0 unlisted slow tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_install_upgrade.py tests/test_installer.py tests/test_section_consent.py -v
    collected 193 items
    tests/test_installer.py (166 passed)
    tests/test_section_consent.py (12 passed)
    tests/test_instrdiscovery_install_upgrade.py (15 passed, including test_command_shims_remain_compact_and_do_not_absorb_relocated_pointer_prose and test_runner_prompts_and_ipd_scaffolds_do_not_absorb_relocated_pointer_prose)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ======================== 193 passed in 65.60s (0:01:05) ========================
    (exit 0)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3901 passed, 1 skipped, 7 warnings in 25.03s
    (exit 0)

    $ aw check
    AW check  all                                                           12397 ms
    ✓ CONFORMS  4427 all checked
    Evidence
      plans  11   specs  3   prompts  6   research  148   backlog  14   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1987   other  2217
      errors  0   warnings  0   info  49
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 96goy-cit76 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` is `tests/test_instrdiscovery_install_upgrade.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 96goy-cit76 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 96goy-cit76 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
