---
id: 92pig-ser24
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/92pig-ser24.jsonl; use `aw show 92pig-ser24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind IPD_REUSE_FINDING_CODES, amend spec 76hik-sih74 Section 4.7 and docs, and run whole-Set verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Set `reuseipd` on combined `HEAD` after child Implementation Plan Documents (IPDs) `62yub-xeq40` and `43kim-mis86` reach `executed` by:

1. Promoting all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE`) from `UNBOUND_BY_DEPENDENCY` to `BOUND` with their shipped, statically reachable predicates.
2. Amending specification `76hik-sih74` preamble and Section 4.7 binding status prose to reflect the 3/3 `BOUND` reusable IPD enforcers (61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, 0 `UNBOUND-UNBUILT`) without modifying any table cell.
3. Updating `.aw/records/plans/reusable/README.md` and `docs/artifact-lifecycles.md` to document reusable IPD instance execution, source-stability verification, and non-terminalization.
4. Updating `tests/test_all_finding_codes_registry.py` for the new `BOUND` / `UNBOUND-BY-DEPENDENCY` partition and running whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bind IPD_REUSE_FINDING_CODES and amend specification 76hik-sih74

- [ ] E-01 Bind all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` to shipped reachable predicates
  - Depends on: none
  - Expected outcome: In `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES`, each of the three rows switches from `binding=UNBOUND_BY_DEPENDENCY`, `predicates=()`, `waiting_on="..."` to `binding=BOUND`, `waiting_on=""`, preserving `code`, `inspects`, `pass_criterion`, `message`, `action`, `abort`, and `abort_classes` byte-for-byte against specification `76hik-sih74` Section 4.7:
    - `IPD-REUSE-SOURCE-STABLE` binds `("reusable_ipd.verify_reusable_source_stable", "ipd_lifecycle.begin", "runner_shared.dependency_status_detailed")`;
    - `IPD-REUSE-INSTANCE` binds `("reusable_ipd.verify_reusable_instance_record", "reusable_ipd.write_reusable_instance_record", "runner_shared.complete_reusable_ipd_instance")`;
    - `IPD-REUSE-NO-TERMINAL-MOVE` binds `("reusable_ipd.verify_reusable_no_terminal_move", "ipd_lifecycle.finalize", "artifact_meta.validate_transition_edge", "hooks.executed_transition_gate.check")`.
    The comment above `IPD_REUSE_FINDING_CODES` updates to `3/3 BOUND`, and `agent_workflows/run_evidence.py::validate_all_finding_tables()` returns `ok=True` with zero findings and `REACHABLE` verdicts on every bound predicate.
  - Execution state: pending

- [ ] E-02 Amend specification `76hik-sih74` preamble and Section 4.7 binding notes
  - Depends on: E-01
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` updates:
    - the dated Section 4 preamble measurement paragraph to report the re-measured partition across the 69 surviving codes in Sections 4.2 through 4.11: 61 `BOUND` and statically reachable (adding `IPD-REUSE-*` 3/3 in Section 4.7), 8 `UNBOUND-BY-DEPENDENCY` citing live durable owners (`IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` owned by graduated backlog `20pic-dex34` / specification `34yef-mak44`, and the 6 Run-contract `PROMPT-*` codes owned by blocked sibling backlog `24qim-bev60`), and 0 `UNBOUND-UNBUILT`;
    - the post-table note in Section 4.7 (placed after the table, leaving every Markdown table cell byte-identical) changing the binding status from `3/3 UNBOUND-BY-DEPENDENCY` to `3/3 BOUND` in `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` and citing the shipped enforcer symbols in `agent_workflows/reusable_ipd.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/executed_transition_gate.py`, and `agent_workflows/runner_shared.py`.
  - Execution state: pending

### Task group 2: Documentation sync, registry tests, and whole-Set verification

- [ ] E-03 Update `.aw/records/plans/reusable/README.md` and `docs/artifact-lifecycles.md` for reusable IPD instance execution
  - Depends on: E-01, E-02
  - Expected outcome: `.aw/records/plans/reusable/README.md` updates its stale filename line from `YYYYMMDD-HHMM-NN-<slug>.md` to the repository's uniform clustering grammar `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.ipd.md` and concisely explains that executing a reusable IPD leaves the standing source untouched in `reusable/` with status `reusable`, writes a separate frozen instance execution record keyed by `run_id` under `<runs root>/<run-id>/instances/<id6>.json`, and forbids moves or transitions to `executed/` (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, `IPD-REUSE-NO-TERMINAL-MOVE`). `docs/artifact-lifecycles.md` documents the reusable IPD instance execution contract and non-terminalization guard with plain hyphens (no em or en dashes in user-facing prose per `AGENTS.md`).
  - Execution state: pending

