---
id: 58xac-woj13
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/58xac-woj13.jsonl; use `aw show 58xac-woj13`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add D177 ACE facet grammar, research ace verbs, drift checks, and R-97 pipeline position

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Extend the repository filename grammar and research owner Command-Line Interface (CLI) verbs to support Decision D177 Agent Coding Environment (ACE) attribution facets (`[.<ace>][.<model>]`), enforce ACE drift checks in the research index, and update `agent_workflows/research_index.py::derive_pipeline_positions` to the status-aware rule of specification `37jip-mej96`. This plan establishes the shared naming and research-index foundation for Set `awsynth` before runner profiles, state persistence, and the `aw synth` engine build on top of it.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared D177 ACE facet grammar

- [x] E-01 Define the closed `ACES` tuple and tighten `agent_workflows/artifact_naming.py::parse_attributed` for D177 ACE validation (`37jip-mej96 R-94`).
  1. Export `ACES = ("opencode", "agy", "codex", "claude")` as the single closed tuple of permitted ACE filename facets in `agent_workflows/artifact_naming.py`.
  2. Tighten `agent_workflows/artifact_naming.py::parse_attributed` so that when three post-core facets (`<ace>.<model>.<type>`) are present, `<ace>` must belong to `ACES`; otherwise return `None`. Keep two post-core facets (`<model>.<type>`) parsing as `(ace=None, model=<model>, type=<type>)`, one facet (`<type>`) as `(ace=None, model=None, type=<type>)`, zero facets as `(ace=None, model=None, type=None)`, and four or more facets returning `None`. Preserve the open `<type>` slot in `parse_attributed` so existing callers (such as `tests/test_artifact_id_readers.py` parsing `.findings.md`) continue working while `agent_workflows/check_engine.py::check_names` checks `_attr.type == facet`.
  3. Preserve `agent_workflows/artifact_naming.py::_CLUSTERED_RE`, `is_clustered_conformant`, and `is_plan_name_conformant` as the strict unattributed closed-facet clustered grammar so stray unattributed dotted slugs (such as `bad.stray.spec.md` and `bad.stray.dots.spec.md` in `tests/test_check_d177_names.py`) remain rejected by `IPD-N001` and `check.name-nonconformant`. Confirm that `agent_workflows/check_engine.py::check_names` already delegates D177-attributed names to `artifact_naming.parse_attributed` as the single parser paired with metadata-log agreement, so enforcing `ACES` in `parse_attributed` rejects any unlisted ACE token even when its metadata log declares that unlisted token.
  - Depends on: none
  - Expected outcome: `agent_workflows/artifact_naming.py::ACES` is the single closed ACE tuple, `parse_attributed` rejects unknown ACE tokens (for example `.foo.opus55high.prompt.md`), unattributed dotted slugs remain rejected by `is_plan_name_conformant` and `check_names`, and the six existing `specflow` prompts remain conformant with zero `check.name-nonconformant` findings under `aw check prompts --all`.
  - Execution state: performed

