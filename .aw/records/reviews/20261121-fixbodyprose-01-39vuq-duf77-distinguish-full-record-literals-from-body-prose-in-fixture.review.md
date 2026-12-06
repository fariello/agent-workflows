---
subject: 39vuq-duf77
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/39vuq-duf77.jsonl; use aw show 39vuq-duf77; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 39vuq-duf77

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261124T195133Z-1320375`). The target plan `.aw/records/plans/pending/20261121-fixbodyprose-01-39vuq-duf77-distinguish-full-record-literals-from-body-prose-in-fixture.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0) with two `IPD-C802` info advisories (em dashes in the validation-state rule paragraph). The review read backlog item `78puf-pox35`, executed plans `61nak-duh31`, `36koq-piq50`, `42wej-qug30`, and `96joc-von20`, sibling plans `72qoh-duz54` and `37yov-xey14`, `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/slow_allowlist.txt`, `tests/fixtures/fixture_codemod/`, `tests/test_attention.py`, `tests/test_readers_check_engine.py`, `tests/test_review_rereview.py`, `tests/test_selector_two_dialect_readers.py`, `conftest.py`, `Makefile`, and the carrier rule in `agent_workflows/check_engine.py`.

### Step T

1. No; the change is internal to a standalone maintenance tool (`tools/fixture_codemod.py`) and adds no CLI flag, reason code, or public API.
2. No; the tool's only write path is `--apply`, which already proves pytest outcome equivalence per module and reverts non-equivalent sites.
3. Moderate; `5` E-items in `3` task groups across `1` tool, `1` fixture, `3` test files, and the slow allowlist.
4. Yes; `- Scope-Paths:` lists every file the plan edits.
5. Moderate; the new heuristic decides classification for every `body=` site in `tests/`, so an over-broad rule would silently reclassify sites in modules the plan never inspects.

AW-TIER: standard

### Step R1

- Checked: every cited symbol exists with the stated role: `_is_body_or_oq_kwarg` (signature `(site_node, parents)`), `_plan_site` step 4 (`_is_body_or_oq_kwarg(node, parents) or _is_body_prose_text(template)`), `_extract_template`, `_is_body_prose_text`, `_infer_type_from_template`, `_collect_record_builder_var_names` (`ast.Assign` only), `_YAML_RESEARCH_SITE_RE`, `_HEADING_TO_RECORD_TYPE`, `_PLACEHOLDER_RE`, `_BULLET_LINE_RE`, `analyze_module`, `apply_rewrites_to_source`, and `main`.
- Measured: a whole-tree dry run (`817` modules, `1394` sites, `rewrites=30`, `body prose=154`) and the same run with `_is_body_or_oq_kwarg` forced to `False`. Exactly three sites change, all in `tests/test_attention.py` (lines 2678, 2688, 2973), giving `rewrites=33` and `body prose=151`. This confirms plan F-03 and shows `_is_body_prose_text` alone already keeps every other `body=` site as body prose.
- Measured: the `body=`/`open_questions=` census is 3 `_mk_plan` sites, 5 `tests/test_readers_check_engine.py` sites (2 `## Open questions`, 3 `## Notes`; no `## Workflow history`), 1 `open_questions=` site in `tests/test_review_rereview.py`, and 1 `# Quoting Report` site in `tests/test_selector_two_dialect_readers.py`. The plan said 6 readers sites including `## Workflow history` and omitted the rereview site (`PR-002`).
- Found the "76 existing `hand` sites" claim unsupported: the readers module has 10 sites, 1 `unsupported-shape` (`PR-002`).
- Found that importing `tools/fixture_codemod.py` via `spec_from_file_location` without `sys.modules` registration fails with `AttributeError: 'NoneType' object has no attribute '__dict__'` (dataclass construction), which E-02's in-process tests would hit (`PR-004`).

### Step R2

