---
id: cwo5ru
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/cwo5ru.jsonl; use `aw show cwo5ru`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to rename/CLI readers, pre-commit hooks, and diagnostics

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read paths in `artifact_rename.py` and `cli.py`, all three pre-commit gates (`hooks/executed_transition_gate.py`, `hooks/meta_log_append_gate.py`, `hooks/ipd_dependency_statement_gate.py`), and diagnostics in `doctor.py` and `production_checks.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1) via six-character `ID6_RE`, `is_valid_id6`, `len(parts[3]) == 6`, and `[a-z0-9]{6}` checks.

## Scope

Update read sites in `agent_workflows/artifact_rename.py` (`_bullet_id6`, `_read_existing_id6`, `_existing_type_id6s` only; minting and standalone mnemonic default are owned by Order 15 `s2hrcv`), read/query sites in `agent_workflows/cli.py`, the three pre-commit hooks (`agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`), `agent_workflows/doctor.py`, and `agent_workflows/production_checks.py` to use `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_hooks_and_diagnostics.py` (8 work files). EXCLUDES `artifact_rename` minting/mnemonic setid (`s2hrcv`), `cli.py` `--set` / `aw migrate artifact-ids` (`rk33e8`, `lgh4yc`), and runner companions (`rgh871`, `2rijnq`).

## Goal

Ensure CLI find/describe lookups, rename read helpers, all three pre-commit metadata/lifecycle/dependency hooks, `aw doctor`, and production checks accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` CLI lookups) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while preserving strict security/path confinement (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format rename/CLI readers, hooks, and diagnostics

- [ ] E-01 Update read/lookup sites in `agent_workflows/artifact_rename.py` and `agent_workflows/cli.py` (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/artifact_rename.py`: switch `_core.ID6_RE.fullmatch` / `_core.is_valid_id6` in `_bullet_id6` (line 64), `_read_existing_id6` (line 450), and `_existing_type_id6s` (line 619) to `_core.is_valid_artifact_id` (leave `compute_target_name` / `run_rename_generic` minting and standalone mnemonic default for `s2hrcv`).
  - `agent_workflows/cli.py`: switch `_run_describe` (line 14826), `_find_prompt_id6` (line 16005), `_resolve_find_selectors_db_first` (line 16301, normalizing compact `43BIMTOX82` via `artifact_core.normalize_artifact_id_lookup`), `_find_type_records` (lines 17047, 17286, 17477, 17618), and `_artifact_core_id6` (line 17758) from `_core.ID6_RE` / `_core.is_valid_id6` to `_core.is_valid_artifact_id` / `normalize_artifact_id_lookup`.
  - Depends on: none
  - Expected outcome: `aw find`, `aw describe`, and rename ID readers accept `43bim-tox82` (and compact `43BIMTOX82` lookups) alongside legacy `id6`.
  - Execution state: pending

- [ ] E-02 Update the three pre-commit hooks, `agent_workflows/doctor.py`, and `agent_workflows/production_checks.py` (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/hooks/executed_transition_gate.py`: switch `_core.ID6_RE.fullmatch` in `_plan_id_of` (line 127) to `_core.is_valid_artifact_id`.
  - `agent_workflows/hooks/meta_log_append_gate.py`: switch `_core.ID6_RE.fullmatch(stem)` in `staged_log_messages` (line 231) to `_core.is_valid_artifact_id(stem)` while keeping the `"/" in stem` path-traversal guard intact so `meta/43bim-tox82.jsonl` is validated and non-append edits are refused.
  - `agent_workflows/hooks/ipd_dependency_statement_gate.py`: switch `_core.is_valid_id6` in `_staged_ipd_overlay` (line 155) to `_core.is_valid_artifact_id`.
  - `agent_workflows/doctor.py`: switch `core.ID6_RE.match` in `_extract_record_id6` (lines 1372, 1385) to `core.is_valid_artifact_id` (strict full match, not prefix `match`), and update `build_remediation` (line 1443) from `r"item '([a-z0-9]{6})'"` to `rf"item '({core.ARTIFACT_ID_PATTERN})'"` (`re.ASCII`).
  - `agent_workflows/production_checks.py`: replace `_core.is_valid_id6` and `len(parts[3]) == 6` filename splitting in `_plan_id_from_state` (lines 97, 101, 104, using `artifact_naming.parse_clustered_prefix` instead of `split("-")` / `len == 6`), `_read_staged_state` (line 174), `_read_plan_state` (line 228), `_find_spec_state_and_path` (line 437), `_find_backlog_state_and_path` (line 1246), and `backlog_graduate_legitimacy` (lines 1701, 1726, 1727) with `_core.is_valid_artifact_id`.
  - Depends on: E-01
  - Expected outcome: Pre-commit hooks guard `43bim-tox82` plans and `meta/43bim-tox82.jsonl` logs identically to legacy `id6`, and `doctor` / `production_checks` handle hyphenated `43bim-tox82` filenames without `split("-")` truncation.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_hooks_and_diagnostics.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` across `artifact_rename` read helpers, `cli` find/describe lookups (including compact `43BIMTOX82`), all three hooks (`executed_transition_gate`, `meta_log_append_gate` including path-traversal refusal, `ipd_dependency_statement_gate`), `doctor` (`_extract_record_id6`, `build_remediation`), and `production_checks` (`_plan_id_from_state` on hyphenated filenames, `_find_spec_state_and_path`, `backlog_graduate_legitimacy`) (spec `2aqq1c` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_hooks_and_diagnostics.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted hook/rename/doctor/production tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `hooks/meta_log_append_gate.py::staged_log_messages` validates `.aw/records/meta/<stem>.jsonl` with `"/" in stem` and `_core.ID6_RE.fullmatch(stem)` to enforce append-only logs and prevent path traversal.
- `production_checks.py::_plan_id_from_state` falls back to `len(parts) >= 4 and len(parts[3]) == 6` on hyphen-split filenames, which fails for hyphenated `43bim-tox82`; `artifact_naming.parse_clustered_prefix` parses both formats safely.
- `doctor.py::_extract_record_id6` uses `ID6_RE.match`; switching to `is_valid_artifact_id` prevents prefix-only matches and trailing newlines.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Rename/CLI read sites, all 3 pre-commit hooks, `doctor.py`, and `production_checks.py` reject `id10` | `artifact_rename._bullet_id6`, `cli._resolve_find_selectors_db_first`, `executed_transition_gate._plan_id_of`, `meta_log_append_gate.staged_log_messages`, `ipd_dependency_statement_gate._staged_ipd_overlay`, `doctor._extract_record_id6`, `production_checks._plan_id_from_state` | Switch all seven modules to `artifact_core` dual-format helpers and `parse_clustered_prefix`, preserving path confinement |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["artifact_rename & cli read sites: dual-format find, describe, and rename readers"] --> B["3 pre-commit hooks, doctor & production_checks: dual-format gates and diagnostics"]
    B --> C["tests/test_artifact_id_hooks_and_diagnostics.py: behavioral core tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update read/lookup sites in `artifact_rename.py` and `cli.py` to use `artifact_core` dual-format helpers.
2. Update the three pre-commit hooks, `doctor.py`, and `production_checks.py` (removing the `len(parts[3]) == 6` hyphen-split assumption).
3. Add `tests/test_artifact_id_hooks_and_diagnostics.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Runner companion and observability readers: owned by Orders 11-12 (`rgh871`, `2rijnq`).
  - Carrier: rgh871
- `artifact_rename.py` minting and standalone mnemonic `<setid>` default: owned by Order 15 (`s2hrcv`).
  - Carrier: s2hrcv

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file).
- Under-scope: none. All read/hook/diagnostic sites across these seven modules are covered.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_hooks_and_diagnostics.py tests/test_artifact_rename.py tests/test_doctor.py tests/test_production_checks_trace.py tests/test_cutover_log_lifecycle_and_hooks.py`
- `ruff check` and `ruff format --check` on `agent_workflows/artifact_rename.py`, `agent_workflows/cli.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/doctor.py`, `agent_workflows/production_checks.py`, and `tests/test_artifact_id_hooks_and_diagnostics.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_artifact_rename.py` plus test nodes in `tests/test_artifact_id_hooks_and_diagnostics.py` proving `artifact_rename` read helpers and `cli` find/describe lookups accept `43bim-tox82`, compact `43BIMTOX82`, and legacy `id6` while rejecting malformed IDs (spec `2aqq1c` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_doctor.py tests/test_production_checks_trace.py tests/test_cutover_log_lifecycle_and_hooks.py` plus test nodes in `tests/test_artifact_id_hooks_and_diagnostics.py` proving all three pre-commit hooks, `doctor`, and `production_checks` handle `43bim-tox82` and legacy `id6` cleanly and refuse path-traversal/non-append log edits (spec `2aqq1c` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_hooks_and_diagnostics.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_hooks_and_diagnostics.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-1, AC-2).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:99gqto` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/cwo5ru.jsonl`, inspected with `aw show cwo5ru`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit cwo5ru -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize cwo5ru --apply` (never raw `git mv`).
