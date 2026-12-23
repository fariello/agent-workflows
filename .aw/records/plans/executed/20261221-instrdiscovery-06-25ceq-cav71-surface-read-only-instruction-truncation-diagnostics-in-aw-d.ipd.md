---
id: 25ceq-cav71
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/25ceq-cav71.jsonl; use `aw show 25ceq-cav71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Surface read-only instruction truncation diagnostics in aw doctor

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Integrate the read-only instruction-byte calculator (`agent_workflows/instruction_budget.py`, Order 05 `12ced-top60`) into `aw doctor` and `agent_workflows/check_engine.py`. Surface privacy-safe truncation warnings, unreadable-file diagnostics, and cause-specific remedies with fact parity across human, `--json`, and `--agent` / `--agent --verbose` outputs, while keeping unknown-cap and disabled host limits non-failing (backlog `40web-nos22` R4 and A5).

```mermaid
flowchart TD
    A["aw doctor runs probe_instruction_budget(repo_root, cwd=cwd)"] --> B{"Budget evaluation result"}
    B -->|Exceeds verified or estimated limit| C["Emit doctor.instruction-truncation-risk (warning, exit 1)"]
    B -->|Unreadable eligible instruction file| D["Emit doctor.instruction-file-unreadable (warning, exit 1)"]
    B -->|Within limit, disabled, or unknown host cap| E["Record instruction_budget Evidence only (no drift, clean exit 0)"]
    C --> F["Render human summary, --json report, and --agent / --agent --verbose outputs"]
    D --> F
    E --> F
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Register diagnostic rules and add doctor probe

