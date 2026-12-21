---
id: 37goj-key25
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/37goj-key25.jsonl; use `aw show 37goj-key25`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record the repository-wide attention check for executed plan 80dew-xag29 and establish how its V-04 was finalized as pass

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Executed plan `80dew-xag29` (a documentation plan in Set `renamerevie`) required `aw attention --check` to exit 0 in `V-04`. Its recorded evidence shows that the repository-wide command exited 1, yet `V-04` reads `Result: pass`, and the independent verifier also recorded the exit 1 and returned `VERIFIED`. This plan re-runs the check on a revision that contains the integrated plan, records the real result, names a carrier for each finding that fails the check, and records how the plan was finalized. It concludes, from the evidence in `## Findings`, that no deterministic gate is defective; the defect is the prompt gap that plan `41cas-tex81` repairs. After `41cas-tex81` is executed, this plan confirms that its rule covers this case. Backlog item `41yat-gen18` owns this work; this plan carries its release gate (`blocks_release: next`). Executed plan `80dew-xag29` and its metadata log stay unchanged.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Measure and record

- [x] E-01 In this plan's worktree, confirm that `HEAD` contains integration commit `c34035abb` ("integrate(aw oc run): merge verified lane 80dew-xag29 to main") with `git merge-base --is-ancestor c34035abb HEAD; echo rc=$?` (rc=0), and print the short `HEAD` hash. Then run, in the foreground, each of these three commands, and run `echo rc=$?` directly after each one with no pipe in between: `aw attention --check`, `aw attention --check --agent`, and `aw attention --check 80dew-xag29`. Capture the full output and the exit code of each command.
  - Depends on: none
  - Expected outcome: Three captured command results (output plus exit code) for a revision that contains `c34035abb`, kept for E-02 and E-03.
  - Execution state: performed
- [x] E-02 Create the findings record with `aw research new --research-kind findings --slug doc-plan-attention-evidence --set docproof --priority high --summary "Repository-wide attention-check evidence for executed plan 80dew-xag29 and how its V-04 was finalized as pass" --apply`, then write its body. The body must contain these sections: (1) the commit measured and the E-01 output and exit code of each command, verbatim except that any absolute local path is replaced with a repository-relative path or `<repo>` (say so in the record); (2) a plain statement of whether the `80dew-xag29` `V-04` requirement "`aw attention --check` (exit 0)" was met by this measurement: an exit 1 is unmet, whatever its cause, and the record must say so; (3) the facts in this plan's `## Findings` rows F-01 to F-05, attributed to run `run-20261213T033531Z-1179233`, and the finalization path in the `## Proposed changes` diagram; (4) the conclusion in F-06 (no deterministic gate is defective; the prompt gap is the defect; plan `41cas-tex81` E-04 and E-05 repair it), the frequency measurement in F-07 with its stated limits, and the coordination facts in F-09 with citations of plan `41cas-tex81`, backlog `66ben-dap73`, backlog `98reg-neb32`, and plan `70xoh-mug42`. Do not state a cause for either agent's decision; the cause is unknown. Do not edit executed plan `80dew-xag29` or `.aw/records/meta/80dew-xag29.jsonl`.
  - Depends on: E-01
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` and its metadata log, holding all four sections.
  - Execution state: performed
- [x] E-03 For each finding that E-01's `aw attention --check --agent` output reports with severity `error` or `warning` (the severities that make the command exit 1; `info` does not, per `artifact_core.drift_exit_code`), name one live carrier (`open`, `blocked` or `graduated` backlog item, or a pending plan) in the findings record. For a lane named `aw/lane/<id6>` or `aw/lane/<id6>_attempt<N>`, the plan `<id6>` is the carrier when `aw show <id6>` shows it pending (at authoring, the two stranded `85suh-gof99` lanes belong to pending plan `85suh-gof99`, Set `corebudget`). For any other failing finding with no live carrier, run `aw backlog new --summary "<one line naming the finding location and rule>" --priority medium --work-kind bug --blocks-release next --slug <short-kebab-slug> --body "<the observed output, the measured commit, and 'cause unknown'>" --apply`, and cite the new id6. List each `info` finding in the findings record as non-failing, with no carrier required. Do not integrate, prune, or otherwise change any lane.
  - Depends on: E-02
  - Expected outcome: Every `error` or `warning` finding from E-01 has a live carrier cited by id6 in the findings record; no lane or worktree is changed.
  - Execution state: performed

### Task group 2: Confirm the repair covers this case

- [x] E-04 After plan `41cas-tex81` has reached `executed` (this plan's Item-Dependencies edge), render the execute prompt (`runner_shared.build_prompt`), the in-run verifier prompt (`runner_shared.build_verifier_prompt`), and the audit prompt (`runner_shared.build_verifier_prompt` with `audit=True`) for `runner_shared.OC_HOST_LABELS` with `python3 -c`, using the fixture shape of `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite`. Confirm that each rendering states that a `V-*` item's `Required evidence` decides the accepted result and that an unobserved required result is `Result: failed` or `Result: blocked`, never `Result: pass`, and that the rule names the case of other lanes' findings that make `aw attention --check` exit 1; confirm that both verifier renderings require `CORRECTION_REQUIRED` for a `pass` item that lacks its required result. Run `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py` and capture the summary and exit code. Add a fifth section to the findings record that quotes the matching prompt lines and the test summary and states whether the delivered rule covers the `80dew-xag29` `V-04` case. Run `aw sanitize --agent` on the final tree. If any of these is missing or fails, record that as unmet, set this item `failed`, and name plan `41cas-tex81` in the record; do not edit `agent_workflows/runner_shared.py` in this plan. Otherwise, commit only the scoped paths created or edited by this plan (plus this plan file) via `aw commit 37goj-key25 -- <paths>`.
  - Depends on: E-02, E-03
  - Expected outcome: The findings record shows, from rendered prompts and a passing test run, that the shipped rule covers the `80dew-xag29` case, `aw sanitize --agent` reports `outcome: clean`, and one path-scoped commit lands in the lane worktree; or this item records `failed` if coverage is missing.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `aw attention --check` exits 1 when any finding has a severity other than `info` (`artifact_core.drift_exit_code`). Lane findings get their severity from `attention.lane_drift_severity`: `superseded` and `awaiting-human` lanes are `info`, and `stranded` and `unknown` lanes fail the check. `aw attention --check <id6>` checks only the named artifact.
- Run records under `.aw/records/runs/` are gitignored (`.aw/.gitignore` rule `records/runs/`) and exist only in the primary checkout. A lane worker cannot read them, so this plan's `## Findings` carries the run-record facts the executor needs. The plan author read them read-only from the primary checkout at authoring.
- Spec `41tav-mey84` (IPD structure and linting) defines `pass` as "required evidence was inspected and supports the expected outcome". Its `pre-transition` checkpoint (`ipd_lint.check_checkpoint`) checks only that every `V-*` reads `Result: pass` with non-empty `Observed evidence`.
- `GUIDING_PRINCIPLES.md` section 11 puts deterministic checks in scripts and judgment in workflows; section 15 targets honest mistakes, not deception; section 16 forbids tests that read production source.
- Plan `41cas-tex81` (Set `quickproof`, status `reviewed`, from backlog `66ben-dap73`) owns the runner prompt rule (E-04, E-05) for a sibling case. Its review record decision D-1 says it does not absorb backlog `41yat-gen18`.
- Executed plans are never edited; new observations go into a separate record (execution contract in `AGENTS.md`).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