- Checked: E/V bijection (`5/5`), dependency order, `- Item-Dependencies: none` (correct for a lone Order 01 child), V-item evidence demands, and the gate.
- Found the Deferred row carrying both `Carrier: 36koq-piq50` and `Carrier-Evidence`; `36koq-piq50` is in `executed/`, so the `Carrier` reads as finished and fails the carrier rule. The row now carries only `Carrier-Evidence` (`PR-001`).
- Found no pre-change baseline, so E-04's "only the expected sites changed" could not be shown, and `aw check all --agent` already exits 1 on this tree, so E-05's "zero failures" could not pass (`PR-005`, `PR-006`).
- Found `make typecheck` covers only `agent_workflows/` (`PR-007`).

### Step R3

- Checked: no security surface. The tool reads test sources and, under `--apply`, runs pytest on the repository's own test modules; the change only moves which sites reach the existing rewrite path, all of which stay inside the per-module equivalence proof.

### Step R4

- Checked: the proposed `_looks_like_full_record_literal` rules against each census site and against the existing step-4 `_is_body_prose_text` check, which still runs on every template.
- Found the heading-less two-bullet rule would count `- Status: open` plus `- Finding: F-001` (a real shape in `tests/test_readers_check_engine.py`) as two metadata bullets; the open-question key set now derives from `agent_workflows/ipd_schema.py::OQ_FIELDS` (`PR-003`).
- Found the `AnnAssign` test as drafted (a call producing `sites=0`) passes before the fix unless the call carries an F-01 literal (`PR-008`).
- Found heading-less review literals need `- Subject-Id:` plus `- Subject-Type:` or `- Verdict:` to infer a type (`PR-008`), and test module names must avoid the legacy-subject globs and markers (`PR-009`).
- Found the flowchart showed `_is_body_prose_text` only on the `body=` branch and attributed the whole step-4 decision to `_is_body_or_oq_kwarg` (`PR-010`).

### Step R7

- Checked: sibling plans `72qoh-duz54` (Set `55sef-zug17`, `to-review`) and `37yov-xey14` (Set `96pah-woy68`, `reviewed`) edit `tools/fixture_codemod.py` in `_plan_site` field mapping and H1 title handling; neither touches `_is_body_or_oq_kwarg`, `_collect_record_builder_var_names`, or step 4. Overlap is limited to the same file, which the runner's isolated worktrees and merge gate handle.

### Step S5

- Checked: `## Open questions`. OQ-01 (remove or restrict `_is_body_or_oq_kwarg`) is resolved from repository evidence. No blocking question remains.

### Pass 2

