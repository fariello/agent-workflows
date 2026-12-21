---
id: 80hup-nib34
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/80hup-nib34.jsonl; use `aw show 80hup-nib34`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Capture repeatable startup instruction baseline and historical truncation fixture

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Establish a repeatable startup-instruction baseline before any generator edit (backlog `40web-nos22` R1 and A1). Record the current checkout state, Agent Workflows (AW) version, installed host versions, install options, root and nested instruction paths, and UTF-8 byte measurements for `AGENTS.md` and its `aw:block` sections. Freeze a self-contained synthetic control snapshot reproducing the 32,768-byte default Codex cutoff across four repository shapes without depending on an old Git checkout or private external repositories.

```mermaid
erDiagram
    BASELINE_MODULE ||--|| CONTROL_SNAPSHOT : generates
    BASELINE_MODULE ||--|| BASELINE_REPORT : summarizes
    CONTROL_SNAPSHOT ||--o{ SYNTHETIC_REPO : defines
    BASELINE_TESTS ||--|| BASELINE_MODULE : verifies
    BASELINE_TESTS ||--|| CONTROL_SNAPSHOT : validates
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement baseline measurement and synthetic cutoff helpers

- [ ] E-01 Create `agent_workflows/walktest_baseline.py` to measure startup instruction bytes, trace AW instruction-loading surfaces, and materialize four synthetic repository fixtures.
  1. Implement pure, stdlib-only measurement functions that read raw UTF-8 bytes of an instruction file, locate the opening `<!-- aw:block -->` and matching closing `<!-- /aw:block -->` markers (including both outer comment markers and excluding the line break after the closing marker), compute UTF-8 byte lengths for the whole file, `aw:block`, `aw:pointer`, `aw:reporting`, and each `###` subsection inside `aw:pointer`, and slice the first `limit_bytes` (default 32,768) to identify the last visible instruction line and the first omitted heading or requirement under both LF and CRLF line endings.
  2. Implement a `capture_baseline_snapshot(repo_root: Path) -> dict[str, Any]` function that records the current Git commit, AW package version (`agent_workflows.versioning`), installed host CLI versions where present on `PATH` (without failing when a host CLI is absent), default install options, root and nested instruction paths, relevant host configuration paths, exact `AGENTS.md` and `aw:block` byte counts, and the full verbatim baseline `aw:block` string rendered by `agent_workflows/engine.py::agents_managed_block` for both `aw` and `legacy` layouts.
  3. Implement synthetic fixture builders for the four R1 control shapes: (a) a normal small repository, (b) a project with project-specific build and test rules placed after `aw:block` (matching the historical VeraClavis ordering and byte profile without accessing VeraClavis), (c) a project with project-specific rules placed before `aw:block`, and (d) a nested subproject repository with a root `AGENTS.md` and a subproject `AGENTS.md`.
  - Depends on: none
  - Expected outcome: `agent_workflows/walktest_baseline.py` computes deterministic UTF-8 byte measurements, reproduces the 32,768-byte cutoff on both LF and CRLF inputs, and builds all four synthetic control repositories.
  - Execution state: pending

### Task group 2: Freeze the reproducible baseline control and report

- [ ] E-02 Generate and commit `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md`.
  1. Run `agent_workflows/walktest_baseline.py` against the current checkout before any pointer reduction to capture the frozen control snapshot into `tests/fixtures/instrdiscovery/baseline_control.json`, storing the exact baseline `aw:block` text (`aw` and `legacy` layouts), current `AGENTS.md` byte breakdown, synthetic VeraClavis-equivalent project parameters, and expected 32,768-byte cutoff markers.
  2. Write `tests/fixtures/instrdiscovery/baseline_report.md` per `.aw/system/workflows/technical-writing/technical-writing.md`, documenting: (a) the current commit, AW version, observed host versions, install options, and instruction paths; (b) the trace from `agent_workflows/engine.py::agents_pointer_prose` through `agents_managed_sections`, `agents_managed_block`, `merge_aw_block`, `update_agents_pointer`, `install_into_repo`, `tools/regen_agents_block.py::reconcile`, and `uninstall_repo`, separating AW-owned from user-owned bytes; (c) the complete inventory of direct sessions, native commands (`.opencode/commands/`, `.claude/commands/`, `.agents/skills/`), runner prompts (`agent_workflows/runner_shared.py`, `agent_workflows/runners/`), native host files (`CLAUDE.md`, `GEMINI.md`), fallback files, and configuration showing what loads automatically, what the agent must request, and what AW enforces in software; and (d) the reproduced 32,768-byte cutoff measurements (last visible instruction and first missed requirement) for LF and CRLF.
  3. Verify `aw sanitize --agent` reports zero local-path, username, or machine-identifier leaks in both new fixture files (replace any machine-local home path with `$HOME` or repo-relative notation).
  - Depends on: E-01
  - Expected outcome: `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md` exist, pass `aw sanitize --agent`, and allow all downstream children to compare against the pre-change baseline without reading an old Git revision.
  - Execution state: pending

### Task group 3: Add behavioral tests pinning the baseline and historical cutoff

