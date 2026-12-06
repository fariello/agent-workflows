---
id: 51sup-roz29
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/51sup-roz29.jsonl; use `aw show 51sup-roz29`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add mnemonic set ID rules and wire specs, backlog, and IPD scaffold creators

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`aw specs new`, `aw backlog new`, and `aw ipd scaffold` still mint six-character IDs via unlocked `agent_workflows/artifact_core.py::mint_id6` instead of the lock-guarded repository issuance gate (`77wuy-hek50`) for the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1), and `aw specs new` and `aw backlog new` (when `--set` is omitted) still repeat the minted artifact ID in the `<setid>` filename and metadata slot instead of emitting a letter-first mnemonic `<setid>` (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2).

## Scope

Wire `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py` (`aw specs new --set <mnemonic>` and updated help text for `aw specs new` and `aw backlog new --set`) to `agent_workflows/artifact_core.py::allocate_and_create`, `agent_workflows/config.py::validate_setid_for_authoring`, and `agent_workflows/artifact_naming.py::derive_mnemonic_set_id` delivered by Order 13 (`77wuy-hek50`); align the three existing `aw specs new` tests that pin `set_id == id6` or patch `mint_id6` (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, and `tests/test_cutover_log_cli_creators_and_find.py`); and add behavioral core tests in `tests/test_mnemonic_setids.py` (8 work files). Replaces the creator-wiring half of superseded `57wuc-fon53` (`03a2`). EXCLUDES config/allocator/naming primitives (`77wuy-hek50`), the remaining five minting modules, `tests/test_cutover_log_cli_creators_and_find.py` line 146 (`releases new`), and `agent_workflows/check_engine.py` `check.setid-mnemonic` (`70xom-bav38`), and opt-in enablement/docs sync (`79soz-mad25`).

## Goal

