---
id: 40yav-sod75
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/40yav-sod75.jsonl; use `aw show 40yav-sod75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register main_checkout and local_inputs IPD metadata fields, lint rules, and authoring CLI flags

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Graduate part 1 of open backlog item `61yor-giy46` (`.aw/records/backlog/open/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) by registering two optional Implementation Plan Document (IPD) metadata fields in the closed v2 metadata registry, schema validator, linter, and Command-Line Interface (CLI): `main_checkout` (`required`, paired with `attended: required`) for plans that must execute directly in the main checkout, and `local_inputs` (list of concrete repo-relative file paths) for plans that need gitignored main-checkout files staged into an isolated lane worktree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata registry, schema validation, and linter wiring

- [ ] E-01 Register `main_checkout` (`string`, `generic`) and `local_inputs` (`string list`, `generic`) in `agent_workflows/artifact_meta.py::FIELD_REGISTRY["ipd"]`, and add the corresponding constants, helpers, and validation rules in `agent_workflows/ipd_schema.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::FIELD_REGISTRY["ipd"]` accepts `main_checkout` and `local_inputs`. `agent_workflows/ipd_schema.py` defines `META_MAIN_CHECKOUT = "Main-Checkout"`, `MAIN_CHECKOUT_REQUIRED = "required"`, and `META_LOCAL_INPUTS = "Local-Inputs"`, includes both in `META_RECOGNIZED`, exposes `plan_requires_main_checkout`, `parse_local_inputs`, and `validate_local_input_path`, and validates both fields in `validate_metadata` (refusing any `Main-Checkout` value other than `"required"`, refusing `Main-Checkout: required` unless `Attended` is `"required"`, and refusing invalid `Local-Inputs` paths).
  - Execution state: pending

- [ ] E-02 Wire `("main_checkout", S.META_MAIN_CHECKOUT)` and `("local_inputs", S.META_LOCAL_INPUTS)` into `agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META` so `aw ipd lint` validates both v2 metadata-log fields and formats list-valued `local_inputs` consistently for `ipd_schema.validate_metadata`.
  - Depends on: E-01
  - Expected outcome: `aw ipd lint` reports `conforming` for plans with valid `main_checkout` (paired with `attended: required`) and valid `local_inputs`, and reports `IPD-M104` when `main_checkout` carries an invalid value, appears without `attended: required`, or `local_inputs` contains an invalid path.
  - Execution state: pending

### Task group 2: Authoring and setter CLI surface

- [ ] E-03 Support `--main-checkout` and `--local-inputs` in `agent_workflows/ipd_authoring.py::run_scaffold` (or the scaffold handler holding `raw_attended`) and `agent_workflows/status_set.py` (for both `aw ipd set` and `aw set`, including `-` to clear each field and `_effective` cross-field validation).
  - Depends on: E-01
  - Expected outcome: `aw ipd scaffold --attended required --main-checkout required --local-inputs "<p1>,<p2>" --apply` writes both fields into `.aw/records/meta/<id6>.jsonl`. `aw ipd set` and `aw set` accept `--main-checkout required|-` and `--local-inputs <paths>|-`, refuse fail-closed (exit 2 without writing) on invalid values, refuse setting `main_checkout: required` when the resulting `attended` value is not `required`, refuse clearing `--attended -` while `main_checkout: required` remains active unless `--main-checkout -` is passed in the same call, and refuse non-plan targets.
  - Execution state: pending

- [ ] E-04 Register `--main-checkout` and `--local-inputs` arguments on `ipd scaffold`, `ipd set`, and `set` in `agent_workflows/cli.py`, and add both flags to `legacy_flags` for those commands in `agent_workflows/command_surface.py`.
  - Depends on: E-03
  - Expected outcome: `aw ipd scaffold --help`, `aw ipd set --help`, and `aw set --help` list `--main-checkout` and `--local-inputs`; `tests/test_command_surface_declarations.py` and `tests/test_cli_dest_shadowing.py` pass with zero undeclared leaves, zero dest shadowing, and exact `legacy_flags` parity.
  - Execution state: pending

### Task group 3: Behavioral schema, lint, and CLI regression tests

