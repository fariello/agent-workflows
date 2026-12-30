---
subject: 79xen-quc97
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79xen-quc97.jsonl; use aw show 79xen-quc97; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 79xen-quc97

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff7-03-79xen-quc97-fast-path-research-archive-apply-moves-and-resolve-one-resea.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 64 checked. Five findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `MEDIUM`, `PR-005` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-04`, `## Proposed changes` item 4, `## Required tests / validation`, `V-02` | Required running nonexistent `tests/test_research_cmd.py` | Replaced `tests/test_research_cmd.py` with existing `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, and `tests/test_research_descriptive_safety.py` | Fixed broken validation command (`PR-001`) |
| `E-01` item 3, `## Project conventions discovered`, `## Proposed changes` item 1 & Mermaid diagram | Permitted `(or allow_name_invalid=True)` in the O(1) fast path of `_resolve_one_research` without `research_root.is_dir()`, `cand_path.name != "README.md"`, or `_log_backed_research_state` metadata checks | Added `research_root.is_dir()` and `cand_path.name != "README.md"` guards and routed `parsed is None` (including `allow_name_invalid=True`) to `_resolve_research_for_mutation` so `_log_backed_research_state` remains the sole validator for name-invalid files | Closed validation bypass and aligned with `plan_transition` (`PR-002`) |
| `E-01` item 2, `## Proposed changes` item 1 & Mermaid diagram | Accepted replayed `st` in `apply_moves` without verifying `st.path` resolves to `m.old_path.resolve()` | Added `scan_repo = artifact_meta._scan_repo_root(meta_ctx, meta_records)` and `artifact_meta.source_path(st.path, meta_records, scan_repo).resolve() == m.old_path.resolve()` check, reusing `meta_id6` once per move | Preserved exact parity with `states.get(m.old_path.resolve())` (`PR-003`) |
| `E-02` item 1, `E-03` item 1(b), `V-02` | Omitted non-empty `fields` and `backlog.PRIORITIES` contracts in `_resolve_set_*_target` and omitted `run_set_priority` preview vs apply parity test | Made both helper validation contracts explicit and added `run_set_priority` preview vs apply parity to `E-03` and `V-02`; broke dense `E-01` sub-steps into bulleted clauses | Closed `run_set_priority` test coverage gap and improved clarity (`PR-004`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: `apply_moves`, `_resolve_one_research`, `run_set_outcome`, and `run_set_priority` keep their public signatures, CLI flags, preview/apply output, exit codes, and `plan_set_outcome` / `plan_set_priority` contracts unchanged.
2. No: declared `scope_paths` (`agent_workflows/research_archive.py`, `agent_workflows/research_cmd.py`, `tests/test_synth_finalize.py`) touch none of the seven guarded security/isolation modules.
3. No: 4 `E-*` items across 4 task groups touching 2 closely coupled research-management modules and 1 test file.
4. Yes: `scope_paths` explicitly declares all 3 files in `.aw/records/meta/79xen-quc97.jsonl`.
5. Yes: an error in `apply_moves` status lookup or `_resolve_one_research` containment/validation could record inaccurate transition history or accept a malformed or mismatched research record across `repository`, `companion`, and `home` backends. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `79xen-quc97` (0 unresolved across 64 checked pre-edit), `.aw/records/meta/79xen-quc97.jsonl` (`from_backlog: 46fuz-mey44`, `item_dependencies: none`, 3 `scope_paths`), backlog `46fuz-mey44`, Set `testeff7` orchestrator `42tus-fij77`, `agent_workflows/research_archive.py` (`_log_backed_research_state`, `_resolve_research_for_mutation`, `_resolve_one_research`, `plan_transition`, `apply_moves`), `agent_workflows/research_cmd.py` (`_apply_research_meta_events`, `_outcome_update_fields`, `plan_set_outcome`, `run_set_outcome`, `_priority_events`, `plan_set_priority`, `run_set_priority`), `agent_workflows/research_index.py` (`_meta_context_for_research_root`, `_cached_research_states`), `agent_workflows/artifact_meta.py` (`replay`, `file_id6`, `source_path`), `agent_workflows/artifact_core.py::is_valid_artifact_id`, `tests/test_synth_finalize.py`, `tests/test_research_archive.py` (including `test_mv_refuses_non_research_unindexed_forged_duplicate_and_non_mv_verbs`), and existence of all cited test files.
- Found that `tests/test_research_cmd.py` does not exist (`PR-001`; real test files covering `research_cmd.py` are `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, and `tests/test_research_descriptive_safety.py`). Note: non-executed orchestrator `42tus-fij77` also cites `tests/test_research_cmd.py` under `Required tests / validation` for child `79xen-quc97` and should be reconciled when `42tus-fij77` is reviewed.
- Confirmed zero test files mock `plan_set_outcome`, `plan_set_priority`, `_resolve_research_for_mutation`, or `_cached_research_states`, and verified `artifact_meta.replay` enforces `fdict["type"] == artifact_type` (raising `ValueError` on non-research logs).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, live-artifact/test-count rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carrier (`57vex-wix23`, live pending), `## Approval and execution gate` (all 5 execution contract clauses present, non-stopping scope-fence wording, conditional runner/executor finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Repaired `E-04`, `## Required tests / validation`, and `V-02` so every validation command targets existing test files (`PR-001`), and added `run_set_priority` preview vs apply parity to `E-03` and `V-02` (`PR-004`).
- Confirmed runtime-demonstration reachability for `V-01`..`V-04`: `V-01` reaches `apply_moves` and `_resolve_one_research` (`E-01`), `V-02` reaches `run_set_outcome` and `run_set_priority` (`E-02`), `V-03` reaches before/after `--durations=0` timings and `git diff` on `tests/test_synth_finalize.py` (`E-01`, `E-03`), and `V-04` reaches `tools/mutation_probe.py::probe` targeting `agent_workflows/research_archive.py::apply_moves` (`--op raise`) and `agent_workflows/research_cmd.py::run_set_outcome` (`--op raise`) on committed `HEAD`.

### Step R3

- Checked: full security and privacy rubric (identity/authorization, trust boundaries, path containment, error/data minimization, privileged bypasses).
- Caught and fixed `PR-002`: `_resolve_one_research`'s O(1) fast path previously allowed `allow_name_invalid=True` without checking `cand_path.name != "README.md"` or `_log_backed_research_state` (`set`, `research_kind`, integer `order in 0..999`). Routing `parsed is None` to `_resolve_research_for_mutation` preserves the full containment and metadata-validation boundary.
- Verified `apply_moves` pre-validation (path containment, no destination collision, `R.OUTCOMES`, `attention_contract.refuse_unsafe_descriptive` on `--consumed-by`) remains intact before the first `artifact_meta.append` write, and `run_set_outcome` preserves `_refuse_unsafe_descriptive` before any metadata write.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (4 `E-*` items across 4 groups, 1 focused concern and 1 file per item), and `## Spec / documentation sync` (`N/A`, truthful).
- Caught and fixed `PR-003`: adding `artifact_meta.source_path(st.path, meta_records, scan_repo).resolve() == m.old_path.resolve()` in `apply_moves` guarantees exact parity with `states.get(m.old_path.resolve())` across `repository`, `companion`, `home`, and legacy `@repo/` layouts.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all five findings (`PR-001` through `PR-005`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), deferred allowlist pruning carries valid live pending carrier `57vex-wix23`, all five findings are `FIXED` in place at `Low` Remediation Risk, and decision `D-1` is recorded below as `Reversible: yes`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R1/References & R2/Executability | `.aw/records/plans/pending/20261229-testeff7-03-79xen-quc97-fast-path-research-archive-apply-moves-and-resolve-one-resea.ipd.md` `E-04`, `## Required tests / validation`, `V-02`; `tests/` directory | `E-04`, `## Required tests / validation`, and `V-02` require running `tests/test_research_cmd.py`, which does not exist in the repository, causing `V-02` to fail immediately on pytest collection. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_research_cmd.py` across `E-04`, `## Proposed changes`, `## Required tests / validation`, and `V-02` with the existing test suites `tests/test_research_cmd_create.py`, `tests/test_research_priority.py`, and `tests/test_research_descriptive_safety.py`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R3/Security & R4/Correctness | `agent_workflows/research_archive.py::_log_backed_research_state` (L167-231), `_resolve_research_for_mutation` (L234-272), `plan_transition` (L358-395); `tests/test_research_archive.py::NameInvalidRepairTests.test_mv_refuses_non_research_unindexed_forged_duplicate_and_non_mv_verbs` (L1745-1825) | `E-01` item 3 allowed `_resolve_one_research`'s O(1) fast path to return `(cand_path, None)` when `allow_name_invalid=True` without checking `research_root.is_dir()`, `cand_path.name != "README.md"`, or `_log_backed_research_state` (`set`, `research_kind`, and integer `order in 0..999`), bypassing validation for malformed log-backed research files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `research_root.is_dir()` and `cand_path.name != "README.md"` guards in `E-01` item 3 and required `R.parse_name(cand_path.name)` to succeed with `parsed.id6 == selector` on the fast path, falling back to `_resolve_research_for_mutation` whenever `parsed is None` (including `allow_name_invalid=True`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R4/Correctness | `agent_workflows/research_archive.py::apply_moves` (L594-631); `agent_workflows/research_index.py::_cached_research_states` (L154-181) | `E-01` item 2 replayed `meta/<meta_id6>.jsonl` in `apply_moves` without verifying that `st.path` resolves via `artifact_meta.source_path(st.path, meta_records, scan_repo)` to `m.old_path.resolve()`, unlike `states.get(m.old_path.resolve())`, risking a stale or mismatched log supplying the wrong `from` status instead of falling back to `artifact_meta.read_text(...)`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 2 and `## Proposed changes` (and diagram) to compute `scan_repo = artifact_meta._scan_repo_root(meta_ctx, meta_records)` and verify `isinstance(st.path, str) and bool(st.path)` and `artifact_meta.source_path(st.path, meta_records, scan_repo).resolve() == m.old_path.resolve()` before accepting the replayed status, computing `meta_id6` once per `Move`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2/Executability & R4/Testing | `agent_workflows/research_cmd.py::plan_set_outcome` (L978-1030), `plan_set_priority` (L1097-1133); `79xen-quc97` `E-02`, `E-03`, `V-02` | `E-02` item 1 omitted the explicit empty-`fields` (`"nothing to set"`) and `backlog.PRIORITIES` validation contracts of `_resolve_set_outcome_target` and `_resolve_set_priority_target`, and `E-03`/`V-02` tested `run_set_outcome` preview vs apply parity without testing `run_set_priority` preview vs apply parity despite `E-02` refactoring both verbs. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Made both helper validation contracts explicit in `E-02` item 1 and added `run_set_priority` preview vs apply parity coverage to `E-03` item 1(b), `## Proposed changes`, and `V-02`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | P/Proofread | `.aw/records/plans/pending/20261229-testeff7-03-79xen-quc97-fast-path-research-archive-apply-moves-and-resolve-one-resea.ipd.md` `E-01` items 2-3, `## Proposed changes` Mermaid diagram | Dense single-paragraph sub-steps in `E-01` items 2 and 3 packed 8+ sequential guard conditions into run-on sentences (Technical Writing Standard Requirements 2 and 9), and Mermaid diagram labels needed synchronization with the added valid-name and stored-path checks (Requirement 12(d)/(e)). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split `E-01` items 2 and 3 into ordered sub-bullets and synchronized the Mermaid diagram labels with the revised text. Recommendation strength: medium. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `_resolve_one_research`'s O(1) fast path handle `allow_name_invalid=True` when `R.parse_name(cand_path.name)` fails? | Fall back to `_resolve_research_for_mutation` whenever `R.parse_name(cand_path.name)` returns `None`, keeping the O(1) fast path for valid-named files only. | Duplicate `_log_backed_research_state`'s `set`/`research_kind`/`order` checks inside `_resolve_one_research`'s fast path (duplicates validation logic for a rare repair path) or skip validation (security/correctness regression). | `agent_workflows/research_archive.py::_log_backed_research_state`, `agent_workflows/research_archive.py::_resolve_research_for_mutation`, `agent_workflows/research_archive.py::plan_transition`, and `tests/test_research_archive.py::NameInvalidRepairTests.test_mv_refuses_non_research_unindexed_forged_duplicate_and_non_mv_verbs`. | yes |
