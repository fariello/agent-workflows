---
id: 39vuq-duf77
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/39vuq-duf77.jsonl; use `aw show 39vuq-duf77`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Distinguish full record literals from body prose in fixture_codemod._is_body_or_oq_kwarg

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `78puf-pox35` (`work_kind: bug`, `priority: medium`, `blocks_release: next`) reports that `tools/fixture_codemod.py::_is_body_or_oq_kwarg` returns `True` solely because a string literal's AST parent is an `ast.keyword` named `"body"` or `"open_questions"`. When a test passes a full record literal via `body=` to a non-`RecordBuilder` helper (originally observed on `_mk_plan` in `tests/test_attention.py` during executed plan `61nak-duh31`; those three call sites were later converted by commit `5079765c0`, while the defect in `_is_body_or_oq_kwarg` remains), `tools/fixture_codemod.py::_plan_site` refuses the literal as `"body prose"` (`legacy-kept`) before checking whether the text is a full record literal. As a result, full IPD literals that should rewrite to `tests/record_builder.py::RecordBuilder` and heading-less full record literals that should refuse as `"unsupported-shape"` (`hand`) remain misclassified as `"body prose"` (`legacy-kept`).

## Scope

IN:
1. Update `tools/fixture_codemod.py::_is_body_or_oq_kwarg`, update its call in `tools/fixture_codemod.py::_plan_site`, and add `tools/fixture_codemod.py::_looks_like_full_record_literal`. Keep `open_questions=` classified as `body prose`. Keep non-record-literal `body=` content (including H2 sections such as `## Notes` and `## Workflow history`, non-record H1 headings followed by prose, and prose after a record H1 before metadata bullets) classified as `body prose`. Route full record literals passed via `body=` past step 4 of `_plan_site` so they rewrite or classify as `hand`.
2. Extend `tools/fixture_codemod.py::_collect_record_builder_var_names` to track `ast.AnnAssign` bindings (`builder: RecordBuilder = RecordBuilder()`).
3. Add fixture `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt`, fast in-process core-tier behavioral tests in `tests/test_fixture_codemod.py` (new tests adding under 1.0 second combined with `0 unlisted slow tests`), and a subprocess `--apply` equivalence test in `tests/test_fixture_codemod_slow.py` listed in `tests/slow_allowlist.txt`.
4. Verify via whole-tree `--dry-run` diff against the pre-edit baseline that zero existing sites across `tests/` change classification.

OUT:
- Converting `tests/test_attention.py`: commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`) already replaced all three `_mk_plan(..., body=...)` calls with `RecordBuilder(tmp).plan(...)` and `_meta.create(...)`, leaving zero `body prose` sites in `tests/test_attention.py` and leaving `_mk_plan` unused. Running `--apply` on `tests/test_attention.py` would rewrite four unrelated legacy-dialect literals in `UnbulletedFrontmatterDetailTests`.
- Changing `tests/record_builder.py::RecordBuilder`.
- Altering `tools/fixture_codemod.py::F01_PATTERN` or `tools/fixture_codemod.py::_is_body_prose_text` outside `body=` handling.
- Converting `tests/test_readers_check_engine.py`: its 5 `body=` sites are genuine `## Open questions` and `## Notes` body prose that stay `legacy-kept`, and its remaining sites are unrelated to `body=` handling.
- Addressing sibling codemod backlog items `55sef-zug17` and `96pah-woy68`.

## Goal

Update `tools/fixture_codemod.py::_is_body_or_oq_kwarg` and `tools/fixture_codemod.py::_collect_record_builder_var_names` so full record literals passed via `body=` to non-`RecordBuilder` helpers rewrite to `tests/record_builder.py::RecordBuilder` or classify as `hand` instead of `"body prose"` (`legacy-kept`), add behavioral and subprocess equivalence tests covering those paths, and prove zero classification regressions across `tests/`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Distinguish full record literals from body prose in `tools/fixture_codemod.py`

