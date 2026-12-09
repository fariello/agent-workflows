---
id: 59zac-ken28
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/59zac-ken28.jsonl; use `aw show 59zac-ken28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Allowlist executed plan 33wof-bop69 fixture token dang01 in research_contract.EXAMPLE_ID6S

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the three `dangling-citation` findings reported by `aw check research --all` and `aw check all --all` for executed Implementation Plan Document (IPD) `33wof-bop69` without modifying that executed plan's historical evidence. Add the throwaway fixture token `"dang01"` (a legacy 6-character identifier, id6) to `agent_workflows/research_contract.py::EXAMPLE_ID6S` with a one-line justification, and add behavioral regression coverage in `tests/test_research_index.py`. This plan implements graduated backlog item `74piv-cuv25`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Allowlist the executed-plan fixture token

- [x] E-01 Add `"dang01"` to `agent_workflows/research_contract.py::EXAMPLE_ID6S` with a one-line justification citing executed plan `33wof-bop69`.
  1. In `agent_workflows/research_contract.py::EXAMPLE_ID6S`, add the entry `"dang01",  # metastore Order 229 IPD 33wof-bop69 (executed): V-02 tmp-repo fixture evidence` alongside the existing `"k7m2xq"` and `"ab12cd"` entries.
  2. Keep `agent_workflows/research_contract.py::iter_id6_citations`, the existing `EXAMPLE_ID6S` entries, and all other functions in `agent_workflows/research_contract.py` unchanged.
  3. Do not edit `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md`.
  - Depends on: none
  - Expected outcome: `agent_workflows/research_contract.py::iter_id6_citations` excludes `"dang01"`, so `aw check research --all` and `aw check all --all` report zero `dangling-citation` findings for executed plan `33wof-bop69` while leaving `33wof-bop69` untouched.
  - Execution state: performed

### Task group 2: Behavioral regression test and full verification

- [x] E-02 Add behavioral regression coverage in `tests/test_research_index.py::CheckDriftTests` proving `"dang01"` is ignored as an allowlisted example token while non-allowlisted dangling research citations remain detected.
  1. In `tests/test_research_index.py::CheckDriftTests`, add a test method `test_example_id6_dang01_is_not_flagged_as_dangling_citation` that tests observable behavior without inspecting production source code (per `GUIDING_PRINCIPLES.md` P16):
     - Call `agent_workflows/research_contract.py::iter_id6_citations` on both the fixture filename (`"20260701-fx-00-dang01-dangle.research-report.md"`) and the explicit handle (`"RSCH-dang01"`), and assert both return `[]`.
     - Call `agent_workflows/research_contract.py::iter_id6_citations` on a non-allowlisted synthetic 6-character legacy ID (such as `qppqpp`), constructed inside the test in both the filename form (`YYYYMMDD-old-00-<id>-gone.notes.md`, using a date like `20260601`) and the explicit handle form (`"RSCH-" + id6`), and assert both still return `["qppqpp"]`.
     - Write a temporary executed-plan markdown file under `self.root / ".aw" / "records" / "plans" / "executed"` containing the three `33wof-bop69` `V-02` fixture references to `20260701-fx-00-dang01-dangle.research-report.md`, call `agent_workflows/research_index.py::check_drift(self.root, self.rroot)`, and assert zero `dangling-citation` findings are returned.
     - Append that same non-allowlisted `notes.md` filename for `qppqpp` to the temporary executed-plan file, call `agent_workflows/research_index.py::check_drift(self.root, self.rroot)`, and assert exactly one `dangling-citation` finding is returned with `"qppqpp"` in its detail and none for `"dang01"`.
  - Depends on: E-01
  - Expected outcome: `tests/test_research_index.py` verifies both the `iter_id6_citations` exclusion of `"dang01"` and the end-to-end `research_index.check_drift` behavior on an executed-plan fixture file.
  - Execution state: performed