- Re-checked the complete revised plan: front matter, `## Goal`, `E-01..E-05`, `## Project conventions discovered (Step 0)`, `## Findings`, `## Proposed changes` and both Mermaid diagrams, `## Deferred`, `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-05`, and `## Approval and execution gate`.
- Replaced the two em dashes that raised `IPD-C802`.
- `aw ipd lint --phase author --agent` returned `clean` with no diagnostics after edits.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R2 / Carrier rule | agent_workflows/check_engine.py `evaluate_carrier_obligation`; .aw/records/plans/executed/20261102-metastore-10-36koq-piq50-move-test-data-to-one-shared-record-builder-over-artifact-me.ipd.md (`- Status: executed`) | The Deferred row named `Carrier: 36koq-piq50` beside `Carrier-Evidence`; `36koq-piq50` is executed, so the `Carrier` reads as finished. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | The row keeps only `Carrier-Evidence` for the executed plan and states why the readers module needs no further work. |
| PR-002 | MEDIUM | IN-SCOPE | R1 / Census accuracy | `python3 tools/fixture_codemod.py --dry-run --format json tests/test_readers_check_engine.py` (10 sites, 1 `unsupported-shape`, 7 `body prose`); tests/test_review_rereview.py:538 | The plan claimed 76 `hand` sites in the readers module, 6 readers `body=` sites including `## Workflow history`, and omitted the `open_questions=` site. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Scope OUT clause, F-02, F-04, and the Deferred row restated from the measured census. |
| PR-003 | HIGH | IN-SCOPE | R4 / Heuristic over-trigger | tests/test_readers_check_engine.py:1092 (`- Blocking`, `- Status`, `- Owner`, `- Finding`); agent_workflows/ipd_schema.py `OQ_FIELDS` | The two-metadata-bullet rule excluded only four open-question keys, so `- Status: open` plus `- Finding:` would count as a record. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 derives the excluded keys from `OQ_FIELDS` minus `status` plus `resolution`; E-02 (c) adds the fragment as a kept-prose case. |
| PR-004 | HIGH | IN-SCOPE | R1 / In-process import | `spec_from_file_location` load without `sys.modules` registration: `AttributeError: 'NoneType' object has no attribute '__dict__'`; no tools/__init__.py | E-02's in-process tests would fail at import because the tool's dataclasses need the module registered. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 names the loading recipe and the observed failure; Step 0 records that `tools/` is not a package. |
| PR-005 | HIGH | UNDER-SCOPE | R2 / No regression baseline | Whole-tree dry run, baseline vs. forced-`False`: only 3 sites change | Nothing showed that the new heuristic leaves every other site in `tests/` unchanged. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 captures `.aw/state/39vuq-duf77/dryrun-before.json` first; E-04 diffs it site by site and allows only the three `tests/test_attention.py` sites to change; V-01 and V-04 demand the evidence. |
| PR-006 | MEDIUM | IN-SCOPE | R2 / Unreachable gate | `aw check all --agent` on the unmodified tree: `outcome findings`, `exit 1`, 12 errors | E-05 demanded zero failures from a check that already fails for unrelated reasons. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 captures `.aw/state/39vuq-duf77/check-before.jsonl`; E-05 and V-05 require no new `{location, rule}` diagnostic. |
| PR-007 | LOW | IN-SCOPE | R2 / Typecheck coverage | Makefile `typecheck: python3 -m mypy agent_workflows`; `python3 -m mypy tools/fixture_codemod.py` (Success) | `make typecheck` does not cover the edited tool. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-05, V-05, and Required tests add `python3 -m mypy tools/fixture_codemod.py`. |
| PR-008 | MEDIUM | IN-SCOPE | R4 / Tests that cannot fail | tools/fixture_codemod.py `_collect_candidate_sites` (skips RecordBuilder calls), `_infer_type_from_template` (review needs `Subject-Id` plus `Subject-Type` or `Verdict`) | The `AnnAssign` case passes before the fix unless its call carries an F-01 literal, and the heading-less review case named only `- Subject-Id:`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 (d) requires an F-01 literal inside the `AnnAssign`-bound call; E-02 (a) names the review field pair. |
| PR-009 | LOW | IN-SCOPE | R4 / Legacy-subject masking | tools/fixture_codemod.py `_LEGACY_SUBJECT_MODULE_GLOBS`, `_LEGACY_SUBJECT_FUNC_MARKERS`; `_plan_site` step 1 | A temporary test module or function named to match a legacy glob or marker is refused before step 4, hiding the behavior under test. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 requires names that match neither list. |
| PR-010 | LOW | IN-SCOPE | R4 / Diagram accuracy | tools/fixture_codemod.py `_plan_site` step 4 | The flowchart applied `_is_body_prose_text` only to `body=` and attributed the whole decision to `_is_body_or_oq_kwarg`; E-03 also lacked the allowlist line format and the rewritten-module `cwd`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Flowchart now routes non-keyword sites to the same check and labels the step-4 decision; E-03 names the `<node id><TAB><reason>` format, `cwd=str(support.REPO_ROOT)`, and the proof location. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How does the executor show the heuristic changes nothing else? | A whole-tree dry-run JSON before E-01, diffed site by site after E-01, allowing only the three known `tests/test_attention.py` sites to change. | Rely on the new unit tests alone (rejected: they cover chosen shapes, not the 1394 real sites). | Review-time simulation: forcing the keyword check off changes exactly those three sites. | Yes |
| D-2 | How is `aw check all --agent` judged when it already fails? | Compare against a baseline captured before edits; require no new diagnostic. | Require exit 0 (rejected: unreachable for unrelated reasons); drop the check (rejected: loses regression detection). | `aw check all --agent` on the unmodified tree: exit 1, 12 errors. | Yes |


