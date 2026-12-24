---
id: 20qaj-qit32
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/20qaj-qit32.jsonl; use `aw show 20qaj-qit32`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set doccleanup for agent-driven existing-repo doc cleanup

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate two child Implementation Plan Documents (IPDs) in Set `doccleanup` to deliver backlog item `39voj-gaj99` ("Add agent-driven cleanup workflow for customized or legacy docs in existing `aw` repositories"). Together, the two child plans enable existing `aw` repositories to detect and clean up parity drift in customized or legacy-diverged installed documentation while keeping `aw install` strictly non-destructive on user-owned files.

Child `95yaz-jec51` (Order 01) extracts a single-source scaffold README specification helper in `agent_workflows/engine.py` and registers advisory parity rules in `agent_workflows/check_engine.py`. It extends `agent_workflows/doctor.py` to distinguish unmodified retired stock READMEs (upgradable via `aw install`) from customized or legacy-diverged READMEs containing stale links, legacy `.agents/` references, or active outdated stock boilerplate, and adds core-tier behavioral tests in `tests/test_doctor_doc_parity.py`.

Child `83pem-tug85` (Order 02, depending on `executed:95yaz-jec51`) implements a deterministic, idempotent cleanup engine in `agent_workflows/doc_cleanup.py` and exposes it through the `aw docs cleanup` command-line interface (CLI) in `agent_workflows/cli.py` and `agent_workflows/command_surface.py`. It extends `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` with conformance checks and the guided `/aw-setup-repo docs` cleanup workflow (preserving `.aw/setup-repo-needed.md`, asking the maintainer via `/aw-askme` on ambiguous sections, and running inside git-tracked diff review) and verifies all acceptance criteria on combined HEAD.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set doccleanup children

- [ ] E-01 CONFIRM 95yaz-jec51 REACHED executed
  - Depends on: none
  - Expected outcome: Child `95yaz-jec51` extracts `ScaffoldReadmeSpec` (with `expected_bytes` and `template_name=""` for inline-generated `comms/README.md`) and the shared retired-hash helpers in `agent_workflows/engine.py` (reused by `ensure_plans_readmes`, `ensure_docs_readmes`, `ensure_prompts_readmes`, `create_setup_artifacts`, and `agent_workflows/doctor.py`, keeping `aw install` strictly non-destructive on `user-owned` files). It registers `doctor.doc-stock-outdated` and `doctor.doc-customized-drift` (`info` severity, verified with the contrastive `artifact_core.drift_exit_code` pair) in `agent_workflows/check_engine.py`, adds installed documentation parity classification and tailored remediation to `agent_workflows/doctor.py` (preserving `agent_workflows/doctor.py::probe_installed_doc_references` and avoiding false positives on healthy customized copies of current templates), passes `tests/test_doctor_doc_parity.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 83pem-tug85 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `83pem-tug85` implements the deterministic, idempotent cleanup engine in `agent_workflows/doc_cleanup.py` (consuming `spec.expected_bytes` and `probe_installed_doc_parity`, with fail-closed owning-git-root cleanliness guards for untracked, dirty, and non-git targets). It routes bare `aw docs` through `agent_workflows/cli.py::_show_family_help`, declares leaf `docs cleanup` in `agent_workflows/command_surface.py` and `tests/conformance_matrix.py`, adds conformance classification and the guided `/aw-setup-repo docs` cleanup procedure (preserving `.aw/setup-repo-needed.md`, prompting via `/aw-askme` on ambiguous sections, and verifying via `aw doctor --json`) to `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md`, adds end-to-end tests in `tests/test_doc_cleanup.py`, passes combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `95yaz-jec51` | `20261224-doccleanup-01-95yaz-jec51-classify-installed-doc-parity-drift-in-engine-and-aw-doctor.ipd.md` | Extract shared scaffold README retired-hash specs in `agent_workflows/engine.py`, register `doctor.doc-stock-outdated` and `doctor.doc-customized-drift` in `agent_workflows/check_engine.py`, extend `agent_workflows/doctor.py` to classify stock-outdated versus customized drifted READMEs and point to remediation, and add core-tier tests in `tests/test_doctor_doc_parity.py`. | none |
| 02 | `83pem-tug85` | `20261224-doccleanup-02-83pem-tug85-add-aw-docs-cleanup-engine-and-guided-setup-repo-docs-workfl.ipd.md` | Implement deterministic idempotent cleanup engine (`agent_workflows/doc_cleanup.py`), wire `aw docs` and `aw docs cleanup` CLI surface, extend `.aw/system/workflows/setup-repo/setup-repo.md` and `.aw/system/workflows/setup-repo/README.md` with conformance checks and `/aw-setup-repo docs`, add tests in `tests/test_doc_cleanup.py`, and verify combined HEAD. | `executed:95yaz-jec51` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 95yaz-jec51 (Engine single-source specs and aw doctor parity drift classification)"] --> O2["Order 02: 83pem-tug85 (aw docs cleanup engine, CLI surface, /aw-setup-repo docs workflow, combined-HEAD gates)"]
    O2 --> Done{"Both children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 20qaj-qit32 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/engine.py` exposes one shared scaffold README specification (`ScaffoldReadmeSpec` with `expected_bytes` and `template_name=""` for inline `comms/README.md`) and retired-hash mapping consumed by both the installer and `agent_workflows/doctor.py`, keeping `aw install` strictly non-destructive on customized `user-owned` files. `agent_workflows/doctor.py` and `agent_workflows/check_engine.py` classify unmodified retired stock READMEs (`doctor.doc-stock-outdated`, pointing to `aw install`) distinctly from customized or legacy-diverged READMEs containing stale links, legacy `.agents/` references, or active outdated stock boilerplate (`doctor.doc-customized-drift` alongside `doctor.dangling-doc-reference`, pointing to `/aw-setup-repo docs` and `aw docs cleanup`), while leaving fresh installs and healthy customized copies of current templates free of parity drift. Owner: `95yaz-jec51`.