- [x] E-02 Extend `agent_workflows/research_contract.py` and `agent_workflows/model_vocab.py` to parse, format, and validate `[.<ace>][.<model>].<kind>.md` (`37jip-mej96 R-90`).
  1. Import `ACES` from `agent_workflows.artifact_naming` (re-exporting it on `agent_workflows/research_contract.py`) and append an optional `ace: Optional[str] = None` field as the final field of `agent_workflows/research_contract.py::ResearchName` (after `kind: str`, so `NamedTuple` default rules hold and callers that construct `ResearchName` without `ace` keep working).
  2. Update `agent_workflows/research_contract.py::parse_name` to accept 2, 3, or 4 dotted segments before `.md`: `<core>.<kind>.md` (`ace=None, model=None`), `<core>.<model>.<kind>.md` (`ace=None, model=<model>`), and `<core>.<ace>.<model>.<kind>.md` (`ace=<ace>, model=<model>`). Validate `<ace>` against `ACES` (returning a structured `NameError_` when outside `ACES`), validate `<model>` with `normalize_model`, and refuse 5 or more segments (four or more facets) with a clear error message.
  3. Update `agent_workflows/research_contract.py::format_name` to emit `.<ace>` before `.<model>` when `ace` is set, raising `ValueError` when `ace` is outside `ACES` or when `ace` is set without `model` (because a single middle facet parses as `<model>`, never `<ace>`). Ensure `format_name(parse_name(x)[0]) == x` for every valid two-facet, one-facet, and unattributed research filename.
  4. Update `agent_workflows/research_contract.py::validate_frontmatter` to validate the optional `ace` key when present and non-empty against `ACES` (mirroring optional `priority`), and update `agent_workflows/model_vocab.py::run_add_model` to refuse any `<token>` or `--normalize-from` spelling equal to a member of `ACES` with a clear exit-2 message.
  - Depends on: E-01
  - Expected outcome: `research_contract.parse_name` and `format_name` round-trip all valid two-facet, one-facet, and unattributed research filenames, refuse four-facet names, unknown ACE tokens, and `ace`-without-`model` formatting, `validate_frontmatter` rejects invalid `ace` values, and `aw research add-model` refuses tokens in `ACES`.
  - Execution state: performed

### Task group 2: Research owner verbs and ACE drift check

- [x] E-03 Add `--ace` support to `aw research new` and `aw research mv` across `agent_workflows/research_cmd.py`, `agent_workflows/research_refs.py`, and `agent_workflows/cli.py` (`37jip-mej96 R-91`).
  1. Extend `agent_workflows/research_cmd.py::plan_new`, `run_new`, `_build_research_create_fields`, `_render_research_create`, and `build_frontmatter` to accept optional `ace`. Validate `ace` against `ACES` and refuse `--ace` without `--model` with exit 2 before minting an id6 or writing any file; when both `ace` and `model` are provided, emit `<core>.<ace>.<model>.<kind>.md` and persist `"ace"` through the metadata log (`artifact_meta.create`).
  2. Extend `agent_workflows/research_refs.py::plan_mv`, `run_mv`, `_planned_frontmatter_updates`, `_apply_renames`, and `plan_set_assign`:
     - In `plan_mv` and `run_mv`, accept optional `ace`: preserve `parsed.ace` when `ace is None`; clear the ACE facet (`new_ace = None`) when `ace == "-"`; validate any other value against `ACES` and refuse unknown ACE tokens or setting `--ace` when the resulting record has no `model` with exit 2 before writing.
     - In `_planned_frontmatter_updates` and `_apply_renames`, record `"ace": parsed.ace` via `{"op": "set", "fields": ...}` when `parsed.ace` is set, and emit `{"op": "unset", "fields": ["ace"]}` when `--ace -` explicitly clears `ace` (even if the filename already omitted `.ace.`, so metadata drift can be cleared cleanly).
     - In `plan_set_assign`, pass `ace=parsed.ace` when constructing `ResearchName` so `aw research set-assign` and `aw group research` preserve existing `.ace.` facets instead of stripping them.
  3. Add `--ace` to `p_research_new` and `p_research_mv` in `agent_workflows/cli.py` (documenting `--ace -` to clear on `mv`).
  - Depends on: E-02
  - Expected outcome: `aw research new --ace <ace> --model <token>` and `aw research mv <id6> --ace <ace|->` preview and apply cleanly while keeping filename facets and metadata logs synchronized, `plan_set_assign` preserves `.ace.` facets, and invalid `--ace` values or `--ace` without a model exit 2 before writing.
  - Execution state: performed

