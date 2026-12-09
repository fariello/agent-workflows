---
id: 95goj-suy50
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/95goj-suy50.jsonl; use `aw show 95goj-suy50`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Remove stale index-regeneration wording from archive self-commit messages

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Remove the stale `and regenerate index` clause from the archival self-commit messages in `agent_workflows/plans_archive.py::_offer_archive_commit` and `agent_workflows/research_archive.py::_offer_archive_commit`. Add behavioral regression tests in `tests/test_plans_archive.py` and `tests/test_research_archive.py` so recorded Git commit messages match actual archival behavior, which writes neither `INDEX.json` nor `INDEX.md` (specification `45xew-rij49`, Section 4.5). This plan implements graduated backlog item `40tat-vor96`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update archival self-commit messages

- [ ] E-01 Update the `message` argument passed to `agent_workflows/cli.py::_offer_records_commit` inside `agent_workflows/plans_archive.py::_offer_archive_commit` from `"chore(plans): archive aged artifacts and regenerate index"` to `"chore(plans): archive aged artifacts"`.
  - Depends on: none
  - Expected outcome: `agent_workflows/plans_archive.py::_offer_archive_commit` passes `message="chore(plans): archive aged artifacts"` to `agent_workflows/cli.py::_offer_records_commit`, and no `"regenerate index"` text remains in `agent_workflows/plans_archive.py`.
  - Execution state: pending

- [ ] E-02 Update the `message` argument passed to `agent_workflows/cli.py::_offer_records_commit` inside `agent_workflows/research_archive.py::_offer_archive_commit` from `"chore(research): archive aged artifacts and regenerate index"` to `"chore(research): archive aged artifacts"`.
  - Depends on: none
  - Expected outcome: `agent_workflows/research_archive.py::_offer_archive_commit` passes `message="chore(research): archive aged artifacts"` to `agent_workflows/cli.py::_offer_records_commit`, and no `"regenerate index"` text remains in `agent_workflows/research_archive.py`.
  - Execution state: pending

### Task group 2: Add behavioral regression tests

- [ ] E-03 Add a behavioral regression test to `tests/test_plans_archive.py` that commits an executed plan fixture in a temporary Git repository and invokes `agent_workflows/plans_archive.py::run_archive` with `apply=True`, `commit=True`, and `no_commit=False`. Assert that `git log -1 --format=%s` equals `"chore(plans): archive aged artifacts"`, does not contain `"index"` (case-insensitive), and commits the sharded plan and metadata log without creating `INDEX.json` or `INDEX.md`.
  - Depends on: E-01
  - Expected outcome: The new test in `tests/test_plans_archive.py` executes the real archival and self-commit code path and passes under `python3 -m pytest tests/test_plans_archive.py`.
  - Execution state: pending

- [ ] E-04 Add a behavioral regression test to `tests/test_research_archive.py` that commits a research document fixture in a temporary Git repository and invokes `agent_workflows/research_archive.py::run_archive` with `apply=True`, `commit=True`, and `no_commit=False`. Assert that `git log -1 --format=%s` equals `"chore(research): archive aged artifacts"`, does not contain `"index"` (case-insensitive), and commits the archived research document and metadata log without creating `INDEX.json` or `INDEX.md`.
  - Depends on: E-02
  - Expected outcome: The new test in `tests/test_research_archive.py` executes the real archival and self-commit code path and passes under `python3 -m pytest tests/test_research_archive.py`, and the full repository test suite (`python3 -m pytest`) plus `aw check all` pass with zero regressions.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **No static INDEX files (specification `45xew-rij49` Section 4.5, executed plan `62yig-vex62`)**: Neither `agent_workflows/plans_archive.py` nor `agent_workflows/research_archive.py` writes `INDEX.json` or `INDEX.md` after an archival move. Both `_offer_archive_commit` docstrings already state `(no INDEX file is written or committed; spec 45xew-rij49 4.5)`, and both delegate committing to `agent_workflows/cli.py::_offer_records_commit`.
- **Origin of backlog item `40tat-vor96`**: Executed plan `62yig-vex62` deleted the research index writers and archive refresh. It filed `40tat-vor96` because both archive self-commit messages still said `and regenerate index` and `agent_workflows/plans_archive.py` lay outside `62yig-vex62`'s declared scope.
- **No other occurrences**: A repository search across `agent_workflows/`, `tests/`, `docs/`, and `.aw/system/` confirms that `agent_workflows/plans_archive.py::_offer_archive_commit` and `agent_workflows/research_archive.py::_offer_archive_commit` are the only remaining occurrences of `"regenerate index"` or `"archive aged artifacts"` in code or tests.
- **Behavioral tests only**: Per repository test standards (`GEMINI.md` Rule 6), tests must execute the real archive and self-commit path in a temporary Git repository and assert on real Git commit metadata and filesystem state, never on source-code text inspection.
- **Test-suite invocation**: Run the full suite bare as `python3 -m pytest` (never `-n0`, never an extra `-q`, and never `-p no:randomly`).
- **Durable code citations**: Cite code by path and symbol (`agent_workflows/plans_archive.py::_offer_archive_commit`) or quoted string, not bare line numbers (`IPD-C801`).

