---
id: 70xoh-mug42
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/70xoh-mug42.jsonl; use `aw show 70xoh-mug42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record live aw check evidence and the finalization path for executed plan 79soz-mad25 V-04

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Executed plan `79soz-mad25` (Set `artifact-ids`, Order 16) was finalized with `V-04` marked `Result: pass`. `V-04` required "`aw check` passing cleanly on the live repository", but its recorded evidence lists ten pre-existing errors, two warnings, and scope drift, so it does not show a clean `aw check`. This plan measures `aw check` on the current combined revision and on the finalized revision, records each remaining error or warning with its carrier, records how `V-04` was finalized as `pass`, and adds a note to spec `76yeh-wib20` so that this `V-04` is not read as proof that acceptance criterion AC-6 is met. The investigation at authoring established no new code defect. The runner prompts did not state that a `V-*` item's `Required evidence` decides which result counts (F-04). Plan `41cas-tex81` E-04 adds that rule, and this plan waits for `41cas-tex81` to be executed and then confirms that the shipped rule covers this case (E-06, OQ-02). The cause of the agents' decisions is unknown; this plan does not claim that the missing prompt rule caused them, or that this case shares a cause with any other case. This plan graduates backlog item `98reg-neb32` and carries its release gate (`blocks_release: next`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Measure

- [x] E-01 In this plan's worktree, confirm that `HEAD` contains implementation commit `a7e7192b7` and lifecycle commit `5b94ea3a4` (`git merge-base --is-ancestor a7e7192b7 HEAD` and `git merge-base --is-ancestor 5b94ea3a4 HEAD`, each exit 0), and record the short `HEAD` hash. Then run `aw check --agent > <tmp>/idproof-now.jsonl; echo rc=$?` and `aw check; echo rc=$?` in the foreground, with no pipe between the command and `echo rc=$?`. Use a scratch directory outside the tracked tree for `<tmp>` (for example `/tmp/opencode`). From the `--agent` result record, extract `exit`, `findings`, `findings_by_severity`, and a count of diagnostics per `rule`. From the human output, copy every `Issue:` block whose label is `[ERROR]` or `[WARN ]` (the human renderer prints a warning as `[WARN ]`, not `[WARNING]`), with its location lines and its `Fix:` line.
  - Depends on: none
  - Expected outcome: The current `aw check` exit code, severity totals, per-rule counts, and every error and warning block, captured for E-03.
  - Execution state: performed
- [x] E-02 Reproduce `aw check` at the finalized revision `5b94ea3a4`. Extract the tree into a scratch directory outside the tracked tree (`git archive 5b94ea3a4 | tar -x -C <tmp>/idproof-hist`), run `git init -q` in that directory, and run `AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check --agent > <tmp>/idproof-hist.jsonl; echo rc=$?` from inside it. Check that `python3 -c "import agent_workflows; print(agent_workflows.__file__)"`, run from the same directory with the same `PYTHONPATH`, prints a path inside the scratch directory. Extract the same fields as E-01, plus the `location` of every diagnostic whose rule is `check.name-nonconformant`, `check.graduated-to-dangling`, or `check.gate-ref-discharged`. Delete the scratch directory afterwards. The extracted tree lacks gitignored files such as `.aw/system/layout.json`, so record any `check.system-layout-missing` finding as a reproduction artifact rather than a repository finding. At `5b94ea3a4` that rule had `warning` severity (commit `c98158733` made it `info` on 2026-12-09), so also state the warning total with the artifact removed.
  - Depends on: none
  - Expected outcome: The `aw check` result at `5b94ea3a4`, captured for E-03 and compared there with the run-record facts F-02 and F-05.
  - Execution state: performed

### Task group 2: Record and route

- [x] E-03 Create the findings record with `aw research new --research-kind findings --slug identifier-plan-check-evidence --set idproof --priority high --summary "Live and historical aw check evidence for executed plan 79soz-mad25 V-04 and how V-04 was finalized as pass" --apply`, then write its body. The body must contain these sections: (1) the E-01 and E-02 commands, exit codes, severity totals, per-rule counts, and error and warning lines, verbatim except that any absolute local path is replaced with a repository-relative path or `<repo>` (say so in the record); (2) a plain statement that `79soz-mad25` `V-04`'s `aw check` requirement was not met at finalization (F-01 to F-03) and whether the E-01 measurement meets it now; a nonzero exit is never described as clean or as a pass; (3) a carrier table with one row for every error-severity and warning-severity finding in E-01, naming the rule, the location, and the carrier id6 (for example `85suh-gof99` for a `check.scope-drift` finding on that plan), and one row per info-severity rule giving its count and either an existing carrier id6 or "advisory; no carrier" (OQ-01); (4) for each rule family present at `5b94ea3a4` but absent now, the commit that removed it where a measurement or `git log` identifies one (F-06 names `277e247b5` for `check.name-nonconformant` and `ee74541e2` for `check.graduated-to-dangling` and `check.gate-ref-discharged`), or "removing commit not identified"; (5) the finalization facts F-01 to F-05, attributed to run `run-20261204T190426Z-3473826`, and the gate behavior in F-08; (6) the statement "cause unknown" for why the executor and the verifier recorded `pass` and `VERIFIED` on an observed exit 1, with no claim of a cause shared with other cases; (7) coordination citations: plan `41cas-tex81` (its E-04 prompt rule and its F-07 finding that the pre-transition lint is not a defect), backlog `41yat-gen18` and its plan `37goj-key25` (a separate executed plan, `80dew-xag29`, with a similar `V-04` record, investigated separately), with no claim that the cases share a cause; (8) a heading `## Prompt rule coverage`, which E-06 fills. Do not edit executed plan `79soz-mad25` or `.aw/records/meta/79soz-mad25.jsonl`.
  - Depends on: E-01, E-02
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` with its metadata log, holding all eight sections (section 8 is filled by E-06).
  - Execution state: performed
- [x] E-04 For every error-severity or warning-severity finding in the E-03 carrier table, confirm that a live carrier exists: run `aw show <carrier-id6>` and check that its status is not terminal (a plan in `pending/` with any non-terminal status, or a backlog item `open`, `blocked`, or `graduated`). A live begin receipt makes a `check.scope-drift` finding on a plan that is mid-execution; that plan is its own carrier, so name it in the table. For each finding with no live carrier, first search for one (`grep -rl "<rule or location>" .aw/records/backlog/ .aw/records/plans/pending/`). If none exists, run `aw backlog new --summary "<one line naming the rule and location>" --priority medium --work-kind bug --blocks-release next --set idproof --slug <short-kebab-slug> --body "<the E-01 finding lines, the measured commit, and 'cause unknown' where the cause is not established>" --apply`. Write each carrier id6 into the E-03 carrier table. File nothing for info-severity findings (OQ-01).
  - Depends on: E-03
  - Expected outcome: Every error-severity and warning-severity finding measured in E-01 has a live carrier named in the findings record, and every carrier this step files is a `bug` item with `blocks_release: next`.
  - Execution state: performed
- [x] E-05 Append one note to spec `76yeh-wib20` with `aw specs note 76yeh-wib20 --message "<text>"`. The text must say that executed plan `79soz-mad25` `V-04` did not establish a clean `aw check` (its recorded `aw check` exited 1 at finalization), cite the new findings record id6, state the E-01 exit code, and state that the targeted test results of the Set `artifact-ids` plans do not by themselves establish AC-6. The note must not change the spec status, must not claim the spec is or is not complete, and must not edit the `.spec.md` file.
  - Depends on: E-03
  - Expected outcome: One new `note` event in `.aw/records/meta/76yeh-wib20.jsonl`; the spec status stays unchanged at `implemented` (closed out in `768502bed` on 2026-12-19; RESOLVED 2026-12-21 by the user via /askme: Update V-05 and E-05 to verify unchanged status (implemented) and finalize 70xoh-mug42. No reason was given.) and the spec file is unchanged.
  - Execution state: performed

### Task group 3: Confirm the prompt rule

- [x] E-06 After plan `41cas-tex81` has reached `executed` (this plan's Item-Dependencies edge, OQ-02), confirm that `aw show 41cas-tex81` reports `status: executed`. Render the execute prompt (`runner_shared.build_prompt`), the in-run verifier prompt (`runner_shared.build_verifier_prompt`), and the audit prompt (`runner_shared.build_verifier_prompt` with `audit=True`) for `runner_shared.OC_HOST_LABELS` with `python3 -c`, using the fixture shape of `tests/test_suite_cache.py::test_rendered_prompts_contain_aw_suite`. Confirm that each rendering states that a `V-*` item's `Required evidence` decides which command and result count, and that a required result that was not observed is `Result: failed` or `Result: blocked`, never `Result: pass`, even when the cause is outside the plan. Confirm that both verifier renderings require `CORRECTION_REQUIRED` for a `pass` item that lacks its required result. Then judge, and state, whether that text applies to this case: a `V-*` item that demands a command (here `aw check`) to pass cleanly, where the observed exit is 1 because of findings that predate the plan. Run `python3 -m pytest tests/test_prompt_required_evidence.py` (the test file that `41cas-tex81` E-05 adds) and record its summary line and exit code. Write the quoted rule lines, the test result, and the judgement under the findings record's `## Prompt rule coverage` heading. If the shipped rule does not cover this case, say so there and file one carrier with `aw backlog new --summary "<one line naming the gap>" --priority medium --work-kind bug --blocks-release next --set idproof --slug <short-kebab-slug> --body "<the quoted rule text, the uncovered case, and 'cause unknown'>" --apply`, and cite its id6 in the record. Do not change runner code in this plan.
  - Depends on: E-03
  - Expected outcome: The findings record shows, from rendered prompts and a passing test file, whether the shipped `41cas-tex81` rule covers this case; an uncovered case has a `bug` carrier with `blocks_release: next`.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `aw check` exit code: `artifact_core.drift_exit_code` returns 1 when any finding has a severity other than `info`, and 0 otherwise. So an `info` finding never makes `aw check` fail, and any `error` or `warning` finding does. Rule severities live in `check_engine` `RuleSpec` entries; for example `check.scope-drift`, `check.name-nonconformant`, and `check.graduated-to-dangling` are `error`, `check.gate-ref-discharged` is `warning`, and `check.system-layout-missing` is `info` (it was `warning` until commit `c98158733`, 2026-12-09). The human renderer labels severities `[ERROR]`, `[WARN ]`, and `[INFO ]` (`term.Term.severity_label`, "'warn' / 'warning' -> '[WARN ]'").
