---
subject: 34yew-cit60
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/34yew-cit60.jsonl; use `aw show 34yew-cit60`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 34yew-cit60

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` | Cited `20voc-xoc18` as an "open backlog item" at `.aw/records/backlog/open/...` | Updated to "graduated backlog item `20voc-xoc18`" at `.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md` | Stale pre-graduation path (`PR-001`) |
| `E-02`, `F-02`, `## Proposed changes` item 2, `V-02`, `## Proposed changes` item 3 (`build_graduation_reverse_index`) | Split comma-separated `from_backlog` strings blindly before classifying, which would project valid `parent_id6` rows for malformed declarations like `"id1, bad"`, `"id1,"`, or `"id1, id1"` | Classified scalar strings with `ipd_schema.classify_from_backlog` so only `SOURCE_LINK_USABLE` strings split into resolved `parent_id6` rows while malformed/absent strings fail closed (`parent_id6=None`), preserved legacy valid-list deduplication (`test_artifact_meta_legacy.py`), and aligned `build_graduation_reverse_index` | Enforce fail-closed malformed rejection without breaking legacy multi-bullet/YAML list tests (`PR-002`) |
| `E-04`, `F-05`, `## Proposed changes` item 4, `## Scope check`, `## Required tests / validation`, `V-02`..`V-04`, `## Approval and execution gate`, `.aw/records/meta/34yew-cit60.jsonl` | Omitted `tests/test_artifact_meta_legacy.py` and `tests/test_cutover_log_checkers.py` from `scope_paths` and checklist, and did not split `test_from_backlog_cardinality.py::test_cross_reader_parity_matrix` for Order 02 readers | Added `tests/test_artifact_meta_legacy.py` and `tests/test_cutover_log_checkers.py` via `aw ipd set --scope-paths` (8 total), specified updates for both, and scoped multi-ID parity in `test_from_backlog_cardinality.py` to Order 01 (`check_engine`, `releases`, `artifact_meta`) while keeping single-ID/sentinel/malformed parity across `runner_shared` and `production_checks` | Prevent core-suite failures when Order 01 lands ahead of Order 02 (`PR-003`, `PR-004`) |
| `## Approval and execution gate` | Unconditionally instructed running `aw ipd begin` and `aw ipd finalize`, and omitted open-questions status | Added `Open questions: none.` and conditional managed-runner vs. standalone executor ownership for `aw ipd begin` and `aw ipd finalize` | Conform to execution-gate contract (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - changes the shared `From-Backlog` schema contract (`ipd_schema.py`), SQLite lineage projection (`artifact_meta.py`), cross-tree checker (`releases.py`), and carrier indexers (`check_engine.py`) consumed by sibling plans `54may-zog54` and `87qas-dah17` and repository gates.
2. Sensitive/private data, git commits, worktree isolation, merges to `main`, or sandbox boundaries: **No** - schema, metadata projection, checkers, and unit/behavioral tests only (commits through standard `aw commit 34yew-cit60`).
3. Large or cross-cutting across modules or Set coordination: **Yes** - Child 01 of 3-child Set `multifrombk` (`82xar-sek97` orchestrator, `54may-zog54` Order 02, `87qas-dah17` Order 03) across 4 core library modules and 4 test files (8 `scope_paths`).
4. All modified files listed in `scope_paths`: **Yes** - after adding `tests/test_artifact_meta_legacy.py` and `tests/test_cutover_log_checkers.py` (`PR-003`), all 8 files are declared in `.aw/records/meta/34yew-cit60.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-undo mistakes: **Yes** - a mistake in `artifact_meta` lineage projection or `check_engine` release-gate carrier indexing could allow malformed `From-Backlog` declarations to bypass release gates or break `aw check` / `aw attention` across existing repositories.
- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md`, `.aw/records/meta/34yew-cit60.jsonl`, `.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md`, Set `multifrombk` siblings (`82xar-sek97`, `54may-zog54`, `87qas-dah17` and their metadata logs), `agent_workflows/ipd_schema.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/releases.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/selectors.py`, `agent_workflows/artifact_core.py`, `tests/test_from_backlog_cardinality.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_cutover_log_checkers.py`, `tests/test_artifact_id_checks_and_lint.py`, `tests/test_check_engine_release_gate.py`, and `tests/test_readers_check_engine.py`.
- Found and fixed `PR-001` (stale `.aw/records/backlog/open/` path), `PR-003` (`tests/test_artifact_meta_legacy.py:1844-1872` and `tests/test_cutover_log_checkers.py:585-597` assert the superseded single-valued rule on valid comma-separated IDs), and `PR-004` (`tests/test_from_backlog_cardinality.py:122-145` compares `check_engine._from_backlog_value` against `runner_shared._read_from_backlog` and `production_checks._read_from_backlog`, which are updated in Order 02 `54may-zog54`).
- Confirmed all other cited symbols (`artifact_core.is_valid_artifact_id`, `artifact_core.normalize_artifact_id_lookup`, `ipd_lint._format_state_meta_value`, `selectors._value_references_id6`, `_PROSE_FIELDS`, `_project_lineage_rows`, `_resolve_lineage_parent_id`, `check_from_backlog`, `_meta_from_backlog`, `_meta_records_with_fields`, `_from_backlog_value`, `find_from_backlog_plans`, `find_from_backlog_specs`, `_from_backlog_carrier_records`, `build_graduation_reverse_index`, and test modules).

### Step R2

- Checked: `E-01` through `E-04`, `V-01` through `V-04`, `## Required tests / validation`, `## Scope check`, `## Open questions`, `## Deferred / out of scope`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), declared `scope_paths` (8 paths matching `## Scope check` and gate fence after `PR-003`), `item_dependencies: none`, concrete pasted evidence in every `V-*`, and zero disguised human preconditions (`IPD-Q502`).
- Found and fixed `PR-005`: `## Approval and execution gate` had unconditional `aw ipd begin` and `aw ipd finalize` instructions without managed-runner conditional ownership and omitted `Open questions: none.`.

