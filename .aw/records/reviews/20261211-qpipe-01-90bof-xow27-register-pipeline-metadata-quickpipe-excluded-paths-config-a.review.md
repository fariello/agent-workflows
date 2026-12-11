---
subject: 90bof-xow27
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90bof-xow27.jsonl; use `aw show 90bof-xow27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 90bof-xow27

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Cited "approved specification `96kuv-bif43`" without current status and packed five deliverables into one 52-word sentence | Noted `96kuv-bif43` (approved 2026-10-25; currently `implementing`), included `tests/test_ipd_schema.py` vocabulary parity, and tightened phrasing | Technical writing reqs 2, 8; cross-check accuracy (`PR-001`, `PR-005`) |
| `E-01`, `V-01`, `E-05`, `V-05`, `## Scope check`, `## Required tests / validation`, `## Approval and execution gate` | Added `META_PIPELINE` to `ipd_schema.META_RECOGNIZED` without updating `tests/test_ipd_schema.py::MetadataFieldVocabularyTests.FIELDS` or declaring `tests/test_ipd_schema.py` in `scope_paths` | Added `tests/test_ipd_schema.py` to `scope_paths` via `aw ipd scope add`, added `E-01` item 4 updating `MetadataFieldVocabularyTests.FIELDS`, and added `tests/test_ipd_schema.py` to `V-01`, `E-05`, `V-05`, and `## Required tests / validation` | Prevent immediate failure of `test_the_table_covers_the_whole_recognized_vocabulary` and undeclared out-of-scope edit (`PR-001`) |
| `E-02`, `V-02` | Stripped only leading `./` and converted `\\` to `/` without collapsing redundant slashes/`.` segments or specifying malformed-config warning behavior | Required `posixpath.normpath` (preserving trailing `/` on directory prefixes), non-raising malformed-config warnings via `warn` / `sys.stderr` (matching `config.release_gate_work_kinds`), and test coverage for malformed configs and redundant slashes | Prevent normalization mismatches and silent malformed-config swallowing (`PR-003`) |
| `E-03`, `V-03` | Checked only Markdown `plan_readiness.has_unresolved_blocking_question(plan_text)`, omitted traversal/redundant-slash/`]` rejection, omitted `list[str]` vs `str` `scope_paths` (including `["grandfathered"]`), and omitted circular-import avoidance with `ipd_lint` | Required `posixpath.normpath` + `ipd_schema._scope_path_entry_error` traversal/absolute-path rejection, `]` in glob chars, both `Sequence[str]` and comma-separated `str` `scope_paths`, optional `open_questions` and pre-parsed `doc` parameters covering unified `v2` + legacy open questions, and zero top-level `ipd_lint` or runner imports | Close security normalization bypass, support `v2` open questions, and avoid circular imports (`PR-003`) |
| `E-04`, `E-05`, `V-04`, `## Proposed changes` | Demanded `aw ipd lint` exit 0 with zero lint errors for an open `Blocking: yes` question (contradicting `IPD-Q501`), did not specify threading `excluded_paths` from `_lint_file_impl` into pure `lint_text`, and did not specify valid orchestrator structure for the `Kind: orchestrator` lint fixture | Separated exit-0 `IPD-M114` assertions (for standard-legal post-creation violations, including a structurally valid `order: 0` orchestrator fixture) from the open `Blocking: yes` question case (`IPD-M114` strictly in `advisories` while preserving pre-existing `IPD-Q501` error unchanged), and specified threading `excluded_paths` from `_lint_file_impl` into pure `lint_text` | Fix unsatisfiable exit-0 `V-04` demand and preserve `IPD-Q501` and `lint_text` purity (`PR-002`, `PR-003`) |
| `E-05` item 3, `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd begin` and `aw ipd finalize`, omitted `Open questions:` clause, repeated approval check inside `E-05`, and used mixed `Scope-Paths` / `scope_paths` casing | Added `Open questions: none open on this plan.`, conditional managed-runner vs standalone lifecycle ownership (`C-8`), `git status --short` verification in `E-05`/`V-05`, and consistent `scope_paths` casing | Satisfy R2 / S7 execution-gate contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - registers public `Pipeline` metadata in `ipd_schema.META_RECOGNIZED` (policed by `tests/test_ipd_schema.py::MetadataFieldVocabularyTests`), introduces `.aw/config/project.json` `quickpipe.excluded_paths` (seeding `.aw/config/project.json`), creates `agent_workflows/quick_pipeline.py` consumed by Orders 02 (`39zuj-qah75`) and 05 (`21wid-qam78`), and adds `IPD-M114` in `agent_workflows/ipd_lint.py`.
2. Sensitive/private data, git commits, worktree isolation, merges to main, or sandbox boundaries: **No** - does not modify the seven guarded security/commit/sandbox modules, though it seeds their paths into `.aw/config/project.json` `quickpipe.excluded_paths` and enforces path-exclusion matching in `quick_pipeline.py`.
3. Large or cross-cutting across modules or Set coordination: **Yes** - Order 01 foundation of six-child Set `qpipe` (`80sud-kik75`), spanning four production modules (`ipd_schema.py`, `config.py`, `quick_pipeline.py`, `ipd_lint.py`), `.aw/config/project.json`, and two test modules (`tests/test_ipd_schema.py`, `tests/test_quick_pipeline_admission.py`).
4. All modified files listed in `scope_paths`: **Yes** (after `PR-001` added `tests/test_ipd_schema.py` via `aw ipd scope add`; originally missing `tests/test_ipd_schema.py`).
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - an `ipd_schema` or `ipd_lint` regression could break existing plans, fail `MetadataFieldVocabularyTests`, or weaken `IPD-Q501`, and a path-normalization flaw could let quick plans touch guarded security/commit modules.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md`, `.aw/records/meta/90bof-xow27.jsonl`, `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md`, sibling Set `qpipe` plans (`80sud-kik75`, `39zuj-qah75`, `29mem-vag24`, `21wid-qam78`), `agent_workflows/artifact_meta.py::REGISTRY` (`pipeline:292-297`), `agent_workflows/ipd_schema.py` (`META_RECOGNIZED:531-557`, `validate_metadata:722-967`, `parse_scope_paths:1080-1127`), `agent_workflows/config.py` (`release_gate_work_kinds:1896-1961`), `agent_workflows/ipd_lint.py` (`_STATE_FIELD_TO_META:506-528`, `check_open_questions_list:1548-1605`, `lint_text:3435-3545`, `_lint_file_impl:3765-3895`, `_ALWAYS_VISIBLE_ADVISORY_CODES:4454-4464`), `agent_workflows/plan_readiness.py` (`has_unresolved_blocking_question:400-414`, `unresolved_blocking_questions:425-445`), `tests/test_ipd_schema.py::MetadataFieldVocabularyTests:221-529`, and all seven guarded module files on disk.
- Verified import hygiene: importing `ipd_schema`, `config`, and `plan_readiness` loads zero runner modules.
- Found and fixed `PR-001` (missing `tests/test_ipd_schema.py::MetadataFieldVocabularyTests.FIELDS` update and `scope_paths` entry), `PR-002` (unsatisfiable exit-0 demand for open `Blocking: yes` question under `IPD-Q501`), `PR-003` (path normalization, unified `v2` open questions, `list[str]` `scope_paths`, circular-import and `lint_text` purity), `PR-004` (execution gate), and `PR-005` (spec status wording and goal concision).

### Step R2

- Checked: `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths`, `item_dependencies: none`, `## Required tests / validation`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`5/5`), qualified `96kuv-bif43` citations across `E-*` and `V-*`, zero hardcoded test or live-artifact counts as `V-*` bars, zero disguised human preconditions (`IPD-Q502`), valid `- Carrier:` links on all four deferred items, and runtime-demonstration reachability for all five `V-*` items.
- Found and fixed `PR-001` (`scope_paths` updated via `aw ipd scope add` to include `tests/test_ipd_schema.py`), `PR-002` (evidence feasibility of `V-04` for `IPD-Q501` and valid orchestrator fixture), and `PR-004` (conditional runner/standalone lifecycle ownership and `Open questions:` clause in `## Approval and execution gate`).
- Verified `aw ipd lint --phase author --agent` (pre-edit) and `aw ipd lint --phase review-finalize --agent` (post-edit) both exited `0` (`clean`, 0 findings).

