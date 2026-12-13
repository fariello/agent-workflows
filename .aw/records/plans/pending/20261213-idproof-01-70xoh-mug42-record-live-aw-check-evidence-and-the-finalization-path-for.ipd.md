---
id: 70xoh-mug42
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/70xoh-mug42.jsonl; use `aw show 70xoh-mug42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Record live aw check evidence and the finalization path for executed plan 79soz-mad25 V-04

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Executed plan `79soz-mad25` (Set `artifact-ids`, Order 16) was finalized with `V-04` marked `Result: pass`. `V-04` required "`aw check` passing cleanly on the live repository", but its recorded evidence lists ten pre-existing errors, two warnings, and scope drift, so it does not show a clean `aw check`. This plan measures `aw check` on the current combined revision and on the finalized revision, records each remaining error or warning with its carrier, records how `V-04` was finalized as `pass`, and adds a note to spec `76yeh-wib20` so that this `V-04` is not read as proof that acceptance criterion AC-6 is met. The investigation at authoring established no new code defect: the instruction gap that let both agents record `pass` on a nonzero exit is already carried by plan `41cas-tex81` (E-04). The cause of the agents' decisions is unknown. This plan graduates backlog item `98reg-neb32` and carries its release gate (`blocks_release: next`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Measure

- [ ] E-01 In this plan's worktree, confirm that `HEAD` contains implementation commit `a7e7192b7` and lifecycle commit `5b94ea3a4` (`git merge-base --is-ancestor a7e7192b7 HEAD` and `git merge-base --is-ancestor 5b94ea3a4 HEAD`, each exit 0), and record the short `HEAD` hash. Then run `aw check --agent > <tmp>/idproof-now.jsonl; echo rc=$?` and `aw check; echo rc=$?` in the foreground, with no pipe between the command and `echo rc=$?`. Use a scratch directory outside the tracked tree for `<tmp>` (for example `/tmp/opencode`). From the `--agent` result record, extract `exit`, `findings`, `findings_by_severity`, and a count of diagnostics per `rule`. From the human output, copy every `[ERROR]` and `[WARNING]` line with its `Fix:` line.
  - Depends on: none
  - Expected outcome: The current `aw check` exit code, severity totals, per-rule counts, and every error and warning line, captured for E-03.
  - Execution state: pending
- [ ] E-02 Reproduce `aw check` at the finalized revision `5b94ea3a4`. Extract the tree into a scratch directory outside the tracked tree (`git archive 5b94ea3a4 | tar -x -C <tmp>/idproof-hist`), run `git init -q` in that directory, and run `AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check --agent > <tmp>/idproof-hist.jsonl; echo rc=$?` from inside it. Check that `python3 -c "import agent_workflows; print(agent_workflows.__file__)"`, run from the same directory with the same `PYTHONPATH`, prints a path inside the scratch directory. Extract the same fields as E-01, plus the `location` of every diagnostic whose rule is `check.name-nonconformant`, `check.graduated-to-dangling`, or `check.gate-ref-discharged`. Delete the scratch directory afterwards. The extracted tree lacks gitignored files such as `.aw/system/layout.json`, so record any `check.system-layout-missing` finding as a reproduction artifact rather than a repository finding.
  - Depends on: none
  - Expected outcome: The `aw check` result at `5b94ea3a4`, captured for E-03 and compared there with the run-record facts F-02 and F-05.
  - Execution state: pending

### Task group 2: Record and route

- [ ] E-03 Create the findings record with `aw research new --research-kind findings --slug identifier-plan-check-evidence --set idproof --priority high --summary "Live and historical aw check evidence for executed plan 79soz-mad25 V-04 and how V-04 was finalized as pass" --apply`, then write its body. The body must contain these sections: (1) the E-01 and E-02 commands, exit codes, severity totals, per-rule counts, and error and warning lines, verbatim except that any absolute local path is replaced with a repository-relative path or `<repo>` (say so in the record); (2) a plain statement that `79soz-mad25` `V-04`'s `aw check` requirement was not met at finalization (F-01 to F-03) and whether the E-01 measurement meets it now; a nonzero exit is never described as clean or as a pass; (3) a carrier table with one row for every error-severity and warning-severity finding in E-01, naming the rule, the location, and the carrier id6 (for example `85suh-gof99` for a `check.scope-drift` finding on that plan), and one row per info-severity rule giving its count and either an existing carrier id6 or "advisory; no carrier" (OQ-01); (4) for each rule family present at `5b94ea3a4` but absent now, the commit that removed it where `git log` identifies one (F-06 names `277e247b5` for `check.name-nonconformant`), or "removing commit not identified"; (5) the finalization facts F-01 to F-05, attributed to run `run-20261204T190426Z-3473826`, and the gate behavior in F-08; (6) the statement "cause unknown" for why the executor and the verifier recorded `pass` and `VERIFIED` on an observed exit 1, with no claim of a cause shared with other cases; (7) coordination citations: plan `41cas-tex81` (its E-04 prompt rule and its F-07 finding that the pre-transition lint is not a defect) and backlog `41yat-gen18` (a separate executed plan, `80dew-xag29`, with a similar `V-04` record). Do not edit executed plan `79soz-mad25` or `.aw/records/meta/79soz-mad25.jsonl`.
  - Depends on: E-01, E-02
  - Expected outcome: One new `.findings.md` record under `.aw/records/research/` with its metadata log, holding all seven sections.
  - Execution state: pending
- [ ] E-04 For every error-severity or warning-severity finding in the E-03 carrier table, confirm that a live carrier exists: run `aw show <carrier-id6>` and check that its status is not terminal (a plan in `pending/` with any non-terminal status, or a backlog item `open`, `blocked`, or `graduated`). For each finding with no live carrier, first search for one (`grep -rl "<rule or location>" .aw/records/backlog/ .aw/records/plans/pending/`). If none exists, run `aw backlog new --summary "<one line naming the rule and location>" --priority medium --work-kind bug --blocks-release next --set idproof --slug <short-kebab-slug> --body "<the E-01 finding lines, the measured commit, and 'cause unknown' where the cause is not established>" --apply`. Write each carrier id6 into the E-03 carrier table. File nothing for info-severity findings (OQ-01).
  - Depends on: E-03
  - Expected outcome: Every error-severity and warning-severity finding measured in E-01 has a live carrier named in the findings record, and every carrier this step files is a `bug` item with `blocks_release: next`.
  - Execution state: pending
- [ ] E-05 Append one note to spec `76yeh-wib20` with `aw specs note 76yeh-wib20 --message "<text>"`. The text must say that executed plan `79soz-mad25` `V-04` did not establish a clean `aw check` (its recorded `aw check` exited 1 at finalization), cite the new findings record id6, state the E-01 exit code, and state that the targeted test results of the Set `artifact-ids` plans do not by themselves establish AC-6. The note must not change the spec status, must not claim the spec is or is not complete, and must not edit the `.spec.md` file.
  - Depends on: E-03
  - Expected outcome: One new `note` event in `.aw/records/meta/76yeh-wib20.jsonl`; the spec status stays `approved` and the spec file is unchanged.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `aw check` exit code: `artifact_core.drift_exit_code` returns 1 when any finding has a severity other than `info`, and 0 otherwise. So an `info` finding never makes `aw check` fail, and any `error` or `warning` finding does. Rule severities live in `check_engine` `RuleSpec` entries; for example `check.scope-drift`, `check.name-nonconformant`, and `check.graduated-to-dangling` are `error`, `check.gate-ref-discharged` is `warning`, and `check.system-layout-missing` is `info`.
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
| F-05 | Authoring reproduction at `5b94ea3a4` (method of E-02) | Exit 1; `findings_by_severity` `{"error":10,"warning":2,"info":44}`. Rules: 4 `check.name-nonconformant` (four `specflow` records), 6 `check.graduated-to-dangling` (six `done` backlog items), 1 `check.gate-ref-discharged` (blocked backlog item `pqqqzf`), 2 `check.spec-criteria-uncovered`, 42 `check.source-test-citation-dangling`, and 1 `check.system-layout-missing` (a reproduction artifact, because `.aw/system/layout.json` is gitignored). The run's 11 errors are consistent with these 10 plus the run's own `check.scope-drift`, but the run's error list was not read line by line. |
| F-06 | Authoring measurement in this lane at `8357e9ac1` | Exit 1; `{"error":1,"warning":0,"info":51}`. The one error is `check.scope-drift` on approved plan `85suh-gof99` (Set `corebudget`), which has a live begin receipt in the checkout. Info rules: 42 `check.source-test-citation-dangling`, 5 `check.spec-criteria-uncovered`, 3 `check.ipd-carrier-finished-unverified` (`69nih-xed58`, `83giy-nag36`, `32wub-tic83`), 1 `check.ipd-carrier-ungated` (`18pup-fuc99`). The `check.name-nonconformant` errors are gone; commit `277e247b5` changed `check_engine.check_names` to accept the declared filename facets and closed backlog `36wik-gep30`. The commit that cleared `check.graduated-to-dangling` was not identified. |
| F-07 | F-01 to F-03 | The executor and the verifier each observed `aw check` exit 1 and still recorded `pass` and `VERIFIED`. The cause of those decisions is unknown. Plans `41cas-tex81` (for executed plan `39zuj-qah75`) and backlog `41yat-gen18` (for executed plan `80dew-xag29`) record similar results for other plans; this plan does not infer that the cases share a cause. |
| F-08 | `ipd_lint.check_checkpoint` (`pre-transition`); `ipd_lifecycle.finalize_precheck`; `runner_shared.integration_is_earned`; plan `41cas-tex81` F-07 | NO NEW DEFECT ESTABLISHED. The pre-transition lint checks that each `V-*` reads `Result: pass` with non-empty `Observed evidence`; `finalize_precheck` checks the begin receipt, that lint, and scope; none runs `aw check`. With validation on, the verifier's verdict is the trust signal. Plan `41cas-tex81` F-07 already finds that the lint behaves as specified and that judging evidence is the verifier's job. The instruction gap (F-04) is carried by `41cas-tex81` E-04, whose rule says that a `V-*` item without its required result is `failed` or `blocked`, never `pass`, and that the verifier returns `CORRECTION_REQUIRED` for such an item. This plan changes no code. |
| F-09 | `aw show 76yeh-wib20 --history` | Spec `76yeh-wib20` is `approved`. Its latest note (2026-12-11, `/drain agy-drain-2`) says all ten Set `artifact-ids` plans are executed and the spec is "ready for human transition to implemented". AC-6 names `aw check` among the readers that must read `id10` records. The `79soz-mad25` `V-04` evidence does not show a clean `aw check`, so E-05 records that fact on the spec. |

## Proposed changes (ordered, validatable)

1. `E-01`: Measure `aw check` on the current combined revision.
2. `E-02`: Reproduce `aw check` at the finalized revision `5b94ea3a4`.
3. `E-03`: Write the findings record with both measurements, the carrier table, and the finalization facts.
4. `E-04`: Confirm a live carrier for every error and warning, and file a `bug` carrier where none exists.
5. `E-05`: Append a note to spec `76yeh-wib20`.

The finalization path that F-01 to F-04 and F-08 describe, with the point where the `41cas-tex81` E-04 rule applies:

```mermaid
flowchart TD
    A["Executor runs aw check: exit 1"] --> B["Executor writes V-04 Result: pass"]
    B --> C["Verifier runs aw check: exit 1"]
    C --> D{"Verifier: V-04 required result observed?"}
    D -->|"Not checked against Required evidence"| E["Verdict VERIFIED"]
    D -.->|"41cas-tex81 E-04 rule"| F["CORRECTION_REQUIRED, naming V-04"]
    E --> G["Pre-transition lint: Result pass and evidence non-empty"]
    G --> H["Driver self-finalizes; plan moves to executed"]