### Step R3

- Checked (full form, `complex` tier):
  - **Fail-closed malformed rejection across lineage and reverse index (`PR-002`)**: blind comma splitting in `artifact_meta._project_lineage_rows` would have projected resolved `parent_id6` rows for valid halves of malformed strings (`"47ruj-zec73, bad"`, `"47ruj-zec73,"`, `"47ruj-zec73, 47ruj-zec73"`), allowing malformed `From-Backlog` values to populate `artifact_meta.query(from_backlog_ids=...)` and `check_engine.build_graduation_reverse_index`. Fixed in place by classifying via `ipd_schema.classify_from_backlog` before projecting `parent_id6` (`D-1`).
  - **Corpus-independent malformed diagnostics**: verified `releases.check_from_backlog` emits `check.from-backlog-malformed` without consulting `known` backlog IDs, and emits `check.from-backlog-dangling` per unresolved valid ID.
  - **Single-valued `From-Spec` preserved**: `classify_source_link` stays single-valued, so `From-Spec` cannot silently widen to multi-ID.
  - **Prose length bound**: adding `"from_backlog"` to `_PROSE_FIELDS` matches `"item_dependencies"` and `"graduated_to"` (already bounded safely by `artifact_meta` prose string checks, control-character checks, and leak sanitizer).

### Step R4