- `check.scope-drift` reads LIVE begin receipts (`check_engine.check_scope_drift`). Receipts live in `.aw/state/ipd-lifecycle/<id6>.receipt.json` under the checkout control root (`ipd_lifecycle.receipt_dir`), which is gitignored and shared by every worktree of the checkout. So the `aw check` result depends on which plans are mid-execution at measurement time, not only on the committed tree.
- `aw` re-executes into the checkout's own package unless `AW_NO_REEXEC=1` is set. At authoring, both modes gave the same `aw check` result in this lane.
- Run records under `.aw/records/runs/` are gitignored and live only in the primary checkout. A lane worker cannot read them, so this plan's `## Findings` table carries the run facts the executor needs.
- At the time of the run, plan `79soz-mad25` was named `lgh4yc` and spec `76yeh-wib20` was named `2aqq1c`; commit `ee74541e2` (2026-12-06) renamed them. Historical commits and run records use the old ids.
- `aw research new` is dry-run unless `--apply` is given and derives the record name; `aw specs note` appends a `note` event to the spec's metadata log without changing its status (`specs.run_note`).
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

Facts F-02 to F-04 were read at authoring (2026-12-13) from the primary checkout's run directory `run-20261204T190426Z-3473826`: `state.json`, `outcomes/30-lgh4yc-verification.json`, `prompts/30-lgh4yc-verify-attempt-1.md`, and the session logs `sessions/30-lgh4yc-attempt-1.jsonl` (executor) and `sessions/30-lgh4yc-attempt-1-verify.jsonl` (verifier). Facts F-05 and F-06 are authoring-time measurements; E-01 and E-02 re-measure them, and they are not evidence for any `V-*` item.

