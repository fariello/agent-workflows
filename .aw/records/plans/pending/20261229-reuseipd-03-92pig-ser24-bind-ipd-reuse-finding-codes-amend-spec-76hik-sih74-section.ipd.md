---
id: 92pig-ser24
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/92pig-ser24.jsonl; use `aw show 92pig-ser24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Bind IPD_REUSE_FINDING_CODES, amend spec 76hik-sih74 Section 4.7 and docs, and run whole-Set verification

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Complete Set `reuseipd` on combined `HEAD` after child Implementation Plan Documents (IPDs) `62yub-xeq40` and `43kim-mis86` reach `executed` by:

1. Promoting all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, and `IPD-REUSE-NO-TERMINAL-MOVE`) from `UNBOUND_BY_DEPENDENCY` to `BOUND` with their shipped, resolving, statically reachable predicates.
2. Amending specification `76hik-sih74`'s document preamble measurement block (before `## Scope`) and Section 4.7 post-table binding note to reflect the 3/3 `BOUND` reusable IPD enforcers (61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, 0 `UNBOUND-UNBUILT`) without modifying any Markdown table cell.
3. Updating the scaffold template `.aw/system/workflows/templates/plans-reusable-README.md`, mirroring it byte-for-byte to `.aw/records/plans/reusable/README.md`, retiring the prior template hash in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES`, and updating `docs/artifact-lifecycles.md` to document reusable IPD instance execution, source-stability verification, and non-terminalization.
4. Updating `tests/test_all_finding_codes_registry.py` for the new `BOUND` / `UNBOUND-BY-DEPENDENCY` partition and running whole-Set verification on combined `HEAD`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Bind IPD_REUSE_FINDING_CODES and amend specification 76hik-sih74

- [x] E-01 Bind all three rows of `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` to shipped reachable predicates
  - Depends on: none
  - Expected outcome: In `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES`, each of the three rows switches from `binding=UNBOUND_BY_DEPENDENCY`, `predicates=()`, `waiting_on="..."` to `binding=BOUND`, `waiting_on=""`, preserving `code`, `inspects`, `pass_criterion`, `message`, `action`, `abort`, and `abort_classes` byte-for-byte against specification `76hik-sih74` Section 4.7:
    - `IPD-REUSE-SOURCE-STABLE` binds `("reusable_ipd.verify_reusable_source_stable", "ipd_lifecycle.begin", "runner_shared.dependency_status_detailed")`;
    - `IPD-REUSE-INSTANCE` binds `("reusable_ipd.verify_reusable_instance_record", "reusable_ipd.write_reusable_instance_record", "runner_shared.complete_reusable_ipd_instance")`;
    - `IPD-REUSE-NO-TERMINAL-MOVE` binds `("reusable_ipd.verify_reusable_no_terminal_move", "ipd_lifecycle.finalize", "artifact_meta.validate_transition_edge")` (omitting the local pre-commit hook `hooks.executed_transition_gate.check` from `predicates` because `agent_workflows/hooks/__init__.py` does not pre-import `executed_transition_gate` and `tests/test_all_finding_codes_registry.py::_resolve_predicate_symbol` fails on unimported subpackage attributes; `agent_workflows/hooks/executed_transition_gate.py::check` is cited in spec Section 4.7 prose instead).
    The comment above `IPD_REUSE_FINDING_CODES` updates to `3/3 BOUND`, and `agent_workflows/run_evidence.py::validate_all_finding_tables()` returns `ok=True` with zero findings and `REACHABLE` verdicts on every bound predicate.
  - Execution state: performed

- [x] E-02 Amend specification `76hik-sih74` document preamble and Section 4.7 binding notes
  - Depends on: E-01
  - Expected outcome: `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` updates:
    - the dated `READ SECTION 4's FINDING CODES AGAINST THEIR MEASURED REGISTRY BINDINGS` block in the document preamble (before `## Scope`), updating both its bulleted partition (61 `BOUND` and statically reachable, adding `IPD-REUSE-*` 3/3 in Section 4.7; 8 `UNBOUND-BY-DEPENDENCY` citing live durable owners `20pic-dex34` / `34yef-mak44` for `IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE` and `24qim-bev60` for the 6 Run-contract `PROMPT-*` codes; 0 `UNBOUND-UNBUILT`) and the immediately following summary paragraph (updating `the 11 \`UNBOUND-BY-DEPENDENCY\` codes` to `the 8 \`UNBOUND-BY-DEPENDENCY\` codes` and noting `reusable_ipd.py` / `runner_shared.py` among enforcers emitting finding codes directly);
    - the post-table note in Section 4.7 (placed after the table, leaving every Markdown table cell byte-identical), replacing `Binding status (3/3 \`UNBOUND-BY-DEPENDENCY\` ...)` with `Shipped enforcers (3/3 \`BOUND\` in \`agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES\`)` and citing the shipped enforcer symbols in `agent_workflows/reusable_ipd.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/hooks/executed_transition_gate.py`, and `agent_workflows/runner_shared.py`.
  - Execution state: performed

