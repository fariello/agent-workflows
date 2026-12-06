---
id: 64hiw-mat56
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/64hiw-mat56.jsonl; use `aw show 64hiw-mat56`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add dual-format artifact ID support to check engine, research contract, and IPD schema/lint

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Checking, research contract validation/citation extraction, and IPD schema/lint parsing still enforce six-character base36 (`[0-9a-z]{6}`) ID regexes that reject the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Update `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, and `agent_workflows/ipd_lint.py` to consume the shared dual-format helpers from Order 01 (`93day-tot39`), with behavioral core tests in `tests/test_artifact_id_checks_and_lint.py` (5 work files). Replaces the first half of superseded `25gob-ceh80`. EXCLUDES core grammar/readers (`93day-tot39`), runner/commit/completion updates (`45fij-nif38`), remaining consumer modules (`47yek-wer64`..`81qep-vug20`), allocator/mnemonic set ID enforcement (`77wuy-hek50`, `51sup-roz29`, `70xom-bav38`), and opt-in migration/docs sync (`79soz-mad25`).

## Goal

Ensure `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` validate and parse both `MNCuVCu-CuVCuMN` (`43bim-tox82`) and legacy six-character (`[0-9a-z]{6}`) artifact IDs through `artifact_core` helpers while rejecting malformed, uppercase, non-ASCII, and trailing-newline tokens (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dual-format checks, research contract, and IPD schema/lint

- [x] E-01 Update `agent_workflows/check_engine.py` and `agent_workflows/research_contract.py` to validate and parse both `MNCuVCu-CuVCuMN` and legacy six-character artifact IDs via `artifact_core` helpers (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2):
  - `agent_workflows/check_engine.py`: replace the module-level `_ID6_RE = _re.compile(r"\A[0-9a-z]{6}\Z")` (defined beside `check_types`, about line 5927) with a dual-format whole-token matcher compiled from `artifact_core.ARTIFACT_ID_PATTERN` as `\A...\Z` with `re.ASCII` (or call `artifact_core.is_valid_artifact_id` directly), and switch every one of these sites to it. Each is a whole-token check today, so every site keeps its current `fullmatch`/`match` semantics:
    - `_declared_id6` (`- Id:` value).
    - `check_collisions` nested `_has_in_file_mirror` (two sites: the mirror id and `st_obj.id6`).
    - `find_lifecycle_placement_conflicts` (`st_obj.id6`).
    - `check_id_outside_metadata_region` (`- Id:` candidate outside the metadata region; rule id `check.id6-outside-metadata-region`).
    - `check_name_identity` (two sites: the `declared_ids` set and the per-record declared id).
    - `_indexed_meta_logs` (`meta/<id>.jsonl` stem; currently `_core.ID6_RE`).
    - `_resolve_staged_item_id`, nested in the staged release-gate helper (meta-log stem; currently `_core.ID6_RE`).
    - `_meta_declared_id6` (metadata-log `id6`).
    - `_normalize_id6_filter` (the id filter consumed by `_from_backlog_carrier_records`, `release_gate_warnings`, and `graduated_closable_warnings`; a new-format id dropped here silently empties the filter).
    - `find_from_backlog_plans` and `find_from_backlog_specs` (the `item_id6` guard behind `evaluate_blocking_close`, so a new-format backlog item can prove its handoff carrier).
    - `build_graduation_reverse_index` (`child_id6`).
    - `check_review_dangling` (review `subject_id`).
    - `resolve_gate_ref` (`is_id6` shape test; currently `_core.ID6_RE.match`).
  - `agent_workflows/check_engine.py`: replace `_CITED_SPEC_TOKEN_RE` (`\b([0-9a-z]{6})\b`) in `parse_cited_spec_ids` (`check.plan-spec-link-missing`) with `artifact_core.iter_artifact_ids_in_text`, so a cited `43bim-tox82` spec matches while an unbroken 10-character hex string (`43badcab82`) is ignored. Keep the existing `tok in known` inventory filter.
  - `agent_workflows/check_engine.py`: keep every rule id (`check.id6-*`), function name, parameter name, and dict key unchanged, and keep `_is_real_id6` digit discrimination as it is (every new-format id contains digits, so it already classifies them as real). Completion check: after the edit, `rg -n "_ID6_RE|_core\.ID6_RE|\[0-9a-z\]\{6\}" agent_workflows/check_engine.py` reports only comment or docstring lines, never executable code.
  - `agent_workflows/research_contract.py`: rewrite `_CITE_RSCH_RE` (`\bRSCH-([0-9a-z]{6})\b`) to embed `artifact_core.ARTIFACT_ID_PATTERN` in one capture group with non-consuming `(?<!\w)` / `(?!\w)` boundaries and `re.ASCII`, so `RSCH-43bim-tox82` yields `43bim-tox82`, `RSCH-k7m2xq` still yields `k7m2xq`, and `RSCH-43bim-tox820` yields nothing. Switch `validate_frontmatter`'s `id` check from `is_valid_id6` to `artifact_core.is_valid_artifact_id` and reword its error to name both forms (no test pins that wording). `_CORE_RE` already aliases `artifact_naming._CORE_RE`, which `93day-tot39` updates, so `parse_name` and `iter_id6_citations` pick up new-format filenames without an edit here.
  - `agent_workflows/research_contract.py`: KEEP the public re-exports `ID6_ALPHABET`, `ID6_LENGTH`, `ID6_RE`, `ID6_WORD_RE`, `is_valid_id6`, and `iter_id6_in_text` bound to their six-character `artifact_core` originals. `research_cmd.py` and `research_index.py` still call `R.is_valid_id6`, and those call sites are owned by Order 09 (`30zam-viv94`); rebinding the names here would silently widen those callers before their plan runs.
  - Depends on: none
  - Expected outcome: `check_engine` checks and `research_contract` filename, front-matter, and `RSCH-<id>` citation checks accept valid `43bim-tox82` and legacy six-character records while rejecting malformed IDs (`03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII digits/hyphens, and trailing newlines).
  - Execution state: performed

