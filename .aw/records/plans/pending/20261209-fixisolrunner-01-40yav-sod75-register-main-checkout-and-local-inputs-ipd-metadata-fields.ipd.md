---
id: 40yav-sod75
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/40yav-sod75.jsonl; use `aw show 40yav-sod75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Register main_checkout and local_inputs IPD metadata fields, lint rules, and authoring CLI flags

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement part 1 of graduated backlog item `61yor-giy46` (`.aw/records/backlog/graduated/20261130-fixisolrunner-01-61yor-giy46-runner-attended-plans-isolated-worktree-missing-st.backlog.md`) by registering two optional Implementation Plan Document (IPD) metadata fields in the closed v2 metadata registry, schema validator, linter, and Command-Line Interface (CLI): `main_checkout` (`required`, paired with `attended: required`) for plans that must execute directly in the main checkout, and `local_inputs` (list of concrete repo-relative file paths) for plans that need gitignored main-checkout files staged into an isolated lane worktree.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Metadata registry, schema validation, and linter wiring

- [x] E-01 Register `main_checkout` (`string`, `generic`) and `local_inputs` (`string list`, `generic`) in `agent_workflows/artifact_meta.py::REGISTRY["ipd"]`, and add the corresponding constants, helpers, and validation rules in `agent_workflows/ipd_schema.py`.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_meta.py::REGISTRY["ipd"]` accepts `main_checkout` and `local_inputs`. `agent_workflows/ipd_schema.py` defines `META_MAIN_CHECKOUT = "Main-Checkout"`, `MAIN_CHECKOUT_REQUIRED = "required"`, and `META_LOCAL_INPUTS = "Local-Inputs"`, includes both in `META_RECOGNIZED`, exposes `plan_requires_main_checkout`, `parse_local_inputs`, and `validate_local_input_path`, and validates both fields in `agent_workflows/ipd_schema.py::validate_metadata` (refusing any `Main-Checkout` value other than `"required"`, refusing `Main-Checkout: required` unless `Attended` is `"required"`, and refusing empty or unsafe `Local-Inputs` paths including directories, `.` segments, `..`, case-insensitive `.git`, absolute or `^[A-Za-z]:` paths, control characters, and globs).
  - Execution state: performed

- [x] E-02 Wire `("main_checkout", S.META_MAIN_CHECKOUT)` and `("local_inputs", S.META_LOCAL_INPUTS)` into `agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META` so `aw ipd lint` projects both v2 metadata-log fields via `agent_workflows/ipd_lint.py::_overlay_state_into_meta_fields` and `_format_state_meta_value` for `agent_workflows/ipd_schema.py::validate_metadata`.
  - Depends on: E-01
  - Expected outcome: `aw ipd lint` reports `conforming` for plans with valid `main_checkout` (paired with `attended: required`) and valid `local_inputs`, and reports `IPD-M104` when `main_checkout` carries an invalid value, appears without `attended: required`, or `local_inputs` is empty or contains an invalid path.
  - Execution state: performed

### Task group 2: Authoring and setter CLI surface

- [x] E-03 Support `--main-checkout` and `--local-inputs` in `agent_workflows/ipd_authoring.py::run_scaffold` and `agent_workflows/status_set.py` (for both `aw ipd set` and `aw set`, including `-` to clear each field, status-omitted single-selector updates, output-safety checks, `_RETRY_FLAG_ALLOWLIST`, preflight cross-field pairing refusal, and `_prepare_status_change` defense-in-depth validation).
  - Depends on: E-01
  - Expected outcome: `aw ipd scaffold --attended required --main-checkout required --local-inputs "<p1>,<p2>" --apply` writes both fields into `.aw/records/meta/<id6>.jsonl`, and invalid `--main-checkout`, unpaired `--main-checkout required`, or invalid `--local-inputs` fails closed (exit 2) on both preview and `--apply`. `aw ipd set` and `aw set` accept `--main-checkout required|-` and `--local-inputs <paths>|-` (including status-omitted single-selector invocations), refuse fail-closed (exit 2 before writing any record across human, `--json`, and `--agent` modes) on invalid values, refuse setting `main_checkout: required` when the resulting `attended` value is not `required`, refuse clearing `--attended -` while `main_checkout: required` remains active unless `--main-checkout -` is passed in the same call, and refuse non-plan targets.
  - Execution state: performed