- [ ] E-03 Add behavioral tests in `tests/test_instrdiscovery_baseline.py` verifying the baseline helper, the frozen control snapshot, and the four synthetic fixtures.
  1. Test `agent_workflows/walktest_baseline.py` directly on `tests/fixtures/instrdiscovery/baseline_control.json` and verify that the frozen baseline `aw:block` exceeds 32,768 UTF-8 bytes, that slicing the first 32,768 bytes truncates inside the managed block before `<!-- aw:reporting -->` and before project-specific rules placed after `aw:block`, and that CRLF line endings shift the cutoff earlier by the exact newline byte delta.
  2. Test all four synthetic repository fixtures (small repo, rules-after-block, rules-before-block, nested subproject) and verify that rules placed before the block survive the 32,768-byte prefix while rules placed after the frozen long block are omitted.
  3. Test that `capture_baseline_snapshot` does not modify any file in the inspected checkout, never reads outside the provided repo root, and works when optional host CLIs are absent from `PATH`. Mark tests `@pytest.mark.core` where runtime is under 1 second.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/test_instrdiscovery_baseline.py` passes, `python3 -m mypy agent_workflows` passes, bare `python3 -m pytest` passes, and `aw sanitize --agent` exits 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Use `-o addopts=""` only for narrowed single-file runs.
- Tests must assert on observable behavior, outputs, exit codes, and side effects; never inspect production source code with `ast`, `inspect`, regex, or line counts.
- Commit through `aw commit 80hup-nib34 -- <paths>`; never use raw `git commit` and never push.
- Runtime modules under `agent_workflows/` must use the Python standard library (Python 3.9+ compatible) and existing declared dependencies only (`pyproject.toml`, DECISIONS D138).
- Run `aw sanitize --agent` on any committed fixture or report to confirm no machine-local paths or usernames leak.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | The current `AGENTS.md` is 55,734 UTF-8 bytes, and its `<!-- aw:block -->` region is 36,843 UTF-8 bytes (`aw:pointer` 34,282 bytes, `aw:reporting` 2,482 bytes, markers 80 bytes). | `AGENTS.md`, `agent_workflows/engine.py::agents_managed_block` | The managed block alone exceeds the 32,768-byte default Codex allowance by 4,075 bytes before any project-specific heading begins. |
| F-02 | `AGENTS.md` contains literal `<!-- /aw:block -->` strings inside explanatory prose after the managed block. | `AGENTS.md`, `agent_workflows/engine.py::parse_aw_block` | Baseline slicing must locate the first closing marker matching the opening `<!-- aw:block -->` (using `engine.parse_aw_block` semantics) rather than searching from EOF. |
| F-03 | `agent_workflows/engine.py::agents_pointer_prose` is the single generator source for `aw:pointer`, and `agent_workflows/reporting_contract.py::contract_text` is the single source for `aw:reporting`. | `agent_workflows/engine.py::agents_managed_sections`, `agent_workflows/reporting_contract.py` | Freezing the exact rendered baseline output in `baseline_control.json` preserves a reproducible control independent of later generator edits or external repos. |

## Proposed changes (ordered, validatable)

1. Add `agent_workflows/walktest_baseline.py` implementing UTF-8 byte breakdown, LF/CRLF 32,768-byte cutoff reproduction, baseline snapshot capture, and the four synthetic R1 fixtures (E-01).
2. Capture and commit `tests/fixtures/instrdiscovery/baseline_control.json` and `tests/fixtures/instrdiscovery/baseline_report.md` with full generator trace and instruction-surface inventory (E-02).
3. Add `tests/test_instrdiscovery_baseline.py` validating cutoff reproduction, synthetic fixtures, and read-only snapshot capture (E-03).

## Deferred / out of scope (with reason)

- Mapping each individual obligation to its relocation destination and budget is owned by Set `instrdiscovery` Order 02 (`57wej-riz80`).
  - Carrier: 57wej-riz80
- Implementing the W1-W10 walk-test fixtures and offline scorer is owned by Set `instrdiscovery` Order 03 (`86qob-rep95`).
  - Carrier: 86qob-rep95
- Running live fresh-agent control trials against the frozen baseline snapshot is owned by Set `instrdiscovery` Order 04 (`99qoz-soc17`).
  - Carrier: 99qoz-soc17
- Editing `agent_workflows/engine.py::agents_pointer_prose` or `AGENTS.md` is owned by Orders 07 through 10 (`28nah-roh83`, `86jey-zop17`, `11juh-hev88`, `44zaw-pav94`).
  - Carrier: 28nah-roh83

## Scope check

- Over-scope: none. This plan creates only the baseline helper module, the frozen baseline control artifacts, and their unit tests; it does not edit `engine.py`, `AGENTS.md`, or `doctor.py`.
- Under-scope: none for R1 baseline capture and synthetic cutoff reproduction.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py -v`
- Leak check: `aw sanitize --agent`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: this plan records the pre-change baseline and synthetic control fixtures; operator documentation is updated in Order 14 (`98zin-fuy39`) after all features ship.

## Open questions

None open. All baseline measurement rules, synthetic fixture shapes, and marker-counting boundaries are specified in backlog `40web-nos22` R1.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/walktest_baseline.py` output (exit 0) and a Python one-liner invoking `agent_workflows.walktest_baseline.capture_baseline_snapshot` showing exact UTF-8 byte counts for `AGENTS.md`, `aw:block`, `aw:pointer`, `aw:reporting`, and the 32,768-byte cutoff lines for LF and CRLF.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste key summary fields from `tests/fixtures/instrdiscovery/baseline_control.json`, the heading outline of `tests/fixtures/instrdiscovery/baseline_report.md` confirming all R1 trace and inventory items are present, and `aw sanitize --agent` output confirming exit 0 with zero leaks.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_instrdiscovery_baseline.py -v`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest` summary line, and `aw check` exit code 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and approved before execution. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 80hup-nib34 -- <paths>` and finalize via `aw ipd finalize 80hup-nib34`.
