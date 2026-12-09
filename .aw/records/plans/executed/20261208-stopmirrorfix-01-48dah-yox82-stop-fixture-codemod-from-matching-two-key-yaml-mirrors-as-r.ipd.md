---
id: 48dah-yox82
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/48dah-yox82.jsonl; use `aw show 48dah-yox82`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Stop fixture_codemod from matching two-key YAML mirrors as research records

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `81beg-zah22` (`priority: low`, `work_kind: bug`, `blocks_release: next`) by fixing two false-positive fixture classifications in `tools/fixture_codemod.py` and verifying both fixes with fast in-process behavioral tests in `tests/test_fixture_codemod.py`:

1. Narrow `tools/fixture_codemod.py::_YAML_RESEARCH_SITE_RE` so post-cutover two-key log-format YAML mirrors (`id` and `status` only, and one-key `id` mirrors) are not matched as legacy research records, while legacy research front-matter blocks carrying at least one research-specific key (`kind`, `outcome`, `topic`, or `consumed-by`) inside the front-matter delimiters remain matched.
2. Add `"legacy_record"` to `tools/fixture_codemod.py::_LEGACY_SUBJECT_FUNC_MARKERS` so tests whose subject is legacy-record detection (such as `tests/test_meta_repair_cli.py::test_legacy_record_refuses_with_migrate_metadata_exit_two`) stay refused as `"legacy-format subject"` (`legacy-kept`).
3. Add behavioral `--dry-run` tests in `tests/test_fixture_codemod.py` proving both cases and confirming zero regressions on genuine legacy research fixtures.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Narrow YAML research matching and add the legacy_record marker in `tools/fixture_codemod.py`