- Checked: correctness, data integrity, backward compatibility, anti-regression invariants, testing coverage, KISS, `IPD-Z603` right-sizing (4 `E-*` items, 2 task groups, 8 `scope_paths`), and `## Spec / documentation sync`.
- Verified `artifact_core.is_valid_artifact_id` remains strictly lowercase (matching `classify_source_link` and `tests/test_artifact_id_checks_and_lint.py`).
- Verified `check_engine.py`'s staged overlay path (`_meta_records_with_fields:6940-6944`) and SQLite path (`:6770-6774`) both update from `_meta_from_backlog(st) not in norm_from_backlog_ids` to `not (set(_meta_from_backlog_ids(st)) & norm_from_backlog_ids)`.
- Verified `check_engine.py` has no other callers of `_meta_from_backlog` or `_from_backlog_value` outside the functions enumerated in `E-03`.

### Step R5

- Checked through all eight reviewer viewpoints by reference to `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  - **QA / QC**: caught `PR-002` (malformed `from_backlog` leaking into SQLite lineage and reverse index) and `PR-003` (two unscheduled core test files that would fail `python3 -m pytest`).
  - **Testing and regression**: caught `PR-004` (`test_cross_reader_parity_matrix` coupling Order 01 and Order 02 readers) and verified legacy multi-bullet/YAML-flow-list deduplication in `tests/test_artifact_meta_legacy.py` stays intact.
  - **UI / UX**: verified `check_from_backlog` reports malformed/duplicate tokens distinctly from per-ID dangling findings.
  - **Architect**: verified single-authority classification (`ipd_schema.classify_from_backlog`), single-authority lineage projection (`artifact_meta._project_lineage_rows`), and single-authority carrier indexing (`check_engine._from_backlog_carrier_records`).
  - **Software engineer**: verified all 8 `scope_paths` are declared in `.aw/records/meta/34yew-cit60.jsonl` and `## Approval and execution gate` accurately states conditional managed-runner ownership (`PR-005`).
  - **Power user**: verified comma-separated strings with or without spaces (`"id1, id2"` and `"id1,id2"`) and JSON lists (`["id1", "id2"]`) index identically.
  - **Novice**: verified clear Mermaid `erDiagram` and `flowchart TD` matching the normative steps.
  - **Stakeholder**: verified full traceability to graduated backlog item `20voc-xoc18` Acceptance Criteria #1 and #4 cleanly partitioned across Set `multifrombk`.

### Step R6

- Checked: `E-01`..`E-04` conceptual density (4 items, 2 task groups, 8 `scope_paths`) and Set `multifrombk` decomposition (`82xar-sek97` orchestrator, `34yew-cit60` Order 01, `54may-zog54` Order 02, `87qas-dah17` Order 03). `E-01`..`E-04` form one atomic schema+lineage+checker+carrier-index unit that must land together to keep `python3 -m pytest` green.
- Split-Recommended: no

### Step R7

- Checked: orchestrator `82xar-sek97`, Order 02 sibling `54may-zog54` (`item_dependencies: executed:34yew-cit60`), Order 03 sibling `87qas-dah17` (`item_dependencies: executed:54may-zog54`), and their metadata logs.
- Verified interface contracts (`ipd_schema.classify_from_backlog`, `ipd_schema.parse_from_backlog_ids`, `FromBacklogClassification.verdict` / `.ids`, and canonical `", ".join(ids)` storage), strictly disjoint `scope_paths` across all three children, and clean dependency chain `34yew-cit60 -> 54may-zog54 -> 87qas-dah17`.
- Cross-plan notes for sibling reviews (out of scope to edit inside this isolated lane):
  1. Orchestrator `82xar-sek97` and Order 03 `87qas-dah17` still cite `.aw/records/backlog/open/...` for graduated backlog item `20voc-xoc18`.
  2. Siblings `54may-zog54` and `87qas-dah17` carry the same unconditional `aw ipd begin` / `aw ipd finalize` gate wording fixed in `34yew-cit60` (`PR-005`).
  3. Order 02 `54may-zog54` should re-enable full three-way multi-ID parity across `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog` in `tests/test_from_backlog_cardinality.py` once its `E-03`/`E-04` updates land (or verify parity in `tests/test_multi_from_backlog_cli_and_runner.py`).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (every deferred item carries `- Carrier: 54may-zog54`, `- Carrier: 87qas-dah17`, or `- Carrier-Declined:`), and all five findings (`PR-001`..`PR-005`).
