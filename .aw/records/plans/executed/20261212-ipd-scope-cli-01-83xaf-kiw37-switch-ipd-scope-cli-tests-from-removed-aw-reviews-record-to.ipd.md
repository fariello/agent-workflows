---
id: 83xaf-kiw37
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/83xaf-kiw37.jsonl; use `aw show 83xaf-kiw37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Switch ipd scope CLI tests from removed aw reviews record to aw meta log-review

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Repoint the two review-event calls in `tests/test_ipd_scope_cli.py` from the removed `aw reviews record` command to its replacement, `aw meta log-review`, so the two thorough-tier tests that exercise `aw ipd scope` and the early `IPD-M106` gate pass again with their behavioral coverage unchanged. This closes release-blocking backlog bug `82tad-xar27`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Repoint the review-event calls

- [x] E-01 In `tests/test_ipd_scope_cli.py`, replace the two leading argv tokens `"reviews", "record"` with `"meta", "log-review"` in the `_run_aw(...)` review-event calls inside `test_scope_verbs_and_early_m106_gate_end_to_end` and `test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed`.
  1. Change only those two tokens in each call. Keep every other argument (`id6`, `--round 1`, `--kind gate`, `--verdict APPROVE`, `--readiness go-pending-approval`, `--review-depth standard`, `--reviewer tester`) and every following `assert` unchanged, so each test still records a gate review and then checks the same `aw ipd set reviewed` / `aw ipd set approved` outcomes.
  2. Do not add, remove, skip, or mark any test, and do not change any assertion.
  - Depends on: none
  - Expected outcome: The file contains no `"reviews", "record"` argv pair. Both calls invoke `meta log-review` with the original options.
  - Execution state: performed

### Task group 2: Verify and commit

- [x] E-02 Run the validation commands listed in `V-02`. Then commit only `tests/test_ipd_scope_cli.py` and this plan with `aw commit 83xaf-kiw37 -- tests/test_ipd_scope_cli.py .aw/records/plans/pending/20261212-ipd-scope-cli-01-83xaf-kiw37-switch-ipd-scope-cli-tests-from-removed-aw-reviews-record-to.ipd.md`.
  - Depends on: E-01
  - Expected outcome: The explicit run of `tests/test_ipd_scope_cli.py` reports no failures, errors, or skips, so both repointed review-recording tests pass. No Python file under `agent_workflows/`, `tests/`, `tools/`, or `conftest.py` calls the removed command, except the two tests that assert its refusal. The removed command is still refused with exit 2. One path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The bare routine gate `python3 -m pytest` runs only `core`-marked tests (root `conftest.py::pytest_collection_modifyitems`, IPD `22bek-doq45`). `tests/test_ipd_scope_cli.py` carries no `core` marker, so the merge gate deselects it. Run the file by explicit path with `-m ""` to exercise it; the explicit path skips the core-tier filter and `-m ""` clears the default `not slow and not livecorpus` marker expression.
- The test helper `tests/test_ipd_scope_cli.py::_run_aw` drives the real CLI entry point (`agent_workflows.cli`) and returns the exit code and output, so the tests check observable outcomes (`GUIDING_PRINCIPLES` P16). This plan keeps that property.
- Commit through `aw commit <plan> -- <paths>`, never `git add -A`, and never push (`AGENTS.md`, agent execution contract).

## Findings

| ID | Finding | Evidence |
|---|---|---|
| F-01 | Both tests failed at the authoring tip (`e808dc601`, an ancestor of the reviewed tip `00877edf5`) with `agent-workflows: error: argument <command>: invalid choice: 'reviews'`. | Observed during authoring: `python3 -m pytest -o addopts="" -q -p no:cacheprovider tests/test_ipd_scope_cli.py` printed `FAILED tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end`, `FAILED tests/test_ipd_scope_cli.py::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed`, and `2 failed, 3 passed in 1.93s`. |
| F-02 | The cause is commit `cd6ad1e0a` ("renamerevie 66kos-fij26: relocate review-event writer to aw meta log-review, remove top-level aw reviews"). `tests/test_ipd_scope_cli.py` was last changed earlier, in `e855ac76b`, and still calls the old command. | `git log --oneline -1 cd6ad1e0a`; `git log -1 -- tests/test_ipd_scope_cli.py`. |
| F-03 | `aw meta log-review` accepts the same options the tests pass (`subject`, `--round`, `--kind`, `--verdict`, `--readiness`, `--review-depth`, `--reviewer`). | `python3 -m agent_workflows meta log-review --help`. |
| F-04 | The two-token swap fixes both tests. A trial edit made during authoring and then reverted produced `5 passed in 2.78s`. | Authoring trial; the file was restored from a backup afterwards and `git status --short` showed no change to it. |
| F-05 | These two calls are the only `tests/` call sites that pass the argv pair `"reviews", "record"` as a command to run. The other matches are intentional: `tests/test_review_decisions.py` and `tests/test_reviews_record_walkthrough_new.py` assert that the removed command exits 2, and `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py` use "reviews record" as a noun for the `.aw/records/reviews/` record type. | `git grep -n -E "reviews record|\"reviews\", *\"record\"" -- tests/`, plus a multi-line search for `"reviews",` followed by `"record",`. |
| F-06 | Approved plan `62gaz-ver17` (Set `renamerevie`, Order 05) sweeps stale `aw reviews record` references. Its E-04 edits only three other test files (`tests/test_dirty_plan_overlap_gate.py`, `tests/test_history_order.py`, `tests/test_review_sequence_runner.py`). Its E-05 sweep pattern `aw reviews record|reviews-record\.` cannot match this file, because the argv tokens sit on separate lines, and its E-05 test list does not include this file. So `62gaz-ver17` would neither fix nor detect this defect. | `aw show 62gaz-ver17`, sections E-04 and E-05; its `scope_paths` in `.aw/records/meta/62gaz-ver17.jsonl` do not include `tests/test_ipd_scope_cli.py`. |

### Relationship to plan `62gaz-ver17`

The two plans change disjoint files. Neither depends on the other, so either may execute first.

```mermaid
erDiagram
    BACKLOG_82tad_xar27 ||--|| PLAN_83xaf_kiw37 : "graduates to"
    PLAN_83xaf_kiw37 ||--|| TEST_IPD_SCOPE_CLI : "edits tests/test_ipd_scope_cli.py"
    PLAN_62gaz_ver17 ||--o{ OTHER_TEST_FIXTURES : "edits four specs and three other test files"
    COMMIT_cd6ad1e0a ||--o{ TEST_IPD_SCOPE_CLI : "removed the command it calls"
```

## Proposed changes (ordered, validatable)

1. Edit the two `_run_aw` argv lists in `tests/test_ipd_scope_cli.py` (E-01, validated by V-01).
2. Run the explicit test file, the stale-call sweep, the removed-command refusal tests, and the routine gate, then commit path-scoped (E-02, validated by V-02).

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. The only work file is `tests/test_ipd_scope_cli.py`.
- Not done here, by design (no remaining obligation): this plan does not edit approved plan `62gaz-ver17` to add `tests/test_ipd_scope_cli.py` to that plan's sweep, as the backlog item's parenthetical suggests. The operator instructions for this graduation forbid editing an approved plan without authorization. This plan performs that sweep itself: V-02 searches all of `tests/` for the multi-line argv form. See `OQ-01`.
- Non-goal: changing any production code or specification. The command removal in `cd6ad1e0a` is intended behavior, and only the stale test calls are wrong.
- Under-scope: none. F-05 shows that no other `tests/` file calls the removed command, and V-02 re-checks this at execution time across `agent_workflows/`, `tests/`, `tools/`, and `conftest.py`.
- Owned elsewhere: the single-line string references to `aw reviews record` that remain in `tests/` (the synthetic `actor.tool` fixture values and comments) are not command calls. Approved plan `62gaz-ver17` owns them (its E-04 and E-05). This plan does not edit them.

## Required tests / validation

- `python3 -m pytest -o addopts="" -p no:cacheprovider -v tests/test_ipd_scope_cli.py -m ""` must report no failures, errors, or skips, and must show both repointed tests as `PASSED`.
- `python3 -m pytest tests/test_review_decisions.py tests/test_reviews_record_walkthrough_new.py -m ""` must pass. This confirms that `aw reviews` and `aw reviews record` are still refused with exit 2.
- The call-site sweep in V-02 must list only the two refusal-test files.
- Run the bare routine gate `python3 -m pytest` and paste its summary line, which must show no failures or errors.

## Spec / documentation sync

N/A. The change edits test call sites only. No specification or user documentation describes these tests. Executed plan `66kos-fij26` added `aw meta log-review` and its CLI help, and executed plan `80dew-xag29` documented it in `CHANGELOG.md` and the records READMEs. Approved plan `62gaz-ver17` adds it to the specifications when it executes; this plan does not depend on that.

## Open questions

### OQ-01: Whether to also amend approved plan `62gaz-ver17`

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The plan author decided this from the graduation run's operator instructions, not from a maintainer answer. The backlog item suggests adding this file to the `62gaz-ver17` sweep. The operator instructions for this graduation forbid editing an approved plan without authorization, so this plan does not edit `62gaz-ver17`. Execution does not depend on it: the two plans touch disjoint files, and this plan's V-02 performs the sweep for the multi-line argv form that `62gaz-ver17` misses, so no obligation remains open. If the maintainer later wants `62gaz-ver17` amended, they re-open it for review. That is a separate act and does not block this plan.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Pasted `git diff -- tests/test_ipd_scope_cli.py` output showing exactly two hunks. Each hunk must replace `"reviews",` / `"record",` with `"meta",` / `"log-review",` and change no other line, so every option and `assert` in both tests stays the same.
  - Observed evidence:
    ```diff
    diff --git a/tests/test_ipd_scope_cli.py b/tests/test_ipd_scope_cli.py
    index cbfc34531..25318c45c 100644
    --- a/tests/test_ipd_scope_cli.py
    +++ b/tests/test_ipd_scope_cli.py
    @@ -266,8 +266,8 @@ def test_scope_verbs_and_early_m106_gate_end_to_end(tmp_path: Path) -> None:
         rc, out, err = _run_aw(
             repo,
             [
    -            "reviews",
    -            "record",
    +            "meta",
    +            "log-review",
                 id6,
                 "--round",
                 "1",
    @@ -424,8 +424,8 @@ def test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed(
         rc, out, err = _run_aw(
             repo,
             [
    -            "reviews",
    -            "record",
    +            "meta",
    +            "log-review",
                 id6,
                 "--round",
                 "1",
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Pasted output of each of the following:
    1. `python3 -m pytest -o addopts="" -p no:cacheprovider -v tests/test_ipd_scope_cli.py -m ""` reporting no failures, errors, or skips. The output must show as `PASSED` the test that records a gate review with `aw meta log-review` and then moves the plan to `reviewed` and `approved` (pointer: `test_scope_verbs_and_early_m106_gate_end_to_end`), and the test that records a gate review and then sees `aw ipd set approved` refuse a placeholder `scope_paths` value (pointer: `test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed`). The test names are pointers only; re-derive them from the file at execution time.
    2. `python3 -m pytest tests/test_review_decisions.py tests/test_reviews_record_walkthrough_new.py -m ""` passing with no failures. These files assert that `aw reviews` and `aw reviews record` exit 2 and that `aw meta log-review` is registered (pointers: `test_top_level_reviews_is_retired_while_meta_log_review_is_registered`, `test_reviews_record_top_level_reviews_is_retired`).
    3. `grep -rPzl --include='*.py' "[\"']reviews[\"'],\s*[\"']record[\"']" agent_workflows/ tests/ tools/ conftest.py` listing exactly `tests/test_review_decisions.py` and `tests/test_reviews_record_walkthrough_new.py`. The pattern matches single or double quotes and argv tokens on the same line or on separate lines. Before E-01 it also lists `tests/test_ipd_scope_cli.py`.
    4. The summary line of bare `python3 -m pytest`, showing no failures or errors.
    5. The `aw commit 83xaf-kiw37 -- ...` output and `git show --stat HEAD` listing only `tests/test_ipd_scope_cli.py`, this plan file, and at most this plan's own metadata log `.aw/records/meta/83xaf-kiw37.jsonl`.
  - Observed evidence:
    1. `python3 -m pytest -o addopts="" -p no:cacheprovider -v tests/test_ipd_scope_cli.py -m ""` (exit 0):
       ```text
       collected 5 items
       tests/test_ipd_scope_cli.py::test_project_context_accepts_pathlib_path PASSED [ 20%]
       tests/test_ipd_scope_cli.py::test_scaffold_with_and_without_scope_paths PASSED [ 40%]
       tests/test_ipd_scope_cli.py::test_ipd_set_scope_paths_flag_unblocks_to_review_in_one_call PASSED [ 60%]
       tests/test_ipd_scope_cli.py::test_lint_blocks_todo_scope_placeholder_at_to_review_and_reviewed PASSED [ 80%]
       tests/test_ipd_scope_cli.py::test_scope_verbs_and_early_m106_gate_end_to_end PASSED [100%]
       ============================== SLOW TESTS REPORT ===============================
       0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
       ============================== 5 passed in 1.61s ===============================
       ```
    2. `python3 -m pytest tests/test_review_decisions.py tests/test_reviews_record_walkthrough_new.py -m ""` (exit 0):
       ```text
       61 passed in 2.89s
       ```
       Verbose check (`python3 -m pytest -o addopts="" -p no:cacheprovider -v tests/test_review_decisions.py tests/test_reviews_record_walkthrough_new.py -k "retired" -m ""`, exit 0):
       ```text
       tests/test_review_decisions.py::ReviewsDecisionsVerbTests::test_top_level_reviews_is_retired_while_meta_log_review_is_registered PASSED [ 33%]
       tests/test_reviews_record_walkthrough_new.py::test_reviews_record_top_level_reviews_is_retired[bare] PASSED [ 66%]
       tests/test_reviews_record_walkthrough_new.py::test_reviews_record_top_level_reviews_is_retired[record] PASSED [100%]
       3 passed, 58 deselected in 0.46s
       ```
    3. `grep -rPzl --include='*.py' "[\"']reviews[\"'],\s*[\"']record[\"']" agent_workflows/ tests/ tools/ conftest.py` (exit 0; before E-01 it also listed `tests/test_ipd_scope_cli.py`):
       ```text
       tests/test_review_decisions.py
       tests/test_reviews_record_walkthrough_new.py
       ```
    4. Bare `python3 -m pytest` summary line (0 failures, 0 errors; exit 1 solely due to the tracked 30s core-tier wall-time budget gap `90kuc-tit99`, `87.02s > 30.00s` at host load average `5.60 on 12 CPUs`):
       ```text
       4705 passed, 1 skipped, 10 warnings in 87.02s (0:01:27)
       ```
       Managed full core suite `aw suite` (exit 0, bounded 6/6 workers):
       ```text
       4705 passed, 1 skipped, 10 warnings in 65.77s (0:01:05)
       ```
    5. `aw commit 83xaf-kiw37 -m "test(ipd-scope-cli): repoint review-event calls to aw meta log-review (83xaf-kiw37)" -- tests/test_ipd_scope_cli.py .aw/records/plans/pending/20261212-ipd-scope-cli-01-83xaf-kiw37-switch-ipd-scope-cli-tests-from-removed-aw-reviews-record-to.ipd.md` and `git show --stat HEAD`:
       ```text
       aw commit: committed 2 path(s): 9fba57900e594be65e1967091a6c90bc8d7f2fa3
       commit 9fba57900e594be65e1967091a6c90bc8d7f2fa3 (HEAD -> aw/lane/83xaf-kiw37)
       ...-tests-from-removed-aw-reviews-record-to.ipd.md | 82 +++++++++++++++++++---
       tests/test_ipd_scope_cli.py                        |  8 +--
       2 files changed, 77 insertions(+), 13 deletions(-)
       ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). This plan has no prerequisite plans and no blocking open questions. Work in an isolated git worktree, never directly on `main`. Scope fence: change only `tests/test_ipd_scope_cli.py` (declared `scope_paths`, inspected with `aw show 83xaf-kiw37`) and this plan file. Paste the actual output of every command named in `V-01` and `V-02`; never claim a test passed without running it. Commit only through `aw commit 83xaf-kiw37 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`. In a hand-run session, run `aw ipd finalize 83xaf-kiw37 --actor <agent/model> --message "<summary>" --apply`; never use a raw `git mv` to `executed/`.
