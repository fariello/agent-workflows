---
id: 25ceq-cav71
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/25ceq-cav71.jsonl; use `aw show 25ceq-cav71`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Surface read-only instruction truncation diagnostics in aw doctor

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Integrate the read-only instruction-byte calculator (`agent_workflows/instruction_budget.py`, Order 05 `12ced-top60`) into `aw doctor` and `agent_workflows/check_engine.py` so operators receive clear, privacy-safe warnings and actionable remedies whenever eligible project instructions risk truncation, with complete fact parity across human, `--json`, and `--agent` outputs and safe exit behavior when host limits are unknown or disabled (backlog `40web-nos22` R4 and A5).

```mermaid
flowchart TD
    A["aw doctor runs probe_instruction_budget"] --> B{"Budget evaluation result"}
    B -->|Exceeds verified or estimated limit| C["Emit doctor.instruction-truncation-risk (warning, exit 1)"]
    B -->|Unreadable eligible instruction file| D["Emit doctor.instruction-file-unreadable (warning, exit 1)"]
    B -->|Within limit, disabled, or unknown host cap| E["Record structured Evidence only (info/clean, exit 0)"]
    C --> F["Render human summary, --json report, and --agent Diagnostic + Remedy"]
    D --> F
    E --> F
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Register diagnostic rules and add doctor probe

- [ ] E-01 Register instruction-budget rule specs in `agent_workflows/check_engine.py` and implement `InstructionBudgetProbeResult` and `probe_instruction_budget` in `agent_workflows/doctor.py`.
  1. In `agent_workflows/check_engine.py::RULE_REGISTRY`, register `"doctor.instruction-truncation-risk"` at `"warning"` severity (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`) and `"doctor.instruction-file-unreadable"` at `"warning"` severity (`ASSURANCE_REPOSITORY`, `DET_DETERMINISTIC`). Ensure unknown-cap and disabled-limit states emit zero warning/error `Drift` items so `core.drift_exit_code` does not fail installations solely because a host limit is unknown or disabled.
  2. In `agent_workflows/doctor.py`, add `InstructionBudgetProbeResult` (with `to_dict()` exposing host, working directory, eligible files with path and byte counts, total bytes, AW block bytes, project-owned bytes, effective allowance, `limit_state`, excess or remaining bytes, first affected file, omitted later files, `primary_cause`, and `drift`, never printing private instruction contents).
  3. Implement `probe_instruction_budget(repo_root: Path, cwd: Optional[Path] = None) -> InstructionBudgetProbeResult` delegating all discovery and byte math to `agent_workflows/instruction_budget.py`, crafting the warning detail in the concise R4 format (for example: `"Codex may omit <excess> bytes from <file>. The file contains <total> bytes. AW supplies <aw_bytes>. The <default|configured> allowance is <limit>."`) and naming omitted later files when present.
  - Depends on: none
  - Expected outcome: `check_engine.rule_spec` recognizes the new doctor rules, and `probe_instruction_budget` returns deterministic, read-only measurements and `Drift` items without exposing user prose.
  - Execution state: pending

### Task group 2: Wire probe into DoctorReport, remedies, and all output renderers

- [ ] E-02 Integrate `probe_instruction_budget` into `DoctorReport`, `collect_doctor_report`, `build_remediation`, `render_human_report`, and `inspect_repo` in `agent_workflows/doctor.py`.
  1. Add `instruction_budget: InstructionBudgetProbeResult` to `DoctorReport` (included in `DoctorReport.to_dict()`), run `probe_instruction_budget(repo_root)` inside `collect_doctor_report`, and include `instruction_budget.drift` in the deduplicated `all_drift` list.
  2. Add targeted remedies in `build_remediation` / `_categorize_drift`: distinguish excess AW text (`primary_cause == "aw_excess"`, recommending upgrading/refreshing the managed AW block via `aw install` or moving task-specific references) from a long project-owned file (`primary_cause == "project_owned"`, recommending shortening local startup prose or moving details to linked docs, plus noting that an operator can raise a known host setting such as `project_doc_max_bytes` if appropriate). Never modify config, delete text, or rewrite files during diagnosis.
  3. Add an `"instruction_budget"` `Evidence` record to `inspect_repo` and a clear section in `render_human_report` so human output, `--json`, and `--agent` carry identical paths, byte counts, `limit_state`, and remedies.
  - Depends on: E-01
  - Expected outcome: `aw doctor`, `aw doctor --json`, and `aw doctor --agent` all surface identical instruction-budget facts, remedies, and exit codes (0 when clean/unknown/disabled, 1 when truncation risk is detected), while leaving the checkout untouched.
  - Execution state: pending

