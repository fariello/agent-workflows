---
id: 60rub-foq30
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/60rub-foq30.jsonl; use `aw show 60rub-foq30`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Verify packaged distribution and legacy, companion, and clean-delta layouts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Verify that every relocated instruction destination referenced by the shortened `aw:block` ships inside the built wheel distribution and resolves cleanly independent of the AW development checkout. Verify the same link-resolution, byte-budget, and storage-boundary guarantees across all three alternate modes: legacy `.agents/` layout, `public-target-private-companion` companion records mode, and `completely-clean-target` clean-delta zero-target-write mode (backlog `40web-nos22` R3 and A4).

```mermaid
flowchart TD
    A["Build wheel via python3 -m build --wheel and extract agent_workflows/_data/.aw/system"] --> B["Install from extracted packaged root into isolated temp repo (register=False)"]
    B --> C["Verify aw:block budget, all referenced paths resolve, and 0 dangling refs"]
    D["Run alternate-layout and storage-mode installs"] --> E["Legacy .agents/ layout (target_layout=legacy)"]
    D --> F["Companion mode (public-target-private-companion)"]
    D --> G["Clean-delta mode (--preset completely-clean-target, zero target writes)"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Verify packaged wheel distribution resource resolution

- [x] E-01 Create `tests/test_instrdiscovery_packaging_layouts.py` with behavioral tests proving every relocated destination ships in the built wheel distribution and resolves without the AW development checkout.
  1. Follow the established `tests/test_packaging.py` pattern: build the wheel once in `setUpClass` via `subprocess.run([sys.executable, "-m", "build", "--wheel", "--outdir", str(outdir)], cwd=str(REPO_ROOT), ...)` into a temporary directory, skip via `unittest.SkipTest` only if `import build` fails or an `OSError` occurs, and raise `AssertionError` loudly if `build` is installed and the wheel build fails (never silently concealing packaging regressions as skips). Leave the wheel test class unmarked by `@pytest.mark.slow` (per `tests/test_packaging.py` OQ-01) so packaging regressions remain blocking in bare `python3 -m pytest` and CI; building in `setUpClass` keeps each individual `test_*` method's `call` duration well under 2.0 seconds.
  2. Extract `agent_workflows/_data/.aw/system/` from the built wheel archive into an isolated temporary directory completely separate from the AW source checkout. Install into a fresh temporary target repository using ONLY the extracted packaged `.aw/system/workflows` tree as `source_root` (`engine.install_into_repo(..., register=False)` with isolated `AW_HOME` and `HOME` so `$AW_HOME/config/registry.json` is never mutated), and verify: (a) `AGENTS.md` `aw:block` is `<= 8,192` UTF-8 bytes excluding the trailing newline per R1 (or the documented A2 ceiling from `44zaw-pav94` if an exception was recorded), (b) every workflow, template, and quickstart path referenced inside `aw:block` resolves to an existing non-empty file in the installed target repository (and exists in the wheel archive), and (c) `agent_workflows/doctor.py::probe_installed_doc_references` returns zero dangling-reference findings.
  - Depends on: none
  - Expected outcome: Packaged wheel verification proves zero reliance on files present only in the AW development checkout and runs in bare `python3 -m pytest` with zero host-registry mutations.
  - Execution state: performed

### Task group 2: Verify legacy, companion, and clean-delta install modes

- [x] E-02 Add behavioral tests in `tests/test_instrdiscovery_packaging_layouts.py` covering legacy `.agents/` layout, companion records storage, and clean-delta zero-target-write mode.
  1. **Legacy layout (`target_layout="legacy"`):** install into a temporary legacy `.agents/workflows/` repo (`engine.install_into_repo(..., target_layout="legacy", register=False)` with isolated `AW_HOME`/`HOME`), assert `AGENTS.md` `aw:block` is `<= 8,192` UTF-8 bytes excluding the trailing newline (or documented A2 ceiling), contains `.agents/workflows/...` paths with zero `.aw/` path leaks, every referenced path resolves in the target repo, and `doctor.probe_installed_doc_references` returns zero dangling references.
  2. **Companion records storage (`public-target-private-companion`):** configure a temporary target + external companion repo pair (`records_backend="companion"`), run install (`register=False` with isolated `AW_HOME`/`HOME`), assert the target's `AGENTS.md` retains the companion storage rule (`aw path records`, no target-local `.aw/records/` writes), remains compact (verifying exact UTF-8 byte count including the ~636-byte conditional companion section and confirming comfortable 32,768-byte headroom), writes no target-local `.aw/records/` directory, and passes `doctor.probe_installed_doc_references` with zero findings.
  3. **Clean-delta mode (`--preset completely-clean-target`, `delivery_mode="clean-delta"`):** invoke `aw install <target> --preset completely-clean-target -y --no-interactive` with isolated temporary `HOME` and `AW_HOME` (matching `tests/test_system_root_accessor.py::test_write_side_clean_delta_install`), capture the target repository's complete file-tree snapshot and `git status --porcelain --ignored` before and after, and assert ZERO files or bytes are created or modified inside the target repository while the framework bundle (`VERSION`, `managed-sections.json`, `layout.json`, `workflows/index.md`, and relocated workflow bodies) lands cleanly under `$AW_HOME/projects/<project_id>/system/`.
  4. Write behavioral tests only (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`) and keep each test method's `call` duration under 2.0 seconds (`0 unlisted slow tests`). Only if an unavoidable test method's `call` phase exceeds 2.0 seconds, append `<node_id><TAB><reason>` to `tests/slow_allowlist.txt` (do not mark blocking packaging tests `@pytest.mark.slow`); if `tests/slow_allowlist.txt` requires no edit, acknowledge it with `--scope-ack` at finalize. Run targeted tests, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01
  - Expected outcome: All packaged-distribution, legacy, companion, and clean-delta tests pass with 0 unlisted slow tests, and `mypy`, bare `pytest`, and `aw check` exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `pyproject.toml` packages `.aw/system` into `agent_workflows/_data/.aw/system` via `[tool.hatch.build.targets.wheel.force-include]`.
