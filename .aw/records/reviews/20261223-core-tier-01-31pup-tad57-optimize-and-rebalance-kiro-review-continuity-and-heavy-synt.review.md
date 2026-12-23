---
subject: 31pup-tad57
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/31pup-tad57.jsonl; use `aw show 31pup-tad57`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 31pup-tad57

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`..`E-05`, `Required tests / validation`, `V-01`..`V-05` | Demanded exact authoring-time test counts (`6/7/16/14/7 passed`, `4/4/13/11/4 deselected`) and total pytest serial wall times under `1.2s`/`0.6s`/`0.7s`/`0.4s`/`0.4s` | Re-derive pre-edit test count at execution time (`post_edit_count >= pre_edit_count`, keeping authoring counts as prose context) and pass `--durations=0` to bound combined core test call durations (`< 1.2s`/`< 0.6s`/`< 0.7s`/`< 0.4s`/`< 0.4s`), recording total pytest wall time as context | Prevents unsatisfiable cold-startup wall-time failures (measured 0.60s-2.22s serial) and satisfies the re-derivation convention (`PR-001`, `PR-002`) |
| `E-02`..`E-05`, `Proposed changes` items 2-5, `V-02`..`V-05` | Omitted `with_commit=False, branch="main"`, cache-clearing `reset` callbacks in `E-04`/`E-05`, and lock-ignoring `shutil.copytree` in `E-03`/`E-04`/`E-05`; left raw `git init` in `E-03` | Standardized all four `synth` template helpers on `clone_template_git_repo(..., with_commit=False, branch="main")`, `register_process_tempdir(..., reset=...)`, and `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))` | Ensures a single clean fixture commit, inherits `commit.gpgsign=false`/`gc.auto=0`/`maintenance.auto=false`, and prevents transient git lock copy failures (`PR-004`) |
| `E-05`, `Required tests / validation`, `V-05` | `E-05` omitted `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`; `V-05` omitted confirming `tests/test_synth_state.py::_init_repo` helper use; tempdir hygiene relied only on `test_process_tempdir_registry_cleans_and_resets_templates` | Aligned `E-05` with `V-05` on `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (with host CPU/load), added `git diff` confirmation of `tests/test_synth_state.py::_init_repo` in `V-05`, and added an isolated-`TMPDIR` `-m core` pytest subprocess across all four `synth` test files asserting zero leaked `TMPDIR` entries | Closes E-05/V-05 bijection gap and empirically verifies teardown of the newly registered `synth` template directories (`PR-003`) |
| `## Findings` (`F-01`), `E-04`, `## Proposed changes` Mermaid diagram | Diagram placed `E-05` in parallel with `E-01`..`E-04` and cited `-m ''`; unexpanded first-use acronyms (`CLI`, `QA`, `SHA`, `SIGINT`) | Updated Mermaid diagram so `E-01`..`E-04` feed into `E-05` and validation uses `-o addopts=''`, `-m core --durations=0`, isolated `TMPDIR`, `mypy`, and core pytest; expanded first-use acronyms | Aligns diagram with text dependencies and command terms per `technical-writing.md` requirements 1, 4, 12(d), and 12(e) (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 31pup-tad57`, `.aw/records/meta/31pup-tad57.jsonl`, `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (5 `E-*` items, 1 task group, 5 test-only `scope_paths`, no `.spec.md` edits), and Set `core-tier` siblings (`15tat-kum15`, `90qik-bah81`).

1. No: changes only five test files under `tests/` (no specification, CLI option, output format, file format, or configuration key changes), though sibling Order 02 (`90qik-bah81`) depends on `executed:31pup-tad57`.
2. No: does not touch any guarded module under `agent_workflows/` (`leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, `host_sandbox_profile.py`).
3. Yes (moderate): five execution items across five test files spanning two subsystems (Kiro review-continuity and four `synth` test suites), modifying both `@pytest.mark.core` selection and per-worker git fixture caching.
4. Yes: all five modified test files are explicitly declared in `scope_paths`.
5. No: test-only edits are easily reversible and do not lose data, though unsound core-tier rebalancing or missing tempdir cleanup would regress test coverage or worker teardown hygiene.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (0 unresolved citations across 61 checked), all five target test files (`tests/test_kiro_review_session_continuity.py`, `tests/test_synth_freeze_and_reuse.py`, `tests/test_synth_loops_and_synthesis.py`, `tests/test_synth_dispatch.py`, `tests/test_synth_state.py`), `tests/support.py::clone_template_git_repo`, `tests/support.py::register_process_tempdir`, `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates`, `CONTRIBUTING.md#Core-tier marker authoring`, `conftest.py::pytest_sessionfinish`, `tests/slow_allowlist.txt`, reference split files (`tests/test_kiro_runipd.py`, `tests/test_attributable_typecheck.py`, `tests/test_synth_cli_and_protocol.py`, `tests/test_synth_engine_spec.py`, `tests/test_synth_finalize.py`), backlog `15gez-jaw54`, Set `core-tier` siblings (`15tat-kum15`, `90qik-bah81`), and executed Set `corebudget` plans (`71dum-mag86`, `69xih-roh83`, `85suh-gof99`).
- All 61 citations resolve cleanly. Every named test function, module-level `pytestmark = pytest.mark.core`, helper function (`_init_repo`, `_init_git_repo`, `_get_template_repo`), and authoring test count (`6`, `7`, `16`, `14`, `7`) matches the current tree. No other test file imports helpers from the five target test files.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), E/V 1:1 bijection, `scope_paths` and `item_dependencies`, execution contract in `## Approval and execution gate`, deferred-item carriers (`90qik-bah81` live pending; `Carrier-Declined` grounded in backlog `15gez-jaw54`), and empirical timing of the 14 proposed core tests via narrow `pytest -o addopts='' --no-cov --durations=5 -k ...` runs.
- Narrow timing runs exposed `PR-001`: pytest serial summary wall times for the exact proposed core tests measured 1.75s (V-01; calls+setup 1.22s), 1.12s (V-02; calls 0.45s), 1.16s (V-03; calls 0.32s, with `_get_template_repo` already cached), 0.60s (V-04; calls ~0.10s), and 2.22s (V-05; calls 0.17s). Because cold pytest startup, `tests/support.py::_conforming_orchestrator_path` import-time setup, and one-time template construction take ~0.5s-1.1s, the original `< 0.4s`-`< 1.2s` wall-time bars were unsatisfiable; rewritten to `--durations=0` combined test call durations.
- Flagged and fixed `PR-002` (hardcoded authoring-time collected counts as V-item bars replaced with execution-time re-derivation) and `PR-003` (`E-05`/`V-05` mismatch on `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest`, missing `_init_repo` diff confirmation in `V-05`, and non-proving tempdir cleanup check replaced with an isolated-`TMPDIR` `-m core` subprocess over all four `synth` files).
- Execution contract verified complete: open questions none (no disguised prose preconditions, `IPD-Q502` clean), declarative scope fence with `--scope-reason`/`--scope-ack`, pasted-output honesty rule, path-scoped `aw commit` with never-push, and conditional runner/executor `aw ipd finalize` ownership.

### Step R3

- Checked: Security and privacy posture of all five test-file changes against `steps/r3-security.md` (full form).
- No production code, credentials, authentication, authorization, sandbox policy, or network paths are modified. Security-relevant behavioral invariants remain in the core tier across the rebalanced files (`test_brief_source_validation_size_utf8_leaks_and_setid`, `test_oc_permission_merge_and_agy_argv_guards_and_independence_labels`, `test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged`, `test_hash_chained_event_log_replay_and_fail_closed_tampering`, and `test_no_unsafe_fresh_retry_on_execute_non_primary_or_already_retried`). Template tempdirs stay inside worker-isolated `TMPDIR` and are cleaned on teardown. Zero security or privacy findings.

### Step R4

- Checked: Correctness, architecture, anti-regression invariants (`GUIDING_PRINCIPLES.md` P16, zero deleted tests, non-zero core coverage for `runners/kiro.py`, `synth_freeze.py`, `synth_loops.py`, `synth_synthesis.py`, `synth_dispatch.py`, and `synth_state.py`), right-sizing/conceptual density (5 E-items, 1 file per item, 1 task group, 5 `scope_paths`), and `## Spec / documentation sync` (`N/A`, verified accurate since `CONTRIBUTING.md#Core-tier marker authoring` already documents the rule).
- Flagged and fixed `PR-004`: standardized `clone_template_git_repo(..., with_commit=False, branch="main")` (avoiding a redundant empty base commit and inheriting `commit.gpgsign=false`, `gc.auto=0`, `maintenance.auto=false`), `register_process_tempdir(..., reset=...)`, and lock-ignoring `shutil.copytree` across all four `synth` test files.

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-005`).
- All five findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and both deferred items carry valid carriers (`Carrier: 90qik-bah81` and `Carrier-Declined` grounded in backlog `15gez-jaw54`).

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 Executability / Testing | `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (`E-01`..`E-05`, `V-01`..`V-05`); `tests/support.py::_conforming_orchestrator_path` | `E-01`..`E-05` and `V-01`..`V-05` required pytest serial summary wall times under `1.2s`, `0.6s`, `0.7s`, `0.4s`, and `0.4s`, which are unsatisfiable because cold pytest startup, import-time setup, and one-time template creation take ~0.5s-1.1s (measured 1.75s, 1.12s, 1.16s, 0.60s, and 2.22s for the exact selected tests, while their call durations summed to 0.92s, 0.45s, 0.32s, ~0.10s, and 0.17s). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`..`E-05`, `Required tests / validation`, and `V-01`..`V-05` to pass `--durations=0` and bound combined core test call durations (`< 1.2s`, `< 0.6s`, `< 0.7s`, `< 0.4s`, `< 0.4s`) while recording total pytest wall time as context. Recommendation strength: `very strong`. |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability (re-derivation convention) | `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (`E-01`..`E-05`, `V-01`..`V-05`); `.aw/system/workflows/plan-review/steps/r2-executability.md` "Live-artifact success criteria vs. stable code facts" | `E-01`..`E-05` and `V-01`..`V-05` hardcoded authoring-time collected test counts (`6/7/16/14/7 passed` and exact deselected counts) as pass/fail bars instead of keeping them as context and requiring execution-time re-derivation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Kept authoring counts as prose context and required re-deriving each file's pre-edit collected test count at execution time, asserting `post_edit_count >= pre_edit_count` (zero deleted tests) and deselection of remaining thorough tests. Recommendation strength: `strong`. |
| PR-003 | HIGH | UNDER-SCOPE | R2 Executability & R4 Testing | `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (`E-05`, `V-05`); `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` | `E-05` omitted `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` demanded by `V-05`; `V-05` omitted confirming `tests/test_synth_state.py::_init_repo` helper use; and `test_process_tempdir_registry_cleans_and_resets_templates` never imports or tests the four `synth` modules' new/updated template caches, leaving their teardown unverified. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `E-05` and `V-05` on `AW_CORE_BUDGET_ENFORCE=0 python3 -m pytest` (with host CPU/load), added `git diff` confirmation for `tests/test_synth_state.py::_init_repo`, and added an isolated-`TMPDIR` `-m core` pytest subprocess across all four `synth` test files asserting 0 leaked `TMPDIR` entries. Recommendation strength: `very strong`. |
| PR-004 | MEDIUM | IN-SCOPE | R4 Correctness & Architecture | `tests/support.py::clone_template_git_repo`; `tests/test_kiro_runipd.py::_init_git_repo`; `tests/test_synth_loops_and_synthesis.py::_get_template_repo`; `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (`E-02`..`E-05`, `Proposed changes` items 2-5) | `E-02`, `E-04`, and `E-05` omitted `with_commit=False, branch="main"` (default `with_commit=True` adds a redundant empty commit); `E-04`/`E-05` omitted `reset` callbacks and lock-ignoring `shutil.copytree`; `E-03` left raw `git init` (without `commit.gpgsign=false`/`gc.auto=0`/`maintenance.auto=false`) and bare `shutil.copytree` in place. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized `E-02`..`E-05`, `Proposed changes` items 2-5, and `V-02`..`V-05` on `clone_template_git_repo(..., with_commit=False, branch="main")`, `register_process_tempdir` with cache-clearing `reset` callback, and lock-ignoring `shutil.copytree(..., dirs_exist_ok=True, ignore=shutil.ignore_patterns("maintenance.lock", "gc.pid", "auto-gc.pid"))`. Recommendation strength: `strong`. |
| PR-005 | LOW | IN-SCOPE | P Proofreading & Requirement 12(d)/(e) | `.aw/records/plans/pending/20261223-core-tier-01-31pup-tad57-optimize-and-rebalance-kiro-review-continuity-and-heavy-synt.ipd.md` (`## Proposed changes` Mermaid diagram, `F-01`, `E-04`); `.aw/system/workflows/technical-writing/technical-writing.md` Requirements 1, 4, 12(d)-(e) | Mermaid diagram drew `E-05` in parallel with `E-01`..`E-04` (contradicting `E-05`'s `Depends on: E-01, E-02, E-03, E-04`) and referenced `-m ''` instead of `-o addopts=''`; first-use acronyms (`CLI`, `QA`, `SHA`, `SIGINT`) were unexpanded. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated Mermaid diagram to route `E-01`..`E-04` into `E-05` and match text command flags verbatim, and expanded first-use acronyms (`CLI`, `QA`, `SHA`, `SIGINT`). Recommendation strength: `medium`. |