- Every finding has `Overall:Low` remediation risk and was fixed in place from verified repository evidence. Recorded two reversible engineering decisions (`D-1`, `D-2`) below. No blocking human questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T165336Z-2293300/05-34yew-cit60/attempt-1/outcomes/05-34yew-cit60.json`.

### Pass 2

- Re-reviewed `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md` and `.aw/records/meta/34yew-cit60.jsonl` in full after updating `scope_paths` (`PR-003`) and applying `PR-001`..`PR-005`.
- Caught and tightened `F-02` wording so it explicitly matches `E-02`'s fail-closed malformed projection rule.
- Verified all 8 `scope_paths` in `.aw/records/meta/34yew-cit60.jsonl` match `## Scope check` and `## Approval and execution gate` verbatim, no structural preservation violations occurred, Mermaid diagrams agree with normative text, no new findings or ambiguities were introduced, and `aw ipd lint --phase review-finalize --agent` passes clean.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 / Check P / Stale backlog path in `## Goal` | `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md:12`; `.aw/records/backlog/graduated/20261129-multifrombk-01-20voc-xoc18-multi-from-backlog-and-discharged-gates.backlog.md` | `## Goal` described `20voc-xoc18` as "open" and cited `.aw/records/backlog/open/...`, which no longer exists on disk because `20voc-xoc18` graduated to `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference graduated backlog item `20voc-xoc18` under `.aw/records/backlog/graduated/`. Recommendation strength: very strong. |
| PR-002 | BLOCKER | IN-SCOPE | R3 / R4 / Fail-closed lineage projection for malformed multi-ID `from_backlog` | `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md:27,108-109,123,126`; `agent_workflows/artifact_meta.py::_project_lineage_rows:1796-1827`; `agent_workflows/check_engine.py::build_graduation_reverse_index:7885-7896`; `tests/test_artifact_meta_legacy.py:1581-1665` | `E-02` instructed `_project_lineage_rows` to split any comma-bearing `from_backlog` string blindly before validating individual tokens, which would project a resolved `parent_id6` row for `"47ruj-zec73"` on malformed strings (`"47ruj-zec73, bad"`, `"47ruj-zec73,"`, `"47ruj-zec73, 47ruj-zec73"`) and leak malformed plans into `artifact_meta.query(from_backlog_ids=...)` and `build_graduation_reverse_index`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `F-02`, Detailed changes items 2-3, and `V-02` to classify scalar strings via `ipd_schema.classify_from_backlog` before splitting (failing closed to one unsplit `parent_id6=None` row on absent/malformed strings while preserving valid-only legacy list deduplication) and to honor `parent_id6` in `build_graduation_reverse_index` (`D-1`). Recommendation strength: very strong. |
| PR-003 | BLOCKER | UNDER-SCOPE | R1 / R2 / R4 / Missing core test updates outside `scope_paths` | `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md:39,143,196`; `tests/test_artifact_meta_legacy.py:1830-1873`; `tests/test_cutover_log_checkers.py:580-597` | Two existing core test files omitted from `34yew-cit60`'s `scope_paths` assert the old single-valued rule on valid comma-separated IDs (`"47ruj-zec73, 10der-fur58"` unsplit with `parent_id6=None` in `test_artifact_meta_legacy.py`, and `"bk1001, bk1002"` triggering `check.from-backlog-malformed` in `test_cutover_log_checkers.py`) and would fail bare `python3 -m pytest` when Child 1 lands. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_artifact_meta_legacy.py` and `tests/test_cutover_log_checkers.py` to `scope_paths` via `aw ipd set` (8 total, within `IPD-Z603`) and updated `E-04`, `F-05`, Detailed changes item 4, `## Scope check`, `## Required tests / validation`, `V-02`..`V-04`, and `## Approval and execution gate`. Recommendation strength: very strong. |
| PR-004 | HIGH | IN-SCOPE | R1 / R4 / R7 / Cross-reader parity coupling with Order 02 readers in `tests/test_from_backlog_cardinality.py` | `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md:39,126,134`; `tests/test_from_backlog_cardinality.py:78-169` | `test_from_backlog_cardinality.py::test_cross_reader_parity_matrix` tests `check_engine._from_backlog_value`, `runner_shared._read_from_backlog`, and `production_checks._read_from_backlog` in one loop, whereas `runner_shared` and `production_checks` are deferred to Order 02 (`54may-zog54`); updating multi-ID cases uniformly across all three readers in Order 01 would fail `pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` and Detailed changes item 4 to keep three-way parity assertions for single-ID, sentinel, and malformed inputs while asserting Order 01 multi-ID acceptance on `check_engine`, `releases`, and `artifact_meta` (`D-2`). Recommendation strength: very strong. |
| PR-005 | HIGH | IN-SCOPE | R2 / S7 / Unconditional `aw ipd begin` and `aw ipd finalize` gate wording | `.aw/records/plans/pending/20261210-multifrombk-01-34yew-cit60-support-multi-id-from-backlog-in-schema-metadata-lineage-che.ipd.md:194,202`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-36` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize` without distinguishing managed-runner ownership and omitted an explicit `Open questions: none.` statement. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Approval and execution gate` with `Open questions: none.` and conditional managed-runner vs. standalone executor ownership for `aw ipd begin` and `aw ipd finalize`. Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `artifact_meta._project_lineage_rows` handle malformed `from_backlog` strings vs. legacy repeated-bullet/YAML-flow-list inputs? | Classify scalar strings with `ipd_schema.classify_from_backlog`: split into resolved `parent_id6` rows only when `SOURCE_LINK_USABLE` and fail closed to one unsplit `parent_id6=None` row on absent or malformed strings (`"id1, bad"`, `"id1,"`, `"id1, id1"`). For list/tuple inputs, fail closed whenever `malformed_tokens` is non-empty while preserving `seen_raws` deduplication for legacy valid-only repeated-bullet/YAML-flow-list inputs. | Split every comma-bearing string unconditionally (rejected: leaks malformed declarations into `artifact_meta.query(from_backlog_ids=...)` and `build_graduation_reverse_index`); reject repeated list elements unconditionally in `read_text` (rejected: breaks `tests/test_artifact_meta_legacy.py::test_read_text_loose_lineage_dedup_fences_h2_bounding_and_yaml_flow_list`). | `agent_workflows/artifact_meta.py::_project_lineage_rows:1796-1827`; `tests/test_artifact_meta_legacy.py:1581-1665,1830-1873`; `34yew-cit60` `E-04` fail-closed zero-carrier requirement. | yes |
| D-2 | Should Order 01 (`34yew-cit60`) widen `scope_paths` to modify `runner_shared.py` and `production_checks.py` for `test_cross_reader_parity_matrix`, or scope multi-ID parity in `test_from_backlog_cardinality.py` to Order 01's modules until Order 02 (`54may-zog54`) lands? | Keep `runner_shared.py` and `production_checks.py` in Order 02 (`54may-zog54`), keep three-way parity in `test_from_backlog_cardinality.py` for single-ID, sentinel, and malformed inputs, and assert Order 01 multi-ID acceptance on `check_engine`, `releases`, and `artifact_meta`. | Pull `runner_shared.py` and `production_checks.py` into Order 01 (rejected: violates Set `multifrombk`'s disjoint scope partition and exceeds `IPD-Z603`'s 8-file right-sizing bound). | `tests/test_from_backlog_cardinality.py:78-169`; `.aw/records/meta/54may-zog54.jsonl` (`scope_paths` owns `production_checks.py` and `runner_shared.py`). | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `complex`