- `tests/test_packaging.py` builds the wheel once in `setUpClass` via `python3 -m build --wheel` and deliberately stays unmarked by `@pytest.mark.slow` so packaging guards run in bare `pytest` and CI.
- Any test method whose `call` phase exceeds 2.0 seconds (`AW_SLOW_REPORT_SECONDS`) must be documented in `tests/slow_allowlist.txt` using `<node_id><TAB><reason>`.
- Always pass `register=False` and isolate `AW_HOME`/`HOME` when calling `engine.install_into_repo` in tests so host `$AW_HOME/config/registry.json` is never mutated.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Run tests bare with `python3 -m pytest`; commit through `aw commit 60rub-foq30 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `pyproject.toml` force-includes `.aw/system` into `agent_workflows/_data/.aw/system`, `agent_workflows/_compat.py::packaged_source_root` resolves workflows from that bundled directory when installed from a wheel, and `tests/test_packaging.py` builds the wheel in `setUpClass` via `python3 -m build --wheel` without `@pytest.mark.slow`. | `pyproject.toml`, `agent_workflows/_compat.py::packaged_source_root`, `tests/test_packaging.py` | Extracting and installing from a built wheel into an isolated temp directory catches any reference pointing at a dev-only file such as `docs/` or `tools/` while keeping the guard active in bare `pytest`. |
| F-02 | Non-default install modes span `engine.install_into_repo(..., target_layout="legacy", register=False)` (legacy `.agents/`), `public-target-private-companion` (`records_backend="companion"`), and `aw install <target> --preset completely-clean-target -y --no-interactive` (`delivery_mode="clean-delta"`, writing under `$AW_HOME/projects/<project_id>/system/` with zero target writes). | `agent_workflows/engine.py::install_into_repo`, `agent_workflows/project_schema.py`, `tests/test_system_root_accessor.py::test_write_side_clean_delta_install` | All three modes must be verified through their real entry points with isolated `AW_HOME`/`HOME` after shortening `agents_pointer_prose` to meet backlog `40web-nos22` R3 and A4. |

## Proposed changes (ordered, validatable)

1. Add packaged wheel build/extraction (following `tests/test_packaging.py`) and isolated-install verification tests in `tests/test_instrdiscovery_packaging_layouts.py` (E-01).
2. Add legacy, companion, and `completely-clean-target` clean-delta behavioral tests in `tests/test_instrdiscovery_packaging_layouts.py` and update `tests/slow_allowlist.txt` only if a test method's `call` phase exceeds 2.0 seconds (E-02).

## Deferred / out of scope (with reason)

- Running the paired live candidate-vs-control walk-test comparison is owned by Order 13 (`33qap-xaz73`).
  - Carrier: 33qap-xaz73
- Reconciling A1-A9 acceptance evidence and operator docs is owned by Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. This plan adds only `tests/test_instrdiscovery_packaging_layouts.py` and, only if needed for a >2.0 s `call` phase, an allowlist line in `tests/slow_allowlist.txt`.
- Under-scope: none for R3 packaged distribution and alternate layout verification.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py tests/test_packaging.py tests/test_slow_report.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan adds packaging and layout verification tests; operator docs are updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Every packaging and alternate-layout requirement is specified in backlog `40web-nos22` R3 and A4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output of the packaged-wheel isolated-install test in `tests/test_instrdiscovery_packaging_layouts.py` confirming `aw:block` meets the 8,192-byte R1 target (or documented A2 ceiling), every moved reference resolves from the wheel bundle independent of the dev checkout, and `doctor.probe_installed_doc_references` returns zero findings.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py::PackagedWheelResolutionTests -v
    collected 2 items
    tests/test_instrdiscovery_packaging_layouts.py::PackagedWheelResolutionTests::test_wheel_extracted_install_meets_budget_resolves_all_references_and_zero_dangles PASSED [ 50%]
    tests/test_instrdiscovery_packaging_layouts.py::PackagedWheelResolutionTests::test_wheel_extracted_legacy_install_resolves_without_dev_checkout PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 2 passed in 3.23s ==============================
    (exit 0; packaged aw:block=8144 B <= 8192 B, legacy aw:block=7971 B <= 8192 B, all relocated workflows/templates/quickstart ship non-empty in wheel and resolve from extracted wheel bundle independent of dev checkout, 0 doctor.probe_installed_doc_references findings, 0 host registry mutations)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py tests/test_packaging.py tests/test_slow_report.py -v` covering legacy, companion (including zero stray target-local `.aw/records/`), and `completely-clean-target` clean-delta (zero target writes) modes with 0 unlisted slow tests, plus `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_instrdiscovery_packaging_layouts.py tests/test_packaging.py tests/test_slow_report.py -v
    collected 9 items
    tests/test_packaging.py::PackagingTests::test_wheel_ship_vs_dev_boundary PASSED [ 11%]
    tests/test_packaging.py::PackagingTests::test_wheel_declares_only_the_allowlisted_runtime_dependency PASSED [ 22%]
    tests/test_instrdiscovery_packaging_layouts.py::test_clean_delta_install_zero_target_writes_and_complete_home_bundle PASSED [ 33%]
    tests/test_instrdiscovery_packaging_layouts.py::test_legacy_layout_install_meets_budget_zero_aw_leaks_and_zero_dangles PASSED [ 44%]
    tests/test_instrdiscovery_packaging_layouts.py::test_companion_records_mode_preserves_rule_compact_budget_and_no_local_records PASSED [ 55%]
    tests/test_instrdiscovery_packaging_layouts.py::PackagedWheelResolutionTests::test_wheel_extracted_install_meets_budget_resolves_all_references_and_zero_dangles PASSED [ 66%]
    tests/test_instrdiscovery_packaging_layouts.py::PackagedWheelResolutionTests::test_wheel_extracted_legacy_install_resolves_without_dev_checkout PASSED [ 77%]
    tests/test_slow_report.py::SlowReportBehaviorTests::test_listed_slow_test_is_omitted_from_warning_and_exits_zero PASSED [ 88%]
    tests/test_slow_report.py::SlowReportBehaviorTests::test_unlisted_slow_test_is_named_in_warning_and_exits_zero PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 8.28s ==============================
    (exit 0; tests/slow_allowlist.txt required no edit because every test call phase is <= 0.64s, acknowledged via --scope-ack at finalize; companion aw:block=8780 B with +636 B conditional companion section and 23988 B headroom under 32768 B, zero target-local .aw/records/, zero target writes in clean-delta mode)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3906 passed, 1 skipped, 7 warnings in 26.44s
    (exit 0)

    $ aw check
    AW check  all                                                           14208 ms
    ✓ CONFORMS  4425 all checked
    Evidence
      plans  10   specs  3   prompts  6   research  148   backlog  14   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1987   other  2216
      errors  0   warnings  0   info  49
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 60rub-foq30 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `tests/test_instrdiscovery_packaging_layouts.py` and `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path (such as `tests/slow_allowlist.txt` if all test methods stay under 2.0 seconds) with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 60rub-foq30 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 60rub-foq30 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