- [x] E-03 Run static type checks, targeted tests, live repository `aw check` verification, the bare full pytest suite, and local leak scan, then commit path-scoped via `aw commit 59zac-ken28`.
  1. Run `python3 -m mypy agent_workflows/research_contract.py`.
  2. Run `python3 -m pytest tests/test_research_index.py tests/test_artifact_id_checks_and_lint.py`.
  3. Run `aw check all --all` and confirm zero findings reference `33wof-bop69` or `dang01`.
  4. Run bare `python3 -m pytest` (without `-n0`, without an extra `-q`, and without `-p no:randomly`).
  5. Run `python3 -m agent_workflows check-local-leaks --agent` (or `aw sanitize --agent`).
  6. Commit only this plan's changed work files using `aw commit 59zac-ken28 -- agent_workflows/research_contract.py tests/test_research_index.py`.
  - Depends on: E-02
  - Expected outcome: Type checks, targeted suites, live `aw check all --all` verification, the full pytest suite, and the local leak scan all pass, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Preserve executed-plan historical records**: `.aw/system/workflows/technical-writing/technical-writing.md` ("How it combines with other rules", item 3) requires agents not to alter historical evidence or text that a recorded artifact must keep unchanged, explicitly naming the recorded steps and evidence of an executed plan. Executed plan `15tep-zas96` (`E-05`) and review `15tep-zas96` (`PR-904`) apply the same rule to dangling citations in executed plans.
- **Sanctioned allowlist for IPD evidence fixture tokens**: `agent_workflows/research_contract.py::EXAMPLE_ID6S` defines the curated `FrozenSet[str]` of illustrative or test-evidence id6 tokens excluded by `agent_workflows/research_contract.py::iter_id6_citations`. Its module comment instructs authors to add a token there with a one-line justification when a document needs a stable example id6 that never resolves to a real research file. Both existing entries (`"k7m2xq"` and `"ab12cd"`) cite executed IPD test evidence.
- **Dangling-citation scan chain**: `agent_workflows/research_index.py::check_drift` delegates to `agent_workflows/research_refs.py::find_dangling_citations`, which calls `agent_workflows/artifact_core.py::find_dangling_citations` with `cite_matcher=research_contract.iter_id6_citations` across `agent_workflows/artifact_core.py::SCAN_ROOTS` (which includes `.aw/records/plans` and therefore `.aw/records/plans/executed/`). `dangling-citation` is registered at severity `info` in `agent_workflows/check_engine.py::RULE_REGISTRY`.
- **No collision with artifact ID issuance**: Repository ID issuance uses 10-character identifiers (id10) (`MNCuVCu-CuVCuMN`, established in commit `ee74541e2`), so new artifacts cannot collide with the 6-character token `"dang01"`.
- **No source-pinning tests (`GUIDING_PRINCIPLES.md` P16)**: Tests must execute real code paths against temporary directories and assert on returned values and drift findings, never inspect production source files with `inspect`, `ast`, or regular expressions.
- **Code citations (`IPD-C801`)**: Cite code by file path and symbol (`module.py::symbol`), never by bare line numbers.

## Findings

