---
id: 72qoh-duz54
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/72qoh-duz54.jsonl; use `aw show 72qoh-duz54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Preserve Concern and Scope bullets in fixture_codemod._plan_site

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`tools/fixture_codemod.py::_plan_site` currently skips `Concern` and `Scope` bullets on Implementation Plan Document (IPD) fixtures because those two fields are body sections rather than entries in `agent_workflows/artifact_meta.py::registry_fields("ipd")`. In the current log-format record builder (`tests/record_builder.py::RECORD_FORMAT == "log"`), `tests/record_builder.py::RecordBuilder.plan` already preserves `Concern` and `Scope` passed via `raw_fields={"Concern": ..., "Scope": ...}` by inserting `## Concern` and `## Scope` body sections ahead of `## Goal` through `tests/record_builder.py::_apply_raw_fields_to_text` and `tests/record_builder.py::_upsert_body_section_before_goal`. Because `_plan_site` hits `continue` and discards both bullets instead of emitting them into `raw_fields`, rewritten IPD test fixtures silently lose their `Concern` and `Scope` text and fail apply-time equivalence (`not-equivalent` refusal) whenever a test checks that text. At the authoring commit `39400b74c`, 54 test modules carried `"- Concern: "` or `"- Scope: "` literals. Executed plan `36koq-piq50` moved most of them onto `RecordBuilder(..., raw_fields=...)` by hand; at current review HEAD, 12 test modules still match, including two legacy-format IPD sites (`tests/test_check_engine.py::_LEGACY_BODY` and `tests/test_cutover_log_lifecycle_and_hooks.py`) that reach `_plan_site`'s rewrite path and currently lose `Concern` and `Scope`. The defect remains live for every future codemod run over an IPD fixture.

## Scope

IN: (1) update `tools/fixture_codemod.py::_plan_site` to preserve `Concern` and `Scope` bullets on `inferred_type == "ipd"` fixtures by emitting canonical `"Concern"` and `"Scope"` entries into `raw_fields` without setting `has_invalid_input` (keeping `rewrite_class == "standard"` when no invalid field is present); (2) add a fixture module `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt` containing static, lowercase plus mixed f-string, single-placeholder f-string, invalid-sibling, and non-IPD sites whose assertions pass on both the legacy literal and the log-format `RecordBuilder.plan(..., raw_fields=...)` rewrite; (3) add fast in-process core-tier behavioral tests in `tests/test_fixture_codemod.py` covering `--dry-run --format json` output, rendered `RecordBuilder().plan` `## Concern` and `## Scope` body sections, lowercase label normalization, mixed and single-variable f-string expressions, coexistence with invalid fields, and non-IPD record isolation with `0 unlisted slow tests`; and (4) add a subprocess `--apply` equivalence and rewritten-suite pytest test in `tests/test_fixture_codemod_slow.py` with its node ID documented in `tests/slow_allowlist.txt`. OUT: changing `tests/record_builder.py::RecordBuilder.plan` or `agent_workflows/ipd_authoring.py::build_skeleton`, adding `- Concern:` or `- Scope:` to `tools/fixture_codemod.py::F01_PATTERN`, rewriting repository test modules (`36koq-piq50` and batch plans), or addressing sibling backlog items `96pah-woy68` and `78puf-pox35`.

## Goal

Ensure `tools/fixture_codemod.py::_plan_site` preserves `Concern` and `Scope` metadata bullets on IPD fixtures through `RecordBuilder.plan(..., raw_fields=...)` instead of dropping them, so rewritten IPD test fixtures emit `## Concern` and `## Scope` body sections ahead of `## Goal`, keep `rewrite_class == "standard"`, preserve fixture text, and avoid `not-equivalent` refusals.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Preserve IPD Concern and Scope bullets in the codemod

- [x] E-01 Update `tools/fixture_codemod.py::_plan_site` where `norm in ("concern", "scope") and inferred_type == "ipd"` so it maps `norm` to canonical key `"Concern"` or `"Scope"` and sets `raw_fields_code[canon_label] = vexpr.code` before continuing. Do not set `has_invalid_input = True` for `Concern` or `Scope`, so valid IPD fixtures stay `rewrite_class == "standard"` while any invalid sibling field (such as `- Status: EXECUTED`) still sets `has_invalid_input = True` and coexists in `raw_fields`. Replace the branch's comment `# Template-owned IPD skeleton bullets (not in REGISTRY["ipd"]).` with one stating that `Concern` and `Scope` are body sections (not in `REGISTRY["ipd"]`) and travel through `raw_fields` so `RecordBuilder.plan` preserves them as `## Concern` and `## Scope` sections. Confirm `tools/fixture_codemod.py::F01_PATTERN` and non-IPD handling remain unchanged: a `- Concern:` bullet on a spec still refuses with `unsupported-shape` ("unknown field 'Concern' for record type 'spec'").
  - Depends on: none
  - Expected outcome: `tools/fixture_codemod.py::_plan_site` emits `raw_fields={'Concern': ..., 'Scope': ...}` (for static strings, mixed f-strings, single-placeholder f-strings, and lowercase `- concern:`/`- scope:` bullets) with `rewrite_class == "standard"`, so `tests/record_builder.py::RecordBuilder.plan` renders `## Concern` and `## Scope` body sections ahead of `## Goal` via `tests/record_builder.py::_apply_raw_fields_to_text` and `tests/record_builder.py::_upsert_body_section_before_goal`.
  - Execution state: performed