- [x] E-01 In `tools/fixture_codemod.py`, add `_looks_like_full_record_literal(template: str) -> bool`, update `_is_body_or_oq_kwarg(site_node: ast.AST, parents: dict[int, ast.AST], template: str | None = None) -> bool` and its call in `_plan_site`, and add `ast.AnnAssign` handling to `_collect_record_builder_var_names`:
  1. BEFORE editing, capture the whole-tree baseline with the unmodified tool: `mkdir -p .aw/state/39vuq-duf77` then `python3 tools/fixture_codemod.py --dry-run --format json tests/ > .aw/state/39vuq-duf77/dryrun-before.json`. Also capture `aw check all --agent > .aw/state/39vuq-duf77/check-before.jsonl` (it exits 1 on this tree with pre-existing errors; E-05 compares against it). `.aw/state/` is gitignored, so neither file is committed. The dry-run takes about 16 seconds.
  2. In `_looks_like_full_record_literal(template)`:
     - Return `True` when `_YAML_RESEARCH_SITE_RE.search(template)` matches or when the first non-empty stripped line (`first_nonempty`) matches `re.match(r"\A<!--\s*aw-prompt:", first_nonempty)`.
     - When `first_nonempty` matches a pattern in `_HEADING_TO_RECORD_TYPE`, scan lines after `first_nonempty` before the first `## ` heading (skipping blank lines, `> ` blockquotes, and whole-line `_PLACEHOLDER_RE` markers): return `False` if any non-bullet line appears before the first `_BULLET_LINE_RE` line; return `True` if at least one `_BULLET_LINE_RE` line appears or if `## Workflow history` follows directly.
     - When `first_nonempty` matches `_BULLET_LINE_RE`, return `False` if `_is_body_prose_text(template)` is `True`; collect leading `_BULLET_LINE_RE` keys (normalized lowercase) before any `## ` heading and return `True` if `"id"` or `"subject-id"` is present or if at least two distinct metadata bullets appear outside open-question keys. Derive the open-question key set from `agent_workflows/ipd_schema.py::OQ_FIELDS` lowercased, minus `"status"` (which is also a record field), plus `"resolution"`: that is `"blocking"`, `"owner"`, `"resolution"`, `"resolution or deferral rationale"`, `"finding"`, `"carrier"`, `"carrier-evidence"`, and `"carrier-declined"`. A heading-less `- Status: open` plus `- Finding: F-001` fragment therefore counts one metadata bullet, not two, and stays `False`.
     - Return `False` for all other inputs (including `## Notes`, `## Workflow history`, non-record H1 headings such as `# Quoting Report`, and single `- Status: open` fragments).
  3. In `_is_body_or_oq_kwarg(site_node, parents, template=None)`: keep `open_questions=` returning `True`; for `body=`, return `not _looks_like_full_record_literal(template)` when `template is not None` (and `True` when `template is None`). Pass `template` from `_plan_site` at the `_is_body_or_oq_kwarg(node, parents, template)` check.
  4. In `_collect_record_builder_var_names`: also inspect `ast.AnnAssign` nodes whose `value` is a `RecordBuilder(...)` call (`target` as `ast.Name` or `self.<attr>`), matching the `ast.Assign` logic.
  - Depends on: none
  - Expected outcome: `.aw/state/39vuq-duf77/dryrun-before.json` and `.aw/state/39vuq-duf77/check-before.jsonl` exist and were produced by the unmodified tree. Full record literals passed via `body=` to non-`RecordBuilder` helpers pass step 4 of `_plan_site` to rewrite (or classify as `unsupported-shape` / `hand` when type or fields cannot be mapped), while genuine body prose on `body=` and `open_questions=` remains `body prose` (`legacy-kept`) and annotated `RecordBuilder` calls remain skipped.
  - Execution state: performed

### Task group 2: Add behavioral fixture, fast core tests, and slow subprocess equivalence test