- [x] E-04 Add `ace` drift detection and the status-aware `R-97` pipeline position rule in `agent_workflows/research_index.py`, and align affected tests (`37jip-mej96 R-92`, `37jip-mej96 R-97`).
  1. Add `ace: str = ""` as the final defaulted field of `agent_workflows/research_index.py::DocEntry` (matching `model`, `priority`, and `companion`). Populate `fm["ace"]` in both `_log_state_to_frontmatter` and `_state_to_frontmatter`, and populate `ace=str(fm.get("ace", "") or "")` in all three `DocEntry` construction sites (`_doc_entry`, `scoped_pipeline_state`, and `_query_research_db_first`) so cache-backed and scan-backed entries stay identical.
  2. Extend `agent_workflows/research_index.py::_doc_entry` to compare `parsed.ace` against the normalized metadata/front-matter `ace` value whenever either side is non-empty, emitting `Drift(rel, "name-frontmatter-mismatch", ...)` on disagreement (matching the `model` mismatch shape for both wrong/empty `ace` on a two-facet filename and stray metadata `ace` on an unattributed filename).
  3. Update `agent_workflows/research_index.py::derive_pipeline_positions` to apply the status-aware `R-97` rule: a Set with at least one `research-prompt` member has position `synthesized` only when at least one landed member (non-prompt with `has_body=True`) has kind in `SYNTHESIS_KINDS` (`reconciliation-report`, `findings`) with normalized status `reference`, AND no landed member has a hot status (`todo`, `active`, or legacy `intake`). Otherwise, if `landed` is non-empty, the position is `partial`. Keep the `unrun` and absent branches unchanged.
  4. Update `STALE_STATE_RULE` Trigger A in `agent_workflows/research_index.py::check_drift` so it does not become unreachable for bodied `todo`/legacy-`intake` docs under `R-97`: compute `ref_synthesized_sets` directly as prompt-sets with at least one landed `SYNTHESIS_KINDS` member at normalized status `reference`, and flag `todo` (including legacy `intake`) members in `ref_synthesized_sets` while leaving `active` members unflagged (preserving `tests/test_research_index.py::StaleStateDriftTests.test_trigger_a_run_set_flags_intake_and_clean_after_promote` and keeping reused-setid live `active` synth runs drift-free per `37jip-mej96 AC-70`). Keep Trigger B (`cited_exec`) unchanged for all hot statuses.
  5. Update pre-R-97 test fixtures that assert `"synthesized"` with `status="todo"` synthesis or sibling docs: `tests/test_research_index.py::PipelinePositionTests.test_bodied_reconciliation_is_synthesized`, `tests/test_readers_record_modules.py::test_research_banner_pipeline_position` (`expected_position == "synthesized"` branch), and `tests/test_staleness_and_research_perf.py::_populate_research_fixture` (`setsyn` `syn002` at `status="reference"`, `tier="reference"`). Re-derive the before-and-after pipeline positions across the live repository research tree at execution time to record every moving Set (such as `awclia`, whose synthesis record `37vic-puw82` and reports are at status `todo`).
  - Depends on: E-03
  - Expected outcome: `research_index._doc_entry` flags `ace` facet drift in both directions under `aw research index --check`, `derive_pipeline_positions` implements `37jip-mej96 R-97`, Trigger A preserves `todo`/`intake` staleness detection without flagging live `active` reused-setid runs, and `tests/test_research_index.py`, `tests/test_readers_record_modules.py`, and `tests/test_staleness_and_research_perf.py` pass cleanly.
  - Execution state: performed

### Task group 3: Behavioral tests and verification