### Step R3

- Checked (full form, `complex` tier):
  - **Guarded-path exclusion boundary (`PR-003`)**: normalizing both configured `excluded_paths` and declared `scope_paths` with `posixpath.normpath` (preserving trailing `/` on `excluded_paths` directory prefixes) and rejecting absolute paths, Windows drive prefixes, `..` parent traversal, and glob/pathspec metacharacters (`*`, `?`, `[`, `]`, leading `:`) via `ipd_schema._scope_path_entry_error` prevents redundant-slash (`//`), `./`, or `..` bypasses of the seven guarded security/commit/sandbox modules.
  - **Attestation and tier isolation (`96kuv-bif43 R-04`, `R-07`)**: `agent_workflows/quick_pipeline.py` is read-only and never modifies `review_depth` or writes `approved`.
  - **Blocking-question integrity (`PR-002`, `PR-003`)**: checking unified `v2` + legacy open questions ensures structured `.aw/records/meta/<id6>.jsonl` blocking questions disqualify quick admission fail-closed, while preserving `IPD-Q501` as a blocking lint error at every checkpoint.
  - **Leak and commit hygiene**: `E-05` runs `aw sanitize --agent`, checks `git status --short` / `git diff --name-only`, and commits path-scoped via `aw commit 90bof-xow27 -- <paths>`.