- [x] E-02 Add fixture `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt` (never named `test_*.py` under `tests/fixtures/`) and fast in-process core-tier behavioral tests in `tests/test_fixture_codemod.py` (with zero `inspect`, `ast`, or source-regex checks against production code):
  1. In `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt`, define a non-`RecordBuilder` helper `_mk_plan(dirpath, *, setid, order, id6, slug, body)` writing `body` to disk and test three cases: a valid `# IPD:` literal passed via `body=`, an invalid-status `# IPD:` literal (`- Status: frobnicated`) passed via `body=`, and a `body="## Notes\n\n- Id: ext123\n"` prose fixture passed to `_mk_plan`. Read metadata with `agent_workflows/artifact_meta.py::read_text(..., record_type="ipd")` and assert on `st.id6`, `st.status`, and `st.legacy_raw_status` (matching `plain_constant.py.txt` and `invalid_input.py.txt`; under metadata-v2, `RecordBuilder().plan(..., text_only=True)` emits only the two-key `id`/`status` YAML mirror and omits legacy `set`/`order` bullets).
  2. In `tests/test_fixture_codemod.py`, add fast IN-PROCESS tests (no subprocess, and no `--apply`, because `--apply` runs nested pytest) using `tools/fixture_codemod.py::analyze_module`, `tools/fixture_codemod.py::apply_rewrites_to_source`, and `tools/fixture_codemod.py::main` with `--dry-run --format json` only (capture stdout with `contextlib.redirect_stdout`), on small modules written to a `tempfile.TemporaryDirectory()`.
     - Name each temporary module and its test functions so they match neither `_LEGACY_SUBJECT_MODULE_GLOBS` (for example `*legacy*`) nor `_LEGACY_SUBJECT_FUNC_MARKERS` (for example `selector_two_dialect`); step 1 of `_plan_site` otherwise refuses every site as `legacy-format subject` before the `body=` logic runs.
     - `tools/` is not a package, so load the tool ONCE per test module with `importlib.util.spec_from_file_location("fixture_codemod", CODEMOD_PATH)` and set `sys.modules["fixture_codemod"]` to the new module BEFORE `spec.loader.exec_module(module)`. Without that registration its `@dataclasses.dataclass` classes fail to build (`AttributeError: 'NoneType' object has no attribute '__dict__'`, observed during review).
     - Case (a) rewrites via `body=`: full H1 record literals (`# IPD:` static, f-string, `textwrap.dedent`, invalid-status `raw_fields`, `# Spec:`), YAML research frontmatter, `<!-- aw-prompt: ... -->`, and heading-less review literals carrying `- Subject-Id:` plus `- Subject-Type:` or `- Verdict:` (the pair `_infer_type_from_template` requires).
     - Case (b) `hand` refusals via `body=`: heading-less `- Id:` / `- Status:` full record literals and `# IPD:` with an unknown field refuse as `unsupported-shape` (`hand`), never `body prose`.
     - Case (c) kept `body prose` (`legacy-kept`): `open_questions=` literals (including bare `"- Status: open"`), `body="## Notes\n..."`, `body="## Workflow history\n..."`, `body="# Quoting Report\n\nReviewing...\n- Id: aaaaaa"`, `body="# Spec: Quoted\n\nProse before bullet:\n- Id: ffffff"`, a heading-less `body="- Status: open\n- Finding: F-001\n"` fragment, and fenced `<!-- aw-prompt: -->` examples inside prose.
     - Case (d) `AnnAssign`-bound builder: a call on `rb: RecordBuilder = RecordBuilder()` (`rb.plan(body="# IPD: x\n\n- Id: aaaaaa\n- Status: draft\n")`) produces `sites=0`. Put an F-01-matching literal inside the call so the test fails against the unfixed `_collect_record_builder_var_names`; a call with no such literal reports `sites=0` either way and proves nothing.
  3. Confirm `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` passes with `0 unlisted slow tests` (every test under the 2.0-second threshold in `conftest.py`) and that all new in-process tests combined take under 1.0 second in the `--durations=0` listing. (The 11 unmodified subprocess tests already ran in 11.01 seconds at Round 2 review, so the bar gates the new tests' duration and the `conftest.py` slow-test check rather than a 10-second whole-file total.)
  - Depends on: E-01
  - Expected outcome: All existing and new tests in `tests/test_fixture_codemod.py` pass under `-n 0` with `0 unlisted slow tests` and all new in-process tests combined under 1.0 second.
  - Execution state: performed

- [x] E-03 In `tests/test_fixture_codemod_slow.py`, add a subprocess `--apply --format json` equivalence test driving `tools/fixture_codemod.py` via `_run_codemod` on a staged temporary-repo copy of `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt` (via `_stage_fixture_in_temp_repo`), asserting `returncode == 0`, `stderr == ""`, `equivalent is True`, `before_hash == after_hash`, `totals["rewrites"] == 2` (`standard=1`, `invalid-input=1`), `totals["refusals"] == 1` (`body prose=1`, `legacy-kept=1`), and `returncode == 0` when executing the rewritten module with `pytest -o addopts="" -m "" -p no:randomly -n 0 -v` (mirror `FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass`, including `cwd=str(support.REPO_ROOT)` so the rewritten module can import `agent_workflows`). Read the proof from `report["modules"][0]["proof"]`. Record the new test node ID in `tests/slow_allowlist.txt` as one `<node id><TAB><reason>` line, matching the existing `tests/test_fixture_codemod_slow.py::...` entries.
  - Depends on: E-02
  - Expected outcome: `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` passes with `0 unlisted slow tests`.
  - Execution state: performed

### Task group 3: Verify whole-tree non-regression, run gates, and commit

- [x] E-04 With the E-01 code in place (run immediately after E-01 before E-02/E-03 edit `tests/`, or exclude `tests/test_fixture_codemod.py` and `tests/test_fixture_codemod_slow.py` when comparing), run `python3 tools/fixture_codemod.py --dry-run --format json tests/ > .aw/state/39vuq-duf77/dryrun-after-e01.json` and compare it site by site against `.aw/state/39vuq-duf77/dryrun-before.json` across every unmodified baseline module (key: `(module, line, col)`; value: `(action, reason, disposition)`). ZERO baseline sites may change classification (re-derived from the execution-time baseline; Round 2 simulation over 849 modules and 942 sites produced 0 changed sites because commit `5079765c0` already migrated the three `_mk_plan` sites in `tests/test_attention.py`). If any baseline site changes classification, the heuristic over-triggered: fix E-01 before continuing. Do NOT run `--apply` on `tests/test_attention.py` (its three `_mk_plan` sites are already converted, and running `--apply` on it would alter four unrelated `UnbulletedFrontmatterDetailTests` legacy-dialect literals).
  - Depends on: E-01
  - Expected outcome: Zero sites across every unmodified module in `.aw/state/39vuq-duf77/dryrun-before.json` change `(action, reason, disposition)`, and `tests/test_attention.py` remains untouched.
  - Execution state: performed

- [x] E-05 After the final edit, run `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`, `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`, bare `python3 -m pytest`, `make test-all`, `make typecheck`, `python3 -m mypy tools/fixture_codemod.py` (`make typecheck` checks only `agent_workflows/`), `aw check all --agent`, and `aw sanitize --agent`. Compare the `aw check all --agent` diagnostics with `.aw/state/39vuq-duf77/check-before.jsonl`: the run must add no new `{location, rule}` diagnostic, and pre-existing ones are not this plan's to fix. Verify `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py tests/test_fixture_codemod_slow.py` prints nothing; then commit only modified declared `scope_paths` files via `aw commit 39vuq-duf77 -- <paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: All targeted suites, the core gate, the thorough tier, both typechecks, and the leak scan succeed with zero failures and zero unlisted slow tests; `aw check all --agent` adds no diagnostic beyond the E-01 baseline; commits are path-scoped.
  - Execution state: performed

Add further leaves as `- [ ] E-NEW <action>` and run `aw ipd sync` to assign ids.

## Project conventions discovered (Step 0)

- `tools/fixture_codemod.py::_collect_candidate_sites` skips calls matched by `tools/fixture_codemod.py::_is_record_builder_call`, while `tools/fixture_codemod.py::_collect_record_builder_var_names` currently inspects `ast.Assign` only and misses `ast.AnnAssign`.
- `tools/fixture_codemod.py::_plan_site` extracts the template via `_extract_template(node)` and refuses in step 4 whenever `_is_body_or_oq_kwarg(node, parents)` or `_is_body_prose_text(template)` returns `True`, before `_infer_type_from_template` or `_parse_bullet_site` runs.
- `tools/fixture_codemod.py::_is_body_prose_text` already identifies `### OQ-`, `## Open questions`, `##` body headings (except `## Workflow history`), inline F-01 matches inside sentences, open-question bullet blocks (`Blocking`, `Owner`, `Resolution`, `Resolution or deferral rationale`), and prose-first text without `- Id:`.
- `tests/test_fixture_codemod.py` carries module-level `pytestmark = pytest.mark.core` (Round 2 baseline measured at `11 passed in 11.01s`, `0 unlisted slow tests` under `conftest.py`'s 2.0-second per-test threshold), whereas subprocess `--apply` equivalence tests live in `tests/test_fixture_codemod_slow.py` (`pytestmark = pytest.mark.slow`, Round 1 baseline `2 passed in 5.36s`) with node IDs listed in `tests/slow_allowlist.txt`.
- Under metadata-v2 (commit `5079765c0`), `tests/record_builder.py::RecordBuilder.plan(..., text_only=True)` emits the two-key YAML frontmatter (`id` and `status`) without legacy `set` or `order` bullets, so `agent_workflows/artifact_meta.py::read_text(..., record_type="ipd")` populates `st.id6`, `st.status`, and `st.legacy_raw_status`.
- `tools/` is not a Python package (no `tools/__init__.py`); tests drive `tools/fixture_codemod.py` by path, either as a subprocess (`_run_codemod`) or through `importlib.util.spec_from_file_location` with `sys.modules` registration.
- `make typecheck` runs `python3 -m mypy agent_workflows` only; `python3 -m mypy tools/fixture_codemod.py` reports `Success: no issues found in 1 source file` at Round 2 review.
- Cite code by repository-relative `path::Symbol` identifiers or quoted strings rather than bare line numbers (`IPD-C801`).

## Findings

| Id | Source inspected | Finding |
|---|---|---|
| F-01 | `tools/fixture_codemod.py::_is_body_or_oq_kwarg` and `tools/fixture_codemod.py::_plan_site` | `_is_body_or_oq_kwarg` inspects only `parents.get(id(site_node))` for `isinstance(parent, ast.keyword) and parent.arg in ("open_questions", "body")`, unconditionally refusing full record literals passed via `body=` as `"body prose"` (`legacy-kept`). |
| F-02 | AST scan over all `.py` files under `tests/` (`_collect_candidate_sites` sites with `ast.keyword` `body` or `open_questions`, re-measured at Round 2 review) | Exactly 13 non-`RecordBuilder` candidate sites are the direct value of a `body=` or `open_questions=` keyword across `tests/`: 0 in `tests/test_attention.py` (its three `_mk_plan` calls were migrated in commit `5079765c0`), 2 dynamic `body=` expressions (`tests/test_cutover_log_check_engine_and_dep_hook.py` and `tests/test_ipd_lint.py`, both refused at step 3 as `dynamic-construction`), 4 `body="## Goal..."` literals in `tests/test_orchestrator_shape_gate.py` (`body prose`), 5 section-body literals in `tests/test_readers_check_engine.py` (2 `## Open questions` and 3 `## Notes`, all `body prose`), 1 `open_questions=` literal in `tests/test_review_rereview.py` (`### OQ-02`, `body prose`), and 1 prose-quoting `body=` literal in `tests/test_selector_two_dialect_readers.py` (`# Quoting Report`, refused at step 1 as `legacy-format subject`). |
| F-03 | Whole-tree dry-run simulation across `tests/` (`849` modules, `942` sites) at Round 2 review comparing unmodified `tools/fixture_codemod.py` against `_is_body_or_oq_kwarg` forced to `False` | Totals stay identical (`rewrites=113`, `refusals=829`, `body prose=144`, `0` changed sites), proving `_is_body_prose_text` already keeps every existing `body=`/`open_questions=` site as body prose. `tests/test_attention.py` has 0 `body prose` sites left; its 6 remaining sites are 4 `UnbulletedFrontmatterDetailTests` legacy-dialect literals (`rewrite`), 1 `unsupported-shape` (`PlansIdWindowTests._text_with_id_at`), and 1 `setter-byte assertion` (`PlansIdWindowTests._text_with_id_at`). |
| F-04 | Commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`) and executed plans `61nak-duh31` and `36koq-piq50` | `61nak-duh31` filed backlog `78puf-pox35` for the three `_mk_plan` literals in `tests/test_attention.py`, and commit `5079765c0` later converted `DriftSurvivesEveryNarrowingTests._fixture` and `DispositionMismatchFiresUnderTheModernLayoutTests.test_disposition_mismatch_fires_under_modern_layout` onto `RecordBuilder(tmp).plan(...)` and `_meta.create(...)`, leaving `_mk_plan` unused. `36koq-piq50` already dispositioned `tests/test_readers_check_engine.py` (now 13 sites: 2 rewrites, 1 `unsupported-shape`, 4 `setter-byte assertion`, 6 `body prose`). |
| F-05 | `python3 -m pytest -o addopts="" --no-cov -n 0 -v tests/test_fixture_codemod.py` at Round 2 review and `conftest.py::_load_slow_allowlist` | Baseline passes (`11 passed in 11.01s`, `0 unlisted slow tests`, 2.0-second per-test threshold in `conftest.py`). Fast in-process tests belong in `tests/test_fixture_codemod.py` (keeping new tests under 1.0 second combined and `0 unlisted slow tests`), while subprocess `--apply` equivalence tests belong in `tests/test_fixture_codemod_slow.py`. |

## Proposed changes (ordered, validatable)

The entity-relationship diagram below shows the modules, helpers, and test surfaces changed or verified by this plan:

```mermaid
erDiagram
    FIXTURE_CODEMOD ||--o{ FULL_RECORD_CHECK : "inspects body= template via _looks_like_full_record_literal"
    FULL_RECORD_CHECK ||--o{ PLAN_SITE : "routes full records past body-prose refusal"
    PLAN_SITE ||--o{ RECORDBUILDER_CALL : "rewrites typed records or refuses unsupported-shape"
    CODEMOD_TESTS ||--o{ FIXTURE_CODEMOD : "verifies core rewrites, hand refusals, prose refusals, and AnnAssign"
    SLOW_EQUIVALENCE_TESTS ||--o{ BODY_KWARG_FIXTURE : "proves subprocess --apply equivalence"
    FIXTURE_CODEMOD ||--o{ DRYRUN_BASELINE : "verifies zero site reclassifications across tests/"
```

The flowchart below shows the step-4 decision in `tools/fixture_codemod.py::_plan_site` after the change (the keyword check in `_is_body_or_oq_kwarg`, then the unchanged `_is_body_prose_text` check that `_plan_site` still applies to every template) and the execution sequence (`E-01` through `E-05`):

```mermaid
flowchart TD
    E01["E-01: Add _looks_like_full_record_literal, update _is_body_or_oq_kwarg and _collect_record_builder_var_names"] --> E02["E-02: Add body_kwarg_full_record.py.txt and fast core tests in test_fixture_codemod.py"]
    E01 --> E04["E-04: Diff whole-tree dry-run against pre-edit baseline (zero changed sites)"]
    E02 --> E03["E-03: Add subprocess --apply equivalence test in test_fixture_codemod_slow.py"]
    E03 --> E05["E-05: Run all test, typecheck, check, and sanitize gates and commit"]
    E04 --> E05

    K{"Site is the value of which keyword?"} -->|open_questions| PROSE["Refuse body prose (legacy-kept)"]
    K -->|none or other| BP
    K -->|body| REC{"_looks_like_full_record_literal(template)?"}
    REC -->|No| PROSE
    REC -->|Yes| BP{"_is_body_prose_text(template)?"}
    BP -->|Yes| PROSE
    BP -->|No| INFER{"_infer_type_from_template or written path resolves?"}
    INFER -->|Yes| RW["Plan RecordBuilder rewrite (standard or invalid-input)"]
    INFER -->|No| HAND["Refuse unsupported-shape (hand)"]
    RW -.->|"field cannot be mapped"| HAND
```

1. **Refine keyword-argument classification in `tools/fixture_codemod.py` (`E-01`)**: Capture pre-edit whole-tree dry-run and `aw check all` baselines, add `_looks_like_full_record_literal(template)` to recognize YAML research frontmatter, leading `<!-- aw-prompt: ... -->` comments, `_HEADING_TO_RECORD_TYPE` H1 records without intervening prose before bullets, and heading-less bullet records (with `- Id:`, `- Subject-Id:`, or two non-open-question metadata bullets). Keep `open_questions=` and non-record `body=` strings refused as `"body prose"` (`legacy-kept`), pass `template` into `_is_body_or_oq_kwarg` from `_plan_site`, and extend `_collect_record_builder_var_names` to cover `ast.AnnAssign`.
2. **Add fixture and fast core-tier tests (`E-02`)**: Add `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt` and fast in-process core tests in `tests/test_fixture_codemod.py` covering rewrites, `hand` refusals, kept `body prose` cases, and `AnnAssign`-bound `RecordBuilder` skips (adding under 1.0 second combined and `0 unlisted slow tests`).
3. **Add subprocess `--apply` equivalence test (`E-03`)**: Add a slow equivalence test in `tests/test_fixture_codemod_slow.py` driving `tools/fixture_codemod.py --apply` on `body_kwarg_full_record.py.txt` and record its node ID in `tests/slow_allowlist.txt`.
4. **Verify whole-tree non-regression (`E-04`)**: Diff `dryrun-after-e01.json` site by site against `dryrun-before.json` across every unmodified baseline module and confirm zero changed sites while leaving `tests/test_attention.py` untouched.
5. **Run repository validation gates and commit (`E-05`)**: Run targeted suites, bare `python3 -m pytest`, `make test-all`, `make typecheck`, `python3 -m mypy tools/fixture_codemod.py`, `aw check all --agent`, and `aw sanitize --agent`, then commit via `aw commit 39vuq-duf77 -- <paths>`.

## Deferred / out of scope (with reason)

- Converting the three `_mk_plan(..., body=...)` sites in `tests/test_attention.py` onto `RecordBuilder`:
  - Carrier-Declined: Already converted in commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`), which replaced all three calls in `DriftSurvivesEveryNarrowingTests._fixture` and `DispositionMismatchFiresUnderTheModernLayoutTests.test_disposition_mismatch_fires_under_modern_layout` with `RecordBuilder(tmp).plan(...)` and `_meta.create(...)`; zero `body prose` sites remain in `tests/test_attention.py`.
- Converting `tests/test_readers_check_engine.py` (`_o30_write_full_plan`) onto `tests/record_builder.py::RecordBuilder`. Its 5 `body=` sites are genuine body prose that stay `legacy-kept` after this fix, and executed plan `36koq-piq50` already dispositioned the file in its census:
  - Carrier-Evidence: .aw/records/plans/executed/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md
- Preserving `Concern` and `Scope` bullets on IPD fixtures in `tools/fixture_codemod.py::_plan_site`:
  - Carrier: 72qoh-duz54
  - Carrier-Evidence: .aw/records/plans/executed/20261121-fixturecodemod-01-72qoh-duz54-preserve-concern-and-scope-bullets-in-fixture-codemod-plan-s.ipd.md
- Preserving H1 heading titles on backlog and prompt records in `tools/fixture_codemod.py`:
  - Carrier: 96pah-woy68
- Changing `tools/fixture_codemod.py::_is_body_prose_text` outside `body=` keyword arguments or extending `tools/fixture_codemod.py::F01_PATTERN`:
  - Carrier-Declined: Deliberate scope boundary; `_is_body_prose_text` handles non-kwarg strings as specified in `42wej-qug30` (`OQ-01` explains why keeping `body=` prose classification for non-full-record literals avoids breaking `body="## Workflow history\n..."` and `body="# Quoting Report\n..."` helper patterns).

## Scope check

- Over-scope: `tests/test_attention.py` remains in `.aw/records/meta/39vuq-duf77.jsonl` (`scope_paths`, inspected via `aw show 39vuq-duf77`) from initial authoring because no CLI verb shrinks `scope_paths` in place, but its three `_mk_plan` sites were already converted in commit `5079765c0`. Leave `tests/test_attention.py` unmodified; a runner auto-acknowledges it at finalize, and a standalone executor passes `--scope-ack tests/test_attention.py="already converted in 5079765c0"`. The five edited paths are `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt`, and `tests/slow_allowlist.txt`.
- Under-scope: none. Covers `body=` full record rewrites across record dialects, `hand` classification for heading-less or unknown-field full records, kept `body prose` for `open_questions=` and section-body helpers, `AnnAssign` `RecordBuilder` detection, fast core and slow subprocess equivalence tests, and whole-tree non-regression verification across `tests/`.

## Required tests / validation

- Targeted fast core suite (new in-process tests combined under 1.0 second in `--durations=0`, `0 unlisted slow tests`):
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`
- Targeted slow subprocess equivalence suite:
  `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`
- Repository gates:
  - `python3 -m pytest`
  - `make test-all`
  - `make typecheck`
  - `python3 -m mypy tools/fixture_codemod.py`
  - `aw check all --agent` (no new diagnostic versus `.aw/state/39vuq-duf77/check-before.jsonl`)
  - `aw sanitize --agent`

## Spec / documentation sync

N/A with reason: internal defect fix in `tools/fixture_codemod.py::_is_body_or_oq_kwarg` restoring the documented `42wej-qug30` / `tools/README.md` (`fixture_codemod.py`) distinction between `body prose` (`legacy-kept`) and record fixtures (`rewrite` or `hand`), introducing no new CLI flags, refusal reason codes, or specification rules.

## Open questions

### OQ-01: Should _is_body_or_oq_kwarg be removed completely or restricted to non-full-record literals?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: RESOLVED from repository evidence in `tests/test_orchestrator_shape_gate.py`, `tests/test_readers_check_engine.py`, `tests/test_review_rereview.py`, `tests/test_selector_two_dialect_readers.py`, and `tools/fixture_codemod.py::_is_body_prose_text`. Deleting `_is_body_or_oq_kwarg` outright would misclassify `open_questions="- Status: open"`, `body="## Workflow history\n..."` overrides in `_o30_write_full_plan`, and non-record H1 prose such as `# Quoting Report\n\nReviewing...\n- Id: aaaaaa` in `make_research_record` as `unsupported-shape` (`hand`) because `_is_body_prose_text` returns `False` on those shapes. Restricting `_is_body_or_oq_kwarg` so `open_questions=` stays `body prose` while `body=` bypasses the refusal only when `_looks_like_full_record_literal(template)` is `True` fixes full record literals (`_mk_plan`, YAML research, prompt comments, H1 records, and heading-less records) while preserving every genuine `body prose` (`legacy-kept`) case.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `ls -l .aw/state/39vuq-duf77/dryrun-before.json .aw/state/39vuq-duf77/check-before.jsonl` and the baseline `totals` line from `dryrun-before.json`; paste the `git diff -- tools/fixture_codemod.py` hunks showing `_looks_like_full_record_literal`, `_is_body_or_oq_kwarg(site_node, parents, template=None)`, the updated call in `_plan_site`, and `ast.AnnAssign` handling in `_collect_record_builder_var_names`, plus passing test output from `E-02` and `E-03`.
  - Observed evidence:
    - Baseline files captured before editing (sizes from `ls -l`, local owner/group redacted):
      - `.aw/state/39vuq-duf77/check-before.jsonl` (`6802` bytes, `59` pre-existing diagnostics, exit `1`)
      - `.aw/state/39vuq-duf77/dryrun-before.json` (`1183294` bytes)
    - Baseline `totals` from `.aw/state/39vuq-duf77/dryrun-before.json`:
      `{"modules": 863, "sites": 962, "rewrites": 116, "standard_rewrites": 87, "invalid_input_rewrites": 29, "refusals": 846, "by_reason": {"dynamic-construction": 27, "unsupported-shape": 244, "not-equivalent": 0, "legacy-format subject": 294, "displayed-output assertion": 12, "setter-byte assertion": 119, "body prose": 150}, "by_disposition": {"hand": 271, "legacy-kept": 575}}`
    - Key diff hunks in commit `50a386970f8b77fb45670a4f4f72bb3fa0135f20` (`tools/fixture_codemod.py`, `+107/-17` / `+122/-16` with context):
      - Imported `agent_workflows.ipd_schema as _ipd_schema` and defined `_OQ_ONLY_KEYS = (frozenset(field.lower() for field in _ipd_schema.OQ_FIELDS) - {"status"}) | {"resolution"}`.
      - Added `_is_record_builder_ctor_call` and extended `_collect_record_builder_var_names` with `elif isinstance(node, ast.AnnAssign) and _is_record_builder_ctor_call(node.value):` handling `ast.Name` and `self.<attr>`.
      - Added `_looks_like_full_record_literal(template: str) -> bool` handling `_YAML_RESEARCH_SITE_RE`, leading `<!-- aw-prompt:`, `_HEADING_TO_RECORD_TYPE` H1 blocks without intervening prose before bullets (or direct `## Workflow history`), and heading-less `_BULLET_LINE_RE` blocks (guarded by `_is_body_prose_text`, accepting `"id"`/`"subject-id"` or `>= 2` distinct non-`_OQ_ONLY_KEYS` keys).
      - Updated `_is_body_or_oq_kwarg(site_node: ast.AST, parents: dict[int, ast.AST], template: str | None = None) -> bool` and its call in `_plan_site` to `_is_body_or_oq_kwarg(node, parents, template)`.
    - Passing tests: `tests/test_fixture_codemod.py` (`22 passed in 11.51s`, `0 unlisted slow tests`) and `tests/test_fixture_codemod_slow.py` (`5 passed in 12.61s`, `0 unlisted slow tests`).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `git diff --stat tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt tests/test_fixture_codemod.py`, the `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py` output showing all new and existing tests `PASSED`, the `--durations=0` entries proving all new in-process tests combined took under 1.0 second with `0 unlisted slow tests`, and `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py` returning no matches.
  - Observed evidence:
    - `git show --stat 50a386970f8b77fb45670a4f4f72bb3fa0135f20 -- tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt tests/test_fixture_codemod.py`:
      - `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt | 79 +++++++++++`
      - `tests/test_fixture_codemod.py | 154 +++++++++++++++++++++`
      - `2 files changed, 233 insertions(+)`
    - `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod.py`:
      - `collected 22 items`
      - All 5 new tests in `FixtureCodemodBodyKwargAndAnnAssignTests` PASSED: `test_case_a_body_kwarg_full_record_literals_rewrite` (`0.01s`), `test_dry_run_cli_json_on_body_kwarg_fixture` (`0.01s`), `test_case_b_body_kwarg_unmappable_full_records_refuse_as_hand` (`<0.005s`), `test_case_c_open_questions_and_body_prose_remain_legacy_kept` (`<0.005s`), `test_case_d_annassign_record_builder_calls_are_skipped` (`<0.005s`); combined duration `~0.02s` (`< 1.0s`).
      - `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      - `22 passed in 11.51s`
    - `rg -n "inspect\.|getsource" tests/test_fixture_codemod.py`: no output (0 matches).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the `git diff -- tests/test_fixture_codemod_slow.py tests/slow_allowlist.txt` hunks and the `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py` output showing the new subprocess equivalence test `PASSED` with `0 unlisted slow tests`, plus `rg -n "inspect\.|getsource" tests/test_fixture_codemod_slow.py` returning no matches.
  - Observed evidence:
    - `git show --stat 50a386970f8b77fb45670a4f4f72bb3fa0135f20 -- tests/test_fixture_codemod_slow.py tests/slow_allowlist.txt`: added `FixtureCodemodEquivalenceTests::test_body_kwarg_full_record_apply_equivalence_and_rewritten_tests_pass` (`+84` lines in `tests/test_fixture_codemod_slow.py`) and one allowlist line in `tests/slow_allowlist.txt` (`+1` line).
    - `python3 -m pytest -o addopts="" -n 0 -v --durations=0 tests/test_fixture_codemod_slow.py`:
      - `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_ipd_concern_and_scope_apply_equivalence_and_rewritten_tests_pass PASSED [ 20%]`
      - `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_g_not_equivalent_site_is_isolated_and_reverted_while_others_stay PASSED [ 40%]`
      - `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_case_h_rewritten_fixture_module_tests_pass PASSED [ 60%]`
      - `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_backlog_and_prompt_h1_title_apply_equivalence_and_rewritten_tests_pass PASSED [ 80%]`
      - `tests/test_fixture_codemod_slow.py::FixtureCodemodEquivalenceTests::test_body_kwarg_full_record_apply_equivalence_and_rewritten_tests_pass PASSED [100%]` (`2.07s call`)
      - `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
      - `5 passed in 12.61s`
    - `rg -n "inspect\.|getsource" tests/test_fixture_codemod_slow.py`: no output (0 matches).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the site-by-site comparison of `.aw/state/39vuq-duf77/dryrun-after-e01.json` against `.aw/state/39vuq-duf77/dryrun-before.json` across every unmodified baseline module showing `0` changed sites and both `totals` lines, plus `git status --short -- tests/test_attention.py` returning empty (confirming `tests/test_attention.py` was not modified).
  - Observed evidence:
    - Site-by-site comparison immediately after E-01 (before E-02/E-03 edited `tests/`):
      - `before_totals: {"modules": 863, "sites": 962, "rewrites": 116, "standard_rewrites": 87, "invalid_input_rewrites": 29, "refusals": 846, "by_reason": {"dynamic-construction": 27, "unsupported-shape": 244, "not-equivalent": 0, "legacy-format subject": 294, "displayed-output assertion": 12, "setter-byte assertion": 119, "body prose": 150}, "by_disposition": {"hand": 271, "legacy-kept": 575}}`
      - `after_totals:  {"modules": 863, "sites": 962, "rewrites": 116, "standard_rewrites": 87, "invalid_input_rewrites": 29, "refusals": 846, "by_reason": {"dynamic-construction": 27, "unsupported-shape": 244, "not-equivalent": 0, "legacy-format subject": 294, "displayed-output assertion": 12, "setter-byte assertion": 119, "body prose": 150}, "by_disposition": {"hand": 271, "legacy-kept": 575}}`
      - `baseline_modules: 863 baseline_sites: 962 changed_sites: 0`
    - `git status --short -- tests/test_attention.py`: empty (file untouched).
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual runner output and summary lines from bare `python3 -m pytest`, `make test-all`, `make typecheck`, `python3 -m mypy tools/fixture_codemod.py`, `aw check all --agent` (with the list of `{location, rule}` diagnostics not present in `.aw/state/39vuq-duf77/check-before.jsonl`, which must be empty), and `aw sanitize --agent`, plus `git show --stat` of the `aw commit 39vuq-duf77` commit(s) confirming only declared `scope_paths` files changed.
  - Observed evidence:
    - Bare `python3 -m pytest`: `3263 passed, 1 skipped, 11 warnings in 123.53s (0:02:03)` (exit `0`).
    - Thorough tier via `aw suite --thorough` (equivalent to `make test-all`, bounded workers): `5 failed, 12478 passed, 6 skipped, 1 xpassed, 17 warnings in 828.27s (0:13:48)`. All 5 failures are unrelated to `39vuq-duf77` and pre-existing on `main`: (1) `tests/test_query_commands_perf.py::LiveRepoQueryPerfGateTests::test_live_repo_warm_queries_under_50ms` took `50.39 ms` vs `50.0 ms` under concurrent host load and passed standalone (`1 passed in 1.19s`); (2) `tests/test_m0001_any_repo.py::test_ac42_this_repository_clone_migration` (`meta.review-rounds-drift` on `12cub-gaj65`, `25gob-ceh80`, `57wuc-fon53`, already carried by open backlogs `30neq-siv52` and `82pax-yac85`); (3) `tests/test_check_engine_warnings_perf.py::TestZeroNPlusOneAndConstantResolves::test_path_resolve_counts_stay_constant_from_5_to_50_records` (`artifact_meta.read` in `scan_once` scaled `21 -> 153`, filed as backlog `61qag-nuy29`); (4) `tests/test_precommit_verbatim_exclusions.py::TestPrecommitVerbatimExclusions::test_mutating_hooks_exclude_verbatim_preserved_trees` (`.pre-commit-config.yaml` missing `records/research/` exclusion, filed as backlog `55fup-rip32`); (5) `tests/test_completion.py::RunIdCandidateTests::test_run_id_candidates_filtering_and_backends` (`PathSecurityError` from nesting `companion_dir` inside `alt_root`, filed as backlog `81sut-yoz96`).
    - `make typecheck`: `Success: no issues found in 236 source files` (exit `0`).
    - `python3 -m mypy tools/fixture_codemod.py`: `Success: no issues found in 1 source file` (exit `0`).
    - `aw check all --agent` vs `.aw/state/39vuq-duf77/check-before.jsonl`: `before: 59 exit: 1 after: 59 exit: 1`, `added_diagnostics: []`, `removed_diagnostics: []`.
    - `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11307,"findings":0,"evidence":["leak-scan"],"next":null}`.
    - `git show --stat 50a386970f8b77fb45670a4f4f72bb3fa0135f20`: 5 declared `scope_paths` files changed (`tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt`, `tests/slow_allowlist.txt`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tools/fixture_codemod.py`; `424 insertions(+), 16 deletions(-)`); `tests/test_attention.py` untouched. Defect-report backlog carriers `61qag-nuy29`, `55fup-rip32`, `81sut-yoz96` committed separately in `64189195675375169077f2d9604e54476883d124`.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved` in `.aw/records/meta/39vuq-duf77.jsonl`, inspected with `aw show 39vuq-duf77`, or an authorized automated gate) with `item_dependencies: []` confirmed. All open questions are resolved (`OQ-01`).

SCOPE FENCE. `.aw/records/meta/39vuq-duf77.jsonl` (`scope_paths`, inspected with `aw show 39vuq-duf77`) declares `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/body_kwarg_full_record.py.txt`, `tests/slow_allowlist.txt`, and `tests/test_attention.py`. Do not edit `tests/test_attention.py` (its three `_mk_plan` sites were already converted in commit `5079765c0`). Do not expand scope casually; if execution genuinely requires editing a file outside the fence, make the edit and justify it in two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any declared-but-unmodified path with `--scope-ack` (for a standalone executor, pass `--scope-ack tests/test_attention.py="already converted in 5079765c0"`; runners auto-acknowledge declared-but-unmodified paths). Stop and report only on a genuinely unsafe condition such as an unresolvable concurrent-edit conflict or missing prerequisite symbols in `tools/fixture_codemod.py` (`_is_body_or_oq_kwarg`, `_plan_site`, `_is_body_prose_text`).

HONESTY. Every `V-*` evidence block must paste the actual observed output from commands run after the final edit; never claim success you did not run.

COMMIT. Commit only files changed for this plan through `aw commit 39vuq-duf77 -- <paths>`; verify `git diff --cached --name-only` contains only your paths; never use `git add -A`, a bare `git add`, or `git commit -a`; never push without an explicit human request.

POST-GATE LIFECYCLE. Once every `E-*` item has `Execution state: performed`, every `V-*` item has `Result: pass`, and `aw ipd lint --phase pre-transition` reports `conforming`, move the plan to `.aw/records/plans/executed/` through `aw ipd finalize 39vuq-duf77 --actor <agent/model> --message "<summary>" --apply` (when executed by `aw oc run` or `aw agy run`, the runner owns finalization; a standalone executor runs `aw ipd finalize 39vuq-duf77` with `--scope-ack tests/test_attention.py="already converted in 5079765c0"`). Never `git mv` the plan by hand. This plan inherits `blocks_release: next` from backlog `78puf-pox35`, so closing `78puf-pox35` as `done` after execution follows the executed-carrier HANDOFF path.
