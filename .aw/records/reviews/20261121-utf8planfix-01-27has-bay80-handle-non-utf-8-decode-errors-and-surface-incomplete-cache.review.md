---
subject: 27has-bay80
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/27has-bay80.jsonl; use aw show 27has-bay80; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 27has-bay80

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261124T195133Z-1320375`). The target plan `.aw/records/plans/pending/20261121-utf8planfix-01-27has-bay80-handle-non-utf-8-decode-errors-and-surface-incomplete-cache.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0) with two `IPD-C802` info advisories (em dashes in the runtime-demonstration reachability rule). The review read backlog item `94hop-mip62`, executed plans `87muw-vax54`, `44juc-vuk51`, and `62qup-paq20`, `agent_workflows/cli.py` (`_FindTypeResult`, `_find_type_records`, `find_selector_match_facts`, `_run_find_impl`, `_run_search`), `agent_workflows/artifact_meta.py` (`_load_sources`, `query`, `SUPPORTED_TYPES`), `agent_workflows/selectors.py` (`_META_TYPE_FOR_RECORD`), `agent_workflows/plans.py` (`scan`), `agent_workflows/renderers.py`, `agent_workflows/agent_schema.py`, `agent_workflows/result_types.py`, `agent_workflows/run_analytics_cli.py`, `agent_workflows/attention.py`, `docs/cli-output-contract.md`, `conftest.py`, `tests/test_find_single_read.py`, `tests/test_readers_cache_parity.py`, and `tests/test_cli_quality_gates.py`. It reproduced both defects with throwaway scripts under `/tmp/opencode/`.

### Step T

1. No; `aw find` keeps its flags, exit codes, and record kinds. The `--agent` summary gains `outcome: "partial"` / `complete: false` on a withheld record, which existing contract values already cover.
2. No; `aw find` is read-only.
3. Moderate; `5` E-items in `1` task group across `1` production module and `2` test modules.
4. Yes; `- Scope-Paths:` lists every file the plan edits.
5. Moderate; `_find_type_records` serves every `aw find` type, and the single-open guarantees in `tests/test_find_single_read.py` constrain how the fallback read may be restructured.

AW-TIER: standard

### Step R1

- Measured defect 1: in the `tests/test_readers_cache_parity.py::_build_corpus_repo` corpus with the plan overwritten by non-UTF-8 bytes, `aw find plans --agent`, `aw find plans pln001 --agent`, and `aw find --agent` raise `UnicodeDecodeError` from the plans-branch fallback `p.read_text`. `aw find specs --agent` is unaffected.
- Measured defect 2: with a valid plan and a corrupt `meta/pln001.jsonl`, `artifact_meta.query().incomplete == ['pln001']`, yet `aw find plans --agent` exits `0` and emits the `pln001` row with `"status":"pending"` under a `clean`, `complete: true` summary. F-05 said `"draft"` (`PR-005`).
- Measured the `artifacts` rows: a corrupt log stores `('pln001', None, 'meta/pln001.jsonl', 0)`, and a non-UTF-8 markdown file stores `('pln001', 'ipd', 'plans/pending/...ipd.md', 0)`. F-03 said a NULL type was why `incomplete` is unscoped; the type is only NULL for the log case, and `query(type="spec")` still returned `['pln001']` (`PR-004`).
- Measured a log-only corrupt `meta/zzz999.jsonl`: `incomplete == ['zzz999']`, `aw find --agent` reports `clean`, and `aw find zzz999 --agent` refuses with exit `2`, confirming F-04.
- Measured `chmod 0` on a plan: `aw find plans --agent` and `aw find specs --agent` raise `PermissionError` from `artifact_meta._load_sources` -> `read_bytes()`, which `test_f_unreadable_matched_plan_raises_permission_error` (IPD `62qup-paq20`) pins. The plan preserved this but did not record it as a deliberate deferral (`PR-009`).
- Checked `selectors._META_TYPE_FOR_RECORD`: 7 entries; `roadmap` is in `artifact_meta.SUPPORTED_TYPES` but not mapped, so `roadmaps` queries all types. The plan said "eight `artifact_meta`-backed types" (`PR-006`).
- Checked `docs/cli-output-contract.md`: Section 12 is "Path Discovery and Resolution vs. Verification Receipts" and names no `find.*` rule; `find.id6-collision` appears in no doc (`PR-007`).

