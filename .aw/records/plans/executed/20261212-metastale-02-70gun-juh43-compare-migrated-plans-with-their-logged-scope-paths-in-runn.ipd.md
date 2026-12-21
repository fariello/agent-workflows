---
id: 70gun-juh43
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/70gun-juh43.jsonl; use `aw show 70gun-juh43`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Compare migrated plans with their logged Scope-Paths in runner no-go clearing

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

bugs (the runner no-go clearing path reports a contract change for a plan converted by the metadata migration whose reviewed contract did not change).

## Scope

Change how the runner no-go clearing path reads the review baseline and compares it with the current plan. The path is `agent_workflows/runner_shared.py::run_nogo_answer_clearing`, which calls `agent_workflows/plan_readiness.py::last_plan_review_baseline` and `agent_workflows/review_rereview.py::evaluate_nogo_clearing`. Add behavioral tests in a new `tests/test_migrated_nogo_clearing.py`, and update the one existing test that mocks the baseline function (`tests/test_ctrlc_prompt_injection.py`). Amend item 2 of Section 9.4 in spec `34var-nim29`, and add a `CHANGELOG.md` entry. EXCLUDES the review-staleness advisory (`agent_workflows/plan_readiness.py::review_staleness_index`), which has the same cause and is fixed by plan `99dob-kab27` (backlog `42nik-xuq14`).

## Goal

When a human answers a blocking question on a `reviewed` plan whose readiness is `no-go`, the runner decides whether to clear `no-go` without a review or to start a targeted re-review (spec `34var-nim29` Section 9.4). It clears only when the agent's reply ends `AW-MATERIAL: no` and the reviewed contract is unchanged since the last `plan-review:` commit. The reviewed contract is the plan's `Scope-Paths` plus its `E-*`/`V-*` action blocks.

After the metadata migration (`m0001_metadata_v2`, spec `45xew-rij49`), a plan whose last `plan-review:` commit predates the migration is always reported as changed, so the runner always starts an unneeded targeted re-review. This plan makes the comparison use each side's metadata state, so an unchanged migrated plan with `AW-MATERIAL: no` is cleared, and a later substantive edit still starts a targeted re-review. This satisfies backlog `35reg-roq41`.

Terms used below:

- Legacy plan text: the pre-migration format, in which metadata such as `- Status:` and `- Scope-Paths:` are bullet lines in the `.ipd.md` file.
- Metadata log: the post-migration companion file `.aw/records/meta/<id6>.jsonl`, an append-only event log that holds `status`, `scope_paths`, and history. A migrated `.ipd.md` keeps only an `id`/`status` front-matter mirror.
- Metadata state: the `artifact_meta.State` object produced by replaying a metadata log. Its `fields["scope_paths"]` holds the plan's `Scope-Paths`.
- Baseline commit: the newest `plan-review:` commit that touched the plan or its metadata log. Its copy of the plan is "what was reviewed".
- Frozen-region digest: `agent_workflows/ipd_lifecycle.py::frozen_region_digest(text, *, state=None)`, a sha256 over the plan's `Scope-Paths` and requirement lines. It reads `Scope-Paths` from inline bullets when `state` is `None`, and from `state.fields["scope_paths"]` when a state is passed. A different digest means `substantive-edit`.

```mermaid
flowchart TD
    A[Runner: blocking question answered on a no-go plan] --> B[Find the newest plan-review: commit]
    B --> C{Did the metadata log exist at that commit?}
    C -->|Yes| D[Reviewed state: replayed log at that commit. Reviewed Scope-Paths: from that state.]
    C -->|No| E[Reviewed state: none. Reviewed Scope-Paths: inline bullet read from the reviewed text.]
    D --> F[Current state: the current metadata log, or none if the plan has no log]
    E --> F
    F --> G[Compare digest of reviewed text with reviewed state against digest of current text with current state, and compare Scope-Paths]
    G --> H{Contract unchanged and reply is AW-MATERIAL: no?}
    H -->|Yes| I[clear: run recheck-readiness, no review prompt]
    H -->|No| J[targeted-rereview]
```

Node E's Scope-Paths read is new (E-01). Passing a state on both sides of node G is new (E-02, E-03). Everything else exists today.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Carry each side's metadata state into the comparison

