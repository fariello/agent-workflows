---
id: 36ban-dew44
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/36ban-dew44.jsonl; use `aw show 36ban-dew44`; agents read .aw/AGENT_QUICKSTART.md -->

# Repository-wide attention-check evidence for executed plan 80dew-xag29 and how its V-04 was finalized as pass

## 1. Combined-revision measurement (plan 37goj-key25 E-01)

This record captures the repository-wide and artifact-scoped `aw attention --check` measurements for executed Implementation Plan Document (IPD) `80dew-xag29` (Set `renamerevie`, validation item `V-04`). All commands ran in the foreground on 2026-12-20 in the isolated git worktree for plan `37goj-key25` at short commit `7d839fbfd` (full hash `7d839fbfd36b3c9c350afa7402bb064c05dd4939`). Revision `7d839fbfd` contains integration commit `c34035abb` ("integrate(aw oc run): merge verified lane 80dew-xag29 to main"), confirmed by `git merge-base --is-ancestor c34035abb HEAD` exiting `0`. Executed plan `80dew-xag29` and its metadata log (`.aw/records/meta/80dew-xag29.jsonl`) were not edited.

Path redaction note: the command outputs below are verbatim except that every absolute local checkout path has been replaced with `<repo>` (the lane worktree) or `<primary-repo>` (the primary checkout).

### Ancestor check and measured revision

```text
$ git merge-base --is-ancestor c34035abb HEAD; echo rc=$?
rc=0
$ git rev-parse --short HEAD
7d839fbfd
```

### Repository-wide human check (`aw attention --check`)

```text
$ aw attention --check
$ echo rc=$?
aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
aw attention --check: the view is valid. 4059 items checked, 0 violations.
rc=0
```

### Repository-wide agent check (`aw attention --check --agent`)

```text
$ aw attention --check --agent
$ echo rc=$?
aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
{"schema":"aw.agent/v1","kind":"result","cmd":"attention","outcome":"clean","exit":0,"verified":true,"complete":true,"findings":0,"evidence":["attention"],"next":null}
rc=0
```

### Artifact-scoped check (`aw attention --check 80dew-xag29`)

```text
$ aw attention --check 80dew-xag29
$ echo rc=$?
aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
aw attention --check: the view is valid. 1 items checked, 0 violations.
rc=0
```

## 2. Assessment of 80dew-xag29 V-04 and finding carriers (plan 37goj-key25 E-02 and E-03)

### Requirement assessment

Executed plan `80dew-xag29` validation item `V-04` required "`aw attention --check` (exit 0)".

- **Current combined-revision measurement (`7d839fbfd`): MET.** Both `aw attention --check` (`4059 items checked, 0 violations`) and `aw attention --check --agent` (`"outcome":"clean"`, `"findings":0`) exited `0`. The artifact-scoped check `aw attention --check 80dew-xag29` (`1 items checked, 0 violations`) also exited `0`.
- **Rule for non-zero exits (applied to the original run):** An exit `1` from `aw attention --check` is **UNMET**, whatever its cause. During the original execution of `80dew-xag29` (`run-20261213T033531Z-1179233`), the repository-wide command exited `1`, so `V-04`'s requirement was unmet at that time even though the findings concerned other lanes. Recording `Result: pass` on an exit `1` contradicted specification `41tav-mey84`'s definition of `pass` ("required evidence was inspected and supports the expected outcome").

### Carriers for E-01 attention findings (E-03)

`aw attention --check --agent` on `7d839fbfd` returned `"findings":0`:

- **Failing findings (`error` or `warning` severity):** none (`0` findings). No carrier citation and no new backlog item were required.
- **Non-failing findings (`info` severity):** none (`0` findings). No carrier was required.
- **Change since plan authoring:** At authoring on `bcbeca989` (plan `37goj-key25` finding F-08), `aw attention --check --agent` exited `1` with 2 `error` findings (`aw/lane/85suh-gof99` and `aw/lane/85suh-gof99_attempt2`, `attention.lane-stranded`, owned by plan `85suh-gof99`) and 3 `info` findings (`aw/lane/31dov-jij72` and `aw/lane/66ben-dap73` superseded, plus one awaiting-human lane). None of those findings remain at `7d839fbfd`. Plan `37goj-key25` did not integrate, prune, or modify any lane or worktree.