- `agent_workflows/doc_cleanup.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `.aw/system/workflows/setup-repo/setup-repo.md`, and `.aw/system/workflows/setup-repo/README.md` provide a guided, idempotent cleanup workflow (`/aw-setup-repo docs` preserving `.aw/setup-repo-needed.md`, plus Step 1c of `/aw-setup-repo`, backed by `aw docs cleanup` with leaf-only `COMMAND_INVENTORY` registration and `_show_family_help` for `aw docs`) that runs inside owning-repo git-tracked diff review (failing closed on untracked, dirty, or non-git targets), updates unambiguous stale links and retired stock boilerplate while preserving repository-specific project notes verbatim, flags ambiguous links or custom-mixed sections for maintainer confirmation via `/aw-askme`, leaves `aw doctor --json` with zero `doctor.dangling-doc-reference` findings after cleanup, produces zero file changes on a second run, and passes bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations` on combined HEAD. Owner: `83pem-tug85`.

## Cross-IPD validation

- Child `95yaz-jec51` establishes the shared `ScaffoldReadmeSpec` / `iter_scaffold_readme_specs` API in `agent_workflows/engine.py` (including `expected_bytes` and `template_name=""` for inline-generated `comms/README.md`) and the parity probe data contract (`doc_parity`, `doctor.doc-stock-outdated`, and `doctor.doc-customized-drift`) in `agent_workflows/doctor.py` before `83pem-tug85` runs, ensuring `83pem-tug85` consumes the exact implemented signatures without merge conflict (`Item-Dependencies: executed:95yaz-jec51`). Owner: `95yaz-jec51`.
- After `95yaz-jec51` merges, child `83pem-tug85` validates end-to-end integration from `aw doctor --json` drift classification through `aw docs cleanup --apply --yes` and idempotent re-run back to zero `doctor.dangling-doc-reference` findings, verifies CLI conformance gates (`tests/test_command_surface_declarations.py`, `tests/test_conformance_matrix_structure.py`, `tests/test_family_root_agent_conformance.py`, `tests/test_agent_surface_conformance.py`), discharges `- Carrier: 95yaz-jec51` to `- Carrier-Evidence:`, and runs combined-HEAD `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`. Owner: `83pem-tug85`.