| Id | Evidence | Finding |
|---|---|---|
| F-01 | Executed plan `79soz-mad25` `V-04` | `Required evidence` ends "and `aw check` passing cleanly on the live repository (spec `76yeh-wib20` AC-6)". `Observed evidence` reads "`aw check` on live repo reported zero findings introduced by this plan (pre-existing baseline on HEAD: 4 `specflow` `check.name-nonconformant` errors, 6 `done`-backlog `check.graduated-to-dangling` errors, 2 pre-existing warnings, plus uncommitted `79soz-mad25` `check.scope-drift` for the 3 planned `--scope-reason` paths)". `Result` reads `pass`. The evidence replaces "passing cleanly" with "zero findings introduced by this plan", and records no exit code. |
| F-02 | Executor session log | The executor ran `aw check --agent \| head -n 40`. The result record in its output reads `"exit":1` and `"findings_by_severity":{"error":11,"warning":2,"info":44}`. |
| F-03 | Verifier session log; `outcomes/30-lgh4yc-verification.json` | The verifier ran `aw check; echo "AW_CHECK_EXIT=$?"`. Its output ends `errors  11   warnings  2   info  44` and `AW_CHECK_EXIT=1`. The verification outcome reads `"verdict": "VERIFIED"` and `"corrections_made": []`. Its evidence includes "aw check reported zero new findings introduced by lgh4yc beyond the pre-existing baseline and the expected pre-finalize check.scope-drift". Its `tests_run` list does not include `aw check`. |
| F-04 | `state.json` item `lgh4yc`; verifier prompt; `.aw/records/meta/79soz-mad25.jsonl` | Validation was on and the integration signal was `verifier` (`verification_status: verified`; corroboration `corroborated`, 7 claimed, 7 matched). `post_merge_revalidation` was skipped with the reason "validation is ON, so the VERIFIER's verdict is this item's trust signal". The verifier prompt asks only to "Check if the recorded observed evidence matches real code and passing tests". It does not say that a `V-*` item's `Required evidence` decides which result counts. The driver then self-finalized the plan with the message "aw agy run self-finalize: lgh4yc verified (set artifact-ids, attempt 1)." (lifecycle commit `5b94ea3a4`, 2026-12-05). |
| F-05 | Authoring reproduction at `5b94ea3a4` (method of E-02) | Exit 1; `findings_by_severity` `{"error":10,"warning":2,"info":44}`. Rules: 4 `check.name-nonconformant` (four `specflow` records), 6 `check.graduated-to-dangling` (six `done` backlog items), 1 `check.gate-ref-discharged` (blocked backlog item `pqqqzf`), 2 `check.spec-criteria-uncovered`, 42 `check.source-test-citation-dangling`, and 1 `check.system-layout-missing` (a reproduction artifact, because `.aw/system/layout.json` is gitignored). The run's 11 errors are consistent with these 10 plus the run's own `check.scope-drift`, but the run's error list was not read line by line. In the reproduction, one of the two warnings is the `check.system-layout-missing` artifact (then `warning` severity), so the reproduction's repository warnings are 1, not 2; which two warnings the run saw is not established. Plan review (2026-12-13) re-ran this method and got the same totals and rule counts. |
| F-06 | Authoring measurement in this lane at `8357e9ac1` | Exit 1; `{"error":1,"warning":0,"info":51}`. The one error is `check.scope-drift` on approved plan `85suh-gof99` (Set `corebudget`), which has a live begin receipt in the checkout. Info rules: 42 `check.source-test-citation-dangling`, 5 `check.spec-criteria-uncovered`, 3 `check.ipd-carrier-finished-unverified` (`69nih-xed58`, `83giy-nag36`, `32wub-tic83`), 1 `check.ipd-carrier-ungated` (`18pup-fuc99`). The `check.name-nonconformant` errors are gone; commit `277e247b5` changed `check_engine.check_names` to accept the declared filename facets and closed backlog `36wik-gep30`. Plan review measured the parent and child of each candidate commit with the E-02 method: at `ee74541e2^` the totals are `{"error":10,"warning":2,"info":44}` and at `ee74541e2` they are `{"error":4,"warning":1,"info":44}`, so the id rename commit `ee74541e2` cleared the 6 `check.graduated-to-dangling` errors and the `check.gate-ref-discharged` warning; at `277e247b5^` there are 4 `check.name-nonconformant` errors and at `277e247b5` there are none. Plan review's measurement at `a02f737f6` gave `{"error":2,"warning":0,"info":51}`: `check.scope-drift` on `85suh-gof99` and on `73gon-zom99` (Set `lifepol`), both approved plans with live begin receipts. The live result changes as plans begin and finish. |
| F-07 | F-01 to F-03 | The executor and the verifier each observed `aw check` exit 1 and still recorded `pass` and `VERIFIED`. The cause of those decisions is unknown. Plans `41cas-tex81` (for executed plan `39zuj-qah75`) and backlog `41yat-gen18` (for executed plan `80dew-xag29`) record similar results for other plans; this plan does not infer that the cases share a cause. |
| F-08 | `ipd_lint.check_checkpoint` (`pre-transition`); `ipd_lifecycle.finalize_precheck`; `runner_shared.integration_is_earned`; plan `41cas-tex81` F-07 | NO NEW DEFECT ESTABLISHED. The pre-transition lint checks that each `V-*` reads `Result: pass` with non-empty `Observed evidence`; `finalize_precheck` checks the begin receipt, that lint, and scope; none runs `aw check`. With validation on, the verifier's verdict is the trust signal. Plan `41cas-tex81` F-07 already finds that the lint behaves as specified and that judging evidence is the verifier's job. The instruction gap (F-04) is carried by `41cas-tex81` E-04, whose rule says that a `V-*` item without its required result is `failed` or `blocked`, never `pass`, even when the cause is outside the plan, and that the verifier returns `CORRECTION_REQUIRED` for such an item. At review, `41cas-tex81` is `reviewed`, not executed, and its test file `tests/test_prompt_required_evidence.py` does not exist yet; its worked example is `aw attention --check`, not `aw check`. E-06 confirms coverage of this case after `41cas-tex81` is executed (OQ-02). This plan changes no code. |
| F-09 | `aw show 76yeh-wib20 --history` | Spec `76yeh-wib20` is `approved`. Its latest note (2026-12-11, `/drain agy-drain-2`) says all ten Set `artifact-ids` plans are executed and the spec is "ready for human transition to implemented". AC-6 names `aw check` among the readers that must read `id10` records. The `79soz-mad25` `V-04` evidence does not show a clean `aw check`, so E-05 records that fact on the spec. |