## Findings

| Component | Verified current state | Required change |
|---|---|---|
| `agent_workflows/plans_archive.py::_offer_archive_commit` | Passes `message="chore(plans): archive aged artifacts and regenerate index"` to `agent_workflows/cli.py::_offer_records_commit` even though no `INDEX.json` or `INDEX.md` file is written. | Change `message` to `"chore(plans): archive aged artifacts"`. |
| `agent_workflows/research_archive.py::_offer_archive_commit` | Passes `message="chore(research): archive aged artifacts and regenerate index"` to `agent_workflows/cli.py::_offer_records_commit` even though no `INDEX.json` or `INDEX.md` file is written. | Change `message` to `"chore(research): archive aged artifacts"`. |
| `tests/test_plans_archive.py` | Verifies shard moves, tracked `git mv`, and sweep selection, but has no test asserting the Git commit subject written by `agent_workflows/plans_archive.py::run_archive` with `apply=True` and `commit=True`. | Add a behavioral regression test asserting the commit subject and committed files. |
| `tests/test_research_archive.py` | Verifies archival moves and that no `INDEX.json` or `INDEX.md` is written (`tests/test_research_archive.py::IndexRefreshTests.test_archived_leaves_index_md`), but has no test asserting the Git commit subject written by `agent_workflows/research_archive.py::run_archive` with `apply=True` and `commit=True`. | Add a behavioral regression test asserting the commit subject and committed files. |

## Proposed changes (ordered, validatable)

### Archival self-commit and test relationships

```mermaid
erDiagram
    PLANS_ARCHIVE ||--|| OFFER_RECORDS_COMMIT : "passes chore(plans) message"
    RESEARCH_ARCHIVE ||--|| OFFER_RECORDS_COMMIT : "passes chore(research) message"
    TEST_PLANS_ARCHIVE ||--|| PLANS_ARCHIVE : "verifies run_archive commit subject"
    TEST_RESEARCH_ARCHIVE ||--|| RESEARCH_ARCHIVE : "verifies run_archive commit subject"
```

Entity legend matching the plan text:
- `PLANS_ARCHIVE`: `agent_workflows/plans_archive.py::_offer_archive_commit`
- `RESEARCH_ARCHIVE`: `agent_workflows/research_archive.py::_offer_archive_commit`
- `OFFER_RECORDS_COMMIT`: `agent_workflows/cli.py::_offer_records_commit`
- `TEST_PLANS_ARCHIVE`: `tests/test_plans_archive.py`
- `TEST_RESEARCH_ARCHIVE`: `tests/test_research_archive.py`

### Ordered changes

1. **`agent_workflows/plans_archive.py::_offer_archive_commit` (`E-01`)**:
   - Replace `message="chore(plans): archive aged artifacts and regenerate index"` with `message="chore(plans): archive aged artifacts"`.
   - Keep `paths=touched` and `on_unrelated_staged="scope"` unchanged.
2. **`agent_workflows/research_archive.py::_offer_archive_commit` (`E-02`)**:
   - Replace `message="chore(research): archive aged artifacts and regenerate index"` with `message="chore(research): archive aged artifacts"`.
   - Keep `paths=touched` and `on_unrelated_staged="scope"` unchanged.
3. **`tests/test_plans_archive.py` (`E-03`)**:
   - Add a test case that creates a temporary Git repository and commits an executed plan fixture (`git add -A` and `git commit` inside the temporary repository so `HEAD` exists for `agent_workflows/cli.py::_offer_records_commit` and `agent_workflows/git_commit_helper.py::offer_commit`).
   - Invoke `agent_workflows/plans_archive.py::run_archive(argparse.Namespace(target=<id6>, dir=str(root), apply=True, commit=True, no_commit=False))` and assert:
     - return code is `0`;
     - `git log -1 --format=%s` equals `"chore(plans): archive aged artifacts"`;
     - `"index"` does not appear in the commit subject (case-insensitive);
     - `git show --name-only --format= HEAD` contains the sharded plan path and `.aw/records/meta/<id6>.jsonl`, and contains neither `INDEX.json` nor `INDEX.md`;
     - neither `INDEX.json` nor `INDEX.md` exists under `.aw/records/plans/`.
4. **`tests/test_research_archive.py` (`E-04`)**:
   - Add a test case that creates a temporary Git repository and commits a research document fixture (`git add -A` and `git commit` inside the temporary repository so `HEAD` exists for `agent_workflows/cli.py::_offer_records_commit` and `agent_workflows/git_commit_helper.py::offer_commit`).
   - Invoke `agent_workflows/research_archive.py::run_archive(argparse.Namespace(target=<id6>, dir=str(root), keep=None, apply=True, commit=True, no_commit=False))` and assert:
     - return code is `0`;
     - `git log -1 --format=%s` equals `"chore(research): archive aged artifacts"`;
     - `"index"` does not appear in the commit subject (case-insensitive);
     - `git show --name-only --format= HEAD` contains the archived research document path and `.aw/records/meta/<id6>.jsonl`, and contains neither `INDEX.json` nor `INDEX.md`;
     - neither `INDEX.json` nor `INDEX.md` exists under `.aw/records/research/`.