## Deferred / out of scope (with reason)

- Adding a separate standalone `/aw-cleanup-docs` slash command in `.aw/system/workflows/index.md` and host shim/skill trees: backlog item `39voj-gaj99` Requirement 2 explicitly allows either a dedicated workflow or an opt-in mode of `/aw-setup-repo` / `aw doctor`. Integrating cleanup as `/aw-setup-repo docs` (and Step 1c of `/aw-setup-repo`) backed by `aw docs cleanup` satisfies Requirement 1 and Requirement 2 without expanding the host slash-command and skill surface across every installed target repository.
  - Carrier-Declined: backlog 39voj-gaj99 Requirement 2 delegates the surface choice and authorizes an opt-in mode of /aw-setup-repo.
- Mutating repository files from `aw doctor`: `agent_workflows/doctor.py` enforces a read-only inspection invariant ("writes nothing"); mutation belongs exclusively to `aw docs cleanup` and the guided `/aw-setup-repo` workflow.
  - Carrier-Declined: aw doctor is strictly read-only by architecture; aw docs cleanup owns mechanical edits under git-tracked diff review.

## Scope check

- Over-scope: none. This orchestrator owns no source, workflow, or test edits; its sole declared path is its own plan file, and all implementation and validation work is performed by children `95yaz-jec51` and `83pem-tug85`.
- Under-scope: none. Every requirement (1 through 3) and every acceptance criterion (1 through 4) of backlog item `39voj-gaj99` is owned by a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `95yaz-jec51`: `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doctor.py tests/test_doctor_diagnostic_severity.py tests/test_retired_scaffold_readme_hashes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
- Child `83pem-tug85`: `python3 -m pytest -o addopts="" tests/test_doctor_doc_parity.py tests/test_doc_cleanup.py tests/test_command_surface_declarations.py tests/test_conformance_matrix_structure.py tests/test_family_root_agent_conformance.py tests/test_agent_surface_conformance.py`, plus combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`.

## Open questions

No open questions. Backlog item `39voj-gaj99` defines all detection, cleanup, safety, idempotency, and verification requirements, and explicitly delegates the workflow surface choice; this Set selects `/aw-setup-repo docs` (plus Step 1c of `/aw-setup-repo`) backed by `aw docs cleanup` while keeping `aw doctor` read-only and `aw install` non-destructive.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 95yaz-jec51 --history` output confirming `95yaz-jec51` transitioned to `executed`, plus confirmation from `aw show 95yaz-jec51` (or the runner's automated retirement check) that all four validation items of `95yaz-jec51` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 83pem-tug85 --history` output confirming `83pem-tug85` transitioned to `executed`, plus confirmation from `aw show 83pem-tug85` (or the runner's automated retirement check) that all five validation items of `83pem-tug85` recorded `Result: pass`, including combined-HEAD bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, and `aw check citations`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 20qaj-qit32 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: this orchestrator owns no source, workflow, or test files; its sole declared path is `.aw/records/plans/pending/20261224-doccleanup-00-20qaj-qit32-coordinate-set-doccleanup-for-agent-driven-existing-repo-doc.ipd.md`, and all implementation work is performed by children `95yaz-jec51` and `83pem-tug85`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 20qaj-qit32 -- <paths>`; never run `git add -A`, bare `git add`, or `git commit -a`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once both children (`95yaz-jec51` and `83pem-tug85`) reach a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `20qaj-qit32` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 20qaj-qit32 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
