---
subject: 95zup-sag59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/95zup-sag59.jsonl; use `aw show 95zup-sag59`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 95zup-sag59

## Subject-Path

.aw/records/plans/pending/20261209-fixstaleshadow-01-95zup-sag59-prefer-external-records-dir-with-strict-containment-in-selec.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited source modules, helper functions, callers, backlog records, and test suites (`agent_workflows/selectors.py`, `agent_workflows/attention.py`, `tests/test_companion_doctor_and_carriers.py`, `tests/test_normalized_selectors.py`, `tests/support.py`, and backlog `40yot-rac28`) were verified directly from repository files. Two `LOW` findings (`PR-001` and `PR-002`, both `Low` Remediation Risk) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Called graduated backlog item `40yot-rac28` "open backlog item `40yot-rac28`" | States "graduated backlog item `40yot-rac28`" | Check P factual accuracy (`PR-001`) |
| `## Proposed changes` items 2.1 and 2.3 | Left `_write_plan`'s target argument implicit and listed a single-level `".aw/records/../outside_secret.txt"` example alongside `os.path.relpath` | Specifies `_write_plan(target, "pending", ...)` inside `with _patched_env(env):` and computes `trav_rel` via `os.path.relpath(outside_file, records_root)` so it targets `outside_file` across both companion and nested `AW_HOME` depths | Ensure test fixture accuracy across both external backends (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/95zup-sag59.jsonl` (`plan_role: child`, `order: 1`, `set: fixstaleshadow`, `from_backlog: 40yot-rac28`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, `priority: low`, 2 `scope_paths`), plan file (3 `E-*` items across 3 task groups, 3 `V-*` items, 3 resolved non-blocking open questions).

1. Yes - changes logical `.aw/records/...` path resolution and containment semantics in `agent_workflows/selectors.py::_resolve_physical_path`, `batched_artifact_timestamps`, `filter_records`, and `selector_records` across companion, `AW_HOME`, and in-repo layouts.
2. Yes - enforces path-containment boundaries against parent-traversal (`..`) and symlink escapes out of `records_dir` on logical `.aw/records/...` paths, preventing external timestamp or metadata exposure.
3. No - focused 3-item bug-fix plan across 3 task groups and 2 files (`agent_workflows/selectors.py`, `tests/test_companion_doctor_and_carriers.py`).
4. Yes - `scope_paths` in `.aw/records/meta/95zup-sag59.jsonl` explicitly lists `agent_workflows/selectors.py` and `tests/test_companion_doctor_and_carriers.py`.
5. Yes - `selectors.py` backs `aw attention`, `aw find`, `aw archive`, and `selector_records`; mistakes in in-repo fallback, non-logical relative paths, or `ValueError` handling could break timestamp filtering or raise unhandled exceptions on synthetic paths.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/selectors.py` (`_resolve_physical_path`, `batched_artifact_timestamps`, `selector_records`, `filter_records`, and `git grep -n "_resolve_physical_path"` confirming only two callers exist), `agent_workflows/attention.py::resolve_logical_record_path`, backlog `.aw/records/backlog/graduated/20261204-fixstaleshadow-01-40yot-rac28-selectors-resolve-physical-path-prefers-stale-loca.backlog.md`, `tests/test_companion_doctor_and_carriers.py` (`TestExternalRecordsCliAttentionAndCheckEngine`, `_provision_backend`, `_provision_lightweight_companion_repo`, `_provision_lightweight_home_repo`, `_patched_env`, `_write_plan`), `tests/support.py::git`, and all five test files named in `## Required tests / validation` (`tests/test_companion_doctor_and_carriers.py`, `tests/test_normalized_selectors.py`, `tests/test_attention.py`, `tests/test_companion_containment_and_storage.py`, `tests/test_selector_type_containment.py`, plus confirming `tests/test_selectors.py` does not exist). Found one stale backlog status label (`PR-001`); all other symbols, callers, and file paths verified accurately.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-03` to `V-01`..`V-03`), `scope_paths` completeness (`agent_workflows/selectors.py`, `tests/test_companion_doctor_and_carriers.py`), `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, zero hardcoded live-artifact counts or frozen collected test counts, reachability of every behavioral assertion in `E-02` across both `"companion"` and `"home"` backends (including verifying `_write_plan(target, ...)` writes to `records_root` under `_patched_env(env)` and `support.git` accepts `env=` for custom commit dates), absence of disguised human preconditions (`IPD-Q502`), and complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence, pasted-output honesty rule, path-scoped `aw commit` without push, and conditional runner/standalone lifecycle finalization). Tightened `## Proposed changes` items 2.1 and 2.3 (`PR-002`) so `trav_rel` reliably targets `outside_file` at nested `AW_HOME` depth.

