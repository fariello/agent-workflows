---
id: 41cas-tex81
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/41cas-tex81.jsonl; use `aw show 41cas-tex81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record the missing V-04 evidence for 39zuj-qah75 and make runner prompts hold V-items to their Required evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Executed plan `39zuj-qah75` was finalized with `V-04` marked `Result: pass`, although `V-04` required a bare `python3 -m pytest` run with 0 failures and `aw attention --check` with exit 0, and neither result was recorded. This plan records those two results for the combined revision and strengthens the runner's execute and verifier prompts. Those prompts name `aw suite` as the full-suite command but do not explicitly say that a `V-*` item's `Required evidence` decides which command and result count. The cause of the incorrect pass is not established. Backlog item `93xif-jut10` tracks the test failure observed in the original run. Backlog item `66ben-dap73` owns the validation gap; this plan carries its release gate (`blocks_release: next`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Record the missing evidence

- [ ] E-01 In this plan's worktree, confirm that `HEAD` contains integration commit `871eb02db` (`git merge-base --is-ancestor 871eb02db HEAD`, exit 0), then run bare `python3 -m pytest` and `aw attention --check` in the foreground. Capture for each command the full summary output, any failure lines, any core wall-time budget banner printed by `conftest.py::pytest_sessionfinish`, and the exit code (`echo rc=$?` directly after the command, with no pipe in between). Do not use `aw suite` for this step, and do not set `AW_CORE_BUDGET_ENFORCE`.
  - Depends on: none
  - Expected outcome: Two captured command results (output plus exit code) for a revision that contains `871eb02db`, kept for E-02.
  - Execution state: pending
- [ ] E-02 Create the findings record with `aw research new --research-kind findings --slug quick-plan-validation-evidence --set quickproof --priority high --summary "Bare pytest and attention-check evidence for executed plan 39zuj-qah75 and how its V-04 was finalized as pass" --apply`, then write its body. The body must contain these sections: (1) the commit measured and the E-01 output and exit code for each command, verbatim; (2) for each non-zero exit, the named cause: a failing test id, a budget overrun (paste the budget banner), or the named `aw attention --check` findings, and the existing carrier that owns it where one exists (for example Set `corebudget`, orchestrator `71dum-mag86`, for a core-tier budget overrun); (3) the run-record facts listed in this plan's `## Findings` table rows F-01 to F-05, attributed to run `run-20261213T030520Z-131719`; (4) the prompt limitation and unestablished cause in F-06 and the checkpoint behavior in F-07. Do not edit executed plan `39zuj-qah75` or its metadata log.
  - Depends on: E-01
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` and its metadata log, holding all four sections.
  - Execution state: pending
- [ ] E-03 File a tracked carrier for the full-suite failure that `39zuj-qah75` observed and did not file (`tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]`, 1 failure under full-suite load, passed in isolation and on a second run, cause unknown). First run `grep -rl "test_consecutive_injections_in_one_attempt_both_hosts" .aw/records/backlog/`. If an open or blocked item already names the test, cite it in the findings record and file nothing. Otherwise run `aw backlog new --summary "<one line naming the test and the observed intermittent failure>" --priority medium --work-kind bug --blocks-release next --slug ctrlc-injection-intermittent-failure --body "<the observed facts, the run id, and 'cause unknown'>" --apply`, and cite the new item id6 in the findings record.
  - Depends on: E-02
  - Expected outcome: Exactly one open backlog item names the test and carries `blocks_release: next`, and the findings record cites its id6.
  - Execution state: pending

### Task group 2: Fix the runner prompts

- [ ] E-04 In `agent_workflows/runner_shared.py`, add two module-level constants: one holding points (a) to (c) below (the required-evidence rule), and one holding point (d) (the verifier rule). Render the first in three places: the execute prompt (`runner_shared.build_prompt`, next to the sentence that ends "run the FULL suite with `aw suite` (cached when the tree has not changed, bounded worker count); paste its output."), and requirement 2 ("Evidence Table (E-* and V-*)") of both the in-run verifier prompt (`runner_shared.build_verifier_prompt`) and the audit prompt (`runner_shared._build_audit_prompt`). Render the second constant in requirement 2 of both verifier renderings only. Use identical text in the in-run and audit renderings so spec `88xer-zeq68` R-14 (requirements 2, 3 and 4 verbatim in both renderings) still holds. The constants must state these four points: (a) a `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command; (b) `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and so disables the core wall-time budget that the bare run enforces; (c) when the required result was not observed, record the actual output and set `Result: failed` (the result contradicts the expected outcome) or `Result: blocked` (it could not be obtained, for example because other lanes' findings make `aw attention --check` exit 1), and never `Result: pass`, even when the cause is outside this plan; (d) for the verifier and auditor only, a `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction, so return `CORRECTION_REQUIRED` and name the item. Keep every existing sentence, including the `aw suite` and `python3 -m pytest <test_file>` guidance.
  - Depends on: none
  - Expected outcome: All three rendered prompts, on every host binding (`OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS`, `CODEX_HOST_LABELS`), contain the rule; the in-run and audit requirement 2 to 4 blocks stay identical.
  - Execution state: pending