### Step R2

- Checked: E/V bijection (`5/5`), dependency order, `- Item-Dependencies: none` (correct for a lone Order 01 child with no orchestrator in Set `94hop-mip62`), V-item evidence demands, and the gate.
- Found E-05/V-05 demanding that `aw check all --agent` pass; on this tree it already returns `outcome findings`, exit `1`, `{"error":12,"warning":4,"info":68}` (`PR-002`).
- Found the core-tier budget unaddressed: both target modules carry `pytestmark = pytest.mark.core`, and `conftest.py::pytest_sessionfinish` enforces a 30-second wall budget (`PR-010`).
- Found the Deferred row declining the `aw search` / `aw ipd board` siblings with `Carrier-Declined` and naming a nonexistent `plans.read_status`. Both crash with `UnicodeDecodeError` (measured: `_run_search` and `plans.scan`), which makes them live bugs that must carry a release gate (`PR-008`).

### Step R3

- Checked: `aw find` is read-only. New diagnostics carry repository paths and must pass through `agent_schema.normalize_repo_path` and `redact_home_paths`, which the plan's conventions already require. `aw sanitize --agent` on the unmodified tree: `clean`, 0 findings.

### Step R4

- Found the `--agent` summary would still report `outcome: "clean"`, `complete: true` while withholding a matched record. `docs/cli-output-contract.md` "Anti-Greenwashing Invariant" forbids a positive outcome for partial work, and `render_stream` sets `complete` only from `--limit` truncation (`PR-001`).
- Found the shared fallback helper unspecified for the `research` branch: it must keep the `st.id_derived` skip and open each file once, or `test_b_find_research_single_read_non_matched` and `test_e_unparseable_research_doc_produces_no_rows` break (`PR-003`).
- Found a double-report risk: a non-UTF-8 markdown file with a filename `id6` also appears in `incomplete`, so without adding it to `handled_incomplete_ids` E-03 would report it again as log-only (`PR-004`).

### Step R7

- Checked: no other pending plan names `_find_type_records` or `_run_find_impl`. Sibling backlog `46jag-zon90` (`aw specs check <id6>` false `attention.unreadable`) is a different command and does not overlap.

### Step S5

- Checked: `## Open questions`. OQ-01 (exit code and diagnostic format) and OQ-02 (`selectors._cached_states_by_path`) are resolved from repository evidence. OQ-01's resolution was amended to add the partial outcome. No blocking question remains. The new Deferred rows carry `Carrier: 98yar-deg85` (filed at review) or a `Carrier-Declined` reason.

### Pass 2