## Round 2

This re-review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261204T173856Z-3292167`) after `39vuq-duf77` was demoted from `approved` to `to-review` (`stale-review` following the `m0001` metadata-v2 migration commit `5079765c0`). The target plan `.aw/records/plans/pending/20261121-fixbodyprose-01-39vuq-duf77-distinguish-full-record-literals-from-body-prose-in-fixture.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`exit: 0`, `findings: 0`). The review inspected `.aw/records/meta/39vuq-duf77.jsonl`, backlog `78puf-pox35`, executed plans `61nak-duh31`, `36koq-piq50`, `42wej-qug30`, `96joc-von20`, and `93rer-tuc90`, sibling plans `72qoh-duz54` and `37yov-xey14`, `tools/fixture_codemod.py`, `tests/test_fixture_codemod.py`, `tests/test_fixture_codemod_slow.py`, `tests/fixtures/fixture_codemod/`, `tests/slow_allowlist.txt`, `tests/test_attention.py`, `tests/test_orchestrator_shape_gate.py`, `tests/test_readers_check_engine.py`, `tests/test_review_rereview.py`, `tests/test_selector_two_dialect_readers.py`, `tests/record_builder.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/runner_shared.py`, `conftest.py`, `Makefile`, `tools/README.md`, and git commit `5079765c0`.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Scope`, `E-02 (2)` | Single dense multi-clause paragraphs | Numbered/bulleted items with one main action or test group per item | Technical writing standard requirements 2 and 9 (short, complete sentences and clear organization). |
| `Concern`, `Scope`, `Goal`, `E-04`, `V-04`, `E-05`, `V-05`, `Findings`, `Proposed changes`, `Deferred`, `Scope check`, `Required tests`, `Approval and execution gate` | Instructed converting 3 `_mk_plan` sites in `tests/test_attention.py` and checking `< 10s` whole-file serial time | Reconciled against post-`5079765c0` tree: `E-04` verifies zero site diffs across baseline modules, `tests/test_attention.py` stays untouched with `--scope-ack`, `E-02`/`V-02` gate new tests `< 1.0s` + `0 unlisted slow tests` | Prevented execution failure and unwanted edits to unrelated legacy-dialect tests (`PR-011`, `PR-012`). |
| `Proposed changes` Mermaid diagrams | `erDiagram` referenced `TEST_ATTENTION`; `flowchart TD` had `E-04` running `--apply` on `tests/test_attention.py` | Both diagrams now reference `DRYRUN_BASELINE` and zero-diff baseline verification | Technical writing standard requirement 12(d)-(e) (diagrams must match normative text). |
| `Scope check`, `E-05`, `V-05`, `Approval and execution gate` | Cited legacy front-matter bullets (`- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`) | Cited `.aw/records/meta/39vuq-duf77.jsonl` fields inspected with `aw show 39vuq-duf77` | Metadata-v2 cutover (`5079765c0`) moved metadata out of plan body bullets (`PR-014`). |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining after revisions | - | - | - |

### Step T

1. No; the change is internal to standalone maintenance tool `tools/fixture_codemod.py` and introduces no CLI flag, refusal reason code, or public contract change.
2. No; the plan does not touch private-data guards, commit helpers, worktree isolation, merge locks, or sandbox profiles.
3. Moderate; 5 execution items across 3 task groups touching 1 tool, 1 fixture, 2 test modules, and `tests/slow_allowlist.txt`.
4. Yes; `scope_paths` in `.aw/records/meta/39vuq-duf77.jsonl` lists every modified file (plus `tests/test_attention.py`, which stays unmodified and is acknowledged at finalize).
5. Moderate; `_looks_like_full_record_literal` affects classification for every `body=` literal in `tests/`, and executing the stale `E-04` would have modified unrelated legacy-dialect tests in `tests/test_attention.py`.

AW-TIER: standard

### Step R1

- Checked: every cited symbol in `tools/fixture_codemod.py` (`_is_body_or_oq_kwarg`, `_plan_site`, `_extract_template`, `_is_body_prose_text`, `_infer_type_from_template`, `_collect_record_builder_var_names`, `_YAML_RESEARCH_SITE_RE`, `_HEADING_TO_RECORD_TYPE`, `_PLACEHOLDER_RE`, `_BULLET_LINE_RE`, `analyze_module`, `apply_rewrites_to_source`, `main`), `agent_workflows/ipd_schema.py::OQ_FIELDS`, `agent_workflows/artifact_meta.py::read_text`, and `tests/record_builder.py::RecordBuilder.plan` exists and matches the plan's description.
- Found stale post-`5079765c0` claims in `tests/test_attention.py`: commit `5079765c0` (`chore(migrate): apply m0001 metadata-v2 migration`) already converted all three `_mk_plan(..., body=...)` sites in `DriftSurvivesEveryNarrowingTests._fixture` and `DispositionMismatchFiresUnderTheModernLayoutTests.test_disposition_mismatch_fires_under_modern_layout` onto `RecordBuilder(tmp).plan(...)` and `_meta.create(...)`, leaving `_mk_plan` unused and `0` `body prose` sites in `tests/test_attention.py`. `tools/fixture_codemod.py --dry-run` on `tests/test_attention.py` now finds 6 unrelated sites (4 rewrites in `UnbulletedFrontmatterDetailTests`, 1 `unsupported-shape` and 1 `setter-byte assertion` in `PlansIdWindowTests`) (`PR-011`).
- Re-measured whole-tree dry-run across `tests/` (`849` modules, `942` sites, `rewrites=113`, `refusals=829`, `body prose=144`): forcing `_is_body_or_oq_kwarg` to `False` changes `0` sites across all 849 modules. Re-measured direct `body=`/`open_questions=` candidate census: 13 sites across `tests/` (0 in `tests/test_attention.py`, 2 dynamic in `test_cutover_log_check_engine_and_dep_hook.py` and `test_ipd_lint.py`, 4 `## Goal` in `test_orchestrator_shape_gate.py`, 5 in `test_readers_check_engine.py`, 1 `open_questions=` in `test_review_rereview.py`, and 1 `# Quoting Report` in `test_selector_two_dialect_readers.py`) (`PR-011`).
- Measured `RecordBuilder().plan(..., text_only=True)` under metadata-v2: it emits two-key YAML frontmatter (`id` and `status`) without legacy `set`/`order` bullets (`PR-013`).
- Verified `python3 -m mypy tools/fixture_codemod.py` passes (`Success: no issues found in 1 source file`) and `aw check all --agent` exits 1 (`error: 11, warning: 2, info: 47`) on the unmodified tree.