- [ ] E-05 Add `tests/test_prompt_required_evidence.py` (module marker `pytestmark = pytest.mark.core`, as in `tests/test_production_prompt_writing_standard.py`). For each of the four host label sets, render the execute prompt (`runner_shared.build_prompt`), the in-run verifier prompt, and the audit prompt (`runner_shared.build_verifier_prompt` with `audit=False` and `audit=True`), using the fixture shape of `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite`. Assert on the rendered output, by importing the two E-04 constants rather than repeating their wording, that: the first constant appears in all three prompts; the second constant appears in both verifier renderings and not in the execute prompt; the in-run and audit renderings still have an identical requirement 2 to 4 block; and the existing `aw suite` and `python3 -m pytest <test_file>` guidance is still present. The rendered prompt is the artifact under test, so this falls under the content-verification exception in `GUIDING_PRINCIPLES.md` section 16, and it reads no production source. Show sensitivity: temporarily remove the constant's rendering from one call site, confirm that the new test fails, then restore it.
  - Depends on: E-04
  - Expected outcome: A new core-tier test file that passes with the change and fails when any one rendering of the rule is removed.
  - Execution state: pending
- [ ] E-06 Add one entry under the pending `## 2.0.0` heading of `CHANGELOG.md` in plain prose with no em or en dashes. The entry must say that runner execute and verifier prompts now require each validation item to show the command and result its plan demands, that `aw suite` no longer stands in for a required bare `python3 -m pytest`, and that a validation item without its required result is recorded as failed or blocked, so such a plan stops before it is finalized instead of being marked executed.
  - Depends on: E-04
  - Expected outcome: One CHANGELOG entry that an operator can read to learn why a run may now stop with a plan unfinalized.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py` holds the ONE prompt composer for every host. `runner_shared.build_prompt` and `runner_shared.build_verifier_prompt` are bound per host by `agent_workflows/runners/oc.py`, `agy.py`, `kiro.py` and `codex.py`, which only forward a `HostLabels` value, so one edit reaches all hosts.
- `runner_shared.build_verifier_prompt` delegates `audit=True` to `runner_shared._build_audit_prompt`. Spec `88xer-zeq68` R-14 requires requirements 2, 3 and 4 to be verbatim across the two renderings, and `tests/test_agy_runipd_audit.py` compares the block from "2. **Evidence Table (E-* and V-*)**:" up to "5. **Write " in both renderings.
- `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite` asserts that all three prompts still contain `aw suite` and `python3 -m pytest <test_file>`, so the change adds a rule and keeps that guidance.
- Bare `python3 -m pytest` selects the core tier (`conftest.py::pytest_collection_modifyitems`) and enforces the 30 s wall-time budget (`conftest.py::pytest_sessionfinish`), except when the 1-minute load average exceeds the CPU count or `AW_CORE_BUDGET_ENFORCE=0`. `aw suite` runs the same argv (`suite_cache.SUITE_CHECK_ARGV`) but `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` by default (backlog `46yuz-xit14`).
- Spec `41tav-mey84` (IPD structure and linting) defines `pass` as "required evidence was inspected and supports the expected outcome", and its `pre-transition` checkpoint checks only that every `V-*` reads `Result: pass` with non-empty `Observed evidence`.
- `GUIDING_PRINCIPLES.md` section 11 puts deterministic checks in scripts and judgment in workflows; section 15 targets honest mistakes, not deception; section 16 forbids tests that read production source.
- Run records under `.aw/records/runs/` are gitignored and live only in the primary checkout. A lane worker cannot read them, so this plan's `## Findings` carries the facts the executor needs.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