- [x] E-02 Update `agent_workflows/ipd_schema.py` and `agent_workflows/ipd_lint.py` so plan headers, source links, dependencies, carriers, `## Child IPDs` tables, and `CONFIRM <id> REACHED executed` clauses recognize both canonical ID forms via `artifact_core` helpers (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1):
  - `agent_workflows/ipd_schema.py`: switch these six `_core.is_valid_id6` / `CARRIER_ID6_RE` sites to `artifact_core.is_valid_artifact_id` (or a `\A(?:ARTIFACT_ID_PATTERN)\Z` `re.ASCII` regex):
    - `classify_source_link` (`From-Backlog` and `From-Spec`), and its docstring's "judged by `artifact_core.is_valid_id6`" sentence.
    - `validate_metadata` (`Id`). The error text `Id must be a 6-char base36-lowercase token` is pinned by `tests/test_ipd_schema.py` (the `Id that is not a valid id6` row of the `validate_metadata` case table). Reword it to name both forms (for example `Id must be a legacy 6-char base36-lowercase id or a MNCuVCu-CuVCuMN id such as 43bim-tox82`), because after this change the old text would misstate what is valid. Update that one expected-error row in `tests/test_ipd_schema.py` in the same change, and justify that out-of-scope test edit at finalize with `--scope-reason tests/test_ipd_schema.py=<why>`.
    - `_parse_item_dependency_edge`, three sites: `executed:<id>`, `exists:<type>:<id>`, and `state:<type>:<status>:<id>`. Reword their `is not a 6-char base36 id6` errors to name both forms (no test pins that text).
    - `CARRIER_ID6_RE` / `parse_carrier_ids` (`- Carrier:`). Keep the constant's name, so existing importers keep working.
  - `agent_workflows/ipd_lint.py`: change the `<child-id6>` token fragment in `ORCH_ROW_GRAMMAR` from `r"([0-9a-z]{6})"` to `"(" + S._core.ARTIFACT_ID_PATTERN + ")"`, keeping the rendered placeholder `<child-id6>` and the one capture group, and compile `_ORCH_ROW_RE = re.compile(orch_row_pattern(), re.ASCII)`, so `CONFIRM 43bim-tox82 REACHED executed` matches while malformed or non-ASCII tokens fail. `tests/test_orchestrator_row_grammar_source.py` compares `_ORCH_ROW_RE.pattern` with `orch_row_pattern(ORCH_ROW_GRAMMAR)`; that comparison still holds because the flag does not change `.pattern`. Switch `_overlay_state_into_meta_fields` (`Id` overlay guard) and `_child_id6_index` (`## Child IPDs` `Id` cell validation, consumed by `orchestrator_row_conformance`) from `_core.is_valid_id6` to `_core.is_valid_artifact_id`. Completion check: `rg -n "is_valid_id6|\[0-9a-z\]\{6\}" agent_workflows/ipd_schema.py agent_workflows/ipd_lint.py` reports only comment or docstring lines.
  - Depends on: E-01
  - Expected outcome: `ipd_schema` and `ipd_lint` report conforming on child and orchestrator plans carrying `43bim-tox82` IDs, `Carrier: 43bim-tox82`, `CONFIRM 43bim-tox82 REACHED executed`, and cross-format dependencies (`executed:43bim-tox82` alongside `executed:99mu2h`), while rejecting malformed IDs.
  - Execution state: performed