- [x] E-01 Register instruction-budget rule specs in `agent_workflows/check_engine.py` and implement `InstructionBudgetProbeResult` and `probe_instruction_budget` in `agent_workflows/doctor.py`.
  1. In `agent_workflows/check_engine.py::RULE_REGISTRY`, register `"doctor.instruction-truncation-risk"` and `"doctor.instruction-file-unreadable"` at `"warning"` severity (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`, invariant `""`). Ensure within-limit, unknown-cap, and disabled-limit states emit zero warning or error `Drift` items so `artifact_core.drift_exit_code` does not fail installations solely because a host limit is unknown or disabled.
  2. In `agent_workflows/doctor.py`, add `InstructionBudgetProbeResult` with safe defaults on all fields and a `to_dict()` method exposing: `host`, `cwd`, `codex_spec_version`, `eligible_files` (repo-relative or `$HOME`-sanitized paths and byte counts only), `unreadable_files`, `total_bytes`, `aw_block_bytes`, `project_owned_bytes`, `effective_limit_bytes`, `limit_state`, `limit_source_note`, `excess_bytes`, `remaining_bytes`, `first_affected_file`, `omitted_later_files`, `primary_cause`, and `drift`. Never include private instruction prose or unsanitized local home paths in any field.
  3. Implement `probe_instruction_budget(repo_root: Path, cwd: Optional[Path] = None, *, host: str = "codex", home_dir: Optional[Path] = None, env: Optional[Mapping[str, str]] = None) -> InstructionBudgetProbeResult` (proposed) delegating discovery and byte calculation to `agent_workflows/instruction_budget.py`. Emit `core.Drift` with explicit `severity="warning"` for:
     - (a) `doctor.instruction-truncation-risk` (located at `first_affected_file` or `"<instructions>"`): format the concise R4 detail distinguishing single-file vs multi-file totals (for 1 eligible file: `"Codex may omit <excess> bytes from <file>. The file contains <total> bytes. AW supplies <aw_bytes>. The <default|configured> allowance is <limit>."`; for multiple files: `"Codex may omit <excess> bytes starting at <file>. Eligible instruction files contain <total> bytes across <N> files. AW supplies <aw_bytes>. The <default|configured> allowance is <limit>."`), append any `omitted_later_files`, and include an explicit cause marker (`cause: aw_excess`, `cause: project_owned`, or `cause: combined`) so `build_remediation` selects the exact cause-specific remedy cleanly.
     - (b) `doctor.instruction-file-unreadable` (located at each unreadable eligible file path): report that the eligible instruction file could not be read without crashing the probe.
  - Depends on: none
  - Expected outcome: `check_engine.rule_spec` resolves both new doctor rules to `"warning"`, and `probe_instruction_budget` returns deterministic, read-only, privacy-safe measurements and `warning`-severity `Drift` items without exposing user prose or raw home paths.
  - Execution state: performed

### Task group 2: Wire probe into DoctorReport, remedies, and all output renderers

- [x] E-02 Integrate `probe_instruction_budget` into `DoctorReport`, `collect_doctor_report`, `build_remediation`, `render_human_report`, `inspect_repo`, and `run` in `agent_workflows/doctor.py`.
  1. Add `instruction_budget: InstructionBudgetProbeResult = field(default_factory=InstructionBudgetProbeResult)` to `DoctorReport` (preserving backward compatibility for existing callers constructing `DoctorReport(...)` without it, such as `tests/test_doctor.py`), include `"instruction_budget": self.instruction_budget.to_dict()` in `DoctorReport.to_dict()`, accept optional `cwd: Optional[Path] = None` in `collect_doctor_report` and `inspect_repo`, resolve the caller's working subdirectory inside `repo_root` in `doctor.run` and pass `cwd` through, run `probe_instruction_budget(repo_root, cwd=cwd)` inside `collect_doctor_report` (wrapped in non-crashing error isolation like sibling probes), and include `instruction_budget.drift` in the deduplicated `all_drift` list.
  2. Add dedicated branches in `build_remediation` (keeping every non-`None` `Remediation.command` directly runnable with zero `<...>` placeholders per `tests/test_doctor.py::DoctorRemediationTests.test_remediation_family_guard`):
     - (a) `doctor.instruction-truncation-risk` for `aw_excess`: recommend refreshing the AW-managed block (`command="aw install"`) or moving task-specific references out of the startup block.
     - (b) `doctor.instruction-truncation-risk` for `project_owned`: `command=None`; recommend shortening project-owned startup prose or moving task-specific guidance to linked docs, and note that an operator can raise a known host setting (`project_doc_max_bytes`) if appropriate.
     - (c) `doctor.instruction-truncation-risk` for `combined`: `command="aw install"`; recommend both refreshing the AW-managed block via `aw install` and shortening project-owned startup prose or moving details to linked docs (plus optional `project_doc_max_bytes` adjustment).
     - (d) `doctor.instruction-file-unreadable`: `command=None`; recommend checking file permissions or encoding on the unreadable instruction file rather than falling through to the artifact-frontmatter fallback.
     Never modify user configuration, delete text, or rewrite files during diagnosis.
  3. Add an `"instruction_budget"` `Evidence` record to `inspect_repo` (carrying host, cwd, `codex_spec_version`, eligible file paths and byte counts, total/AW/project bytes, effective allowance, `limit_state`, `limit_source_note`, excess/remaining bytes, `first_affected_file`, `omitted_later_files`, and `primary_cause`, with `status="clean"` when `instruction_budget.drift` is empty and `"findings"` otherwise) and add a clear `"Instruction Budget"` section to `render_human_report` (with zero em or en dashes). Ensure human output, `--json`, `--agent` (compact rule/location/`findings_by_severity`), and `--agent --verbose` (full `Diagnostic` detail/severity/fix and `instruction_budget` `Evidence`) agree on every fact.
  - Depends on: E-01
  - Expected outcome: `aw doctor`, `aw doctor --json`, `aw doctor --agent`, and `aw doctor --agent --verbose` all surface consistent instruction-budget facts, cause-specific remedies, and exit codes (0 when clean, unknown, or disabled; 1 when truncation risk or an unreadable eligible file is detected), while leaving the checkout untouched.
  - Execution state: performed

### Task group 3: Add end-to-end doctor behavioral tests

- [x] E-03 Create `tests/test_doctor_instruction_budget.py` testing `aw doctor` human, `--json`, `--agent`, and `--agent --verbose` parity, remedies, exit behavior, privacy, and read-only guarantees.
  1. Test a clean repo with the shortened AW block (under 32,768 bytes) using isolated `HOME`/`CODEX_HOME`: `doctor.inspect_repo` returns exit 0, `status == "clean"`, and structured `instruction_budget` evidence matches human, `--json`, and `--agent --verbose` outputs.
  2. Test warning cases using isolated `HOME`/`CODEX_HOME`: (a) AW-excess using the frozen overweight baseline loaded dynamically from `tests/fixtures/instrdiscovery/baseline_control.json` (37,865 bytes at 2026-12-23 review time), (b) project-owned excess > 32,768 bytes, (c) combined AW + project excess, (d) a nested subproject `cwd` omitting a later file after exact exhaustion, and (e) an unreadable eligible instruction file (`doctor.instruction-file-unreadable` via a simulated `PermissionError` reader seam so the test never skips on root or Windows). Verify `aw doctor` returns exit 1, emits the expected rule at `"warning"` severity, reports exact byte counts and `first_affected_file` across human, `--json`, `--agent` (compact rule/location/severity counts), and `--agent --verbose` (full detail/fix/evidence), gives the matching cause-specific placeholder-free remedy, never prints sentinel private user prose or raw injected `home_dir` paths, and leaves all repo files and `git status` byte-identical.
  3. Test raised limit (`verified`, exit 0), disabled limit (`disabled`, exit 0), estimated default (`estimated` with `limit_source_note`), and unknown-cap host (`unknown`, exit 0 without failing the installation). Verify existing `tests/test_doctor.py`, `tests/test_doctor_diagnostic_severity.py`, and `tests/test_companion_doctor_and_carriers.py` continue to pass. Write behavioral tests only (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`), mark fast tests `@pytest.mark.core`, and keep every test case under 2.0 seconds (`0 unlisted slow tests`).
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_doctor_instruction_budget.py` and existing doctor suites pass with 0 unlisted slow tests, `python3 -m mypy agent_workflows` passes, bare `python3 -m pytest` passes with zero regressions, and `aw check` exits 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::drift_exit_code` returns exit 1 for any `"warning"` or `"error"` drift and exit 0 when only `"info"` advisories exist (or drift is empty).
- `agent_workflows/doctor.py::inspect_repo` and `agent_workflows/result_types.py::CommandResult.to_agent_record` govern fact parity across human, `--json`, compact `--agent`, and full `--agent --verbose` outputs (`docs/cli-output-contract.md`).
- `tests/test_doctor.py::DoctorRemediationTests.test_remediation_family_guard` requires every non-`None` `Remediation.command` emitted by `build_remediation` to be directly runnable with zero `<...>` placeholders.
- Because Order 10 (`44zaw-pav94`) shrinks `engine.agents_managed_block` to `<= 8` KiB before this plan executes, fresh-install doctor tests in `tests/test_doctor.py` and `tests/test_companion_doctor_and_carriers.py` remain free of `doctor.instruction-truncation-risk` findings when this warning goes live.
- Tests must assert observable behavior, outputs, exit codes, and side effects (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`); runtime modules stay Python 3.9+ stdlib-only (`DECISIONS.md` D138).
- Run tests bare with `python3 -m pytest`; commit through `aw commit 25ceq-cav71 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `tests/test_doctor.py` (`test_clean_repo_no_findings`, `test_run_no_findings_exit0`, `test_inspect_repo_and_cli_parity_across_states`) asserts exit 0 / zero findings on healthy installed repos, and `tests/test_companion_doctor_and_carriers.py` inspects installed companion repos via `doctor.inspect_repo`. | `tests/test_doctor.py`, `tests/test_companion_doctor_and_carriers.py` | Depending on `executed:44zaw-pav94` (Order 10) ensures newly installed repos are `<= 8` KiB before `doctor.instruction-truncation-risk` becomes a failing warning, avoiding temporary suite breakage (backlog `40web-nos22` R6). |
| F-02 | `agent_workflows/check_engine.py::RULE_REGISTRY` registers existing doctor rules (`doctor.dangling-doc-reference`, `doctor.companion-stray-target-records`, `doctor.completion-loader-inactive`), and `agent_workflows/doctor.py::DoctorReport` is instantiated directly by `tests/test_doctor.py` without an `instruction_budget` argument. | `agent_workflows/check_engine.py::RULE_REGISTRY`, `agent_workflows/doctor.py::DoctorReport` | Registering both new doctor rules in `RULE_REGISTRY` avoids fallback-to-error classification, and giving `DoctorReport.instruction_budget` a `default_factory` preserves backward compatibility with existing callers. |
| F-03 | `agent_workflows/doctor.py::build_remediation` takes `(d: core.Drift, repo_root: Path)` only, and `agent_workflows/result_types.py::CommandResult.to_agent_record` emits full diagnostic detail/fix and nested evidence under `--agent --verbose` while keeping compact `--agent` minimal. | `agent_workflows/doctor.py::build_remediation`, `agent_workflows/result_types.py::CommandResult.to_agent_record` | Encoding the `primary_cause` (`aw_excess`, `project_owned`, `combined`) on the truncation `Drift` lets `build_remediation` dispatch cause-specific remedies cleanly, and testing both `--agent` and `--agent --verbose` verifies complete machine parity. |

## Proposed changes (ordered, validatable)

1. Register `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` in `agent_workflows/check_engine.py::RULE_REGISTRY` and add `InstructionBudgetProbeResult` and `probe_instruction_budget` in `agent_workflows/doctor.py` (E-01).
2. Wire `InstructionBudgetProbeResult` (with `default_factory`) and `cwd` propagation into `DoctorReport`, `collect_doctor_report`, `build_remediation` (covering `aw_excess`, `project_owned`, `combined`, and `doctor.instruction-file-unreadable`), `render_human_report`, `inspect_repo`, and `run` (E-02).
3. Add `tests/test_doctor_instruction_budget.py` testing all R4 output modes (`human`, `--json`, `--agent`, `--agent --verbose`), remedies, unreadable-file handling, nested `cwd`, exit codes, privacy/home-path redaction, and read-only guarantees (E-03).

## Deferred / out of scope (with reason)

- Updating `docs/troubleshooting.md` with operator guidance on interpreting and remedying `doctor.instruction-truncation-risk` is owned by Set `instrdiscovery` Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. Only `agent_workflows/doctor.py`, `agent_workflows/check_engine.py`, and `tests/test_doctor_instruction_budget.py` are modified.
- Under-scope: none for R4 `aw doctor` integration.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_doctor_instruction_budget.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_companion_doctor_and_carriers.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json`

## Spec / documentation sync

N/A with reason: `docs/troubleshooting.md` and `docs/cli-output-contract.md` operator guidance is updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Exit behavior, human/machine parity, privacy constraints, and remedy wording are specified in backlog `40web-nos22` R4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` showing both registered `"warning"` rule specs (`doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable`) and `python3 -m mypy agent_workflows/doctor.py agent_workflows/check_engine.py` exit 0.
  - Observed evidence:
    ```text
    $ git diff -- agent_workflows/check_engine.py
    diff --git a/agent_workflows/check_engine.py b/agent_workflows/check_engine.py
    index 7a50fe828..845ad9b40 100644
    --- a/agent_workflows/check_engine.py
    +++ b/agent_workflows/check_engine.py
    @@ -1188,6 +1188,16 @@ RULE_REGISTRY: Dict[str, RuleSpec] = {
         "doctor.completion-loader-inactive": RuleSpec(
             "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
         ),
    +    # instrdiscovery Order 06 (25ceq-cav71 E-01, backlog 40web-nos22 R4/A5): warning when eligible
    +    # startup instruction files exceed a verified or estimated host byte allowance.
    +    "doctor.instruction-truncation-risk": RuleSpec(
    +        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    +    ),
    +    # instrdiscovery Order 06 (25ceq-cav71 E-01, backlog 40web-nos22 R4/A5): warning when an
    +    # eligible startup instruction file cannot be read during read-only byte calculation.
    +    "doctor.instruction-file-unreadable": RuleSpec(
    +        "warning", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, ""
    +    ),
     }

    $ python3 -m mypy agent_workflows/doctor.py agent_workflows/check_engine.py
    Success: no issues found in 2 source files
    (exit 0)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `"instruction_budget"` evidence excerpt from `aw doctor --json` (invoked via `doctor.inspect_repo` with an isolated temporary `HOME` and unset `CODEX_HOME`) on this repository showing exact byte counts, `codex_spec_version`, `limit_state`, zero `doctor.instruction-truncation-risk` or `doctor.instruction-file-unreadable` diagnostics on the shortened `AGENTS.md`, and zero private prose or raw home-path leaks.
  - Observed evidence:
    ```json
    {
      "instruction_budget_evidence": {
        "key": "instruction_budget",
        "value": {
          "host": "codex",
          "cwd": ".",
          "codex_spec_version": "codex-cli 0.180.0 (developers.openai.com/codex/guides/agents-md; codex-rs/core/src/agents_md.rs)",
          "eligible_files": [
            {
              "path": "AGENTS.md",
              "total_bytes": 27035,
              "aw_block_bytes": 8144,
              "project_owned_bytes": 18891,
              "start_offset": 0,
              "end_offset": 27035,
              "line_ending_style": "lf",
              "aw_block_status": "ok"
            }
          ],
          "unreadable_files": [],
          "total_bytes": 27035,
          "aw_block_bytes": 8144,
          "project_owned_bytes": 18891,
          "effective_limit_bytes": 32768,
          "limit_state": "estimated",
          "limit_source_note": "Using documented Codex default (32768 bytes); no project_doc_max_bytes override configured.",
          "excess_bytes": 0,
          "remaining_bytes": 5733,
          "first_affected_file": null,
          "omitted_later_files": [],
          "primary_cause": "none"
        },
        "status": "clean",
        "detail": ""
      },
      "instruction_diagnostics": []
    }
    ```
    Verified zero raw temporary `HOME` path leaks and zero private instruction prose in `instruction_budget` evidence (exit 0).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_doctor_instruction_budget.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_companion_doctor_and_carriers.py -v` (confirming all R4 causes including `combined` and `doctor.instruction-file-unreadable`, nested `cwd`, `human`/`--json`/`--agent`/`--agent --verbose` parity, privacy/home-path redaction, and 0 unlisted slow tests), `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_doctor_instruction_budget.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_companion_doctor_and_carriers.py -v
    collected 88 items
    tests/test_doctor_instruction_budget.py::test_clean_repo_shortened_aw_block_parity_across_all_modes PASSED
    tests/test_doctor_instruction_budget.py::test_warning_nested_subproject_cwd_omits_later_file_after_exact_exhaustion PASSED
    tests/test_doctor_instruction_budget.py::test_limit_state_disabled_exits_clean PASSED
    tests/test_doctor_instruction_budget.py::test_limit_state_unknown_host_does_not_fail_installation PASSED
    tests/test_doctor_instruction_budget.py::test_limit_states_verified_raised_and_configured_exceeded PASSED
    tests/test_doctor_instruction_budget.py::test_warning_combined_excess_remedy_and_parity PASSED
    tests/test_doctor_instruction_budget.py::test_warning_project_owned_excess_remedy_and_parity PASSED
    tests/test_doctor_instruction_budget.py::test_instruction_budget_rules_registered_at_warning_severity PASSED
    tests/test_doctor_instruction_budget.py::test_warning_aw_excess_frozen_baseline_parity_privacy_and_readonly PASSED
    tests/test_doctor_instruction_budget.py::test_doctor_report_backward_compatible_without_instruction_budget PASSED
    tests/test_doctor_instruction_budget.py::test_warning_unreadable_instruction_file_via_reader_seam PASSED
    tests/test_doctor_diagnostic_severity.py (3 passed)
    tests/test_companion_doctor_and_carriers.py (20 passed)
    tests/test_doctor.py (54 passed)
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 88 passed in 18.34s ==============================
    (exit 0)

    $ python3 -m mypy agent_workflows
    Success: no issues found in 266 source files
    (exit 0)

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3886 passed, 1 skipped, 7 warnings in 28.46s
    (exit 0)

    $ aw check
    AW check  all                                                           13690 ms
    ✓ CONFORMS  4429 all checked
    Evidence
      plans  12   specs  3   prompts  6   research  148   backlog  14   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1987   other  2218
      errors  0   warnings  0   info  49
    (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 25ceq-cav71 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `agent_workflows/doctor.py`, `agent_workflows/check_engine.py`, and `tests/test_doctor_instruction_budget.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 25ceq-cav71 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 25ceq-cav71 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