### Task group 2: Documentation sync, registry tests, and whole-Set verification

- [x] E-03 Update reusable-plan template README, repo README, retired hash table, and `docs/artifact-lifecycles.md`
  - Depends on: E-01, E-02
  - Expected outcome: All four reusable-plan documentation and scaffold-parity surfaces are updated consistently without em or en dashes in user-facing prose (per `AGENTS.md`):
    1. `.aw/system/workflows/templates/plans-reusable-README.md` retains the `"Not a terminal state:"` phrasing (referenced by `agent_workflows/ipd_lifecycle.py` and `tests/test_finidem_reusable_not_finalized.py`) and the uniform artifact filename grammar `YYYYMMDD-<setid>-NN-<id6>-<slug>.ipd.md`, and concisely documents that executing a reusable IPD leaves the standing source untouched in `reusable/` with status `reusable`, writes a separate gitignored frozen instance execution record keyed by `run_id` under `<runs root>/<run-id>/instances/<id6>.json`, and forbids moves or transitions to `executed/` (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, `IPD-REUSE-NO-TERMINAL-MOVE`).
    2. `.aw/records/plans/reusable/README.md` is updated to match `.aw/system/workflows/templates/plans-reusable-README.md` byte-for-byte (replacing its retired `YYYYMMDD-HHMM-NN-<slug>.md` text so `agent_workflows/engine.py::iter_scaffold_readme_specs` classifies it as current).
    3. `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]` adds the previous committed template SHA-256 `"95d70466435d8b4d306cb185f48ec72b1aca9e5b06ae29b8b9d8048039705e6f"` so `tests/test_retired_scaffold_readme_hashes.py` passes and `aw upgrade` repairs unmodified prior templates in target repositories.
    4. `docs/artifact-lifecycles.md` (Section 1, `## 1. Plans (IPDs)`) documents standing reusable IPD execution: source immutability in `reusable/`, frozen instance execution records under `<runs root>/<run-id>/instances/<id6>.json`, the three Section 4.7 guards (`IPD-REUSE-SOURCE-STABLE`, `IPD-REUSE-INSTANCE`, `IPD-REUSE-NO-TERMINAL-MOVE`), non-terminalization across `aw ipd finalize`, `artifact_meta`, and the pre-commit gate, and operator inspection via `aw runs <run-id>` (driver runs) and `aw runs show <run-id>` (ledger runs).
  - Execution state: performed