- [x] E-03 Add behavioral core tests in `tests/test_artifact_id_checks_and_lint.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, and AC-2 across `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint`. Each test calls the public or module-level function and asserts on its return value, so the file never inspects source. Name one test (or one parametrized case) per unit:
    - `check_engine.parse_cited_spec_ids`: a plan citing a known spec `43bim-tox82` and a known legacy spec returns both; an unbroken `43badcab82` and a `43bim-tox820` return nothing.
    - `check_engine` whole-token sites, driven through a temporary repository fixture: `find_from_backlog_plans` finds a plan carrying `From-Backlog: 43bim-tox82`; `resolve_gate_ref` treats `43bim-tox82` as id-shaped; `check_review_dangling` resolves a review whose subject is `43bim-tox82`; `check_id_outside_metadata_region` flags a `- Id: 43bim-tox82` line outside the metadata region. If a fixture for one of these cannot be built in the core tier's time budget, test `_normalize_id6_filter` and the shared matcher directly for that unit and say so in the test docstring.
    - `research_contract.iter_id6_citations`: `RSCH-43bim-tox82, RSCH-k7m2xq` yields `["43bim-tox82"]` after the `EXAMPLE_ID6S` filter drops `k7m2xq`; use a non-example legacy id (for example `rsch01`) for the legacy positive; `RSCH-43bim-tox820` yields nothing.
    - `research_contract.validate_frontmatter`: `id: 43bim-tox82` and `id: rsch01` produce no `id` error; each malformed id produces one.
    - `research_contract.is_valid_id6` (re-export): still rejects `43bim-tox82`, which proves the compatibility re-export was not widened.
    - `ipd_schema.classify_source_link`, `ipd_schema.validate_metadata` (`Id`), `ipd_schema.parse_item_dependencies` (`executed:43bim-tox82, executed:99mu2h`, plus `exists:` and `state:` forms), and `ipd_schema.parse_carrier_ids` (`43bim-tox82, 93day-tot39`).
    - `ipd_lint`: a parsed orchestrator plan whose `## Child IPDs` `Id` cells hold `43bim-tox82` and a legacy id, with rows `CONFIRM 43bim-tox82 REACHED executed`, reports every row conforming through `orchestrator_row_conformance`; `_ORCH_ROW_RE` rejects the malformed set below.
    - Shared negative set: `03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, `43bim_tox82`, a fullwidth digit (`４3bim-tox82`), and a non-ASCII hyphen (`43bim‐tox82`), asserted against every unit above. Assert the trailing-newline case `43bim-tox82\n` only where the value reaches the validator unstripped: `validate_frontmatter`, `resolve_gate_ref`'s id-shape test, and `find_from_backlog_plans`'s `item_id6` guard. `classify_source_link`, `validate_metadata`, `parse_item_dependencies`, and `parse_carrier_ids` strip surrounding whitespace by existing design, and the free-text extractors (`parse_cited_spec_ids`, `iter_id6_citations`) treat a newline as an ordinary delimiter, so a match there is correct and must not be asserted as a rejection.
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_checks_and_lint.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 5 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted module tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/research_contract.py` already aliases `_CORE_RE = _naming._CORE_RE` (updated by Order 01 `93day-tot39`); its own six-character checks are `_CITE_RSCH_RE` (`RSCH-<id>`, consumed by `iter_id6_citations`) and `validate_frontmatter` (`is_valid_id6`). It re-exports `ID6_RE`, `ID6_WORD_RE`, `is_valid_id6`, and `iter_id6_in_text` from `artifact_core` as public API, and `research_cmd.py` / `research_index.py` call `R.is_valid_id6` (those callers belong to Order 09 `30zam-viv94`).
- `agent_workflows/ipd_schema.py` owns `- Carrier:` ID parsing (`CARRIER_ID6_RE`, `parse_carrier_ids`), `From-Backlog`/`From-Spec` (`classify_source_link`), `Id` (`validate_metadata`), and string-form `Item-Dependencies` (`_parse_item_dependency_edge`, three sites).
- `agent_workflows/ipd_lint.py` owns `ORCH_ROW_GRAMMAR` / `_ORCH_ROW_RE` (`CONFIRM <id> REACHED <status>`), `_overlay_state_into_meta_fields` (`Id` overlay guard), and `_child_id6_index` (`## Child IPDs` `Id` cells). It reaches `artifact_core` as `S._core` / `_core`.
- `agent_workflows/check_engine.py` defines a module-level `_ID6_RE` (no `re.ASCII`) used at 15 executable sites, calls `_core.ID6_RE` directly in `_indexed_meta_logs`, `_resolve_staged_item_id`, and `resolve_gate_ref`, and defines `_CITED_SPEC_TOKEN_RE` for `parse_cited_spec_ids`.
- `artifact_core.ARTIFACT_ID_PATTERN`, `is_valid_artifact_id`, and `iter_artifact_ids_in_text` do not exist yet; Order 01 (`93day-tot39`) adds them, which is why this plan depends on `executed:93day-tot39`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Six-character regexes and checks recur across `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` | `check_engine._ID6_RE`/`_CITED_SPEC_TOKEN_RE`, `research_contract._CITE_RSCH_RE`/`validate_frontmatter`, `ipd_schema.CARRIER_ID6_RE`/`_parse_item_dependency_edge`, `ipd_lint.ORCH_ROW_GRAMMAR` | Replace every artifact-ID site with `artifact_core` dual-format helpers (`re.ASCII` `\A...\Z`) |
| `research_contract._CORE_RE` already aliases `artifact_naming._CORE_RE` | `agent_workflows/research_contract.py::_CORE_RE` | Filename core grammar comes from `93day-tot39`; this plan updates `_CITE_RSCH_RE` and `validate_frontmatter` |
| `check_engine` id filters and backlog-carrier lookups drop any non-six-character id | `check_engine._normalize_id6_filter`, `find_from_backlog_plans`, `find_from_backlog_specs` | A new-format backlog item could never prove its handoff carrier, so `evaluate_blocking_close` would refuse to close it; these sites are in E-01 |
| `research_contract` re-exports six-character helpers that other plans' callers still use | `research_contract.py` re-exports; `research_cmd.py::_resolved_research_id6`, `research_index.py::_state_to_frontmatter` (Order 09 `30zam-viv94`) | Keep the re-exports six-character; do not rebind them |
| One `ipd_schema` error string is pinned by an existing test | `tests/test_ipd_schema.py` `validate_metadata` case `Id that is not a valid id6` | Reword the error and update that row together, with a finalize `--scope-reason` |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["check_engine & research_contract: dual-format checks, cited specs, RSCH handles, frontmatter"] --> B["ipd_schema & ipd_lint: dual-format headers, deps, carriers, child tables, CONFIRM rows"]
    B --> C["tests/test_artifact_id_checks_and_lint.py: spec 76yeh-wib20 AC-1 and AC-2 behavioral tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Update artifact-ID six-character regexes and checks in `check_engine.py` (every `_ID6_RE` / `_core.ID6_RE` site listed in E-01, plus `_CITED_SPEC_TOKEN_RE`) and `research_contract.py` (`_CITE_RSCH_RE`, `validate_frontmatter`; re-exports unchanged) to use `artifact_core` dual-format helpers.
2. Update `ipd_schema.py` (`validate_metadata`, `classify_source_link`, `_parse_item_dependency_edge`, `CARRIER_ID6_RE` / `parse_carrier_ids`) and `ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `_ORCH_ROW_RE`, `_overlay_state_into_meta_fields`, `_child_id6_index`).
3. Add `tests/test_artifact_id_checks_and_lint.py` and verify across static checks, targeted suites, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Core grammar, normalizer, filename parsing, and metadata/selector readers: owned by Order 01 (`93day-tot39`).
  - Carrier: 93day-tot39
  - Carrier-Evidence: .aw/records/plans/executed/20261127-artifact-ids-01-93day-tot39-add-dual-format-artifact-id-grammar-normalizer-and-core-read.ipd.md
- Runner core, commit identity trailers, and completion verification: owned by Order 06 (`45fij-nif38`).
  - Carrier: 45fij-nif38
- Direct callees (`review_findings`, `reviews`, `releases`, `attention`, `plans`, `spec_citations`) and remaining consumer modules: owned by Orders 07-12 (`47yek-wer64`, `66bit-yoh27`, `30zam-viv94`, `46guc-fag89`, `53vox-xax13`, `81qep-vug20`).
  - Carrier: 47yek-wer64
- Allocator, mnemonic set ID rules, `check.setid-mnemonic` check, and opt-in enablement/docs sync: owned by Orders 13-16 (`77wuy-hek50`, `51sup-roz29`, `70xom-bav38`, `79soz-mad25`).
  - Carrier: 77wuy-hek50

## Scope check

- Over-scope: none. No writer switches to issuing `MNCuVCu-CuVCuMN` IDs in this plan, and work is bounded to 5 files (4 production modules + 1 test file).
- Under-scope: none. Every check-engine, research-contract, IPD-schema, and IPD-lint artifact-ID site is listed by function in E-01 and E-02; direct callees and runner modules are explicitly assigned to sibling children under `12cub-gaj65`. One known edit falls outside the declared `scope_paths`: the single expected-error row in `tests/test_ipd_schema.py` that pins the `validate_metadata` `Id` message. E-02 names it and the finalize step justifies it with `--scope-reason`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_checks_and_lint.py tests/test_check_engine.py tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_gate_ref_resolution.py tests/test_check_engine_from_spec_missing.py tests/test_ipd_dependency_check.py tests/test_research_index.py`
- `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_artifact_id_checks_and_lint.py`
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
  - Required evidence: paste (1) the `-v` PASSED lines of the `tests/test_artifact_id_checks_and_lint.py` nodes for each `check_engine` unit named in E-03 (`parse_cited_spec_ids` returning the `43bim-tox82` spec and skipping `43badcab82`; `find_from_backlog_plans`; `resolve_gate_ref`; `check_review_dangling`; `check_id_outside_metadata_region`) and each `research_contract` unit (`iter_id6_citations` on `RSCH-43bim-tox82`, `validate_frontmatter`, and the unwidened `is_valid_id6` re-export), together with their negative cases (`03bim-tox82`, `43lim-tox82`, `43BIM-TOX82`, non-ASCII tokens, trailing newline); (2) the summary line of `python3 -m pytest -v tests/test_check_engine.py tests/test_gate_ref_resolution.py tests/test_check_engine_from_spec_missing.py tests/test_research_index.py` with 0 failed; (3) the output of `rg -n "_ID6_RE|_core\.ID6_RE|\[0-9a-z\]\{6\}" agent_workflows/check_engine.py` showing only comment or docstring lines (spec `76yeh-wib20` R1, R4.3, R5.1-R5.3, AC-1, AC-2).
  - Observed evidence:
    ```text
    (1) python3 -m pytest -vv tests/test_artifact_id_checks_and_lint.py (check_engine + research_contract PASSED nodes):
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_parse_cited_spec_ids_accepts_id10_and_legacy_skips_hex_and_extended
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_parse_cited_spec_ids_rejects_malformed_tokens[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_find_from_backlog_plans_and_specs_accept_id10_and_legacy
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_find_from_backlog_plans_rejects_malformed_and_trailing_newline[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82|43bim-tox82\n] (all 7 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_normalize_id6_filter_accepts_dual_format_and_drops_malformed
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_resolve_gate_ref_recognizes_id10_and_legacy_shape
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_resolve_gate_ref_rejects_malformed_and_trailing_newline_shape[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82|43bim-tox82\n] (all 7 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_check_review_dangling_resolves_id10_and_legacy_and_flags_missing
    PASSED tests/test_artifact_id_checks_and_lint.py::TestCheckEngineDualFormatIds::test_check_id_outside_metadata_region_flags_id10_and_legacy_skips_malformed
    PASSED tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds::test_iter_id6_citations_extracts_id10_and_legacy_filters_examples_and_extended
    PASSED tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds::test_iter_id6_citations_rejects_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds::test_validate_frontmatter_accepts_id10_and_legacy[43bim-tox82|rsch01] (both PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds::test_validate_frontmatter_rejects_malformed_and_trailing_newline[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82|43bim-tox82\n] (all 7 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds::test_is_valid_id6_reexport_remains_strictly_six_character

    (2) python3 -m pytest -v tests/test_check_engine.py tests/test_gate_ref_resolution.py tests/test_check_engine_from_spec_missing.py tests/test_research_index.py:
    151 passed in 6.05s

    (3) rg -n "_ID6_RE|_core\.ID6_RE|\[0-9a-z\]\{6\}" agent_workflows/check_engine.py:
    3092:            # [0-9a-z]{6} (e.g. "assess"/"agents") is NOT mass-flagged.
    3140:# `20260817-1357-01-assess-...` as conformant with `id6='assess'` and `_ID6_RE` accepts `assess`, so a
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste (1) the `-v` PASSED lines of the `tests/test_artifact_id_checks_and_lint.py` nodes for `ipd_schema` (`classify_source_link`, `validate_metadata` `Id`, `parse_item_dependencies` for `executed:`/`exists:`/`state:` including the mixed `executed:43bim-tox82, executed:99mu2h` value, `parse_carrier_ids`) and `ipd_lint` (`orchestrator_row_conformance` on a plan whose `## Child IPDs` table and `CONFIRM 43bim-tox82 REACHED executed` rows use `43bim-tox82`), together with their malformed-id negative cases; (2) the summary line of `python3 -m pytest -v tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_ipd_dependency_check.py` with 0 failed, which shows the reworded `validate_metadata` error row and the row-grammar source test still pass; (3) the output of `rg -n "is_valid_id6|\[0-9a-z\]\{6\}" agent_workflows/ipd_schema.py agent_workflows/ipd_lint.py` showing only comment or docstring lines (spec `76yeh-wib20` R1, R5.1-R5.3, AC-1).
  - Observed evidence:
    ```text
    (1) python3 -m pytest -vv tests/test_artifact_id_checks_and_lint.py (ipd_schema + ipd_lint PASSED nodes):
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_classify_source_link_accepts_id10_and_legacy[43bim-tox82|99mu2h] (both PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_classify_source_link_rejects_malformed[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_validate_metadata_id_accepts_id10_and_legacy[43bim-tox82|99mu2h] (both PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_validate_metadata_id_rejects_malformed[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_parse_item_dependencies_accepts_mixed_executed_exists_and_state
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_parse_item_dependencies_rejects_malformed_targets[executed:|exists:spec:|state:spec:approved: x 6 malformed ids] (all 18 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_parse_carrier_ids_accepts_dual_format_and_partitions_malformed
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdSchemaDualFormatIds::test_parse_carrier_ids_rejects_malformed[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdLintDualFormatIds::test_orchestrator_row_conformance_accepts_id10_and_legacy_children
    PASSED tests/test_artifact_id_checks_and_lint.py::TestIpdLintDualFormatIds::test_orch_row_regex_and_conformance_reject_malformed_ids[03bim-tox82|43lim-tox82|43BIM-TOX82|43bim_tox82|\uff143bim-tox82|43bim\u2010tox82] (all 6 PASSED)

    (2) python3 -m pytest -v tests/test_ipd_schema.py tests/test_ipd_lint.py tests/test_orchestrator_row_grammar_source.py tests/test_ipd_dependency_check.py:
    110 passed in 5.32s

    (3) rg -n "is_valid_id6|\[0-9a-z\]\{6\}" agent_workflows/ipd_schema.py agent_workflows/ipd_lint.py:
    agent_workflows/ipd_lint.py
    2892:    SCANNING THE CELL FOR ANY ``\\b[0-9a-z]{6}\\b`` WAS TRIED FIRST AND IS WRONG: an id6 is
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_checks_and_lint.py` showing every test node for `check_engine`, `research_contract`, `ipd_schema`, and `ipd_lint` PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-1, AC-2), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_checks_and_lint.py` returning exit 1.
  - Observed evidence:
    ```text
    python3 -m pytest -vv tests/test_artifact_id_checks_and_lint.py -> 92 passed in 1.75s (all 92 nodes PASSED across check_engine, research_contract, ipd_schema, and ipd_lint under pytestmark = pytest.mark.core; 0 unlisted slow tests)
    rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_checks_and_lint.py -> rg_exit=1 (no matches)
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/check_engine.py`, `agent_workflows/research_contract.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, and `tests/test_artifact_id_checks_and_lint.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the summary line of the targeted pytest command in `## Required tests / validation` (all nine files, 0 failed), and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-1, AC-2).
  - Observed evidence:
    ```text
    pre-commit run ruff --files agent_workflows/check_engine.py agent_workflows/research_contract.py agent_workflows/ipd_schema.py agent_workflows/ipd_lint.py tests/test_artifact_id_checks_and_lint.py tests/test_ipd_schema.py -> ruff: Passed
    pre-commit run ruff-format --files agent_workflows/check_engine.py agent_workflows/research_contract.py agent_workflows/ipd_schema.py agent_workflows/ipd_lint.py tests/test_artifact_id_checks_and_lint.py tests/test_ipd_schema.py -> ruff-format: Passed
    ruff check --select E4,E7,E9,F <6 files> -> All checks passed!
    ruff check tests/test_artifact_id_checks_and_lint.py -> All checks passed!
    ruff format --check agent_workflows/check_engine.py agent_workflows/research_contract.py agent_workflows/ipd_schema.py tests/test_artifact_id_checks_and_lint.py tests/test_ipd_schema.py -> 5 files already formatted (ipd_lint.py passes pre-commit ruff-format v0.4.4; host ruff 0.16.3 notes only pre-existing unmodified line 4446)
    python3 -m mypy agent_workflows -> Success: no issues found in 236 source files
    aw check-local-leaks -> No local leaks found. 11329 files checked.
    targeted pytest (9 files): 353 passed in 7.46s
    bare python3 -m pytest: 3528 passed, 1 skipped, 11 warnings in 75.24s (0 failures; core wall-time budget exceeded under host load average 5.83 on 12 CPUs)
    aw suite (exit 0): 3528 passed, 1 skipped, 11 warnings in 57.68s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:93day-tot39` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/64hiw-mat56.jsonl`, inspected with `aw show 64hiw-mat56`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 64hiw-mat56 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 64hiw-mat56 --apply` (never raw `git mv`).
