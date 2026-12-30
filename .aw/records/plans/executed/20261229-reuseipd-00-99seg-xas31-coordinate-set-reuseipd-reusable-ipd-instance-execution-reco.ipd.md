---
id: 99seg-xas31
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/99seg-xas31.jsonl; use `aw show 99seg-xas31`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set reuseipd: reusable IPD instance execution record and source-stability verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate three child Implementation Plan Documents (IPDs) in plan Set `reuseipd` to deliver graduated backlog item `75kef-gas64` (a post-2.0.0 feature item with no release gate). The Set builds the reusable IPD instance execution record, source-stability verification, and non-terminalization guard required by specification `76hik-sih74` Section 4.7, wires them into the shared runner execution loop and run inspection views, and binds all three finding codes in `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES`:

- Child `62yub-xeq40` (Order 01) builds the reusable IPD core module (`agent_workflows/reusable_ipd.py`, proposed) defining the frozen instance execution record and the three deterministic Section 4.7 verification predicates (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE`). It admits `reusable` status at the `pre-execution` checkpoint in `agent_workflows/ipd_schema.py::checkpoint_allows_status`, freezes raw source-file bytes and pre-instance dependency state in `agent_workflows/ipd_lifecycle.py::begin`, enforces the non-terminalization guard across `agent_workflows/ipd_lifecycle.py::finalize`, `agent_workflows/artifact_meta.py::validate_transition_edge`, and `agent_workflows/hooks/executed_transition_gate.py`, and adds unit and integration tests.
- Child `43kim-mis86` (Order 02) runs after `62yub-xeq40` reaches `executed`. It updates `agent_workflows/runner_shared.py::build_prompt` and `agent_workflows/runner_shared.py::build_verifier_prompt` for standing reusable plans, and wires immediate containment for `IPD-REUSE-SOURCE-STABLE` / `IPD-REUSE-NO-TERMINAL-MOVE` plus non-finalizing reusable instance completion (`complete_reusable_ipd_instance`, proposed) with bounded retries for `IPD-REUSE-INSTANCE` into `agent_workflows/runner_shared.py::execute_item_core`. It exposes recorded instances in `agent_workflows/run_viewer.py` (`aw runs <target>`) and `agent_workflows/run_cli.py` (`aw runs show <target>`) and adds end-to-end runner integration tests.
- Child `92pig-ser24` (Order 03) runs after both `62yub-xeq40` and `43kim-mis86` reach `executed`. It promotes all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` from `UNBOUND_BY_DEPENDENCY` to `BOUND` with verified resolving, reachable predicates, and amends specification `76hik-sih74`'s document preamble and Section 4.7. It updates `.aw/system/workflows/templates/plans-reusable-README.md`, mirrors it to `.aw/records/plans/reusable/README.md`, retires the prior template hash in `agent_workflows/engine.py`, updates `docs/artifact-lifecycles.md` and `tests/test_all_finding_codes_registry.py`, and runs whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set reuseipd children

- [ ] E-01 CONFIRM 62yub-xeq40 REACHED executed
  - Depends on: none
  - Expected outcome: Child `62yub-xeq40` ships `agent_workflows/reusable_ipd.py` (proposed), updates `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/artifact_meta.py`, and `agent_workflows/hooks/executed_transition_gate.py`, updates `tests/test_ipd_schema.py`, adds `tests/test_reusable_ipd_records.py` (proposed), passes validation without regressing `tests/test_finidem_reusable_not_finalized.py`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 43kim-mis86 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `43kim-mis86` wires reusable IPD prompt instructions, verifier prompts, non-finalizing instance completion, containment and retry actions, and dependency-edge guards in `agent_workflows/runner_shared.py`, surfaces reusable instance records in `agent_workflows/run_cli.py` and `agent_workflows/run_viewer.py`, adds `tests/test_reusable_ipd_runner.py` (proposed), proves static reachability of all three reusable verification predicates from runner entrypoints, passes validation, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 92pig-ser24 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child `92pig-ser24` binds all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` to verified resolving, reachable shipped predicates, amends specification `76hik-sih74`'s document preamble and Section 4.7, updates `.aw/system/workflows/templates/plans-reusable-README.md`, `.aw/records/plans/reusable/README.md`, `agent_workflows/engine.py` (`RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]`), `docs/artifact-lifecycles.md`, and `tests/test_all_finding_codes_registry.py`, passes whole-Set verification on combined `HEAD`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `62yub-xeq40` | `20261229-reuseipd-01-62yub-xeq40-build-reusable-ipd-instance-record-pre-execution-schema-supp.ipd.md` | Build `reusable_ipd.py` frozen instance record and Section 4.7 predicates, admit `reusable` at `pre-execution`, freeze source digest in `begin`, and enforce `IPD-REUSE-NO-TERMINAL-MOVE` guards. | none |
| 02 | `43kim-mis86` | `20261229-reuseipd-02-43kim-mis86-wire-reusable-ipd-instance-execution-containment-and-run-ins.ipd.md` | Wire reusable IPD prompts, non-finalizing instance completion with immediate containment and bounded retries into `runner_shared.py`, expose instances in `run_viewer.py` (`aw runs`) and `run_cli.py` (`aw runs show`), and add runner tests. | `executed:62yub-xeq40` |
| 03 | `92pig-ser24` | `20261229-reuseipd-03-92pig-ser24-bind-ipd-reuse-finding-codes-amend-spec-76hik-sih74-section.ipd.md` | Promote all 3 `IPD_REUSE_FINDING_CODES` rows to `BOUND`, amend spec `76hik-sih74` document preamble and Section 4.7, update reusable plan template/README, retired hash, lifecycle docs, and registry tests, and run whole-Set verification. | `executed:62yub-xeq40, executed:43kim-mis86` |

### Set sequence and dependency flow

```mermaid
flowchart TD
    O1["Order 01: 62yub-xeq40 (Core reusable_ipd module, pre-execution schema, begin freeze, terminal-move guards)"] --> O2["Order 02: 43kim-mis86 (Runner execution wiring, prompts, containment/retry, run_cli/run_viewer inspection)"]
    O1 --> O3["Order 03: 92pig-ser24 (Bind IPD_REUSE_FINDING_CODES, amend spec 76hik-sih74 4.7 & docs, whole-Set verify)"]
    O2 --> O3
    O3 --> Done{"All 3 children executed on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 99seg-xas31 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- Standing plans under `.aw/records/plans/reusable/` pass `pre-execution` lint and `aw ipd begin` with frozen raw-byte digest and pre-instance dependency records. They cannot be finalized or transitioned to `executed/` across `ipd_lifecycle.finalize`, `artifact_meta.validate_transition_edge`, and `hooks/executed_transition_gate.py`, and deterministic verification predicates for `IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE` are verified by unit and integration tests. Owner: `62yub-xeq40`.
- Runner execution in `agent_workflows/runner_shared.py::execute_item_core` executes standing reusable IPDs without editing or terminalizing the source file, writes a separate frozen instance execution record keyed by `run_id` under `<runs root>/<run-id>/instances/<id6>.json`, enforces immediate containment on `IPD-REUSE-SOURCE-STABLE` and `IPD-REUSE-NO-TERMINAL-MOVE` failures, and retries then fails on incomplete `IPD-REUSE-INSTANCE` records. Recorded instance records surface in `aw runs <run-id>` (`agent_workflows/run_viewer.py` for driver runs) and `aw runs show <run-id>` (`agent_workflows/run_cli.py` for ledger runs), and all three verification predicates are statically reachable from runner entrypoints. Owner: `43kim-mis86`.
- All three rows in `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` are `BOUND` to verified resolving, reachable shipped predicates (raising `SPEC_76HIK_FINDING_CODES` to 61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, and 0 `UNBOUND-UNBUILT`), and specification `76hik-sih74`'s document preamble and Section 4.7 accurately cite the shipped enforcers. `.aw/system/workflows/templates/plans-reusable-README.md`, `.aw/records/plans/reusable/README.md`, `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]`, and `docs/artifact-lifecycles.md` document the reusable instance contract consistently, and whole-Set verification passes on combined `HEAD`. Owner: `92pig-ser24`.

## Cross-IPD validation

- Order 02 (`43kim-mis86`) depends on `executed:62yub-xeq40` and integrates the core predicates and non-terminalization guards from `62yub-xeq40` into `runner_shared.py`, `run_cli.py`, and `run_viewer.py`, verifying end-to-end multi-run execution and static reachability under `agent_workflows/run_evidence.py::prove_predicate_reachability`. Owner: `43kim-mis86`.
- Order 03 (`92pig-ser24`) depends on both `executed:62yub-xeq40` and `executed:43kim-mis86` and validates the combined Set on merged `HEAD`: binding `IPD_REUSE_FINDING_CODES`, checking byte-for-byte specification `76hik-sih74` Section 4.2-4.11 table transcription via `tests/test_all_finding_codes_registry.py`, verifying `run_evidence.validate_all_finding_tables().ok` is `True`, verifying scaffold README hash parity via `tests/test_retired_scaffold_readme_hashes.py`, and running full suite, type-check, repository check, citation check, attention check, and leak-sanitizer verification. Owner: `92pig-ser24`.

## Deferred / out of scope (with reason)

- Authoring standing operational runbooks inside `.aw/records/plans/reusable/` for this repository itself: backlog item `75kef-gas64` owns building the reusable IPD instance machinery, verification guards, and finding-code bindings; concrete repo runbooks are created on demand when recurring operational procedures are authored.
  - Carrier-Declined: out of scope for backlog 75kef-gas64, which owns the reusable IPD execution machinery and IPD-REUSE-* bindings rather than repository-specific operational runbooks.
- Git-tracked mirroring of reusable instance records into `.aw/records/meta/<id6>.jsonl` (or a new tracked `op` in `artifact_meta.py`) or SQLite indexing of reusable instances in `run_index.py`: per specification `76hik-sih74` Section 6.2 bullet 1 and Decision D92, run-ID-keyed execution ledgers and evidence records live in the gitignored `<runs root>/<run-id>/` directory so recurring runs do not pollute git history or leak box-local provenance.
  - Carrier-Declined: decided against per spec 76hik-sih74 Section 6.2 bullet 1 and DECISIONS.md D92; run-ID-keyed instance records stay gitignored under `<runs root>/<run-id>/instances/<id6>.json`.
- Remaining 2 `IPD-EXEC-*` `UNBOUND-BY-DEPENDENCY` finding codes (`IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`) in `SPEC_76HIK_FINDING_CODES`: owned by graduated backlog `20pic-dex34` (Set `execrecord`, specification `34yef-mak44`).
  - Carrier: 20pic-dex34
- Tracked `.prompt.md` dispatch and the remaining 6 Run-contract `PROMPT-*` `UNBOUND-BY-DEPENDENCY` finding codes in specification `76hik-sih74` Section 4.10: owned by blocked sibling backlog `24qim-bev60`.
  - Carrier: 24qim-bev60

## Scope check

- Over-scope: none. This orchestrator coordinates only Set `reuseipd` children `62yub-xeq40`, `43kim-mis86`, and `92pig-ser24` and performs no direct code or specification edits.
- Under-scope: none. Every requirement in backlog item `75kef-gas64` and specification `76hik-sih74` Section 4.7 (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, `IPD-REUSE-NO-TERMINAL-MOVE`) is assigned to a concrete child plan (18 strictly disjoint `scope_paths` across the three children: 7 in `62yub-xeq40`, 4 in `43kim-mis86`, and 7 in `92pig-ser24`).

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `62yub-xeq40`: `tests/test_reusable_ipd_records.py` (proposed), `tests/test_ipd_schema.py`, `tests/test_finidem_reusable_not_finalized.py`, `tests/test_ipd_lifecycle_cli.py`, `tests/test_executed_transition_gate.py`, `tests/test_artifact_meta_replay.py`, `tests/test_transition_authority_extension.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
- Child `43kim-mis86`: `tests/test_reusable_ipd_runner.py` (proposed), `tests/test_reusable_ipd_records.py` (from `62yub-xeq40`), `tests/test_finidem_reusable_not_finalized.py`, `tests/test_already_landed_dispatch.py`, `tests/test_action_table_runner_parity.py`, `tests/test_artifact_audit.py`, `tests/test_driver_prompt_ascii.py`, `tests/test_run_viewer.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent`.
- Child `92pig-ser24`: `tests/test_all_finding_codes_registry.py`, `tests/test_reusable_ipd_records.py` (from `62yub-xeq40`), `tests/test_reusable_ipd_runner.py` (from `43kim-mis86`), `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_reachability.py`, `tests/test_retired_scaffold_readme_hashes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

No open questions. Storage placement (`<runs root>/<run-id>/instances/<id6>.json`) follows specification `76hik-sih74` Section 6.2 bullet 1 and `DECISIONS.md` D92; runner queue-item status alignment follows `agent_workflows/artifact_audit.py` (which already accepts on-disk `("reusable", "reusable")` for a completed `execute` run item); and standing-plan non-discharge of backlog or spec gates follows `DECISIONS.md` D165 and D171 and `agent_workflows/check_engine.py`.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 62yub-xeq40 --history` output confirming `62yub-xeq40` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 43kim-mis86 --history` output confirming `43kim-mis86` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 92pig-ser24 --history` output confirming `92pig-ser24` transitioned to `executed`, plus confirmation from the executed plan file that all `V-*` items recorded `Result: pass`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 99seg-xas31 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: This orchestrator modifies no product files; its declared `scope_paths` covers only its own plan record. Do not expand scope casually; if coordination genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only the plan's own changed files via `aw commit 99seg-xas31 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Once all three child plans (`62yub-xeq40`, `43kim-mis86`, `92pig-ser24`) reach `executed` on disk, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns orchestrator retirement via `agent_workflows/ipd_lifecycle.py::retire_orchestrator` and a worker must not call `aw ipd finalize`; in a standalone session, run `aw ipd finalize 99seg-xas31 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
