---
id: 13kev-zuf70
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/13kev-zuf70.jsonl; use `aw show 13kev-zuf70`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Harden m0001 rename and citation planner for dot slugs, annotated Order, multi-error refusals, and prefix warnings

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement graduated backlog item `69huk-zos36` (`.aw/records/backlog/graduated/20261125-hardm0001-01-69huk-zos36-m0001-renames-multi-error-dots-order-citations.backlog.md`) by closing the remaining filename-parsing, `Order`-parsing, multi-error refusal aggregation, and citation-warning reporting gaps in the `m0001` metadata-v2 migration:

1. Update `agent_workflows/artifact_naming.py` so legacy timestamp and dated-slug filename parsers match only known `ARTIFACT_TYPE_FACETS` before `.md` when folding earlier dot-separated segments (such as `.execute` in `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md`) into the slug, while keeping unknown trailing facets distinguishable for non-research refusals and research `<model>.<kind>` parsing.
2. Align `tools/migrations/m0001_renames.py` so dotted non-research legacy slugs normalize to strict kebab-case, research `<model>.<kind>` suffixes remain intact when `<kind>` overlaps `ARTIFACT_TYPE_FACETS` (such as `roadmap`), and both `_parse_order_int` and first-pass unmapped-plan `Order` indexing accept leading-integer parenthetical annotations (and parenthetical-only fallback) while rejecting non-integer or negative leading `Order` values.
3. Refactor `tools/migrations/m0001_renames.py::build_rename_map` to collect every rename-stage refusal across the repository (`Order`, unknown facet, invalid `Id`, invalid journal `id6`, `id6` collisions, duplicate legacy filenames, and duplicate `(Set, Order)` collisions) in one pass and raise a single `RenameRefusalError` listing every finding without calling optional Large Language Model (LLM) SetID generation or writing to the journal.
4. Surface recorded cross-type legacy `YYYYMMDD-HHMM-NN` short-handle ambiguity warnings in full in `tools/migrations/m0001_renames.py::CitationPlan.format_report` and `agent_workflows/cli.py::_print_metadata_migration_report`, update the stale `plan_citation_rewrites` docstring, and add behavioral regression tests for all four areas.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Dot-containing legacy slug parsing in `artifact_naming`

- [x] E-01 Update `agent_workflows/artifact_naming.py` (`_LEGACY_TIMESTAMP_RE` and `_DATED_SLUG_FACET_RE`) so filenames ending in a known `.<facet>.md` token from `ARTIFACT_TYPE_FACETS` fold earlier dot-separated segments into the `slug` capture group while filenames ending in an unknown trailing suffix continue to capture that suffix in `facet`.
  - Depends on: none
  - Expected outcome: `artifact_naming._LEGACY_TIMESTAMP_RE.match("20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md")` matches with `slug == "contracts-review-prompt-generator.execute"` and `facet == "prompt"`. Multi-dot legacy names ending in a known facet (for example `20260710-1800-00-foo.v2.1.ipd.md` and `20260710-1800-00-foo.ipd.prompt.md`) capture the final known facet in `facet` and all earlier dot-separated segments in `slug`. Legacy names with no dot (for example `20260710-1800-00-simple-slug.md`) still match with `facet is None`. Legacy names ending in an unknown suffix not in `ARTIFACT_TYPE_FACETS` (for example `20260802-1200-01-weird.bogus.md`, `20260722-1547-01-not-research.reference.md`, and research names such as `20260721-0900-02-study-report.opus47.research-report.md`) continue to capture the unknown or research suffix in `facet` so non-research unknown-facet refusals and research `<model>.<kind>` parsing remain intact. `_DATED_SLUG_FACET_RE` applies the same slug-and-facet rule for dated-slug filenames (`20260710-contracts-review-prompt-generator.execute.prompt.md`).
  - Execution state: performed

### Task group 2: Legacy slug normalization, research facet preservation, and annotated `Order` parsing in `m0001_renames`