### Step R2

- Checked: E/V bijection (`5/5`), dependency DAG, `item_dependencies: []`, `scope_paths` reconciliation, carrier rules (`agent_workflows/check_engine.py::evaluate_carrier_obligation`), V-item evidence feasibility, live-artifact re-derivation, and execution gate contract.
- Found `E-04`/`V-04` unsatisfiable and harmful as written because `tests/test_attention.py`'s three `_mk_plan` sites are already converted and `--apply` would modify unrelated tests (`PR-011`).
- Found `E-02 (3)`/`V-02`'s `< 10 seconds` whole-file serial total bar unsatisfiable because the 11 unmodified subprocess tests in `tests/test_fixture_codemod.py` already run in `11.01s` (`0 unlisted slow tests`, 2.0-second per-test threshold in `conftest.py`) (`PR-012`).
- Found `E-04` lacked ordering guidance relative to `E-02`/`E-03` edits to `tests/` (`PR-015`).
- Verified `tests/test_attention.py` remains in `.aw/records/meta/39vuq-duf77.jsonl` (`scope_paths`) because no CLI verb shrinks `scope_paths`; documented runner auto-acknowledgement (`agent_workflows/runner_shared.py:40678`) and standalone `--scope-ack` in `Scope check` and `Approval and execution gate`.