- [ ] E-05 Update `FIELDS` in `tests/test_ipd_schema.py` for `Main-Checkout` and `Local-Inputs`, and add behavioral tests in `tests/test_ipd_schema.py` exercising `aw ipd scaffold`, `aw ipd set`, `aw set`, `aw ipd lint`, `aw check meta`, and `artifact_meta.read` across valid and refused cases.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, and `tests/test_attended_first_class_and_drain_fixes.py` pass, proving valid field persistence, clearing with `-`, `main_checkout` + `attended` pairing enforcement, and `local_inputs` path-safety refusals.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Closed v2 metadata registry (`agent_workflows/artifact_meta.py::FIELD_REGISTRY`)**: All `aw`-owned IPD metadata lives in `.aw/records/meta/<id6>.jsonl`. Unknown fields are rejected by `artifact_meta`, and new optional IPD fields follow the `attended` field pattern (`FieldDef("attended", "string", "generic")`) and `scope_paths` list pattern (`FieldDef("scope_paths", "string list", "generic")`).
- **Two-sided schema table guard (`tests/test_ipd_schema.py`)**: `tests/test_ipd_schema.py` asserts a strict bidirectional match between its `FIELDS` table and `agent_workflows/ipd_schema.py::META_RECOGNIZED`. Adding any field to `META_RECOGNIZED` requires a matching row in `tests/test_ipd_schema.py::FIELDS`.
- **Linter metadata-log projection (`agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META`)**: `ipd_lint` maps v2 metadata-log field keys (snake_case) to logical schema field names (Title-Case) through `_STATE_FIELD_TO_META` before running `ipd_schema.validate_metadata`.
- **Cross-field setter validation (`agent_workflows/status_set.py::_effective`)**: `status_set` builds pending `set`/`unset` events and exposes `_effective(field)` to inspect the post-mutation state before committing events to the log, enabling atomic cross-field checks (such as ensuring `main_checkout: required` never outlives `attended: required`).
- **CLI surface declarations (`agent_workflows/command_surface.py`)**: Every flag added to `ipd scaffold`, `ipd set`, or `set` in `agent_workflows/cli.py` must be registered in the corresponding `CommandDeclaration.legacy_flags` tuple in `agent_workflows/command_surface.py` and avoid parser destination collisions (`tests/test_cli_dest_shadowing.py`).
- **No code-pinning tests**: Tests must invoke real functions and CLI entry points and assert observable exit codes, JSONL metadata state, and lint diagnostics without `inspect`, `ast`, or source regex checks.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Metadata registry (`agent_workflows/artifact_meta.py::FIELD_REGISTRY`) | Registers `"attended"` (`string`, `generic`) and `"scope_paths"` (`string list`, `generic`), but has no field to declare main-checkout execution or gitignored main-checkout inputs. | Register `"main_checkout"` (`string`, `generic`) and `"local_inputs"` (`string list`, `generic`) under `FIELD_REGISTRY["ipd"]`. |
| Schema and linter (`agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`) | `META_RECOGNIZED` and `_STATE_FIELD_TO_META` recognize `Attended` only. There is no validation enforcing that main-checkout execution requires `attended: required` or that `local_inputs` entries are safe concrete repo-relative file paths. | Add `META_MAIN_CHECKOUT`, `MAIN_CHECKOUT_REQUIRED`, `META_LOCAL_INPUTS`, parsing/validation helpers, `validate_metadata` rules, and `_STATE_FIELD_TO_META` entries. |
| Authoring and setter CLI (`agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`) | Supports `--attended required` on `aw ipd scaffold` and `--attended required|-` on `aw ipd set` and `aw set`, with no flags for `main_checkout` or `local_inputs`. | Add `--main-checkout` and `--local-inputs` to `ipd scaffold`, `ipd set`, `set`, and `command_surface.py`, failing closed (exit 2) on invalid values or broken `main_checkout` + `attended` pairing. |
| Schema contract tests (`tests/test_ipd_schema.py`) | Enforces exact parity between `FIELDS` and `META_RECOGNIZED`, with no coverage for `main_checkout` or `local_inputs`. | Add `Main-Checkout` and `Local-Inputs` rows to `FIELDS` and add behavioral tests for scaffold, set/clear, lint, and meta checks. |

## Proposed changes (ordered, validatable)

### Metadata authoring and validation flow

The flowchart below shows how `main_checkout` and `local_inputs` pass through authoring, setter validation, metadata storage, and linting. The detailed items below and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["CLI: aw ipd scaffold / aw ipd set / aw set"] --> B["Parse --main-checkout and --local-inputs"]
    B --> C{"Valid main_checkout value?"}
    C -->|No| R["Refuse exit 2 without writing"]
    C -->|Yes| D{"main_checkout=required and effective attended=required?"}
    D -->|No| R
    D -->|Yes| E{"All local_inputs concrete repo-relative paths?"}
    E -->|No| R
    E -->|Yes| F["Write events to .aw/records/meta/<id6>.jsonl"]
    F --> G["aw ipd lint reads via _STATE_FIELD_TO_META"]
    G --> H["ipd_schema.validate_metadata checks rules"]
    H --> I["Conforming or IPD-M104 refusal"]