Ensure `aw specs new`, `aw backlog new`, and `aw ipd scaffold` (including `--from-backlog` graduation) allocate IDs through the lock-guarded repository issuance gate (supporting both `id6` default and `id10` opt-in), handle allocation errors cleanly, and always write letter-first mnemonic `<setid>` values instead of repeating an artifact ID (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire specs, backlog, and IPD scaffold creators to allocator and mnemonic set IDs

- [x] E-01 Update `agent_workflows/specs.py` and `agent_workflows/cli.py` (`aw specs new`) to support `--set <mnemonic>`, derive mnemonic `<setid>` values by default, and allocate/create under `agent_workflows/artifact_core.py::allocate_and_create` (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/cli.py`: add `--set <mnemonic>` to `p_specs_new` and update `p_specs_new`'s `description` and `help` text (zero em/en dashes) to describe `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md` and the YAML front-matter mirror / metadata log rather than `id6`-as-`<setid>` and legacy `- Id:` bullets.
  - `agent_workflows/specs.py::run_new`:
    - Validate all inputs BEFORE locking or allocating, passing the RAW unstripped `getattr(args, "set", None)` (when provided, never calling `.strip()` before validation so trailing newlines and spaces are refused) to `agent_workflows/config.py::validate_setid_for_authoring(repo_root, raw_set, verb="aw specs new")`. Emit any 15-24 char warning note to `sys.stderr` (`note: ...`) so `--agent`/`--json` stdout stays valid JSON, and refuse invalid or ID-shaped `--set` via `_refuse(...)` (exit 2).
    - Run ID allocation and `agent_workflows/artifact_meta.py::create` inside `agent_workflows/artifact_core.py::allocate_and_create(repo_root, _create, existing=existing_ids, dry_run=not apply)`, where `existing_ids` unions `_existing_spec_ids(repo_root)` plus `{explicit_set}` when `--set` is supplied (so `id6`-mode allocation can never mint `allocated_id == explicit_set`).
    - When `--set` is omitted, derive `set_id` inside `_create(allocated_id)` via `agent_workflows/artifact_naming.py::derive_mnemonic_set_id(slug_arg or title, default="spec", forbidden_ids=core.global_artifact_ids(repo_root) | existing_ids | {allocated_id})` so the derived mnemonic can collide with neither any issued repository artifact ID nor `allocated_id` under `id6` mode.
    - Preserve the destination-containment defense-in-depth check (`resolved_dest.relative_to(resolved_specs_dir)`) inside `_create(allocated_id)` BEFORE calling `artifact_meta.create` on BOTH dry-run and `--apply`, aborting cleanly via `_refuse(...)` (exit 2, `"escapes records tree"`, zero files written) if containment fails.
    - Write the mnemonic `set_id` to BOTH `agent_workflows/artifact_naming.py::build_clustered_name(set_id=set_id, ...)` AND `spec_fields["set"]` (never repeating the spec ID).
    - Catch `agent_workflows/artifact_core.py::ArtifactIdAllocationError` around `allocate_and_create` and fail explicitly with exit 2 (stderr message plus structured `cannot-run` envelope under `--agent`/`--json`) without modifying or creating any files.
  - Depends on: none
  - Expected outcome: `aw specs new` (with and without `--set`, including digit-leading titles) writes `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md` under both `id6` and `id10` issuance modes, preserves destination containment on dry-run and apply, handles `ArtifactIdAllocationError` cleanly at exit 2, and refuses invalid or ID-shaped `--set` values.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py` (`aw backlog new --set` help) to allocate/create under `agent_workflows/artifact_core.py::allocate_and_create` and enforce mnemonic `<setid>` rules (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/cli.py`: update `p_backlog_new`'s `--set` help string (currently `"Set id (default: a singleton from the item id)."`) to describe default mnemonic `<setid>` derivation (zero em/en dashes).
  - `agent_workflows/backlog.py::run_new`:
    - Validate ALL inputs (including raw unstripped `getattr(args, "set", None)` via `agent_workflows/config.py::validate_setid_for_authoring(repo_root, raw_set, verb="aw backlog new")`, emitting 15-24 char warnings to `sys.stderr` and refusing invalid/ID-shaped `--set` via `_refuse(...)` with exit 2) BEFORE scanning/locking/allocating.
    - Run ID allocation and `agent_workflows/artifact_meta.py::create` inside `agent_workflows/artifact_core.py::allocate_and_create(repo_root, _create, existing=existing_ids_plus_explicit_set, dry_run=not apply)`. When `--set` is omitted, derive `item.set` inside `_create(allocated_id)` via `agent_workflows/artifact_naming.py::derive_mnemonic_set_id(slug or item.summary, default="item", forbidden_ids=core.global_artifact_ids(repo_root) | existing_ids | {allocated_id})` instead of `item.set = _setid_arg or item.id`.
    - Assemble the filename via `agent_workflows/artifact_naming.py::build_clustered_name(date=today, set_id=item.set, order=1, id6=item.id, slug=slug, artifact_type="backlog")`.
    - Catch `agent_workflows/artifact_core.py::ArtifactIdAllocationError` and return exit 2 (stderr message plus structured `cannot-run` envelope under `--agent`/`--json`) without creating or modifying any files.
  - `agent_workflows/ipd_authoring.py::run_scaffold`:
    - Validate raw unstripped `--set` via `agent_workflows/config.py::validate_setid_for_authoring(repo_root, set_name, verb="aw ipd scaffold", own_id=explicit_plan_id, forbidden_ids={from_backlog} if from_backlog else None)` BEFORE any allocation or write (emitting 15-24 char warnings to `sys.stderr` under `--agent`/`--json` and stdout otherwise, matching `_setid_length_guard`), so graduating a backlog item refuses copying the backlog item's artifact ID as the new plan's `<setid>` and supplying an explicit clustered `--path` refuses `--set == plan_id`.
    - Keep the three path/mint branches explicit: (1) explicit clustered `--path` supplying `plan_id` (non-`--legacy-name`, or matching `_CLUSTERED_RE` under `--legacy-name`) MUST NOT call `allocate_and_create` to mint a new ID and calls `artifact_meta.create(plan_id, ...)` directly after validation and overwrite/containment checks; (2) explicit non-clustered `--path --legacy-name` runs `rel_dest` containment and overwrite checks before allocation, then routes mint + `artifact_meta.create` through `allocate_and_create(..., existing=_existing_plan_ids(path) | {set_name}, dry_run=not apply)`; (3) omitted `--path` (default clustered path) routes mint + clustered filename assembly + overwrite check + `artifact_meta.create` through `allocate_and_create(..., existing=_existing_plan_ids(pending) | {set_name}, dry_run=not apply)`.
    - Catch `agent_workflows/artifact_core.py::ArtifactIdAllocationError` via `_emit_write_failed` (exit 2, structured `cannot-run` under `--agent`/`--json`) without creating or modifying any files.
  - Depends on: E-01
  - Expected outcome: `aw backlog new` and `aw ipd scaffold` (including `--from-backlog` and all three `--path` branches) mint IDs through the lock-guarded issuance gate, handle `ArtifactIdAllocationError` cleanly at exit 2, emit accurate `--set` help text, and always write valid letter-first mnemonic `<setid>` values.
  - Execution state: performed

- [x] E-03 Align the three existing `aw specs new` tests that pin `set_id == id6` or patch `mint_id6` and add behavioral core tests in `tests/test_mnemonic_setids.py` (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant`: update the filename assertion from `YYYYMMDD-<id6>-01-<id6>-my-spec.spec.md` to `YYYYMMDD-my-spec-01-<id6>-my-spec.spec.md` and assert `st.set_id == "my-spec"` and `st.set_id != id6`.
  - `tests/test_specs_date_containment.py::TestFabricatedDatesAndNonRegressions.test_non_regression_conforming_bytes`: replace `patch("agent_workflows.specs.core.mint_id6", ...)` with deterministic allocation (for example patching `agent_workflows.specs.core.allocate_and_create` or injecting deterministic RNG on the allocator) and update the expected filename/set assertion to the derived 14-char-clamped mnemonic `"conforming"` (`20260929-conforming-01-8rt43x-conforming-spec.spec.md`, `set == "conforming"`).
  - `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields`: update the `aw specs new` assertion (`spec_st.set_id == spec_st.id6`) to assert `spec_st.set_id == "new-spec"` and `spec_st.set_id != spec_st.id6` (leaving the `aw releases new` assertion at line 146 untouched for Order 15 `70xom-bav38`).
  - `tests/test_mnemonic_setids.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16): cover `aw specs new` (with/without `--set`, digit-leading titles), `aw backlog new` (with/without `--set`, digit-leading summaries), and `aw ipd scaffold` (omitted `--path`, `--legacy-name`, explicit clustered `--path` with `--set == plan_id` refused, and `--from-backlog <id>`) under both `id6` default and `id10` opt-in modes; verify refusal (exit 2) for ID-shaped (`43bim-tox82`), own-ID, existing-repo-ID, backlog-ID, uppercase, digit-leading, `> 24`-char, and raw trailing-newline `--set` values; verify 15-24 char warning note (proceeding at exit 0 without corrupting `--agent`/`--json` stdout); verify `id6`-mode derived/explicit `<setid>` never collides with `allocated_id`; verify `ArtifactIdAllocationError` exits 2 cleanly with zero files written across all three creators; and confirm dry-run writes zero files and claims zero IDs.
  - Depends on: E-02
  - Expected outcome: Aligned existing spec tests and all tests in `tests/test_mnemonic_setids.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted spec/backlog/ipd-authoring/cutover-log/usage-refusal tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Three existing tests pin `aw specs new` to `set_id == id6` or patch `mint_id6`: `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant`, `tests/test_specs_date_containment.py::TestFabricatedDatesAndNonRegressions.test_non_regression_conforming_bytes`, and `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields`. All three must be aligned in the same commit that switches `aw specs new` to mnemonic `<setid>` and `allocate_and_create`.
- `agent_workflows/specs.py::run_new` enforces a destination-containment defense-in-depth check (`resolved_dest.relative_to(resolved_specs_dir)`) before `_meta.create` on both dry-run and `--apply`, pinned by `tests/test_specs_date_containment.py::TestE02ContainmentBypassAndLegacyLayout.test_containment_refusal_when_format_guard_bypassed` and `tests/test_usage_refusal_agent_record.py::_invoke_specs_unreachable_containment`.
- `agent_workflows/backlog.py::run_new` previously called `core.mint_id6` before input validation and defaulted `item.set = _setid_arg or item.id`; `agent_workflows/cli.py` `p_backlog_new` `--set` help text still states `"Set id (default: a singleton from the item id)."`.
- `agent_workflows/ipd_authoring.py::run_scaffold` has three path branches (explicit clustered `--path` carrying `plan_id` without minting, explicit non-clustered `--path --legacy-name` minting `plan_id`, and omitted `--path` minting `plan_id` for a derived clustered name); only the two minting branches call `allocate_and_create`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `aw specs new` and `aw backlog new` repeat artifact IDs as `<setid>`, `p_backlog_new` help advertises that default, and three existing spec tests pin that old shape | `agent_workflows/specs.py::run_new`, `agent_workflows/backlog.py::run_new`, `agent_workflows/ipd_authoring.py::run_scaffold`, `agent_workflows/cli.py` `p_backlog_new` `--set`, `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant`, `tests/test_specs_date_containment.py::TestFabricatedDatesAndNonRegressions.test_non_regression_conforming_bytes`, `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields` | Wire all three creators to `allocate_and_create` and `validate_setid_for_authoring`/`derive_mnemonic_set_id`, update both `p_specs_new` and `p_backlog_new` CLI help, and align all three spec tests in this plan |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["Validate inputs and raw --set via config.validate_setid_for_authoring"] --> B{"Explicit --set valid?"}
    B -->|No| R["Refuse exit 2 (zero files, zero locks)"]
    B -->|Yes or omitted| C{"Explicit clustered --path in ipd scaffold?"}
    C -->|Yes| D["Validate --set against plan_id, run artifact_meta.create"]
    C -->|No| E["allocate_and_create: lock, scan occupied IDs, mint id6 or id10"]
    E --> F{"--set omitted?"}
    F -->|Yes| G["derive_mnemonic_set_id excluding occupied IDs and allocated_id"]
    F -->|No| H["Use validated --set"]
    G --> I["Check containment/overwrite and call artifact_meta.create (dry-run or --apply)"]
    H --> I
    I --> J["Update 3 existing spec tests, add tests/test_mnemonic_setids.py, run validation"]
```

1. Add `--set` and mnemonic/allocator wiring (with containment and `ArtifactIdAllocationError` handling) to `agent_workflows/specs.py` and `agent_workflows/cli.py` (`aw specs new`).
2. Wire `agent_workflows/backlog.py` (`run_new`), `agent_workflows/cli.py` (`p_backlog_new --set` help), and `agent_workflows/ipd_authoring.py` (`run_scaffold`, preserving explicit clustered `--path` non-minting, routing both mint sites through `allocate_and_create`, and enforcing the `--from-backlog` and `own_id` guards).
3. Align `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, and `tests/test_cutover_log_cli_creators_and_find.py`, add `tests/test_mnemonic_setids.py`, and run full verification.

## Deferred / out of scope (with reason)

- Config policy, cross-worktree allocator, and pure `artifact_naming` mnemonic helpers: owned by Order 13 (`77wuy-hek50`).
  - Carrier: 77wuy-hek50
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-13-77wuy-hek50-add-per-repository-artifact-id-issuance-mode-config-mnemonic.ipd.md
- Remaining five minting modules (`releases`, `prompts`, `research_cmd`, `set_records`, `artifact_rename`), `tests/test_cutover_log_cli_creators_and_find.py` line 146 (`aw releases new` `rel_st.set_id == rel_st.id6`), and `check_engine.py` `check.setid-mnemonic`: owned by Order 15 (`70xom-bav38`).
  - Carrier: 70xom-bav38
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`79soz-mad25`).
  - Carrier: 79soz-mad25

## Scope check

- Over-scope: none. Bounded to 8 work files (4 production modules + 4 test files, matching `IPD-Z603`'s 8-work-file guideline); default issuance remains `"id6"`.
- Under-scope: none. All spec, backlog, and plan creation flows, their CLI help text, `ArtifactIdAllocationError` handling, and all three breaking spec tests are covered cleanly.

## Required tests / validation

- `python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_usage_refusal_agent_record.py tests/test_specs_verbs.py tests/test_specs_from_backlog.py tests/test_backlog.py tests/test_ipd_authoring.py`
- `ruff check` and `ruff format --check` on `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_cutover_log_cli_creators_and_find.py`, and `tests/test_mnemonic_setids.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates `aw specs new --help` (description, help, and `--set`) and `aw backlog new --help` (`--set` default wording) in `agent_workflows/cli.py` (with zero em/en dashes). Standing specs and quickstart updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `aw specs new --help` showing `--set` and updated filename/metadata wording (zero em/en dashes) plus passing test output from `tests/test_mnemonic_setids.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_cutover_log_cli_creators_and_find.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_specs_verbs.py`, and `tests/test_specs_from_backlog.py` proving `aw specs new` (with and without `--set`) writes `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md` under `id6` and `id10` modes, preserves destination containment, and handles `ArtifactIdAllocationError` cleanly at exit 2 (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
    ```text
    $ AW_NO_REEXEC=1 python3 -m agent_workflows specs new --help (excerpt)
    Create a forward-conforming clustered specification (dry-run by default; pass
    --apply to write). Allocates a fresh artifact id and writes it into the
    filename (YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md), the YAML front-matter
    mirror, and the companion metadata log.
    ...
      --title TITLE         Spec title (required; used in the H1 heading).
      --set SET             Mnemonic set id (default: derived from --slug or
                            --title).
      --slug SLUG           Short descriptive kebab slug (default: derived from
                            --title).

    $ python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_usage_refusal_agent_record.py tests/test_specs_verbs.py tests/test_specs_from_backlog.py
    6 workers [299 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 299 passed in 7.00s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `aw backlog new --help` showing the updated `--set` default wording (zero em/en dashes) plus passing output from `python3 -m pytest -v tests/test_backlog.py tests/test_ipd_authoring.py tests/test_usage_refusal_agent_record.py` and test nodes in `tests/test_mnemonic_setids.py` proving `aw backlog new` and `aw ipd scaffold` (including `--from-backlog`, explicit clustered `--path` non-minting, and `--legacy-name`) allocate via `allocate_and_create`, emit mnemonic `<setid>` values, handle `ArtifactIdAllocationError` cleanly at exit 2, and refuse invalid, ID-shaped, own-ID, or backlog-ID `--set` arguments (spec `76yeh-wib20` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
    ```text
    $ AW_NO_REEXEC=1 python3 -m agent_workflows backlog new --help (excerpt)
      --summary SUMMARY     One-line summary (required).
      --set SET             Mnemonic set id (default: derived from --slug or
                            --summary).

    $ python3 -m pytest -v tests/test_backlog.py tests/test_ipd_authoring.py tests/test_usage_refusal_agent_record.py
    6 workers [269 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 269 passed in 4.21s ==============================

    $ python3 -m pytest -m core -v tests/test_mnemonic_setids.py
    6 workers [33 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 33 passed in 2.42s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py` showing every test node PASSED (0 failed) with `tests/test_mnemonic_setids.py` under `@pytest.mark.core` (spec `76yeh-wib20` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_mnemonic_setids.py` returning exit 1.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py
    6 workers [78 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 78 passed in 3.67s ==============================

    $ python3 -m pytest -m core -v tests/test_mnemonic_setids.py
    6 workers [33 items]
    ============================== 33 passed in 2.42s ==============================

    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_mnemonic_setids.py; echo "exit=$?"
    exit=1
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 8 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Observed evidence:
    ```text
    $ pre-commit run ruff --files agent_workflows/specs.py agent_workflows/backlog.py agent_workflows/ipd_authoring.py agent_workflows/cli.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_mnemonic_setids.py
    ruff.....................................................................Passed

    $ pre-commit run ruff-format --files agent_workflows/specs.py agent_workflows/backlog.py agent_workflows/ipd_authoring.py agent_workflows/cli.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_mnemonic_setids.py
    ruff-format..............................................................Passed

    $ ruff check --isolated --select E4,E7,E9,F agent_workflows/specs.py agent_workflows/backlog.py agent_workflows/ipd_authoring.py agent_workflows/cli.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_mnemonic_setids.py
    All checks passed!

    $ ruff check tests/test_mnemonic_setids.py
    All checks passed!

    $ ruff format --check agent_workflows/specs.py agent_workflows/backlog.py agent_workflows/ipd_authoring.py agent_workflows/cli.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_mnemonic_setids.py
    8 files already formatted

    $ python3 -m mypy agent_workflows
    Success: no issues found in 236 source files

    $ aw check-local-leaks
    No local leaks found. 11338 files checked.

    $ python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_cutover_log_cli_creators_and_find.py tests/test_usage_refusal_agent_record.py tests/test_specs_verbs.py tests/test_specs_from_backlog.py tests/test_backlog.py tests/test_ipd_authoring.py
    6 workers [375 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 375 passed in 5.83s ==============================

    $ aw suite (core tier pytest)
    3867 passed, 1 skipped, 11 warnings in 83.65s (0:01:23)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:77wuy-hek50` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/51sup-roz29.jsonl`, inspected with `aw show 51sup-roz29`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 51sup-roz29 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 51sup-roz29 --apply` (never raw `git mv`).