- [x] E-01 Capture pre-edit baselines, then update `tools/fixture_codemod.py::_YAML_RESEARCH_SITE_RE` and `tools/fixture_codemod.py::_LEGACY_SUBJECT_FUNC_MARKERS`:
  1. Before editing any tracked file, create `.aw/state/48dah-yox82` and capture three unmodified baselines (`.aw/state/` is gitignored, so none of these files are committed):
     - `python3 tools/fixture_codemod.py --dry-run --format json tests/test_meta_repair_cli.py > .aw/state/48dah-yox82/meta-repair-before.json`
     - `python3 tools/fixture_codemod.py --dry-run --format json tests/ > .aw/state/48dah-yox82/dryrun-before.json` (takes about 17 seconds across the full `tests/` tree)
     - `aw check all --agent > .aw/state/48dah-yox82/check-before.jsonl` (record exit code and diagnostic list; `E-04` compares against this baseline so pre-existing diagnostics outside this plan's scope are distinguished from new ones)
  2. In `tools/fixture_codemod.py`, replace `_YAML_RESEARCH_SITE_RE` with a single-pass, front-matter-bounded regular expression that requires at least one top-level research-specific key (`kind:`, `outcome:`, `topic:`, or `consumed-by:`) between the opening `---` line and the closing `---` line:
     ```python
     _YAML_RESEARCH_SITE_RE = re.compile(
         r"\A---[ \t]*\n"
         r"(?:(?!---[ \t]*(?:\n|\Z)|(?:kind|outcome|topic|consumed-by):)[^\n]*\n)*"
         r"(?:kind|outcome|topic|consumed-by):[^\n]*\n"
         r"(?:(?!---[ \t]*(?:\n|\Z))[^\n]*\n)*"
         r"---(?:\n|\Z)"
     )
     ```
     This pattern guarantees four properties:
     - Two-key log-format mirrors (`id` and `status` in either order, static or f-string) and one-key `id` mirrors do not match.
     - A research key appearing in Markdown body prose after the closing `---` delimiter cannot match because both line loops stop at `---[ \t]*(?:\n|\Z)`.
     - A research key on the first line immediately after the opening `---` (for example `---\nkind: findings\n---`) matches.
     - All five existing callers in `tools/fixture_codemod.py` (`_is_site_text`, `_looks_like_full_record_literal`, `_is_body_prose_text`, `_infer_type_from_template`, and `_plan_site`) share this single authority with no second regex or parallel guard.
  3. In `tools/fixture_codemod.py::_LEGACY_SUBJECT_FUNC_MARKERS`, add `"legacy_record"` to the tuple (keep all existing markers unchanged).
  - Depends on: none
  - Expected outcome: All three baseline files exist under `.aw/state/48dah-yox82/`. `_YAML_RESEARCH_SITE_RE` matches only YAML front-matter blocks containing `kind:`, `outcome:`, `topic:`, or `consumed-by:` before the closing `---`, and `_LEGACY_SUBJECT_FUNC_MARKERS` includes `"legacy_record"`.
  - Execution state: performed

### Task group 2: Add fast behavioral `--dry-run` tests in `tests/test_fixture_codemod.py`

- [x] E-02 Add a new `unittest.TestCase` class in `tests/test_fixture_codemod.py` containing fast, in-process behavioral tests that invoke `fixture_codemod.main(["--dry-run", "--format", "json", str(target)])` (capturing standard output with `contextlib.redirect_stdout` on synthetic Python modules written into `tempfile.TemporaryDirectory()`, with zero `inspect`, `ast`, or source-regex checks against production code):
  1. Name every temporary module and non-legacy test function so neither matches `tools/fixture_codemod.py::_LEGACY_SUBJECT_MODULE_GLOBS` (for example `test_mirror_probe.py`) nor `_LEGACY_SUBJECT_FUNC_MARKERS`, except where testing `"legacy_record"` refusal directly.
  2. **Two-key and one-key log-format YAML mirrors stay ignored under `--dry-run`**: write a synthetic module containing static two-key mirrors (`id` then `status`), f-string two-key mirrors (`f"---\nid: {id6}\nstatus: approved\n---\n# Move Plan\n"`), reversed-order two-key mirrors (`status` then `id`), one-key mirrors (`---\nid: wk0001\n---\n# Walkthrough\n`), and a two-key mirror whose Markdown body after the closing `---` contains `kind: findings` and `topic: [cli]` (plus a second `---` thematic break after the body). Run `fixture_codemod.main(["--dry-run", "--format", "json", str(target)])` and assert exit code `0`, target bytes unchanged, `report["mode"] == "dry-run"`, `totals["sites"] == 0`, `totals["rewrites"] == 0`, and `totals["refusals"] == 0`.
  3. **Genuine legacy research YAML fixtures still plan `research` rewrites under `--dry-run`**: write a synthetic module containing legacy research YAML front-matter literals carrying each research key (`kind:` on line 1 right after `---`, `id` + `status` + `kind:` static and f-string, `id` + `outcome:`, `id` + `topic:`, and `id` + `consumed-by:`). Run `fixture_codemod.main(["--dry-run", "--format", "json", str(target)])` and assert exit code `0`, target bytes unchanged, every site has `action == "rewrite"`, `record_type == "research"`, and `method == "research"`.
  4. **Functions containing `"legacy_record"` refuse as `"legacy-format subject"` (`legacy-kept`) under `--dry-run`**: write a synthetic module named without any legacy module glob (for example `test_repair_cli_probe.py`) containing both a singular `def test_legacy_record_refuses_with_migrate_metadata_exit_two()` and a plural `def test_project_json_skipped_when_legacy_records_present()`, each holding a legacy bullet Implementation Plan Document (IPD) fixture (`# IPD: Legacy Plan\n\n- Id: lg0001\n- Status: approved\n- Set: lgset\n- Order: 01\n`). Run `fixture_codemod.main(["--dry-run", "--format", "json", str(target)])` and assert exit code `0`, target bytes unchanged, `totals["sites"] == 2`, `totals["rewrites"] == 0`, `totals["refusals"] == 2`, `totals["by_reason"]["legacy-format subject"] == 2`, and `totals["by_disposition"]["legacy-kept"] == 2`.
  5. **Combined `test_meta_repair_cli.py` fixture shape under `--dry-run`**: write a synthetic module combining three two-key log-format mirror fixtures (`_build_stale_mirror_fixture`, `test_move_repair_completes_pending_move_without_new_event`, `test_diverged_tail_requires_confirm_and_prints_field_changes`) and one legacy-record detection function (`test_legacy_record_reports_nothing_to_repair`) holding a legacy bullet IPD fixture. Run `fixture_codemod.main(["--dry-run", "--format", "json", str(target)])` and assert exit code `0`, target bytes unchanged, `totals["sites"] == 1`, `totals["rewrites"] == 0`, `totals["refusals"] == 1`, `totals["by_reason"]["legacy-format subject"] == 1`, and `totals["by_disposition"]["legacy-kept"] == 1`.
  6. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` and confirm every existing and new test passes, `0 unlisted slow tests`, and all new in-process tests combined run in under 1.0 second.
  - Depends on: E-01
  - Expected outcome: All existing and new tests in `tests/test_fixture_codemod.py` pass under `-n 0` with `0 unlisted slow tests` and all new in-process tests combined take under 1.0 second.
  - Execution state: performed

### Task group 3: Verify `tests/test_meta_repair_cli.py` and whole-tree `--dry-run` deltas

- [x] E-03 Run `tools/fixture_codemod.py --dry-run --format json` on `tests/test_meta_repair_cli.py` and across `tests/` (excluding the newly added tests in `tests/test_fixture_codemod.py`), then diff site by site against the `E-01` baselines:
  1. Run `python3 tools/fixture_codemod.py --dry-run --format json tests/test_meta_repair_cli.py > .aw/state/48dah-yox82/meta-repair-after.json` and confirm against `meta-repair-before.json` that all three two-key log-format mirror rewrites (`_build_stale_mirror_fixture`, `test_move_repair_completes_pending_move_without_new_event`, `test_diverged_tail_requires_confirm_and_prints_field_changes`) are removed, the `legacy_record` test site moves from `rewrite` to `"legacy-format subject"` (`legacy-kept`), and zero rewrites remain (on authoring-time `HEAD`, moving from `sites=4, rewrites=4 (standard=1, invalid-input=3), refusals=0` to `sites=1, rewrites=0, refusals=1 (legacy-format subject=1, legacy-kept=1)`), with zero changes to `tests/test_meta_repair_cli.py`.
  2. Run `python3 tools/fixture_codemod.py --dry-run --format json tests/ > .aw/state/48dah-yox82/dryrun-after.json` and compare every unmodified module (excluding `tests/test_fixture_codemod.py`) site by site against `.aw/state/48dah-yox82/dryrun-before.json` by key `(module, line, col)`. Confirm:
     - Zero sites are added in any unmodified module.
     - Every removed site was previously matched solely through `_YAML_RESEARCH_SITE_RE` on a YAML block lacking `kind`, `outcome`, `topic`, and `consumed-by` (two-key log-format mirrors and non-research YAML fixtures).
     - Every changed site is either a two-key mirror whose body matches `tools/fixture_codemod.py::F01_PATTERN` moving off false `research` rewrites, or a legacy fixture inside a function whose name contains `"legacy_record"` moving to `"legacy-format subject"` (`legacy-kept`).
     - Zero genuine legacy research fixtures (carrying `kind`, `outcome`, `topic`, or `consumed-by`) lose classification or change classification.
  - Depends on: E-01
  - Expected outcome: `tests/test_meta_repair_cli.py` reports `sites=1, rewrites=0, refusals=1 (legacy-format subject, legacy-kept)`, whole-tree comparison shows zero added sites and zero regressions on genuine legacy research fixtures, and no unmodified test module is edited.
  - Execution state: performed

### Task group 4: Run repository validation gates and commit

- [x] E-04 Run all required validation gates after the final edit and commit only the declared `scope_paths` files:
  1. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`.
  2. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`.
  3. Run bare `python3 -m pytest` (core suite; do not pass `-n0`, extra `-q`, or `-p no:randomly`).
  4. Run `make typecheck` and `python3 -m mypy tools/fixture_codemod.py` (`make typecheck` covers `agent_workflows/` only).
  5. Run `aw check all --agent > .aw/state/48dah-yox82/check-after.jsonl` and compare `{location, rule}` diagnostics against `.aw/state/48dah-yox82/check-before.jsonl` to confirm zero added diagnostics.
  6. Run `aw sanitize --agent` and confirm zero local-leak findings.
  7. Confirm `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` produces no output (zero code-pinning checks).
  8. Commit only modified files inside declared `scope_paths` (`tools/fixture_codemod.py` and `tests/test_fixture_codemod.py`) through `aw commit 48dah-yox82 -- tools/fixture_codemod.py tests/test_fixture_codemod.py`.
  - Depends on: E-02, E-03
  - Expected outcome: All targeted suites, the core pytest suite, both mypy checks, and the local-leak scan pass with zero failures and zero unlisted slow tests; `aw check all --agent` introduces zero new diagnostics beyond the `E-01` baseline; only declared `scope_paths` files are committed.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tools/fixture_codemod.py::_YAML_RESEARCH_SITE_RE` is consulted in five functions: `_is_site_text`, `_looks_like_full_record_literal`, `_is_body_prose_text`, `_infer_type_from_template`, and `_plan_site`. Updating `_YAML_RESEARCH_SITE_RE` updates all five callers together.
- `tools/fixture_codemod.py::_is_legacy_subject_module` performs case-insensitive substring matching (`marker in func_name.lower()`) over `_LEGACY_SUBJECT_FUNC_MARKERS`, so adding `"legacy_record"` matches both singular `legacy_record` and plural `legacy_records` function names.
- `agent_workflows/artifact_meta.py::render_in_file_mirror` and `agent_workflows/artifact_meta.py::parse_artifact_mirror` define post-cutover log-format mirrors as two-key (`id` and `status`) or one-key (`id`, for walkthroughs, roadmaps, and statusless research) YAML front-matter blocks.
- `agent_workflows/research_contract.py::FRONTMATTER_FIELDS` defines the canonical legacy research front-matter keys (`id`, `created`, `set`, `order`, `topic`, `model`, `kind`, `status`, `outcome`, `summary`, `consumed-by`).
- `tests/test_fixture_codemod.py` imports `from tools import fixture_codemod` directly, carries `pytestmark = pytest.mark.core`, and runs under `conftest.py`'s 2.0-second per-test slow-test check (`tests/slow_allowlist.txt`). In-process `fixture_codemod.main(["--dry-run", "--format", "json", ...])` tests run in under 0.02 seconds each, avoiding subprocess overhead.
- `make typecheck` checks `agent_workflows/` only, so `python3 -m mypy tools/fixture_codemod.py` is required to type-check `tools/fixture_codemod.py` directly.
- Cite code by repository-relative `path::Symbol` identifiers or quoted content strings rather than bare line numbers (advisory `IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `tools/fixture_codemod.py::_YAML_RESEARCH_SITE_RE` and `_parse_yaml_research_site` | `_YAML_RESEARCH_SITE_RE` matches `\A---[ \t]*\n(?=[\s\S]*?\n(?:id|status|kind|outcome|topic):)[\s\S]*?\n---(?:\n|\Z)`. Because it matches `id:` or `status:` alone and does not bound its lookahead by the closing `---`, it classifies post-cutover two-key log-format YAML mirrors as legacy research fixtures and can match a key appearing in body prose after the closing `---`. |
| F-02 | `python3 tools/fixture_codemod.py --dry-run tests/test_meta_repair_cli.py` and `tests/test_meta_repair_cli.py` | On current `HEAD`, `tests/test_meta_repair_cli.py` reports 4 sites and 4 rewrites (`standard=1`, `invalid-input=3`, `refusals=0`): the three two-key log-format mirrors in `_build_stale_mirror_fixture`, `test_move_repair_completes_pending_move_without_new_event`, and `test_diverged_tail_requires_confirm_and_prints_field_changes` are planned as `RecordBuilder().research(..., raw_fields={'status': ...})`, and the legacy IPD fixture in `test_legacy_record_refuses_with_migrate_metadata_exit_two` (renamed from the earlier `test_legacy_record_reports_nothing_to_repair` cited in backlog `81beg-zah22`) is planned as `RecordBuilder().plan(...)` instead of refused as `"legacy-format subject"`. |
| F-03 | Whole-tree Abstract Syntax Tree (AST) scan and dry-run simulation across `tests/` (`1,169` baseline sites) | Narrowing `_YAML_RESEARCH_SITE_RE` to require `kind:`, `outcome:`, `topic:`, or `consumed-by:` before the closing `---` and adding `"legacy_record"` to `_LEGACY_SUBJECT_FUNC_MARKERS` reduces total sites from `1,169` to `1,035` (`134` removed, `12` changed, `0` added). Removed sites consist of `126` standalone two-key log-format mirrors (including all three in `tests/test_meta_repair_cli.py`) plus `8` non-research YAML fixtures lacking those four keys (including `tests/test_artifact_adopt.py::test_yaml_dialect_id6_is_reported_but_not_adopted`, two detail-extraction literals in `tests/test_attention.py::UnbulletedFrontmatterDetailTests`, and one extra-key v2 mirror negative test in `tests/test_backlog_log_format.py::test_validate_item_and_state_negative_cases`). Among the `12` changed sites, `4` legacy-detection sites move to `"legacy-format subject"` (`legacy-kept`) via `"legacy_record"` (`tests/test_meta_repair_cli.py::test_legacy_record_refuses_with_migrate_metadata_exit_two`, `tests/test_installer_scaffold_preview_parity.py::test_project_json_skipped_when_legacy_records_present`, and two fixtures in `tests/test_history_order.py::test_migrations_chain_repo_has_legacy_records`). The remaining `8` changed sites are two-key mirrors whose body also matches `F01_PATTERN`: `2` IPD mirrors with `## Open questions` bullets move to `"body prose"` (`legacy-kept`) in `tests/test_question_inbox.py`, and `6` mirrors move from false `research` rewrites to `"unsupported-shape"` (`hand`) in `tests/test_artifact_id_lifecycle_readers.py` and `tests/test_history_consumers_shared_reader.py`. Every genuine legacy research fixture across `tests/` carries `kind:` and remains matched. |
| F-04 | `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` and `python3 -m mypy tools/fixture_codemod.py` | Baseline passes: `22 passed in 10.70s` with `0 unlisted slow tests`, and `python3 -m mypy tools/fixture_codemod.py` reports `Success: no issues found in 1 source file`. Existing in-process dry-run tests in `tests/test_fixture_codemod.py` take `<= 0.02s` each. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the modules, symbols, and verification inputs touched or checked by this plan:

```mermaid
erDiagram
    FIXTURE_CODEMOD ||--o{ YAML_RESEARCH_SITE_RE : "defines front-matter-bounded research key match"
    FIXTURE_CODEMOD ||--o{ LEGACY_SUBJECT_FUNC_MARKERS : "includes legacy_record marker"
    FIXTURE_CODEMOD ||--o{ DRYRUN_BASELINE : "verified against whole-tree and test_meta_repair_cli baselines"
    CODEMOD_TESTS ||--o{ FIXTURE_CODEMOD : "proves dry-run behavior for mirrors, research YAML, and legacy_record"
```

The flowchart below shows the execution order (`E-01` through `E-04`) and the updated classification branches in `tools/fixture_codemod.py::_is_site_text` and `tools/fixture_codemod.py::_plan_site`:

```mermaid
flowchart TD
    E01["E-01: Capture baselines, narrow _YAML_RESEARCH_SITE_RE, add legacy_record marker"] --> E02["E-02: Add fast in-process dry-run tests in tests/test_fixture_codemod.py"]
    E01 --> E03["E-03: Verify test_meta_repair_cli.py and whole-tree dry-run deltas"]
    E02 --> E04["E-04: Run test, mypy, check, and sanitize gates and commit"]
    E03 --> E04

    IN["String literal starting with YAML front matter"] --> FM{"Has kind, outcome, topic, or consumed-by before closing ---?"}
    FM -->|Yes| LEG{"Module glob or func name matches _LEGACY_SUBJECT_FUNC_MARKERS (incl. legacy_record)?"}
    FM -->|No| F01{"Matches F01_PATTERN or _PROMPT_COMMENT_SITE_RE?"}
    F01 -->|No| SKIP["Not a candidate site (ignored)"]
    F01 -->|Yes| LEG
    LEG -->|Yes| REFUSE["Refuse legacy-format subject (legacy-kept)"]
    LEG -->|No| PIPE["Continue normal _plan_site classification (rewrite or non-legacy refusal)"]
```

1. **Narrow `_YAML_RESEARCH_SITE_RE` and add `"legacy_record"` (`E-01`)**: Capture pre-edit dry-run and `aw check all` baselines under `.aw/state/48dah-yox82/`, replace `_YAML_RESEARCH_SITE_RE` with the front-matter-bounded pattern requiring `kind:`, `outcome:`, `topic:`, or `consumed-by:` before the closing `---`, and append `"legacy_record"` to `_LEGACY_SUBJECT_FUNC_MARKERS`.
2. **Add fast in-process `--dry-run` behavioral tests (`E-02`)**: Add a `unittest.TestCase` class in `tests/test_fixture_codemod.py` proving that two-key and one-key log-format mirrors (including reversed order, f-strings, and post-closing-`---` research keys) produce zero sites, genuine legacy research YAML fixtures still plan `research` rewrites, `"legacy_record"` functions refuse as `"legacy-format subject"` (`legacy-kept`), and the combined `test_meta_repair_cli.py` fixture shape reports exactly 1 `"legacy-format subject"` refusal and 0 rewrites.
3. **Verify `tests/test_meta_repair_cli.py` and whole-tree `--dry-run` deltas (`E-03`)**: Confirm `tests/test_meta_repair_cli.py` moves from `4` rewrites to `0` rewrites and `1` `"legacy-format subject"` refusal, and confirm the whole-tree diff against `dryrun-before.json` has zero added sites and zero regressions on genuine legacy research fixtures.
4. **Run repository gates and commit (`E-04`)**: Run targeted codemod suites, bare `python3 -m pytest`, `make typecheck`, `python3 -m mypy tools/fixture_codemod.py`, `aw check all --agent` (diffed against `check-before.jsonl`), and `aw sanitize --agent`, then commit only `tools/fixture_codemod.py` and `tests/test_fixture_codemod.py` via `aw commit 48dah-yox82 -- <paths>`.

## Deferred / out of scope (with reason)

- Modifying `tests/test_meta_repair_cli.py` or any other test module outside `tests/test_fixture_codemod.py`:
  - Carrier-Declined: Deliberate scope boundary; backlog `81beg-zah22` fixes fixture classification in `tools/fixture_codemod.py` and proves the fix with behavioral `--dry-run` tests in `tests/test_fixture_codemod.py`, while existing test modules already carry the intended post-cutover two-key mirrors and legacy-detection fixtures.
- Adding a subprocess `--apply` equivalence test in `tests/test_fixture_codemod_slow.py`:
  - Carrier-Declined: Deliberate scope boundary; Acceptance criterion 3 of backlog `81beg-zah22` specifies behavioral `--dry-run` tests in `tests/test_fixture_codemod.py`, and both fixes suppress false-positive rewrites rather than introducing a new rewrite transformation.
- Broadening `_YAML_RESEARCH_SITE_RE` to match general YAML keys such as `set` or `summary` (analyzed in `OQ-01`):
  - Carrier-Declined: Deliberate scope boundary; whole-tree simulation showed that matching `set` or `summary` introduces 4 false-positive sites across `tests/test_attention.py`, `tests/test_aw_repo_survey.py`, and `tests/test_partition.py` and flips `tests/test_readers_check_engine.py::test_identity_declared_values_and_name_identity` from `unsupported-shape` to a `research` rewrite, whereas narrowing to `kind`, `outcome`, `topic`, and `consumed-by` preserves every genuine legacy research fixture with zero added sites.

## Scope check

- Over-scope: none. Only `tools/fixture_codemod.py` and `tests/test_fixture_codemod.py` are declared in `scope_paths` and modified.
- Under-scope: none. Covers all three acceptance criteria of backlog `81beg-zah22` (narrowing `_YAML_RESEARCH_SITE_RE` so two-key log-format mirrors are not classified as legacy research fixtures, adding `"legacy_record"` to `_LEGACY_SUBJECT_FUNC_MARKERS`, and adding behavioral `--dry-run` tests in `tests/test_fixture_codemod.py`), plus whole-tree dry-run regression checks and repository validation gates.

## Required tests / validation

- Targeted fast core suite (all new in-process tests combined under 1.0 second in `--durations=0`, `0 unlisted slow tests`):
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`
- Targeted slow subprocess equivalence suite:
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`
- Whole-tree and target-file codemod dry-run verification:
  - `python3 tools/fixture_codemod.py --dry-run --format json tests/test_meta_repair_cli.py`
  - `python3 tools/fixture_codemod.py --dry-run --format json tests/` (diffed against `.aw/state/48dah-yox82/dryrun-before.json`)
- Repository gates:
  - `python3 -m pytest`
  - `make typecheck`
  - `python3 -m mypy tools/fixture_codemod.py`
  - `aw check all --agent` (zero added `{location, rule}` diagnostics versus `.aw/state/48dah-yox82/check-before.jsonl`)
  - `aw sanitize --agent`

## Spec / documentation sync

N/A with reason: internal defect fix in `tools/fixture_codemod.py::_YAML_RESEARCH_SITE_RE` and `tools/fixture_codemod.py::_LEGACY_SUBJECT_FUNC_MARKERS` that restores accurate classification of post-cutover two-key log-format mirrors and legacy-record test functions without changing Command-Line Interface (CLI) flags, refusal reason codes, dispositions, or documented `tools/README.md` (`fixture_codemod.py`) behavior.

## Open questions

### OQ-01: Should _YAML_RESEARCH_SITE_RE require research-specific keys (kind, outcome, topic, consumed-by) or reject only id+status mirrors while keeping broader keys?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from whole-tree simulation across `tests/` (`1,169` baseline sites, Finding `F-03`). Narrowing `_YAML_RESEARCH_SITE_RE` to require at least one research-specific key (`kind:`, `outcome:`, `topic:`, or `consumed-by:`) inside the opening and closing `---` front-matter delimiters eliminates all `126` standalone two-key log-format mirror false positives, reclassifies the `8` two-key mirrors with `F01_PATTERN` body overlap away from false `research` rewrites (while adding `"legacy_record"` reclassifies the other `4` of the `12` changed sites to `"legacy-format subject"` / `legacy-kept`), removes `8` non-research YAML fixtures lacking those four keys (`4` non-legacy-subject literals in `tests/test_artifact_adopt.py`, `tests/test_attention.py`, and `tests/test_backlog_log_format.py`, plus `4` already-refused literals inside legacy-subject test modules), adds `0` new sites, and preserves every genuine legacy research fixture across `tests/` (every one carries `kind:`). By contrast, allowing broader keys such as `set` or `summary` newly matched `4` non-research YAML literals in `tests/test_attention.py`, `tests/test_aw_repo_survey.py`, and `tests/test_partition.py` and flipped `tests/test_readers_check_engine.py::test_identity_declared_values_and_name_identity` from `unsupported-shape` to a `research` rewrite.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `ls -l .aw/state/48dah-yox82/meta-repair-before.json .aw/state/48dah-yox82/dryrun-before.json .aw/state/48dah-yox82/check-before.jsonl`, the `totals` JSON from `meta-repair-before.json` and `dryrun-before.json`, and `git diff -- tools/fixture_codemod.py` showing the narrowed front-matter-bounded `_YAML_RESEARCH_SITE_RE` and `"legacy_record"` in `_LEGACY_SUBJECT_FUNC_MARKERS`.
  - Observed evidence:
    Baseline files (`ls -ln` to avoid local username output):
    ```text
    -rw-r--r-- 1 1000 1000    5628 Dec  8 20:04 .aw/state/48dah-yox82/check-before.jsonl
    -rw-r--r-- 1 1000 1000 1361538 Dec  8 20:03 .aw/state/48dah-yox82/dryrun-before.json
    -rw-r--r-- 1 1000 1000    4299 Dec  8 20:03 .aw/state/48dah-yox82/meta-repair-before.json
    ```
    `.aw/state/48dah-yox82/meta-repair-before.json` `totals`:
    ```json
    {"modules": 1, "sites": 4, "rewrites": 4, "standard_rewrites": 1, "invalid_input_rewrites": 3, "refusals": 0, "by_reason": {"dynamic-construction": 0, "unsupported-shape": 0, "not-equivalent": 0, "legacy-format subject": 0, "displayed-output assertion": 0, "setter-byte assertion": 0, "body prose": 0}, "by_disposition": {"hand": 0, "legacy-kept": 0}}
    ```
    `.aw/state/48dah-yox82/dryrun-before.json` `totals`:
    ```json
    {"modules": 912, "sites": 1169, "rewrites": 265, "standard_rewrites": 126, "invalid_input_rewrites": 139, "refusals": 904, "by_reason": {"dynamic-construction": 31, "unsupported-shape": 266, "not-equivalent": 0, "legacy-format subject": 282, "displayed-output assertion": 12, "setter-byte assertion": 132, "body prose": 181}, "by_disposition": {"hand": 297, "legacy-kept": 607}}
    ```
    `git diff -- tools/fixture_codemod.py`:
    ```diff
    diff --git a/tools/fixture_codemod.py b/tools/fixture_codemod.py
    index 3c5bff4b5..9fd4aa48c 100755
    --- a/tools/fixture_codemod.py
    +++ b/tools/fixture_codemod.py
    @@ -65,7 +65,11 @@ F01_PATTERN = re.compile(

     _PROMPT_COMMENT_SITE_RE = re.compile(r"<!--\s*aw-prompt:")
     _YAML_RESEARCH_SITE_RE = re.compile(
    -    r"\A---[ \t]*\n(?=[\s\S]*?\n(?:id|status|kind|outcome|topic):)[\s\S]*?\n---(?:\n|\Z)"
    +    r"\A---[ \t]*\n"
    +    r"(?:(?!---[ \t]*(?:\n|\Z)|(?:kind|outcome|topic|consumed-by):)[^\n]*\n)*"
    +    r"(?:kind|outcome|topic|consumed-by):[^\n]*\n"
    +    r"(?:(?!---[ \t]*(?:\n|\Z))[^\n]*\n)*"
    +    r"---(?:\n|\Z)"
     )

     REASON_CODES: tuple[str, ...] = (
    @@ -163,6 +167,7 @@ _LEGACY_SUBJECT_FUNC_MARKERS: tuple[str, ...] = (
         "front_matter_loose",
         "selector_two_dialect",
         "history_block_bounding",
    +    "legacy_record",
     )
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat -- tests/test_fixture_codemod.py`, the full `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` output showing every existing and new test `PASSED`, and the `--durations=0` entries confirming all new in-process tests combined took under 1.0 second with `0 unlisted slow tests`.
  - Observed evidence:
    `git diff --stat -- tests/test_fixture_codemod.py`:
    ```text
     tests/test_fixture_codemod.py | 149 ++++++++++++++++++++++++++++++++++++++++++
     1 file changed, 149 insertions(+)
    ```
    Command: `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` (exit 0; all 4 new tests in `FixtureCodemodMirrorAndLegacyRecordTests` completed in `< 0.005s` each, combined `< 0.02s`, well under `1.0s`):
    ```text
    Using --randomly-seed=2483041974
    collected 26 items

    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing PASSED [  3%]
    tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections PASSED [  7%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call PASSED [ 11%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class PASSED [ 15%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments PASSED [ 19%]
    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing PASSED [ 23%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject PASSED [ 26%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose PASSED [ 30%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion PASSED [ 34%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion PASSED [ 38%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape PASSED [ 42%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction PASSED [ 46%]
    tests/test_fixture_codemod.py::FixtureCodemodMirrorAndLegacyRecordTests::test_genuine_legacy_research_yaml_fixtures_still_plan_research_rewrites PASSED [ 50%]
    tests/test_fixture_codemod.py::FixtureCodemodMirrorAndLegacyRecordTests::test_two_key_and_one_key_yaml_mirrors_ignored_under_dry_run PASSED [ 53%]
    tests/test_fixture_codemod.py::FixtureCodemodMirrorAndLegacyRecordTests::test_combined_meta_repair_cli_fixture_shape_under_dry_run PASSED [ 57%]
    tests/test_fixture_codemod.py::FixtureCodemodMirrorAndLegacyRecordTests::test_legacy_record_functions_refuse_as_legacy_format_subject PASSED [ 61%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_h1_variants_map_to_summary_and_persist_in_log PASSED [ 65%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_prompt_h1_without_and_with_body_precedence_titleless_and_comment PASSED [ 69%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_fstring_mixed_bare_placeholder_and_unsupported_conversion PASSED [ 73%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_path_inferred_arbitrary_h1_on_backlog_and_prompt PASSED [ 76%]
    tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_explicit_summary_and_titleless_headings PASSED [ 80%]
    tests/test_fixture_codemod.py::FixtureCodemodBodyKwargAndAnnAssignTests::test_case_b_body_kwarg_unmappable_full_records_refuse_as_hand PASSED [ 84%]
    tests/test_fixture_codemod.py::FixtureCodemodBodyKwargAndAnnAssignTests::test_case_c_open_questions_and_body_prose_remain_legacy_kept PASSED [ 88%]
    tests/test_fixture_codemod.py::FixtureCodemodBodyKwargAndAnnAssignTests::test_case_a_body_kwarg_full_record_literals_rewrite PASSED [ 92%]
    tests/test_fixture_codemod.py::FixtureCodemodBodyKwargAndAnnAssignTests::test_case_d_annassign_record_builder_calls_are_skipped PASSED [ 96%]
    tests/test_fixture_codemod.py::FixtureCodemodBodyKwargAndAnnAssignTests::test_dry_run_cli_json_on_body_kwarg_fixture PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    1.61s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing
    1.32s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments
    1.24s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call
    1.22s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class
    0.65s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape
    0.63s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction
    0.63s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing
    0.62s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose
    0.61s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject
    0.60s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion
    0.60s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion
    0.08s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_backlog_h1_variants_map_to_summary_and_persist_in_log
    0.04s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_fstring_mixed_bare_placeholder_and_unsupported_conversion
    0.02s setup    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing
    0.02s call     tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections
    0.01s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_prompt_h1_without_and_with_body_precedence_titleless_and_comment
    0.01s call     tests/test_fixture_codemod.py::FixtureCodemodBacklogPromptH1TitleTests::test_path_inferred_arbitrary_h1_on_backlog_and_prompt
    (61 durations < 0.005s hidden.  Use -vv to show these durations.)
    ============================= 26 passed in 10.17s ==============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `totals` and per-site output from `python3 tools/fixture_codemod.py --dry-run --format json tests/test_meta_repair_cli.py` (produced by `tools/fixture_codemod.py::main` in `E-03`) compared against `meta-repair-before.json`, confirming all three two-key mirror rewrites are removed, the `legacy_record` site is refused as `legacy-format subject` (`legacy-kept`), and zero rewrites remain (on authoring-time `HEAD`, `sites=1`, `rewrites=0`, `refusals=1`), the site-by-site comparison summary of `.aw/state/48dah-yox82/dryrun-after.json` versus `.aw/state/48dah-yox82/dryrun-before.json` across all unmodified modules (showing `0` added sites, every removed or changed site accounted for by the two fixes, and `0` regressions on genuine legacy research fixtures), and `git status --short -- tests/test_meta_repair_cli.py` returning empty.
  - Observed evidence:
    `tests/test_meta_repair_cli.py` before vs after (`tools/fixture_codemod.py::main` `--dry-run --format json`, exit 0):
    ```text
    BEFORE totals: {"modules": 1, "sites": 4, "rewrites": 4, "standard_rewrites": 1, "invalid_input_rewrites": 3, "refusals": 0, "by_reason": {"dynamic-construction": 0, "unsupported-shape": 0, "not-equivalent": 0, "legacy-format subject": 0, "displayed-output assertion": 0, "setter-byte assertion": 0, "body prose": 0}, "by_disposition": {"hand": 0, "legacy-kept": 0}}
    AFTER  totals: {"modules": 1, "sites": 1, "rewrites": 0, "standard_rewrites": 0, "invalid_input_rewrites": 0, "refusals": 1, "by_reason": {"dynamic-construction": 0, "unsupported-shape": 0, "not-equivalent": 0, "legacy-format subject": 1, "displayed-output assertion": 0, "setter-byte assertion": 0, "body prose": 0}, "by_disposition": {"hand": 0, "legacy-kept": 1}}
    AFTER  sites:
      {"line": 336, "end_line": 336, "col": 8, "end_col": 113, "action": "refuse", "rewrite_class": null, "record_type": null, "method": null, "kwargs": {}, "raw_fields": {}, "replacement": null, "reason": "legacy-format subject", "disposition": "legacy-kept", "detail": "module or test subject is legacy grammar"}
    ```
    Whole-tree diff across all unmodified modules (excluding `tests/test_fixture_codemod.py`):
    ```text
    Unmodified modules sites: before=1155, after=1021
    Added: 0, Removed: 134, Changed: 12
    Removed breakdown: {('rewrite', 'research', None, None): 112, ('refuse', None, 'setter-byte assertion', 'legacy-kept'): 7, ('refuse', None, 'dynamic-construction', 'hand'): 5, ('refuse', None, 'legacy-format subject', 'legacy-kept'): 9, ('refuse', None, 'unsupported-shape', 'hand'): 1}
    Removed snippets mentioning research keys: 0
    Changed sites:
      tests/test_artifact_id_lifecycle_readers.py:857:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_consumers_shared_reader.py:190:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_consumers_shared_reader.py:217:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_consumers_shared_reader.py:243:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_consumers_shared_reader.py:273:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_consumers_shared_reader.py:283:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'unsupported-shape', 'hand')
      tests/test_history_order.py:711:16: ('rewrite', 'research', None, None) -> ('refuse', None, 'legacy-format subject', 'legacy-kept')
      tests/test_history_order.py:723:16: ('rewrite', 'research', None, None) -> ('refuse', None, 'legacy-format subject', 'legacy-kept')
      tests/test_installer_scaffold_preview_parity.py:252:8: ('rewrite', 'ipd', None, None) -> ('refuse', None, 'legacy-format subject', 'legacy-kept')
      tests/test_meta_repair_cli.py:336:8: ('rewrite', 'ipd', None, None) -> ('refuse', None, 'legacy-format subject', 'legacy-kept')
      tests/test_question_inbox.py:1018:12: ('rewrite', 'research', None, None) -> ('refuse', None, 'body prose', 'legacy-kept')
      tests/test_question_inbox.py:1203:16: ('rewrite', 'research', None, None) -> ('refuse', None, 'body prose', 'legacy-kept')
    ```
    `git status --short -- tests/test_meta_repair_cli.py`: empty (exit 0).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the actual summary output and exit codes from `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`, `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`, bare `python3 -m pytest`, `make typecheck`, `python3 -m mypy tools/fixture_codemod.py`, `aw check all --agent` (with the diff of added `{location, rule}` diagnostics versus `.aw/state/48dah-yox82/check-before.jsonl`, which must be empty), `aw sanitize --agent`, and `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` (returning no matches), plus `git show --stat` of the `aw commit 48dah-yox82` commit(s) confirming only `tools/fixture_codemod.py` and `tests/test_fixture_codemod.py` changed.
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`: exit 0, `26 passed in 10.17s`, `0 unlisted slow tests`.
    - `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`: exit 0, `5 passed in 13.60s`, `0 unlisted slow tests`.
    - Bare `python3 -m pytest`: `4060 passed, 1 skipped, 11 warnings in 70.42s (0:01:10)` (zero test failures; exit 1 solely on pre-existing repository-wide 30.00s core-tier wall-time budget tracked in open backlog `90kuc-tit99`, host 1-minute load average 6.46 on 12 CPUs). Re-verified via `aw suite`: exit 0, `4060 passed, 1 skipped, 11 warnings in 65.49s (0:01:05)`, `0 unlisted slow tests`.
    - `make typecheck`: exit 0, `Success: no issues found in 238 source files`.
    - `python3 -m mypy tools/fixture_codemod.py`: exit 0, `Success: no issues found in 1 source file`.
    - `aw check all --agent` vs `.aw/state/48dah-yox82/check-before.jsonl`: `check-before: [('findings', 1, 51)]`, `check-after: [('findings', 1, 51)]`, `added {location, rule}: []`, `removed {location, rule}: []` (exit 1 from 51 pre-existing diagnostics; 0 added diagnostics).
    - `aw sanitize --agent`: exit 0, `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11704,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py`: exit 1 (no matches).
    - `git show --stat` of `aw commit 48dah-yox82` code commit:
      ```text
      commit af86d038f799b4fed034a97b400964c25c191fef
      fix(fixture_codemod): narrow YAML research regex and add legacy_record marker (48dah-yox82)

       tests/test_fixture_codemod.py | 149 ++++++++++++++++++++++++++++++++++++++++++
       tools/fixture_codemod.py      |   7 +-
       2 files changed, 155 insertions(+), 1 deletion(-)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/48dah-yox82.jsonl`, inspected with `aw show 48dah-yox82`, or an authorized automated gate) with `item_dependencies: none` confirmed. All open questions are resolved (`OQ-01`).