- Re-checked the complete revised plan: front matter, `## Goal`, `E-01..E-05`, `## Project conventions discovered (Step 0)`, `## Findings` (F-01..F-07), `## Proposed changes` and both Mermaid diagrams, `## Deferred`, `## Scope check`, `## Required tests / validation`, `## Spec / documentation sync`, `## Open questions`, `V-01..V-05`, and `## Approval and execution gate`.
- Replaced the two em dashes that raised `IPD-C802`.
- `aw ipd lint --agent` returned `clean` with no diagnostics after edits.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | UNDER-SCOPE | R4 / Greenwash on withheld rows | docs/cli-output-contract.md "Anti-Greenwashing Invariant" and Section 5 `runs query` `partial` example; agent_workflows/renderers.py `render_stream` (`complete = True` unless `--limit` truncates); agent_workflows/cli.py `_run_find_impl` `outcome="clean"` | The plan withheld unreadable and incomplete records but left the `--agent` summary at `outcome: "clean"`, `complete: true`, and `--json` at `status="clean"`, which reports a partial answer as complete. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-07 added; E-01 tests assert `complete: false`, `outcome: "partial"`, exit `0`; E-03 renders the summary with `render_summary(..., complete=False, outcome="partial")` on the withheld path (the `run_analytics_cli.py::_emit_query_agent` pattern) and uses `CommandResult(status="partial", complete=False)`; output with no withheld record stays byte-identical; OQ-01 amended; V-03 demands the observed summary line. |
| PR-002 | MEDIUM | IN-SCOPE | R2 / Unreachable gate | `aw check all --agent` on the unmodified tree: `outcome findings`, `exit 1`, `{"error":12,"warning":4,"info":68}` | E-05 demanded that `aw check all --agent` pass, which it cannot for reasons unrelated to this plan. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 saves a baseline to `/tmp/opencode/27has-bay80-check-all-before.jsonl`; E-05 and V-05 require no new `(rule, location)` pair; Required tests notes the baseline comparison. |
| PR-003 | MEDIUM | IN-SCOPE | R4 / Single-open regression | tests/test_find_single_read.py `test_b_find_research_single_read_non_matched`, `test_e_unparseable_research_doc_produces_no_rows`; agent_workflows/cli.py research branch `if st is None or st.id_derived: continue` | Routing the research branch through a shared fallback helper without constraints could reopen files or emit rows for `id_derived` templates. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 keeps the `st.id_derived` skip for cached records, calls the helper only when `st is None`, and requires at most one read; V-02 names both tests and demands the research hunk. |
| PR-004 | MEDIUM | IN-SCOPE | R1 / Incorrect cause and double report | `artifacts` rows measured: `('pln001', None, 'meta/pln001.jsonl', 0)` and `('pln001', 'ipd', 'plans/pending/...ipd.md', 0)`; `query(type="spec").incomplete == ['pln001']` | F-03 attributed the unscoped `incomplete` to a NULL type; the type is set for markdown failures. A non-UTF-8 markdown record also in `incomplete` would be reported twice. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-03 rewritten with the measured rows; E-02 records one `find.unreadable-record` and adds the `id6` to `handled_incomplete_ids`. |
| PR-005 | LOW | IN-SCOPE | R1 / Observed output | `aw find plans --agent` on the Case 2 corpus: `pln001` row with `"status":"pending"`; agent_workflows/cli.py `status = disp or canon_st` | F-05 and Proposed change 1 said the fallback prints `"draft"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | F-05, E-01, and Proposed change 1 now state the measured `"status":"pending"` row under a `clean` summary. |
| PR-006 | LOW | IN-SCOPE | R1 / Type count | agent_workflows/selectors.py `_META_TYPE_FOR_RECORD` (7 entries); agent_workflows/artifact_meta.py `SUPPORTED_TYPES` (8, including `roadmap`) | The plan said `incomplete_set` matching applies to "the eight `artifact_meta`-backed types"; only seven trees map, and `roadmaps`, `comms`, and `other` query all types. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Conventions and Proposed change 2 now say every type except `reviews`. |
| PR-007 | LOW | IN-SCOPE | R1 / Doc citation | docs/cli-output-contract.md Section 12 "Path Discovery and Resolution vs. Verification Receipts"; `grep -rn id6-collision docs/` (no match) | The doc-sync N/A claimed Section 12 governs `find` warning diagnostics. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Spec / documentation sync rewritten: Section 12 covers the stream and exit classification, the Anti-Greenwashing Invariant covers `partial`, and no doc lists `find.*` rules. |
| PR-008 | MEDIUM | IN-SCOPE | R2 / Live sibling bug declined | `aw search clean --agent` and `aw ipd board` on the Case 1 corpus raise `UnicodeDecodeError` in `cli.py::_run_search` and `plans.py::scan`; AGENTS.md "Every live bug gates the next release" | The Deferred row declined two measured crashes with `Carrier-Declined` and named `plans.read_status`, which does not exist. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Filed backlog `98yar-deg85` (`Work-Kind: bug`, `Blocks-Release: next`); the Deferred row now carries `Carrier: 98yar-deg85`; Scope, F-06, and Deferred name `plans.scan`. |
| PR-009 | LOW | IN-SCOPE | R1 / Unrecorded deferral | `chmod 0` plan: `aw find plans --agent` raises `PermissionError` from `artifact_meta._load_sources`; tests/test_find_single_read.py `test_f_unreadable_matched_plan_raises_permission_error` | The plan preserved the `PermissionError` crash without recording it as deferred. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Deferred row added with a `Carrier-Declined` reason (outside `94hop-mip62`; reversing `62qup-paq20`'s test needs its own decision); E-02 states the measured behavior. |
| PR-010 | LOW | IN-SCOPE | R2 / Core-tier budget | conftest.py `pytest_sessionfinish` (`AW_CORE_BUDGET_SECONDS`, default 30s); both target modules `pytestmark = pytest.mark.core`; 2-second slow-report threshold | New tests in the core tier could push it past its wall budget. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 requires small fixtures, in-process `_run_cli`, and each test under 2 seconds. |
| PR-011 | LOW | IN-SCOPE | Prose | `aw ipd lint --phase author --agent`: 2 `IPD-C802` | Two em dashes in the reachability rule. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with commas. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | What outcome does `aw find` report when it withholds a record? | `complete: false`, `outcome: "partial"`, exit `0`, with the diagnostics on the summary. | Keep `clean` with warnings as `87muw-vax54` does (rejected: `87muw-vax54` withholds no row, and a withheld row makes the answer partial); exit `1` (rejected: `exit_contract=(0, 2)`). | docs/cli-output-contract.md "Anti-Greenwashing Invariant" and the Section 5 `partial` example at exit `0`; `agent_schema.validate_agent_record` accepts it. | Yes |
| D-2 | How is `aw check all --agent` judged when it already fails? | Compare against a baseline saved before edits; require no new diagnostic. | Require exit 0 (rejected: unreachable); drop the check (rejected: loses regression detection). | `aw check all --agent` on the unmodified tree: exit 1, 12 errors. | Yes |
| D-3 | Should the `aw search` and `aw ipd board` crashes join this plan? | No; carry them in new backlog `98yar-deg85` with `Blocks-Release: next`. | Widen this plan to `plans.py` and `_run_search` (rejected: outside `94hop-mip62`, and two more surfaces exceed the right-sizing guidance). | Measured crashes; AGENTS.md live-bug release-gate rule. | Yes |
| D-4 | Should `PermissionError` on a `chmod 0` record be handled here? | No; record it as a declined deferral. | Catch it in `_find_type_records` (rejected: it raises inside `artifact_meta.query`, out of scope, and `62qup-paq20` pins it). | tests/test_find_single_read.py `test_f_unreadable_matched_plan_raises_permission_error`. | Yes |

## Round 2

This re-review ran at local HEAD `49076ed9b` (after the metadata-v2 cutover `5079765c0`, the introduction of the `db_first_v2` SQLite fast path in `agent_workflows/cli.py`, and the 2026-12-04 stale-review demotion of `27has-bay80` from `approved` to `to-review`) in an isolated review-sweep lane worktree. The target plan `.aw/records/plans/pending/20261121-utf8planfix-01-27has-bay80-handle-non-utf-8-decode-errors-and-surface-incomplete-cache.ipd.md` was committed and clean at turn start, so no pre-review snapshot commit was needed. Before edits, `aw ipd lint --phase author --agent` returned `clean` (exit 0, 0 findings).

The central result: both underlying defects still exist at HEAD `49076ed9b`, and the architecture of `27has-bay80` remains sound, but two post-Round-1 changes in the codebase made the Round 1 plan incomplete: (1) `agent_workflows/cli.py` gained a `db_first_v2` fast path (`_db_first_type_candidates`, `_resolve_find_selectors_db_first`, `_pre_resolved` short-circuit) that bypasses `_query_by_path` completely when `query_unindexed_record_files` returns `()`, so a log-only corrupt `meta/<id6>.jsonl` would still be silently missed and exit `2` on selector lookup unless `incomplete_ids` is also collected on the `db_first_v2` path (`PR-001`); (2) after metadata-v2, `tests/test_readers_cache_parity.py::_build_corpus_repo` creates `meta/pln001.jsonl`, so Case 1 (overwriting `plan_p` with non-UTF-8 bytes while `meta/pln001.jsonl` stays intact) no longer triggers `UnicodeDecodeError` in `aw find` (`PR-002`); and (3) `E-01`/`V-01` hardcoded `/tmp/opencode/...`, omitted the `db_first_v2` `_resolve_review_files_db_first` filter requirement for `reviews` non-UTF-8 tests, and passed `-v` without `-o addopts=""` (`PR-003`). All three findings were fixed in place.

AW-TIER: standard

### Step T

- Checked: the five tier questions in `steps/t-tier.md` against `aw show 27has-bay80 --history` and the plan body.

1. No: `aw find` keeps its flags, exit codes (`exit_contract=(0, 2)`), and record kinds; `outcome: "partial"` / `complete: false` uses existing `docs/cli-output-contract.md` values.
2. No: `aw find` is read-only.
3. Moderate: 5 E-items in 1 task group across 1 production module (`agent_workflows/cli.py`) and 2 test modules (`tests/test_readers_selectors_find.py`, `tests/test_readers_cache_parity.py`).
4. Yes: `scope_paths` in `.aw/records/meta/27has-bay80.jsonl` lists `agent_workflows/cli.py`, `tests/test_readers_selectors_find.py`, and `tests/test_readers_cache_parity.py`.
5. Moderate: `_find_type_records` and `_run_find_impl` serve every `aw find` type across both `db_first_v2` and fallback paths, and single-open tests in `tests/test_find_single_read.py` constrain fallback reads.

AW-TIER: standard

### Step R1

- Checked: `agent_workflows/cli.py::_FindTypeResult` (15937-15964), `_resolve_find_selectors_db_first` (16295-16525), `_db_first_type_candidates` (16528-16580), `_unindexed_record_types` (16582-16622), `_resolve_review_files_db_first` (16683-16799), `_find_type_records` (16826-17685), `_run_find_impl` (18113-18688); `agent_workflows/artifact_meta.py::query` (6281-6458) and `query_unindexed_record_files` (6964-6989); `agent_workflows/selectors.py::_cached_states_by_path` (1105-1122); `agent_workflows/renderers.py::AgentRenderer.render_summary` (274-315) and `render_stream` (318-345); `agent_workflows/run_analytics_cli.py::_emit_query_agent` (211-266); `tests/test_readers_cache_parity.py::_build_corpus_repo` (147-211) and `test_invalid_replacement_reported_not_omitted_or_stale` (611-670); `tests/test_find_single_read.py` (all 6 tests verified present, including `test_b`, `test_e`, `test_f`); all 10 cited test modules verified present; backlogs `94hop-mip62` (`graduated`) and `98yar-deg85` (`open`).
- Probed at HEAD `49076ed9b` in temporary directories:
  - Case 1 (non-UTF-8 `plan_p` with valid `meta/pln001.jsonl`): `query_unindexed_record_files == ()`, `query().incomplete == []`, `aw find plans --agent` exits `0` emitting `pln001` from SQLite without crashing (`PR-002`).
  - Case 2 (valid `plan_p` + corrupt `meta/pln001.jsonl`): `query_unindexed_record_files == ('plans/pending/20261101-cset-01-pln001-clean-plan.ipd.md',)`, `query().incomplete == ['pln001']`, `aw find plans --agent` exits `0` emitting unwarned `pln001` with `"status":"pending"`, `"set":"-"` under `clean`/`complete: true`.
  - Case 3 (log-only corrupt `meta/zzz999.jsonl`): `query_unindexed_record_files == ()` (keeping `db_first_v2 = True`), `query(id6s=()).incomplete == ['zzz999']`, `aw find --agent` emits `clean` with zero warning, and `aw find zzz999 --agent` exits `2` (`PR-001`).
  - Unindexed non-UTF-8 plan (`bad001`), unindexed non-UTF-8 spec (`bad002`), non-UTF-8 plan with corrupt `meta/pln001.jsonl`, and non-UTF-8 review with `--status open`: all raise unhandled `UnicodeDecodeError`. Unfiltered `aw find reviews --agent` uses `_resolve_review_files_db_first` and does not open the file (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths`, `item_dependencies`, runtime-demonstration reachability (`V-03` names `agent_workflows/cli.py::_run_find_impl` changed by `E-03`), `aw ipd finalize --actor --message --apply` flags (verified via `--help`), and execution contract in `## Approval and execution gate` (all required clauses present, including conditional runner/standalone finalize ownership and no hand-`git mv`).