- [x] E-04 Update `tests/test_all_finding_codes_registry.py` and run whole-Set verification on combined `HEAD`
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `tests/test_all_finding_codes_registry.py` updates:
    - `test_validate_all_finding_tables_passes_and_partition_counts_match` (including its docstring) to assert 61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, and 0 `UNBOUND-UNBUILT`;
    - `test_every_unbound_by_dependency_row_names_live_non_terminal_owner` to assert 8 `UNBOUND-BY-DEPENDENCY` rows;
    - `test_validate_all_finding_tables_negative_guards` so both negative tests construct clean synthetic unbound rows instead of assuming `IPD_REUSE_FINDING_CODES[0]` is still `UNBOUND_BY_DEPENDENCY`: test 1 sets `binding=run_evidence.UNBOUND_UNBUILT, predicates=(), waiting_on="unbuilt test fixture"` (avoiding spurious `RC-BINDING` errors from non-empty `predicates` / empty `waiting_on`), and test 2 sets `binding=run_evidence.UNBOUND_BY_DEPENDENCY, predicates=(), waiting_on="some unowned future work"` for `RC-OWNER-MISSING`;
    - assertions confirming all three `IPD-REUSE-*` codes are `BOUND` and every bound predicate resolves via `_resolve_predicate_symbol` and reports `reachable` via `run_evidence.predicate_verdicts_for`.
    Whole-Set verification (`tests/test_all_finding_codes_registry.py`, `tests/test_reusable_ipd_records.py`, `tests/test_reusable_ipd_runner.py`, `tests/test_run_finding_spec_transcription.py`, `tests/test_run_finding_reachability.py`, `tests/test_retired_scaffold_readme_hashes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`) passes on combined `HEAD`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_spec_tables_match_unified_registry_byte_for_byte` asserts byte-for-byte equality between every cell in specification `76hik-sih74` Sections 4.2 through 4.11 and `agent_workflows/run_evidence.py::SPEC_76HIK_FINDING_CODES`. Binding `IPD_REUSE_FINDING_CODES` must leave `inspects`, `pass_criterion`, `message`, and `action` untouched on all three rows.
- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_validate_all_finding_tables_negative_guards` currently mutates `run_evidence.IPD_REUSE_FINDING_CODES[0]` on `binding` (test 1) and `waiting_on` (test 2) assuming `IPD_REUSE_FINDING_CODES[0]` is `UNBOUND_BY_DEPENDENCY` with empty `predicates` and non-empty `waiting_on`; once `IPD_REUSE_FINDING_CODES[0]` becomes `BOUND`, both negative fixtures must explicitly clear `predicates=()` and set the intended `binding` and `waiting_on`.
- `tests/test_all_finding_codes_registry.py::TestAllFindingCodesRegistry.test_predicate_verdicts_for_resolves_all_ten_families_and_symbols` resolves each predicate via `tests/test_all_finding_codes_registry.py::_resolve_predicate_symbol`, which splits on the first dot (`importlib.import_module(f"agent_workflows.{mod_name}")`, then `getattr` traversal). Because `agent_workflows/hooks/__init__.py` does not pre-import `executed_transition_gate`, `_resolve_predicate_symbol("hooks.executed_transition_gate.check")` raises `AttributeError`, and the git pre-commit hook is not a runner-invoked entrypoint. `IPD-REUSE-NO-TERMINAL-MOVE` therefore binds only the three verified resolving top-level predicates (`reusable_ipd.verify_reusable_no_terminal_move`, `ipd_lifecycle.finalize`, `artifact_meta.validate_transition_edge`), while `agent_workflows/hooks/executed_transition_gate.py::check` is cited in specification `76hik-sih74` Section 4.7 prose.
- `.aw/records/plans/reusable/README.md` is a framework-scaffolded README installed from `.aw/system/workflows/templates/plans-reusable-README.md` and guarded by `tests/test_retired_scaffold_readme_hashes.py`. Currently `.aw/records/plans/reusable/README.md` sits at the already-retired hash `0c08d2455e0153576e50b2ca5316da79a92ed119be5206a9fff23581070c8072` (legacy `YYYYMMDD-HHMM-NN-<slug>.md` text), while `.aw/system/workflows/templates/plans-reusable-README.md` has hash `95d70466435d8b4d306cb185f48ec72b1aca9e5b06ae29b8b9d8048039705e6f`. Updating the template requires adding `"95d70466435d8b4d306cb185f48ec72b1aca9e5b06ae29b8b9d8048039705e6f"` to `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]` and copying the updated template verbatim to `.aw/records/plans/reusable/README.md`.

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
        string symbol PK "reusable_ipd.* / ipd_lifecycle.* / artifact_meta.* / runner_shared.*"
        string verdict "reachable"
    }