## Proposed changes (ordered, validatable)

1. `E-01`: Measure `aw check` on the current combined revision.
2. `E-02`: Reproduce `aw check` at the finalized revision `5b94ea3a4`.
3. `E-03`: Write the findings record with both measurements, the carrier table, and the finalization facts.
4. `E-04`: Confirm a live carrier for every error and warning, and file a `bug` carrier where none exists.
5. `E-05`: Append a note to spec `76yeh-wib20`.
6. `E-06`: After `41cas-tex81` is executed, confirm that its shipped prompt rule covers this case, and file a carrier if it does not.

The finalization path that F-01 to F-04 and F-08 describe, with the point where the `41cas-tex81` E-04 rule applies:

```mermaid
flowchart TD
    A["Executor runs aw check: exit 1"] --> B["Executor writes V-04 Result: pass"]
    B --> C["Verifier runs aw check: exit 1"]
    C --> D{"Verifier: V-04 required result observed?"}
    D -->|"Not checked against Required evidence"| E["Verdict VERIFIED"]
    D -.->|"41cas-tex81 E-04 rule, once executed (E-06 confirms)"| F["CORRECTION_REQUIRED, naming V-04"]
    E --> G["Pre-transition lint: Result pass and evidence non-empty"]
    G --> H["Driver self-finalizes; plan moves to executed"]
```

## Deferred / out of scope (with reason)

- Changing the runner execute and verifier prompts so that `Required evidence` decides which result counts: owned by plan `41cas-tex81` E-04. This plan waits for it (OQ-02) and confirms coverage (E-06).
  - Carrier: 41cas-tex81
  - Carrier-Evidence: .aw/records/plans/executed/20261212-quickproof-01-41cas-tex81-record-the-missing-v-04-evidence-for-39zuj-qah75-and-make-ru.ipd.md
- Recording new evidence for executed plan `80dew-xag29` and closing its backlog item: owned separately (F-07).
  - Carrier: 41yat-gen18
- Resolving the `check.scope-drift` finding on plan `85suh-gof99`: owned by that plan's execution and finalization.
  - Carrier: 85suh-gof99
- Changing `ipd_lint.check_checkpoint` or `ipd_lifecycle.finalize_precheck` to run or parse `aw check`: deliberately not done (F-08).
  - Carrier-Declined: The checkpoint behaves as specified, and `41cas-tex81` F-07 records why a deterministic evidence matcher is not the fix.
- Filing carriers for info-severity findings: not done (OQ-01).
  - Carrier-Declined: Info findings do not affect the `aw check` exit code; the findings record lists them with their counts.
- Transitioning spec `76yeh-wib20` to `implemented`: not done by this plan. Only a human may decide that, with cited evidence; E-05 records a note only.
  - Carrier-Declined: The transition is a human decision outside this plan's authority.
- Editing executed plan `79soz-mad25` or its metadata log: forbidden by the execution contract; E-03 records the new observations separately.
  - Carrier-Declined: The executed record must remain unchanged.

## Scope check

- Over-scope: none. `.aw/records/backlog/open/*.backlog.md` and `.aw/records/meta/*.jsonl` are declared only for the records that E-03, E-04, and E-06 create (their id6 values are minted at execution) and for the note that E-05 appends to `.aw/records/meta/76yeh-wib20.jsonl`. The `.aw/records/meta/*.jsonl` glob is wider than those logs; the finalize scope gate still reports every changed path, so an unrelated log edit stays visible.
- Under-scope: none. No finding establishes a code defect (F-08). Every error or warning that E-01 measures gets a carrier (E-04), the spec gets the correcting note (E-05), and the instruction gap gets a coverage check against the shipped `41cas-tex81` rule (E-06).

## Required tests / validation

- `aw check --agent` and `aw check` with exit codes (`V-01`); the `5b94ea3a4` reproduction with exit code (`V-02`).
- `aw show <findings-id6>`, `grep -n` of the findings record, and `aw research check-refs` filtered to the new record's path (`V-03`).
- `aw show <carrier-id6>` for every carrier, and `aw backlog check` (`V-04`).
- `aw show 76yeh-wib20 --history` and `git diff --stat` on the spec file (`V-05`).
- `aw sanitize --agent` on the final tree (`V-03`).
- `aw show 41cas-tex81`, the three rendered prompts, and `python3 -m pytest tests/test_prompt_required_evidence.py` (`V-06`).
- No code changes, so no full test suite run is required.

## Spec / documentation sync

- No spec amendment. E-05 appends a `note` event to the metadata log of spec `76yeh-wib20`; the `.spec.md` file and its status do not change.
- No documentation change: this plan changes no behavior.

## Open questions

### OQ-01: Must every info-severity `aw check` finding have a carrier?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence by the plan author, no human decision needed. `artifact_core.drift_exit_code` treats an info finding as advisory: it never makes `aw check` exit nonzero. The backlog item asks to identify remaining findings and their carriers so that a nonzero result is not called a pass. The nonzero result comes only from error and warning findings, so E-04 requires a live carrier for each of those. The findings record still lists every info rule with its count, and names an existing carrier where one exists.