- Fixed `PR-001` (HIGH), `PR-002` (HIGH), and `PR-003` (MEDIUM) in place across `Scope`, `E-01`..`E-03`, `Findings` (`F-01`..`F-05`), `Proposed changes`, and `V-01`..`V-03`.

### Step R3

- Checked (full form): `aw find` is read-only; no secrets, network calls, or writes are introduced. All diagnostic paths and text pass through `agent_schema.normalize_repo_path` / `artifact_core.repo_relative_posix` and `agent_schema.redact_home_paths`. Replacing hardcoded `/tmp/opencode/27has-bay80-check-all-before.jsonl` with `${TMPDIR:-/tmp}/27has-bay80-check-all-before.jsonl` (`PR-003`) keeps baseline capture host- and sandbox-portable.

### Step R4

- Checked: correctness across both `db_first_v2` and fallback paths (`artifact_meta.query(project_context=batch_ctx, id6s=())` verified to return `QueryResult([], incomplete)` in one SQLite query without row hydration inside `scan_once()`), anti-regression (`test_b_find_research_single_read_non_matched`, `test_e_unparseable_research_doc_produces_no_rows`, `test_f_unreadable_matched_plan_raises_permission_error`, and `find.id6-collision` byte-identity preserved), right-sizing (5 focused E-items and 3 work Scope-Paths), and `## Spec / documentation sync` (`N/A` verified truthful).

