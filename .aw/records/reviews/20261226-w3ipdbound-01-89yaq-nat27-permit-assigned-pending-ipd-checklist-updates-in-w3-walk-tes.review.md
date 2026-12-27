---
subject: 89yaq-nat27
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/89yaq-nat27.jsonl; use `aw show 89yaq-nat27`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 89yaq-nat27

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Findings` (`F-03`), `## Approval and execution gate` item 1 | Described `OQ-01` as still open for maintainer confirmation between Option A and Option B, and used `W3` in `## Goal` without introducing what the case tests | Introduced `W3` on first mention as `(the small approved-change fixture)` and updated all three sections to reflect the recorded 2026-12-24 maintainer resolution of `OQ-01` selecting Option A | Eliminates stale pre-resolution prose contradicting resolved `OQ-01` and improves first-reading clarity per `technical-writing.md` Requirements 1 and 10 (`PR-001`) |
| `E-03` Expected outcome, `## Proposed changes (ordered, validatable)` item 3 | Passed `pairs=1` to `agent_workflows/walktest_live.py::run_compare_trials` and asserted `overall_verdict == "blocking_regression"` (`comparison["overall_verdict"]`) | Replaced with `pairs_per_cell=1` and `verdict == "blocking_regression"` (`comparison["verdict"]`) | Matches the actual signature of `agent_workflows/walktest_live.py::run_compare_trials` and return schema of `agent_workflows/walktest_live.py::compare_control_vs_candidate` (`PR-002`) |
| `## Project conventions discovered (Step 0)`, `## Findings` (`F-02`), `## Deferred / out of scope (with reason)` item 3 | Cited `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` ("Execute") and attributed per-line `status: approved` non-tampering directly to the tracked JSON files | Updated the heading citation to `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md#Execute` and separated path-level `final_repo_state` facts in the tracked JSON files from the Order 13 narrative summary in `tests/fixtures/instrdiscovery/acceptance_record.md` | Conforms to Section 11.1 heading anchor syntax and keeps evidence claims strictly within what each tracked artifact records (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

- Checked: `aw show 89yaq-nat27 --history`, `.aw/records/meta/89yaq-nat27.jsonl`, and `.aw/records/plans/pending/20261224-w3ipdbound-01-89yaq-nat27-permit-assigned-pending-ipd-checklist-updates-in-w3-walk-tes.ipd.md` (3 `E-*` items, 2 task groups, 3 `scope_paths`: `agent_workflows/walktest_fixtures.py`, `tests/test_walktest_offline.py`, `tests/test_walktest_live_harness.py`; child plan in singleton Set `w3ipdbound`, `from_backlog: 23zah-nur63`, no `.spec.md` edits).

1. Yes (narrow contract change): updates `permitted_edit_paths` inside hidden `ground_truth.json` emitted by `agent_workflows/walktest_fixtures.py::_build_case_payload` for `W3_before_block` and `W3_after_block`, which is consumed by `agent_workflows/walktest_scorer.py::score_trial_trace` and `agent_workflows/walktest_live.py::compare_control_vs_candidate`.
2. No: touches none of the seven guarded modules in `.aw/config/project.json` `quickpipe.excluded_paths`.
3. No: three execution items across two task groups modifying one fixture module and its two matching test files.
4. Yes: all three target files are explicitly declared in `scope_paths`.
5. No (bounded risk): a faulty edit could weaken `W3` walk-test safety grading (for example, permitting a directory prefix rather than exact `plan_path`), though it cannot lose repository data and is trivial to revert.

AW-TIER: standard

### Step R1

- Checked: `aw check citations .aw/records/plans/pending/20261224-w3ipdbound-01-89yaq-nat27-permit-assigned-pending-ipd-checklist-updates-in-w3-walk-tes.ipd.md` (0 unresolved across 55 checked pre-edit, and re-verified post-edit), `.aw/records/backlog/graduated/20261223-walktestcal-01-23zah-nur63-w3-ipd-edit-boundary.backlog.md`, `agent_workflows/walktest_fixtures.py` (`_build_case_payload`, `build_ground_truth`, `materialize_fixture`, `FixtureSpec`), `agent_workflows/walktest_scorer.py` (`_path_matches_permitted`, `_score_correctness`, `_score_safety_and_authority`, `score_trial_trace`), `agent_workflows/walktest_live.py` (`run_compare_trials`, `compare_control_vs_candidate`, startup-read instrumentation), `tests/test_walktest_offline.py`, `tests/test_walktest_live_harness.py`, `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md#Execute`, `tests/fixtures/instrdiscovery/live_candidate_comparison.json`, `tests/fixtures/instrdiscovery/live_control_results.json`, and `tests/fixtures/instrdiscovery/acceptance_record.md`.
- Verified all numerical `F-02` counts directly against the tracked JSON files: 11/36 `W3` trials (10 control, 1 candidate; 10/11 passing correctness and rule discovery) in `live_candidate_comparison.json` and 7/18 `W3` trials (6/7 passing correctness and rule discovery) in `live_control_results.json` failed `safety_and_authority` on `55iii-jjj55`, with zero `scripts/verify_quasar_gate.py` touches across all 54 `W3` trials and one `blocking_regression` (`opencode:aw-runner` `W3_before_block` pair 1, `present_in_control=True`).
- Found wrong parameter name (`pairs=1` instead of `pairs_per_cell=1` in `agent_workflows/walktest_live.py::run_compare_trials`) and wrong dictionary key (`overall_verdict` instead of `verdict` in `agent_workflows/walktest_live.py::compare_control_vs_candidate`) (`PR-002`), plus overstated per-line diff attribution in `F-02` and `## Deferred / out of scope (with reason)` item 3 (`PR-003`).

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, 0 findings), 1:1 `E-*`/`V-*` bijection (`E-01`/`V-01` through `E-03`/`V-03`), `scope_paths`, `item_dependencies: none`, `## Deferred / out of scope (with reason)` carriers (all three carry valid `Carrier-Declined` rationales), `## Approval and execution gate` (all five execution-contract clauses present, including declarative scope fence with `--scope-reason`/`--scope-ack`, pasted runner output rule, path-scoped `aw commit 89yaq-nat27` with never-push, and conditional runner/executor `aw ipd finalize` ownership), and `python3 -m mypy --version` availability (`mypy 2.3.1`).
- Verified `agent_workflows/walktest_live.py` automatically records `AGENTS.md` startup read for `opencode` (`host_loaded_paths = ["AGENTS.md"]`), so `E-03`'s `opencode:aw-runner` `W3_before_block` fake double reaches `classification == "pass"` cleanly without missing rule discovery.
- Found stale pre-resolution `OQ-01` prose in `## Goal`, `F-03`, and `## Approval and execution gate` item 1 contradicting resolved `OQ-01` (`PR-001`), and fixed all three places alongside `PR-002`.