## Deferred / out of scope (with reason)

- Distinguishing targeted archival (`aw archive <type> <id6>`) from aged-sweep archival (`aw archive <type>`) with different commit message verbs: outside backlog item `40tat-vor96`, which specifically removes the false `and regenerate index` clause.
  - Carrier-Declined: out of scope for backlog item `40tat-vor96`; retaining `"archive aged artifacts"` preserves the existing commit-subject prefix without unrequested behavior churn.
- Rewriting historical Git commit messages already present in repository history: Git history is immutable and outside this chore.
  - Carrier-Declined: historical commits are immutable record and not modified by this plan.

## Scope check

- Over-scope: none. Every declared path is either one of the two archive modules named in `40tat-vor96` or its direct unit-test suite.
- Under-scope: none. Both `agent_workflows/plans_archive.py::_offer_archive_commit` and `agent_workflows/research_archive.py::_offer_archive_commit` are updated and verified with end-to-end behavioral commit tests. No other module or test in the repository contains the stale `"regenerate index"` commit message.

## Required tests / validation

1. Run `python3 -m pytest tests/test_plans_archive.py tests/test_research_archive.py tests/test_cutover_log_research_writers.py tests/test_research_companion.py tests/test_companion_doctor_and_carriers.py` and confirm all tests pass.
2. Run `rg -n "regenerate index" agent_workflows/ tests/` and confirm zero matches (empty output, exit code `1`).
3. Run the full repository test suite with bare `python3 -m pytest` and run `aw check all`; confirm both pass with exit code `0`.

## Spec / documentation sync

- N/A: specification `45xew-rij49` Section 4.5 and the docstrings of `agent_workflows/plans_archive.py::_offer_archive_commit` and `agent_workflows/research_archive.py::_offer_archive_commit` already state that no `INDEX` file is written or committed. No specification or user documentation mentions the stale `"and regenerate index"` commit message.

## Open questions

### OQ-01: Should the updated commit messages retain `"archive aged artifacts"` or drop `"aged"` as well?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Retain `"chore(plans): archive aged artifacts"` and `"chore(research): archive aged artifacts"`. Backlog item `40tat-vor96` specifically reports that the messages still say `'and regenerate index'` although no `INDEX` file is written. Removing only `" and regenerate index"` fixes the false claim directly without introducing unrequested churn to the existing `"archive aged artifacts"` prefix. Recommendation strength: strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff agent_workflows/plans_archive.py` showing `message="chore(plans): archive aged artifacts"` in `agent_workflows/plans_archive.py::_offer_archive_commit`, plus output of `rg -n "regenerate index" agent_workflows/plans_archive.py` confirming zero matches (empty output, exit code `1`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff agent_workflows/research_archive.py` showing `message="chore(research): archive aged artifacts"` in `agent_workflows/research_archive.py::_offer_archive_commit`, plus output of `rg -n "regenerate index" agent_workflows/research_archive.py` confirming zero matches (empty output, exit code `1`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest tests/test_plans_archive.py tests/test_companion_doctor_and_carriers.py` output confirming the new behavioral regression test passes and observes `git log -1 --format=%s` equal to `"chore(plans): archive aged artifacts"` with no `INDEX.json` or `INDEX.md` written. Code path: `agent_workflows/plans_archive.py::run_archive` -> `agent_workflows/plans_archive.py::_offer_archive_commit` -> `agent_workflows/cli.py::_offer_records_commit` -> `agent_workflows/git_commit_helper.py::offer_commit`, invoked by the test added in `E-03`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_research_archive.py tests/test_cutover_log_research_writers.py tests/test_research_companion.py` output confirming the new behavioral regression test passes and observes `git log -1 --format=%s` equal to `"chore(research): archive aged artifacts"` with no `INDEX.json` or `INDEX.md` written, plus the pass summary of bare `python3 -m pytest`, `rg -n "regenerate index" agent_workflows/ tests/` (zero matches, exit code `1`), and `aw check all` (exit code `0`). Code path: `agent_workflows/research_archive.py::run_archive` -> `agent_workflows/research_archive.py::_offer_archive_commit` -> `agent_workflows/cli.py::_offer_records_commit` -> `agent_workflows/git_commit_helper.py::offer_commit`, invoked by the test added in `E-04`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. All open questions are resolved (OQ-01 resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/plans_archive.py`, `agent_workflows/research_archive.py`, `tests/test_plans_archive.py`, `tests/test_research_archive.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit only this plan's changed files inside an isolated worktree through `aw commit 95goj-suy50 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 95goj-suy50` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 95goj-suy50 --actor <agent/model> --message "<summary>" --apply` on completion.