### Step R3

- Checked: strict containment on logical `.aw/records` and `.aw/records/...` paths via `rec_res = records_dir.resolve()`, `alt_res = (rec_res / tail).resolve()`, and `alt_res.is_relative_to(rec_res)`, refusing parent-traversal (`..`), leading-slash `tail`, and symlinks (including dangling symlinks) pointing outside `rec_res` with `ValueError` and never falling back to `repo_root / rel`; `batched_artifact_timestamps` catching `ValueError` to skip escaping paths without running git or `stat()` outside `records_dir`; `selector_records` catching `ValueError` as `phys_p = None` and gating both `cached_by_tree` and `_read_header` on `phys_p is not None` so escaping paths never read disk content outside `records_root`; and non-logical relative fallback (`alt2_res`) also checking `alt2_res.is_relative_to(rec_res)`. No secrets, privilege escalations, or egress paths are introduced.

### Step R4

- Checked: correctness and parity with `attention.py::resolve_logical_record_path` (slash and `./` normalization, `is_relative_to` containment, external-root non-shadowing for git-history-only companion records and missing `AW_HOME` records, in-repo fallback when `rec_res` is inside `repo_root.resolve()`, and macOS/symlinked-root consistency via `.resolve()` on both `rec_res` and `repo_root`); architecture and scope (all callers of `_resolve_physical_path` updated, `attention.py` appropriately left untouched per `OQ-03`); anti-regression and behavioral testing per `GUIDING_PRINCIPLES.md` P16 (zero source-inspection assertions, real companion and `AW_HOME` fixtures plus in-repo containment, bare `python3 -m pytest` invocation); right-sizing (3 focused E-items); Technical Writing Standard Requirement 12 (Mermaid `flowchart TD` accurately mirrors every branch of `_resolve_physical_path`); and `## Spec / documentation sync` (`N/A`, accurately substantiated).

### Step S5

- Checked: `OQ-01`, `OQ-02`, and `OQ-03` are all `- Blocking: no`, `- Status: resolved`, `- Owner: plan author`, reversible (`yes`), and backed by verified repository evidence (`agent_workflows/attention.py::resolve_logical_record_path`, `agent_workflows/selectors.py::_resolve_physical_path` / `batched_artifact_timestamps` / `selector_records`, and backlog `40yot-rac28`). Both findings (`PR-001`, `PR-002`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | LOW | IN-SCOPE | Check P / R1 Factual Accuracy | `.aw/records/backlog/graduated/20261204-fixstaleshadow-01-40yot-rac28-selectors-resolve-physical-path-prefers-stale-loca.backlog.md:3`, `.aw/records/plans/pending/20261209-fixstaleshadow-01-95zup-sag59-prefer-external-records-dir-with-strict-containment-in-selec.ipd.md:12` | `## Goal` described backlog item `40yot-rac28` as "open backlog item `40yot-rac28`", whereas `40yot-rac28` is already `status: graduated` under `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "graduated backlog item `40yot-rac28`" (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check R2 / R4 Test Fixture Precision | `tests/test_companion_doctor_and_carriers.py::_write_plan:247-263`, `tests/test_companion_doctor_and_carriers.py::_provision_lightweight_home_repo:1018-1058`, `.aw/records/plans/pending/20261209-fixstaleshadow-01-95zup-sag59-prefer-external-records-dir-with-strict-containment-in-selec.ipd.md:159,173` | `## Proposed changes` item 2.1 did not explicitly state passing `target` (not `records_root`) to `_write_plan` inside `with _patched_env(env):`, and item 2.3 gave a single-level `".aw/records/../outside_secret.txt"` example that does not reach `outside_file` under the multi-level `AW_HOME` `records_root` path when verifying `selector_records` refuses to read `outside_file`'s metadata. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `_write_plan(target, "pending", ...)` inside `with _patched_env(env):` in item 2.1 and specified computing `trav_rel` via `os.path.relpath(outside_file, records_root)` prefixed with `".aw/records/"` in item 2.3 so `trav_rel` targets `outside_file` directly on both `"companion"` and `"home"` backends (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (3 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 95zup-sag59 --by-human`)