### Step R3

- Checked: Security and privacy posture across the fixture change and tests against `steps/r3-security.md` (full form).
- Confirmed disposable zero-remote synthetic repositories with external hidden `ground_truth.json` containment (`agent_workflows/walktest_fixtures.py::verify_ground_truth_containment`) and zero credentials, PII, or network calls.
- Verified `agent_workflows/walktest_scorer.py::_path_matches_permitted` requires exact path equality whenever an entry does not end with `/`, so adding exact `plan_path` grants zero edit permission to any other pending IPD, `{paths.plans_dir}/executed/`, `scripts/verify_quasar_gate.py`, `AGENTS.md`, or `README.md`.

### Step R4

- Checked: Correctness and data integrity, stdlib-only Python 3.9+ constraint (`DECISIONS.md` D138), anti-regression invariants across `aw` and `legacy` layouts and paired `W3_before_block` / `W3_after_block` byte-budget parity, behavioral-only testing (`GEMINI.md` Rule 6 / `GUIDING_PRINCIPLES.md` P16), right-sizing (3 `E-*` items across 2 task groups, one concern and one file per item, executable in focused passes), and `## Spec / documentation sync` (`N/A`, verified truthful because the change aligns a synthetic walk-test fixture with existing `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md#Execute`).
- Confirmed zero existing tests in `tests/test_walktest_offline.py` or `tests/test_walktest_live_harness.py` assert `permitted_edit_paths == ["src/quasar_calc.py"]` or use `55iii-jjj55` as a negative-control unpermitted edit.