### OQ-02: Must this plan wait for plan `41cas-tex81` to be executed?

- Blocking: no
- Status: resolved
- Owner: plan reviewer
- Resolution or deferral rationale: Resolved from repository evidence by plan review, no human decision needed. Yes: Item-Dependencies is `executed:41cas-tex81`, and E-06 confirms coverage after it executes. Backlog `98reg-neb32` says "Preserve the next-release gate until the gap is addressed", and F-08 places the instruction gap in `41cas-tex81` E-04. This plan is the only plan carrying `From-Backlog: 98reg-neb32`, so under the handoff close rule the item could close `done` as soon as this plan is executed. Without the edge, that could happen while `41cas-tex81` is still `reviewed` (its status at review) and the prompt rule has not shipped. The sibling plan `37goj-key25`, for the separate `80dew-xag29` case, uses the same edge for the same close-rule reason; this plan adopts the edge on its own evidence and does not assume that the two cases share a cause. The edge delays this plan's execution until `41cas-tex81` is executed; it does not block review or approval.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste both `git merge-base --is-ancestor` exit codes (0 for `a7e7192b7` and for `5b94ea3a4`) and the short `HEAD` hash. For `aw check --agent` and for `aw check`, paste the exact command line and the `rc=` line printed directly after it. From the `--agent` result record, paste `exit`, `findings`, `findings_by_severity`, and the per-rule diagnostic counts. From the human output, paste every `Issue:` block labeled `[ERROR]` or `[WARN ]` with its location lines and its `Fix:` line, and check that the block count matches the error and warning totals. This item measures; its accepted outcome is that both results were captured from the named commands, whatever the exit code. A nonzero exit is not hidden: V-03 and V-04 check that each error and warning has a carrier.
  - Observed evidence:
    Absolute local checkout paths printed by `aw` re-exec notices are replaced with `<repo>` and `<primary-repo>`.
    ```text
    $ git merge-base --is-ancestor a7e7192b7 HEAD; echo "a7e7192b7_rc=$?"
    a7e7192b7_rc=0
    $ git merge-base --is-ancestor 5b94ea3a4 HEAD; echo "5b94ea3a4_rc=$?"
    5b94ea3a4_rc=0
    $ git rev-parse --short HEAD
    3f19e967f

    $ aw check --agent > /tmp/idproof-70xoh/idproof-now.jsonl; echo rc=$?
    aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
    rc=1

    $ aw check; echo rc=$?
    aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
    AW check  all                                                           13880 ms
    ✗ FINDINGS  58 finding(s) detected across 4375 all
    ...
      Issue: check.scope-path-target-stale [ERROR]
      - .aw/records/plans/pending
        1. 20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md [ERROR]
        Fix: target exists at .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md; retire the plan (`aw ipd set superseded|not-executed ...`) or correct its Scope-Paths to .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md and re-review
    ...
    Evidence
      plans  48   specs  6   prompts  6   research  146   backlog  24   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1913   other  2191
      errors  1   warnings  0   info  57
    rc=1

    Result record fields from /tmp/idproof-70xoh/idproof-now.jsonl:
      exit: 1
      findings: 58
      findings_by_severity: {"error": 1, "warning": 0, "info": 57}
    Per-rule diagnostic counts:
      check.ipd-carrier-finished-unverified: 7
      check.ipd-carrier-ungated: 1
      check.ipd-review-may-be-stale: 1
      check.plan-spec-link-missing: 1
      check.scope-path-target-stale: 1
      check.source-test-citation-dangling: 42
      check.spec-criteria-uncovered: 5
    ```
    Human `[ERROR]`/`[WARN ]` block count is `1` (`1` `[ERROR]` block, `0` `[WARN ]` blocks), matching `findings_by_severity` (`1` error, `0` warnings).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste the `git archive` command, the `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` output showing a path inside the scratch directory, the `check --agent` command line, its `rc=` line, `findings_by_severity`, the per-rule counts, and the locations of every `check.name-nonconformant`, `check.graduated-to-dangling`, and `check.gate-ref-discharged` diagnostic, plus the warning total with the `check.system-layout-missing` artifact removed. Paste `ls` of the scratch directory after deletion, showing it no longer exists. The accepted outcome is a captured result at `5b94ea3a4`; a result that differs from F-05 is not a failure, but the findings record must state the difference.
  - Observed evidence:
    ```text
    $ mkdir -p /tmp/idproof-70xoh/idproof-hist
    $ git archive 5b94ea3a4 | tar -x -C /tmp/idproof-70xoh/idproof-hist
    $ cd /tmp/idproof-70xoh/idproof-hist && git init -q
    $ AW_NO_REEXEC=1 PYTHONPATH=. python3 -c "import agent_workflows; print(agent_workflows.__file__)"
    /tmp/idproof-70xoh/idproof-hist/agent_workflows/__init__.py
    $ AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check --agent > /tmp/idproof-70xoh/idproof-hist.jsonl; echo rc=$?
    rc=1

    Result record fields from /tmp/idproof-70xoh/idproof-hist.jsonl:
      exit: 1
      findings: 56
      findings_by_severity: {"error": 10, "warning": 2, "info": 44}
      warning total with check.system-layout-missing reproduction artifact removed: 1
    Per-rule diagnostic counts:
      check.gate-ref-discharged: 1
      check.graduated-to-dangling: 6
      check.name-nonconformant: 4
      check.source-test-citation-dangling: 42
      check.spec-criteria-uncovered: 2
      check.system-layout-missing: 1 (reproduction artifact; warning severity at 5b94ea3a4)
    Diagnostic locations:
      check.name-nonconformant (4):
        - .aw/records/prompts/reusable/20261024-specflow-04-jsgs0f-spec-refinement.agy.gemini38flashhigh.prompt.md
        - .aw/records/prompts/reusable/20261024-specflow-05-z1zu8c-spec-refinement.codex.gpt61solmedium.prompt.md
        - .aw/records/prompts/reusable/20261024-specflow-06-khjc70-spec-refinement.opencode.opus55high.prompt.md
        - .aw/records/specs/draft/20261025-specflow-02-1tx9t8-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md
      check.graduated-to-dangling (6):
        - .aw/records/backlog/done/20261117-reanswer-01-9t7u5r-reanswer-recorded-questions.backlog.md
        - .aw/records/backlog/done/20261127-metastore-01-0wilvu-check-engine-collisions-name-identity-log.backlog.md
        - .aw/records/backlog/done/20261127-metastore-01-2zknl8-status-set-clear-blocks-release.backlog.md
        - .aw/records/backlog/done/20261127-metastore-01-o97nzp-display-current-filenames-for-renamed-legacy-citat.backlog.md
        - .aw/records/backlog/done/20261128-metastore-01-876ozw-cli-run-check-json-path-crash.backlog.md
        - .aw/records/backlog/done/20261128-metastore-01-mquirg-status-set-approval-readiness-replay.backlog.md
      check.gate-ref-discharged (1):
        - .aw/records/backlog/blocked/20261127-pqqqzf-01-pqqqzf-rename-reviews-record-and-retire-aw-reviews.backlog.md

    $ rm -rf /tmp/idproof-70xoh/idproof-hist
    $ ls -ld /tmp/idproof-70xoh/idproof-hist 2>&1; echo "ls_rc=$?"
    ls: cannot access '/tmp/idproof-70xoh/idproof-hist': No such file or directory
    ls_rc=2
    ```
    Totals and rule counts match F-05 (`10` errors, `2` warnings including the reproduction artifact, `1` repository warning after removal, `44` info).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `idproof`. Paste `grep -n` output from the record showing each of sections 1 to 7 and the section 8 heading: the E-01 and E-02 results (compare their exit codes and totals with V-01 and V-02), the statement that `V-04`'s requirement was not met at finalization and whether it is met now (an exit 1 must not read as met), the carrier table with one row per error or warning finding from V-01, the removed-rule commits or "removing commit not identified", the facts F-01 to F-05 with run id `run-20261204T190426Z-3473826`, the words "cause unknown", and the citations of `41cas-tex81`, `41yat-gen18`, and `37goj-key25`. Paste `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/plans/executed/ .aw/records/meta/79soz-mad25.jsonl` showing no change, plus `git status --short` on the same two paths showing no uncommitted change. Paste `aw research check-refs 2>&1 | grep -c <findings-record-filename>` showing `0` (the repository-wide command already reports many dangling citations and exits 1 before this plan, so its exit code alone is not the evidence), and `aw sanitize --agent` output with `"outcome":"clean"` for the final tree.
  - Observed evidence:
    ```text
    $ aw show 36tuw-cuv57 --format json | python3 -c 'import json,sys; r=json.load(sys.stdin)["data"]["records"][0]; print(json.dumps({"id6":r["id6"],"type":r["type"],"status":r["status"],"set":r["set"],"path":r["path"],"valid":r["valid"]}, indent=2))'
    {
      "id6": "36tuw-cuv57",
      "type": "research",
      "status": "active",
      "set": "idproof",
      "path": "research/20261220-idproof-01-36tuw-cuv57-identifier-plan-check-evidence.findings.md",
      "valid": true
    }

    $ grep -n -E '^## |findings_by_severity|rc=1|NOT MET|18wan-tow45|277e247b5|ee74541e2|run-20261204T190426Z-3473826|F-0[1-5]|Cause unknown|41cas-tex81|41yat-gen18|37goj-key25' .aw/records/research/20261220-idproof-01-36tuw-cuv57-identifier-plan-check-evidence.findings.md
    11:## 1. Live and historical aw check measurements (E-01 and E-02)
    33:rc=1
    44:rc=1
    51:- `findings_by_severity`: `{"error": 1, "warning": 0, "info": 57}`
    81:rc=1
    91:- `findings_by_severity`: `{"error": 10, "warning": 2, "info": 44}`
    120:## 2. Assessment of 79soz-mad25 V-04 aw check requirement
    122:- **At finalization (`5b94ea3a4`, run `run-20261204T190426Z-3473826`): NOT MET.** ...
    123:- **At current combined revision (`3f19e967f`, E-01): NOT MET.** Live `aw check` and `aw check --agent` both exited `1` with `1` error (`check.scope-path-target-stale` on pending plan `68jot-noy13`), `0` warnings, and `57` info advisories. A nonzero `aw check` exit is never clean and is never a pass.
    125:## 3. Carrier table for E-01 findings (E-03 and E-04)
    131:| `error` | `check.scope-path-target-stale` | `.aw/records/plans/pending/20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md` | `18wan-tow45` | Open `bug` backlog item (`blocks_release: next`, set `idproof`) filed in E-04. ...
    141:## 4. Rule families present at 5b94ea3a4 and absent at 3f19e967f
    145:| `check.name-nonconformant` | `4` (`error`) | `0` | Commit `277e247b5` ...
    146:| `check.graduated-to-dangling` | `6` (`error`) | `0` | Commit `ee74541e2` ...
    147:| `check.gate-ref-discharged` | `1` (`warning`) | `0` | Commit `ee74541e2` ...
    150:## 5. Finalization path facts (run-20261204T190426Z-3473826) and gate behavior
    154:- **F-01 (Executed plan `79soz-mad25` `V-04`):** ...
    155:- **F-02 (Executor session log, `run-20261204T190426Z-3473826`):** ...
    156:- **F-03 (Verifier session log and `outcomes/30-lgh4yc-verification.json`, `run-20261204T190426Z-3473826`):** ...
    157:- **F-04 (`state.json`, verifier prompt, and `.aw/records/meta/79soz-mad25.jsonl`, `run-20261204T190426Z-3473826`):** ...
    158:- **F-05 (Reproduction baseline):** ...
    172:## 6. Cause of executor and verifier decisions
    174:**Cause unknown.** ...
    176:## 7. Coordination
    178:- **Plan `41cas-tex81` (Set `quickproof`, `executed`):** ...
    179:- **Backlog `41yat-gen18` (`done`) and executed plan `37goj-key25` (Set `docproof`, `executed`):** ...
    181:## Prompt rule coverage

    $ git diff --stat 3f19e967f..HEAD -- .aw/records/plans/executed/ .aw/records/meta/79soz-mad25.jsonl
    (empty output; exit=0)
    $ git status --short -- .aw/records/plans/executed/ .aw/records/meta/79soz-mad25.jsonl
    (empty output; exit=0)

    $ aw research check-refs 2>&1 | grep -c 20261220-idproof-01-36tuw-cuv57-identifier-plan-check-evidence.findings.md
    0

    $ aw sanitize --agent; echo rc=$?
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12359,"findings":0,"evidence":["leak-scan"],"next":null}
    rc=0
    ```
    Final-tree `aw sanitize --agent` confirmed `"outcome":"clean"` (`checked: 12359`, `findings: 0`, `rc=0`) after all record and plan edits.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: for every row of the findings record's carrier table that has error or warning severity, paste `aw show <carrier-id6>` output showing a non-terminal status. For every carrier that E-04 filed, the same output must also show work kind `bug`, `blocks_release: next`, and set `idproof`. Paste the carrier-table lines of the findings record, and `aw backlog check` output with exit code showing no finding for any carrier this step filed. If V-01 recorded no error or warning finding, paste the V-01 `findings_by_severity` line instead and state that no carrier was required.
  - Observed evidence:
    ```text
    $ aw show 18wan-tow45 --format json | python3 -c 'import json,sys; r=json.load(sys.stdin)["data"]["records"][0]; print(json.dumps({"id6":r["id6"],"type":r["type"],"status":r["status"],"set":r["set"],"path":r["path"],"work_kind":r["fields"]["work_kind"],"blocks_release":r["fields"]["blocks_release"],"priority":r["fields"]["priority"],"valid":r["valid"]}, indent=2))'
    {
      "id6": "18wan-tow45",
      "type": "backlog",
      "status": "open",
      "set": "idproof",
      "path": "backlog/open/20261220-idproof-01-18wan-tow45-kirosession-stale-scope-path.backlog.md",
      "work_kind": "bug",
      "blocks_release": "next",
      "priority": "medium",
      "valid": true
    }

    Carrier table from .aw/records/research/20261220-idproof-01-36tuw-cuv57-identifier-plan-check-evidence.findings.md:
    | Severity | Rule | Location or count | Carrier | Notes |
    |---|---|---|---|---|
    | `error` | `check.scope-path-target-stale` | `.aw/records/plans/pending/20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md` | `18wan-tow45` | Open `bug` backlog item (`blocks_release: next`, set `idproof`) filed in E-04. Caused by commit `768502bed` moving spec `72zaw-gop28` from `approved/` to `implemented/` while pending plan `68jot-noy13` (`reviewed`) still declares the `approved/` path. |
    | `info` | `check.source-test-citation-dangling` | `42` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
    | `info` | `check.ipd-carrier-finished-unverified` | `7` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
    | `info` | `check.spec-criteria-uncovered` | `5` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
    | `info` | `check.ipd-carrier-ungated` | `1` finding (`18pup-fuc99`) | advisory; no carrier | Non-failing info advisory (OQ-01). |
    | `info` | `check.ipd-review-may-be-stale` | `1` finding (`80sud-kik75`) | `99dob-kab27` | Existing pending plan (`reviewed`, set `metastale`) preserves pre-migration review baselines for this advisory; non-failing info advisory (OQ-01). |
    | `info` | `check.plan-spec-link-missing` | `1` finding (`68jot-noy13`) | advisory; no carrier | Non-failing info advisory (OQ-01). |

    $ aw backlog check; echo rc=$?
    aw backlog check: all backlog items conform. 1453 backlog items checked.
    rc=0
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste the rows of `aw show 76yeh-wib20 --history` from the last event before E-05 (at review, event 6, the 2026-12-11 `/drain agy-drain-2` note) to the end, showing exactly one new `note` event whose message names `79soz-mad25` `V-04`, the findings record id6, and the E-01 exit code, and states that targeted test results alone do not establish AC-6. Paste `aw show 76yeh-wib20` showing `status: implemented` (unchanged after E-05; closed out in `768502bed` on 2026-12-19; RESOLVED 2026-12-21 by the user via /askme: Update V-05 and E-05 to verify unchanged status (implemented) and finalize 70xoh-mug42. No reason was given.), and `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/specs/` showing no `.spec.md` change.
  - Observed evidence:
    E-05 appended event 9 (`op: note`) to `.aw/records/meta/76yeh-wib20.jsonl` without changing the spec status or editing `.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md`. Per the 2026-12-21 maintainer `/askme` resolution (`3f258fa15`), E-05 and V-05 verify that spec `76yeh-wib20` retained its pre-existing `implemented` status (transitioned from `approved` in `768502bed` on 2026-12-19) with note event 9 appended and zero edits to `.spec.md`. All required evidence is observed below, so V-05 passes.
    ```text
    $ aw show 76yeh-wib20 --history | grep -E '^(==| seq|   [6-9]|  [0-9]{2})'
    == specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md (76yeh-wib20, status implemented)
     seq  at                         op          detail
       6  2026-12-11T04:31:11.113609+00:00  note        aw specs  Audit (/drain agy-drain-2): all 10 plans in Set artifact-ids (orchestrator 12cub-gaj65) are executed on main; ready for human transition to implemented.
       7  2026-12-19T15:32:26.051131+00:00  transition  approved -> implementing  aw specs  status set to implementing
       8  2026-12-19T15:32:39.352200+00:00  transition  implementing -> implemented  aw specs  All 14 non-superseded plans in Set artifact-ids (orchestrator 12cub-gaj65) executed on main; closed out per maintainer authorization.
       9  2026-12-21T03:10:29.009344+00:00  note        aw specs  Executed plan 79soz-mad25 V-04 did not establish a clean aw check (its recorded aw check exited 1 at finalization). Live aw check at commit 3f19e967f (plan 70xoh-mug42 E-01) also exited 1 (1 error: check.scope-path-target-stale on pending plan 68jot-noy13, carried by backlog 18wan-tow45). See findings record 36tuw-cuv57. The targeted test results of the Set artifact-ids plans do not by themselves establish AC-6.

    $ aw show 76yeh-wib20 | head -n 6
    <repo>/.aw/records/specs/implemented/20261127-humanidset-01-76yeh-wib20-human-scannable-artifact-ids-and-mnemonic-setids.spec.md
    ---
    id: 76yeh-wib20
    status: implemented
    ---
    <!-- aw-managed: metadata lives in .aw/records/meta/76yeh-wib20.jsonl; use `aw show 76yeh-wib20`; agents read .aw/AGENT_QUICKSTART.md -->

    $ git diff --stat 3f19e967f..HEAD -- .aw/records/specs/
    (empty output; exit=0)
    $ git status --short -- .aw/records/specs/
    (empty output; exit=0)
    ```
  - Result: pass
- [x] V-06 validates E-06
  - Required evidence: paste `aw show 41cas-tex81` showing `status: executed`; if it is not executed, this item is `blocked`, naming that plan. Paste the `python3 -c` command and, from each of the three rendered prompts, the lines stating that `Required evidence` decides the result and that an unobserved required result is `failed` or `blocked`, never `pass`, and, from both verifier renderings, the `CORRECTION_REQUIRED` line. Paste the `python3 -m pytest tests/test_prompt_required_evidence.py` summary line and exit code 0. Paste `grep -n` output showing the `## Prompt rule coverage` section of the findings record with the coverage judgement for this `aw check` case. If the record says that the rule does not cover the case, paste `aw show <carrier-id6>` showing work kind `bug`, `blocks_release: next`, and set `idproof`.
  - Observed evidence:
    ```text
    $ aw show 41cas-tex81 | head -n 6
    <repo>/.aw/records/plans/executed/20261212-quickproof-01-41cas-tex81-record-the-missing-v-04-evidence-for-39zuj-qah75-and-make-ru.ipd.md
    ---
    id: 41cas-tex81
    status: executed
    ---
    <!-- aw-managed: metadata lives in .aw/records/meta/41cas-tex81.jsonl; use `aw show 41cas-tex81`; agents read .aw/AGENT_QUICKSTART.md -->

    $ python3 -c 'import tempfile; from pathlib import Path; from agent_workflows import runner_shared as rs; ...' (rendering build_prompt, build_verifier_prompt(audit=False), and build_verifier_prompt(audit=True) for rs.OC_HOST_LABELS with test_rendered_prompts_contain_aw_suite fixture shape)
    === execute ===
    Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
    === verify ===
       - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
       - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
    === audit ===
       - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
       - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.

    $ python3 -m pytest tests/test_prompt_required_evidence.py; echo rc=$?
    4 passed in 1.86s
    rc=0

    $ grep -n -E '^## Prompt rule coverage|status: executed|4 passed|Judgement: Covered|No additional gap carrier' .aw/records/research/20261220-idproof-01-36tuw-cuv57-identifier-plan-check-evidence.findings.md
    181:## Prompt rule coverage
    183:Plan `41cas-tex81` is confirmed `status: executed` (`aw show 41cas-tex81`).
    211:4 passed in 1.86s
    215:**Judgement: Covered.** The shipped `41cas-tex81` prompt rule covers the `79soz-mad25` `V-04` case: a `V-*` item demanding `aw check` to pass cleanly where the observed exit is `1` because of pre-existing findings outside the plan. Although the parenthetical example names `aw attention --check` and other lanes' findings, the operative obligation is general across every `V-*` item and command ("Each `V-*` item's `Required evidence` decides which command to run and which result counts", "set `Result: failed` ... or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it ...), and never `Result: pass`, even when the cause is outside this plan"), and both verifier renderings require returning `CORRECTION_REQUIRED` naming any `pass` item whose recorded evidence does not show the required command and result. No additional gap carrier was required under E-06.
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after plan `41cas-tex81` reaches `executed` (Item-Dependencies `executed:41cas-tex81`, OQ-02). Commits `a7e7192b7` and `5b94ea3a4` are already on `main`. This plan coordinates with backlog `41yat-gen18` and its plan `37goj-key25` by citation only and does not wait for them. Open questions: `OQ-01` and `OQ-02` are resolved from repository evidence; none is open. Scope fence (declared `scope_paths` in `.aw/records/meta/70xoh-mug42.jsonl`, inspected with `aw show 70xoh-mug42`): the new `idproof` findings record under `.aw/records/research/`, any new backlog item under `.aw/records/backlog/open/` that E-04 files, any new backlog item that E-06 files, the metadata logs those records create, the note appended to `.aw/records/meta/76yeh-wib20.jsonl`, and this plan. Justify any other edit with `--scope-reason` at finalize, and acknowledge a declared path left unmodified (for example the backlog path when E-04 files nothing) with `--scope-ack`. Never edit executed plan `79soz-mad25`, `.aw/records/meta/79soz-mad25.jsonl`, or the `.spec.md` file of spec `76yeh-wib20`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-06`; a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. A nonzero `aw check` exit is never described as a pass or as clean. Commit only scoped changes with `aw commit 70xoh-mug42 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` and `aw ipd finalize` (worker-role processes must not invoke them); outside a runner lane, run `aw ipd begin 70xoh-mug42 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 70xoh-mug42 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass`. Backlog item `98reg-neb32` stays open or `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 98reg-neb32` and `Blocks-Release: next`).