- [ ] E-04 Update `tests/test_all_finding_codes_registry.py` and run whole-Set verification on combined `HEAD`
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_all_finding_codes_registry.py` updates:
    - `test_validate_all_finding_tables_passes_and_partition_counts_match` to assert 61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, and 0 `UNBOUND-UNBUILT`;
    - `test_every_unbound_by_dependency_row_names_live_non_terminal_owner` to assert 8 `UNBOUND-BY-DEPENDENCY` rows;
    - `test_validate_all_finding_tables_negative_guards` so its `RC-OWNER-MISSING` test explicitly constructs a synthetic `UNBOUND_BY_DEPENDENCY` row with a missing owner ID (for example `orig_reuse[0]._replace(binding=run_evidence.UNBOUND_BY_DEPENDENCY, predicates=(), waiting_on="some unowned future work")`) instead of assuming `IPD_REUSE_FINDING_CODES[0]` is still `UNBOUND_BY_DEPENDENCY`;
    - assertions confirming all three `IPD-REUSE-*` codes are `BOUND` and every bound predicate resolves and reports `reachable` via `run_evidence.predicate_verdicts_for`.
    Whole-Set verification (`tests/test_all_finding_codes_registry.py`, `tests/test_reusable_ipd_records.py`, `tests/test_reusable_ipd_runner.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`) passes on combined `HEAD`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_spec_tables_match_unified_registry_byte_for_byte` asserts byte-for-byte equality between every cell in specification `76hik-sih74` Sections 4.2 through 4.11 and `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES`. Binding `IPD_REUSE_FINDING_CODES` must leave `inspects`, `pass_criterion`, `message`, and `action` untouched on all three rows.
- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_validate_all_finding_tables_negative_guards` currently mutates `run_evidence.IPD_REUSE_FINDING_CODES[0]` only on `waiting_on` to test `RC-OWNER-MISSING`; once `IPD_REUSE_FINDING_CODES[0]` becomes `BOUND`, that test must explicitly set `binding=run_evidence.UNBOUND_BY_DEPENDENCY` and `predicates=()` on the synthetic negative fixture so `RC-OWNER-MISSING` stays tested cleanly.
- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_predicate_verdicts_for_resolves_all_ten_families_and_symbols` imports every predicate module and traverses attribute paths via `importlib.import_module(f"agent_workflows.{mod_name}")`. Note that for nested subpackages like `hooks.executed_transition_gate.check`, `mod_name` splits on the first dot (`agent_workflows.hooks`, then `getattr(..., "executed_transition_gate")`, then `getattr(..., "check")`). Verify at execution time that `agent_workflows/hooks/__init__.py` or `_resolve_predicate_symbol` resolves `hooks.executed_transition_gate.check` cleanly (and if `agent_workflows.hooks` does not pre-import `executed_transition_gate`, use the already-imported top-level predicates `reusable_ipd.verify_reusable_no_terminal_move`, `ipd_lifecycle.finalize`, and `artifact_meta.validate_transition_edge` in `IPD_REUSE_FINDING_CODES` while citing `agent_workflows/hooks/executed_transition_gate.py::check` in spec prose).
- `.aw/records/plans/reusable/README.md` still states the legacy filename grammar `YYYYMMDD-HHMM-NN-<slug>.md` instead of the uniform clustering grammar `YYYYMMDD-<set-id>-<NN>-<id6>-<slug>.ipd.md`.

### Bound finding-code registry and specification 76hik-sih74 Section 4.7 alignment

```mermaid
erDiagram
    SPEC_76HIK_SECTION_4_7 ||--|{ IPD_REUSE_FINDING_CODES : "3 rows transcribed verbatim"
    IPD_REUSE_FINDING_CODES ||--|{ REACHABLE_ENFORCER : "3 of 3 BOUND and reachable"
    SPEC_76HIK_FINDING_CODES ||--|{ IPD_REUSE_FINDING_CODES : "includes Section 4.7 family"
    IPD_REUSE_FINDING_CODES {
        string code PK "IPD-REUSE-SOURCE-STABLE | IPD-REUSE-INSTANCE | IPD-REUSE-NO-TERMINAL-MOVE"
        string binding "BOUND"
        string waiting_on "empty"
    }
    REACHABLE_ENFORCER {
        string symbol PK "reusable_ipd.verify_* / ipd_lifecycle.* / artifact_meta.* / runner_shared.*"
        string verdict "reachable"
    }
```

## Findings

