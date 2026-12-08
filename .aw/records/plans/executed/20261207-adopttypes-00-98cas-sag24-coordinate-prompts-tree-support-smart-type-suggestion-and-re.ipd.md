---
id: 98cas-sag24
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98cas-sag24.jsonl; use `aw show 98cas-sag24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate prompts tree support, smart type suggestion, and retype recovery for aw adopt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate graduated backlog item `56set-xes12` (`.aw/records/backlog/graduated/20261106-adopttypes-01-56set-xes12-adopt-supports-prompts-not-just-research.backlog.md`: `aw adopt supports only the research tree: add prompts (and stop defaulting every inbox drop to research)`) across three sequential child Implementation Plan Documents (IPDs) in Set `adopttypes`.

1. Child `98xuv-how20` extracts the pure `agent_workflows/prompts.py::plan_new` planner, routes `agent_workflows/prompts.py::run_new` through it, and adds the opt-in `verbatim` write seam in `agent_workflows/artifact_core.py::atomic_write`, `agent_workflows/artifact_meta.py::create`, and `agent_workflows/artifact_meta.py::repair`.
2. Child `49hog-res12` adds `prompts` tree adoption, non-blind type suggestion with explicit ambiguity disclosure, metadata-log provenance preserving prompt purity under metadata-v2, and Command-Line Interface (CLI) and command-surface wiring to `aw adopt`.
3. Child `40zeq-sah82` adds `aw adopt --retype` wrong-type recovery, synchronizes `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md`, and executes whole-Set validation.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set adopttypes children

- [ ] E-01 CONFIRM 98xuv-how20 REACHED executed
  - Depends on: none
  - Expected outcome: Child `98xuv-how20` extracts `agent_workflows/prompts.py::plan_new`, routes `agent_workflows/prompts.py::run_new` through it, adds the opt-in `verbatim: bool = False` seam to `agent_workflows/artifact_core.py::atomic_write` and `agent_workflows/artifact_meta.py::create` with crash-recovery replay in `agent_workflows/artifact_meta.py::repair`, adds behavioral tests in `tests/test_prompts_new.py`, and passes targeted and bare core pytest checks.
  - Execution state: pending

- [ ] E-02 CONFIRM 49hog-res12 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `49hog-res12` expands `agent_workflows/artifact_adopt.py::SUPPORTED_TYPES` to `("research", "prompts")`, adds smart type suggestion with explicit ambiguity reporting, delegates prompt adoption to `agent_workflows/prompts.py::plan_new` with pure `<!-- aw-managed-prompt: ... -->` line 1, verbatim body bytes, and metadata-log provenance/leak-override recording in `.aw/records/meta/<id6>.jsonl`, wires CLI flags in `agent_workflows/cli.py` and declarations in `agent_workflows/command_surface.py`, and passes targeted and bare core pytest checks.
  - Execution state: pending

- [ ] E-03 CONFIRM 40zeq-sah82 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `40zeq-sah82` adds `aw adopt --retype` wrong-type recovery between `research` and `prompts` (with citation-safety refusal, verbatim body recovery, destructive-step-last cleanup of old file and old metadata log, and rollback), updates `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md`, and passes whole-Set pytest, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent`, with `aw check all --agent` reporting zero errors and zero findings for Set `adopttypes` files.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `98xuv-how20` | `20261207-adopttypes-01-98xuv-how20-extract-prompts-plan-new-planner-and-verbatim-write-seam-for.ipd.md` | Extracts pure `agent_workflows/prompts.py::plan_new`, routes `agent_workflows/prompts.py::run_new` through it, and adds the opt-in `verbatim` write seam in `agent_workflows/artifact_core.py::atomic_write`, `agent_workflows/artifact_meta.py::create`, and `agent_workflows/artifact_meta.py::repair`. | none |
| 02 | `49hog-res12` | `20261207-adopttypes-02-49hog-res12-add-prompts-tree-adoption-smart-type-suggestion-and-metadata.ipd.md` | Adds `prompts` destination, smart type suggestion with ambiguity disclosure, metadata-log provenance preserving prompt purity, CLI options (`agent_workflows/cli.py`), and `agent_workflows/command_surface.py` declarations to `aw adopt`. | 01 |
| 03 | `40zeq-sah82` | `20261207-adopttypes-03-40zeq-sah82-add-aw-adopt-retype-wrong-type-recovery-and-sync-inbox-readm.ipd.md` | Adds `aw adopt --retype` wrong-type recovery, syncs `.aw/inbox/README.md`, `.aw/system/workflows/templates/aw-inbox-README.md`, and `CHANGELOG.md`, and runs whole-Set validation. | 02 |