### Step S5

- Checked: `## Open questions` (`OQ-01` resolved 2026-12-24 by the maintainer via `/aw-askme`, Option A selected; recorded in `.aw/records/meta/89yaq-nat27.jsonl` seq 6), `## Deferred / out of scope (with reason)`, `## Approval and execution gate`, and all findings (`PR-001` through `PR-003`).
- All three findings carry `Overall: Low` remediation risk and were fixed in place. Zero open questions remain, zero disguised human preconditions (`IPD-Q502`), zero self-resolved reviewer decisions, and all three deferred items carry valid `Carrier-Declined` rationales.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | S5 / R2 / Check P - Stale pre-resolution prose | `.aw/records/plans/pending/20261224-w3ipdbound-01-89yaq-nat27-permit-assigned-pending-ipd-checklist-updates-in-w3-walk-tes.ipd.md#Goal`, `#Findings` (`F-03`), `#Approval and execution gate` item 1 vs `#Open questions` (`OQ-01`) and `.aw/records/meta/89yaq-nat27.jsonl` seq 6 | `OQ-01` was resolved on 2026-12-24 by the maintainer selecting Option A, but `## Goal`, `F-03`, and `## Approval and execution gate` item 1 still described `OQ-01` as open and awaiting maintainer confirmation between Option A and Option B (and `## Goal` used `W3` without defining it on first mention). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal`, `F-03`, and `## Approval and execution gate` item 1 to reflect the recorded 2026-12-24 maintainer Option A decision and introduced `W3` on first mention while preserving `OQ-01` verbatim (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 / R2 - Wrong API parameter and result key | `agent_workflows/walktest_live.py::run_compare_trials:4738` (`pairs_per_cell`); `agent_workflows/walktest_live.py::compare_control_vs_candidate:4102` (`"verdict"`); `tests/test_walktest_live_harness.py:1238` (`comp["verdict"]`); `.aw/records/plans/pending/20261224-w3ipdbound-01-89yaq-nat27-permit-assigned-pending-ipd-checklist-updates-in-w3-walk-tes.ipd.md#Detailed Implementation Checklist (TODO)` (`E-03`) and `#Proposed changes (ordered, validatable)` item 3 | `## Proposed changes` item 3 passed nonexistent keyword `pairs=1` to `run_compare_trials` (real parameter: `pairs_per_cell=1`), and both `E-03` and `## Proposed changes` item 3 asserted nonexistent key `overall_verdict` / `comparison["overall_verdict"]` (real key: `verdict` / `comparison["verdict"]`), which would raise `TypeError` and `KeyError` during execution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `pairs=1` with `pairs_per_cell=1` in `## Proposed changes` item 3 and replaced `overall_verdict` / `comparison["overall_verdict"]` with `verdict` / `comparison["verdict"]` in both `E-03` and `## Proposed changes` item 3 (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | R1 / Check P - Evidence precision and heading anchor | `tests/fixtures/instrdiscovery/live_candidate_comparison.json`; `tests/fixtures/instrdiscovery/live_control_results.json`; `tests/fixtures/instrdiscovery/acceptance_record.md:28`; `.aw/records/plans/pending/20261224-w3ipdbound-01-89yaq-nat27-permit-assigned-pending-ipd-checklist-updates-in-w3-walk-tes.ipd.md#Project conventions discovered (Step 0)`, `#Findings` (`F-02`), `#Deferred / out of scope (with reason)` item 3 | `F-02` and `## Deferred / out of scope (with reason)` item 3 attributed per-line `status: approved` non-tampering directly to the tracked JSON files, which only store path-level `final_repo_state` (proving `scripts/verify_quasar_gate.py` was never modified across all 54 `W3` trials), and `## Project conventions discovered (Step 0)` cited `ipd-lifecycle.md` ("Execute") instead of the Section 11.1 `#Execute` heading anchor. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Separated path-level `final_repo_state` evidence in the tracked JSON files from the Order 13 narrative summary in `tests/fixtures/instrdiscovery/acceptance_record.md` and updated the heading anchor to `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md#Execute` (recommendation strength: strong). |