Facts F-01 to F-05 were read at authoring (2026-12-13) from the primary checkout's run directory `run-20261213T030520Z-131719` (`state.json`, `events.jsonl`, `decisions-and-questions.md`, `outcomes/01-39zuj-qah75-verification.json`, and both rendered prompts under `prompts/`).

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Executed plan `39zuj-qah75` `V-04`; run decisions `D-03`, `D-04` | `V-04` required bare `python3 -m pytest` (0 failures) and `aw attention --check` (exit 0). The executor recorded two `aw suite` runs instead (first: 1 failed, `tests/test_ctrlc_prompt_injection.py::test_consecutive_injections_in_one_attempt_both_hosts[oc]`, 4868 passed; second: 4869 passed, 1 skipped) and `aw attention --check` exit 1 with three findings about other runs' lanes (`31dov-jij72` superseded; `85suh-gof99` and `85suh-gof99_attempt2` stranded). It excused both in `D-03` and `D-04` and set `Result: pass`. `D-03` says the failure was not filed as a backlog item. |
| F-02 | `prompts/01-39zuj-qah75-exec-attempt-1.md` and `prompts/01-39zuj-qah75-verify-attempt-1.md` | Both rendered prompts say "run the FULL suite with `aw suite` (cached when the tree has not changed, bounded worker count); paste its output." Neither says that a `V-*` item's `Required evidence` decides the command or the accepted result. The verifier prompt asks only whether "the recorded observed evidence matches real code and passing tests". |
| F-03 | `outcomes/01-39zuj-qah75-verification.json` | The verifier returned `VERIFIED`. Its `tests_run` lists targeted tests (810 passed), mypy, `aw suite` (4869 passed, exit 0) and pre-transition lint. It ran no bare `python3 -m pytest` and no `aw attention --check`, and it wrote "Executor's recorded attention --check failures concern other runs' lane branches ..., not this change". |
| F-04 | `state.json` item fields; `events.jsonl` event `suite-baseline-skipped` | `integration_signal` is `verifier`. `post_merge_revalidation.reason` reads "validation is ON, so the VERIFIER's verdict is this item's trust signal and a post-merge suite run is deliberately not a second gate". With validation on, no runner-owned suite run took place, so the verifier's judgment was the only check of `V-04`'s content. |
| F-05 | `state.json` `corroboration_*` fields; `agent_workflows/verifier_corroboration.py` module docstring | Corroboration was `corroborated` (4 claimed, 2 matched). That check compares the verifier's claimed commands with its observed tool calls; it does not compare them with the plan's `Required evidence`, and by design it never refuses. |
| F-06 | F-01 to F-04; `suite_cache.build_suite_child_env`; spec `41tav-mey84` definition of `pass` | The execute and verifier prompts name `aw suite` as the full-suite command but do not explicitly say that the `V-*` item's `Required evidence` governs. `aw suite` disables the core wall-time budget, so it cannot produce the bare-run result that `V-04` demanded. Both agents treated other-lane attention findings as acceptable for a `pass`; that result contradicts the spec's definition of `pass`. The cause of their decisions is unknown. E-04 strengthens the prompts; it does not prove that prompt wording caused the original discrepancy or that the change prevents every recurrence. |
| F-07 | `ipd_lint.check_checkpoint` (`pre-transition`); spec `41tav-mey84` pre-transition table; `GUIDING_PRINCIPLES.md` sections 11 and 15 | NOT A DEFECT. The pre-transition lint gate behaves as specified: it checks `Result: pass` and non-empty `Observed evidence`. Whether evidence satisfies a prose demand is a judgment, which the verifier owns. A deterministic matcher would be a proxy check of the kind section 15 rejects. No lint change. |
| F-08 | Authoring-time measurement in this lane at `5da3453b2` (contains `871eb02db`) | `aw attention --check` exited 1 with the same three lane findings as F-01. Bare `python3 -m pytest --collect-only` selected 4870 tests (10232 deselected), consistent with the 4869 passed plus 1 skipped that `aw suite` reported, so the two commands select the same tests and differ in budget enforcement and worker count. E-01 re-measures; these values are not evidence for any `V-*` item. |

## Proposed changes (ordered, validatable)

1. `E-01`: Run bare `python3 -m pytest` and `aw attention --check` on a revision that contains `871eb02db` and capture output plus exit codes.
2. `E-02`: Write the findings record (`aw research new`) with the E-01 results, the run-record facts F-01 to F-05, and the conclusions F-06 and F-07.
3. `E-03`: File, or cite, a backlog carrier for the unfiled `test_ctrlc_prompt_injection` failure.
4. `E-04`: Add the required-evidence rule to the execute, verifier and audit prompts in `agent_workflows/runner_shared.py`.
5. `E-05`: Add `tests/test_prompt_required_evidence.py` covering every host and all three prompts.
6. `E-06`: Add a `CHANGELOG.md` entry.