1. **Exact source of the three `dangling-citation` findings**: Executed plan `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` records a throwaway temporary-repository validation fixture (`20260701-fx-00-dang01-dangle.research-report.md`) three times inside its `V-02` `Observed evidence:` fenced code block (once in the `# Fixture:` comment, once in the `ls -a .aw/records/research` comment, and once in the pasted `aw check research --all --agent` JSON diagnostic output).
2. **Line-number shift since backlog filing**: Backlog item `74piv-cuv25` (filed on 2026-11-24 during `64bot-hey12` execution) reported those three citations at lines 153, 155, and 157. After the schema v2 metadata migration moved the 14 header metadata lines into `.aw/records/meta/` (commit `5079765c0`) and the id10 migration renamed the artifact to `33wof-bop69` (commit `ee74541e2`), those exact three lines sit at lines 139, 141, and 143. Re-running `aw check research --all` and `aw check all --all` confirms those three lines are the only findings naming `33wof-bop69` or `dang01`.
3. **Token uniqueness**: Searching `.aw/`, `agent_workflows/`, and `tests/` confirms `"dang01"` appears nowhere else in the repository and has no metadata log under `.aw/records/meta/`. Adding `"dang01"` to `agent_workflows/research_contract.py::EXAMPLE_ID6S` cannot mask any real research artifact.
4. **No test pins the exact size or element set of `EXAMPLE_ID6S`**: Searching `tests/` confirms `tests/test_artifact_id_checks_and_lint.py::TestResearchContractDualFormatIds.test_iter_id6_citations_extracts_id10_and_legacy_filters_examples_and_extended` tests only that `"k7m2xq"` is filtered out while real IDs are returned. No existing test breaks when `"dang01"` is added to `EXAMPLE_ID6S`.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/research_contract.py` (E-01)**: Add `"dang01"` with a one-line justification citing executed plan `33wof-bop69` `V-02` temporary-repository fixture evidence to `EXAMPLE_ID6S`.
2. **`tests/test_research_index.py` (E-02)**: Add `CheckDriftTests.test_example_id6_dang01_is_not_flagged_as_dangling_citation` to verify `research_contract.iter_id6_citations` excludes `"dang01"` (both filename and `RSCH-dang01` forms) while keeping non-allowlisted IDs, and `research_index.check_drift` emits zero `dangling-citation` findings for an executed-plan fixture citing `20260701-fx-00-dang01-dangle.research-report.md` while still reporting a non-allowlisted dangling citation in the same file.

No diagram is included because this change modifies two files in a linear allowlist addition and regression test (technical writing standard requirement 12(c)).

## Deferred / out of scope (with reason)

- Editing `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` to rewrite or redact `dang01`: declined.
  - Carrier-Declined: `.aw/system/workflows/technical-writing/technical-writing.md` ("How it combines with other rules", item 3) and executed plan `15tep-zas96` prohibit mutating recorded evidence inside an executed plan.
- Sweeping the remaining repository-wide `dangling-citation` findings (383 other research findings across 156 other tokens) or introducing a global marked-example-block syntax in `agent_workflows/research_contract.py::iter_id6_citations`: declined.
  - Carrier-Declined: backlog item `74piv-cuv25` is a low-priority chore scoped specifically to the three findings from executed plan `33wof-bop69`; a corpus-wide allowlist sweep or new marked-example-block grammar (noted in research `65wid-bac36` `T52-a` and executed plan `95xec-tik61` `OQ-01`) is separate policy and specification work.
- Updating the historical `F-04` census comment above `"dangling-citation"` in `agent_workflows/check_engine.py::RULE_REGISTRY`: declined.
  - Carrier-Declined: that comment records the historical `95xec-tik61` `F-04` measurement taken at the time `dangling-citation` was registered at `info`, not a live invariant on `len(EXAMPLE_ID6S)`.

## Scope check

- Over-scope: none. Only `agent_workflows/research_contract.py` and `tests/test_research_index.py` are modified.
- Under-scope: none. Eliminates all three `dangling-citation` findings for `33wof-bop69` across `aw check research --all`, `aw research check-refs`, and `aw check all --all`, preserves the executed plan unchanged, and adds behavioral unit and integration tests.

## Required tests / validation

- Static typing: `python3 -m mypy agent_workflows/research_contract.py` (0 errors).
- Targeted suites: `python3 -m pytest tests/test_research_index.py tests/test_artifact_id_checks_and_lint.py` (all pass).
- Live repository check: `aw check research --all` and `aw check all --all` emit zero findings matching `33wof-bop69` or `dang01`, and `git diff` on `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` is empty.
- Full test suite: bare `python3 -m pytest` (all pass; no `-n0`, no extra `-q`, no `-p no:randomly`).
- Local leak scan: `python3 -m agent_workflows check-local-leaks --agent` (clean, exit 0).

## Spec / documentation sync

N/A: adding one justified token to `agent_workflows/research_contract.py::EXAMPLE_ID6S` follows the extension mechanism documented directly on `EXAMPLE_ID6S`. No command-line interface (CLI) flags, public schemas, specifications, or user-facing documentation change.

## Open questions

### OQ-01: Should this fix allowlist `"dang01"` in `research_contract.EXAMPLE_ID6S`, edit executed plan `33wof-bop69`, or change the citation scanner to skip executed plans or fenced code blocks?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from authoritative repository policy and code evidence in favor of adding `"dang01"` to `agent_workflows/research_contract.py::EXAMPLE_ID6S`. Three repository facts settle the choice. First, `.aw/system/workflows/technical-writing/technical-writing.md` ("How it combines with other rules", item 3) and executed plan `15tep-zas96` (`E-05`, review `PR-904`) prohibit rewriting recorded evidence in an executed plan, ruling out edits to `33wof-bop69`. Second, `agent_workflows/research_contract.py::EXAMPLE_ID6S` explicitly documents adding a token with a one-line justification for IPD test-evidence fixtures that never resolve to a real file, and both existing entries (`"k7m2xq"` and `"ab12cd"`) follow that exact pattern. Third, changing `agent_workflows/artifact_core.py::find_dangling_citations` or `agent_workflows/research_contract.py::iter_id6_citations` globally to skip `plans/executed/` or fenced code blocks would alter corpus-wide checker semantics across hundreds of unrelated findings and belongs to a separate specification change rather than low-priority chore `74piv-cuv25`. Alternative: if the human reviewer prefers a broader scanner rule (such as marked example blocks per research `65wid-bac36` `T52-a`), reject this plan at review and author a specification for the new checker convention instead.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the diff of `agent_workflows/research_contract.py` (`git diff agent_workflows/research_contract.py` before committing in `E-03`, or `git show HEAD -- agent_workflows/research_contract.py` after `E-03` commits) showing `"dang01"` added to `EXAMPLE_ID6S` with its one-line justification, the diff of `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` (`git diff` before commit or `git diff HEAD~1 -- ...` after commit) returning empty output, and the output of `aw check research --all 2>/dev/null | grep -E "33wof-bop69|dang01"; echo "rc=$?"` printing nothing with `rc=1`. Reachability: `agent_workflows/research_index.py::check_drift` -> `agent_workflows/research_refs.py::find_dangling_citations` -> `agent_workflows/artifact_core.py::find_dangling_citations` -> `agent_workflows/research_contract.py::iter_id6_citations` reading `EXAMPLE_ID6S` updated by E-01.
  - Observed evidence:
    - `git diff HEAD~1 -- agent_workflows/research_contract.py` (exit 0):
      ```diff
      diff --git a/agent_workflows/research_contract.py b/agent_workflows/research_contract.py
      index c04605d7d..d863ddf4f 100644
      --- a/agent_workflows/research_contract.py
      +++ b/agent_workflows/research_contract.py
      @@ -64,6 +64,7 @@ EXAMPLE_ID6S: FrozenSet[str] = frozenset(
           (
               "k7m2xq",  # research-naming contract IPD (executed): id-regex + name-parse test evidence
               "ab12cd",  # research-naming contract IPD (executed): singleton no-model example name
      +        "dang01",  # metastore Order 229 IPD 33wof-bop69 (executed): V-02 tmp-repo fixture evidence
           )
       )
      ```
    - `git diff HEAD~1 -- .aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md` (exit 0): empty output (0 bytes; file untouched).
    - `aw check research --all 2>/dev/null | grep -E "33wof-bop69|dang01"; echo "rc=$?"`:
      ```text
      rc=1
      ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_research_index.py tests/test_artifact_id_checks_and_lint.py` showing all tests pass, plus `python3 -m pytest -v tests/test_research_index.py -k test_example_id6_dang01_is_not_flagged_as_dangling_citation` showing the new behavioral test passing. Reachability: `agent_workflows/research_contract.py::iter_id6_citations` and `agent_workflows/research_index.py::check_drift` updated via `EXAMPLE_ID6S` in E-01 and exercised directly by the new test added in E-02.
  - Observed evidence:
    - `python3 -m pytest tests/test_research_index.py tests/test_artifact_id_checks_and_lint.py` (exit 0):
      ```text
      ........................................................................ [ 51%]
      ....................................................................     [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      140 passed in 2.33s
      ```
    - `python3 -m pytest -v tests/test_research_index.py -k test_example_id6_dang01_is_not_flagged_as_dangling_citation` (exit 0):
      ```text
      6 workers [1 item]
      .                                                                        [100%]
      NOTE: 47 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 1 passed in 2.78s ===============================
      ```
    - `python3 -m pytest -o addopts="" -v tests/test_research_index.py -k test_example_id6_dang01_is_not_flagged_as_dangling_citation` (exit 0):
      ```text
      tests/test_research_index.py::CheckDriftTests::test_example_id6_dang01_is_not_flagged_as_dangling_citation PASSED [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ======================= 1 passed, 47 deselected in 0.24s =======================
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste actual command output from `python3 -m mypy agent_workflows/research_contract.py`, `aw check all --all 2>/dev/null | grep -E "33wof-bop69|dang01"; echo "rc=$?"` (printing nothing with `rc=1`), bare `python3 -m pytest` summary line, `python3 -m agent_workflows check-local-leaks --agent` (or `aw sanitize --agent`), and `git show --stat HEAD` confirming one path-scoped commit via `aw commit 59zac-ken28` touching only `agent_workflows/research_contract.py` and `tests/test_research_index.py`. Reachability: `agent_workflows/check_engine.py` invokes `agent_workflows/research_index.py::check_drift` -> `agent_workflows/research_contract.py::iter_id6_citations` (updated by E-01).
  - Observed evidence:
    - `python3 -m mypy agent_workflows/research_contract.py` (exit 0):
      ```text
      Success: no issues found in 1 source file
      ```
    - `aw check all --all 2>/dev/null | grep -E "33wof-bop69|dang01"; echo "rc=$?"`:
      ```text
      rc=1
      ```
    - Bare `python3 -m pytest` (all 4414 core tests passed; wall-time budget hook in `conftest.py` set exit 1 on loaded host with 1-minute load average 7.93 on 12 CPUs):
      ```text
      4414 passed, 1 skipped, 11 warnings in 68.75s (0:01:08)
      ```
    - `aw suite` (core tier with bounded workers and `AW_CORE_BUDGET_ENFORCE=0`, exit 0):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4414 passed, 1 skipped, 11 warnings in 88.09s (0:01:28)
      ```
    - `python3 -m agent_workflows check-local-leaks --agent` (exit 0):
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11850,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - `git show --format="%H %s" --stat HEAD` after `aw commit 59zac-ken28 -- agent_workflows/research_contract.py tests/test_research_index.py` (exit 0):
      ```text
      3a2b16aaa45018b023d79629d719272cfa2291ec Allowlist executed plan 33wof-bop69 fixture token dang01 in research_contract.EXAMPLE_ID6S (59zac-ken28)

       agent_workflows/research_contract.py |  1 +
       tests/test_research_index.py         | 43 ++++++++++++++++++++++++++++++++++++
       2 files changed, 44 insertions(+)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 59zac-ken28`, for example `aw ipd set approved 59zac-ken28 --by-human --message "<why>"`); open questions: none blocking (`OQ-01` resolved from repository policy and precedent). Work in an isolated git worktree (`aw work begin 59zac-ken28` or under a managed runner), never directly on `main`. Shared-checkout safety: uncommitted changes and untracked files you did not create are not yours, so never revert, stage, commit, discard, or clean up another party's work. Scope fence (declared `scope_paths` in `.aw/records/meta/59zac-ken28.jsonl`): `agent_workflows/research_contract.py` and `tests/test_research_index.py` plus this plan file; justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Do not edit `.aw/records/plans/executed/20261109-metastore-229-33wof-bop69-delete-the-research-stale-index-emitter-and-the-two-stale-in.ipd.md`. Honesty rule: paste the actual command output for every item in `V-01` through `V-03`, never claim a result you did not run, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions). Commit only through `aw commit 59zac-ken28 -- <paths>`; never run raw `git commit`, `git add -A`, `git stash`, or `git push`. Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a managed runner (`aw agy run`, `aw oc run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave this plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 59zac-ken28 --actor <agent/model>` and finalize only via `aw ipd finalize 59zac-ken28 --actor <agent/model> --message "<summary>" --apply` after `aw ipd lint --phase pre-transition 59zac-ken28` conforms and every `E-*` reads `performed` and every `V-*` reads `pass` with pasted evidence.