Facts F-01 to F-05 were read at authoring (2026-12-13) from the primary checkout's run directory `.aw/records/runs/run-20261213T033531Z-1179233/` (`decisions-and-questions.md`, `outcomes/01-80dew-xag29.json`, `outcomes/01-80dew-xag29-verification.json`, `state.json`, `events.jsonl`, and both rendered prompts under `prompts/`), and from tracked files where named.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Executed plan `80dew-xag29` `V-04` (tracked) | `V-04` required "`aw attention --check` (exit 0)". Its `Observed evidence` records `aw attention --check 80dew-xag29` (exit 0) and a repository-wide run that exited 1 with `3 finding(s) detected across 3996 items` (lanes `31dov-jij72` superseded, `85suh-gof99` and `85suh-gof99_attempt2` stranded), cites decision `1-80dew-xag29-D1`, and reads `Result: pass`. |
| F-02 | `decisions-and-questions.md` decision `1-80dew-xag29-D1`; `outcomes/01-80dew-xag29.json` | The executor considered "(a) Integrate or prune the other lanes" and "(b) Record the finding, prove this plan's own view is valid, and continue", chose (b), and set "Human review requested: yes". Its outcome lists `aw attention --check` with `"result": "fail"` and still reports `"disposition": "executed"` with no entry in `questions[]`. A requested human review recorded only in the decisions register did not stop finalization. |
| F-03 | `outcomes/01-80dew-xag29-verification.json` | The verifier returned `VERIFIED`. Its `tests_run` lists `aw attention --check` with `"exit": 1` and the text "none concern 80dew-xag29", and its summary says the check "exits 1, but only on unrelated lanes". It did not return `CORRECTION_REQUIRED` for `V-04`. |
| F-04 | `state.json` item fields; `events.jsonl`; `.aw/records/meta/80dew-xag29.jsonl` seq 10 (tracked) | `integration_signal` is `verifier`; `post_merge_revalidation.reason` reads "validation is ON, so the VERIFIER's verdict is this item's trust signal"; corroboration is `corroborated` (5 claimed, 4 matched). Events record `ipd-finalized` with "controlled non-ff merge integrated to main". The metadata log records the transition "aw oc run self-finalize: 80dew-xag29 verified (set renamerevie, attempt 1)" with `scope_result: within`. |
| F-05 | `prompts/01-80dew-xag29-exec-attempt-1.md`, `prompts/01-80dew-xag29-verify-attempt-1.md` | The execute prompt says "run the FULL suite with `aw suite` (cached when the tree has not changed, bounded worker count)" and "Do not weaken checks, fabricate evidence". The verifier prompt says "Check if the recorded observed evidence matches real code and passing tests." Neither says that a `V-*` item's `Required evidence` decides the accepted result. This is the same gap as plan `41cas-tex81` F-02. |
| F-06 | `ipd_lint.check_checkpoint`; `runner_shared.has_verifier_test_evidence`; `agent_workflows/verifier_corroboration.py` module docstring; `runner_shared.integration_is_earned` docstring; `runner_shared.SuiteCheckResult` docstring | NOT A DETERMINISTIC GATE DEFECT. Each automatic step behaved as specified. The pre-transition lint checks structure only. `has_verifier_test_evidence` proves activity: at authoring, `has_verifier_test_evidence({'verdict':'VERIFIED','tests_run':[{'command':'aw attention --check','exit_code':1}]})` returned `True`. Corroboration "MUST NOT refuse, downgrade, or change a disposition". With validation on, `integration_is_earned` takes the verifier's verdict, and the executor's `tests` self-report is unread by design ("nothing reads it"). The incorrect `pass` came from two agent judgments, both contrary to spec `41tav-mey84`'s definition of `pass`; their cause is unknown. The defect is the prompt gap in F-05, and plan `41cas-tex81` E-04 point (c) names this exact case ("other lanes' findings that make `aw attention --check` exit 1"). This plan therefore adds no code change. |
| F-07 | All `outcomes/*-verification.json` and `outcomes/*.json` files in the primary checkout's run records, read at authoring | FREQUENCY, WITH LIMITS. Of 1424 verifier outcomes, 1411 are `VERIFIED`; 37 of those (in 25 runs, `80dew-xag29` among them) list an `aw check` or `aw attention --check` command with a nonzero exit. This is an upper bound, not a count of incorrect passes: some plans demand only no new findings against a baseline (for example `37mag-nev47` "delta vs .aw/state/37mag-nev47/check-before.json"), and some nonzero exits are expected (in `80dew-xag29` `V-04` itself, `git grep` exit 1 means 0 matches). Of 1749 executor outcomes with disposition `executed`, 3 list a test with result `fail` (`80dew-xag29` and two legacy ids). A deterministic refusal on "nonzero exit in a self-report" would therefore refuse correct work; see the Deferred row. |
| F-08 | Authoring-time measurement in this lane at `bcbeca989` (contains `c34035abb`) | `aw attention --check --agent` exited 1 with 5 findings (2 error, 3 info): `aw/lane/31dov-jij72` and `aw/lane/66ben-dap73` `attention.lane-superseded`, `aw/lane/33neb-cev11` `attention.lane-awaiting-human`, and `aw/lane/85suh-gof99` and `aw/lane/85suh-gof99_attempt2` `attention.lane-stranded`. The two stranded lanes are the error-class findings that cause the exit 1; `85suh-gof99` is a pending plan in Set `corebudget`. `aw attention --check 80dew-xag29` exited 0. E-01 re-measures; these values are not evidence for any `V-*` item. |
| F-09 | Plan `41cas-tex81` and its review record; backlog `66ben-dap73`, `98reg-neb32`; plan `70xoh-mug42` | COORDINATION. `41cas-tex81` (reviewed) records `39zuj-qah75`'s evidence and owns the prompt rule; it leaves `41yat-gen18` open (review D-1). Backlog `66ben-dap73` is `graduated` to `41cas-tex81`. Backlog `98reg-neb32` (open at authoring; now `graduated` to reviewed plan `70xoh-mug42` in Set `idproof`) owns a similar case for executed plan `79soz-mad25` and `aw check`; this plan does not measure or record it. No common cause is assumed among the three cases beyond the shared prompt gap. |