### Step R4

- Checked: correctness, pure/I/O-free boundaries (`quick_pipeline.py` and `ipd_lint.lint_text` stay pure with zero circular or runner imports), anti-regression invariants (`MetadataFieldVocabularyTests` two-sided guard, `IPD-Q501`, `project_schema.unknown_fields` round-trip), behavioral testing without P16 source inspection, right-sizing (5 focused E-items, 1 task group, 7 `scope_paths`), and `## Spec / documentation sync` (doc updates assigned to sibling `29mem-vag24`).
- Found and fixed `PR-001`, `PR-002`, `PR-003`, `PR-004`, and `PR-005`.

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: caught `PR-002` (unsatisfiable exit-0 assertion on open `Blocking: yes` question under `IPD-Q501` and unstated orchestrator fixture requirements) and `PR-003` (missing `v2` open-question coverage and malformed config handling).
  - **Testing and regression**: caught `PR-001` (`tests/test_ipd_schema.py::MetadataFieldVocabularyTests` exact-set guard on `META_RECOGNIZED`).
  - **UI / UX**: verified `IPD-M114` belongs in `_ALWAYS_VISIBLE_ADVISORY_CODES` so default human `aw ipd lint` prints the standard-fallback warning naming the failed rule without requiring `--detail`.
  - **Architect**: verified zero circular imports between `quick_pipeline.py` and `ipd_lint.py`, zero runner imports, pure `lint_text(..., excluded_paths=())` boundary, and signature compatibility with Orders 02 and 05 (`PR-003`, `PR-005`).
  - **Software engineer**: ensured `evaluate_creation_admission` and `evaluate_plan_admission` handle both `list[str]` (`state.fields["scope_paths"]`, including `["grandfathered"]`) and comma-separated `str` forms cleanly.
  - **Power user**: verified `quickpipe.excluded_paths` supports both exact paths and `/`-terminated directory prefixes and warns cleanly on malformed JSON/types without crashing.
  - **Novice**: clarified `## Goal` and updated `## Project conventions` with concrete code mechanics (`PR-005`).
  - **Stakeholder**: verified full Part 1 coverage of `96kuv-bif43 R-03`, `R-04`, `R-05`, `R-06`, `R-07`, `R-12`, and `AC-03` without prematurely pulling in `OQ-03` or `OQ-05`.

### Step R6

- Checked: `E-01`..`E-05` conceptual density, 7 `scope_paths`, and Set `qpipe` partitioning. Order 01 cleanly delivers the cohesive Part 1 core foundation (schema, config, pure evaluator, lint fallback, and unit tests) ahead of Order 02 (`aw ipd quick`) and Order 03 (bug gate and docs).
- Split-Recommended: no

### Step R7