### Step R3

- Checked: no security, credential, authorization, or privacy boundary is affected. `tools/fixture_codemod.py` analyzes local repository test files and proves per-module pytest equivalence under `--apply`.

### Step R4

- Checked: `_looks_like_full_record_literal` logic across all record dialects and prose shapes (including fenced `<!-- aw-prompt: -->`, `OQ_FIELDS`-derived open-question exclusion, and `ast.AnnAssign`), right-sizing/conceptual density of E-01..E-05, `body_kwarg_full_record.py.txt` equivalence under metadata-v2 `RecordBuilder(..., text_only=True)` (`PR-013`), and `Spec / documentation sync` truthfulness (`tools/README.md` lines 508-555 already document the intended distinction).

### Step S5

- Checked: `## Open questions`. `OQ-01` remains validly resolved from repository evidence (updated to cite current test modules including `tests/test_orchestrator_shape_gate.py`). No blocking open question or human-decision question remains (`questions: []` in lane outcome JSON).

### Pass 2

- Re-read the complete revised plan and ran a stale-token scan confirming zero remaining references to lines 2678/2688/2973, `under 10 seconds`, `9.31s`, `TEST_ATTENTION`, legacy metadata bullets, or em/en dashes.
- Ran `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent`: both returned `clean` (`exit: 0`, `findings: 0`).
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-011 | BLOCKER | IN-SCOPE | R1 / R2 Obsolete conversion & stale dry-run expectations | `tests/test_attention.py:2589` (`_mk_plan` unused); `tests/test_attention.py:2640-2677` (`DriftSurvivesEveryNarrowingTests._fixture`); `tests/test_attention.py:2875-2955`; `tests/test_attention.py:3062-3075`; commit `5079765c0`; whole-tree simulation (`849` modules, `942` sites, `0` changed) | Commit `5079765c0` already converted all three `_mk_plan(..., body=...)` sites in `tests/test_attention.py`, leaving 0 `body prose` sites. Running `E-04`'s `--apply` on `tests/test_attention.py` would rewrite 4 unrelated `UnbulletedFrontmatterDetailTests` sites, fail `E-04`'s 3-site diff bar (0 sites now change), and fail `V-04`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed `tests/test_attention.py` conversion from `Scope`, `Goal`, `E-04`, `V-04`, `E-05`, `V-05`, `Proposed changes` (prose + both diagrams), `Required tests`, and `Gate`; added `Carrier-Declined` row citing `5079765c0`; documented `--scope-ack` for unmodified `tests/test_attention.py`; updated `F-02..F-04` and set `E-04`/`V-04` to require 0 changed baseline sites. (Recommendation strength: very strong.) |
| PR-012 | HIGH | IN-SCOPE | R2 / R4 Unsatisfiable wall-time bar | `python3 -m pytest -o addopts="" --no-cov -n 0 -v tests/test_fixture_codemod.py` (`11 passed in 11.01s`, `0 unlisted slow tests`); `conftest.py:303-332` (2.0s threshold) | `Scope`, `E-02 (3)`, `Required tests`, and `V-02` required all tests in `tests/test_fixture_codemod.py` to finish under 10 seconds under `-n 0`, but the 11 unmodified subprocess tests already take 11.01s. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the `< 10s` whole-file bar with `< 1.0s` combined `--durations=0` time for all new in-process tests plus `0 unlisted slow tests` (every test under `conftest.py`'s 2.0s threshold), keeping the 11.01s baseline as context. (Recommendation strength: very strong.) |
| PR-013 | MEDIUM | IN-SCOPE | R1 / R4 Metadata-v2 fixture equivalence trap | `agent_workflows/artifact_meta.py::read_text`; `tests/record_builder.py::RecordBuilder.plan(..., text_only=True)` | Under metadata-v2, `RecordBuilder().plan(..., text_only=True)` emits only the two-key `id`/`status` YAML mirror; asserting on legacy `st.fields["set"]` or `st.fields["order"]` in `body_kwarg_full_record.py.txt` would break `E-03` equivalence. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified in `E-02 (1)` and `Project conventions` that `body_kwarg_full_record.py.txt` calls `read_text(..., record_type="ipd")` and asserts on `st.id6`, `st.status`, and `st.legacy_raw_status`. (Recommendation strength: strong.) |
| PR-014 | LOW | IN-SCOPE | R1 / Check P Metadata-v2 terminology and dense prose | `.aw/records/meta/39vuq-duf77.jsonl`; plan `Scope`, `E-02 (2)`, `Scope check`, `Approval and execution gate` | Plan still cited legacy body bullets (`- Scope-Paths:`, `- Status: approved`, `- Item-Dependencies: none`, `- Blocks-Release: next`) and packed dense multi-clause prose into `Scope` and `E-02 (2)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated metadata references to `.aw/records/meta/39vuq-duf77.jsonl` inspected via `aw show 39vuq-duf77`, and structured `Scope` and `E-02 (2)` into short numbered/bulleted items. (Recommendation strength: strong.) |
| PR-015 | LOW | IN-SCOPE | R2 Baseline diff ordering hazard | Plan `E-04` (`Depends on: E-01`), `E-02` (`Depends on: E-01`), `E-03` (`Depends on: E-02`) | Running `E-04` after `E-02`/`E-03` edit `tests/test_fixture_codemod*.py` would produce spurious diffs against `dryrun-before.json` if compared without excluding edited test files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` and `V-04` to capture `dryrun-after-e01.json` immediately after `E-01` or exclude `tests/test_fixture_codemod.py` and `tests/test_fixture_codemod_slow.py` when diffing baseline modules. (Recommendation strength: strong.) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-04` handle `tests/test_attention.py` now that `5079765c0` already migrated all three `_mk_plan` calls? | Remove `--apply` on `tests/test_attention.py`, keep `E-04` as whole-tree zero-diff verification against `dryrun-before.json`, and acknowledge unmodified `tests/test_attention.py` at finalize via `--scope-ack`. | Keep `--apply` on `tests/test_attention.py` (rejected: rewrites 4 unrelated `UnbulletedFrontmatterDetailTests` literals and fails `V-04`); abandon `39vuq-duf77` (rejected: the defect in `tools/fixture_codemod.py::_is_body_or_oq_kwarg` and `_collect_record_builder_var_names` still exists and backlog `78puf-pox35` blocks `next`). | Commit `5079765c0`, `tests/test_attention.py:2589-3075`, Round 2 whole-tree simulation (`0` changed sites across `849` modules). | yes |
| D-2 | How should `E-02`/`V-02` enforce speed in `tests/test_fixture_codemod.py` when the 11 unmodified subprocess tests already take 11.01s? | Gate on `< 1.0s` combined `--durations=0` call time for all new in-process tests plus `0 unlisted slow tests` under `conftest.py`'s 2.0s threshold. | Keep `< 10s` whole-file total (rejected: already exceeded by unmodified baseline at 11.01s); move new tests to `test_fixture_codemod_slow.py` (rejected: fast in-process tests belong in the core tier). | `python3 -m pytest -o addopts="" --no-cov -n 0 -v tests/test_fixture_codemod.py` (`11 passed in 11.01s`, `0 unlisted slow tests`); `conftest.py:303-332`. | yes |