The flowchart below shows the execution order across Set `adopttypes`. The table above is normative.

```mermaid
flowchart LR
    B["Backlog 56set-xes12"] --> C1["01 98xuv-how20 (prompts.plan_new & verbatim write seam)"]
    C1 --> C2["02 49hog-res12 (prompts adoption, smart suggestion, meta provenance)"]
    C2 --> C3["03 40zeq-sah82 (--retype recovery, inbox README sync, whole-Set validation)"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/prompts.py::plan_new` is the single prompt name-deriving and metadata-field planner shared by `agent_workflows/prompts.py::run_new` and `agent_workflows/artifact_adopt.py`, and `agent_workflows/artifact_core.py::atomic_write`, `agent_workflows/artifact_meta.py::create`, and `agent_workflows/artifact_meta.py::repair` support opt-in `verbatim=True` byte-exact writes and journal replay without changing `.pre-commit-config.yaml` parity. Owner: `98xuv-how20`.
- `aw adopt` supports both `research` and `prompts`, suggests `prompts` for `.prompt.md`, `*prompt*`, and AI-addressed bodies, explicitly flags ambiguous drops with their alternatives, delegates `prompts` planning to `agent_workflows/prompts.py::plan_new`, writes pure `<!-- aw-managed-prompt: ... -->` prompts with verbatim body bytes and metadata-log provenance/leak-override records in `.aw/records/meta/<id6>.jsonl`, keeps `--type research` unchanged, and refuses unsupported types cleanly. Owner: `49hog-res12`.
- `aw adopt --retype` cleanly re-files a mis-filed record between `research` and `prompts` (with verbatim body recovery, fresh `new_id6`, citation-safety refusal, destructive-step-last removal of old file and old metadata log, and rollback), `.aw/inbox/README.md` and `.aw/system/workflows/templates/aw-inbox-README.md` are byte-identical and updated alongside `CHANGELOG.md`, and whole-Set validation (`pytest`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, and `aw sanitize --agent`) passes cleanly with `aw check all --agent` reporting zero errors and zero findings for Set `adopttypes` files. Owner: `40zeq-sah82`.

## Cross-IPD validation

- Child `98xuv-how20` establishes and tests `agent_workflows/prompts.py::plan_new` and the `verbatim=True` write seam (`tests/test_prompts_new.py`, `tests/test_precommit_verbatim_exclusions.py`, `tests/test_artifact_meta_write.py`, bare `python3 -m pytest`) before child `49hog-res12` consumes them. Owner: `98xuv-how20`.
- Child `49hog-res12` runs after `98xuv-how20`, validates end-to-end `aw adopt` prompts adoption, prompt purity (`aw check prompts`), metadata-log provenance, smart type suggestion, and `research` regression (`tests/test_artifact_adopt.py`, `tests/test_cutover_log_readiness_status_refs_adopt.py`, `tests/test_command_surface_declarations.py`, `tests/test_model_vocab.py`, `tests/test_writers_create_summary.py`, `tests/test_home_isolation.py`, bare `python3 -m pytest`) before child `40zeq-sah82` builds `--retype` on top of it. Owner: `49hog-res12`.
- Child `40zeq-sah82` runs after `49hog-res12`, validates bidirectional `--retype` recovery and installed `.aw/inbox/README.md` byte parity (`tests/test_install_inbox_lane.py`), and executes whole-Set verification across all affected suites plus bare `python3 -m pytest`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, `aw sanitize --agent`, and `aw check all --agent` (`findings_by_severity.error == 0` and zero findings for Set `adopttypes` files). Owner: `40zeq-sah82`.