- [x] E-01 In `agent_workflows/plan_readiness.py`, return the reviewed metadata state with the baseline, and read reviewed `Scope-Paths` for a baseline that predates the log:
  1. Add a public `typing.NamedTuple` named `ReviewBaseline` with the fields `commit: str`, `text: str`, `scope_paths: Optional[List[str]]`, and `state: Any` (an `artifact_meta.State` or `None`). Add `"ReviewBaseline"` and `"last_plan_review_baseline_detail"` to `__all__`.
  2. Rename the body of `last_plan_review_baseline` into a new function `last_plan_review_baseline_detail(repo_root, plan_path) -> Optional[ReviewBaseline]`. It returns `None` in every case where today's function returns `(None, None, None)`, and it never raises.
  3. In `last_plan_review_baseline_detail`, initialize `reviewed_state: Any = None` and `reviewed_scope_paths: Optional[List[str]] = None`. When `log_rel is not None and cand_id6 is not None` and `blobs.get((baseline_sha, log_rel))` is present, replay the log blob into `pr_state` and return it as `state` alongside `_coerce_scope_paths_list((pr_state.fields or {}).get("scope_paths"))`; if decoding or replay raises, reset both `reviewed_state` and `reviewed_scope_paths` to `None`. Otherwise (when the log blob at the baseline commit is missing because the commit predates the log, or `log_rel` or `cand_id6` is `None`), keep `state` as `None` and read `scope_paths` safely inside a `try...except Exception:` guard as `_coerce_scope_paths_list((artifact_meta.read_text(reviewed_text, record_type="ipd").fields or {}).get("scope_paths"))`, keeping `scope_paths` as `None` when that read finds no `Scope-Paths` value or raises.
  4. Reduce `last_plan_review_baseline` to a wrapper that returns `(detail.commit, detail.text, detail.scope_paths)`, or `(None, None, None)` when the detail is `None`. Its signature and 3-tuple return shape stay unchanged, so its callers in `tests/test_review_rereview.py` and `tests/test_review_sequence_runner.py` keep working. Update both docstrings to say that a legacy baseline's `Scope-Paths` come from its inline bullet.
  The new read reuses `artifact_meta.read_text`, which spec `45xew-rij49` section 4.3 lists as part of the single metadata interface for in-memory text, so this adds no new legacy reader outside `migrations/m0001_metadata_v2.py` (section 5.2). Plan `99dob-kab27` E-02 uses the same reader for the same purpose.
  - Depends on: none
  - Expected outcome: for a plan migrated from legacy text whose only `plan-review:` commit predates the migration, `last_plan_review_baseline_detail` returns `scope_paths == ["README.md"]` (the fixture's value) and `state is None`. For a `plan-review:` commit made after the migration, it returns the replayed state and the logged `scope_paths`, as today. `last_plan_review_baseline` returns the same 3-tuple as `last_plan_review_baseline_detail`'s first three fields.
  - Execution state: performed

- [x] E-02 In `agent_workflows/review_rereview.py::evaluate_nogo_clearing`, add two keyword-only parameters, `reviewed_state: Any = None` and `current_state: Any = None`, and pass them unchanged to `plan_readiness.review_staleness_from_texts(..., reviewed_state=reviewed_state, current_state=current_state)`. Those two parameters on `review_staleness_from_texts` are delivered by plan `99dob-kab27` E-01, which this plan depends on (see Item-Dependencies). When both new parameters are `None`, the result must be identical to today's, so `tests/test_review_rereview.py::test_evaluate_nogo_clearing_matrix` is unaffected. Update the docstring to say that each side's digest is computed with that side's metadata state, because a migrated plan's `Scope-Paths` exist only in its metadata log.
  - Depends on: none
  - Expected outcome: `evaluate_nogo_clearing(legacy_reviewed_text, migrated_text, "...\nAW-MATERIAL: no", reviewed_scope_paths=["README.md"], current_scope_paths=["README.md"], current_state=<current log state>)` returns `action="clear"` for an unedited migrated plan. The same call without `current_state` still returns `targeted-rereview`, which is today's behavior for callers that pass no state.
  - Execution state: performed

- [x] E-03 In `agent_workflows/runner_shared.py::run_nogo_answer_clearing`, use the new baseline and pass both states:
  1. Replace the inner helper `_read_current_scope_paths` with `_read_current_log_state`, which returns the `artifact_meta.State` that the existing code already reads with `_am.read(cand_id6, project_context=meta_ctx)`, or `None` in every case where the old helper returned `None`. Derive `current_scope_paths` from `(getattr(state, "fields", None) or {}).get("scope_paths")` at each place the old helper was called (once after the answer turn and once after the re-ask turn).
  2. Replace the `plan_readiness.last_plan_review_baseline(target_root, plan_file)` call with `plan_readiness.last_plan_review_baseline_detail(target_root, plan_file)`. Bind `baseline_sha`, `reviewed_text`, `reviewed_scope_paths`, and `reviewed_state` from it, and bind all four to `None` when it returns `None`.
  3. Pass `reviewed_state=reviewed_state` and `current_state=current_state` to all three `review_rereview.evaluate_nogo_clearing` calls in this function.
  4. Update the function docstring's step 1 to name `last_plan_review_baseline_detail` and to say that the comparison uses each side's metadata state.
  5. In `tests/test_ctrlc_prompt_injection.py::test_nogo_answer_clearing_injection_resumes_and_evaluates`, import `plan_readiness` (`from agent_workflows import plan_readiness`, which is not currently imported in that file) and change the `mock.patch` target from `agent_workflows.plan_readiness.last_plan_review_baseline` to `agent_workflows.plan_readiness.last_plan_review_baseline_detail`, with `return_value=plan_readiness.ReviewBaseline("abc123", plan_text, current_sp, st_meta)`, so the test keeps exercising the same path. Change nothing else in that test.
  The targeted re-review branch of this function already passes `reviewed_scope_paths` to `plan_readiness.review_contract_diff`. After E-01 that value is correct for a legacy baseline, so the targeted diff names real `Scope-Paths` deltas. No other change is needed in that branch.
  - Depends on: E-01, E-02
  - Expected outcome: on an unchanged migrated plan with an `AW-MATERIAL: no` reply, `run_nogo_answer_clearing` records `attempt["nogo_clearing_decision"] == "clear"` and `attempt["nogo_contract_changed"] is False`. After a committed `E-01` edit it records `"targeted-rereview"` with `nogo_contract_changed is True`.
  - Execution state: performed

### Task group 2: Tests and documentation

- [x] E-04 Create `tests/test_migrated_nogo_clearing.py` with `pytestmark = pytest.mark.core`. Build each fixture with `tests/test_m0001_roundtrip.py::_init_git_repo` and `tests/test_m0001_roundtrip.py::_commit_all`. Write a legacy bullet-format plan (`- Id:`, `- Status:`, `- Set:`, `- Order:`, `- Kind: child`, `- Priority: medium`, `- Work-Kind: chore`, `- Item-Dependencies: none`, `- Scope-Paths: README.md`, `- Short-Description:`, one `E-01` item, and a `## Workflow history` section), commit it as `plan-review: ...`, and migrate it with the real `tools/migrations/m0001_metadata_v2.py::run(repo, apply=True, commit=True)`. Without `Priority` and `Work-Kind`, `aw ipd scope add` on the migrated plan refuses (measured for plan `99dob-kab27` on 2026-12-12). Obtain every baseline through `agent_workflows/plan_readiness.py::last_plan_review_baseline_detail` and every current state through `agent_workflows/artifact_meta.py::read`. Use the reply text `"The answer only clarifies wording.\nAW-MATERIAL: no"`. Cover:
  1. reviewed-only: straight after migration, `evaluate_nogo_clearing` with both states returns `action == "clear"` and `contract_changed is False`.
  2. approval-only: commit an approval after the `plan-review:` commit that sets `- Status: approved` and adds `- 2026-11-02 approved (aw set, --by-human): ...` to the history, then migrate. Assert `clear` as in test 1.
  3. later substantive edit: in the test 1 fixture after migration, commit an edit to the `E-01` line. Assert `action == "targeted-rereview"` and `contract_changed is True`.
  4. later scope change: in the test 1 fixture after migration, run `python3 -m agent_workflows ipd scope add <id6> docs/x.md --yes --dir <repo>` as a subprocess (it commits the log itself; measured on 2026-12-12), then assert `targeted-rereview` with `contract_changed is True`, and assert that `agent_workflows/plan_readiness.py::review_contract_diff(...)` called with the baseline and current `Scope-Paths` returns `scope_paths_added == ["docs/x.md"]`.
  5. post-migration baseline: in the test 1 fixture after migration, append a `note` event to the plan's log with `agent_workflows/artifact_meta.py::append` and commit it as `plan-review: ...`. Assert `last_plan_review_baseline_detail` returns a non-`None` `state`, and that `evaluate_nogo_clearing` with both states returns `clear`.
  6. runner path: in the test 1 fixture, call `agent_workflows/runner_shared.py::run_nogo_answer_clearing` with no mock on the baseline function. Build `state`, `item`, and `run_dir` as `tests/test_ctrlc_prompt_injection.py::test_nogo_answer_clearing_injection_resumes_and_evaluates` does. Use a `spawn_executor` that writes an OpenCode JSON `text` event carrying the reply text to a session log and returns `(0, sid, log_file, ["fake"])`, and mock only `agent_workflows.readiness_recheck.apply_recheck_with_stale_findings` (and `agent_workflows.runner_shared.run_review_sequence` for the edited sub-case). Assert `attempt["nogo_clearing_decision"] == "clear"` and `attempt["nogo_contract_changed"] is False` on the unchanged migrated plan; then commit an edit to the `E-01` line and assert a fresh call records `attempt["nogo_clearing_decision"] == "targeted-rereview"` and `attempt["nogo_contract_changed"] is True`.
  Every test drives real functions against a real git repository and asserts on returned decisions and recorded attempt fields. No test reads production source (`GUIDING_PRINCIPLES.md` P16).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: all six tests pass with the fix. Against the code before E-01 to E-03: tests 1, 2, and 6 fail because the decision is `targeted-rereview` (measured on 2026-12-12 for the approval-only case), and tests 3 to 5 fail because `last_plan_review_baseline_detail` does not exist.
  - Execution state: performed

- [x] E-05 Sync the contract and changelog. In `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`, Section 9.4 item 2, after the sentence that names `review_staleness_from_texts`, add: "Each side's hash uses that side's metadata state: the metadata log at the `plan-review:` commit, or the inline `- Scope-Paths:` bullet when that commit predates the plan's metadata log, so the metadata migration alone never changes the hash." Record it with `aw specs note .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md --message "No-go clearing compares migrated plans with their logged Scope-Paths (plan 70gun-juh43)"`, which appends a `note` event to `.aw/records/meta/34var-nim29.jsonl`. Add a `- Fixed:` bullet under `## 2.0.0 (pending)` in `CHANGELOG.md`, next to the other `- Fixed:` bullets, saying that answering a blocking question on a plan reviewed before the metadata migration no longer starts an unneeded targeted re-review when the plan is unchanged, while later edits still start one (backlog `35reg-roq41`). Write the CHANGELOG bullet with no em or en dashes, because it is user-facing prose.
  - Depends on: E-03
  - Expected outcome: Section 9.4 item 2 states the per-side state rule, the spec's metadata log has a `note` event citing `70gun-juh43`, `aw specs check` passes, and `CHANGELOG.md` has one new `- Fixed:` bullet with no em or en dashes.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::run_nogo_answer_clearing` is the only production caller of both `plan_readiness.last_plan_review_baseline` and `review_rereview.evaluate_nogo_clearing` (`grep` on 2026-12-12). It calls `evaluate_nogo_clearing` three times: after the answer turn, after a missing session id, and after the re-ask turn.
- `last_plan_review_baseline` already replays the log blob at the baseline commit into a `pr_state` to read `scope_paths`, but discards the state. It returns `reviewed_scope_paths=None` whenever the log blob at that commit is missing, which is every pre-migration baseline.
- `review_rereview.evaluate_nogo_clearing` calls `plan_readiness.review_staleness_from_texts` and counts only the `substantive-edit` reason. Today `review_staleness_from_texts` calls `ipd_lifecycle.frozen_region_digest` with no state on either side.
- Plan `99dob-kab27` (Set `metastale`, Order 01, status `reviewed`, NOT executed) E-01 adds the keyword parameters `reviewed_state` and `current_state` to `agent_workflows/plan_readiness.py::review_staleness_from_texts` and states that `agent_workflows/review_rereview.py::evaluate_nogo_clearing` is unaffected because it passes no state. Its "Deferred / out of scope" section names this backlog item as the carrier of the no-go clearing state plumbing.
- `ipd_lifecycle.frozen_region_digest(text, *, state=None)` reads `Scope-Paths` through `ipd_lint.parse(text, state=state)` and `_frozen_scope_paths`. Other callers already pass state: `review_basis`, other code in `runner_shared`, and the begin receipt code in `ipd_lifecycle`.
- `artifact_meta.read_text(text, record_type="ipd")` parses an in-memory legacy blob; for the fixture it returns `fields["scope_paths"] == "README.md"` (measured 2026-12-12).
- Existing tests that touch this path: `tests/test_review_rereview.py` (`test_evaluate_nogo_clearing_matrix` and `test_last_plan_review_baseline_resolves_text_and_metadata_v2_scope_paths`), `tests/test_review_sequence_runner.py` (unpacks the 3-tuple from `last_plan_review_baseline`), `tests/test_ctrlc_prompt_injection.py` (mocks `last_plan_review_baseline`), and `tests/test_cutover_log_readiness_runner_and_review_seq.py` (calls `evaluate_nogo_clearing` with scope paths).
- `tests/test_m0001_roundtrip.py` (marked `core`) provides `_init_git_repo` and `_commit_all`, and other test modules already import helpers from sibling test modules.
- Testing convention: run `python3 -m pytest` bare for the core tier, or name test files explicitly. Never pass `-q` again or `-p no:randomly`. Tests assert behavior only (`GUIDING_PRINCIPLES.md` P16).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

Measured on 2026-12-12 in temporary git repositories built with `tests.test_m0001_roundtrip._init_git_repo` and `_commit_all`. Each holds one legacy plan `lg0001` with `- Scope-Paths: README.md` and one `E-01` item, committed as `plan-review: ...` and migrated with `m0001_metadata_v2.run(repo, apply=True, commit=True)`. This reproduces research `91kig-nuy66`, approval-only case.

| ID | Severity | Finding | Resolution |
| --- | --- | --- | --- |
| F-01 | High | The current-side digest drops a migrated plan's `Scope-Paths`. With the reply `AW-MATERIAL: no`, `evaluate_nogo_clearing` returned `action="targeted-rereview"`, `contract_changed=True`, reason "reviewed contract hash or scope_paths changed since last plan-review: commit". The reviewed legacy text digests to `c5a6cf135c2f`. The current migrated text digests to `472af72703d2` without state and to `c5a6cf135c2f` with the current log state. | E-02 and E-03 pass the current state. |
| F-02 | High | `last_plan_review_baseline` returned `reviewed_scope_paths=None` for the pre-migration baseline, while `current_scope_paths` was `["README.md"]`. A `None` reviewed side means the Scope-Paths comparison sees no reviewed paths, and the targeted re-review diff cannot name real `Scope-Paths` deltas. `artifact_meta.read_text` on the reviewed text returns `README.md`. | E-01 reads the inline bullet. |
| F-03 | Medium | Passing only the current state would break a post-migration baseline. A `plan-review:` commit made after the migration has a front-matter-only `.ipd.md`, so its digest without state has empty `Scope-Paths` and would differ from a current digest computed with state. With the replayed state at that commit on the reviewed side, both digests were `c5a6cf135c2f`. | E-01 returns the reviewed state, and E-03 passes it. |
| F-04 | Medium | With both fixes applied by hand, the comparison still detects a real change. After `python3 -m agent_workflows ipd scope add lg0001 docs/x.md --yes` (exit 0; it committed `.aw/records/meta/lg0001.jsonl` itself), the reviewed digest stayed `c5a6cf135c2f`, the current digest became `e0868533a847`, and the Scope-Paths were `["README.md"]` against `["README.md", "docs/x.md"]`. | Covered by E-04 test 4. |
| F-05 | Low | The defect is fail-safe. Every wrong answer is `targeted-rereview`, which costs one extra review turn and never clears a changed plan. | No change; this plan keeps every fail-safe path. |

## Proposed changes (ordered, validatable)

1. Return the reviewed metadata state with the baseline and read a legacy baseline's inline `Scope-Paths` (E-01).
2. Pass each side's state from `evaluate_nogo_clearing` into `review_staleness_from_texts` (E-02).
3. Read the current state and the detailed baseline in `run_nogo_answer_clearing` and pass both states to every evaluation (E-03).
4. Add migration-backed behavioral tests for the reviewed-only and approval-only cases, later edits, a post-migration baseline, and the runner path (E-04).
5. Amend spec `34var-nim29` Section 9.4 item 2 and add a `CHANGELOG.md` bullet (E-05).

### Design decisions

- D1, compare with state on both sides rather than strip `Scope-Paths` from the reviewed side. Stripping would hide a real scope edit. Passing the state reproduces the exact pre-migration digest (F-01) and keeps post-migration baselines correct (F-03).
- D2, add `last_plan_review_baseline_detail` rather than widen `last_plan_review_baseline` to a 4-tuple. Two test modules unpack the 3-tuple, so a wider return would break them for no behavioral reason. The old function stays as a wrapper.
- D3, depend on plan `99dob-kab27` rather than add the `reviewed_state`/`current_state` parameters to `review_staleness_from_texts` here. That plan's E-01 defines exactly these parameters with the same names and defaults, and its Scope section assigns the no-go state plumbing to this item. Adding the same parameters in both plans would make the second plan's edit collide with the first. This plan therefore edits only `evaluate_nogo_clearing` and its callers, and `review_staleness_from_texts` stays in `99dob-kab27`'s scope.
- D4, the no-go clearing baseline stays the newest `plan-review:` commit. Spec `34var-nim29` Section 9.4 item 2 names that commit, so this plan does not adopt the `--by-human` approval baseline that `99dob-kab27` adds to the advisory. An approval-only commit changes only status and history, so it does not change the digest (E-04 test 2).

## Deferred / out of scope (with reason)

- The review-staleness advisory (`agent_workflows/plan_readiness.py::review_staleness_index`), its baseline selection, and its cache: the same cause, a different path.
  - Carrier: 99dob-kab27
  - Carrier-Evidence: .aw/records/plans/executed/20261212-metastale-01-99dob-kab27-preserve-pre-migration-review-baselines-in-the-review-stalen.ipd.md
- Adding the state parameters to `agent_workflows/plan_readiness.py::review_staleness_from_texts`: delivered by `99dob-kab27` E-01 (decision D3).
  - Carrier: 99dob-kab27
  - Carrier-Evidence: .aw/records/plans/executed/20261212-metastale-01-99dob-kab27-preserve-pre-migration-review-baselines-in-the-review-stalen.ipd.md

## Scope check

- Over-scope: none. Each path is the fix (`plan_readiness.py`, `review_rereview.py`, `runner_shared.py`), the tests, the one test whose mock target moves, or the contract text and changelog that describe the behavior.
- Under-scope: none known. `plan_readiness.review_staleness_from_texts` changes only through prerequisite plan `99dob-kab27`. `plan_readiness.review_contract_diff` needs no change because it already accepts `reviewed_scope_paths`. The plan's own `.ipd.md` and `.aw/records/meta/70gun-juh43.jsonl` change through the lifecycle tools.

## Required tests / validation

- New tests: `python3 -m pytest tests/test_migrated_nogo_clearing.py`
- Regression suites: `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence_runner.py tests/test_ctrlc_prompt_injection.py tests/test_cutover_log_readiness_runner_and_review_seq.py tests/test_review_staleness_advisory.py tests/test_m0001_roundtrip.py`
- Core tier: `python3 -m pytest`
- Type check: `python3 -m mypy agent_workflows/plan_readiness.py agent_workflows/review_rereview.py agent_workflows/runner_shared.py`
- Records and hygiene: `aw specs check`, `aw attention --check`, `aw sanitize --agent`

## Spec / documentation sync

- `.aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md` (E-05): Section 9.4 item 2 defines the no-go clearing hash test against the last `plan-review:` commit but says nothing about plans converted by the metadata migration. This plan makes each side use its own metadata state, so the contract must say so. The note event goes to `.aw/records/meta/34var-nim29.jsonl`, which is why that log is in `Scope-Paths`.
- `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`: no change. E-01 reads legacy text only through `artifact_meta.read_text`, which section 4.3 includes in the single metadata interface.
- `CHANGELOG.md` (E-05): one user-visible fix.

## Open questions

None. Every design choice is settled by repository evidence: the measurements in Findings, spec `34var-nim29` Section 9.4, the `read_text` interface in spec `45xew-rij49` section 4.3, and the division of work stated in plan `99dob-kab27`. The prerequisite on `99dob-kab27` is recorded in Item-Dependencies and the execution contract below; it needs no human decision, only that plan's normal review, approval, and execution.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `git diff` hunks of `agent_workflows/plan_readiness.py` showing `ReviewBaseline`, `last_plan_review_baseline_detail` with the guarded `read_text` fallback for a missing log blob and exception reset of both `state` and `scope_paths`, the `last_plan_review_baseline` wrapper, and the two `__all__` entries. Paste pytest output naming E-04 tests 1 and 5 as passed (each asserts on the returned `scope_paths` and `state`). Paste pytest output of `tests/test_review_rereview.py tests/test_review_sequence_runner.py` with its `N passed` line and 0 failures, showing the 3-tuple callers are unchanged.
  - Observed evidence:
    `git diff agent_workflows/plan_readiness.py`:
    ```diff
    @@ -92,6 +92,7 @@ __all__ = [
         "RECHECK_TARGET_READINESS",
         "ConditionResult",
         "RecheckResult",
    +    "ReviewBaseline",
         "ReviewStaleness",
         "approval_refusals",
         "classify_verdict",
    @@ -104,6 +105,7 @@ __all__ = [
         "is_plan_review_approved",
         "is_review_history_entry",
         "last_plan_review_baseline",
    +    "last_plan_review_baseline_detail",
         "newest_verdict",
         "recheck_conditions",
         "recheck_readiness",
    @@ -3275,19 +3277,31 @@ def _coerce_scope_paths_list(raw: Any) -> Optional[List[str]]:
         return [val] if val else []


    -def last_plan_review_baseline(
    +class ReviewBaseline(NamedTuple):
    +    """Baseline snapshot returned by ``last_plan_review_baseline_detail``."""
    +
    +    commit: str
    +    text: str
    +    scope_paths: Optional[List[str]]
    +    state: Any
    +
    +
    +def last_plan_review_baseline_detail(
         repo_root: Path | str,
         plan_path: Path | str,
    -) -> Tuple[Optional[str], Optional[str], Optional[List[str]]]:
    -    """Return ``(commit_sha, reviewed_text, reviewed_scope_paths)`` from the newest ``plan-review:`` commit.
    +) -> Optional[ReviewBaseline]:
    +    """Return a :class:`ReviewBaseline` from the newest ``plan-review:`` commit.

         Locates the newest commit touching ``plan_path`` or its companion metadata log
         (``.aw/records/meta/<id6>.jsonl``) whose subject starts with ``plan-review:``, using
    -    argv-only ``git`` subprocess calls with ``--``. Replays the companion log blob at that
    -    commit to recover metadata-v2 ``scope_paths`` when present.
    -
    -    Returns ``(None, None, None)`` when no verifiable ``plan-review:`` baseline exists, the
    -    path is outside git, or git cannot read the baseline blob. Never raises.
    +    argv-only ``git`` subprocess calls with ``--``. When the companion metadata log existed
    +    at that commit, replays it to return both ``state`` and ``scope_paths``. When the
    +    baseline commit predates the metadata log (legacy bullet format), keeps ``state`` as
    +    ``None`` and reads ``scope_paths`` from the reviewed text's inline ``- Scope-Paths:``
    +    bullet.
    +
    +    Returns ``None`` when no verifiable ``plan-review:`` baseline exists, the path is
    +    outside git, or git cannot read the baseline blob. Never raises.
         """
    ...
    @@ -3392,37 +3406,75 @@ def last_plan_review_baseline(
             blobs = _batch_read_git_blobs(git_root_res, blob_specs)
             if blobs is None:
    -            return None, None, None
    +            return None

             reviewed_text = blobs.get((baseline_sha, plan_rel))
             if reviewed_text is None:
    -            return None, None, None
    +            return None

    +        reviewed_state: Any = None
             reviewed_scope_paths: Optional[List[str]] = None
    -        if log_rel is not None and cand_id6 is not None:
    -            raw_log = blobs.get((baseline_sha, log_rel))
    -            if raw_log is not None:
    -                try:
    -                    pr_lines = [
    -                        ln
    -                        for ln in raw_log.replace("\r\n", "\n").splitlines(
    -                            keepends=True
    -                        )
    -                        if ln.strip()
    -                    ]
    -                    pr_events = [_meta.decode_line(ln) for ln in pr_lines]
    -                    pr_state, _, _, _ = _meta.replay(
    -                        cand_id6,
    -                        "ipd",
    -                        pr_events,
    -                        records_root=plan_records_root,
    -                    )
    -                    reviewed_scope_paths = _coerce_scope_paths_list(
    -                        (pr_state.fields or {}).get("scope_paths")
    -                    )
    -                except Exception:
    -                    reviewed_scope_paths = None
    +        raw_log = (
    +            blobs.get((baseline_sha, log_rel))
    +            if (log_rel is not None and cand_id6 is not None)
    +            else None
    +        )
    +        if raw_log is not None and cand_id6 is not None:
    +            try:
    +                pr_lines = [
    +                    ln
    +                    for ln in raw_log.replace("\r\n", "\n").splitlines(keepends=True)
    +                    if ln.strip()
    +                ]
    +                pr_events = [_meta.decode_line(ln) for ln in pr_lines]
    +                pr_state, _, _, _ = _meta.replay(
    +                    cand_id6,
    +                    "ipd",
    +                    pr_events,
    +                    records_root=plan_records_root,
    +                )
    +                reviewed_state = pr_state
    +                reviewed_scope_paths = _coerce_scope_paths_list(
    +                    (pr_state.fields or {}).get("scope_paths")
    +                )
    +            except Exception:
    +                reviewed_state = None
    +                reviewed_scope_paths = None
    +        else:
    +            try:
    +                reviewed_scope_paths = _coerce_scope_paths_list(
    +                    (
    +                        _meta.read_text(reviewed_text, record_type="ipd").fields or {}
    +                    ).get("scope_paths")
    +                )
    +            except Exception:
    +                reviewed_scope_paths = None

    -        return baseline_sha, reviewed_text, reviewed_scope_paths
    +        return ReviewBaseline(
    +            commit=baseline_sha,
    +            text=reviewed_text,
    +            scope_paths=reviewed_scope_paths,
    +            state=reviewed_state,
    +        )
         except Exception:
    +        return None
    +
    +
    +def last_plan_review_baseline(
    +    repo_root: Path | str,
    +    plan_path: Path | str,
    +) -> Tuple[Optional[str], Optional[str], Optional[List[str]]]:
    +    """Return ``(commit_sha, reviewed_text, reviewed_scope_paths)`` from the newest ``plan-review:`` commit.
    +
    +    Wrapper over :func:`last_plan_review_baseline_detail` that preserves the 3-tuple return
    +    shape. Replays the companion metadata log at the baseline commit when present; for a
    +    legacy baseline that predates the metadata log, ``reviewed_scope_paths`` comes from its
    +    inline ``- Scope-Paths:`` bullet.
    +
    +    Returns ``(None, None, None)`` when no verifiable ``plan-review:`` baseline exists, the
    +    path is outside git, or git cannot read the baseline blob. Never raises.
    +    """
    +    detail = last_plan_review_baseline_detail(repo_root, plan_path)
    +    if detail is None:
             return None, None, None
    +    return detail.commit, detail.text, detail.scope_paths
    ```
    `python3 -m pytest tests/test_migrated_nogo_clearing.py -o addopts="" -v` (tests 1 and 5):
    ```text
    tests/test_migrated_nogo_clearing.py::test_migrated_reviewed_only_clears PASSED [ 50%]
    tests/test_migrated_nogo_clearing.py::test_post_migration_baseline_clears_with_replayed_state PASSED [100%]
    ============================== 6 passed in 2.38s ===============================
    ```
    `python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence_runner.py`:
    ```text
    ......................................                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    38 passed in 5.75s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the `git diff` hunk of `agent_workflows/review_rereview.py::evaluate_nogo_clearing` showing the two new keyword parameters and their pass-through to `agent_workflows/plan_readiness.py::review_staleness_from_texts`. Paste a short script run against an E-04-style migrated fixture printing the decision with `current_state` passed (`action='clear'`) and without it (`action='targeted-rereview'`). Paste pytest output of `tests/test_review_rereview.py::test_evaluate_nogo_clearing_matrix tests/test_cutover_log_readiness_runner_and_review_seq.py` with 0 failures.
  - Observed evidence:
    `git diff agent_workflows/review_rereview.py`:
    ```diff
    @@ -99,6 +99,8 @@ def evaluate_nogo_clearing(
         reviewed_commit: str = "baseline",
         reviewed_scope_paths: Any = None,
         current_scope_paths: Any = None,
    +    reviewed_state: Any = None,
    +    current_state: Any = None,
         already_reasked: bool = False,
     ) -> ClearingDecision:
         """Evaluate Section 9.4 no-go clearing vs targeted re-review.
    @@ -107,7 +109,10 @@ def evaluate_nogo_clearing(
         reviewed-contract hash and ``scope_paths`` comparison against the last
         ``plan-review:`` commit (checking strictly ``"substantive-edit"`` in
         ``plan_readiness.review_staleness_from_texts`` so resolving a legacy Markdown
    -    open question alone does not count as a contract edit).
    +    open question alone does not count as a contract edit). Each side's digest is
    +    computed with that side's metadata state (``reviewed_state`` and
    +    ``current_state``), because a migrated plan's ``Scope-Paths`` exist only in its
    +    metadata log.
    ...
    @@ -128,6 +133,8 @@ def evaluate_nogo_clearing(
             reviewed_commit,
             reviewed_scope_paths=reviewed_scope_paths,
             current_scope_paths=current_scope_paths,
    +        reviewed_state=reviewed_state,
    +        current_state=current_state,
         )
    ```
    Short script run against an E-04 migrated fixture:
    ```text
    with_current_state: ClearingDecision(action='clear', marker='no', contract_changed=False, reason='reviewed contract unchanged and AW-MATERIAL: no')
    without_current_state: ClearingDecision(action='targeted-rereview', marker='no', contract_changed=True, reason='reviewed contract hash or scope_paths changed since last plan-review: commit')
    ```
    `python3 -m pytest tests/test_review_rereview.py::test_evaluate_nogo_clearing_matrix tests/test_cutover_log_readiness_runner_and_review_seq.py`:
    ```text
    ......                                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 2.12s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the `git diff` hunks of `agent_workflows/runner_shared.py::run_nogo_answer_clearing` showing `_read_current_log_state`, the `last_plan_review_baseline_detail` call, and `reviewed_state=`/`current_state=` on all three `evaluate_nogo_clearing` calls, and the diff of the import and mock target in `tests/test_ctrlc_prompt_injection.py`. Paste pytest output naming E-04 test 6 as passed; that test observes both the `"clear"` decision on the unchanged migrated plan and `"targeted-rereview"` after an `E-01` edit through `agent_workflows/runner_shared.py::run_nogo_answer_clearing`, which records `attempt["nogo_clearing_decision"]`. Paste pytest output of `tests/test_ctrlc_prompt_injection.py` with 0 failures.
  - Observed evidence:
    `git diff agent_workflows/runner_shared.py tests/test_ctrlc_prompt_injection.py`:
    ```diff
    @@ -43828,8 +43828,10 @@ def run_nogo_answer_clearing(
         Implements spec 34var-nim29 Section 9.4 items 1 to 5 (Set revsteps2, IPD 72gor-hay50):
    -    1. Locate ``(baseline_sha, reviewed_text, reviewed_scope_paths)`` from the newest
    -       ``plan-review:`` commit via ``plan_readiness.last_plan_review_baseline``.
    +    1. Locate ``(baseline_sha, reviewed_text, reviewed_scope_paths, reviewed_state)`` from
    +       the newest ``plan-review:`` commit via
    +       ``plan_readiness.last_plan_review_baseline_detail``, so the contract comparison uses
    +       each side's metadata state.
    @@ -43889,7 +43891,7 @@ def run_nogo_answer_clearing(
    -    def _read_current_scope_paths() -> Any:
    +    def _read_current_log_state() -> Any:
    @@ -43910,14 +43912,23 @@ def run_nogo_answer_clearing(
                 with _am.ephemeral_if_uninitialized():
    -                st_val = _am.read(cand_id6, project_context=meta_ctx)
    -            return (getattr(st_val, "fields", None) or {}).get("scope_paths")
    +                return _am.read(cand_id6, project_context=meta_ctx)
             except Exception:
                 return None

    -    baseline_sha, reviewed_text, reviewed_scope_paths = (
    -        plan_readiness.last_plan_review_baseline(target_root, plan_file)
    +    baseline_detail = plan_readiness.last_plan_review_baseline_detail(
    +        target_root, plan_file
         )
    +    if baseline_detail is not None:
    +        baseline_sha: str | None = baseline_detail.commit
    +        reviewed_text: str | None = baseline_detail.text
    +        reviewed_scope_paths: Any = baseline_detail.scope_paths
    +        reviewed_state: Any = baseline_detail.state
    +    else:
    +        baseline_sha = None
    +        reviewed_text = None
    +        reviewed_scope_paths = None
    +        reviewed_state = None
    @@ -43958,7 +43969,10 @@ def run_nogo_answer_clearing(
         reply_text = _get_reply_text(log_path)
         current_text = plan_file.read_text(encoding="utf-8") if plan_file.is_file() else ""
    -    current_scope_paths = _read_current_scope_paths()
    +    current_state = _read_current_log_state()
    +    current_scope_paths = (getattr(current_state, "fields", None) or {}).get(
    +        "scope_paths"
    +    )

         decision = review_rereview.evaluate_nogo_clearing(
             reviewed_text,
    @@ -43967,6 +43981,8 @@ def run_nogo_answer_clearing(
             reviewed_commit=baseline_sha or "baseline",
             reviewed_scope_paths=reviewed_scope_paths,
             current_scope_paths=current_scope_paths,
    +        reviewed_state=reviewed_state,
    +        current_state=current_state,
             already_reasked=False,
         )

         if decision.action == "reask":
             if not captured_sid:
                 decision = review_rereview.evaluate_nogo_clearing(
    @@ -43980,6 +43996,8 @@ def run_nogo_answer_clearing(
                     reviewed_commit=baseline_sha or "baseline",
                     reviewed_scope_paths=reviewed_scope_paths,
                     current_scope_paths=current_scope_paths,
    +                reviewed_state=reviewed_state,
    +                current_state=current_state,
                     already_reasked=True,
                 )
    @@ -44049,7 +44067,10 @@ def run_nogo_answer_clearing(
                 current_text = (
                     plan_file.read_text(encoding="utf-8") if plan_file.is_file() else ""
                 )
    -            current_scope_paths = _read_current_scope_paths()
    +            current_state = _read_current_log_state()
    +            current_scope_paths = (getattr(current_state, "fields", None) or {}).get(
    +                "scope_paths"
    +            )
                 decision = review_rereview.evaluate_nogo_clearing(
                     reviewed_text,
                     current_text,
    @@ -44057,6 +44078,8 @@ def run_nogo_answer_clearing(
                     reviewed_commit=baseline_sha or "baseline",
                     reviewed_scope_paths=reviewed_scope_paths,
                     current_scope_paths=current_scope_paths,
    +                reviewed_state=reviewed_state,
    +                current_state=current_state,
                     already_reasked=True,
                 )
    diff --git a/tests/test_ctrlc_prompt_injection.py b/tests/test_ctrlc_prompt_injection.py
    @@ -17,6 +17,7 @@ from unittest import mock
     import pytest

     from agent_workflows import (
    +    plan_readiness,
         render_stream,
         runner_shared,
         runner_stop,
    @@ -1660,8 +1661,10 @@ def test_nogo_answer_clearing_injection_resumes_and_evaluates(
         current_sp = (getattr(st_meta, "fields", None) or {}).get("scope_paths")
         with (
             mock.patch(
    -            "agent_workflows.plan_readiness.last_plan_review_baseline",
    -            return_value=("abc123", plan_text, current_sp),
    +            "agent_workflows.plan_readiness.last_plan_review_baseline_detail",
    +            return_value=plan_readiness.ReviewBaseline(
    +                "abc123", plan_text, current_sp, st_meta
    +            ),
             ),
    ```
    `python3 -m pytest tests/test_migrated_nogo_clearing.py -o addopts="" -v` (test 6):
    ```text
    tests/test_migrated_nogo_clearing.py::test_runner_nogo_answer_clearing_unchanged_and_edited_migrated_plan PASSED [ 16%]
    ============================== 6 passed in 2.38s ===============================
    ```
    `python3 -m pytest tests/test_ctrlc_prompt_injection.py`:
    ```text
    ........................                                                 [100%]
    NOTE: 2 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 3.29s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste the full output of `python3 -m pytest tests/test_migrated_nogo_clearing.py -o addopts="" -v` listing all six tests as passed. Paste output showing all six tests FAIL against the pre-change code: create a temporary `git worktree add` of the base commit, copy only the new test file into it, run it there (`git stash` is not allowed), and remove the temporary worktree afterward with `git worktree remove --force`. Paste the output of the regression suites command in "Required tests / validation" and of the bare core tier `python3 -m pytest`, each with its `N passed` line and 0 failures. Paste `python3 -m mypy agent_workflows/plan_readiness.py agent_workflows/review_rereview.py agent_workflows/runner_shared.py` showing `Success`.
  - Observed evidence:
    1. `python3 -m pytest tests/test_migrated_nogo_clearing.py -o addopts="" -v`:
       ```text
       Using --randomly-seed=3171144375
       collected 6 items

       tests/test_migrated_nogo_clearing.py::test_runner_nogo_answer_clearing_unchanged_and_edited_migrated_plan PASSED [ 16%]
       tests/test_migrated_nogo_clearing.py::test_migrated_later_scope_change_triggers_targeted_rereview PASSED [ 33%]
       tests/test_migrated_nogo_clearing.py::test_migrated_reviewed_only_clears PASSED [ 50%]
       tests/test_migrated_nogo_clearing.py::test_migrated_later_substantive_edit_triggers_targeted_rereview PASSED [ 66%]
       tests/test_migrated_nogo_clearing.py::test_migrated_approval_only_clears PASSED [ 83%]
       tests/test_migrated_nogo_clearing.py::test_post_migration_baseline_clears_with_replayed_state PASSED [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================== 6 passed in 2.38s ===============================
       ```
    2. Pre-change base commit (`6800bf2d0`) verification in a temporary detached `git worktree add` (removed afterward with `git worktree remove --force`):
       ```text
       Using --randomly-seed=3480371069
       collected 6 items

       tests/test_migrated_nogo_clearing.py::test_migrated_later_substantive_edit_triggers_targeted_rereview FAILED [ 16%]
       tests/test_migrated_nogo_clearing.py::test_migrated_reviewed_only_clears FAILED [ 33%]
       tests/test_migrated_nogo_clearing.py::test_runner_nogo_answer_clearing_unchanged_and_edited_migrated_plan FAILED [ 50%]
       tests/test_migrated_nogo_clearing.py::test_migrated_approval_only_clears FAILED [ 66%]
       tests/test_migrated_nogo_clearing.py::test_post_migration_baseline_clears_with_replayed_state FAILED [ 83%]
       tests/test_migrated_nogo_clearing.py::test_migrated_later_scope_change_triggers_targeted_rereview FAILED [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       =========================== short test summary info ============================
       FAILED tests/test_migrated_nogo_clearing.py::test_migrated_later_substantive_edit_triggers_targeted_rereview
       FAILED tests/test_migrated_nogo_clearing.py::test_migrated_reviewed_only_clears
       FAILED tests/test_migrated_nogo_clearing.py::test_runner_nogo_answer_clearing_unchanged_and_edited_migrated_plan
       FAILED tests/test_migrated_nogo_clearing.py::test_migrated_approval_only_clears
       FAILED tests/test_migrated_nogo_clearing.py::test_post_migration_baseline_clears_with_replayed_state
       FAILED tests/test_migrated_nogo_clearing.py::test_migrated_later_scope_change_triggers_targeted_rereview
       ============================== 6 failed in 6.47s ===============================
       ```
    3. Regression suites (`python3 -m pytest tests/test_review_rereview.py tests/test_review_sequence_runner.py tests/test_ctrlc_prompt_injection.py tests/test_cutover_log_readiness_runner_and_review_seq.py tests/test_review_staleness_advisory.py tests/test_m0001_roundtrip.py`):
       ```text
       NOTE: 2 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       106 passed in 7.34s
       ```
    4. Bare core tier (`python3 -m pytest`, exit 0):
       ```text
       NOTE: 11768 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       3811 passed, 1 skipped, 7 warnings in 26.43s
       ```
    5. `python3 -m mypy agent_workflows/plan_readiness.py agent_workflows/review_rereview.py agent_workflows/runner_shared.py`:
       ```text
       Success: no issues found in 3 source files
       ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the `git diff` of spec `34var-nim29` Section 9.4 item 2 and of the new `CHANGELOG.md` bullet. Paste a command result showing the new CHANGELOG lines contain no em dash (U+2014) or en dash (U+2013). Paste `aw specs check` with exit 0, and the tail of `aw show 34var-nim29 --history` showing the `note` event citing `70gun-juh43`. Paste `aw attention --check` and `aw sanitize --agent` with exit 0.
  - Observed evidence:
    `git diff .aw/records/specs/implementing/20261017-revsteps-01-34var-nim29-plan-review-redesign.spec.md`:
    ```diff
    @@ -489,7 +489,10 @@ plan (through `/askme`, `aw runs answer`, or an interactive run):
        plan does or how, beyond the question's own text.
     2. The runner compares the reviewed-contract hash (Section 0) of the plan at its last `plan-review:`
        commit with the current plan. This is the existing `substantive-edit` test in
    -   `agent_workflows/plan_readiness.py::review_staleness_from_texts`.
    +   `agent_workflows/plan_readiness.py::review_staleness_from_texts`. Each side's hash uses that
    +   side's metadata state: the metadata log at the `plan-review:` commit, or the inline
    +   `- Scope-Paths:` bullet when that commit predates the plan's metadata log, so the metadata
    +   migration alone never changes the hash.
    ```
    `git diff CHANGELOG.md`:
    ```diff
    +- Fixed: answering a blocking question on a plan reviewed before the metadata migration (`aw migrate metadata`) no longer starts an unneeded targeted re-review when the plan is unchanged, while later edits to requirements or `Scope-Paths` still start one (`agent_workflows/plan_readiness.py::ReviewBaseline` and `last_plan_review_baseline_detail`, `agent_workflows/review_rereview.py::evaluate_nogo_clearing`, and `agent_workflows/runner_shared.py::run_nogo_answer_clearing`). The comparison now uses each side's metadata state (the replayed metadata log at the `plan-review:` commit, or the inline `- Scope-Paths:` bullet when that commit predates the log) against the current metadata log state (backlog `35reg-roq41`, plan `70gun-juh43`).
    ```
    Dash check on added `CHANGELOG.md` lines (exit 0):
    ```text
    added_lines: 2
    em_or_en_dashes: []
    ```
    `aw specs check` (exit 0):
    ```text
    aw specs check: 54 specs checked.
    ```
    Tail of `aw show 34var-nim29 --history`:
    ```text
      33  2026-12-21T18:40:37.263541+00:00  note        aw specs  Section 10 and Section 14 amended by plan 40bas-ted77 (Set splitcov, backlog 27nik-res48): split coverage map, own-disposition deferral rule, original plan and metadata-log unchanged check, exact prerequisite carriage on every child, fail-closed coverage judgment.
      34  2026-12-21T20:55:38.916814+00:00  note        aw specs  No-go clearing compares migrated plans with their logged Scope-Paths (plan 70gun-juh43)
    ```
    `aw attention --check` (exit 0):
    ```text
    aw attention --check: the view is valid. 4100 items checked, 0 violations.
    ```
    `aw sanitize --agent` (exit 0):
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12496,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 70gun-juh43 --by-human --message ...`) are required before execution.

Execution contract:
- Open questions: none.
- Prerequisites: plan `99dob-kab27` must be `executed` before this plan starts (recorded as Item-Dependencies `executed:99dob-kab27`). At review time it is `reviewed` and has not executed. Before E-02, confirm that `agent_workflows/plan_readiness.py::review_staleness_from_texts` accepts the keyword parameters `reviewed_state` and `current_state`. If it does not, record E-02 to E-04 as `blocked` and name the missing parameters; do not add them in this plan (decision D3). Also confirm that `agent_workflows/plan_readiness.py::last_plan_review_baseline`, `agent_workflows/review_rereview.py::evaluate_nogo_clearing`, `agent_workflows/runner_shared.py::run_nogo_answer_clearing`, `agent_workflows/artifact_meta.py::read_text`, and `tools/migrations/m0001_metadata_v2.py::run` exist; if any is missing, record the dependent item as `blocked` with the missing symbol named.
- Scope fence: the declared `scope_paths` (see `aw show 70gun-juh43`) are `agent_workflows/plan_readiness.py`, `agent_workflows/review_rereview.py`, `agent_workflows/runner_shared.py`, `tests/test_migrated_nogo_clearing.py`, `tests/test_ctrlc_prompt_injection.py`, the `34var-nim29` spec file, `.aw/records/meta/34var-nim29.jsonl`, and `CHANGELOG.md`. Justify any out-of-scope edit at finalize with `--scope-reason`; acknowledge any unmodified declared path with `--scope-ack`.
- Honesty rule: paste the actual command output for every `V-*` item; never claim tests or checks passed without running them after the final edit.
- Commit and push: commit only your own modified paths through `aw commit 70gun-juh43 -- <paths>`, never `git add -A`, and never push without explicit human instruction.
- Lifecycle transition: finalize once every `E-*` item is `performed` and every `V-*` item has pasted passing evidence. Under a runner (`AW_EXECUTION_ROLE=worker`) the runner owns `aw ipd finalize`; in a standalone session run `aw ipd finalize 70gun-juh43 --actor <agent/model> --message "<summary>" --apply`. Never hand-run `git mv` to `executed/`.