- [x] E-04 Register `--main-checkout` and `--local-inputs` arguments on `p_ipd_scaffold`, `p_ipd_set`, and `p_set` in `agent_workflows/cli.py`, and add both flags to `legacy_flags` for `ipd scaffold`, `ipd set`, and `set` in `agent_workflows/command_surface.py`.
  - Depends on: E-03
  - Expected outcome: `aw ipd scaffold --help`, `aw ipd set --help`, and `aw set --help` list `--main-checkout` and `--local-inputs`; `agent_workflows/command_surface.py::get_declaration` includes both flags in `legacy_flags` for `ipd scaffold`, `ipd set`, and `set`; and `tests/test_command_surface_declarations.py` and `tests/test_cli_dest_shadowing.py` pass with zero undeclared leaves, zero unreachable declarations, and zero dest shadowing.
  - Execution state: performed

### Task group 3: Behavioral schema, lint, and CLI regression tests

- [x] E-05 Update `FIELDS` in `tests/test_ipd_schema.py` for `Main-Checkout` and `Local-Inputs`, and add behavioral tests in `tests/test_ipd_schema.py` exercising `aw ipd scaffold`, `aw ipd set`, `aw set`, `aw ipd lint`, `aw check meta`, `agent_workflows/command_surface.py::get_declaration`, and `agent_workflows/artifact_meta.py::read` across valid and refused cases.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_ipd_schema.py`, `tests/test_ipd_lint.py`, `tests/test_ipd_authoring.py`, `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, and `tests/test_attended_first_class_and_drain_fixes.py` pass, proving valid field persistence, status-omitted single-selector updates, clearing with `-`, atomic exit-2 `main_checkout` + `attended` pairing enforcement, non-plan target refusal, `command_surface` `legacy_flags` coverage, and `local_inputs` path-safety refusals.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Closed v2 metadata registry (`agent_workflows/artifact_meta.py::REGISTRY`)**: All `aw`-owned IPD metadata lives in `.aw/records/meta/<id6>.jsonl`. Unknown fields are rejected by `agent_workflows/artifact_meta.py`, and new optional IPD fields follow the `attended` field pattern (`FieldDef("attended", "string", "generic")`) and `scope_paths` list pattern (`FieldDef("scope_paths", "string list", "generic")`).
- **Two-sided schema table guard (`tests/test_ipd_schema.py`)**: `tests/test_ipd_schema.py` asserts a strict bidirectional match between its `FIELDS` table and `agent_workflows/ipd_schema.py::META_RECOGNIZED`. Adding any field to `META_RECOGNIZED` requires a matching row in `tests/test_ipd_schema.py::FIELDS`.
- **Linter metadata-log projection (`agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META`)**: `agent_workflows/ipd_lint.py::_overlay_state_into_meta_fields` maps v2 metadata-log field keys (snake_case) to logical schema field names (Title-Case) through `_STATE_FIELD_TO_META` and `_format_state_meta_value` (which joins `list` values with `", "`) before running `agent_workflows/ipd_schema.py::validate_metadata`.
- **Setter preflight refusal and atomic batch safety (`agent_workflows/status_set.py::run_set_command`, `_prepare_status_change`)**: `run_set_command`'s apply loop (`apply_status_change`) does not catch `ValueError`, so cross-field refusals (such as rejecting `main_checkout: required` without `attended: required`) must run in the preflight refusal pass before any record is written, returning exit 2 cleanly across human, `--json`, and `--agent` outputs; `_prepare_status_change` mirrors the check with `_effective(field)` as defense-in-depth for direct Python callers. Status-omitted single-selector updates (`aw ipd set --attended required <id6>`) run through the early fast-path in `run_set_command`.
- **CLI surface declarations (`agent_workflows/command_surface.py`)**: Register `--main-checkout` and `--local-inputs` in `CommandDeclaration.legacy_flags` for `ipd scaffold`, `ipd set`, and `set`, keep parser declarations reachable (`tests/test_command_surface_declarations.py`), and avoid parser destination collisions (`tests/test_cli_dest_shadowing.py`).
- **No code-pinning tests**: Tests must invoke real functions and CLI entry points and assert observable exit codes, JSONL metadata state, and lint diagnostics without `inspect`, `ast`, or source regex checks.

## Findings

