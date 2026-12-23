---
subject: 90qik-bah81
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/90qik-bah81.jsonl; use `aw show 90qik-bah81`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 90qik-bah81

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`..`E-03`, `Required tests / validation`, `V-01`..`V-03` | Demanded exact authoring-time test counts (`12/19/12 passed`, `8/14/8 deselected`) and total pytest serial wall times under `1.8s`, `0.6s`, and `1.0s` | Re-derive pre-edit counts at execution time (`post_edit_count >= pre_edit_count`, keeping authoring counts as prose context) and pass `--durations=0` to bound combined core test call durations (`< 1.8s`, `< 0.6s`, `< 1.0s`) while recording total wall time as context | Eliminates unsatisfiable cold-startup wall-time bars (measured 2.52s, 1.23s, 1.52s serial vs 1.55s, 0.43s, 0.79s call sums) and satisfies the re-derivation convention (`PR-001`, `PR-002`) |
| `E-01`, `E-04`, `Required tests / validation`, `V-01`, `V-04` | `E-04`/`V-04(1)` compared post-edit `--collect-only` count against an uncaptured pre-edit whole-suite count | Required capturing the pre-edit whole-suite `--collect-only` baseline in `E-01` before editing and comparing `post_edit_count >= pre_edit_count` in `E-04`/`V-04(1)` | Makes whole-Set zero-deletion verification reproducible (`PR-002`) |
| `E-05`, `Proposed changes` item 5, `V-05` | `E-05` omitted the residual-file contingency from `Proposed changes` item 5, omitted re-running `E-04` gates if an extra file is rebalanced, omitted the unloaded 12+ CPU host qualification, and omitted updating `- Carrier: 31pup-tad57` to `- Carrier-Evidence:` once prerequisite `31pup-tad57` is executed | Aligned `E-05` and `V-05` with `Proposed changes` item 5 (including mandatory `E-04` re-verification after any contingency rebalance), qualified the `< 25.0s` warm-median bar on an unloaded 12+ CPU host, and instructed replacing `- Carrier: 31pup-tad57` with `- Carrier-Evidence: <executed path>` before finalize | Prevents a guaranteed discharged-carrier pre-transition refusal at finalize and keeps `E-05` consistent with `Proposed changes` (`PR-003`, `PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 90qik-bah81`, `.aw/records/meta/90qik-bah81.jsonl`, `.aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (5 `E-*` items, 2 task groups, 7 test-only `scope_paths`, `item_dependencies: executed:31pup-tad57`, Order 02 of Set `core-tier`, no `.spec.md` edits).

1. No: changes only test files under `tests/` and verifies existing core-tier coverage, command-leaf, and 30.00s budget contracts without altering any spec, CLI option, output format, or configuration key.
2. No: does not touch any guarded module under `agent_workflows/`.
3. Yes (moderate): five execution items across two task groups and seven test files, plus whole-Set `tests.tools.core_measure`, `tests.tools.leaf_probe`, and three-run bare `python3 -m pytest` verification on combined HEAD.
4. Yes: all seven test files (including optional backstop `tests/test_core_module_coverage.py`) are explicitly listed in `scope_paths`.
5. No: test-only edits are easily reversible and cannot lose data, and `core_measure` + `leaf_probe` guard against dropped module or CLI leaf coverage.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (0 unresolved across 40 checked), all six target test files (`tests/test_skill_prune_ownership.py`, `tests/test_tmp_inode_cleanup.py`, `tests/test_rejected_review_recovery.py`, `tests/test_retired_plan_orphan_checks.py`, `tests/test_migrated_review_staleness.py`, `tests/test_migrated_nogo_clearing.py`), `tests/test_core_module_coverage.py`, `tests/tools/core_measure.py::format_table`, `tests/tools/leaf_probe.py::pytest_terminal_summary`, `tests/support.py::clone_template_git_repo`, `conftest.py::pytest_sessionfinish`, `CONTRIBUTING.md#Core-tier marker authoring`, backlog `15gez-jaw54`, and Set `core-tier` siblings (`15tat-kum15`, `31pup-tad57`).
- Verified every named test function, class (`SkillPruneOwnershipTests`), `pytestmark` presence, baseline test count (`8`, `4`, `9`, `10`, `6`, `6`), `tests/test_retired_plan_orphan_checks.py::_init_repo` raw `git init -q` branch, and `core_measure`/`leaf_probe` output strings match the current tree.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), E/V 1:1 bijection, `scope_paths`, `item_dependencies: executed:31pup-tad57`, execution contract in `## Approval and execution gate`, deferred-item carriers, and empirical timing of all 13 proposed core tests via narrow `pytest -o addopts='' --no-cov --durations=10 -k ...` runs.
- Narrow timing runs exposed `PR-001`: pytest serial summary wall times measured 2.52s (V-01; calls sum 1.55s), 1.23s (V-02; calls sum 0.43s), and 1.52s (V-03; calls sum 0.79s), making the original `< 1.8s`, `< 0.6s`, and `< 1.0s` serial wall-time bars unsatisfiable due to cold startup and fixture setup.
- Found and fixed `PR-002` (hardcoded authoring counts replaced with execution-time re-derivation and pre-edit whole-suite `--collect-only` baseline in `E-01`), `PR-003` (`E-05`/`V-05` aligned with `Proposed changes` item 5 contingency + mandatory `E-04` re-check + unloaded-host qualification), and `PR-004` (added instruction in `E-05`/`V-05` to replace `- Carrier: 31pup-tad57` with `- Carrier-Evidence:` once prerequisite `31pup-tad57` is executed so finalize does not hit a discharged-carrier refusal).
- Execution contract verified complete: zero open questions (no `IPD-Q502` disguised preconditions), declarative scope fence with `--scope-reason`/`--scope-ack`, pasted-output honesty rule, path-scoped `aw commit 90qik-bah81` with never-push, and conditional runner/executor `aw ipd finalize` ownership.