### Step S5

- Checked: `OQ-01` and `OQ-02` remain `Blocking: no`, `Status: resolved` and remain accurate after the `db_first_v2` updates. Deferred rows carry `Carrier: 98yar-deg85` (open) or valid `Carrier-Declined` reasons. Recorded reversible decision `D-1` in `### Decisions`. No human decision is required before approval.

### Step S6

- Checked: re-read the complete revised plan end to end. No `E-*`/`V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, every cross-reference is reconciled, and `aw ipd lint --phase review-finalize --agent` returned `clean` (exit 0, 0 findings).
- AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1 / R2 / R4 `db_first_v2` fast path skips `_query_by_path` | `agent_workflows/cli.py:16528-16580` `_db_first_type_candidates`, `16848-16937` `_find_type_records`, `18326-18378` `_run_find_impl`; probe at HEAD `49076ed9b` for log-only `meta/zzz999.jsonl`: `query_unindexed_record_files == ()`, `aw find --agent` emits `clean`, `aw find zzz999` exits `2` | Since Round 1, `cli.py` added a `db_first_v2` SQLite fast path that bypasses `_query_by_path` whenever `query_unindexed_record_files` returns `()`. A log-only corrupt `meta/<id6>.jsonl` leaves `query_unindexed_record_files` empty, so replacing only `_query_by_path` would leave `incomplete_ids` empty on every `db_first_v2` run and fail to surface log-only corrupt logs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Scope`, `E-02`, `E-03`, `F-01`, `F-03`, `F-04`, `Proposed changes`, `V-02`, and `V-03` to also collect `incomplete_ids` on the `db_first_v2` fast path (including seeding via `artifact_meta.query(project_context=batch_ctx, id6s=()).incomplete` inside `scan_once()`). Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R1 / R2 Metadata-v2 Case 1 fixture behavior | `tests/test_readers_cache_parity.py:147-211,611-670`; probe at HEAD `49076ed9b`: Case 1 `aw find plans --agent` exits `0` with `pln001` from SQLite (`incomplete == []`), while unindexed or corrupt-log non-UTF-8 files raise `UnicodeDecodeError` | After metadata-v2, `_build_corpus_repo` creates `meta/pln001.jsonl`. In Case 1 (non-UTF-8 `plan_p` with intact `meta/pln001.jsonl`), SQLite serves `pln001` without reading `plan_p` and does not crash; E-01's expectation that Case 1 fails with `UnicodeDecodeError` on unmodified HEAD would fail to reproduce the crash. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Scope`, `E-01`, `F-03`, `F-05`, `Proposed changes` item 1, and `V-01` to pin `UnicodeDecodeError` on unindexed or corrupt-log non-UTF-8 files (extending `test_invalid_replacement_reported_not_omitted_or_stale` on Case 2 and a Case 3 / unindexed non-UTF-8 plan). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 / R2 Portable baseline path, filtered `reviews` test, and pytest flags | `.aw/records/plans/pending/20261121-utf8planfix-01-27has-bay80-handle-non-utf-8-decode-errors-and-surface-incomplete-cache.ipd.md:28,166,171,176`; `agent_workflows/cli.py:16683-16799,17511-17531` `_resolve_review_files_db_first`; `AGENTS.md:307` | `E-01`/`V-01` hardcoded `/tmp/opencode/27has-bay80-check-all-before.jsonl` (host-specific path); unfiltered `aw find reviews` in `db_first_v2` mode uses `_resolve_review_files_db_first` without opening files (only filtered `reviews` hits `read_text`); and `V-01`..`V-03` passed `-v` without `-o addopts=""`, under which xdist `-n auto` hides per-test `PASSED` lines. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Changed baseline path to `${TMPDIR:-/tmp}/27has-bay80-check-all-before.jsonl`, specified filtered `reviews` (e.g. `--status`) for the non-UTF-8 review test in `E-01`/`F-02`/`Proposed changes`, and updated `V-01`..`V-03` to `python3 -m pytest -o addopts="" -v`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `incomplete_ids` be collected when `db_first_v2` is active in `_run_find_impl` / `_find_type_records`? | Collect `incomplete_ids` on the `db_first_v2` path and seed in `_run_find_impl` inside `with _batch_meta.scan_once():` via `_batch_meta.query(project_context=batch_ctx, id6s=()).incomplete` | Force `db_first_v2 = False` whenever any `valid = 0` row exists (rejected: slows every clean-file type back to directory walks even for one log-only orphan) or rely only on `_query_cache` (rejected: misses log-only corrupt logs completely) | `agent_workflows/artifact_meta.py:6281-6286` (`id6s=()` returns `QueryResult([], incomplete)` in one SQLite query without row hydration), verified by probe at HEAD `49076ed9b` | yes |