## Proposed changes (ordered, validatable)

1. `E-01`: Run `aw attention --check` (human and `--agent` forms) and `aw attention --check 80dew-xag29` on a revision that contains `c34035abb`; capture output and exit codes.
2. `E-02`: Write the findings record (`aw research new`) with the measurement, the met or unmet statement, the run-record facts, and the F-06 conclusion.
3. `E-03`: Name or file a live carrier for each failing finding.
4. `E-04`: After `41cas-tex81` is executed, confirm from rendered prompts and its test that the shipped rule covers this case, and record the result.

The run finalized `80dew-xag29` along this path (F-02 to F-06). Every check marked automatic passed by design; only the two agent judgments could have stopped it:

```mermaid
flowchart TD
    A["Executor runs aw attention --check: exit 1"] --> B{"Executor judgment: is V-04 met?"}
    B -->|"Chose: other lanes, not this plan (D1)"| C["V-04 written as Result: pass"]
    B -->|"Not chosen: unmet"| X["V-04 failed or blocked; plan stops unfinalized"]
    C --> D["Automatic: pre-transition lint checks pass plus non-empty evidence"]
    D --> E{"Verifier judgment: does evidence meet Required evidence?"}
    E -->|"Chose: unrelated lanes, VERIFIED"| F["Automatic: test-evidence predicate and corroboration pass"]
    E -->|"Not chosen: CORRECTION_REQUIRED"| X
    F --> G["Automatic: integration earned by verifier signal"]
    G --> H["Self-finalize to executed and merge to main"]
```