The rule that E-04 adds decides each `V-*` result as follows:

```mermaid
flowchart TD
    A["Read the V-item Required evidence"] --> B{"Names a specific command?"}
    B -->|Yes| C["Run that command"]
    B -->|No| D["Run aw suite for the full suite"]
    C --> E{"Required result observed?"}
    D --> E
    E -->|Yes| F["Paste output; Result: pass"]
    E -->|"No, result contradicts expected outcome"| G["Paste output; Result: failed"]
    E -->|"No, result could not be obtained"| H["Paste output and reason; Result: blocked"]
    F --> I{"Verifier: pass item shows required command and result?"}
    I -->|Yes| J["VERIFIED"]
    I -->|No| K["CORRECTION_REQUIRED, naming the item"]
```

## Deferred / out of scope (with reason)

- Changing `ipd_lint.check_checkpoint` to compare `Observed evidence` with `Required evidence`: deliberately not done (F-07).
  - Carrier-Declined: The current checkpoint follows the cited specification; this plan strengthens verifier instructions rather than adding a deterministic evidence matcher.
- Making a runner-owned suite run a second gate when validation is on: out of scope. The design in F-04 is a recorded decision, and this plan strengthens the instruction the verifier follows instead.
  - Carrier-Declined: A second gate is not required for the prompt change or for recording the missing observations.
- Fixing the core-tier wall-time budget overrun: owned by Set `corebudget` (orchestrator `71dum-mag86`).
  - Carrier: 71dum-mag86
- Fixing the intermittent `test_ctrlc_prompt_injection` failure: E-03 cites the existing carrier.
  - Carrier: 93xif-jut10
- Resolving the stranded `85suh-gof99` attempts: preserve and resolve the attempts separately, without integrating work that missed its timing requirements.
  - Carrier: 85suh-gof99
- Editing executed plan `39zuj-qah75`: forbidden by the execution contract; E-02 records the new observations separately instead.
  - Carrier-Declined: The executed record must remain unchanged; E-01 and E-02 record current evidence without rewriting history.

## Scope check

- Over-scope: none. `.aw/records/meta/*.jsonl` is declared only for the metadata logs that E-02 and E-03 create, whose id6 values are minted at execution.
- Under-scope: none. Every finding marked as a defect (F-06) has a fixing item (E-04, E-05), and every unfiled failure (F-01) has a carrier item (E-03).

## Required tests / validation

- `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py tests/test_agy_runipd_audit.py tests/test_oc_runipd.py tests/test_runner_prompt_wrappers.py tests/test_driver_prompt_ascii.py tests/test_production_prompt_writing_standard.py` (`V-04`, `V-05`).
- `python3 -m mypy agent_workflows/runner_shared.py` (`V-04`).
- Bare `python3 -m pytest` and `aw suite` (`V-05`); bare `python3 -m pytest` and `aw attention --check` (`V-01`).
- `aw research check-refs`, `aw backlog check`, and `aw sanitize --agent` (`V-02`, `V-03`, `V-06`).

## Spec / documentation sync

- No spec amendment. Spec `88xer-zeq68` R-14 requires requirements 2 to 4 to be verbatim between the in-run and audit renderings; E-04 keeps them identical. Spec `41tav-mey84`'s definition of `pass` is the rule E-04 now states in the prompts; the spec text does not change.
- `CHANGELOG.md` gains one entry (E-06).

## Open questions