| Area | Verified current state | Required change |
|---|---|---|
| Metadata registry (`agent_workflows/artifact_meta.py::REGISTRY`) | Registers `"attended"` (`string`, `generic`) and `"scope_paths"` (`string list`, `generic`), but has no field to declare main-checkout execution or gitignored main-checkout inputs. | Register `"main_checkout"` (`string`, `generic`) and `"local_inputs"` (`string list`, `generic`) under `REGISTRY["ipd"]`. |
| Schema and linter (`agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`) | `META_RECOGNIZED` and `_STATE_FIELD_TO_META` recognize `Attended` only. There is no validation enforcing that main-checkout execution requires `attended: required` or that `local_inputs` entries are non-empty, safe, concrete repo-relative file paths. | Add `META_MAIN_CHECKOUT`, `MAIN_CHECKOUT_REQUIRED`, `META_LOCAL_INPUTS`, parsing/validation helpers, `validate_metadata` rules, and `_STATE_FIELD_TO_META` entries. |
| Authoring and setter CLI (`agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`) | Supports `--attended required` on `aw ipd scaffold` and `--attended required|-` on `aw ipd set` and `aw set` (including status-omitted single-selector updates and `_RETRY_FLAG_ALLOWLIST`), with no flags for `main_checkout` or `local_inputs`. | Add `--main-checkout` and `--local-inputs` to `ipd scaffold`, `ipd set`, `set`, and `command_surface.py`, failing closed (exit 2 before writing any record) on invalid values, non-plan targets, or broken `main_checkout` + `attended` pairing. |
| Schema contract tests (`tests/test_ipd_schema.py`) | Enforces exact parity between `FIELDS` and `META_RECOGNIZED`, with no coverage for `main_checkout` or `local_inputs`. | Add `Main-Checkout` and `Local-Inputs` rows to `FIELDS` and add behavioral tests for scaffold, set/clear, status-omitted updates, lint, command-surface declarations, and meta checks. |

## Proposed changes (ordered, validatable)

### Metadata authoring and validation flow

The flowchart below shows how `main_checkout` and `local_inputs` pass through authoring, setter validation, metadata storage, and linting. The detailed items below and `E-01` through `E-05` are normative.

```mermaid
flowchart TD
    A["CLI: aw ipd scaffold / aw ipd set / aw set"] --> B["Parse --main-checkout and --local-inputs"]
    B --> C{"--main-checkout omitted, '-', or 'required'?"}
    C -->|No| R["Refuse exit 2 without writing"]
    C -->|Yes| D{"If effective main_checkout=required, is effective attended=required?"}
    D -->|No| R
    D -->|Yes| E{"--local-inputs omitted, '-', or valid concrete repo-relative file paths?"}
    E -->|No| R
    E -->|Yes| F["Write events to .aw/records/meta/<id6>.jsonl"]
    F --> G["aw ipd lint projects via _STATE_FIELD_TO_META"]
    G --> H["ipd_schema.validate_metadata checks rules"]
    H --> I["Conforming or IPD-M104 refusal"]
```

### Detailed changes

1. **`agent_workflows/artifact_meta.py` (`E-01`)**:
   - Add `"main_checkout": FieldDef("main_checkout", "string", "generic")` and `"local_inputs": FieldDef("local_inputs", "string list", "generic")` to `agent_workflows/artifact_meta.py::REGISTRY["ipd"]` adjacent to `"attended"`.