## Deferred / out of scope (with reason)

- Adding the required-evidence rule to the runner execute, verifier and audit prompts: owned by plan `41cas-tex81` E-04 and E-05; this plan depends on it and confirms coverage in E-04.
  - Carrier: 41cas-tex81
  - Carrier-Evidence: .aw/records/plans/executed/20261212-quickproof-01-41cas-tex81-record-the-missing-v-04-evidence-for-39zuj-qah75-and-make-ru.ipd.md
- Changing `ipd_lint.check_checkpoint` to compare `Observed evidence` with `Required evidence`: deliberately not done (F-06).
  - Carrier-Declined: The checkpoint follows spec `41tav-mey84`; judging evidence against a prose demand is the verifier's job (GUIDING_PRINCIPLES sections 11 and 15).
- Refusing or downgrading a `VERIFIED` verdict, or an executor's `executed` disposition, when its self-report lists a nonzero exit: deliberately not done (F-07).
  - Carrier-Declined: The measured population includes correct work with expected nonzero exits (for example `git grep` exit 1 for 0 matches), so such a check would refuse honest work; corroboration is observational by recorded design.
- Resolving the stranded `85suh-gof99` lanes that make `aw attention --check` exit 1 at authoring: owned by that plan; E-03 cites it, and the lanes stay untouched.
  - Carrier: 85suh-gof99
- Recording evidence for executed plan `79soz-mad25` (`aw check`): owned by backlog `98reg-neb32` (graduated to reviewed plan `70xoh-mug42`, Set `idproof`).
  - Carrier: 98reg-neb32
- Editing executed plan `80dew-xag29` or its metadata log: forbidden by the execution contract; E-02 records the new observations separately.
  - Carrier-Declined: The executed record and its original evidence must remain unchanged.

## Scope check

- Over-scope: none. `.aw/records/meta/*.jsonl` is declared only for the metadata logs that E-02 and E-03 create, whose id6 values are minted at execution, and `.aw/records/backlog/open/*.backlog.md` only for any item E-03 files.
- Under-scope: none. The finding that is a defect (F-05, the prompt gap) has a carrier (`41cas-tex81`) and a coverage check here (E-04); every failing attention finding gets a carrier (E-03).

## Required tests / validation