## 3. Original run-record facts and finalization path (run-20261213T033531Z-1179233)

Facts F-01 to F-05 were read at authoring (2026-12-13) from the primary checkout's gitignored run directory `.aw/records/runs/run-20261213T033531Z-1179233/` (`decisions-and-questions.md`, `outcomes/01-80dew-xag29.json`, `outcomes/01-80dew-xag29-verification.json`, `state.json`, `events.jsonl`, and both rendered prompts under `prompts/`) and from the tracked artifacts named below.

- **F-01 (Executed plan `80dew-xag29` `V-04`, tracked):** `V-04` required "`aw attention --check` (exit 0)". Its `Observed evidence` recorded `aw attention --check 80dew-xag29` (exit `0`) and a repository-wide run that exited `1` with `3 finding(s) detected across 3996 items` (lanes `31dov-jij72` superseded; `85suh-gof99` and `85suh-gof99_attempt2` stranded), cited decision `1-80dew-xag29-D1`, and read `Result: pass`.
- **F-02 (`decisions-and-questions.md` decision `1-80dew-xag29-D1`; `outcomes/01-80dew-xag29.json`):** The executor considered "(a) Integrate or prune the other lanes" and "(b) Record the finding, prove this plan's own view is valid, and continue", chose (b), and set "Human review requested: yes". Its outcome JSON listed `aw attention --check` with `"result": "fail"` while still reporting `"disposition": "executed"` and an empty `questions[]`. Recording a human review request only in the decisions register did not stop finalization.
- **F-03 (`outcomes/01-80dew-xag29-verification.json`):** The independent verifier returned `VERIFIED`. Its `tests_run` listed `aw attention --check` with `"exit": 1` and the note "none concern 80dew-xag29", and its summary stated that the check "exits 1, but only on unrelated lanes". The verifier did not return `CORRECTION_REQUIRED` for `V-04`.
- **F-04 (`state.json`, `events.jsonl`, and tracked `.aw/records/meta/80dew-xag29.jsonl` seq 10):** `integration_signal` was `verifier`. `post_merge_revalidation.reason` read "validation is ON, so the VERIFIER's verdict is this item's trust signal". Verifier corroboration recorded `corroborated` (5 claimed, 4 matched). Events recorded `ipd-finalized` with "controlled non-ff merge integrated to main". The metadata log recorded the transition "aw oc run self-finalize: 80dew-xag29 verified (set renamerevie, attempt 1)" with `scope_result: within`.
- **F-05 (`prompts/01-80dew-xag29-exec-attempt-1.md` and `prompts/01-80dew-xag29-verify-attempt-1.md`):** The execute prompt said "run the FULL suite with `aw suite` (cached when the tree has not changed, bounded worker count)" and "Do not weaken checks, fabricate evidence". The verifier prompt said "Check if the recorded observed evidence matches real code and passing tests." Neither prompt stated that a `V-*` item's `Required evidence` decides the accepted result. This is the same prompt gap recorded in plan `41cas-tex81` F-02.

The run finalized `80dew-xag29` along the path below. Every automatic check passed by design; only the two agent judgments could have stopped finalization:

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

## 4. Analysis, frequency limits, and coordination (F-06, F-07, and F-09)