```

## Findings

- `agent_workflows/run_evidence.py::IPD_REUSE_FINDING_CODES` currently holds 3 `UNBOUND_BY_DEPENDENCY` rows whose `waiting_on` text cites backlog item `75kef-gas64` (now `graduated`).
- `tests/test_all_finding_codes_registry.py` pins the pre-binding counts (`58 BOUND`, `11 UNBOUND-BY-DEPENDENCY`) and uses `IPD_REUSE_FINDING_CODES[0]` as an `UNBOUND_BY_DEPENDENCY` fixture in both negative validator checks (`RC-UNBOUND-UNBUILT` and `RC-OWNER-MISSING`).
- `.aw/records/plans/reusable/README.md` sits at the retired legacy hash (`YYYYMMDD-HHMM-NN-<slug>.md`), and neither it nor its canonical template `.aw/system/workflows/templates/plans-reusable-README.md` documents frozen instance execution records or the non-terminalization guard.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/run_evidence.py`**:
   - Promote all three rows of `IPD_REUSE_FINDING_CODES` to `BOUND` with empty `waiting_on` and their verified resolving, reachable top-level predicates from `62yub-xeq40` and `43kim-mis86` (without unimported subpackage `hooks.executed_transition_gate.check`).
2. **`.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`**:
   - Update the dated `READ SECTION 4's FINDING CODES AGAINST THEIR MEASURED REGISTRY BINDINGS` block in the document preamble (before `## Scope`), including both its bulleted partition (61 `BOUND`, 8 `UNBOUND-BY-DEPENDENCY`, 0 `UNBOUND-UNBUILT`) and the following summary paragraph (`11` -> `8` `UNBOUND-BY-DEPENDENCY` codes), and update the Section 4.7 post-table note to `Shipped enforcers (3/3 \`BOUND\` ...)` naming the shipped enforcers, leaving every table cell unchanged.
3. **`.aw/system/workflows/templates/plans-reusable-README.md`, `.aw/records/plans/reusable/README.md`, `agent_workflows/engine.py`, and `docs/artifact-lifecycles.md`**:
   - Update `.aw/system/workflows/templates/plans-reusable-README.md` (preserving `"Not a terminal state:"`), mirror it byte-for-byte to `.aw/records/plans/reusable/README.md`, retire `"95d70466435d8b4d306cb185f48ec72b1aca9e5b06ae29b8b9d8048039705e6f"` in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]`, and document reusable IPD frozen instance execution, source-stability verification, non-terminalization, and `aw runs` / `aw runs show` inspection in `docs/artifact-lifecycles.md` without em or en dashes.
4. **`tests/test_all_finding_codes_registry.py`**:
   - Update partition counts and docstring (`61 BOUND`, `8 UNBOUND-BY-DEPENDENCY`, `0 UNBOUND-UNBUILT`), construct clean synthetic unbound fixtures for both `RC-UNBOUND-UNBUILT` and `RC-OWNER-MISSING` in `test_validate_all_finding_tables_negative_guards`, and verify all three `IPD-REUSE-*` codes resolve and report `reachable`.

## Deferred / out of scope (with reason)

- Remaining 2 `IPD-EXEC-*` `UNBOUND-BY-DEPENDENCY` finding codes (`IPD-EXEC-E-COMPLETE` and `IPD-EXEC-V-EVIDENCE`) in `SPEC_76HIK_FINDING_CODES`: owned by graduated backlog `20pic-dex34` (Set `execrecord`, specification `34yef-mak44`).
  - Carrier: 20pic-dex34
- Tracked `.prompt.md` dispatch and the remaining 6 Run-contract `PROMPT-*` `UNBOUND-BY-DEPENDENCY` finding codes in specification `76hik-sih74` Section 4.10: owned by blocked sibling backlog `24qim-bev60`.
  - Carrier: 24qim-bev60

## Scope check

- Over-scope: none. Touches only `agent_workflows/run_evidence.py`, specification `76hik-sih74`, `tests/test_all_finding_codes_registry.py`, `.aw/records/plans/reusable/README.md`, `.aw/system/workflows/templates/plans-reusable-README.md`, `agent_workflows/engine.py`, and `docs/artifact-lifecycles.md` (7 declared `scope_paths`).
- Under-scope: none. Completes all finding-code bindings, spec synchronization, scaffolded and user documentation, retired-hash maintenance, and whole-Set verification for backlog item `75kef-gas64`.

## Required tests / validation

Run and paste actual output from:

1. `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_reusable_ipd_records.py tests/test_reusable_ipd_runner.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_reachability.py tests/test_retired_scaffold_readme_hashes.py`
2. Bare `python3 -m pytest`
3. `python3 -m mypy agent_workflows`
4. `aw check --agent`
5. `aw check citations`
6. `aw attention --check`
7. `aw sanitize --agent`

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md` (document preamble measurement block and Section 4.7 post-table binding note), declared in `Scope-Paths`.
- Updates `.aw/system/workflows/templates/plans-reusable-README.md`, `.aw/records/plans/reusable/README.md`, `agent_workflows/engine.py` (`RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]`), and `docs/artifact-lifecycles.md`, all declared in `Scope-Paths`.