### Step R3

- Checked: Security and privacy posture across all seven declared test files against `steps/r3-security.md` (full form).
- No production code, credentials, auth, sandbox, or network paths are modified; `tests/test_tmp_inode_cleanup.py::test_process_tempdir_registry_cleans_and_resets_templates` and `tests/test_tmp_inode_cleanup.py::test_run_full_suite_contains_tmpdir_across_confirming_rerun` remain in core. Zero security or privacy findings.

### Step R4

- Checked: Correctness, architecture, anti-regression (`GUIDING_PRINCIPLES.md` P16, zero deleted tests, `core_measure` `zero_core_full_covered == 0`, `leaf_probe` 0 missing leaves), right-sizing (5 E-items, 2 task groups, 7 `scope_paths`), `## Spec / documentation sync` (`N/A`, verified accurate), and Mermaid flowchart (matches `E-01`..`E-05` flow per `technical-writing.md` Requirement 12).
- Verified `tests/support.py::clone_template_git_repo(repo, with_commit=False, branch="main")` uses `dirs_exist_ok=True`, safely preserving `.aw/config/project.json` and directories created earlier in `tests/test_retired_plan_orphan_checks.py::_init_repo`.

### Step S5

- Checked: `## Open questions`, `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-004`).
- All four findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions, zero disguised prose preconditions (`IPD-Q502`), zero irreversible reviewer decisions, and both deferred items carry valid carriers (`Carrier: 31pup-tad57` while pending, with explicit `E-05` discharge-to-`Carrier-Evidence` instruction upon execution, and `Carrier-Declined` grounded in executed plan `22bek-doq45`).

### Step S6

- Checked: Revisions did not add or remove any `E-*` or `V-*` item, did not change `scope_paths` or `item_dependencies`, and introduced no new questions or structural ambiguities. Re-ran `aw ipd lint --phase review-finalize --agent` and `aw check citations` after revisions.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R2 Executability / Testing | `.aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (`E-01`..`E-03`, `V-01`..`V-03`); `tests/support.py::_conforming_orchestrator_path` | `E-01`..`E-03` and `V-01`..`V-03` demanded pytest serial summary wall times under `1.8s`, `0.6s`, and `1.0s`, which are unsatisfiable because cold pytest startup and fixture setup add ~0.7s-1.0s (measured 2.52s, 1.23s, and 1.52s total wall time for the exact 13 selected tests, while their call durations summed to 1.55s, 0.43s, and 0.79s). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`..`E-03`, `Required tests / validation`, and `V-01`..`V-03` to pass `--durations=0` and bound combined core test call durations (`< 1.8s`, `< 0.6s`, `< 1.0s`) while recording total pytest wall time as context. Recommendation strength: `very strong`. |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability (re-derivation convention) | `.aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (`E-01`..`E-04`, `V-01`..`V-04`); `.aw/system/workflows/plan-review/steps/r2-executability.md` "Live-artifact success criteria vs. stable code facts" | `E-01`..`E-03` and `V-01`..`V-03` hardcoded authoring-time collected test counts (`12/19/12 passed`, `8/14/8 deselected`) as pass/fail bars, and `E-04`/`V-04(1)` compared post-edit whole-suite `--collect-only` count against a pre-edit baseline that no earlier step captured. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Kept authoring counts as prose context, required capturing pre-edit per-file and whole-suite `--collect-only` counts before editing (`E-01`..`E-03`), and required `post_edit_count >= pre_edit_count` across `V-01`..`V-04`. Recommendation strength: `strong`. |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability | `.aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (`E-05`, `Proposed changes` item 5, `V-05`); `conftest.py::pytest_sessionfinish` | `E-05` omitted the residual heavy-file rebalance contingency stated in `Proposed changes` item 5, omitted requiring an `E-04` (`core_measure` + `leaf_probe`) re-run if an extra file is rebalanced, and did not state the unloaded 12+ CPU host qualification matching `conftest.py::pytest_sessionfinish`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Aligned `E-05`, `Proposed changes` item 5, and `V-05` on the unloaded 12+ CPU host condition, the residual-file contingency with `--scope-reason`, and mandatory `E-04` gate re-verification after any contingency rebalance. Recommendation strength: `strong`. |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability (carrier gate) | `.aw/records/plans/pending/20261223-core-tier-02-90qik-bah81-rebalance-remaining-slow-core-suites-and-verify-wall-time-he.ipd.md` (`## Deferred / out of scope (with reason)`, `E-05`, `V-05`); `.aw/records/plans/README.md#Discharged carriers and the Carrier-Evidence remedy` | `90qik-bah81` depends on `executed:31pup-tad57` and names `- Carrier: 31pup-tad57` under Deferred items. Once `31pup-tad57` reaches `executed/`, the pre-transition gate refuses a terminal `- Carrier:` until replaced with `- Carrier-Evidence: <executed path>`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added an explicit step in `E-05` (and verification in `V-05`) instructing the executor to replace `- Carrier: 31pup-tad57` with `- Carrier-Evidence: <executed path of 31pup-tad57>` before finalize once prerequisite `31pup-tad57` is executed. Recommendation strength: `very strong`. |