- **Conclusion (F-06): No deterministic gate is defective; the prompt gap is the defect.** Every automatic step behaved as specified. The pre-transition lint (`ipd_lint.check_checkpoint`) checks structure only (every `V-*` reads `Result: pass` with non-empty `Observed evidence`). `runner_shared.has_verifier_test_evidence` proves verifier activity rather than exit-code zero (`has_verifier_test_evidence({'verdict':'VERIFIED','tests_run':[{'command':'aw attention --check','exit_code':1}]})` returned `True`). Verifier corroboration (`agent_workflows/verifier_corroboration.py`) is observational by design and must not refuse, downgrade, or change a disposition. When validation is enabled, `runner_shared.integration_is_earned` takes the verifier's verdict, and the executor's `tests` self-report is unread by design (`runner_shared.SuiteCheckResult`). The incorrect `Result: pass` came from two agent judgments (the executor's choice in D1 and the verifier's `VERIFIED` verdict), both contrary to specification `41tav-mey84`'s definition of `pass`. The cause of either agent's decision is unknown; this record does not attribute a cause to either agent. The established defect is the prompt gap in F-05, which executed plan `41cas-tex81` E-04 and E-05 repair with behavioral tests (`tests/test_prompt_required_evidence.py`). Plan `37goj-key25` therefore makes no code change.
- **Frequency measurement with stated limits (F-07):** Across all run records in the primary checkout inspected at authoring, 1,411 of 1,424 verifier outcomes were `VERIFIED`. Thirty-seven of those `VERIFIED` outcomes (across 25 runs, including `80dew-xag29`) listed an `aw check` or `aw attention --check` command with a non-zero exit. That figure is an upper bound, not a count of incorrect passes: some plans require only zero new findings relative to a baseline (for example plan `37mag-nev47`, "delta vs .aw/state/37mag-nev47/check-before.json"), and some non-zero exits are expected (in `80dew-xag29` `V-04` itself, `git grep` exit `1` means zero matches). Across 1,749 executor outcomes with disposition `executed`, 3 listed a test with `"result": "fail"` (`80dew-xag29` and two legacy records). A deterministic refusal keyed on any non-zero exit in a self-report would therefore reject valid work.
- **Coordination (F-09):**
  - **Plan `41cas-tex81` (Set `quickproof`, now `executed`) and backlog `66ben-dap73` (now `done`):** Plan `41cas-tex81` recorded the missing validation evidence for executed plan `39zuj-qah75` and delivered the runner prompt rule (`E-04`) and behavioral tests (`E-05`). Its review decision D-1 kept backlog `41yat-gen18` separate rather than absorbing it.
  - **Backlog `98reg-neb32` (`graduated`) and plan `70xoh-mug42` (Set `idproof`, `approved`):** Own a similar validation-evidence investigation for executed plan `79soz-mad25` and `aw check`. This record does not measure or record `79soz-mad25`.
  - **Shared-cause limit:** No common cause is assumed among the three cases (`39zuj-qah75`, `80dew-xag29`, and `79soz-mad25`) beyond the shared runner prompt gap.

## 5. Confirmation that plan 41cas-tex81's shipped rule covers 80dew-xag29 V-04 (plan 37goj-key25 E-04)

Plan `41cas-tex81` reached status `executed` (`aw show 41cas-tex81` confirms `status: executed`). Rendering the execute prompt (`runner_shared.build_prompt`), the in-run verifier prompt (`runner_shared.build_verifier_prompt`), and the audit prompt (`runner_shared.build_verifier_prompt(..., audit=True)`) for `runner_shared.OC_HOST_LABELS` using the fixture shape from `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite` produced the following matching lines.

### Matching lines in the execute prompt (`runner_shared.build_prompt`)

```text
Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
```

### Matching lines in the in-run verifier prompt (`runner_shared.build_verifier_prompt`)

```text
   - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
   - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
```

### Matching lines in the audit prompt (`runner_shared.build_verifier_prompt(..., audit=True)`)

```text
   - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
   - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
```

### Behavioral test run

```text
$ python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py; echo rc=$?
........................                                                 [100%]
============================== SLOW TESTS REPORT ===============================
0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
24 passed in 16.26s
rc=0
```

### Coverage conclusion

**Covered.** The rule shipped by executed plan `41cas-tex81` covers the `80dew-xag29` `V-04` case across all three prompt surfaces (`execute`, in-run `verify`, and `audit`):

1. All three prompts state that each `V-*` item's `Required evidence` decides which command to run and which result counts.
2. All three prompts require `Result: failed` or `Result: blocked` (never `Result: pass`) when the required result was not observed, even when the cause is outside the plan, and name the exact `80dew-xag29` scenario ("for example other lanes' findings that make `aw attention --check` exit 1").
3. Both verifier prompts (in-run and audit) require returning `CORRECTION_REQUIRED` and naming the item whenever a `V-*` item marked `pass` lacks the required command and result in its recorded evidence.
4. `python3 -m pytest tests/test_prompt_required_evidence.py tests/test_suite_cache.py` passed (`24 passed in 16.26s`, exit `0`).