- [x] E-02 Update `tools/migrations/m0001_renames.py` (`_parse_order_int`, `_parse_non_legacy_name_parts`, `build_rename_map`, and proposed helper `_restore_research_model_facet`) to normalize dot-containing non-research legacy slugs, preserve research `<model>.<kind>` suffixes when `<kind>` overlaps `ARTIFACT_TYPE_FACETS`, and handle annotated `Order` values consistently across both passes of `build_rename_map`.
  - Depends on: E-01
  - Expected outcome: When `build_rename_map` parses a non-research legacy record whose `slug` contains dots (such as `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md`), `slug_str` is normalized with `artifact_core.kebab` so both `RenameEntry.slug` and `RenameEntry.new_name` contain strict kebab-case (`contracts-review-prompt-generator-execute`) and `artifact_naming.parse_clustered(entry.new_name)` matches. For `research/` records whose filename ends in a token shared by `ARTIFACT_TYPE_FACETS` and `research_contract.KINDS` (such as `20260721-0900-02-study-report.opus47.roadmap.md`, dated-slug `20260721-study-report.opus47.roadmap.md`, or hyphen-dated `2026-07-21-study-report.opus47.roadmap.md`), `_restore_research_model_facet` (proposed, called in both `build_rename_map` and `_parse_non_legacy_name_parts`) checks whether `slug_str` has a non-empty prefix before its last `.` and `<last-dot-segment-of-slug>.<facet>` parses via `_parse_research_facet_tokens` as a valid `(model, kind, None)` pair, restoring `slug="study-report"` and `raw_facet="opus47.roadmap"` before calling `_build_research_clustered_name`. `_parse_order_int` accepts integer strings and leading integers followed by parenthetical annotations (such as `0 (orchestrator)` and `4 (hot-path domain slice; child of the -04 slice orchestrator)`), preserves `None` fallback for empty strings and parenthetical-only legacy notes (such as `(assessment companion to Phase 4)`), and raises `RenameRefusalError` for non-integer leading tokens (such as `abc`, `abc (note)`, or `4 extra`) and negative integers (such as `-1` or `-1 (note)`). In `build_rename_map`'s first pass over unmapped clustered plans, `Order` parsing calls `_parse_order_int(str(raw_ord), rel_path)` inside `try ... except RenameRefusalError: order_nn = None` (falling back to filename `nn` on `None` or refusal) instead of raw `int(str(raw_ord).strip())`, so an unmapped plan declaring `- Order: 17 (note)` indexes under `Order=17` without turning an unmapped plan's bad `Order` into a first-pass crash.
  - Execution state: performed

### Task group 3: Single-pass multi-error aggregation in `m0001_renames.build_rename_map`

- [x] E-03 Refactor `tools/migrations/m0001_renames.py` (`RenameRefusalError`, `_parse_non_legacy_name_parts`, and `build_rename_map`) to collect all rename-stage refusals in one pass and raise a single aggregated `RenameRefusalError`.
  - Depends on: E-02
  - Expected outcome: `RenameRefusalError` accepts an optional keyword-only `errors: Optional[Sequence[str]] = None` argument and exposes `self.errors: Tuple[str, ...]` (defaulting to `(message,)`) while remaining backward-compatible with single-argument construction and `(layout_migration.MigrationError, ValueError)` inheritance. `build_rename_map` collects every rename-stage refusal in a `refusals: List[str]` list rather than failing fast on the first invalid file, covering: unknown facets on legacy-timestamp and non-legacy records, invalid declared `Id` values, invalid journal `id6` entries, Refusal (c) `id6` collisions against existing records and across mapped records (checked in a post-loop pass so each colliding `id6` is emitted once listing all sorted owners), non-integer or negative `Order` values from `_parse_order_int`, Refusal (b) duplicate legacy filenames across all `rename_targets` (including records that also have per-record errors), and Refusal (a) mapped plan `(Set, Order)` collisions against unmapped plans and among multiple mapped plans (checked in a post-loop pass so each colliding `(Set, Order)` pair is emitted once listing all colliding paths). Per-record validation checks all independent fields on each record and skips staging/calling `artifact_naming.build_clustered_name` for any record with an invalid facet, `Id`/`id6`, or `Order` (preventing unhandled `ValueError` or bogus `(Set, default_nn)` collisions), while collision checks still run on every valid staged record before raising. Duplicate legacy filenames (Refusal (b)) and declared-Set `(Set, Order)` collisions (Refusal (a)) are checked before optional LLM SetID generation, and LLM SetID generation runs only when `not refusals`. When `refusals` is non-empty, `build_rename_map` makes zero calls to `setid_chat_fn` or HTTP endpoints, does not mutate or write `journal` (in-memory dict or file), and raises `RenameRefusalError` with the single message unchanged when `len(refusals) == 1` or a multi-line summary header listing every finding when `len(refusals) > 1`.
  - Execution state: performed