- [x] E-05 Add behavioral tests in `tests/test_synth_grammar_and_pipeline.py`, run full verification, and commit path-scoped (`37jip-mej96 R-90`, `37jip-mej96 R-91`, `37jip-mej96 R-92`, `37jip-mej96 R-94`, `37jip-mej96 R-97`).
  1. Create `tests/test_synth_grammar_and_pipeline.py` (marked `pytestmark = pytest.mark.core`) covering:
     - round-trip `research_contract.parse_name` / `format_name` over every research `.md` filename in the worked inventories of specification `37jip-mej96` Sections 6.7.5 and 6.7.6 (excluding `.spec.md` and `.data/` directory entries) and over every conformant indexed research file under `.aw/records/research/` (excluding `README.md`, `*.data/` companion files, unindexed templates, and known malformed dotted-model names such as `10goz-qoh90`), plus parsing a valid two-facet name such as `20261102-cachelyr-01-b3xq8n-cache-layer.opencode.opus55high.source-draft.md` (`37jip-mej96 AC-50`'s `x.opencode.opus55high.source-draft.md` shape) with `ace="opencode"` and refusal of four-facet names, unknown ACE tokens, and `ace`-without-`model` formatting;
     - `aw research add-model opencode` and `--normalize-from opencode` exit-2 refusal;
     - `aw check prompts --all` zero `check.name-nonconformant` on the six `specflow` prompts, nonconformant refusal for a prompt whose filename and metadata log carry an unlisted ACE token (for example `.unknownace.opus55high.prompt.md`), and continued rejection of stray unattributed dotted slugs;
     - `aw research new --ace opencode --model opus55high --apply` creating a two-facet filename and metadata `ace`, `aw research new --ace opencode` (without `--model`) exiting 2, `aw research mv <id6> --ace - --apply` clearing the ACE facet from both filename and metadata log, `aw research set-assign` preserving `.ace.`, and `aw research index --check` detecting a hand-edited `ace` mismatch in both directions;
     - `research_index.derive_pipeline_positions` on a fixture Set with a finalized `reference` synthesis plus a live `active` candidate returning `partial`, advancing to `synthesized` when the new run finalizes to `reference` and no hot bodied member remains, while `check_drift` emits zero `stale-state-to-promote` on the live `active` candidate.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, `aw check prompts --all --agent`, and `aw sanitize --agent`, capture the re-derived before-and-after corpus pipeline-position report, verify `git diff --cached --name-only`, and commit via `aw commit 58xac-woj13 -- <paths>`.
  - Depends on: E-04
  - Expected outcome: All targeted tests, full test suite, type checks, prompt checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/artifact_naming.py::parse_attributed` already parses `[.<ace>][.<model>].<type>` positionally, and `agent_workflows/check_engine.py::check_names` already invokes `parse_attributed` paired with metadata-log agreement (`ace`/`model`) before emitting `check.name-nonconformant`, while keeping `_CLUSTERED_RE` and `is_plan_name_conformant` strict so stray unattributed dotted slugs fail (`tests/test_check_d177_names.py`). However, `parse_attributed` accepts any `[a-z0-9-]+` token as `<ace>` instead of restricting to `ACES`.
- `agent_workflows/research_contract.py::parse_name` currently rejects more than three dotted segments before `.md`, blocking `[.<ace>][.<model>].<kind>.md`. `agent_workflows/artifact_meta.py::_COMMON_FIELDS` already registers `"ace"` as a generic string field for all record types, including research.
- `aw research mv` is dispatched by `agent_workflows/cli.py` to `agent_workflows/research_refs.py::run_mv` (using `plan_mv`, `_planned_frontmatter_updates`, and `_apply_renames`), not `agent_workflows/research_cmd.py`. `research_refs.py::plan_set_assign` also reconstructs `ResearchName` and must forward `ace=parsed.ace`.
- `agent_workflows/research_index.py::_doc_entry` owns `name-frontmatter-mismatch` drift checks, while `_log_state_to_frontmatter` and `_state_to_frontmatter` assemble the front-matter mapping and `_doc_entry`, `scoped_pipeline_state`, and `_query_research_db_first` construct `DocEntry`.
- `agent_workflows/research_index.py::derive_pipeline_positions` currently returns `synthesized` whenever any bodied member is in `SYNTHESIS_KINDS`, ignoring status. Measuring the live research tree at review time (175 indexed entries, 16 positioned Sets; re-derived at execution time) shows one Set (`awclia`, where `37vic-puw82` and all three reports are at status `todo`) moves from `synthesized` to `partial` under `R-97`, and one pre-existing file (`20261024-specflow-17-10goz-qoh90-spec-synthesis-section-comparison.agy.gemini-3.8-flash-high.assessment.md`) is already flagged `name-invalid` because its model token contains a dot (5 dotted segments before `.md`).
- Three existing test suites create `"synthesized"` fixtures with `status="todo"` members (`tests/test_research_index.py::PipelinePositionTests.test_bodied_reconciliation_is_synthesized`, `tests/test_readers_record_modules.py::test_research_banner_pipeline_position`, and `tests/test_staleness_and_research_perf.py::_populate_research_fixture`), and `tests/test_research_index.py::StaleStateDriftTests.test_trigger_a_run_set_flags_intake_and_clean_after_promote` relies on `STALE_STATE_RULE` Trigger A flagging a bodied `intake`/`todo` report in a Set whose reconciliation report is `reference`.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/artifact_naming.py::parse_attributed` and `agent_workflows/check_engine.py::check_names` | `check_engine.py::check_names` already consults `artifact_naming.parse_attributed` with metadata-log agreement while keeping `_CLUSTERED_RE` and `is_plan_name_conformant` strict against unattributed dotted slugs (`tests/test_check_d177_names.py`). Tightening `parse_attributed` to enforce `ACES` rejects unlisted ACE tokens in `check.name-nonconformant` without adding a duplicate parser or loosening stray-dot rejection. |
| F-02 | `agent_workflows/research_contract.py::parse_name` and `agent_workflows/research_refs.py::plan_mv` | `parse_name` rejects four dotted segments (`<core>.<ace>.<model>.<kind>.md`), preventing research owner verbs from emitting D177 two-facet filenames, and `aw research mv` lives in `research_refs.py` (whose `_apply_renames` only sets fields and whose `plan_set_assign` omits `ace`). |
| F-03 | `agent_workflows/research_index.py::derive_pipeline_positions`, `agent_workflows/research_index.py::check_drift`, and live `.aw/records/research/` scan (175 indexed entries, 16 positioned Sets) | Applying `37jip-mej96 R-97` moves Set `awclia` from `synthesized` to `partial` because its synthesis record `37vic-puw82` and all three reports are still at status `todo` (`outcome: none-yet`); no finalized Set moves. Under `R-97`, `check_drift`'s Trigger A (`e.set_id in synthesized_sets`) becomes unreachable for bodied `todo`/legacy-`intake` docs unless computed directly from prompt-sets holding a landed `reference` synthesis. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `ACES` and enforce it inside `agent_workflows/artifact_naming.py::parse_attributed` while preserving strict unattributed clustered checks.
2. `E-02`: Add optional `ResearchName.ace`, two-facet parsing/formatting, optional `ace` front-matter validation, and `add-model` `ACES` collision refusal in `agent_workflows/research_contract.py` and `agent_workflows/model_vocab.py`.
3. `E-03`: Wire `--ace` into `aw research new` (`agent_workflows/research_cmd.py`), `aw research mv` including `--ace -` unset semantics and `plan_set_assign` preservation (`agent_workflows/research_refs.py`), and `agent_workflows/cli.py`.
4. `E-04`: Add `DocEntry.ace`, `_doc_entry` two-way `ace` drift detection, the `R-97` status-aware `derive_pipeline_positions` rule, and Trigger A alignment in `agent_workflows/research_index.py`, updating affected fixtures in `tests/test_research_index.py`, `tests/test_readers_record_modules.py`, and `tests/test_staleness_and_research_perf.py`.
5. `E-05`: Add `tests/test_synth_grammar_and_pipeline.py`, capture the re-derived corpus measurement, run full verification, and commit path-scoped.

```mermaid
flowchart TD
    Name["Filename stem"] --> Split["Split dotted segments"]
    Split --> Count{"Segment count"}
    Count -->|"2: core.kind"| Plain["ace=None, model=None"]
    Count -->|"3: core.model.kind"| OneFacet["ace=None, validate model"]
    Count -->|"4: core.ace.model.kind"| TwoFacet{"ace in ACES?"}
    Count -->|">=5 or <2"| Reject["Refuse name"]
    TwoFacet -->|No| Reject
    TwoFacet -->|Yes| ValidModel["Validate model token"]
    ValidModel --> Drift["research_index._doc_entry compares filename vs log"]
```

## Deferred / out of scope (with reason)

- `aw specs set --from-spec`, `aw specs new --order`, `agy` runner-profile variant support, and `aw runs` dispatch display are assigned to sibling child `67ras-gic15` (Order 02).
  - Carrier: 67ras-gic15
- Metadata store schema amendment (`45xew-rij49`, `agent_workflows/artifact_meta.py`, and `agent_workflows/meta_cli.py`) for synth-specific fields is assigned to sibling child `32wis-suh39` (Order 03).
  - Carrier: 32wis-suh39
- Changing `awclia` records or implementing the non-blocking `OQ-19` cancelled-Set rule is out of scope for this plan; `R-97` is implemented as specified and any moving Set is reported verbatim.
  - Carrier-Declined: Explicitly excluded from release 1 by approved specification 37jip-mej96 Section 10.4 (OQ-19 is non-blocking; R-97 is implemented as specified without mutating existing research records).

## Scope check

- Over-scope: none. Every declared path is directly required for D177 ACE facet parsing, `aw research new/mv --ace` and `set-assign` preservation, `ace` drift checks, `R-97` pipeline positions, and aligning pre-R-97 test fixtures.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_grammar_and_pipeline.py tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py tests/test_check_d177_names.py tests/test_one_filename_parser.py tests/test_research_cmd_create.py tests/test_research_index_name_fm_mismatch.py` (`V-01` through `V-05`).
- `python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/model_vocab.py agent_workflows/research_cmd.py agent_workflows/research_refs.py agent_workflows/research_index.py` (`V-05`).
- Bare `python3 -m pytest`, `aw check prompts --all --agent`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

- Implements specification `37jip-mej96` requirements `R-90`, `R-91` (research `--ace`), `R-92`, `R-94`, and `R-97`. User documentation updates are owned by sibling child `43fuv-pec81` (Order 13).

## Open questions

None. Non-blocking question `OQ-19` in specification `37jip-mej96` (`37jip-mej96#10.4 Open questions`) explicitly leaves the cancelled-Set pipeline variant deferred so `R-97` lands cleanly without altering unrelated Sets (`planrev`, `occomms`, `awoptimize`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` and `tests/test_check_d177_names.py`, plus `aw check prompts --all --agent` output, confirming zero `check.name-nonconformant` findings on the six `specflow` prompts, confirming that a prompt filename with an ACE outside `ACES` (for example `.unknownace.opus55high.prompt.md`, even when its metadata log declares `ace: "unknownace"`) is reported `check.name-nonconformant`, and confirming that unattributed dotted slugs remain rejected (`37jip-mej96 AC-52`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_synth_grammar_and_pipeline.py tests/test_check_d177_names.py`:
      `tests/test_check_d177_names.py::test_check_names_accepts_d177_attributed_spec_and_rejects_unattributed_dots PASSED [ 11%]`
      `tests/test_synth_grammar_and_pipeline.py::test_aces_tuple_and_parse_attributed_enforcement PASSED [ 88%]`
      `tests/test_synth_grammar_and_pipeline.py::test_check_names_specflow_prompts_and_unknown_ace_refusal PASSED [100%]`
      `9 passed in 1.74s`
    - `aw check prompts --all --agent` (exit 0):
      `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"prompts","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},"evidence":["inventory","rules"],"diagnostics":[{"location":"<collisions>","rule":"check.collisions-not-checked"}],"next":null}`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` confirming `research_contract.parse_name` and `format_name` round-trip every worked-inventory research `.md` filename in `37jip-mej96` Sections 6.7.5 and 6.7.6 and every conformant indexed research file under `.aw/records/research/` (re-derived at execution time, excluding `README.md`, `*.data/` companions, unindexed templates, and known malformed dotted-model names such as `10goz-qoh90`), parse a valid two-facet filename (`20261102-cachelyr-01-b3xq8n-cache-layer.opencode.opus55high.source-draft.md`, matching `37jip-mej96 AC-50`'s `x.opencode.opus55high.source-draft.md` shape) with `ace="opencode"`, refuse four-facet names, unknown ACE tokens, and `ace`-without-`model` formatting, and refuse `aw research add-model opencode` and `--normalize-from opencode` (`37jip-mej96 AC-50`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_synth_grammar_and_pipeline.py`:
      `tests/test_synth_grammar_and_pipeline.py::test_research_contract_worked_inventories_and_live_corpus_round_trip PASSED [ 87%]`
      `tests/test_synth_grammar_and_pipeline.py::test_research_contract_refusals_and_frontmatter_ace_validation PASSED [ 12%]`
      `tests/test_synth_grammar_and_pipeline.py::test_add_model_refuses_ace_tokens PASSED [ 75%]`
      `8 passed in 1.61s`
    - Live research corpus re-derivation (176 conformant indexed entries under `.aw/records/research/`, excluding `README.md`, `*.data/`, templates, and malformed dotted-model `10goz-qoh90`): `round-trip mismatches: []`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py` confirming `aw research new --ace opencode --model opus55high --apply` creates a two-facet filename and persists `ace` in the metadata log, `aw research new --ace opencode` (without `--model`) exits 2 without writing, `aw research mv <id6> --ace - --apply` removes the ACE facet from both filename and metadata log, `aw research set-assign` preserves `.ace.`, and invalid `--ace` values exit 2 without writing (`37jip-mej96 AC-75`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -v tests/test_synth_grammar_and_pipeline.py`:
      `tests/test_synth_grammar_and_pipeline.py::test_research_new_mv_set_assign_ace_verbs PASSED [ 62%]`
      `8 passed in 1.61s`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste pytest output from `tests/test_synth_grammar_and_pipeline.py`, `tests/test_research_index.py`, `tests/test_readers_record_modules.py`, and `tests/test_staleness_and_research_perf.py` confirming: (a) a hand edit making the `ace` metadata value disagree with the filename (both on a two-facet file and on an unattributed file) is reported by `aw research index --check` (`37jip-mej96 AC-75`); (b) a fixture Set with a finalized `reference` synthesis and a live `active` candidate returns `partial` with zero `stale-state-to-promote` drift, returns `synthesized` after the new run finalizes to `reference`, and preserves Trigger A for `todo`/legacy-`intake` reports (`37jip-mej96 AC-101`); and (c) the re-derived before-and-after pipeline position table across the live repository research tree naming and explaining every Set that moved (`37jip-mej96 AC-101`).
  - Observed evidence:
    - `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_grammar_and_pipeline.py tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py`:
      `83 passed in 3.98s`
    - `python3 -m pytest -o addopts="" -v tests/test_synth_grammar_and_pipeline.py`:
      `tests/test_synth_grammar_and_pipeline.py::test_research_index_ace_drift_both_directions_and_doc_entry_parity PASSED [ 37%]`
      `tests/test_synth_grammar_and_pipeline.py::test_r97_pipeline_positions_and_trigger_a_stale_state PASSED [ 50%]`
    - Live repository research tree pipeline positions re-derived before and after `R-97` (176 indexed entries, 16 positioned Sets; 1 pre-existing `name-invalid` finding on `10goz-qoh90`):
      `actorenv`: `unrun` -> `unrun`; `agentadhere`: `synthesized` -> `synthesized`; `awclia`: `synthesized` -> `partial` (MOVED: synthesis `37vic-puw82` and reports `42huc-yit84`, `82qih-huf64`, `55has-nik40` are still at status `todo` with `outcome: none-yet`, so `R-97` classifies the unpromoted Set as `partial` rather than `synthesized`); `awmetastore`: `synthesized` -> `synthesized`; `awnamespace`: `synthesized` -> `synthesized`; `awoptimize`: `partial` -> `partial`; `chkplace`: `synthesized` -> `synthesized`; `hostskill`: `synthesized` -> `synthesized`; `humanchk`: `unrun` -> `unrun`; `occomms`: `partial` -> `partial`; `planrev`: `partial` -> `partial`; `privrecs`: `unrun` -> `unrun`; `revsteps`: `synthesized` -> `synthesized`; `rq`: `synthesized` -> `synthesized`; `skillauthor`: `unrun` -> `unrun`; `writeconfine`: `unrun` -> `unrun`.
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste final summary lines of the targeted pytest run (including `tests/test_check_d177_names.py`, `tests/test_readers_record_modules.py`, and `tests/test_staleness_and_research_perf.py`), `python3 -m mypy` (including `agent_workflows/research_refs.py`), bare `python3 -m pytest`, `aw check prompts --all --agent`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 58xac-woj13`.
  - Observed evidence:
    - Targeted pytest (`python3 -m pytest -o addopts="" -q -n auto tests/test_synth_grammar_and_pipeline.py tests/test_research_index.py tests/test_readers_record_modules.py tests/test_staleness_and_research_perf.py tests/test_check_d177_names.py tests/test_one_filename_parser.py tests/test_research_cmd_create.py tests/test_research_index_name_fm_mismatch.py`): `121 passed in 15.09s` (exit 0).
    - Type check (`python3 -m mypy agent_workflows/artifact_naming.py agent_workflows/research_contract.py agent_workflows/model_vocab.py agent_workflows/research_cmd.py agent_workflows/research_refs.py agent_workflows/research_index.py`): `Success: no issues found in 6 source files` (exit 0).
    - Bare core suite (`python3 -m pytest`): `3855 passed, 1 skipped, 7 warnings in 26.91s` (exit 0, within 30.00s budget).
    - Prompt check (`aw check prompts --all --agent`): `{"schema":"aw.agent/v1","kind":"result","cmd":"check","outcome":"conforms","exit":0,"verified":true,"complete":true,"target":"prompts","findings":1,"findings_by_severity":{"error":0,"warning":0,"info":1},"evidence":["inventory","rules"],"diagnostics":[{"location":"<collisions>","rule":"check.collisions-not-checked"}],"next":null}`.
    - Leak sanitizer (`aw sanitize --agent`): `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12518,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `git diff --cached --name-only` before `aw commit 58xac-woj13`: empty (no pre-staged unrelated paths; `aw commit 58xac-woj13 -- <12 explicit scope paths>` stages and commits only the 11 declared `scope_paths` plus this plan file).
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`). Scope fence (declared `scope_paths`, inspect with `aw show 58xac-woj13`): `agent_workflows/artifact_naming.py`, `agent_workflows/research_contract.py`, `agent_workflows/model_vocab.py`, `agent_workflows/research_cmd.py`, `agent_workflows/research_refs.py`, `agent_workflows/research_index.py`, `agent_workflows/cli.py`, `tests/test_research_index.py`, `tests/test_readers_record_modules.py`, `tests/test_staleness_and_research_perf.py`, `tests/test_synth_grammar_and_pipeline.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no prerequisite plans and no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 58xac-woj13 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 58xac-woj13 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
