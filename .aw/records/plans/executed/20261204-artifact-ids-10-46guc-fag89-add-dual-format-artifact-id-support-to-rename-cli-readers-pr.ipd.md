---
id: 46guc-fag89
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46guc-fag89.jsonl; use `aw show 46guc-fag89`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to rename/CLI readers, pre-commit hooks, and diagnostics

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Read paths in `artifact_rename.py` and `cli.py`, all three pre-commit gates (`hooks/executed_transition_gate.py`, `hooks/meta_log_append_gate.py`, `hooks/ipd_dependency_statement_gate.py`), and diagnostics in `doctor.py` and `production_checks.py` still reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1) via six-character `ID6_RE`, `is_valid_id6`, `len(parts[3]) == 6`, and `[a-z0-9]{6}` checks.

## Scope

Update read sites in `agent_workflows/artifact_rename.py` (`_bullet_id6`, `_read_existing_id6`, `_existing_type_id6s` only; minting and standalone mnemonic default are owned by Order 15 `70xom-bav38`), read/query sites in `agent_workflows/cli.py`, the three pre-commit hooks (`agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`), `agent_workflows/doctor.py`, and `agent_workflows/production_checks.py` to use `artifact_core` dual-format helpers, with behavioral core tests in `tests/test_artifact_id_hooks_and_diagnostics.py` (8 work files). EXCLUDES `artifact_rename` minting/mnemonic setid (`70xom-bav38`), `cli.py` `--set` / `aw migrate artifact-ids` (`51sup-roz29`, `79soz-mad25`), and runner companions (`53vox-xax13`, `81qep-vug20`).

## Goal