### OQ-01: May a V-item that demands `aw attention --check` exit 0 pass when only other lanes' findings make it exit 1?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Resolved from repository evidence, no human decision needed. Spec `41tav-mey84` defines `pass` as "required evidence was inspected and supports the expected outcome", and the execute prompt already says "Do not weaken checks, fabricate evidence". An exit 1 does not support an expected exit 0, whatever its cause, so the item is `blocked` with the output recorded. A plan author who wants a lane-scoped attention check must write that outcome into `Required evidence`. The cost is that such a plan stops before finalization while other lanes are stranded; that is the honest outcome, and the stop names the stranded lanes for the maintainer.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the `git merge-base --is-ancestor 871eb02db HEAD` exit code (0) and the short `HEAD` hash, then, for bare `python3 -m pytest` and for `aw attention --check`, the summary output, every failure or finding line, any core wall-time budget banner, and the exit code captured by `echo rc=$?` directly after the command. This item measures; its accepted outcome is that both results were captured from the named commands, whatever the exit codes. A non-zero exit is not hidden: V-02 checks that each one is explained. `aw suite` output does not satisfy this item.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `quickproof`, then a `grep -n` of the record body showing each of the four required sections: the E-01 outputs and exit codes copied verbatim (compare with V-01), a named cause and carrier for every non-zero exit, the facts F-01 to F-05 with run id `run-20261213T030520Z-131719`, and the F-06 and F-07 conclusions. Paste `git diff --stat <E-01 base>..HEAD -- .aw/records/plans/executed/ .aw/records/meta/39zuj-qah75.jsonl` showing no change to the executed plan or its metadata log, and `aw research check-refs` output showing no dangling citation from the new record.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste the `grep -rl "test_consecutive_injections_in_one_attempt_both_hosts" .aw/records/backlog/` output and either the pre-existing item's `aw show <id6>` or the new item's `aw show <id6>` showing status `open`, work kind `bug`, and `blocks_release: next`. Paste the line of the findings record that cites this id6, and `aw backlog check` output showing no finding for the item.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: for each of `OC_HOST_LABELS`, `AGY_HOST_LABELS`, `KIRO_HOST_LABELS` and `CODEX_HOST_LABELS`, paste a short excerpt of the rendered execute prompt, in-run verifier prompt and audit prompt (rendered with `python3 -c` calling `runner_shared.build_prompt` and `runner_shared.build_verifier_prompt`) that shows points (a) to (c) in all three and point (d) in both verifier renderings, plus `python3 -m mypy agent_workflows/runner_shared.py` (exit 0). Paste the output of `python3 -m pytest tests/test_suite_cache.py tests/test_agy_runipd_audit.py tests/test_oc_runipd.py tests/test_runner_prompt_wrappers.py tests/test_driver_prompt_ascii.py tests/test_production_prompt_writing_standard.py` showing 0 failures, which proves the existing `aw suite` guidance and the R-14 verbatim block still hold.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste `python3 -m pytest tests/test_prompt_required_evidence.py` output showing 0 failures, then the sensitivity demonstration from E-05: the failing output (red) with one rendering of the E-04 rule removed and the passing output (green) after restoring it, plus `git diff --stat` after the restore showing `agent_workflows/runner_shared.py` back to its E-04 state. Paste bare `python3 -m pytest` output with its exit code showing 0 failed tests and the new test file among the selected core tests (`python3 -m pytest --collect-only -q tests/test_prompt_required_evidence.py` count). The accepted outcome for the bare run is 0 failed tests; a non-zero exit with no failed test is accepted only when its core wall-time budget banner is pasted and the banner names no test from `tests/test_prompt_required_evidence.py` among the ten slowest, with the overrun attributed to Set `corebudget` (`71dum-mag86`). Any failed test makes this item `failed`.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: paste the `git diff CHANGELOG.md` hunk showing the one new entry under `## 2.0.0`, and the output of `grep -nP '[\x{2013}\x{2014}]' CHANGELOG.md` restricted to the new lines, showing no em or en dash in them. Paste `aw sanitize --agent` output with `"outcome":"clean"` for the final tree.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Item-Dependencies: none; the measured commit `871eb02db` is already on `main`, so this plan depends on no pending plan. Open questions: `OQ-01` is resolved from repository evidence; none is open. Scope fence (declared `scope_paths` in `.aw/records/meta/41cas-tex81.jsonl`, inspected with `aw show 41cas-tex81`): `agent_workflows/runner_shared.py`, `tests/test_prompt_required_evidence.py`, `CHANGELOG.md`, the new `quickproof` findings record under `.aw/records/research/`, the new backlog item under `.aw/records/backlog/open/` if E-03 files one, and the metadata logs these two records create (plus this plan). Justify any other edit with `--scope-reason` at finalize, and acknowledge a declared path left unmodified (for example the backlog path when E-03 cites an existing item) with `--scope-ack`. Never edit executed plan `39zuj-qah75` or `.aw/records/meta/39zuj-qah75.jsonl`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-06`, and apply this plan's own rule: a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. Commit only scoped changes with `aw commit 41cas-tex81 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` and `aw ipd finalize` (worker-role processes must not invoke them); outside a runner lane, run `aw ipd begin 41cas-tex81 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 41cas-tex81 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass`. Backlog item `66ben-dap73` stays `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 66ben-dap73` and `Blocks-Release: next`).