### Proofreading

Checked the complete revised plan against all 12 numbered requirements of `.aw/system/workflows/technical-writing/technical-writing.md`, including requirement 12 (both Mermaid diagrams in `## Proposed changes` remain consistent with the text).

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Scope` | Covered `_query_by_path` -> `_query_cache` only and assumed all non-UTF-8 files crash | Adds `db_first_v2` `incomplete_ids` collection and clarifies unindexed/corrupt-log non-UTF-8 and filtered `reviews` triggers | PR-001, PR-002, PR-003 |
| `E-01`, `V-01` | Expected Case 1 to crash with `UnicodeDecodeError`, hardcoded `/tmp/opencode/...`, and passed pytest `-v` without `-o addopts=""` | Pins Case 2 + unindexed/corrupt-log non-UTF-8 + filtered `reviews` + `db_first_v2` log-only corrupt logs; uses `${TMPDIR:-/tmp}/27has-bay80-check-all-before.jsonl` and `-o addopts="" -v` | PR-001, PR-002, PR-003 |
| `E-02`, `E-03`, `V-02`, `V-03` | Collected `incomplete_ids` only via `_query_cache`; passed `-v` without `-o addopts=""` | Also collects `incomplete_ids` on `db_first_v2` (and seeds via `_batch_meta.query(project_context=batch_ctx, id6s=()).incomplete` inside `scan_once()`); uses `-o addopts="" -v` | PR-001, PR-003 |
| `## Findings` (`F-01`..`F-05`), `## Proposed changes` | Described pre-`db_first_v2` / pre-metadata-v2 Case 1 behavior | Updated with HEAD `49076ed9b` measured `db_first_v2` and metadata-v2 facts | PR-001, PR-002, PR-003 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