### Task group 4: Cross-type legacy prefix ambiguity warning reporting in `m0001_renames` and `cli`

- [x] E-04 Update `tools/migrations/m0001_renames.py` (`CitationPlan.format_report` and `plan_citation_rewrites` docstring) and `agent_workflows/cli.py` (`_print_metadata_migration_report`) so cross-type legacy `YYYYMMDD-HHMM-NN` short-handle ambiguity warnings recorded on `CitationPlan.warnings` are visibly printed in migration reports.
  - Depends on: none
  - Expected outcome: `tools/migrations/m0001_renames.py::plan_citation_rewrites` continues to record `warnings` from `artifact_refs.plan_reference_rewrites_with_warnings` on `CitationPlan.warnings` without raising `RenameRefusalError` (while continuing to raise `RenameRefusalError` for out-of-scratch records resolution, out-of-scratch edits, and sidecar paths), and its docstring accurately reflects that warning-recording behavior instead of claiming refusal on any warning. `CitationPlan.format_report()` appends a `Warnings:` block listing each warning string whenever `self.warnings` is non-empty (leaving output unchanged when `self.warnings` is empty). `agent_workflows/cli.py::_print_metadata_migration_report` prints every entry of `citations.get("warnings")` via `term.status("warn", str(warn))` directly under the `Citations:` summary line whenever warnings are present, matching the existing `preflight.get("warnings")` rendering in the Command-Line Interface (CLI) report.
  - Execution state: performed

### Task group 5: Behavioral regression tests and full suite validation

- [x] E-05 Add behavioral regression tests in `tests/test_artifact_naming_round_trip.py` and `tests/test_m0001_renames.py` covering all four hardened behaviors and run targeted and full `python3 -m pytest` validation.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: `tests/test_artifact_naming_round_trip.py` verifies `artifact_naming.parse_legacy_timestamp` and `_DATED_SLUG_FACET_RE` on dot-containing legacy prompt/IPD slugs ending in known `ARTIFACT_TYPE_FACETS`, bare `.md` legacy names, unknown trailing facets (`.bogus.md`, `.reference.md`), and research `<model>.<kind>.md` names. `tests/test_m0001_renames.py` verifies: (1) `build_rename_map` renames `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md` cleanly to a `parse_clustered`-valid `.prompt.md` name with `-execute` folded into the slug while still refusing `.bogus.md`/`.reference.md` on non-research files and preserving `20260721-0900-02-study-report.opus47.roadmap.md` as `model="opus47", kind="roadmap"` under `research/`; (2) `_parse_order_int` and `build_rename_map` accept `0 (orchestrator)`, `4 (hot-path domain slice; child of the -04 slice orchestrator)`, and `(assessment companion)` fallback, honor annotated `Order` on unmapped clustered plans, and reject `abc`, `abc (note)`, `4 extra`, and `-1`; (3) `build_rename_map` aggregates simultaneous invalid `Order`, unknown facet, duplicate legacy filename, and duplicate `(Set, Order)` collisions into a single `RenameRefusalError` with all filenames and refusal details present, zero LLM calls, and no journal file writes; and (4) `plan_citation_rewrites`, `apply_step3`, `CitationPlan.format_report`, and `cli._print_metadata_migration_report` handle a cross-type shared `YYYYMMDD-HHMM-NN` prefix (an executed plan and a research document created in the same minute) without raising `RenameRefusalError`, surface the warning text in `CitationPlan.warnings`, `format_report()`, and CLI output, rewrite unambiguous full-filename citations, and leave ambiguous bare short-handle citations unchanged. Targeted suites and the full `python3 -m pytest` suite pass with zero failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Relocated migration modules (commit `9676e8140`)**: One-time migration modules were extracted from `agent_workflows/migrations/` into `tools/migrations/`. Backlog item `69huk-zos36` predates that move and cites `agent_workflows/migrations/m0001_renames.py`; the live module path is `tools/migrations/m0001_renames.py`, while `agent_workflows/artifact_naming.py` remains in `agent_workflows/`.
- **Already-landed partial fixes verified in `HEAD`**:
  - `tools/migrations/m0001_renames.py::_parse_order_int` already strips parenthetical notes via `cleaned.split("(", 1)[0].strip()` and returns `None` when `not head`. That `None` fallback for parenthetical-only values (such as `- Order: (assessment companion to Phase 4)`) is load-bearing and tested by `tests/test_m0001_roundtrip.py::test_legacy_narrative_headers_and_annotated_order_preserve_verbatim` and matched by `tools/migrations/m0001_convert.py::_parse_legacy_order`. However, `build_rename_map`'s first-pass unmapped-plan `Order` indexing still calls raw `int(str(raw_ord).strip())`, negative integers are not rejected, and `tests/test_m0001_renames.py` lacks direct unit tests for `_parse_order_int`.
  - `tools/migrations/m0001_renames.py::plan_citation_rewrites` already stopped raising `RenameRefusalError` on `warnings` from `artifact_refs.plan_reference_rewrites_with_warnings` and stores `warnings=tuple(warnings)` on `CitationPlan`. However, its docstring still claims it refuses on any warning, `CitationPlan.format_report()` prints only `{len(self.warnings)} warning(s)` without listing the warning lines, `agent_workflows/cli.py::_print_metadata_migration_report` prints only `{warn_cnt} ambiguity warnings` without printing `citations.get("warnings")`, and `tests/test_m0001_renames.py` lacks a behavioral test proving full-filename citations rewrite while ambiguous short-handle citations remain untouched.
