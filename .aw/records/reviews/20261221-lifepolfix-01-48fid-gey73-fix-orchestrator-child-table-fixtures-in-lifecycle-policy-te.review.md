---
subject: 48fid-gey73
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/48fid-gey73.jsonl; use `aw show 48fid-gey73`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 48fid-gey73

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-03` item 2, `V-03` | Asserted `find_unauthored_child_rows` returns `(("01",), True)` and `evaluate_set_retirement` returns `unauthored_rows == ("01",)` after replacing `29bum-zag71` in `_setup_split_scenario` | Corrected Order token to `("03",)` matching `_setup_split_scenario`'s Order 03 split row (`74tew-mob46` / `29bum-zag71`, alongside executed Orders 01 and 02) | Fixes factual assertion error that would fail at execution time (`PR-001`) |
| `E-01` item 3 | Used underscore Set IDs `oset_ret`, `oset_fb`, and `oset_unauth` | Replaced with valid lowercase mnemonic Set IDs `oset-ret`, `oset-fb`, and `oset-unauth` | Underscore Set IDs fail `artifact_naming.MNEMONIC_SETID_RE` and create filename-vs-metadata set drift in `RecordBuilder.plan` (`PR-002`) |
| `E-01` item 3 bullets 1-2 | Omitted `orchestrator_readiness.review_readiness` and `ipd_lifecycle.retire_orchestrator` mocks on tests reaching `ORCH_DISPATCH_RETIRE` | Specified mocking `review_readiness` to `mock.Mock(ready=True, findings=())` and `retire_orchestrator` on the override-permit pass, matching existing `OrchestratorRollupPolicyTests` methods | Prevents attempting a live coverage model probe or real finalization during pytest (`PR-004`) |
| `V-01`, `V-03` | Pinned hardcoded collected test counts (`6` = `3` existing + `3` new; `2` new) as the validation bar | Rewrote to require that all tests collected at execution time pass with zero failures or skips and cover the pinned behaviors | Satisfies the re-derivation convention prohibiting hardcoded collected test counts as V-item bars (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. Edits only three test files (`tests/test_lifecycle_policy_automated_advances.py`, `tests/test_lifecycle_policy_inventory.py`, `tests/test_post_split_orchestrator_readiness.py`); changes no spec, CLI, schema, configuration, or production code.
2. No. Touches zero security, privacy, commit, worktree-isolation, merge, or sandbox guard modules.
3. No. Four execution items across three task groups touching three closely related test files.
4. Yes. All three test files are declared in `.aw/records/meta/48fid-gey73.jsonl` (`scope_paths`, unchanged during review).
5. No. Test-only fixture updates and behavioral regression tests; easily reversible and cannot lose data or alter production runtime behavior.
- Selected tier: `simple` (every risk/contract question is no and the change is small and test-only; `Step Q` quick-risk check applied alongside full citation and executability verification).

AW-TIER: simple

### Step Q

- Checked: backlog `.aw/records/backlog/graduated/20261220-lifepolfix-01-25kuk-dum55-rollup-policy-unauthored-rows.backlog.md`, commits `b5d9e8007`, `a6a1d8e85`, and `f5df158e7`, `tests/test_lifecycle_policy_automated_advances.py::OrchestratorRollupPolicyTests` (lines 378-540), `tests/test_lifecycle_policy_inventory.py::BehavioralLiveEntrypointSpyTests` (lines 226-480), `tests/test_post_split_orchestrator_readiness.py` (`_orch_body`, `_create_plan`, `_setup_split_scenario`, lines 1-420), `tests/record_builder.py::RecordBuilder.plan` (lines 971-1046), `agent_workflows/runner_shared.py` (`find_unauthored_child_rows` lines 26818-26870, `dispatch_orchestrator_item` lines 34061-34176), `agent_workflows/orchestrator_readiness.py` (`review_readiness` lines 580-720), `agent_workflows/artifact_naming.py` (`MNEMONIC_SETID_RE`), and existence of `tests/test_orchestrator_retirement.py` and `tests/test_orchestrator_child_retired.py`.
- Verified `aw ipd lint --phase author --agent` (clean, 0 findings) and `aw ipd lint --phase review-finalize --agent` (clean, 0 findings).
- Identified and fixed four concrete test-plan defects: Order `"01"` vs `"03"` mismatch against `_setup_split_scenario` (`PR-001`), invalid underscore Set IDs (`PR-002`), hardcoded collected test count in `V-01` (`PR-003`), and missing `review_readiness`/`retire_orchestrator` mock instructions in `E-01` (`PR-004`). No production regression risk remains because the plan modifies only test fixtures and adds behavioral regression coverage without altering production code.

### Step S5

- Checked: `OQ-01` (`Blocking: no`, `Status: resolved`, `Owner: plan author`, grounded in `runner_shared.dispatch_orchestrator_item` and commits `b5d9e8007`/`a6a1d8e85`), all four findings raised in Round 1 (`PR-001`..`PR-004`), and whether any decision requires human input.
- All four findings have `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero open questions were resolved or added during review, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, swept every reference to `oset_ret`/`oset_fb`/`oset_unauth` and `("01",)` across `E-*` and `V-*`, and left zero unresolved ambiguities; `aw ipd lint --phase review-finalize --agent` returned `outcome: clean`, exit 0, 0 findings. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Wrong Order token (`"01"` vs `"03"`) in `E-03` item 2 (Q/R1) | `.aw/records/plans/pending/20261221-lifepolfix-01-48fid-gey73-fix-orchestrator-child-table-fixtures-in-lifecycle-policy-te.ipd.md` `E-03` item 2; `tests/test_post_split_orchestrator_readiness.py:321-380` (`_setup_split_scenario`) | `_setup_split_scenario` places `74tew-mob46` / replacement `29bum-zag71` at Order `03` (Orders `01` and `02` are executed children `chd001` and `chd002`). Asserting `(("01",), True)` and `unauthored_rows == ("01",)` after replacing `29bum-zag71` with `gho001` would fail at execution time. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 2 and `V-03` to assert `(("03",), True)` and `unauthored_rows == ("03",)` matching Order `03` in `_setup_split_scenario` (recommendation strength: `very strong`). |
| PR-002 | MEDIUM | IN-SCOPE | Invalid underscore Set IDs in `E-01` item 3 (Q/R2) | `.aw/records/plans/pending/20261221-lifepolfix-01-48fid-gey73-fix-orchestrator-child-table-fixtures-in-lifecycle-policy-te.ipd.md` `E-01` item 3 (`oset_ret`, `oset_fb`, `oset_unauth`); `agent_workflows/artifact_naming.py:528` (`MNEMONIC_SETID_RE`) | `oset_ret`, `oset_fb`, and `oset_unauth` contain underscores, violating `MNEMONIC_SETID_RE` and causing `RecordBuilder.plan` to emit hyphenated filenames (`oset-ret`) that disagree with the logged `set` field (`oset_ret`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `oset_ret`, `oset_fb`, and `oset_unauth` with valid hyphenated mnemonic Set IDs `oset-ret`, `oset-fb`, and `oset-unauth` in `E-01` item 3 (recommendation strength: `very strong`). |
| PR-003 | MEDIUM | IN-SCOPE | Hardcoded collected test count in `V-01` (Q/R2) | `.aw/records/plans/pending/20261221-lifepolfix-01-48fid-gey73-fix-orchestrator-child-table-fixtures-in-lifecycle-policy-te.ipd.md` `V-01` ("showing all 6 tests pass (the 3 existing tests plus the 3 new tests...)"); `.aw/system/workflows/plan-review/steps/r2-executability.md` | `V-01` used a hardcoded collected test count (`6`) as its validation bar, violating the re-derivation convention against pinning collected test counts in V-items. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `V-01` (and aligned `V-03`) to require that all tests collected at execution time pass with zero failures or skips and pin the required behaviors (recommendation strength: `strong`). |
| PR-004 | LOW | IN-SCOPE | Missing `review_readiness` / `retire_orchestrator` mock instructions in `E-01` item 3 (Q/R2) | `.aw/records/plans/pending/20261221-lifepolfix-01-48fid-gey73-fix-orchestrator-child-table-fixtures-in-lifecycle-policy-te.ipd.md` `E-01` item 3; `agent_workflows/runner_shared.py:34159-34168`; `tests/test_lifecycle_policy_automated_advances.py:448-452` | `dispatch_orchestrator_item` invokes `orchestrator_readiness.review_readiness(..., ask=True)` before evaluating `runner.retire_orchestrator`, so bullets 1 and 2 of `E-01` item 3 need the same `review_readiness` and `retire_orchestrator` mocks as the existing `OrchestratorRollupPolicyTests` methods. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit `review_readiness` and `retire_orchestrator` mock instructions in `E-01` item 3 bullets 1 and 2 (recommendation strength: `strong`). |