```

## Deferred / out of scope (with reason)

- Changing the runner execute and verifier prompts so that `Required evidence` decides which result counts: owned by plan `41cas-tex81` E-04.
  - Carrier: 41cas-tex81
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

- Over-scope: none. `.aw/records/backlog/open/*.backlog.md` and `.aw/records/meta/*.jsonl` are declared only for the records that E-03 and E-04 create (their id6 values are minted at execution) and for the note that E-05 appends to `.aw/records/meta/76yeh-wib20.jsonl`.
- Under-scope: none. No finding establishes a code defect (F-08). Every error or warning that E-01 measures gets a carrier (E-04), and the spec gets the correcting note (E-05).

## Required tests / validation

- `aw check --agent` and `aw check` with exit codes (`V-01`); the `5b94ea3a4` reproduction with exit code (`V-02`).
- `aw show <findings-id6>`, `grep -n` of the findings record, and `aw research check-refs` (`V-03`).
- `aw show <carrier-id6>` for every carrier, and `aw backlog check` (`V-04`).
- `aw show 76yeh-wib20 --history` and `git diff --stat` on the spec file (`V-05`).
- `aw sanitize --agent` on the final tree (`V-03`).
- No code changes, so no test suite run is required.

## Spec / documentation sync

- No spec amendment. E-05 appends a `note` event to the metadata log of spec `76yeh-wib20`; the `.spec.md` file and its status do not change.
- No documentation change: this plan changes no behavior.

## Open questions

### OQ-01: Must every info-severity `aw check` finding have a carrier?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from repository evidence by the plan author, no human decision needed. `artifact_core.drift_exit_code` treats an info finding as advisory: it never makes `aw check` exit nonzero. The backlog item asks to identify remaining findings and their carriers so that a nonzero result is not called a pass. The nonzero result comes only from error and warning findings, so E-04 requires a live carrier for each of those. The findings record still lists every info rule with its count, and names an existing carrier where one exists.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste both `git merge-base --is-ancestor` exit codes (0 for `a7e7192b7` and for `5b94ea3a4`) and the short `HEAD` hash. For `aw check --agent` and for `aw check`, paste the exact command line and the `rc=` line printed directly after it. From the `--agent` result record, paste `exit`, `findings`, `findings_by_severity`, and the per-rule diagnostic counts. From the human output, paste every `[ERROR]` and `[WARNING]` line with its `Fix:` line. This item measures; its accepted outcome is that both results were captured from the named commands, whatever the exit code. A nonzero exit is not hidden: V-03 and V-04 check that each error and warning has a carrier.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste the `git archive` command, the `python3 -c "import agent_workflows; print(agent_workflows.__file__)"` output showing a path inside the scratch directory, the `check --agent` command line, its `rc=` line, `findings_by_severity`, the per-rule counts, and the locations of every `check.name-nonconformant`, `check.graduated-to-dangling`, and `check.gate-ref-discharged` diagnostic. Paste `ls` of the scratch directory after deletion, showing it no longer exists. The accepted outcome is a captured result at `5b94ea3a4`; a result that differs from F-05 is not a failure, but the findings record must state the difference.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `aw show <findings-id6>` showing the new record under `.aw/records/research/` with set `idproof`. Paste `grep -n` output from the record showing each of the seven sections: the E-01 and E-02 results (compare their exit codes and totals with V-01 and V-02), the statement that `V-04`'s requirement was not met at finalization and whether it is met now (an exit 1 must not read as met), the carrier table with one row per error or warning finding from V-01, the removed-rule commits or "removing commit not identified", the facts F-01 to F-05 with run id `run-20261204T190426Z-3473826`, the words "cause unknown", and the citations of `41cas-tex81` and `41yat-gen18`. Paste `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/plans/executed/ .aw/records/meta/79soz-mad25.jsonl` showing no change. Paste `aw research check-refs` output showing no dangling citation from the new record, and `aw sanitize --agent` output with `"outcome":"clean"` for the final tree.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: for every row of the findings record's carrier table that has error or warning severity, paste `aw show <carrier-id6>` output showing a non-terminal status. For every carrier that E-04 filed, the same output must also show work kind `bug`, `blocks_release: next`, and set `idproof`. Paste the carrier-table lines of the findings record, and `aw backlog check` output with exit code showing no finding for any carrier this step filed. If V-01 recorded no error or warning finding, paste the V-01 `findings_by_severity` line instead and state that no carrier was required.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the last two rows of `aw show 76yeh-wib20 --history`, showing one new `note` event whose message names `79soz-mad25` `V-04`, the findings record id6, and the E-01 exit code, and states that targeted test results alone do not establish AC-6. Paste `aw show 76yeh-wib20` showing `status: approved`, and `git diff --stat <E-01 HEAD>..HEAD -- .aw/records/specs/` showing no `.spec.md` change.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`). Item-Dependencies: none; commits `a7e7192b7` and `5b94ea3a4` are already on `main`, and this plan depends on no pending plan. It coordinates with plan `41cas-tex81` and backlog `41yat-gen18` by citation only and does not wait for either. Open questions: `OQ-01` is resolved from repository evidence; none is open. Scope fence (declared `scope_paths` in `.aw/records/meta/70xoh-mug42.jsonl`, inspected with `aw show 70xoh-mug42`): the new `idproof` findings record under `.aw/records/research/`, any new backlog item under `.aw/records/backlog/open/` that E-04 files, the metadata logs those records create, the note appended to `.aw/records/meta/76yeh-wib20.jsonl`, and this plan. Justify any other edit with `--scope-reason` at finalize, and acknowledge a declared path left unmodified (for example the backlog path when E-04 files nothing) with `--scope-ack`. Never edit executed plan `79soz-mad25`, `.aw/records/meta/79soz-mad25.jsonl`, or the `.spec.md` file of spec `76yeh-wib20`. Honesty rule: paste actual command output for every verification claimed in `V-01` through `V-05`; a `V-*` item whose required result was not observed is `failed` or `blocked`, never `pass`. A nonzero `aw check` exit is never described as a pass or as clean. Commit only scoped changes with `aw commit 70xoh-mug42 -- <paths>`; never push. Lifecycle ownership: under a managed runner lane, the runner owns `aw ipd begin` and `aw ipd finalize` (worker-role processes must not invoke them); outside a runner lane, run `aw ipd begin 70xoh-mug42 --actor <agent/model>` before editing and finalize only through `aw ipd finalize 70xoh-mug42 --actor <agent/model> --message "<summary>" --apply` after every `E-*` is `performed` and every `V-*` is `pass`. Backlog item `98reg-neb32` stays open or `graduated` until this plan is executed; then close it `done` through the handoff rule (this plan carries `From-Backlog: 98reg-neb32` and `Blocks-Release: next`).