## Open questions

No open questions. Every `IPD-REUSE-*` finding-code row matches specification `76hik-sih74` Section 4.7 verbatim, and every predicate named for binding is built by `62yub-xeq40` and wired into runner entrypoints by `43kim-mis86`.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted output of `python3 -c "from agent_workflows import run_evidence as re; res = re.validate_all_finding_tables(); print(res.ok, len(re.SPEC_76HIK_FINDING_CODES), sum(r.binding == re.BOUND for r in re.SPEC_76HIK_FINDING_CODES), {r.code: re.predicate_verdicts_for(r.code) for r in re.IPD_REUSE_FINDING_CODES})"` confirming `True 69 61` and `'reachable'` predicates for all three `IPD-REUSE-*` codes.
  - Observed evidence: Ran the check command (exit 0) -> `True 69 61 {'IPD-REUSE-SOURCE-STABLE': {'reusable_ipd.verify_reusable_source_stable': 'reachable', 'ipd_lifecycle.begin': 'reachable', 'runner_shared.dependency_status_detailed': 'reachable'}, 'IPD-REUSE-INSTANCE': {'reusable_ipd.verify_reusable_instance_record': 'reachable', 'reusable_ipd.write_reusable_instance_record': 'reachable', 'runner_shared.complete_reusable_ipd_instance': 'reachable'}, 'IPD-REUSE-NO-TERMINAL-MOVE': {'reusable_ipd.verify_reusable_no_terminal_move': 'reachable', 'ipd_lifecycle.finalize': 'reachable', 'artifact_meta.validate_transition_edge': 'reachable'}}`.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py` (passing after `E-04` updates the partition counts) and `aw check citations` confirming byte-for-byte alignment between specification `76hik-sih74` Sections 4.2-4.11 and `SPEC_76HIK_FINDING_CODES`, consistent `61`/`8`/`0` counts across the document preamble and Section 4.7, and zero unresolved citations on `76hik-sih74`.
  - Observed evidence: Ran `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py` (seed 2416861796, exit 0) -> `collected 8 items`, `tests/test_all_finding_codes_registry.py ........ [100%]`, `0 unlisted slow tests`, `8 passed in 9.09s`; ran `aw check citations` (exit 0) -> `4 unresolved citation(s) across 29 file(s) (2673 checked; advisory only)` (all 4 in unrelated pending plan `41jud-vog96`, 0 unresolved citations on `76hik-sih74`).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Pasted `git diff -- .aw/system/workflows/templates/plans-reusable-README.md .aw/records/plans/reusable/README.md agent_workflows/engine.py docs/artifact-lifecycles.md`, `cmp` (or Python byte-equality check) confirming `.aw/records/plans/reusable/README.md` equals `.aw/system/workflows/templates/plans-reusable-README.md`, confirmation of zero em or en dashes in user-facing prose, `python3 -m pytest -o addopts="" tests/test_retired_scaffold_readme_hashes.py`, and `aw check citations`.
  - Observed evidence: Inspected `git diff -- .aw/system/workflows/templates/plans-reusable-README.md .aw/records/plans/reusable/README.md agent_workflows/engine.py docs/artifact-lifecycles.md` confirming identical template and repo README updates retaining `"Not a terminal state:"` and uniform filename grammar, `"95d70466435d8b4d306cb185f48ec72b1aca9e5b06ae29b8b9d8048039705e6f"` added to `RETIRED_SCAFFOLD_README_HASHES["plans_reusable"]` (`agent_workflows/engine.py`), and `### Standing reusable IPDs` added under Section 1 of `docs/artifact-lifecycles.md` (full unified diff captured in turn report); `cmp .aw/records/plans/reusable/README.md .aw/system/workflows/templates/plans-reusable-README.md` exited 0 (`cmp: byte-identical`); dash scan confirmed `em_dashes=0 en_dashes=0` across all three user-facing prose files; `python3 -m pytest -o addopts="" tests/test_retired_scaffold_readme_hashes.py` (seed 2645752871, exit 0) -> `9 passed in 1.80s`; `aw check citations` exited 0 with 0 unresolved citations on touched files.
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Pasted output of `python3 -m pytest -o addopts="" tests/test_all_finding_codes_registry.py tests/test_reusable_ipd_records.py tests/test_reusable_ipd_runner.py tests/test_run_finding_spec_transcription.py tests/test_run_finding_reachability.py tests/test_retired_scaffold_readme_hashes.py`, bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent` on combined `HEAD`.
  - Observed evidence: Ran targeted 6-file pytest (`-o addopts=""`, seed 4075183292, exit 0) -> `55 passed in 19.28s` (`0 unlisted slow tests`); ran bare `python3 -m pytest` (exit 0, within 30.00s core tier budget) -> `3986 passed, 1 skipped, 7 warnings in 26.62s` (`0 unlisted slow tests`); ran `python3 -m mypy agent_workflows` (exit 0) -> `Success: no issues found in 269 source files`; ran `aw check --agent` (exit 0) -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"all","findings":49,"findings_by_severity":{"error":0,"warning":0,"info":49}}`; ran `aw check citations` (exit 0) -> `4 unresolved citation(s) across 29 file(s) (2673 checked; advisory only)` (0 on touched files); ran `aw attention --check` (exit 0) -> `aw attention --check: the view is valid. 4249 items checked, 0 violations.`; ran `aw sanitize --agent` (exit 0) -> `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":13015,"findings":0,"evidence":["leak-scan"],"next":null}`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 92pig-ser24 --by-human --message "<reason>"`) are required before execution.

1. **Open questions**: All open questions are resolved (zero open questions).
2. **Scope fence**: Declared `scope_paths` are `agent_workflows/run_evidence.py`, `.aw/records/specs/approved/20260826-specawrunver-01-76hik-sih74-aw-run-deterministic-run-and-verify.spec.md`, `tests/test_all_finding_codes_registry.py`, `.aw/records/plans/reusable/README.md`, `.aw/system/workflows/templates/plans-reusable-README.md`, `agent_workflows/engine.py`, and `docs/artifact-lifecycles.md`. Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop only for an unsafe condition such as an unresolvable conflict with concurrent edits or a missing prerequisite.
3. **Honesty rule**: When reporting tests or validation passed, paste the actual runner output; never claim success for checks that were not run.
4. **Commits and push discipline**: Commit only this plan's changed files via `aw commit 92pig-ser24 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request.
5. **Lifecycle transition**: Upon completing and validating all `E-*` and `V-*` items, finalization is required: under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and a worker must not call it; in a standalone session, run `aw ipd finalize 92pig-ser24 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