Ensure CLI find/describe lookups, rename read helpers, all three pre-commit metadata/lifecycle/dependency hooks, `aw doctor`, and production checks accept both `MNCuVCu-CuVCuMN` (`43bim-tox82`, including compact `43BIMTOX82` CLI lookups) and legacy six-character (`[0-9a-z]{6}`) artifact IDs cleanly while preserving strict security/path confinement (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format rename/CLI readers, hooks, and diagnostics

- [x] E-01 Update read/lookup sites in `agent_workflows/artifact_rename.py` and `agent_workflows/cli.py` (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/artifact_rename.py`: switch `_core.ID6_RE.fullmatch` / `_core.is_valid_id6` in `_bullet_id6` (line 64), `_read_existing_id6` (line 450), and `_existing_type_id6s` (line 619) to `_core.is_valid_artifact_id` (leave `compute_target_name` / `run_rename_generic` minting and standalone mnemonic default for `70xom-bav38`).
  - `agent_workflows/cli.py`, file-read sites (strict `_core.is_valid_artifact_id`, no normalization, because the value comes from a record, not from the user): `_run_describe` (line 14826), `_find_prompt_id6` (line 16005), and the prompt mirror check in `_find_type_records` (line 17618).
  - `agent_workflows/cli.py`, `aw find` positional selector rung `MATCH_ID6` in `_resolve_find_selectors_db_first` (line 16301): compute `norm = _core.normalize_artifact_id_lookup(raw_tok or "")` (from the raw token, so the existing `.strip()` at line 16229 cannot let a trailing newline through, spec `76yeh-wib20` R4.1); when `norm` is not `None`, pass `id6=norm` to `_query_types` and compare `_state_id_for_resolve(st)` against `norm`. Leave `tok` unchanged for the path rung and every later rung (`setid`, `status`, `stem`, `substring`), so a token that fails normalization passes through unmutated (spec `76yeh-wib20` R4.1).
  - `agent_workflows/cli.py`, `aw find --id` flag (spec `76yeh-wib20` R4.1 "ID-specific flags"): normalize `explicit_id` once where it is read in `_find_type_records` (lines 16990, 17217, 17428) with `_core.normalize_artifact_id_lookup`, falling back to the raw value when normalization returns `None` so a malformed `--id` still matches nothing exactly as today; then switch the `_core.is_valid_id6(explicit_id)` query guards (lines 17047, 17286, 17477) to `_core.is_valid_artifact_id`. Without the normalization, `--id 43BIMTOX82` skips the indexed query and the later `plan_id != explicit_id` / `res_id != explicit_id` / `raw_id != explicit_id` filters (lines 17128, 17347, 17622) drop every row.
  - `agent_workflows/cli.py`, collision surface: switch `_artifact_core_id6` (line 17758) to `_core.is_valid_artifact_id`, and in `_detect_id6_collisions` (line 17725) group rows by `_core.normalize_artifact_id_lookup(m.token)` (skip rows where it returns `None`) and pass that canonical id to `selectors.id6_ownership`, because `_FindMatch.token` carries the user's spelling (`43BIMTOX82`) and a compact lookup would otherwise never be checked for collisions.
  - Depends on: none
  - Expected outcome: `aw find`, `aw describe`, and rename ID readers accept `43bim-tox82` (and compact `43BIMTOX82` lookups, both positional and via `--id`) alongside legacy `id6`; ids read from files stay strictly validated.
  - Execution state: performed

- [x] E-02 Update the three pre-commit hooks, `agent_workflows/doctor.py`, and `agent_workflows/production_checks.py` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/hooks/executed_transition_gate.py`: switch `_core.ID6_RE.fullmatch` in `_plan_id_of` (line 127) to `_core.is_valid_artifact_id`.
  - `agent_workflows/hooks/meta_log_append_gate.py`: switch `_core.ID6_RE.fullmatch(stem)` in `staged_log_messages` (line 231) to `_core.is_valid_artifact_id(stem)` (strict; never `normalize_artifact_id_lookup`, since the stem names a file) while keeping the `"/" in stem` path-traversal guard intact so `meta/43bim-tox82.jsonl` is validated and non-append edits are refused; reword the refusal "must be `<id6>.jsonl`" to name `<id>.jsonl` with either accepted form.
  - `agent_workflows/hooks/ipd_dependency_statement_gate.py`: switch `_core.is_valid_id6` in `_staged_ipd_overlay` (line 155) to `_core.is_valid_artifact_id`.
  - `agent_workflows/doctor.py`: switch `core.ID6_RE.match` in `_extract_record_id6` (lines 1372, 1385) to `core.is_valid_artifact_id` (strict full match, not prefix `match`), and update `build_remediation` (line 1443) from `r"item '([a-z0-9]{6})'"` to `rf"item '({core.ARTIFACT_ID_PATTERN})'"` (`re.ASCII`).
  - `agent_workflows/production_checks.py`, validator sites: replace `_core.is_valid_id6` with `_core.is_valid_artifact_id` in `_plan_id_from_state` (lines 97, 101), `_read_staged_state` (line 174), `_read_plan_state` (line 228), `_find_spec_state_and_path` (line 437), and `_find_backlog_state_and_path` (line 1246).
  - `agent_workflows/production_checks.py`, filename fallback in `_plan_id_from_state` (line 104): replace the `path.stem.split("-")` / `len(parts[3]) == 6` fallback with `artifact_naming.identity_parts(path.name)` (already used at lines 172 and 226 of this module), returning `parts[3]` when it passes `_core.is_valid_artifact_id`, else `path.stem` as today.
  - `agent_workflows/production_checks.py`, free-text searches in `backlog_graduate_legitimacy` (lines 1701, 1726, 1727): these are `re.search` calls over history messages, not whole-string validators, so do NOT use `is_valid_artifact_id` there (it would never match free text and would turn every legitimate graduation into a `BACKLOG-GRADUATE-LEGITIMACY` finding). Replace the literal `[a-z0-9]{6}` alternative with `_core.ARTIFACT_ID_PATTERN` inside the same `re.search` (one module-level compiled regex, `re.compile(rf"{_core.ARTIFACT_ID_PATTERN}|run-[0-9a-zA-Z]+")`). Because the unanchored `ID6_PATTERN` alternative is the same `[0-9a-z]{6}` body, every message that matches today still matches, and a message naming only `43bim-tox82` now matches too.
  - Depends on: E-01
  - Expected outcome: Pre-commit hooks guard `43bim-tox82` plans and `meta/43bim-tox82.jsonl` logs identically to legacy `id6`, and `doctor` / `production_checks` handle hyphenated `43bim-tox82` filenames without `split("-")` truncation.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_hooks_and_diagnostics.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `43bim-tox82` and legacy `id6` across `artifact_rename` read helpers, `cli` find/describe lookups (including compact `43BIMTOX82`), all three hooks (`executed_transition_gate`, `meta_log_append_gate` including path-traversal refusal, `ipd_dependency_statement_gate`), `doctor` (`_extract_record_id6`, `build_remediation`), and `production_checks` (`_plan_id_from_state` on hyphenated filenames, `_find_spec_state_and_path`, `backlog_graduate_legitimacy`) (spec `76yeh-wib20` R1, R4.1, R4.3, R5.1-R5.3, AC-1, AC-2). Build fixtures in `tmp_path` record trees (and a `tmp_path` git repository for the hooks); cover at minimum:
  - `artifact_rename._bullet_id6` and `artifact_rename._read_existing_id6` return `43bim-tox82` for a record declaring it and `None` for `43BIM-TOX82` and `43bim-tox82\n`.
  - `aw find` (driven through `cli.main` or the `find` subprocess) resolves one plan by `43bim-tox82`, `43BIMTOX82`, and `--id 43BIMTOX82`; a token such as `43bim-tox8` that fails normalization still reaches the stem/substring rungs; two records both declaring `43bim-tox82` produce the `find.id6-collision` finding when looked up as `43BIMTOX82`.
  - `meta_log_append_gate.staged_log_messages` accepts an append to a staged `meta/43bim-tox82.jsonl`, refuses a non-append rewrite of it, and refuses the stems `43BIM-TOX82`, `../43bim-tox82`, and `sub/43bim-tox82` with the filename message.
  - `executed_transition_gate._plan_id_of` and the `ipd_dependency_statement_gate` overlay accept a `43bim-tox82` plan and its `meta/43bim-tox82.jsonl` log.
  - `doctor._extract_record_id6` returns `43bim-tox82` for a record declaring it and for a `...-01-43bim-tox82-slug.ipd.md` filename, and `None` for `43bim-tox82x`; `doctor.build_remediation` on a backlog-transition drift whose detail reads `item '43bim-tox82'` emits `aw backlog set <status> 43bim-tox82`.
  - `production_checks._plan_id_from_state(None, Path("20261204-artifact-ids-01-43bim-tox82-slug.ipd.md"))` returns `43bim-tox82`; `backlog_graduate_legitimacy` accepts a graduation message naming only `43bim-tox82` and still accepts each message shape the existing graduation tests use.
  - Each module also keeps one legacy-`id6` case passing, so the change is proven additive (spec `76yeh-wib20` R5.2).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_hooks_and_diagnostics.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted hook/rename/doctor/production tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `hooks/meta_log_append_gate.py::staged_log_messages` validates `.aw/records/meta/<stem>.jsonl` with `"/" in stem` and `_core.ID6_RE.fullmatch(stem)` to enforce append-only logs and prevent path traversal.
- `production_checks.py::_plan_id_from_state` falls back to `len(parts) >= 4 and len(parts[3]) == 6` on hyphen-split filenames, which fails for hyphenated `43bim-tox82`; `artifact_naming.identity_parts` (built on `_CLUSTERED_PREFIX_RE`, dual-format after Order 01 `93day-tot39` E-02) parses both formats and is already used by `_read_staged_state` and `_read_plan_state` in the same module.
- `cli.py` has two explicit-ID entry points: the positional `aw find <selector>` token (rung `MATCH_ID6` in `_resolve_find_selectors_db_first`) and the `aw find --id` flag (`explicit_id` in `_find_type_records`). Spec `76yeh-wib20` R4.1 requires lookup normalization on both; ids read from record files are validated strictly.
- `doctor.py::_extract_record_id6` uses `ID6_RE.match`; switching to `is_valid_artifact_id` prevents prefix-only matches and trailing newlines.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Rename/CLI read sites, all 3 pre-commit hooks, `doctor.py`, and `production_checks.py` reject current-format (`MNCuVCu-CuVCuMN`) IDs | `artifact_rename._bullet_id6`, `cli._resolve_find_selectors_db_first`, `executed_transition_gate._plan_id_of`, `meta_log_append_gate.staged_log_messages`, `ipd_dependency_statement_gate._staged_ipd_overlay`, `doctor._extract_record_id6`, `production_checks._plan_id_from_state` | Switch all seven modules to `artifact_core` dual-format helpers and `parse_clustered_prefix`, preserving path confinement |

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

- Runner companion readers: owned by Order 11 (`53vox-xax13`).
  - Carrier: 53vox-xax13
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-11-53vox-xax13-add-dual-format-artifact-id-support-to-runner-companions-que.ipd.md
- Observability readers: owned by Order 12 (`81qep-vug20`).
  - Carrier: 81qep-vug20
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-12-81qep-vug20-add-dual-format-artifact-id-support-to-run-dashboard-viewer.ipd.md
- `artifact_rename.py` minting and standalone mnemonic `<setid>` default: owned by Order 15 (`70xom-bav38`).
  - Carrier: 70xom-bav38

## Scope check

- Over-scope: none. Bounded to 8 work files (7 production modules + 1 test file).
- Under-scope: none. Every `is_valid_id6` / `ID6_RE` / `[0-9a-z]{6}` / `[a-z0-9]{6}` / `len(...) == 6` site across these seven modules is covered (re-derive at execution with `rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}|\[a-z0-9\]\{6\}|== 6" <the 7 modules>`, which must then report no match). `hooks/ipd_dependency_statement_gate.py` also relies on `artifact_meta.meta_log_id6_from_path`, which does no id validation and needs no change.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_hooks_and_diagnostics.py tests/test_artifact_rename.py tests/test_find_filters.py tests/test_find_agent_stream.py tests/test_m0001_describe.py tests/test_doctor.py tests/test_production_checks_trace.py tests/test_backlog_production.py tests/test_cutover_log_gradcover_gates.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_ipd_dependency_statement_gate.py` (regression coverage for existing legacy-`id6` behavior: the three hook test files drive each hook directly, `test_backlog_production.py` and `test_cutover_log_gradcover_gates.py` drive `backlog_graduate_legitimacy`, and the `find` / `describe` files drive the `cli.py` lookup paths)
- `ruff check` and `ruff format --check` on `agent_workflows/artifact_rename.py`, `agent_workflows/cli.py`, `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/doctor.py`, `agent_workflows/production_checks.py`, and `tests/test_artifact_id_hooks_and_diagnostics.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Spec and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_artifact_rename.py tests/test_find_filters.py tests/test_find_agent_stream.py tests/test_m0001_describe.py` plus test nodes in `tests/test_artifact_id_hooks_and_diagnostics.py` proving `artifact_rename` read helpers and `cli` find/describe lookups accept `43bim-tox82`, compact `43BIMTOX82` (positional and `--id`), and legacy `id6`, pass a non-normalizable token through to later rungs, report a collision for a compact lookup, and reject malformed IDs read from files (spec `76yeh-wib20` R1, R4.1, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_artifact_rename.py tests/test_find_filters.py tests/test_find_agent_stream.py tests/test_m0001_describe.py
    Using --randomly-seed=1014597839
    6 workers [89 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 89 passed in 5.26s ==============================

    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_bullet_id6_accepts_id10_and_id6_rejects_malformed
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_bullet_id6_rejects_embedded_newline_value
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_read_existing_id6_yaml_bullet_and_prompt_comment
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_existing_type_id6s_collects_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_resolves_canonical_compact_flag_and_legacy
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_db_first_raw_token_newline_does_not_hit_match_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_compact_lookup_detects_id_collision
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_describe_and_prompt_readers_and_artifact_core_id6
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_doctor.py tests/test_production_checks_trace.py tests/test_backlog_production.py tests/test_cutover_log_gradcover_gates.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_ipd_dependency_statement_gate.py` plus test nodes in `tests/test_artifact_id_hooks_and_diagnostics.py` proving all three pre-commit hooks, `doctor`, and `production_checks` handle `43bim-tox82` and legacy `id6` cleanly, refuse path-traversal, uppercase, and non-append log edits, and that `backlog_graduate_legitimacy` accepts a message naming only `43bim-tox82` (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_doctor.py tests/test_production_checks_trace.py tests/test_backlog_production.py tests/test_cutover_log_gradcover_gates.py tests/test_cutover_log_lifecycle_and_hooks.py tests/test_meta_log_append_gate.py tests/test_executed_transition_gate.py tests/test_ipd_dependency_statement_gate.py
    Using --randomly-seed=2156775206
    6 workers [142 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 142 passed in 9.97s ==============================

    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_meta_log_append_gate_id10_and_id6_and_refusals
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_executed_transition_gate_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_ipd_dependency_statement_gate_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestDoctorDiagnostics::test_extract_record_id6_declared_filename_and_rejects_suffix
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestDoctorDiagnostics::test_build_remediation_backlog_transition_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_plan_id_from_state_hyphenated_id10_and_legacy_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_find_spec_and_backlog_state_and_read_plan_state_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_backlog_graduate_legitimacy_accepts_id10_legacy_and_run_id_shapes
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_hooks_and_diagnostics.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_hooks_and_diagnostics.py` returning exit 1.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v -rA tests/test_artifact_id_hooks_and_diagnostics.py
    Using --randomly-seed=1622741666
    6 workers [16 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_plan_id_from_state_hyphenated_id10_and_legacy_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestDoctorDiagnostics::test_build_remediation_backlog_transition_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestDoctorDiagnostics::test_extract_record_id6_declared_filename_and_rejects_suffix
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_bullet_id6_accepts_id10_and_id6_rejects_malformed
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_existing_type_id6s_collects_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_bullet_id6_rejects_embedded_newline_value
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_db_first_raw_token_newline_does_not_hit_match_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_find_spec_and_backlog_state_and_read_plan_state_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_resolves_canonical_compact_flag_and_legacy
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_describe_and_prompt_readers_and_artifact_core_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestCliFindAndDescribe::test_find_compact_lookup_detects_id_collision
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_meta_log_append_gate_id10_and_id6_and_refusals
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_ipd_dependency_statement_gate_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestArtifactRenameReaders::test_read_existing_id6_yaml_bullet_and_prompt_comment
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestPreCommitHooks::test_executed_transition_gate_id10_and_id6
    PASSED tests/test_artifact_id_hooks_and_diagnostics.py::TestProductionChecks::test_backlog_graduate_legitimacy_accepts_id10_legacy_and_run_id_shapes
    ============================== 16 passed in 2.08s ==============================

    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_hooks_and_diagnostics.py
    exit 1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Observed evidence:
    ```text
    pre-commit run ruff --files <8 work files> -> ruff.....................................................................Passed
    pre-commit run ruff-format --files <8 work files> -> ruff-format..............................................................Passed
    ruff check --isolated --select E4,E7,E9,F <8 work files> -> All checks passed!
    ruff check tests/test_artifact_id_hooks_and_diagnostics.py -> All checks passed!
    ruff format --check <8 work files> -> 8 files already formatted
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11336 files checked.
    rg -n "is_valid_id6|ID6_RE|\[0-9a-z\]\{6\}|\[a-z0-9\]\{6\}|== 6" <7 modules> -> exit 1 (no matches)
    python3 -m pytest -v <targeted 13 test files> -> 247 passed in 12.14s (0 unlisted slow tests)
    aw suite (core tier) -> 3787 passed, 1 skipped, 11 warnings in 76.91s (0:01:16)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:30zam-viv94` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/46guc-fag89.jsonl`, inspected with `aw show 46guc-fag89`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 46guc-fag89 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 46guc-fag89 --apply` (never raw `git mv`).