- `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` currently holds 3 `UNBOUND_BY_DEPENDENCY` rows pointing to open backlog item `75kef-gas64`.
- `tests/test_all_finding_codes_registry.py` pins the pre-binding counts (`58 BOUND`, `11 UNBOUND-BY-DEPENDENCY`) and uses `IPD_REUSE_FINDING_CODES[0]` as an `UNBOUND_BY_DEPENDENCY` fixture in its negative validator test.
- `.aw/records/plans/reusable/README.md` carries a stale legacy filename grammar and does not describe frozen instance execution records or the non-terminalization guard.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/run_evidence.py`**:
   - Promote all three rows of `IPD_REUSE_FINDING_CODES` to `BOUND` with empty `waiting_on` and their verified reachable predicates from `62yub-xeq40` and `43kim-mis86`.
2. **`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`**:
   - Update the dated Section 4 preamble measurement paragraph (61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, 0 `UNBOUND-UNBUILT`) and the Section 4.7 post-table binding status note (`3/3 BOUND`, naming the shipped enforcers), leaving every table cell unchanged.
3. **`.aw/records/plans/reusable/README.md` and `docs/artifact-lifecycles.md`**:
   - Fix the stale filename grammar in `.aw/records/plans/reusable/README.md` and document reusable IPD frozen instance execution records, source-stability verification, and non-terminalization in both files without em or en dashes.
4. **`tests/test_all_finding_codes_registry.py`**:
   - Update partition counts (`61 BOUND`, `8 UNBOUND-BY-DEPENDENCY`, `0 UNBOUND-UNBUILT`), fix the synthetic `RC-OWNER-MISSING` mutation in `test_validate_all_finding_tables_negative_guards`, and verify all three `IPD-REUSE-*` codes resolve and report `reachable`.

## Deferred / out of scope (with reason)

- Remaining 8 `UNBOUND-BY-DEPENDENCY` finding codes in `SPEC_76HIK_FINDING_CODES`: `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` are owned by graduated backlog `20pic-dex34` (Set `execrecord`, specification `34yef-mak44`), and the six Run-contract `PROMPT-*` codes are owned by blocked sibling backlog `24qim-bev60`.
  - Carrier: 20pic-dex34
- Tracked `.prompt.md` dispatch and the six Run-contract `PROMPT-*` finding codes in specification `76hik-sih74` Section 4.10: owned by blocked sibling backlog `24qim-bev60`.
  - Carrier: 24qim-bev60

## Scope check

- Over-scope: none. Touches only `run_evidence.py`, specification `76hik-sih74`, `tests/test_all_finding_codes_registry.py`, `.aw/records/plans/reusable/README.md`, and `docs/artifact-lifecycles.md` (5 declared `scope_paths`).
- Under-scope: none. Completes all finding-code bindings, spec synchronization, user documentation, and whole-Set verification for backlog item `75kef-gas64`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_reusable_ipd_records.py tests/test_reusable_ipd_runner.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_reachability.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`
5. `aw check citations`
6. `aw attention --check`
7. `aw sanitize --agent`

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (preamble and Section 4.7 binding status note), declared in `Scope-Paths`.
- Updates `.aw/records/plans/reusable/README.md` and `docs/artifact-lifecycles.md`, both declared in `Scope-Paths`.

## Open questions

No open questions. Every `IPD-REUSE-*` finding-code row matches specification `76hik-sih74` Section 4.7 verbatim, and every predicate named for binding is built by `62yub-xeq40` and wired into runner entrypoints by `43kim-mis86`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence as re; res = re.validate_all_finding_tables(); print(res.ok, len(re.SPEC_76HIK_FINDING_CODES), sum(r.binding == re.BOUND for r in re.SPEC_76HIK_FINDING_CODES), {r.code: re.predicate_verdicts_for(r.code) for r in re.IPD_REUSE_FINDING_CODES})"` confirming `True 69 61` and `'reachable'` predicates for all three `IPD-REUSE-*` codes.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py` and `aw check citations` confirming byte-for-byte alignment between specification `76hik-sih74` Sections 4.2-4.11 and `SPEC_76HIK_FINDING_CODES` and zero new unresolved citations on `76hik-sih74`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `git diff -- .aw/records/plans/reusable/README.md docs/artifact-lifecycles.md` confirming the updated clustering filename grammar, reusable instance documentation, and absence of em or en dashes in user-facing prose, plus `aw check citations`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_reusable_ipd_records.py tests/test_reusable_ipd_runner.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` on combined `HEAD`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 92pig-ser24 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `scope_paths` are `agent_workflows/run_evidence.py`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `tests/test_all_finding_codes_registry.py`, `.aw/records/plans/reusable/README.md`, and `docs/artifact-lifecycles.md`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 92pig-ser24 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing and validating all `E-*` and `V-*` items, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and a worker must not call it; in a standalone session, run `aw ipd finalize 92pig-ser24 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