- Checked: Set `qpipe` orchestrator `80sud-kik75` and sibling plans `39zuj-qah75` (Order 02), `29mem-vag24` (Order 03), and `21wid-qam78` (Order 05).
- Verified `item_dependencies: none`, exact call-signature compatibility for `quick_pipeline.evaluate_creation_admission(scope_paths, excluded_paths)` (consumed by `39zuj-qah75` E-01) and `quick_pipeline.evaluate_plan_admission(plan_text, state=state, excluded_paths=...)` (consumed by `21wid-qam78` E-01), exact `config.quickpipe_excluded_paths(repo_root)` signature, and clean scope partitions with zero overlapping edits across Orders 01-03.

### Step S5

- Checked: `## Open questions` (`No open questions.`), `## Deferred / out of scope` (every deferred item carries a valid `- Carrier:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. Zero blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261211T151251Z-3367265/03-90bof-xow27/attempt-1/outcomes/03-90bof-xow27.json`.

### Step S6

- `scope_paths` was updated via `aw ipd scope add` to add `tests/test_ipd_schema.py` (`PR-001`). Performed a second full re-review pass over the revised plan, checking `E-01`..`E-05`, `V-01`..`V-05`, `scope_paths`, `item_dependencies`, `## Approval and execution gate`, `aw ipd lint --phase review-finalize --agent`, and `aw check meta --agent`: zero new findings or ambiguities remain.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | UNDER-SCOPE | R1 (References) & R4 (Anti-regression) | `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md:20-26,54-60,161`; `.aw/records/meta/90bof-xow27.jsonl:1`; `tests/test_ipd_schema.py::MetadataFieldVocabularyTests.FIELDS:221-529` | `E-01` adds `META_PIPELINE` (`"Pipeline"`) to `ipd_schema.META_RECOGNIZED`, which is policed by `MetadataFieldVocabularyTests.test_the_table_covers_the_whole_recognized_vocabulary` (two-sided exact-set equality), but the plan neither updated `tests/test_ipd_schema.py` nor declared it in `scope_paths`, causing bare `pytest` to fail or forcing an undeclared out-of-scope edit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_ipd_schema.py` to `scope_paths` via `aw ipd scope add` and updated `E-01`, `E-05`, `V-01`, `V-05`, `## Scope check`, `## Required tests / validation`, and `## Approval and execution gate` to add the optional `"Pipeline"` row to `MetadataFieldVocabularyTests.FIELDS` and run `tests/test_ipd_schema.py`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R2 (Evidence feasibility) & R4 (Anti-regression) | `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md:55,147`; `agent_workflows/ipd_lint.py::check_open_questions_list:1593-1603`; `agent_workflows/ipd_schema.py::validate_metadata:901-902` | `V-04` and `E-05` demanded `aw ipd lint` exit 0 with zero lint errors for an open `Blocking: yes` question, which is unsatisfiable because `ipd_lint.check_open_questions_list` unconditionally emits `IPD-Q501` (`error`, exit 1) at every checkpoint including `author`; `V-04` also omitted requiring a structurally valid `order: 0` orchestrator fixture for the `Kind: orchestrator` exit-0 check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `E-05`, and `V-04` so standard-legal post-creation violations (including a structurally valid `order: 0` orchestrator fixture) assert exit 0 with `IPD-M114` strictly in `advisories` and zero `diagnostics` errors, while the open `Blocking: yes` question case asserts `IPD-M114` strictly in `advisories` alongside pre-existing `IPD-Q501` unchanged (`D-1`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R3 (Security) & R4 (Correctness / Architecture) | `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md:28-52`; `agent_workflows/ipd_lint.py::_lint_file_impl:3781-3812`; `agent_workflows/plan_readiness.py::unresolved_blocking_questions:425-445`; `agent_workflows/ipd_schema.py::parse_scope_paths:1080-1127` | `E-02`/`E-03` stripped only leading `./` and `\\` without `posixpath.normpath` or rejecting `..` traversal/absolute paths/Windows drives/`]` (leaving `excluded_paths` bypassable via redundant slashes or `..`), omitted malformed-config warning behavior, checked only Markdown `has_unresolved_blocking_question` (missing structured `v2` open questions in `doc.open_questions`), omitted `list[str]` vs `str` `scope_paths` (including `["grandfathered"]`), and did not specify avoiding a circular `quick_pipeline` -> `ipd_lint` import or keeping `lint_text` pure via an `excluded_paths` parameter. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-03`, `E-04`, `E-05`, `V-02`, `V-03`, and `V-04` with `posixpath.normpath` + `ipd_schema._scope_path_entry_error` validation, `]` glob rejection, malformed-config `warn` fallback, `Sequence[str]`/`str` `scope_paths` support, optional `open_questions` and pre-parsed `doc` parameters on `evaluate_plan_admission`, zero top-level `ipd_lint`/runner imports, and `excluded_paths` threaded from `_lint_file_impl` into pure `lint_text` (`D-2`). Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 (Executability / G) & S7 (Execution gate) | `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md:57,161`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize` (ignoring managed runner lane ownership where `C-8` forbids worker-role `begin`/`finalize`) and omitted `Open questions:`; `E-05` item 3 repeated approval checks and used inconsistent `Scope-Paths` casing. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `Open questions: none open on this plan.` and conditional managed-runner vs standalone lifecycle ownership (`C-8`) in `## Approval and execution gate`, tightened `E-05` item 3 to check `git status --short` and commit path-scoped, and standardized `scope_paths` casing. Recommendation strength: very strong. |
| PR-005 | LOW | IN-SCOPE | P (Proofreading / Tech Writing Reqs 2, 8) & R7 (Cross-plan) | `.aw/records/plans/pending/20261211-qpipe-01-90bof-xow27-register-pipeline-metadata-quickpipe-excluded-paths-config-a.ipd.md:12,38-40`; `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md:1-4`; sibling `39zuj-qah75:23` and `21wid-qam78:26` | `## Goal` omitted `96kuv-bif43`'s current `implementing` status and packed five clauses into one 52-word sentence, and `## Project conventions` / `## Findings` lacked the `MetadataFieldVocabularyTests` and `IPD-Q501`/`unified_open_questions` context. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `## Project conventions discovered (Step 0)`, and `## Findings` with exact spec status and verified code context while preserving call-signature compatibility for `39zuj-qah75` and `21wid-qam78`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `V-04` and `tests/test_quick_pipeline_admission.py` assert `aw ipd lint` behavior when a `Pipeline: quick` plan has an open `Blocking: yes` question? | Assert that `IPD-M114` is emitted strictly in `LintResult.advisories` (naming the open-blocking-question rule and standard-path fallback, never in `diagnostics`), while the pre-existing `IPD-Q501` blocking-question error remains the sole `diagnostics` error unchanged from a `standard` plan. | Assert exit 0 with zero lint errors for an open `Blocking: yes` question (rejected: unsatisfiable without weakening shipped `IPD-Q501` in `ipd_lint.check_open_questions_list`). | `agent_workflows/ipd_lint.py::check_open_questions_list:1593-1603`; `.aw/records/specs/implementing/20261023-quickpipe-01-96kuv-bif43-quick-pipeline-small-changes.spec.md:485-488,601` (`AC-03`). | yes |
| D-2 | How should `quick_pipeline.evaluate_plan_admission` read unified `aw.question/v2` open questions and keep `ipd_lint.lint_text` pure with zero circular imports? | Accept optional keyword arguments `open_questions=None` and `doc=None` on `evaluate_plan_admission` (so `ipd_lint.check_quick_pipeline_fallback` passes already-resolved `doc.open_questions` and `doc`, while direct callers remain call-compatible and fall back to fence-aware parsing plus `plan_readiness.has_unresolved_blocking_question`), and thread optional `excluded_paths=()` from `_lint_file_impl` into pure `lint_text`. | Import `ipd_lint` or read `.aw/records/meta/` directly inside `quick_pipeline.py` (rejected: creates a circular top-level import with `ipd_lint.py` and breaks `quick_pipeline.py` and `lint_text` purity). | `agent_workflows/ipd_lint.py::_lint_file_impl:3781-3844`; `agent_workflows/ipd_lint.py::lint_text:3435-3456`; `agent_workflows/plan_readiness.py::unresolved_blocking_questions:425-445`. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