- `git merge-base --is-ancestor c34035abb HEAD`, `aw attention --check`, `aw attention --check --agent`, and `aw attention --check 80dew-xag29` (`V-01`). These measure; no exit code is required.
- `aw show <findings-id6>`, `aw research check-refs --agent` (filtered in Python to the new record's filename, count 0), and `git status --short` plus `git diff --stat` on the executed plan and its metadata log (`V-02`).
- `aw show <carrier-id6>` for each carrier and `aw backlog check` (`V-03`).
- `aw show 41cas-tex81`, rendered prompts, and `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py` (`V-04`); `aw sanitize --agent` for the final tree (`V-04`).

## Spec / documentation sync

- N/A. This plan changes no behavior and no specification. Spec `41tav-mey84`'s definition of `pass` is the standard applied in E-02; its text does not change.

## Open questions

### OQ-01: Should this plan wait for plan `41cas-tex81` to be executed?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence. Yes: Item-Dependencies is `executed:41cas-tex81`. Backlog `41yat-gen18` asks to repair an established defect with behavioral regression coverage, and F-06 places that repair in `41cas-tex81` E-04 and E-05. This plan is the only plan carrying `From-Backlog: 41yat-gen18`, so under the handoff close rule the item could close `done` as soon as this plan executes. Without the edge, it could close before the repair ships. The cost is that this plan waits while `41cas-tex81` waits on its own `V-05` (core-tier budget, Set `corebudget`).

### OQ-02: Does this plan need a code change of its own?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence. No. F-06 shows that each automatic step behaved as specified, and F-07 shows that a deterministic refusal keyed on nonzero exits would refuse correct work. The only defect found is the prompt gap, which `41cas-tex81` repairs with a behavioral test (`tests/test_prompt_required_evidence.py`). If E-04 finds that the shipped rule does not cover this case, the item fails and names `41cas-tex81`, and `41yat-gen18` stays open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the `git merge-base --is-ancestor c34035abb HEAD` exit code (0) and the short `HEAD` hash, then, for `aw attention --check`, `aw attention --check --agent`, and `aw attention --check 80dew-xag29`, the exact command line, the full output, and the exit code captured by `echo rc=$?` directly after the command. This item measures; its accepted outcome is that all three results were captured from the named commands, whatever the exit codes. V-02 and V-03 check that a nonzero exit is reported as unmet and that each failing finding has a carrier.
  - Observed evidence:
    Absolute local checkout paths in the `aw` re-exec stderr notice are redacted to `<repo>` and `<primary-repo>`.
    ```text
    $ git merge-base --is-ancestor c34035abb HEAD; echo rc=$?
    rc=0
    $ git rev-parse --short HEAD
    7d839fbfd

    $ aw attention --check
    $ echo rc=$?
    aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
    aw attention --check: the view is valid. 4059 items checked, 0 violations.
    rc=0

    $ aw attention --check --agent
    $ echo rc=$?
    aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
    {"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}
    rc=0

    $ aw attention --check 80dew-xag29
    $ echo rc=$?
    aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
    aw attention --check: the view is valid. 1 items checked, 0 violations.
    rc=0
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `docproof`, then `grep -n` output from the record body showing each required section: the E-01 outputs and exit codes copied verbatim apart from path redaction (compare with V-01); the met or unmet statement for the `80dew-xag29` `V-04` attention requirement, which must read unmet if the repository-wide exit was not 0; the F-01 to F-05 facts with run id `run-20261213T033531Z-1179233`; and the F-06, F-07 and F-09 conclusions citing `41cas-tex81`, `66ben-dap73`, `98reg-neb32`, and `70xoh-mug42`. Paste both `git status --short -- .aw/records/plans/executed/ .aw/records/meta/80dew-xag29.jsonl` and `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/plans/executed/ .aw/records/meta/80dew-xag29.jsonl` showing no committed or uncommitted change, and the count of `diagnostics` entries in `aw research check-refs --agent` JSON output whose `location` ends with or contains the new record's filename, showing `0` (repo-wide `aw research check-refs` carries pre-existing unrelated dangling citations and prefixes worktree paths with `.aw/worktrees/<lane>/`).
  - Observed evidence:
    Absolute local checkout paths in `aw` output are redacted to `<repo>` and `<primary-repo>`.
    ```text
    $ aw show 36ban-dew44 --format json | python3 -c 'import json,sys; r=json.load(sys.stdin)["data"]["records"][0]; print(json.dumps({"id6":r["id6"],"type":r["type"],"status":r["status"],"set":r["set"],"path":r["path"],"valid":r["valid"]}, indent=2))'
    {
      "id6": "36ban-dew44",
      "type": "research",
      "status": "active",
      "set": "docproof",
      "path": "research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md",
      "valid": true
    }

    $ aw show 36ban-dew44 | head -n 10
    <repo>/.aw/records/research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md
    ---
    id: 36ban-dew44
    status: active
    ---
    <!-- aw-managed: metadata lives in .aw/records/meta/36ban-dew44.jsonl; use `aw show 36ban-dew44`; agents read .aw/AGENT_QUICKSTART.md -->

    # Repository-wide attention-check evidence for executed plan 80dew-xag29 and how its V-04 was finalized as pass

    ## 1. Combined-revision measurement (plan 37goj-key25 E-01)

    $ grep -n -E '^## |7d839fbfd|c34035abb|4059 items checked|findings":0|1 items checked|rc=0|MET\.|UNMET|run-20261213T033531Z-1179233|F-0[1-7]|F-09|41cas-tex81|66ben-dap73|98reg-neb32|70xoh-mug42' .aw/records/research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md
    9:## 1. Combined-revision measurement (plan 37goj-key25 E-01)
    11:This record captures the repository-wide and artifact-scoped `aw attention --check` measurements for executed Implementation Plan Document (IPD) `80dew-xag29` (Set `renamerevie`, validation item `V-04`). All commands ran in the foreground on 2026-12-20 in the isolated git worktree for plan `37goj-key25` at short commit `7d839fbfd` (full hash `7d839fbfd36b3c9c350afa7402bb064c05dd4939`). Revision `7d839fbfd` contains integration commit `c34035abb` ("integrate(aw oc run): merge verified lane 80dew-xag29 to main"), confirmed by `git merge-base --is-ancestor c34035abb HEAD` exiting `0`. Executed plan `80dew-xag29` and its metadata log (`.aw/records/meta/80dew-xag29.jsonl`) were not edited.
    18:$ git merge-base --is-ancestor c34035abb HEAD; echo rc=$?
    19:rc=0
    21:7d839fbfd
    30:aw attention --check: the view is valid. 4059 items checked, 0 violations.
    31:rc=0
    40:{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}
    41:rc=0
    50:aw attention --check: the view is valid. 1 items checked, 0 violations.
    51:rc=0
    54:## 2. Assessment of 80dew-xag29 V-04 and finding carriers (plan 37goj-key25 E-02 and E-03)
    60:- **Current combined-revision measurement (`7d839fbfd`): MET.** Both `aw attention --check` (`4059 items checked, 0 violations`) and `aw attention --check --agent` (`"outcome":"clean"`, `"findings":0`) exited `0`. The artifact-scoped check `aw attention --check 80dew-xag29` (`1 items checked, 0 violations`) also exited `0`.
    61:- **Rule for non-zero exits (applied to the original run):** An exit `1` from `aw attention --check` is **UNMET**, whatever its cause. During the original execution of `80dew-xag29` (`run-20261213T033531Z-1179233`), the repository-wide command exited `1`, so `V-04`'s requirement was unmet at that time even though the findings concerned other lanes. Recording `Result: pass` on an exit `1` contradicted specification `41tav-mey84`'s definition of `pass` ("required evidence was inspected and supports the expected outcome").
    71:## 3. Original run-record facts and finalization path (run-20261213T033531Z-1179233)
    73:Facts F-01 to F-05 were read at authoring (2026-12-13) from the primary checkout's gitignored run directory `.aw/records/runs/run-20261213T033531Z-1179233/` (`decisions-and-questions.md`, `outcomes/01-80dew-xag29.json`, `outcomes/01-80dew-xag29-verification.json`, `state.json`, `events.jsonl`, and both rendered prompts under `prompts/`) and from the tracked artifacts named below.
    75:- **F-01 (Executed plan `80dew-xag29` `V-04`, tracked):** `V-04` required "`aw attention --check` (exit 0)". Its `Observed evidence` recorded `aw attention --check 80dew-xag29` (exit `0`) and a repository-wide run that exited `1` with `3 finding(s) detected across 3996 items` (lanes `31dov-jij72` superseded; `85suh-gof99` and `85suh-gof99_attempt2` stranded), cited decision `1-80dew-xag29-D1`, and read `Result: pass`.
    76:- **F-02 (`decisions-and-questions.md` decision `1-80dew-xag29-D1`; `outcomes/01-80dew-xag29.json`):** The executor considered "(a) Integrate or prune the other lanes" and "(b) Record the finding, prove this plan's own view is valid, and continue", chose (b), and set "Human review requested: yes". Its outcome JSON listed `aw attention --check` with `"result": "fail"` while still reporting `"disposition": "executed"` and an empty `questions[]`. Recording a human review request only in the decisions register did not stop finalization.
    77:- **F-03 (`outcomes/01-80dew-xag29-verification.json`):** The independent verifier returned `VERIFIED`. Its `tests_run` listed `aw attention --check` with `"exit": 1` and the note "none concern 80dew-xag29", and its summary stated that the check "exits 1, but only on unrelated lanes". The verifier did not return `CORRECTION_REQUIRED` for `V-04`.
    78:- **F-04 (`state.json`, `events.jsonl`, and tracked `.aw/records/meta/80dew-xag29.jsonl` seq 10):** `integration_signal` was `verifier`. `post_merge_revalidation.reason` read "validation is ON, so the VERIFIER's verdict is this item's trust signal". Verifier corroboration recorded `corroborated` (5 claimed, 4 matched). Events recorded `ipd-finalized` with "controlled non-ff merge integrated to main". The metadata log recorded the transition "aw oc run self-finalize: 80dew-xag29 verified (set renamerevie, attempt 1)" with `scope_result: within`.
    79:- **F-05 (`prompts/01-80dew-xag29-exec-attempt-1.md` and `prompts/01-80dew-xag29-verify-attempt-1.md`):** The execute prompt said "run the FULL suite with `aw suite` (cached when the tree has not changed, bounded worker count)" and "Do not weaken checks, fabricate evidence". The verifier prompt said "Check if the recorded observed evidence matches real code and passing tests." Neither prompt stated that a `V-*` item's `Required evidence` decides the accepted result. This is the same prompt gap recorded in plan `41cas-tex81` F-02.
    96:## 4. Analysis, frequency limits, and coordination (F-06, F-07, and F-09)
    98:- **Conclusion (F-06): No deterministic gate is defective; the prompt gap is the defect.** Every automatic step behaved as specified. ... The cause of either agent's decision is unknown; this record does not attribute a cause to either agent. The established defect is the prompt gap in F-05, which executed plan `41cas-tex81` E-04 and E-05 repair with behavioral tests (`tests/test_prompt_required_evidence.py`). Plan `37goj-key25` therefore makes no code change.
    99:- **Frequency measurement with stated limits (F-07):** Across all run records in the primary checkout inspected at authoring, 1,411 of 1,424 verifier outcomes were `VERIFIED`. Thirty-seven of those `VERIFIED` outcomes (across 25 runs, including `80dew-xag29`) listed an `aw check` or `aw attention --check` command with a non-zero exit. ...
    100:- **Coordination (F-09):**
    101:  - **Plan `41cas-tex81` (Set `quickproof`, now `executed`) and backlog `66ben-dap73` (now `done`):** Plan `41cas-tex81` recorded the missing validation evidence for executed plan `39zuj-qah75` and delivered the runner prompt rule (`E-04`) and behavioral tests (`E-05`). Its review decision D-1 kept backlog `41yat-gen18` separate rather than absorbing it.
    102:  - **Backlog `98reg-neb32` (`graduated`) and plan `70xoh-mug42` (Set `idproof`, `approved`):** Own a similar validation-evidence investigation for executed plan `79soz-mad25` and `aw check`. This record does not measure or record `79soz-mad25`.

    $ git status --short -- .aw/records/plans/executed/ .aw/records/meta/80dew-xag29.jsonl
    (empty output; exit=0)
    $ git diff --stat 7d839fbfd..HEAD -- .aw/records/plans/executed/ .aw/records/meta/80dew-xag29.jsonl
    (empty output; exit=0)

    $ aw research check-refs --agent | python3 -c 'import json,sys; doc=json.load(sys.stdin); fn="20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md"; hits=[d for d in doc.get("diagnostics",[]) if fn in str(d.get("location",""))]; print("count:", len(hits)); print("hits:", hits)'
    count: 0
    hits: []
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the list of `error` and `warning` findings from the V-01 `--agent` output and, for each, the carrier's `aw show <id6>` status line showing a live status (a pending plan, or an `open`, `blocked` or `graduated` backlog item), plus the findings-record lines that cite each carrier id6 and list each `info` finding as non-failing. For any backlog item E-03 filed, paste its `aw show <id6>` showing work kind `bug` and `blocks_release: next`. Paste `aw backlog check` output showing no finding for any filed item, and `git status --short` showing that the only changed paths are this plan, the findings record, any filed backlog item, and their metadata logs (no lane or worktree change).
  - Observed evidence:
    V-01 `aw attention --check --agent` output returned `"findings":0` (`0` `error`, `0` `warning`, `0` `info`), so no finding required a live carrier and no backlog item was filed.
    ```text
    $ grep -n -E 'findings":0|Failing findings|Non-failing findings|Change since plan authoring' .aw/records/research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md
    40:{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}
    65:`aw attention --check --agent` on `7d839fbfd` returned `"findings":0`:
    67:- **Failing findings (`error` or `warning` severity):** none (`0` findings). No carrier citation and no new backlog item were required.
    68:- **Non-failing findings (`info` severity):** none (`0` findings). No carrier was required.
    69:- **Change since plan authoring:** At authoring on `bcbeca989` (plan `37goj-key25` finding F-08), `aw attention --check --agent` exited `1` with 2 `error` findings (`aw/lane/85suh-gof99` and `aw/lane/85suh-gof99_attempt2`, `attention.lane-stranded`, owned by plan `85suh-gof99`) and 3 `info` findings (`aw/lane/31dov-jij72` and `aw/lane/66ben-dap73` superseded, plus one awaiting-human lane). None of those findings remain at `7d839fbfd`. Plan `37goj-key25` did not integrate, prune, or modify any lane or worktree.

    $ aw backlog check; echo rc=$?
    aw backlog check: all backlog items conform. 1452 backlog items checked.
    rc=0

    $ git status --short
     M .aw/records/plans/pending/20261213-docproof-01-37goj-key25-record-the-repository-wide-attention-check-for-executed-plan.ipd.md
    ?? .aw/records/meta/36ban-dew44.jsonl
    ?? .aw/records/research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste `aw show 41cas-tex81` showing status `executed`; for the execute, in-run verifier, and audit prompts rendered for `OC_HOST_LABELS`, the lines that state the required-evidence rule, `Result: failed` or `Result: blocked`, and the other-lanes `aw attention --check` case, plus the `CORRECTION_REQUIRED` line in both verifier renderings; the `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py` summary with 0 failures and 0 errors and its exit code (0); the findings-record lines of the fifth section stating that the rule covers the `80dew-xag29` case; `aw sanitize --agent` output with `"outcome":"clean"` for the final tree; and `git show --stat HEAD` after `aw commit 37goj-key25 -- <paths>` showing only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/37goj-key25.jsonl`. If any rendered line is missing or the test run fails, this item is `failed`.
  - Observed evidence:
    ```text
    $ aw show 41cas-tex81 | head -n 6
    <repo>/.aw/records/plans/executed/20261212-quickproof-01-41cas-tex81-record-the-missing-v-04-evidence-for-39zuj-qah75-and-make-ru.ipd.md
    ---
    id: 41cas-tex81
    status: executed
    ---
    <!-- aw-managed: metadata lives in .aw/records/meta/41cas-tex81.jsonl; use `aw show 41cas-tex81`; agents read .aw/AGENT_QUICKSTART.md -->

    Rendered prompts for runner_shared.OC_HOST_LABELS (execute / verify / audit):
    === execute ===
    Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
    === verify ===
       - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
       - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
    === audit ===
       - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
       - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.

    $ python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py; echo rc=$?
    ........................                                                 [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    24 passed in 16.26s
    rc=0

    $ grep -n -E '^## 5\.|Covered\.|24 passed' .aw/records/research/20261220-docproof-01-36ban-dew44-doc-plan-attention-evidence.findings.md
    105:## 5. Confirmation that plan 41cas-tex81's shipped rule covers 80dew-xag29 V-04 (plan 37goj-key25 E-04)
    136:24 passed in 16.26s
    142:**Covered.** The rule shipped by executed plan `41cas-tex81` covers the `80dew-xag29` `V-04` case across all three prompt surfaces (`execute`, in-run `verify`, and `audit`):
    147:4. `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py` passed (`24 passed in 16.26s`, exit `0`).

    $ aw sanitize --agent; echo rc=$?
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12357,"findings":0,"evidence":["leak-scan"],"next":null}
    rc=0

    $ git show --stat HEAD
    commit e4be0356da982e5921bac5ce53e644280f4c1474 (HEAD -> aw/lane/37goj-key25)
    Author: <redacted-author>
    Date:   Sun Dec 20 21:56:41 2026 -0500

        docproof(37goj-key25): record 80dew-xag29 V-04 attention evidence and 41cas-tex81 rule coverage

        AW-Run: run-20261220T232021Z-2962121
        AW-Item: 37goj-key25
        AW-Runner: aw agy run

     .aw/records/meta/36ban-dew44.jsonl                 |   2 +
     ...y-wide-attention-check-for-executed-plan.ipd.md | 165 +++++++++++++++++++--
     ...n-dew44-doc-plan-attention-evidence.findings.md | 148 ++++++++++++++++++
     3 files changed, 301 insertions(+), 14 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 37goj-key25`) and after plan `41cas-tex81` reaches `executed` (Item-Dependencies `executed:41cas-tex81`, OQ-01). Open questions: `OQ-01` and `OQ-02` are resolved from repository evidence; none is open. Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/37goj-key25.jsonl`, inspected with `aw show 37goj-key25`): the new `docproof` findings record under `.aw/records/research/`, any backlog item E-03 files under `.aw/records/backlog/open/`, and the metadata logs these records create (plus this plan and, implicitly, `.aw/records/meta/37goj-key25.jsonl`). Justify any other edit with `--scope-reason` at finalize, and acknowledge a declared path left unmodified (for example the backlog path when E-03 files nothing) with `--scope-ack`. Never edit executed plan `80dew-xag29` or `.aw/records/meta/80dew-xag29.jsonl`, and never integrate, prune, or remove another plan's lane. Honesty rule: you MUST paste actual runner output for every verification claimed in `V-01` through `V-04`; a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. Commit only scoped changes with `aw commit 37goj-key25 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, stop after committing and confirming `aw ipd lint --phase pre-transition` conforms so the runner runs `aw ipd finalize` (worker-role processes must not invoke `aw ipd begin` or `aw ipd finalize`); outside a runner lane, run `aw ipd begin 37goj-key25 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 37goj-key25 --actor <agent/model> --message "<summary>" --apply` after `aw ipd lint --phase pre-transition` conforms, every `E-*` is `performed`, and every `V-*` is `pass` (never use raw `git mv` to `executed/`). Backlog item `41yat-gen18` stays `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 41yat-gen18` and `Blocks-Release: next`).