### Task group 3: Add end-to-end doctor behavioral tests

- [ ] E-03 Create `tests/test_doctor_instruction_budget.py` testing `aw doctor` human, `--json`, and `--agent` parity, exit behavior, privacy, and read-only guarantees.
  1. Test a clean repo with the shortened AW block (under 32,768 bytes): `doctor.inspect_repo` returns exit 0, `status == "clean"`, and structured `instruction_budget` evidence matches human and JSON output.
  2. Test an oversized repo (both AW-excess using the frozen 36.8 KiB baseline and project-owned excess > 32,768 bytes, plus a nested repo omitting a later file): `aw doctor` returns exit 1, emits `doctor.instruction-truncation-risk` at `"warning"` severity, reports exact byte counts and first affected file across human, `--json`, and `--agent`, gives the matching cause-specific remedy, never prints sentinel user prose, and leaves all repo files and `git status` unchanged.
  3. Test raised limit (`verified`, exit 0), disabled limit (`disabled`, exit 0), estimated default (`estimated`), and unknown-cap host (`unknown`, exit 0 without failing the installation). Verify existing `tests/test_doctor.py` and `tests/test_companion_doctor_and_carriers.py` continue to pass. Mark fast tests `@pytest.mark.core`.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_doctor_instruction_budget.py` and existing doctor suites pass, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_core.py::drift_exit_code` returns exit 1 for any `"warning"` or `"error"` drift and exit 0 when only `"info"` advisories exist.
- `agent_workflows/doctor.py::inspect_repo` enforces fact parity across human, `--json`, and `--agent` renderers (`docs/cli-output-contract.md`).
- Because Order 10 (`44zaw-pav94`) shrinks `engine.agents_managed_block` to <= 8 KiB before this plan executes, fresh-install tests in `tests/test_doctor.py` and `tests/test_companion_doctor_and_carriers.py` remain exit 0 clean when this warning goes live.
- Run tests bare with `python3 -m pytest`; commit through `aw commit 25ceq-cav71 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | `tests/test_companion_doctor_and_carriers.py` installs AW into a temporary repo and asserts `doctor.inspect_repo(target)` is clean (exit 0). | `tests/test_companion_doctor_and_carriers.py` | Depending on `executed:44zaw-pav94` (Order 10) ensures newly installed repos are <= 8 KiB before `doctor.instruction-truncation-risk` becomes a failing warning, avoiding temporary suite breakage (backlog `40web-nos22` R6). |
| F-02 | `agent_workflows/check_engine.py::RULE_REGISTRY` registers existing doctor rules (`doctor.dangling-doc-reference`, `doctor.companion-stray-target-records`, `doctor.completion-loader-inactive`). | `agent_workflows/check_engine.py::RULE_REGISTRY` | Registering `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` there keeps severity governance centralized and avoids fallback-to-error classification. |

## Proposed changes (ordered, validatable)

1. Register `doctor.instruction-truncation-risk` and `doctor.instruction-file-unreadable` in `agent_workflows/check_engine.py` and add `probe_instruction_budget` in `agent_workflows/doctor.py` (E-01).
2. Wire `InstructionBudgetProbeResult` into `DoctorReport`, `collect_doctor_report`, `build_remediation`, `render_human_report`, and `inspect_repo` (E-02).
3. Add `tests/test_doctor_instruction_budget.py` testing all R4 output modes, remedies, exit codes, privacy, and read-only guarantees (E-03).

## Deferred / out of scope (with reason)

- Updating `docs/troubleshooting.md` with operator guidance on interpreting and remedying `doctor.instruction-truncation-risk` is owned by Set `instrdiscovery` Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. Only `doctor.py`, `check_engine.py`, and the new doctor test file are modified.
- Under-scope: none for R4 `aw doctor` integration.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_doctor_instruction_budget.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py -v`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check` and `aw doctor --json`

## Spec / documentation sync

N/A with reason: `docs/troubleshooting.md` and `docs/cli-output-contract.md` operator guidance is updated in Order 14 (`98zin-fuy39`).

## Open questions

None open. Exit behavior, human/machine parity, privacy constraints, and remedy wording are specified in backlog `40web-nos22` R4.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- agent_workflows/check_engine.py` showing the registered rule specs and `python3 -m mypy agent_workflows/doctor.py agent_workflows/check_engine.py` exit 0.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw doctor --json` excerpt (generated by `doctor.inspect_repo`) showing the `"instruction_budget"` evidence entry on this repository with exact byte counts and `limit_state`, confirming exit 0 on the shortened `AGENTS.md`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_doctor_instruction_budget.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py -v`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 25ceq-cav71 -- <paths>` and finalize via `aw ipd finalize 25ceq-cav71`.