### Task group 2: Add behavioral fixture, core tests, and slow equivalence proof

- [x] E-02 Add `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt` (never named `test_*.py` under `tests/fixtures/`) and fast in-process core-tier behavioral tests in `tests/test_fixture_codemod.py` (using zero `inspect`, `ast`, or production source regex reads per `GUIDING_PRINCIPLES` P16):
  1. The fixture module contains exactly four F-01 sites, each a string literal bound to `text` inside its own `test_*` function. Each function asserts on `text` so the assertions pass both on the original legacy literal and on the log-format `RecordBuilder().plan(..., raw_fields=..., text_only=True)` rewrite (where `Concern` and `Scope` appear as `## Concern` and `## Scope` body sections and `artifact_meta.read_text(text, record_type="ipd").fields` exposes only the two-key YAML mirror `id` and `status`), while failing if `Concern` or `Scope` text is dropped:
     - Site (i): a static IPD with `- Id:`, `- Status: draft`, `- Set:`, `- Order:`, and distinct `- Concern:` and `- Scope:` values, asserting `st = artifact_meta.read_text(text, record_type="ipd")`, `st.id6`, `st.status == "draft"`, and that both the literal `Concern` value and the literal `Scope` value appear in `text`.
     - Site (ii): an IPD using a lowercase mixed f-string `f"- concern: Lowercase concern for {tag}.\n"` and a single-placeholder `f"- Scope: {scope_var}\n"`, asserting `st.id6`, `st.status`, and that both the rendered concern string and `scope_var` appear in `text`.
     - Site (iii): an IPD with invalid `- Status: EXECUTED` and a distinct `- Concern:` value, asserting `st.id6`, `st.legacy_raw_status == "EXECUTED"`, and that the concern value appears in `text`.
     - Site (iv): a spec carrying `- Concern:`, asserting `st = artifact_meta.read_text(text, record_type="spec")`, `st.id6`, `st.status`, and that the concern value appears in `text`.
     Do NOT assert `artifact_meta.read_text(...).fields["concern"]`, `authoring_placeholders_resolved(text)`, or `C_DRAFT_READY` on these text-only sites: under log format (`tests/record_builder.py::RECORD_FORMAT == "log"`), `read_text` returns only mirror keys (`id`, `status`) and `build_skeleton` keeps body `TODO` markers unless `body=` replaces them, so those assertions would fail on the rewrite and cause `not-equivalent` refusals. These fixture assertions execute when E-03 runs the codemod's `--apply` equivalence proof and nested pytest.
  2. In `tests/test_fixture_codemod.py`, add fast in-process tests (calling `tools/fixture_codemod.py::main(["--dry-run", "--format", "json", str(target)])` with stdout captured, or `analyze_module` plus `aggregate_results("dry-run", [mod_res])`, on a temporary copy of the fixture; add no new subprocess spawn because the unmodified baseline already measured `11 passed in 10.68s` under `-n 0`):
     - Assert from the dry-run JSON report: `totals["sites"] == 4`, `totals["rewrites"] == 3`, `totals["standard_rewrites"] == 2`, `totals["invalid_input_rewrites"] == 1`, `totals["refusals"] == 1`; sites (i) and (ii) have `rewrite_class == "standard"` and `raw_fields` keys `{"Concern", "Scope"}` (site (ii) with `"Concern"` as the mixed f-string expression and `"Scope"` as `scope_var`, proving lowercase normalization and both f-string forms); site (iii) has `rewrite_class == "invalid-input"` and `raw_fields` keys `{"Status", "Concern"}`; site (iv) refuses with `reason == "unsupported-shape"`; and the staged target file is byte-identical afterwards.
     - Evaluate site (i)'s static `replacement` string in an isolated dict containing only `{"RecordBuilder": RecordBuilder}` and assert that the rendered log-format text contains `"## Concern\n\n<concern value>"` and `"## Scope\n\n<scope value>"` ahead of `"## Goal"`, and contains neither `"- Concern:"` nor `"- Scope:"`.
  3. Run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` and confirm every test passes with `0 unlisted slow tests` (all new in-process tests under 0.5 s, well below the 2 s slow-test threshold).
  - Depends on: E-01
  - Expected outcome: `tests/test_fixture_codemod.py` passes all existing and new tests under `-n 0` with `0 unlisted slow tests` and negligible wall-time overhead (< 0.5 s for the new in-process tests).
  - Execution state: performed

- [x] E-03 Add a subprocess `--apply` equivalence test in `tests/test_fixture_codemod_slow.py`, modeled on `test_case_h_rewritten_fixture_module_tests_pass`, that stages `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt` with `_stage_fixture_in_temp_repo` and runs `_run_codemod(repo, "--apply", "--format", "json", <target>)`. Assert `returncode == 0`; `totals["sites"] == 4`, `totals["rewrites"] == 3`, `totals["standard_rewrites"] == 2`, `totals["invalid_input_rewrites"] == 1`, `totals["refusals"] == 1`, and `totals["by_reason"]["not-equivalent"] == 0`; `modules[0]["changed"]` and `modules[0]["proof"]["equivalent"]` are `True` and `before_hash == after_hash`; the rewritten file contains `RecordBuilder().plan(`, `'Concern':`, and `'Scope':`, and still contains the spec literal; and a nested `python3 -m pytest -o addopts= -m "" -p no:randomly -n 0 -v <rewritten target>` run from `support.REPO_ROOT` with `support.pinned_env()` exits 0 with all four fixture tests passing. Record the new node ID in `tests/slow_allowlist.txt` beside `test_case_g` and `test_case_h`. Reference measurement from Round 2 review (isolated temp-dir probe, no repository writes): the unpatched tool refuses sites (i) through (iii) as `not-equivalent` (`rewrites=0`, `not-equivalent=3`); the patched tool rewrites all three with zero `not-equivalent` and all 4 nested tests passing.
  - Depends on: E-02
  - Expected outcome: `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` passes with zero `not-equivalent` refusals and zero unlisted slow-test warnings.
  - Execution state: performed

### Task group 3: Validate repository gates and commit

- [x] E-04 After the final edit, run every repository gate: `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`, `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`, bare `python3 -m pytest`, `make test-all`, `make typecheck` (covers `agent_workflows/` only, serving as a no-regression gate here), and `aw sanitize --agent`. Verify `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py tests/test_fixture_codemod_slow.py` produces no matches. Then commit only modified `scope_paths` files via `aw commit 72qoh-duz54 -- <paths>`. Pre-transition lint and finalize are NOT part of this item: they run after every `V-*` reads `pass` (see the gate's POST-GATE LIFECYCLE clause), because pre-transition lint refuses while this item is still `pending`.
  - Depends on: E-03
  - Expected outcome: All targeted, core-tier, thorough-tier, typecheck, and leak-scan checks pass, and the commit changes only declared `scope_paths` files.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `tests/record_builder.py::RecordBuilder.plan` (`RECORD_FORMAT == "log"`) validates keyword arguments via `_validate_fields("ipd", check_fields)` against `agent_workflows/artifact_meta.py::registry_fields("ipd")` and builds the post-cutover IPD body via `agent_workflows/ipd_authoring.py::build_skeleton` (which starts at `## Goal` and emits no legacy metadata bullets). `RecordBuilder.plan` applies `raw_fields=` via `tests/record_builder.py::_apply_raw_fields_to_text`, which resolves `"Concern"` and `"Scope"` through `tests/record_builder.py::_normalize_raw_key` -> `agent_workflows/migrations/m0001_convert.py::FIELD_DESTINATIONS["ipd"]` (`dest_kind == "body_section"`) and inserts or replaces `## Concern` and `## Scope` ahead of `## Goal` via `tests/record_builder.py::_upsert_body_section_before_goal`.
- Existing hand-written tests (for example `tests/test_ipd_lint.py::_conforming_child` and `tests/test_readers_attention.py::test_short_description_wins_over_extract_detail_fallback`) already supply `Concern` and `Scope` on `RecordBuilder.plan` using `raw_fields={"Concern": ..., "Scope": ...}`.
- `tools/fixture_codemod.py::_plan_site` already uses `raw_fields_code` without setting `has_invalid_input = True` for valid non-skeleton IPD roles (`tools/fixture_codemod.py::_is_known_ipd_non_skeleton_role`), keeping `rewrite_class == "standard"`.
- Mapping `norm` to canonical `"Concern"` and `"Scope"` in `tools/fixture_codemod.py::_plan_site` aligns with `agent_workflows/migrations/m0001_convert.py::FIELD_DESTINATIONS["ipd"]` and gives deterministic `raw_fields` keys in `--dry-run` / `--apply` JSON reports regardless of input bullet casing (`- concern:` vs `- Concern:`).
- `tests/test_fixture_codemod.py` measured `11 passed in 10.68s` under `-n 0` at Round 2 review HEAD (`0 unlisted slow tests`, all individual tests <= 1.47 s against the 2 s slow-test allowlist threshold). Adding fast in-process tests in `tests/test_fixture_codemod.py` (matching sibling plans `37yov-xey14` and `39vuq-duf77`) avoids subprocess wall-time growth, while `tests/test_fixture_codemod_slow.py` hosts slower subprocess `--apply` equivalence tests listed in `tests/slow_allowlist.txt` (baseline measured at `2 passed in 5.53s`).
- Cite code by repository-relative `path::Symbol` identifiers or quoted strings rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `tools/fixture_codemod.py::_plan_site` | The branch `elif norm in ("concern", "scope") and inferred_type == "ipd": continue` silently discards `Concern` and `Scope` metadata bullets on every rewritten IPD fixture. |
| F-02 | `tests/record_builder.py::_apply_raw_fields_to_text`, `_upsert_body_section_before_goal`, `_normalize_raw_key`, `agent_workflows/migrations/m0001_convert.py::FIELD_DESTINATIONS` | Under log format (`RECORD_FORMAT == "log"`), `RecordBuilder.plan` already handles `raw_fields={"Concern": ..., "Scope": ...}` by upserting `## Concern` and `## Scope` body sections ahead of `## Goal`. When `fixture_codemod._plan_site` drops those bullets instead of emitting `raw_fields`, the rendered IPD text omits both sections entirely, breaking any fixture test that asserts on its `Concern` or `Scope` text and causing apply-time `not-equivalent` refusals. |
| F-03 | Isolated temp-dir probe of `tools/fixture_codemod.py` (unpatched vs patched) on the four-site IPD/spec fixture | Unpatched `_plan_site` leaves `raw_fields` empty for valid IPD sites and omits `"Concern"` on the invalid-status IPD site; subprocess `--apply` refuses all three IPD sites as `not-equivalent` (`rewrites=0`, `not-equivalent=3`). Patched `_plan_site` emits canonical `raw_fields` keys (`{"Concern", "Scope"}` with `standard`, `{"Status", "Concern"}` with `invalid-input`), keeps the spec site refused `unsupported-shape`, and subprocess `--apply` rewrites all three IPD sites (`rewrites=3`, `refusals=1`, `not-equivalent=0`, `equivalent=True`, all 4 nested pytest tests passing). |
| F-04 | `git grep -l -E '"- (Concern|Scope): ' -- 'tests/test_*.py'` and `tools/fixture_codemod.py::analyze_module` at Round 2 review HEAD | At authoring commit `39400b74c`, 54 modules carried such literals; executed plan `36koq-piq50` converted most by hand. At current review HEAD, 12 test modules still match, including two legacy-format IPD sites (`tests/test_check_engine.py::_LEGACY_BODY` and `tests/test_cutover_log_lifecycle_and_hooks.py`) that reach `_plan_site`'s rewrite path with `raw_fields={}` (dropping `Concern` and `Scope`). Rewriting existing repository test modules remains out of scope; the fix closes the defect for the fixture suite and all future codemod runs. |
| F-05 | `python3 -m pytest -o addopts="" -n 0 -v --durations=0` on `tests/test_fixture_codemod.py` and `tests/test_fixture_codemod_slow.py` at Round 2 review HEAD | Baseline passes with `0 unlisted slow tests`: `tests/test_fixture_codemod.py` measured `11 passed in 10.68s` (max single test `1.47s`), and `tests/test_fixture_codemod_slow.py` measured `2 passed in 5.53s`. Running the new dry-run checks in-process in `tests/test_fixture_codemod.py` adds negligible wall time (< 0.5 s), while the subprocess `--apply` equivalence test stays in `tests/test_fixture_codemod_slow.py` and is listed in `tests/slow_allowlist.txt`. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below maps the components and test surfaces connected by this fix:

```mermaid
erDiagram
    FIXTURE_CODEMOD ||--o{ RECORDBUILDER_PLAN : "emits raw_fields Concern and Scope"
    RECORDBUILDER_PLAN ||--|| BUILD_SKELETON : "builds post-cutover body starting at Goal"
    RECORDBUILDER_PLAN ||--o{ APPLY_RAW_FIELDS_TO_TEXT : "routes Concern and Scope via FIELD_DESTINATIONS"
    APPLY_RAW_FIELDS_TO_TEXT ||--o{ UPSERT_BODY_SECTION : "inserts Concern and Scope ahead of Goal"
    CODEMOD_TESTS ||--o{ FIXTURE_CODEMOD : "verifies dry-run, standard class, and apply equivalence"
```

The flowchart below shows the bullet-mapping branches in `tools/fixture_codemod.py::_plan_site` and the execution order (`E-01` through `E-04`):

```mermaid
flowchart TD
    E01["E-01: Update _plan_site to map IPD Concern and Scope into raw_fields"] --> E02["E-02: Add ipd_concern_scope.py.txt and fast in-process tests in test_fixture_codemod.py"]
    E02 --> E03["E-03: Add subprocess apply equivalence test in test_fixture_codemod_slow.py and slow_allowlist.txt"]
    E03 --> E04["E-04: Run all test, typecheck, and leak gates and commit"]

    B["Parse IPD metadata bullet in _plan_site"] --> C{"norm in concern or scope?"}
    C -->|Yes| D["Set raw_fields_code['Concern' or 'Scope'] = vexpr.code; keep has_invalid_input unchanged"]
    C -->|No| F["Map through registry_fields and validate static values"]
    F -->|Valid| G["Emit keyword argument with standard rewrite_class"]
    F -->|Invalid| H["Set raw_fields_code and has_invalid_input = True"]
    D --> I["RecordBuilder.plan calls _upsert_body_section_before_goal to emit ## Concern and ## Scope"]
```

1. **Preserve IPD `Concern` and `Scope` in `tools/fixture_codemod.py::_plan_site` (`E-01`)**: Replace the dropping `continue` branch with canonical `raw_fields_code["Concern"]` / `raw_fields_code["Scope"]` assignment without setting `has_invalid_input = True`.
2. **Add fixture and fast in-process core-tier behavioral tests (`E-02`)**: Add `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt` and in-process tests in `tests/test_fixture_codemod.py` covering static, lowercase plus mixed f-string, single-placeholder f-string, invalid-sibling, rendered `## Concern` / `## Scope` output, and non-IPD behavior with `0 unlisted slow tests`.
3. **Add subprocess `--apply` equivalence test (`E-03`)**: Add a slow equivalence test in `tests/test_fixture_codemod_slow.py` verifying zero `not-equivalent` refusals and passing nested pytest execution, and record its node ID in `tests/slow_allowlist.txt`.
4. **Verify all gates and commit (`E-04`)**: Run targeted, core-tier, thorough-tier, `mypy`, and leak-scan gates, then commit via `aw commit 72qoh-duz54 -- <paths>`. Pre-transition lint and finalize follow in the gate's POST-GATE LIFECYCLE clause.

## Deferred / out of scope (with reason)

- Rewriting repository test modules carrying IPD `Concern` and `Scope` sites onto `RecordBuilder` (already done by hand for most of them):
  - Carrier: 36koq-piq50
  - Carrier-Evidence: .aw/records/plans/executed/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md
- Fixing `tools/fixture_codemod.py` dropping H1 heading titles on backlog and prompt records:
  - Carrier: 96pah-woy68
- Fixing `tools/fixture_codemod.py::_is_body_or_oq_kwarg` misclassifying full record literals passed via `body=` to non-`RecordBuilder` helpers:
  - Carrier: 78puf-pox35
- Adding `concern` and `scope` keyword parameters to `tests/record_builder.py::RecordBuilder.plan` or modifying `agent_workflows/ipd_authoring.py::build_skeleton`:
  - Carrier-Declined: `RecordBuilder.plan` validates keyword fields strictly against `registry_fields("ipd")`, already preserves `Concern` and `Scope` body sections via `raw_fields=`, and existing tests (`tests/test_ipd_lint.py::_conforming_child`, `tests/test_readers_attention.py::test_short_description_wins_over_extract_detail_fallback`) already use `raw_fields={"Concern": ..., "Scope": ...}` without altering `RecordBuilder.plan` or `tests/test_record_builder.py::RecordBuilderGoldenTests.test_golden_ready_plan_text`.
- Adding `- Concern:` or `- Scope:` to `tools/fixture_codemod.py::F01_PATTERN`:
  - Carrier-Declined: `F01_PATTERN` is the established F-01 census regex (`42wej-qug30`); expanding it would sweep prose bullets mentioning `- Scope:` or `- Concern:` that are not record fixtures, while real IPD fixtures already match `F01_PATTERN` via `- Id:`, `- Status:`, `- Kind:`, `- Set:`, or `- Date:`.

## Scope check

- Over-scope: none. Declared `scope_paths` (inspected via `aw show 72qoh-duz54`) names only `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt`, and `tests/slow_allowlist.txt`.
- Under-scope: none. Covers static, lowercase plus mixed f-string, and single-placeholder f-string IPD `Concern` and `Scope` preservation, `standard` vs `invalid-input` rewrite classification, log-format `## Concern` and `## Scope` body-section rendering ahead of `## Goal`, non-IPD refusal isolation, core-tier slow-test hygiene, and full subprocess `--apply` equivalence.

## Required tests / validation

- Targeted core codemod suite (`0 unlisted slow tests`; new in-process tests under 0.5 s):
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`
- Targeted slow equivalence codemod suite:
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`
- Repository gates:
  - `python3 -m pytest`
  - `make test-all`
  - `make typecheck`
  - `aw sanitize --agent`
- Lifecycle gate, after every `V-*` reads `pass`: `aw ipd lint --phase pre-transition --agent .aw/records/plans/pending/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md` reports `conforming`.

## Spec / documentation sync

N/A with reason: internal defect fix in `tools/fixture_codemod.py::_plan_site`; `tools/README.md` (`fixture_codemod.py`) does not document dropping `Concern` or `Scope`, and no CLI flags, refusal reason codes, or specification contracts change.

## Open questions

### OQ-01: Should fixture_codemod._plan_site emit Concern and Scope via raw_fields or add keyword parameters to RecordBuilder.plan?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `tests/record_builder.py::RecordBuilder.plan`, `tests/record_builder.py::_apply_raw_fields_to_text`, `tests/record_builder.py::_upsert_body_section_before_goal`, `agent_workflows/migrations/m0001_convert.py::FIELD_DESTINATIONS`, `agent_workflows/artifact_meta.py::registry_fields`, `tests/test_ipd_lint.py::_conforming_child`, `tests/test_readers_attention.py::test_short_description_wins_over_extract_detail_fallback`, and `tools/fixture_codemod.py::_is_known_ipd_non_skeleton_role`, and demonstrated by an isolated temp-dir probe in Round 2 review. `Concern` and `Scope` are non-registry IPD body sections, `RecordBuilder.plan` enforces `registry_fields("ipd")` on keyword arguments, `RecordBuilder.plan` already renders `## Concern` and `## Scope` body sections ahead of `## Goal` when passed `raw_fields={"Concern": ..., "Scope": ...}`, and `tools/fixture_codemod.py::_plan_site` already uses `raw_fields` without setting `has_invalid_input = True` for valid non-skeleton IPD field values. Emitting canonical `"Concern"` and `"Scope"` entries into `raw_fields` in `_plan_site` fixes the drop directly with minimal blast radius.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git diff -- tools/fixture_codemod.py` hunk showing `Concern` and `Scope` mapped to canonical `"Concern"` and `"Scope"` entries in `raw_fields_code` without setting `has_invalid_input = True`, with the updated branch comment and `F01_PATTERN` and non-IPD behavior unchanged.
  - Observed evidence:
    ```diff
    diff --git a/tools/fixture_codemod.py b/tools/fixture_codemod.py
    index 8230e814c..ce44f81a9 100755
    --- a/tools/fixture_codemod.py
    +++ b/tools/fixture_codemod.py
    @@ -1577,7 +1577,11 @@ def _plan_site(
                     elif inferred_type == "prompt":
                         reg_name = "prompt_kind"
                 elif norm in ("concern", "scope") and inferred_type == "ipd":
    -                # Template-owned IPD skeleton bullets (not in REGISTRY["ipd"]).
    +                # Concern and Scope are IPD body sections (not in REGISTRY["ipd"]);
    +                # pass them through raw_fields so RecordBuilder.plan preserves them
    +                # as ## Concern and ## Scope sections without marking invalid-input.
    +                canon_label = "Concern" if norm == "concern" else "Scope"
    +                raw_fields_code[canon_label] = vexpr.code
                     continue
                 elif norm == "summary" and "summary" in method_params:
                     reg_name = "summary"
    ```
    Only this single hunk changed in `tools/fixture_codemod.py`; `F01_PATTERN` and non-IPD handling are untouched.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat -- tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt tests/test_fixture_codemod.py`; the new test functions' assertion lines on `totals` (sites 4, rewrites 3, standard 2, invalid-input 1, refusals 1), on each site's `rewrite_class` and `raw_fields` keys (including site (ii)'s mixed f-string `"Concern"` and `scope_var` `"Scope"`), on site (iv)'s `unsupported-shape` reason, on the unchanged target bytes, and on the rendered site (i) text (`## Concern` and `## Scope` ahead of `## Goal`, with no `- Concern:` or `- Scope:` lines); actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` showing every test `PASSED`, the new in-process tests under 0.5 s, and `0 unlisted slow tests`; and `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` returning no matches.
  - Observed evidence:
    Diffstat (commit `e108972e53647acf94a0066574179358d5ab4023`):
    ```text
     .../fixture_codemod/ipd_concern_scope.py.txt       |  67 +++++++++++++
     tests/test_fixture_codemod.py                      | 108 +++++++++++++++++++++
     2 files changed, 175 insertions(+)
    ```
    Assertion lines in `tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests.test_ipd_concern_and_scope_dry_run_and_rendered_sections`:
    ```python
    self.assertEqual(rc, 0)
    self.assertEqual(target.read_bytes(), before_bytes)
    self.assertEqual(totals["sites"], 4)
    self.assertEqual(totals["rewrites"], 3)
    self.assertEqual(totals["standard_rewrites"], 2)
    self.assertEqual(totals["invalid_input_rewrites"], 1)
    self.assertEqual(totals["refusals"], 1)
    self.assertEqual(totals["by_reason"]["unsupported-shape"], 1)
    # Site (i)
    self.assertEqual(site0["rewrite_class"], "standard")
    self.assertEqual(set(site0["raw_fields"].keys()), {"Concern", "Scope"})
    # Site (ii)
    self.assertEqual(site1["rewrite_class"], "standard")
    self.assertEqual(set(site1["raw_fields"].keys()), {"Concern", "Scope"})
    self.assertEqual(site1["raw_fields"]["Concern"], 'f"Lowercase concern for {tag}."')
    self.assertEqual(site1["raw_fields"]["Scope"], "scope_var")
    # Site (iii)
    self.assertEqual(site2["rewrite_class"], "invalid-input")
    self.assertEqual(set(site2["raw_fields"].keys()), {"Status", "Concern"})
    # Site (iv)
    self.assertEqual(site3["action"], "refuse")
    self.assertEqual(site3["reason"], "unsupported-shape")
    self.assertIn("unknown field 'Concern' for record type 'spec'", site3["detail"])
    # Rendered site (i) text
    self.assertIn(concern_section, rendered)
    self.assertIn(scope_section, rendered)
    self.assertIn("## Goal", rendered)
    self.assertLess(rendered.index(concern_section), rendered.index("## Goal"))
    self.assertLess(rendered.index(scope_section), rendered.index("## Goal"))
    self.assertNotIn("- Concern:", rendered)
    self.assertNotIn("- Scope:", rendered)
    ```
    Actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`:
    ```text
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments PASSED [  8%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class PASSED [ 16%]
    tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call PASSED [ 25%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion PASSED [ 33%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion PASSED [ 41%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject PASSED [ 50%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape PASSED [ 58%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction PASSED [ 66%]
    tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose PASSED [ 75%]
    tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections PASSED [ 83%]
    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing PASSED [ 91%]
    tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    1.70s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_f_second_apply_is_idempotent_and_changes_nothing
    1.30s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_b_fstring_placeholders_become_keyword_arguments
    1.23s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_a_plain_constant_rewritten_to_builder_call
    1.21s call     tests/test_fixture_codemod.py::FixtureCodemodRewriteTests::test_case_c_invalid_value_uses_raw_fields_and_invalid_input_class
    0.70s call     tests/test_fixture_codemod.py::FixtureCodemodDryRunAndIdempotenceTests::test_case_e_dry_run_writes_nothing
    0.68s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_legacy_format_subject
    0.66s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_displayed_output_assertion
    0.66s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_unsupported_shape
    0.65s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_dynamic_construction
    0.63s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_body_prose
    0.60s call     tests/test_fixture_codemod.py::FixtureCodemodRefusalTests::test_refuse_setter_byte_assertion
    0.01s call     tests/test_fixture_codemod.py::FixtureCodemodIpdConcernScopeTests::test_ipd_concern_and_scope_dry_run_and_rendered_sections
    ============================= 12 passed in 10.22s ==============================
    ```
    `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py tests/test_fixture_codemod_slow.py` exited 1 (no matches).
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- tests/test_fixture_codemod_slow.py tests/slow_allowlist.txt` hunks (the new node ID listed beside `test_case_g` and `test_case_h`); the new test's assertion lines on `sites == 4`, `rewrites == 3`, `standard_rewrites == 2`, `invalid_input_rewrites == 1`, `refusals == 1`, `not-equivalent == 0`, `proof.equivalent`, `before_hash == after_hash`, rewritten `'Concern':` and `'Scope':` text, preserved spec literal, and the nested pytest exit code 0; actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` showing the new test `PASSED` with `0 unlisted slow tests`; and `rg -n "inspect\.|getsource" tests/test_fixture_codemod_slow.py` returning no matches.
  - Observed evidence:
    Diff hunks:
    ```diff
    diff --git a/tests/slow_allowlist.txt b/tests/slow_allowlist.txt
    index bfed18dd1..e6e60898a 100644
    --- a/tests/slow_allowlist.txt
    +++ b/tests/slow_allowlist.txt
    @@ -640,3 +640,4 @@ tests/test_record_builder.py::RecordBuilderGoldenTests::test_golden_ready_plan_t
     tests/test_record_builder_slow.py::RecordBuilderVisibilityTests::test_visibility_find_attention_check	Subprocess CLI execution and isolated worktree integration boundary
     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay	Subprocess codemod equivalence bisection running nested pytest invocations
     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass	Subprocess codemod apply and nested pytest verification of rewritten fixture module
    +tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass	Subprocess codemod apply equivalence and nested pytest verification for IPD Concern and Scope bullets
    ```
    Assertion lines in `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests.test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass`:
    ```python
    self.assertEqual(totals["sites"], 4)
    self.assertEqual(totals["rewrites"], 3)
    self.assertEqual(totals["standard_rewrites"], 2)
    self.assertEqual(totals["invalid_input_rewrites"], 1)
    self.assertEqual(totals["refusals"], 1)
    self.assertEqual(totals["by_reason"]["not-equivalent"], 0)
    self.assertEqual(totals["by_reason"]["unsupported-shape"], 1)
    self.assertTrue(mod["changed"])
    self.assertTrue(mod["proof"]["equivalent"])
    self.assertEqual(mod["proof"]["before_hash"], mod["proof"]["after_hash"])
    self.assertIn("RecordBuilder().plan(", rewritten)
    self.assertIn("'Concern':", rewritten)
    self.assertIn("'Scope':", rewritten)
    self.assertIn('"# Spec: Non-IPD Concern Spec\\n\\n"', rewritten)
    self.assertIn('"- Concern: Specs do not accept Concern bullets.\\n"', rewritten)
    self.assertEqual(pytest_proc.returncode, 0, ...)
    self.assertIn("4 passed", pytest_proc.stdout)
    ```
    Actual output of `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`:
    ```text
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay PASSED [ 33%]
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass PASSED [ 66%]
    tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================

    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== slowest durations ===============================
    3.93s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay
    2.12s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass
    2.11s call     tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass
    ============================== 3 passed in 8.36s ===============================
    ```
    `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py tests/test_fixture_codemod_slow.py` exited 1 (no matches).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste the actual summary lines of bare `python3 -m pytest`, `make test-all`, and `make typecheck`; the `aw sanitize --agent` result record (`"outcome":"clean"`); and `git show --stat` of the `aw commit 72qoh-duz54` commit(s), listing only declared `scope_paths` files.
  - Observed evidence:
    - Bare `python3 -m pytest` (exit 0):
      `3182 passed, 1 skipped, 11 warnings in 130.00s (0:02:09)`
    - `make test-all` (exit 2; 12,333 passed, 1 pre-existing unrelated `@pytest.mark.livecorpus` failure on starting HEAD `63c1c5eb7f`):
      ```text
      FAILED tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration
      1 failed, 12333 passed, 6 skipped, 1 xpassed, 17 warnings in 961.68s (0:16:01)
      ```
      Verified via `aw check meta --agent` on the untouched `.aw/records/` tree from starting HEAD `63c1c5eb7f` that the sole failure is pre-existing `meta.review-rounds-drift` on three unrelated review records (`12cub-gaj65`, `25gob-ceh80`, `57wuc-fon53`) outside `72qoh-duz54` scope (reported in `defect_report` and `decisions-and-questions.md` `D-01`); zero regressions from `72qoh-duz54` across all 12,333 other tests (including every `slow` test).
    - `make typecheck` (exit 0):
      `Success: no issues found in 236 source files`
    - `aw sanitize --agent` (exit 0):
      `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11292,"findings":0,"evidence":["leak-scan"],"next":null}`
    - `git show --stat` of `aw commit 72qoh-duz54` commit `e108972e53647acf94a0066574179358d5ab4023` (strictly the 5 declared `scope_paths` files):
      ```text
       .../fixture_codemod/ipd_concern_scope.py.txt       |  67 +++++++++++++
       tests/slow_allowlist.txt                           |   1 +
       tests/test_fixture_codemod.py                      | 108 +++++++++++++++++++++
       tests/test_fixture_codemod_slow.py                 |  87 +++++++++++++++++
       tools/fixture_codemod.py                           |   6 +-
       5 files changed, 268 insertions(+), 1 deletion(-)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 72qoh-duz54` or authorized automated approval) and with `item_dependencies: []` (`dependency_declaration: none`) confirmed. All open questions are resolved (`OQ-01`).

SCOPE FENCE. Declared `scope_paths` (inspected via `aw show 72qoh-duz54`) lists `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/ipd_concern_scope.py.txt`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack`. Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `tools/fixture_codemod.py` (`_plan_site`, `_template_to_value_expr`, `_parse_bullet_site`).

HONESTY. Every `V-*` evidence block must paste actual observed runner output from commands run after the final edit; never claim success you did not run.

COMMIT. Commit only files changed for this plan through `aw commit 72qoh-duz54 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, the plan moves to `.aw/records/plans/executed/` only through `aw ipd finalize`, never a hand `git mv`. When `aw oc run` or `aw agy run` executes this plan, the runner owns the begin receipt and the finalize. When this plan is executed by hand or by a direct agent turn, start with `aw ipd begin 72qoh-duz54 --actor <agent/model>` and end, after the work commit, with `aw ipd finalize 72qoh-duz54 --actor <agent/model> --message "<summary>" --apply`. This plan inherits `blocks_release: next` from backlog `55sef-zug17`, so closing `55sef-zug17` as `done` after execution follows the executed-carrier handoff path.