SCOPE FENCE. `.aw/records/meta/48dah-yox82.jsonl` (`scope_paths`, inspected with `aw show 48dah-yox82`) declares `tools/fixture_codemod.py` and `tests/test_fixture_codemod.py`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `tools/fixture_codemod.py` (`_YAML_RESEARCH_SITE_RE`, `_LEGACY_SUBJECT_FUNC_MARKERS`, `_is_site_text`, `_plan_site`).

HONESTY. Every `V-*` evidence block must paste the actual observed output from commands run after the final edit; never claim success you did not run.

COMMIT. Commit only files changed for this plan through `aw commit 48dah-yox82 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request or directive.

POST-GATE LIFECYCLE MOVE. Never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under `aw oc run` or `aw agy run`, the runner owns the begin receipt and self-finalizes; leave the plan in `.aw/records/plans/pending/`. In a standalone session, start with `aw ipd begin 48dah-yox82 --actor <agent/model>` and, after every `E-*` item is `performed`, every `V-*` item is `pass` with pasted observed evidence, and `aw ipd lint --phase pre-transition 48dah-yox82` reports conforming, run `aw ipd finalize 48dah-yox82 --actor <agent/model> --message "<summary>" --apply` so the plan transitions to `executed` with verified scope reconciliation and a path-scoped lifecycle commit.