## Deferred / out of scope (with reason)

- Adding `plans`, `specs`, and `backlog` destinations to `aw adopt`: explicitly listed as optional follow-ups in backlog item `56set-xes12`.
  - Carrier-Declined: explicitly listed as optional follow-ups in backlog item 56set-xes12; bullet-dialect planners are outside the required prompts-tree scope.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, templates, documentation, or tests.
- Under-scope: none. Every required outcome and acceptance criterion of backlog item `56set-xes12` (under active metadata-v2) is assigned to a child plan in `## Child IPDs, sequence, and dependencies` (`98xuv-how20`, `49hog-res12`, or `40zeq-sah82`).

## Required tests / validation

This orchestrator runs no tests directly. Child `98xuv-how20` validates `agent_workflows/prompts.py::plan_new`, `agent_workflows/prompts.py::run_new`, and the `verbatim=True` write and journal-replay seam (`tests/test_prompts_new.py`, `tests/test_precommit_verbatim_exclusions.py`, `tests/test_artifact_meta_write.py`, bare `python3 -m pytest`); child `49hog-res12` validates `prompts` adoption, prompt purity, metadata-log provenance, smart type suggestion, and `research` regression (`tests/test_artifact_adopt.py`, `tests/test_cutover_log_readiness_status_refs_adopt.py`, `tests/test_command_surface_declarations.py`, `tests/test_model_vocab.py`, `tests/test_writers_create_summary.py`, `tests/test_home_isolation.py`, bare `python3 -m pytest`); and child `40zeq-sah82` performs whole-Set validation covering `--retype`, installed inbox README parity (`tests/test_install_inbox_lane.py`), all targeted suites from Orders 01-03, bare `python3 -m pytest`, `aw check prompts --agent`, `aw check research --agent`, `aw check meta --agent`, `aw sanitize --agent`, and `aw check all --agent` (`findings_by_severity.error == 0` and zero findings for Set `adopttypes` files).

## Open questions

None. All three child scopes, sequential dependency edges, metadata-v2 prompt contracts, and validation criteria are established by backlog item `56set-xes12`, operator instructions, and repository evidence.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: pasted `aw show 98xuv-how20` output confirming child `98xuv-how20` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: pasted `aw show 49hog-res12` output confirming child `49hog-res12` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: pasted `aw show 40zeq-sah82` output confirming child `40zeq-sah82` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/98cas-sag24.jsonl`) and after `aw ipd coverage 98cas-sag24` records that every parent obligation is child-covered. Open questions: none.

Scope fence (declared in `.aw/records/meta/98cas-sag24.jsonl`): `.aw/records/plans/pending/20261207-adopttypes-00-98cas-sag24-coordinate-prompts-tree-support-smart-type-suggestion-and-re.ipd.md`. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command output verifying child statuses into `V-01`..`V-03`; never claim child execution without verifying it on disk.

Commits: commit only scoped changes through `aw commit 98cas-sag24 -- <paths>`; never push, never tag.

Lifecycle: under a managed runner, the runner retires this orchestrator automatically once all three children (`98xuv-how20`, `49hog-res12`, `40zeq-sah82`) reach a terminal status (`executed`, `superseded`, or `not-executed`) on disk; outside a managed runner, finalize only through `aw ipd finalize 98cas-sag24 --actor <agent/model> --message <summary> --apply` after all three children are `executed` and every validation item passes (never use raw `git mv` to `executed/`).