- **Preserving unknown-facet refusals and research `<model>.<kind>` suffixes**: Existing tests `tests/test_m0001_renames.py::test_build_rename_map_refusals_and_unmapped_duplicates` (`.bogus.md`) and `test_build_rename_map_handles_research_contract_and_legacy_research_facets` (`.reference.md` on non-research, plus `.opus47.research-report.md`, `.reference.md`, and `.finding.md` on research) require unknown trailing suffixes not in `ARTIFACT_TYPE_FACETS` to stay in the `facet` group rather than silently folding into `slug`. Additionally, `"roadmap"` appears in both `artifact_naming.ARTIFACT_TYPE_FACETS` and `research_contract.KINDS`, so research files ending in `.<model>.roadmap.md` need model-facet restoration in `m0001_renames.py`.
- **Behavioral tests only (`GEMINI.md`, `GUIDING_PRINCIPLES` P16)**: All tests must execute real code against real values and temporary Git repositories and assert on observable outputs, exceptions, return values, and file contents; never write Abstract Syntax Tree (AST), `inspect`, or source-code-reading tests.
- **Test runner invocation (`GEMINI.md`)**: Run bare `python3 -m pytest` (never pass `-n0`, an extra `-q`, or `-p no:randomly`).

## Findings

| ID | Location | Finding | Plan item |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/artifact_naming.py::_LEGACY_TIMESTAMP_RE`, `agent_workflows/artifact_naming.py::_DATED_SLUG_FACET_RE` | Excludes `.` from `slug` while allowing `.` in `facet`, misparsing `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md` as `facet='execute.prompt'` and triggering `unknown facet` refusal in `tools/migrations/m0001_renames.py::build_rename_map`. | E-01, E-02, E-05 |
| F-02 | `tools/migrations/m0001_renames.py::_parse_order_int`, `tools/migrations/m0001_renames.py::build_rename_map` | `_parse_order_int` already strips parenthetical notes and preserves parenthetical-only fallback, but does not reject negative integers, has no direct unit tests in `tests/test_m0001_renames.py`, and `build_rename_map`'s first pass over unmapped clustered plans still parses `Order` with raw `int(...)` instead of `_parse_order_int`. | E-02, E-05 |
| F-03 | `tools/migrations/m0001_renames.py::build_rename_map`, `tools/migrations/m0001_renames.py::_parse_non_legacy_name_parts` | Raises `RenameRefusalError` immediately at the first refusal site (`Order`, unknown facet, invalid `Id`, invalid journal `id6`, `id6` collision, duplicate legacy filename, or duplicate `(Set, Order)`), forcing operators to re-run `aw migrate metadata` repeatedly to uncover one finding at a time. | E-03, E-05 |
| F-04 | `tools/migrations/m0001_renames.py::CitationPlan.format_report`, `tools/migrations/m0001_renames.py::plan_citation_rewrites`; `agent_workflows/cli.py::_print_metadata_migration_report` | `plan_citation_rewrites` records warnings on `CitationPlan.warnings` without refusing, but its docstring still states it refuses on any warning, and neither `CitationPlan.format_report()` nor `cli._print_metadata_migration_report()` prints the actual warning strings from `warnings`. | E-04, E-05 |

## Proposed changes (ordered, validatable)

### Target flow

```mermaid
flowchart TD
    Scan["Scan legacy records in m0001_renames.build_rename_map"] --> ParseName["Parse filename via artifact_naming._LEGACY_TIMESTAMP_RE / _DATED_SLUG_FACET_RE"]
    ParseName --> KnownFacet{"Ends in known ARTIFACT_TYPE_FACETS?"}
    KnownFacet -->|Yes| FoldSlug["Fold earlier dot segments into slug; restore research model.kind if research/"]
    KnownFacet -->|No| KeepFacet["Capture trailing suffix in facet (refused if non-research; parsed by research_contract if research/)"]
    FoldSlug --> ParseOrder["Parse Order via _parse_order_int (accept leading int + parenthetical note; fallback on parenthetical-only)"]
    KeepFacet --> ParseOrder
    ParseOrder --> Collect["Collect all Order, unknown facet, Id, id6 collision, duplicate filename, and duplicate (Set, Order) errors in one pass"]
    Collect --> HasErrors{"Any rename-stage refusals collected?"}
    HasErrors -->|Yes| RefuseAll["Skip LLM SetID calls and journal writes; raise one RenameRefusalError listing every finding"]
    HasErrors -->|No| Cite["Run plan_citation_rewrites via artifact_refs.plan_reference_rewrites_with_warnings"]
    Cite --> CrossType{"Shared legacy YYYYMMDD-HHMM-NN prefix or stem warning?"}
    CrossType -->|Yes| Warn["Record on CitationPlan.warnings; print in format_report and CLI report; rewrite unambiguous citations; leave ambiguous short handles untouched"]
    CrossType -->|No| Rewrite["Rewrite all planned citations cleanly"]