2. **`agent_workflows/ipd_schema.py` (`E-01`)**:
   - Add `META_MAIN_CHECKOUT = "Main-Checkout"`, `MAIN_CHECKOUT_REQUIRED = "required"`, and `META_LOCAL_INPUTS = "Local-Inputs"`.
   - Add `META_MAIN_CHECKOUT` and `META_LOCAL_INPUTS` to `META_RECOGNIZED` (optional fields; never added to `META_REQUIRED` so existing plans remain unaffected).
   - Add `plan_requires_main_checkout(text: str) -> bool` (proposed) mirroring `agent_workflows/ipd_schema.py::plan_requires_attended` (reading `state.fields.get("main_checkout")` through `agent_workflows/artifact_meta.py::read_text`, which automatically maps legacy `- Main-Checkout:` bullets to `"main_checkout"`).
   - Add `validate_local_input_path(path: str) -> Optional[str]` (proposed) returning `None` when valid or a concise error string when invalid. Reject:
     - empty or whitespace-only strings;
     - strings containing NUL (`\x00`) or control characters (`ord(ch) < 32` or `ord(ch) == 127`);
     - absolute paths (starting with `/` or `\`) or any Windows drive prefix (`^[A-Za-z]:`, catching both `C:\foo` and drive-relative `C:foo`);
     - trailing path separators (`/` or `\`) because `local_inputs` must name concrete files, not directories;
     - paths equal to `.` or `./`, empty segments (`//`), or any `.` or `..` segment remaining after normalizing `\` to `/` and stripping repeated leading `./`;
     - any segment matching `.git` case-insensitively (`seg.lower() == ".git"`);
     - glob metacharacters (`*`, `?`, `[`, `]`) because `local_inputs` must declare concrete files to stage deterministically.
   - Add `parse_local_inputs(raw: Any) -> Tuple[List[str], Optional[str]]` (proposed) that accepts a non-empty `list[str]` (rejecting non-string elements and empty lists) or non-empty comma-separated string (rejecting empty or comma-only strings), strips surrounding whitespace per entry, validates every entry via `validate_local_input_path`, normalizes `\` to `/` and strips repeated leading `./`, deduplicates while preserving order, and returns `(paths, None)` or `([], error_message)`.
   - In `agent_workflows/ipd_schema.py::validate_metadata`:
     - If `META_MAIN_CHECKOUT` is present: accept only `"required"` (case-insensitive), else emit `MetaError(META_MAIN_CHECKOUT, "invalid value (only 'required' is accepted)")`. When `"required"`, verify `fields.get(META_ATTENDED)` is `"required"` (case-insensitive); otherwise emit `MetaError(META_MAIN_CHECKOUT, "Main-Checkout: required requires Attended: required")`.
     - If `META_LOCAL_INPUTS` is present: validate via `parse_local_inputs` (including rejecting an empty string projected from an empty list `[]`) and emit `MetaError(META_LOCAL_INPUTS, err)` on any invalid entry.
3. **`agent_workflows/ipd_lint.py` (`E-02`)**:
   - Add `("main_checkout", S.META_MAIN_CHECKOUT)` and `("local_inputs", S.META_LOCAL_INPUTS)` to `agent_workflows/ipd_lint.py::_STATE_FIELD_TO_META`.
   - Rely on `agent_workflows/ipd_lint.py::_overlay_state_into_meta_fields` and `_format_state_meta_value` (which joins `list` values with `", "`) so list-valued `local_inputs` from `.aw/records/meta/<id6>.jsonl` reaches `agent_workflows/ipd_schema.py::validate_metadata` cleanly (and an empty list `[]` projects to `""`, triggering `IPD-M104` rather than passing silently).
4. **`agent_workflows/ipd_authoring.py` and `agent_workflows/status_set.py` (`E-03`)**:
   - In `agent_workflows/ipd_authoring.py::run_scaffold`: before preview or `--apply`, parse `--main-checkout` (accepting only `"required"`; refusing exit 2 via `_refuse_scaffold` unless `--attended required` is also passed) and `--local-inputs` (parsing and validating via `agent_workflows/ipd_schema.py::parse_local_inputs`, refusing exit 2 on error), then write `"main_checkout"` and `"local_inputs"` (list of normalized repo-relative strings) into `fields` on `--apply`.
   - In `agent_workflows/status_set.py`: mirror and extend the existing `attended` handling across `run_set_command`, `_prepare_status_change`, and `_RETRY_FLAG_ALLOWLIST`:
     - In the output-safety loop (`_refuse_unsafe_descriptive`): check `--main-checkout` with `bound_length=True` and `--local-inputs` with `bound_length=False` (line-integrity mode, rejecting `\n`, `\r`, and control characters without rejecting valid multi-path lists exceeding `MAX_DESCRIPTIVE_LEN`).
     - In early CLI validation: `--main-checkout` accepts `"required"` or `"-"`, else exit 2; `--local-inputs` accepts `"-"` or a valid comma-separated list validated via `parse_local_inputs`, else exit 2.
     - Extend the status-omitted single-selector fast-path in `run_set_command` (which currently checks only `args.attended`) to trigger when any of `--attended`, `--main-checkout`, or `--local-inputs` is provided with a single selector, validating all supplied flags and refusing non-plan targets (exit 2) before delegating to the same-status path.
     - In `run_set_command` non-plan target rejection: reject `--main-checkout` and `--local-inputs` on non-plan targets (exit 2 across human, `--json`, and `--agent` modes), matching `--attended`.
     - In `run_set_command`'s preflight check (before the apply loop touches disk): for each matched plan, compute effective `attended` and `main_checkout` from current state plus `--attended` / `--main-checkout` overrides; if effective `main_checkout == "required"` and effective `attended != "required"`, refuse fail-closed (exit 2 without mutating any record in the batch, rendered cleanly for human, `--json`, and `--agent`) naming both fields and the fix (`--attended required` or `--main-checkout -`).
     - In `_prepare_status_change`: set or unset (`-`) `main_checkout` and `local_inputs` (storing the normalized `list[str]` for `local_inputs`), and repeat the `_effective("main_checkout") == "required"` + `_effective("attended") != "required"` check raising `ValueError` as defense-in-depth for direct Python callers.
     - Add `("main_checkout", "--main-checkout", True)` and `("local_inputs", "--local-inputs", True)` to `_RETRY_FLAG_ALLOWLIST`.
5. **`agent_workflows/cli.py` and `agent_workflows/command_surface.py` (`E-04`)**:
   - Add `--main-checkout` and `--local-inputs` arguments to `p_ipd_scaffold`, `p_ipd_set`, and `p_set` in `agent_workflows/cli.py` (using distinct destinations `main_checkout` and `local_inputs`).
   - Add `"--main-checkout"` and `"--local-inputs"` to `legacy_flags` for `ipd scaffold`, `ipd set`, and `set` in `agent_workflows/command_surface.py`.
6. **`tests/test_ipd_schema.py` (`E-05`)**:
   - Add rows for `("Main-Checkout", "META_MAIN_CHECKOUT", False, ...)` and `("Local-Inputs", "META_LOCAL_INPUTS", False, ...)` to `FIELDS`.
   - Add behavioral tests covering:
     - `aw ipd scaffold --attended required --main-checkout required --local-inputs ".aw/records/history.jsonl, .aw/state/durable/migrations/m0001/descriptions.jsonl" --apply` -> `artifact_meta.read` returns expected values, `aw ipd lint` conforms, `aw check meta` is clean.
     - `aw ipd scaffold --main-checkout required` without `--attended required` (both preview and `--apply`) -> exit 2, writes nothing.
     - `aw ipd set` and `aw set` setting and clearing (`-`) both fields (including status-omitted single-selector invocations `aw ipd set --main-checkout required <id6>` and `aw ipd set --local-inputs <path> <id6>`), refusing invalid values, refusing non-plan targets (exit 2), refusing `--main-checkout required` on an unattended plan (exit 2 without writing), refusing `--attended -` while `main_checkout: required` remains set (exit 2 without writing), and succeeding when `--attended - --main-checkout -` are passed together.
     - `aw ipd scaffold` / `aw ipd set` / `aw ipd lint` refusing `local_inputs` entries that are empty, directories (trailing `/`), `.` or `./` or interior `.`, absolute or Windows drive-prefixed (`C:foo`, `C:\foo`), use `..`, contain `.git` or `.GIT`, contain control characters, or contain glob characters (`*`, `?`, `[`).
     - `agent_workflows/command_surface.py::get_declaration` listing `--main-checkout` and `--local-inputs` in `legacy_flags` for `ipd scaffold`, `ipd set`, and `set`.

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
3. `aw check meta` and `aw ipd lint --phase pre-transition .aw/records/plans/pending/20261209-fixisolrunner-01-40yav-sod75-register-main-checkout-and-local-inputs-ipd-metadata-fields.ipd.md`

## Spec / documentation sync

Deferred to child `76dar-zut26` (Order 03), which updates `.aw/records/specs/implemented/20260802-ipdstructlint-01-41tav-mey84-ipd-structure-and-linting.spec.md` Section 4.4, `DECISIONS.md` D176, and `.aw/records/plans/README.md` once both schema (`40yav-sod75`) and runtime (`32gob-zos43`) land.

## Open questions

None. Design choice grounded in repository evidence: keeping ordinary `attended: required` plans isolated by default preserves `DECISIONS.md` D176 (interactive sessions run in their own lane worktree; `attended: required` means "needs answers from a person while it runs", not "must run in the main checkout") and `GEMINI.md` Rule 1 (keep `main` clean for concurrent runner validations), while explicit `main_checkout: required` (gated on `attended: required`) and `local_inputs` address both observed incidents in backlog `61yor-giy46` (`45mih-hop53` main-checkout cutover and `66zar-wuj71` gitignored main-checkout inputs).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- agent_workflows/artifact_meta.py agent_workflows/ipd_schema.py` hunks showing `REGISTRY["ipd"]` registrations, `META_MAIN_CHECKOUT`, `META_LOCAL_INPUTS`, `plan_requires_main_checkout`, `parse_local_inputs`, `validate_local_input_path`, and `validate_metadata` rules, plus passing `tests/test_ipd_schema.py` pytest output proving `Main-Checkout` / `Local-Inputs` vocabulary registration, `Main-Checkout: required` pairing with `Attended: required`, and `Local-Inputs` path-safety refusals (directories, `.`, `..`, case-insensitive `.git`, absolute/`^[A-Za-z]:`, control chars, globs, empty values).
  - Observed evidence:
    `git diff -- agent_workflows/artifact_meta.py agent_workflows/ipd_schema.py` (key hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/artifact_meta.py b/agent_workflows/artifact_meta.py
    @@ -302,6 +302,8 @@ REGISTRY: Dict[str, Dict[str, FieldDef]] = {
             "attended": FieldDef("attended", "string", "generic"),
    +        "main_checkout": FieldDef("main_checkout", "string", "generic"),
    +        "local_inputs": FieldDef("local_inputs", "string list", "generic"),

    diff --git a/agent_workflows/ipd_schema.py b/agent_workflows/ipd_schema.py
    @@ -388,6 +388,18 @@ META_SCOPE_EXCEEDED = "Scope-Exceeded"
     META_ATTENDED = "Attended"
     ATTENDED_REQUIRED = "required"
    +META_MAIN_CHECKOUT = "Main-Checkout"
    +MAIN_CHECKOUT_REQUIRED = "required"
    +META_LOCAL_INPUTS = "Local-Inputs"
    +_LOCAL_INPUT_DRIVE_RE = re.compile(r"^[A-Za-z]:")
    +_LOCAL_INPUT_GLOB_CHARS = ("*", "?", "[", "]")
    @@ -424,6 +436,8 @@ META_RECOGNIZED: FrozenSet[str] = frozenset(
             META_ATTENDED,
    +        META_MAIN_CHECKOUT,
    +        META_LOCAL_INPUTS,
             META_REVIEW_DEPTH,
    +def plan_requires_main_checkout(text: str) -> bool: ...
    +def validate_local_input_path(path: str) -> Optional[str]: ...
    +def parse_local_inputs(raw: Any) -> Tuple[List[str], Optional[str]]: ...
    # validate_metadata: refuses Main-Checkout != "required", refuses Main-Checkout: required without Attended: required, and validates Local-Inputs via parse_local_inputs.
    ```
    `python3 -m pytest tests/test_ipd_schema.py` (exit 0):
    ```text
    ............................                                             [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    28 passed in 2.19s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the `git diff -- agent_workflows/ipd_lint.py` hunk updating `_STATE_FIELD_TO_META` and passing pytest output for `tests/test_ipd_lint.py` and the `aw ipd lint` behavioral checks in `tests/test_ipd_schema.py` proving `_overlay_state_into_meta_fields` / `_format_state_meta_value` project v2 log fields so valid `main_checkout` / `local_inputs` plans conform and invalid or empty values emit `IPD-M104`.
  - Observed evidence:
    `git diff -- agent_workflows/ipd_lint.py` (exit 0):
    ```diff
    diff --git a/agent_workflows/ipd_lint.py b/agent_workflows/ipd_lint.py
    index 0c6992a6d..ad465082a 100644
    --- a/agent_workflows/ipd_lint.py
    +++ b/agent_workflows/ipd_lint.py
    @@ -566,6 +566,8 @@ _STATE_FIELD_TO_META: Tuple[Tuple[str, str], ...] = (
         ("coverage_fingerprint", S.META_COVERAGE_FINGERPRINT),
         ("coverage_checked", S.META_COVERAGE_CHECKED),
         ("attended", S.META_ATTENDED),
    +    ("main_checkout", S.META_MAIN_CHECKOUT),
    +    ("local_inputs", S.META_LOCAL_INPUTS),
         ("review_depth", S.META_REVIEW_DEPTH),
         ("short_description", S.META_SHORT_DESCRIPTION),
     )
    ```
    `python3 -m pytest tests/test_ipd_lint.py tests/test_ipd_schema.py -k "MainCheckoutAndLocalInputsTests or test_ipd_lint"` (exit 0):
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    85 passed in 3.06s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- agent_workflows/ipd_authoring.py agent_workflows/status_set.py` hunks and passing pytest output for `tests/test_ipd_authoring.py`, `tests/test_attended_first_class_and_drain_fixes.py`, and the `aw ipd scaffold`, `aw ipd set`, and `aw set` tests in `tests/test_ipd_schema.py` proving set, status-omitted single-selector updates, clear (`-`), non-plan exit-2 refusal, and atomic preflight exit-2 refusals without writing (including unpaired `--main-checkout required` and clearing `--attended -` while `main_checkout: required` is active).
  - Observed evidence:
    `git diff -- agent_workflows/ipd_authoring.py agent_workflows/status_set.py` (key hunks, exit 0):
    ```diff
    diff --git a/agent_workflows/ipd_authoring.py b/agent_workflows/ipd_authoring.py
    @@ -613,6 +613,50 @@ def run_scaffold(args: argparse.Namespace) -> int:
    +    raw_main_checkout = getattr(args, "main_checkout", None)
    +    # validates unsafe descriptive, requires 'required' and --attended required, else _refuse_scaffold (exit 2)
    +    raw_local_inputs = getattr(args, "local_inputs", None)
    +    # validates unsafe descriptive (bound_length=False) and S.parse_local_inputs, else _refuse_scaffold (exit 2)
    @@ -642,6 +686,10 @@ def run_scaffold(args: argparse.Namespace) -> int:
    +    if main_checkout_value:
    +        fields["main_checkout"] = main_checkout_value
    +    if local_inputs_value:
    +        fields["local_inputs"] = local_inputs_value

    diff --git a/agent_workflows/status_set.py b/agent_workflows/status_set.py
    @@ -1836,6 +1836,10 @@ def _record_state(
    +    if rec.record_type == "plans":
    +        for field in ("attended", "main_checkout"):
    +            raw = field_map.get(field)
    +            state[field] = raw if isinstance(raw, str) and raw.strip() else None
    # _prepare_status_change: handles main_checkout ('required'|'-') and local_inputs (parsed list|'-') plus _effective pairing ValueError defense-in-depth.
    # _RETRY_FLAG_ALLOWLIST: adds ("main_checkout", "--main-checkout", True) and ("local_inputs", "--local-inputs", True).
    # run_set_command: extends status-omitted single-selector path, output-safety loop, non-plan target refusal, and atomic preflight _check_main_checkout_pairing returning exit 2 cleanly for human, --json, and --agent.
    ```
    `python3 -m pytest tests/test_ipd_authoring.py tests/test_attended_first_class_and_drain_fixes.py` (exit 0):
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    39 passed in 3.21s
    ```
    Combined targeted suite including `tests/test_ipd_schema.py` (`MainCheckoutAndLocalInputsTests`): `154 passed in 4.52s` (exit 0).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the `git diff -- agent_workflows/cli.py agent_workflows/command_surface.py` hunks, the `aw ipd scaffold --help` / `aw ipd set --help` / `aw set --help` lines showing `--main-checkout` and `--local-inputs`, and passing pytest output for `tests/test_command_surface_declarations.py`, `tests/test_cli_dest_shadowing.py`, and the `command_surface.get_declaration` parity check in `tests/test_ipd_schema.py`.
  - Observed evidence:
    `git diff -- agent_workflows/cli.py agent_workflows/command_surface.py` (exit 0):
    ```diff
    diff --git a/agent_workflows/cli.py b/agent_workflows/cli.py
    @@ -2830,6 +2830,18 @@ def _build_parser_impl(...)
    +    p_ipd_scaffold.add_argument("--main-checkout", dest="main_checkout", default=None, ...)
    +    p_ipd_scaffold.add_argument("--local-inputs", dest="local_inputs", default=None, ...)
    @@ -3065,6 +3077,20 @@ def _build_parser_impl(...)
    +    p_ipd_set.add_argument("--main-checkout", dest="main_checkout", default=None, ...)
    +    p_ipd_set.add_argument("--local-inputs", dest="local_inputs", default=None, ...)
    @@ -7093,6 +7119,20 @@ def _build_parser_impl(...)
    +    p_set.add_argument("--main-checkout", dest="main_checkout", default=None, ...)
    +    p_set.add_argument("--local-inputs", dest="local_inputs", default=None, ...)

    diff --git a/agent_workflows/command_surface.py b/agent_workflows/command_surface.py
    @@ -851,6 +851,8 @@ COMMAND_INVENTORY (set):
    +            "--main-checkout",
    +            "--local-inputs",
    @@ -1208,6 +1210,8 @@ COMMAND_INVENTORY (ipd scaffold):
    +            "--main-checkout",
    +            "--local-inputs",
    @@ -1300,6 +1304,8 @@ COMMAND_INVENTORY (ipd set):
    +            "--main-checkout",
    +            "--local-inputs",
    ```
    `aw ipd scaffold --help`, `aw ipd set --help`, and `aw set --help` (exit 0):
    ```text
    ipd scaffold:
      --main-checkout MAIN_CHECKOUT
                            Mark a plan as requiring execution directly in the
                            main checkout ('required'; requires --attended
                            required).
      --local-inputs LOCAL_INPUTS
                            Comma-separated repo-relative file paths from the main
                            checkout to stage into an isolated lane worktree.
    ipd set:
      --main-checkout MAIN_CHECKOUT
                            Mark a plan as requiring main-checkout execution
                            ('required'; requires attended: required) or clear it
                            ('-'). Persists on a no-op transition; status may be
                            omitted for a single selector.
      --local-inputs LOCAL_INPUTS
                            Set comma-separated repo-relative main-checkout file
                            paths to stage into an isolated lane, or clear with
                            '-'. Persists on a no-op transition; status may be
                            omitted for a single selector.
    set:
      --main-checkout MAIN_CHECKOUT
                            Mark a plan as requiring main-checkout execution
                            ('required'; requires attended: required) or clear it
                            ('-'). Plans only; persists on a no-op transition.
      --local-inputs LOCAL_INPUTS
                            Set comma-separated repo-relative main-checkout file
                            paths to stage into an isolated lane, or clear with
                            '-'. Plans only; persists on a no-op transition.
    ```
    `python3 -m pytest tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py` (exit 0):
    ```text
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    5 passed in 2.92s
    ```
    `tests/test_ipd_schema.py` also verifies `command_surface.get_declaration` for `ipd scaffold`, `ipd set`, and `set` (`28 passed in 2.19s`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste the passing pytest output for `tests/test_ipd_schema.py` proving all registered schema, lint, scaffold, setter, command-surface, and path-safety behaviors, the bare `python3 -m pytest` pass summary line, and `aw check meta` exit 0 output.
  - Observed evidence:
    - Targeted suite (`python3 -m pytest tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_ipd_authoring.py tests/test_command_surface_declarations.py tests/test_cli_dest_shadowing.py tests/test_attended_first_class_and_drain_fixes.py`, exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      154 passed in 4.52s
      ```
    - `python3 -m pytest tests/test_ipd_schema.py` (exit 0): `28 passed in 2.19s`.
    - Core test suite via `aw suite` (exit 0):
      ```text
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4459 passed, 1 skipped, 11 warnings in 90.78s (0:01:30)
      ```
    - `aw check meta` (exit 0):
      ```text
      0 metadata drift findings across 3936 record(s)
      ```
    - `mypy` on all 7 modified source modules (exit 0): `Success: no issues found in 7 source files`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/40yav-sod75.jsonl`). Item dependencies: none. Open questions: none.

Work in an isolated git worktree, never directly on `main`. Scope fence (declared in `.aw/records/meta/40yav-sod75.jsonl`): `agent_workflows/artifact_meta.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, `agent_workflows/command_surface.py`, `tests/test_ipd_schema.py`, plus this plan file. Justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`.

Honesty: paste actual command outputs into `V-01` through `V-05`; never claim a test or check passed without running it.

Commits: commit only scoped changes through `aw commit 40yav-sod75 -- <paths>`; never push, never tag.

Lifecycle: in a managed runner lane, leave the plan in `pending/` after every `V-*` reads `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, so the runner executes `aw ipd finalize`; outside a managed runner, finalize with `aw ipd finalize 40yav-sod75 --actor <agent/model> --message <summary> --apply` (never use raw `git mv` to `executed/`).