```

### Detailed changes

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Add `"main_checkout": FieldDef("main_checkout", "string", "generic")` and `"local_inputs": FieldDef("local_inputs", "string list", "generic")` to `FIELD_REGISTRY["ipd"]` adjacent to `"attended"`.
2. **`agent_workflows/ipd_schema.py` (`E-01`)**:
   - Add `META_MAIN_CHECKOUT = "Main-Checkout"`, `MAIN_CHECKOUT_REQUIRED = "required"`, and `META_LOCAL_INPUTS = "Local-Inputs"`.
   - Add `META_MAIN_CHECKOUT` and `META_LOCAL_INPUTS` to `META_RECOGNIZED` (optional fields; never added to `META_REQUIRED` so existing plans remain unaffected).
   - Add `plan_requires_main_checkout(text: str) -> bool` mirroring `plan_requires_attended`.
   - Add `validate_local_input_path(path: str) -> Optional[str]` (proposed) returning `None` when valid or a concise error string when invalid. Reject:
     - empty or whitespace-only strings;
     - strings containing NUL (`\x00`) or control characters;
     - absolute paths (starting with `/` or `\` or Windows drive prefix such as `C:`);
     - paths containing any `..` segment after normalizing `\` to `/`;
     - paths containing a `.git` segment;
     - glob metacharacters (`*`, `?`, `[`, `]`) because `local_inputs` must declare concrete files to stage deterministically.
   - Add `parse_local_inputs(raw: Any) -> Tuple[List[str], Optional[str]]` (proposed) that accepts a `list[str]` or comma-separated string, normalizes `\` to `/` and strips leading `./`, deduplicates while preserving order, validates every entry via `validate_local_input_path`, and returns `(paths, None)` or `([], error_message)`.
   - In `validate_metadata`:
     - If `META_MAIN_CHECKOUT` is present: accept only `"required"` (case-insensitive), else emit `MetaError(META_MAIN_CHECKOUT, "invalid value (only 'required' is accepted)")`. When `"required"`, verify `fields.get(META_ATTENDED)` is `"required"` (case-insensitive); otherwise emit `MetaError(META_MAIN_CHECKOUT, "Main-Checkout: required requires Attended: required")`.
     - If `META_LOCAL_INPUTS` is present: validate via `parse_local_inputs` and emit `MetaError(META_LOCAL_INPUTS, err)` on any invalid entry.
3. **`agent_workflows/ipd_lint.py` (`E-02`)**:
   - Add `("main_checkout", S.META_MAIN_CHECKOUT)` and `("local_inputs", S.META_LOCAL_INPUTS)` to `_STATE_FIELD_TO_META`.
   - Confirm how `_merge_log_metadata` / `_STATE_FIELD_TO_META` stringifies list-valued fields (as it already does for `scope_paths`) so list-valued `local_inputs` from `.aw/records/meta/<id6>.jsonl` reaches `ipd_schema.validate_metadata` cleanly without false positives.
4. **`agent_workflows/ipd_authoring.py` and `agent_workflows/status_set.py` (`E-03`)**:
   - In `ipd_authoring.py`: parse `--main-checkout` (accepting only `"required"`; refusing unless `--attended required` is also passed) and `--local-inputs` (parsing and validating via `ipd_schema.parse_local_inputs`), writing `"main_checkout"` and `"local_inputs"` (list of normalized repo-relative strings) into `fields` on `--apply`.
   - In `status_set.py`: mirror the existing `attended` handling in both early validation (`aw set`) and plan field mutation (`aw ipd set` / `aw set`):
     - `--main-checkout required` sets `main_checkout` to `"required"`; `--main-checkout -` unsets `main_checkout`; any other value fails closed with exit 2.
     - `--local-inputs <csv>` parses via `ipd_schema.parse_local_inputs` and sets `local_inputs` to the normalized list; `--local-inputs -` unsets `local_inputs`; invalid paths fail closed with exit 2.
     - Reject `--main-checkout` and `--local-inputs` on non-plan targets (exit 2), matching `--attended`.
     - After queuing `attended` and `main_checkout` events, check `_effective("main_checkout")` and `_effective("attended")`: if effective `main_checkout == "required"` and effective `attended != "required"`, refuse fail-closed (exit 2 without writing) naming both fields and the fix (`--attended required` or `--main-checkout -`).
5. **`agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`E-04`)**:
   - Add `--main-checkout` and `--local-inputs` arguments to `p_ipd_scaffold`, `p_ipd_set`, and `p_set` in `agent_workflows/cli.py` (using distinct destinations `main_checkout` and `local_inputs`).
   - Add `"--main-checkout"` and `"--local-inputs"` to `legacy_flags` for `ipd scaffold`, `ipd set`, and `set` in `agent_workflows/command_surface.py`.