```

1. **`agent_workflows/artifact_naming.py` (E-01):**
   - Update `_LEGACY_TIMESTAMP_RE` and `_DATED_SLUG_FACET_RE` to use a shared slug-and-facet tail pattern:
     `(?P<slug>[a-z0-9-]+(?:\.[a-z0-9-]+)*(?=\.(?:` + `_FACET_ALT` + `)\.md\Z)|[a-z0-9-]+)(?:\.(?P<facet>[a-z0-9.-]+))?\.md\Z`.
   - When the final dot-separated segment before `.md` is in `ARTIFACT_TYPE_FACETS`, earlier dot-separated segments fold into `slug` and the final known facet lands in `facet`. When no known facet ends the filename, the fallback branch matches `[a-z0-9-]+` as `slug` and captures any trailing unknown or research suffix in `facet`.
2. **`tools/migrations/m0001_renames.py` (E-02, E-03, E-04):**
   - Add helper `_restore_research_model_facet(slug_str: str, facet: Optional[str], repo_root: Path) -> Tuple[str, Optional[str]]` (proposed) used for `is_research` paths in `build_rename_map` and `_parse_non_legacy_name_parts` (both `_DATED_SLUG_FACET_RE` and `_HYPHEN_DATE_PREFIX_RE` branches) when `facet is not None` and `"." in slug_str`: split on the last `.`, require a non-empty prefix, and restore `(prefix, f"{last_seg}.{facet}")` when `_parse_research_facet_tokens(f"{last_seg}.{facet}", repo_root)` returns a valid `(model, kind, None)`.
   - Normalize dotted non-research legacy slugs in `build_rename_map` with `artifact_core.kebab(slug_str)` so `RenameEntry.slug` matches `build_clustered_name`'s kebab-cased output.
   - Update `_parse_order_int` to reject negative integers (`val < 0`) with `RenameRefusalError` while keeping leading-integer parenthetical stripping and parenthetical-only `None` fallback intact; update `build_rename_map`'s first-pass unmapped-plan `Order` extraction to call `_parse_order_int(str(raw_ord), rel_path)` inside `try ... except RenameRefusalError: order_nn = None` instead of raw `int(...)`.
   - Extend `RenameRefusalError` with optional keyword-only `errors: Optional[Sequence[str]] = None` stored as `self.errors: Tuple[str, ...]`.
   - Refactor `build_rename_map` (catching `RenameRefusalError` from `_parse_non_legacy_name_parts` and `_parse_order_int`) to accumulate every refusal across all candidate records into `refusals: List[str]`: check all independent per-record validations (`unknown facet`, `invalid Id`, `invalid journal id6`, `Refusal (c)` existing-record `id6` collision, `Order`), record `by_old_name` for every `rename_targets` entry, skip staging any record with a per-record error (so `build_clustered_name` never receives an unknown facet or missing `id6`/`order_nn`), run post-loop deduplicated checks for `Refusal (c)` mapped `id6` collisions, `Refusal (b)` duplicate legacy filenames, and pre-LLM declared-Set `Refusal (a)` `(Set, Order)` collisions, gate LLM SetID generation on `if not refusals and gen_items:`, run post-assembly `Refusal (a)` checks (emitted once per colliding `(Set, Order)` pair), and raise one aggregated `RenameRefusalError` before mutating or writing `journal` when `refusals` is non-empty.
   - Update `plan_citation_rewrites`'s docstring to state that ambiguity warnings are recorded on `CitationPlan.warnings` rather than causing refusal, and update `CitationPlan.format_report()` to append a `Warnings:` block listing each entry in `self.warnings` when non-empty.
3. **`agent_workflows/cli.py` (E-04):**
   - In `_print_metadata_migration_report`, render every warning in `citations.get("warnings") or []` with `term.status("warn", str(warn))` directly below the `Citations:` summary line.
4. **`tests/test_artifact_naming_round_trip.py` and `tests/test_m0001_renames.py` (E-05):**
   - Add behavioral regression tests for every acceptance criterion and boundary condition described in E-05.

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Every file in `Scope-Paths` directly implements or tests one of the five acceptance criteria of backlog item `69huk-zos36` (including `agent_workflows/cli.py::_print_metadata_migration_report` so recorded citation warnings are surfaced in the CLI migration report per Acceptance Criterion 4). `agent_workflows/artifact_refs.py::plan_reference_rewrites_with_warnings` requires no edits because it already rewrites unambiguous full-filename citations while leaving ambiguous shared `YYYYMMDD-HHMM-NN` short handles untouched and returning warnings; `tools/aw_repo_survey.py::_LEGACY_TIMESTAMP_RE` is a standalone survey script not imported by `agent_workflows` or `tools/migrations`.
- Under-scope: none. All five acceptance criteria of backlog item `69huk-zos36` are mapped to E-01 through E-05 and V-01 through V-05, accounting for the post-`9676e8140` relocation of `m0001_renames.py` to `tools/migrations/m0001_renames.py`.

## Required tests / validation

1. Run targeted naming, rename, roundtrip, and migrate CLI test suites via `aw test 13kev-zuf70 -- python3 -m pytest tests/test_artifact_naming_round_trip.py tests/test_m0001_renames.py tests/test_m0001_roundtrip.py tests/test_artifact_id_readers.py tests/test_migrate_cli.py`.
2. Run the full repository test suite via `aw test 13kev-zuf70 -- python3 -m pytest` (bare invocation; no `-n0`, no extra `-q`, no `-p no:randomly`).
3. Inspect `git diff --stat` against the declared `Scope-Paths` (justifying any required out-of-scope or unmodified path via `--scope-reason` / `--scope-ack` at finalization).

## Spec / documentation sync

N/A: this plan hardens existing `m0001` migration behavior (spec `45xew-rij49` and `artifact_naming` contract `48foh-kop83`) without adding new CLI flags, configuration keys, or artifact schema fields; the stale docstring in `tools/migrations/m0001_renames.py::plan_citation_rewrites` is updated in E-04.

## Open questions

No open questions. Every behavioral requirement, compatibility boundary (including parenthetical-only `Order` fallback, non-research unknown-facet refusals, and research `<model>.<kind>` preservation), and report-surfacing detail is established by backlog item `69huk-zos36` and existing repository tests.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output showing all new and existing tests in `tests/test_artifact_naming_round_trip.py` and `tests/test_artifact_id_readers.py` pass, proving `artifact_naming.parse_legacy_timestamp` and `_DATED_SLUG_FACET_RE` parse `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md` as `slug="contracts-review-prompt-generator.execute"`, `facet="prompt"`, while keeping `.bogus.md`, `.reference.md`, and `.opus47.research-report.md` trailing suffixes in `facet`.
  - Observed evidence: `python3 -m pytest tests/test_artifact_naming_round_trip.py tests/test_artifact_id_readers.py` exited 0: `67 passed in 1.85s` (`0 unlisted slow tests`). Focused check `python3 -m pytest -v -k "test_legacy_timestamp_and_dated_slug_fold_dots_only_for_known_facets or test_clustered_" tests/test_artifact_naming_round_trip.py` exited 0: `3 passed in 1.59s`.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output showing the new dot-slug, research `.opus47.roadmap.md`, and annotated/invalid `Order` tests in `tests/test_m0001_renames.py` plus `tests/test_m0001_roundtrip.py` (preserving legacy narrative headers and parenthetical-only `Order` fallback, for example `test_legacy_narrative_headers_and_annotated_order_preserve_verbatim`) pass, proving: (a) `20260710-1800-00-contracts-review-prompt-generator.execute.prompt.md` renames to a `parse_clustered`-valid `.prompt.md` name with `-execute` in the slug; (b) `20260721-0900-02-study-report.opus47.roadmap.md` under `research/` preserves `model="opus47"` and `kind="roadmap"`; (c) `_parse_order_int` accepts `0 (orchestrator)`, `4 (hot-path domain slice; child of the -04 slice orchestrator)`, and `(assessment companion)` fallback while rejecting `abc`, `abc (note)`, `4 extra`, and `-1`; and (d) an unmapped clustered plan with annotated `Order: 17 (note)` indexes under `Order=17`.
  - Observed evidence: `python3 -m pytest -v -k "test_build_rename_map_dot_slug_and_research_overlapping_roadmap_facet or test_parse_order_int_and_annotated_order_across_mapped_and_unmapped_plans or test_legacy_narrative_headers_and_annotated_order_preserve_verbatim" tests/test_m0001_renames.py tests/test_m0001_roundtrip.py` exited 0: `3 passed in 2.82s`. Combined `python3 -m pytest tests/test_m0001_renames.py tests/test_m0001_roundtrip.py tests/test_migrate_cli.py` exited 0: `50 passed in 3.11s`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output showing the new multi-error aggregation test and all existing refusal tests in `tests/test_m0001_renames.py` pass, proving a single `build_rename_map` call on a repository with simultaneous invalid `Order`, unknown facet, duplicate legacy filename, and duplicate `(Set, Order)` collisions raises one `RenameRefusalError` listing every finding (and exposing them via `.errors`), makes zero calls to `setid_chat_fn`, and writes no journal file.
  - Observed evidence: `python3 -m pytest -v -k "refusal or aggregates_all_refusals" tests/test_m0001_renames.py` exited 0: `2 passed in 2.87s` (`test_build_rename_map_refusals_and_unmapped_duplicates` and `test_build_rename_map_aggregates_all_refusals_without_llm_or_journal_writes`).
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output showing the new cross-type prefix collision test in `tests/test_m0001_renames.py` and existing tests in `tests/test_m0001_roundtrip.py` and `tests/test_migrate_cli.py` pass, proving that when an executed plan and a research document share `YYYYMMDD-HHMM-NN`: (a) `plan_citation_rewrites` succeeds without raising `RenameRefusalError` and populates `CitationPlan.warnings`; (b) `CitationPlan.format_report()` and `cli._print_metadata_migration_report()` print the warning text; (c) `apply_step3` rewrites unambiguous full-filename citations to both files while leaving ambiguous bare `YYYYMMDD-HHMM-NN` short-handle citations unchanged; and (d) out-of-scratch and sidecar refusals remain intact.
  - Observed evidence: `python3 -m pytest -v -k "test_cross_type_legacy_prefix_collision_warns_and_preserves_short_handles or test_plan_citation_rewrites_guard_and_gitignored_scratch_root" tests/test_m0001_renames.py` exited 0: `2 passed in 1.74s`. Combined `python3 -m pytest tests/test_m0001_renames.py tests/test_m0001_roundtrip.py tests/test_migrate_cli.py` exited 0: `50 passed in 3.11s`. `aw test 13kev-zuf70 -- python3 -m pytest tests/test_artifact_naming_round_trip.py tests/test_m0001_renames.py tests/test_m0001_roundtrip.py tests/test_artifact_id_readers.py tests/test_migrate_cli.py` exited 0 (`aw test: recorded evidence for 13kev-zuf70 (exit 0, PASS) bound to tree 4faa0cb7a08d`).
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the full `python3 -m pytest` pass summary (exit code `0`, pass/skip counts) and `git diff --stat` confirming modified files against the declared `Scope-Paths`.
  - Observed evidence: `aw suite` exited 0: `4456 passed, 1 skipped, 11 warnings in 89.98s (0:01:29)` (`0 unlisted slow tests`). `aw test 13kev-zuf70 -- aw suite` exited 0 (`aw test: recorded evidence for 13kev-zuf70 (exit 0, PASS) bound to tree 4faa0cb7a08d`). `git diff --stat` shows 5 modified files matching the declared `Scope-Paths`: `agent_workflows/artifact_naming.py` (+12/-5), `agent_workflows/cli.py` (+4/-1), `tests/test_artifact_naming_round_trip.py` (+79), `tests/test_m0001_renames.py` (+402), `tools/migrations/m0001_renames.py` (+261/-88) (`5 files changed, 753 insertions(+), 89 deletions(-)`).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval and open questions:** Do not execute this plan until it is `reviewed` and `approved` (or `auto-approved`). All blocking open questions must be resolved before execution starts (none remain open).
2. **Scope fence:** `Scope-Paths` declares the expected file set (`agent_workflows/artifact_naming.py`, `tools/migrations/m0001_renames.py`, `agent_workflows/cli.py`, `tests/test_artifact_naming_round_trip.py`, `tests/test_m0001_renames.py`). Do not stop over a scope question: if execution genuinely requires an out-of-scope edit or leaves a declared path unmodified, justify each path via `--scope-reason` or `--scope-ack` at finalization.
3. **Verification honesty:** Every `Observed evidence:` field MUST contain verbatim pasted command output from real execution in this lane (never paraphrased claims or unrun test results), recorded through `aw test 13kev-zuf70 -- <cmd>` where applicable. Every test must assert observable behavior and outcomes (never `inspect`, `ast`, or source-code scanning).
4. **Commits and push:** Commit only your own modified paths through `aw commit 13kev-zuf70 -- <paths>`. Never revert, stage, or commit another party's uncommitted changes, and never push without explicit human instruction.
5. **Lifecycle transition:** All `E-*` items must be `performed` and all `V-*` items must be `pass` before finalization. Never hand-run `git mv` into `executed/`. Under an autonomous runner (`aw oc run`, `aw agy run`, `aw codex run`, `aw kiro run` with `self_finalize`), leave `aw ipd begin` and the final `aw ipd finalize 13kev-zuf70` transition to the driver; only a standalone/manual executor runs `aw ipd begin 13kev-zuf70 --actor <actor>` before editing and `aw ipd finalize 13kev-zuf70 --actor <actor> -m "<message>" --apply` after all validation passes.
