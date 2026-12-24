---
subject: 91xuc-mud68
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/91xuc-mud68.jsonl; use `aw show 91xuc-mud68`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 91xuc-mud68

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `Project conventions discovered (Step 0)` | Cited `tests/test_ipd_lint.py::_meta_context_and_state_map` | Corrected citation to `agent_workflows/ipd_lint.py::_meta_context_and_state_map` | Fixes unresolved citation reported by `aw check citations` (`PR-001`) |
| `E-01(1,2,3)` | Guarded per-line anchor calls and non-block `iter_artifact_ids_in_text` with bare `":" in line`, did not restrict `_ANY_COLON_DIGIT_RE` to same-line horizontal whitespace, and left empty-`spec_cache` and single-line docstring guards looser than needed | Pinned `_ANY_COLON_DIGIT_RE` to `` r":(?:`|[^\S\r\n]*)\d" ``, guarded per-line anchor calls (and `iter_artifact_ids_in_text` on non-block lines and single-line docstrings) with `":" in line and _ANY_COLON_DIGIT_RE.search(line)`, and simplified the empty-`spec_cache` file guard to `"spec" not in raw_text.lower()` | Eliminates unnecessary `for id6 in known_specs` and `iter_artifact_ids_in_text` scans on Python `def`/`if`/`class`/annotation lines while preserving exact anchor and block-propagation semantics (`PR-002`) |
| `E-02(2)`, `E-03(1,3)` | Cached `_get_prepare_only_options` without specifying deep-copy isolation, split `text.splitlines()` eagerly in `_legacy_entries_from_text`, and cached `_meta_context_and_state_map` by raw path without checking `repo_root.is_absolute()` | Required returning `copy.deepcopy` in `_get_prepare_only_options`, lazily splitting `text.splitlines()` inside `if raw_oqs:`, and gating raw-path cache lookup on `repo_root.is_absolute()` with backfill on resolved-key hits | Prevents shared mutable dict bugs in test cache and stale relative-path hits across `os.chdir()` inside `scan_once()` (`PR-003`) |
| `E-04`, `Required tests / validation`, `V-02`, `V-04` | Hardcoded `(6 passed before and after)` in `V-02` and omitted bare `python3 -m pytest` core merge gate in `E-04`/`V-04` | Rewrote `V-02` to require `passed after >= passed before` (noting `6` as authoring-time context) and added bare `python3 -m pytest` (with pasted `N passed` summary line) to `E-04`, `Required tests / validation`, and `V-04` | Satisfies the live-artifact/test-count re-derivation rule in `steps/r2-executability.md` and the core merge gate contract (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 91xuc-mud68 --format json`, `.aw/records/meta/91xuc-mud68.jsonl`, `.aw/records/plans/pending/20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md`, backlog `93tuh-kah85`, and Set `testeff4` orchestrator `98dur-rev21` (4 `E-*` items, 3 task groups, 5 `scope_paths`: `agent_workflows/spec_citations.py`, `agent_workflows/open_questions.py`, `agent_workflows/ipd_lint.py`, `tests/test_runfresh_end_to_end.py`, `tests/test_ipd_lint.py`; `from_backlog: 93tuh-kah85`, no `.spec.md` edits).

1. Yes: adds an optional keyword parameter `parsed_open_questions` to `open_questions.unified_open_questions` and optimizes shared production detectors (`spec_citations.stale_spec_anchors`, `ipd_lint._lint_file_impl`, `ipd_lint._meta_context_and_state_map`) used by `aw oc run`, `aw agy run`, `aw checkup`, and `aw ipd lint`.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: four focused execution items across three cohesive performance hot-path modules and two target test suites.
4. Yes: all five target files are explicitly declared in `scope_paths`.
5. Yes (bounded): an unsound fast-path guard in `spec_citations.stale_spec_anchors` or cache key in `ipd_lint._meta_context_and_state_map` could silently drop stale spec-anchor findings or return stale metadata states during linting.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md` (caught 1 unresolved citation `tests/test_ipd_lint.py::_meta_context_and_state_map`, fixed in `PR-001`), backlog `93tuh-kah85`, orchestrator `98dur-rev21`, `agent_workflows/spec_citations.py` (`stale_spec_anchors`, `_find_anchors_on_line`, `_find_unattributed_anchors_on_line`, `_evaluate_citation`), `agent_workflows/open_questions.py` (`unified_open_questions`, `_legacy_entries_from_text`, `parse_legacy_open_questions`), `agent_workflows/ipd_lint.py` (`_meta_context_and_state_map`, `parse`, `_lint_file_impl`), `tests/test_runfresh_end_to_end.py` (`_get_runfresh_base_template`, `_get_prepare_only_options`, `RunfreshEndToEndTests`), `tests/test_ipd_lint.py` (verified all cited test classes and methods exist), `tests/support.py::register_process_tempdir`, `agent_workflows/runner_shared.py::restart_decision`, `agent_workflows/runners/oc.py` (`"opencode"` option key), `agent_workflows/runners/agy.py` (`"agy_executable"` option key), and `tools/mutation_probe.py --help` (verified CLI syntax and `--op` values).
- Confirmed `ipd_lint.parse` populates `doc.open_questions` purely from `text` (independent of `state` and `path`), confirming `parsed_open_questions=doc.open_questions` is behaviorally identical to re-parsing `text`.
- Confirmed all three mutation probe targets (`spec_citations.py::stale_spec_anchors --op return-none`, `runner_shared.py::restart_decision --op raise`, and `open_questions.py::unified_open_questions --op return-none`) exist and are not swallowed by `_lint_file_impl`'s `except Exception: pass` block.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), post-edit `aw ipd lint --phase review-finalize --agent` and `aw check citations`, 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-04`/`V-04`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carrier (`- Carrier: 22gij-qiv38`, live pending sibling), `## Approval and execution gate` (all five execution-contract clauses present, including declarative scope fence, pasted runner output, path-scoped `aw commit 91xuc-mud68`, never-push, and conditional runner/executor `aw ipd finalize` ownership), and runtime-demonstration reachability.
- Found and fixed `PR-004` (rewrote `V-02` to use `after >= before` re-derivation instead of hardcoding `6`, and added bare `python3 -m pytest` core merge gate to `E-04` and `V-04`).

### Step R3

- Checked: Security and privacy posture against `steps/r3-security.md` (full form).
- All changes are pure read-only performance optimizations and test-fixture caching inside isolated temporary directories; real subprocess `os.execv` restart and `assert_child_tool_identity` pinning checks in `tests/test_runfresh_end_to_end.py` remain untouched; no secrets, privilege bypasses, or weakenings of lint/citation/open-question gates are introduced. Zero security or privacy findings.

### Step R4

- Checked: Exactness of `spec_citations.py` fast-path guards (`PR-002`), relative-path cache key safety in `_meta_context_and_state_map` and deep-copy safety in `_get_prepare_only_options` (`PR-003`), behavioral-only testing (`GEMINI.md` Rule 6), right-sizing (4 focused E-items across 5 scope paths), and `## Spec / documentation sync` (`N/A`, verified accurate since no CLI flags, diagnostics, specs, or user docs change).

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, and `## Approval and execution gate`.
- Zero open questions, zero disguised human preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and all four findings (`PR-001` through `PR-004`) carry `Overall: Low` remediation risk and were fixed in place.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 / Citation (`aw check citations`) | `.aw/records/plans/pending/20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md:58` (`tests/test_ipd_lint.py::_meta_context_and_state_map`); `agent_workflows/ipd_lint.py:775` (`_meta_context_and_state_map`) | Step 0 cited `tests/test_ipd_lint.py::_meta_context_and_state_map`, which does not exist in `tests/test_ipd_lint.py` (`aw check citations` reported 1 unresolved citation); the symbol lives in `agent_workflows/ipd_lint.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected the citation to `agent_workflows/ipd_lint.py::_meta_context_and_state_map` in Step 0 (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R4-A / Correctness and Performance (`spec_citations.py` Fast-Path Guard) | `agent_workflows/spec_citations.py:140-189` (`_find_anchors_on_line`, `_find_unattributed_anchors_on_line`); `agent_workflows/spec_citations.py:257-355` (`stale_spec_anchors`); `.aw/records/plans/pending/20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md:19-24` (`E-01`) | `E-01(3)` guarded per-line anchor calls and non-block `iter_artifact_ids_in_text` with bare `":" in line` (which matches ~30-40% of Python lines like `def`, `if`, `class`, and type annotations even when no `:digits` anchor is present), left `_ANY_COLON_DIGIT_RE` whitespace unbounded across newlines, and left single-line docstrings and the empty-`spec_cache` file guard looser than necessary. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Tightened `E-01` to pin `_ANY_COLON_DIGIT_RE` to `` r":(?:`|[^\S\r\n]*)\d" ``, guard per-line anchor calls (and `iter_artifact_ids_in_text` on non-block code lines and single-line docstrings) with `":" in line and _ANY_COLON_DIGIT_RE.search(line)` while preserving multi-line docstring/comment context propagation, and simplify the empty-`spec_cache` file guard to `"spec" not in raw_text.lower()` (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R4-A / Correctness (Cache Key and Mutable Return Safety) | `agent_workflows/ipd_lint.py:775-850` (`_meta_context_and_state_map`); `agent_workflows/open_questions.py:698-715` (`_legacy_entries_from_text`); `tests/test_runfresh_end_to_end.py:690-730` (`_get_prepare_only_options`) | Caching `_meta_context_and_state_map` by raw `os.fspath(repo_root)` without checking `repo_root.is_absolute()` risks stale hits if a relative path is queried across `os.chdir()` inside `scan_once()`; `_get_prepare_only_options` caching needs `copy.deepcopy` before mutating `opencode`/`agy_executable`; and `_legacy_entries_from_text` splits lines eagerly even when `raw_oqs` is empty. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Required `repo_root.is_absolute()` gating and resolved-hit backfill in `E-03(3)`, lazy `text.splitlines()` inside `if raw_oqs:` in `E-03(1)`, and returning `copy.deepcopy` in `E-02(2)` (recommendation strength: strong). |
| PR-004 | LOW | IN-SCOPE | R2 / Verification (`V-02` Re-Derivation and Core Merge Gate) | `.aw/records/plans/pending/20261224-testeff4-01-91xuc-mud68-optimize-spec-citations-stale-spec-anchors-open-questions-do.ipd.md:48-52, 114-129` (`E-04`, `V-02`, `V-04`); `.aw/system/workflows/plan-review/steps/r2-executability.md`; `AGENTS.md` | `V-02` hardcoded `(6 passed before and after)` instead of re-deriving `after >= before` at execution time, and `E-04`/`V-04` omitted the repository's bare `python3 -m pytest` core merge gate. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-02` to require `after >= before` (noting `6` as authoring-time context) and added bare `python3 -m pytest` (`N passed` summary line) to `E-04`, `Required tests / validation`, and `V-04` (recommendation strength: strong). |