6. **`tests/test_ipd_schema.py` (`E-05`)**:
   - Add rows for `("Main-Checkout", "META_MAIN_CHECKOUT", False, ...)` and `("Local-Inputs", "META_LOCAL_INPUTS", False, ...)` to `FIELDS`.
   - Add behavioral tests covering:
     - `aw ipd scaffold --attended required --main-checkout required --local-inputs ".aw/records/history.jsonl, .aw/state/durable/migrations/m0001/descriptions.jsonl" --apply` -> `artifact_meta.read` returns expected values, `aw ipd lint` conforms, `aw check meta` is clean.
     - `aw ipd scaffold --main-checkout required` without `--attended required` -> exit 2, writes nothing.
     - `aw ipd set` and `aw set` setting and clearing (`-`) both fields, refusing invalid values, refusing `--main-checkout required` on an unattended plan, refusing `--attended -` while `main_checkout: required` remains set, and succeeding when `--attended - --main-checkout -` are passed together.
     - `aw ipd scaffold` / `aw ipd set` / `aw ipd lint` refusing `local_inputs` entries that are absolute, use `..`, contain `.git`, or contain glob characters (`*`, `?`, `[`).

## Deferred / out of scope (with reason)

- Runner isolation decisions, `local_inputs` lane staging, `driver_written_lane_paths` manifest accounting, and `aw work begin` main-checkout / staging wiring: owned by child `32gob-zos43` (Order 02).
  - Carrier: 32gob-zos43
- Amending specification `41tav-mey84` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md`: owned by child `76dar-zut26` (Order 03) so Orders 01 and 02 run without triggering the spec-edit acknowledgement gate.
  - Carrier: 76dar-zut26

## Scope check

- Over-scope: none; edits are bounded to the IPD metadata registry, schema validator, linter, authoring/setter CLI, command surface declarations, and schema/CLI tests.
- Under-scope: none for schema, linting, and CLI registration. Runtime runner consumption is explicitly assigned to `32gob-zos43` and specification/documentation sync to `76dar-zut26`.

## Required tests / validation

Run and paste outputs from:
1. `python3 -m pytest tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_ipd_authoring.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_attended_first_class_and_drain_fixes.py`
2. `python3 -m pytest` (bare core suite)
3. `aw check meta` and `aw ipd lint --phase pre-transition 40yav-sod75`

## Spec / documentation sync

Deferred to child `76dar-zut26` (Order 03), which updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md` once both schema (`40yav-sod75`) and runtime (`32gob-zos43`) land.

## Open questions

None. Design choice grounded in repository evidence: keeping ordinary `attended: required` plans isolated by default preserves `DECISIONS.md` D176 (interactive sessions run in their own lane worktree; `attended: required` means "needs answers from a person while it runs", not "must run in the main checkout") and `GEMINI.md` Rule 1 (keep `main` clean for concurrent runner validations), while explicit `main_checkout: required` (gated on `attended: required`) and `local_inputs` address both observed incidents in backlog `61yor-giy46` (`45mih-hop53` main-checkout cutover and `66zar-wuj71` gitignored main-checkout inputs).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/artifact_meta.py agent_workflows/ipd_schema.py` hunks showing `FIELD_REGISTRY["ipd"]` registrations, `META_MAIN_CHECKOUT`, `META_LOCAL_INPUTS`, `plan_requires_main_checkout`, `parse_local_inputs`, `validate_local_input_path`, and `validate_metadata` rules, plus the passing `tests/test_ipd_schema.py` test output naming the new schema validation tests.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/ipd_lint.py` hunk updating `_STATE_FIELD_TO_META` and the passing pytest output for `tests/test_ipd_lint.py` and the `aw ipd lint` behavioral checks in `tests/test_ipd_schema.py` covering conforming `main_checkout`/`local_inputs` plans and `IPD-M104` refusals.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/ipd_authoring.py agent_workflows/status_set.py` hunks and the passing pytest output for `tests/test_ipd_authoring.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and the new `aw ipd scaffold`, `aw ipd set`, and `aw set` tests in `tests/test_ipd_schema.py` proving set, clear (`-`), and fail-closed exit-2 refusals (including clearing `--attended -` while `main_checkout: required` is active).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the `git diff -- agent_workflows/cli.py agent_workflows/command_surface.py` hunks, the `aw ipd scaffold --help` / `aw ipd set --help` / `aw set --help` lines showing `--main-checkout` and `--local-inputs`, and the passing pytest output for `tests/test_command_surface_declarations.py` and `tests/test_cli_dest_shadowing.py`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste the passing pytest output naming every new behavioral test in `tests/test_ipd_schema.py`, the bare `python3 -m pytest` pass summary line, and `aw check meta` exit 0 output.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/40yav-sod75.jsonl`). Item dependencies: none. Open questions: none.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/40yav-sod75.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_ipd_schema.py`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-05`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 40yav-sod75 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 40yav-sod75 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).
