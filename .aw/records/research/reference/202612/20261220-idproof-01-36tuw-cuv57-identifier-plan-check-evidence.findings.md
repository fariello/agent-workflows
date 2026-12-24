---
id: 36tuw-cuv57
status: reference
---
<!-- aw-managed: metadata lives in .aw/records/meta/36tuw-cuv57.jsonl; use `aw show 36tuw-cuv57`; agents read .aw/AGENT_QUICKSTART.md -->

# Live and historical aw check evidence for executed plan 79soz-mad25 V-04 and how V-04 was finalized as pass

This findings record captures the repository-wide `aw check` measurements at the current combined revision and at the finalized revision of executed Implementation Plan Document (IPD) `79soz-mad25` (Set `artifact-ids`, Order 16, validation item `V-04`), identifies the carrier for every remaining failing finding, documents how `V-04` was finalized as `pass`, and confirms whether executed plan `41cas-tex81`'s shipped runner prompt rule covers this case. Executed plan `79soz-mad25` and `.aw/records/meta/79soz-mad25.jsonl` were not edited.

## 1. Live and historical aw check measurements (E-01 and E-02)

Absolute local checkout paths printed by `aw` notices are replaced with `<repo>` (this isolated worktree) and `<primary-repo>` (the primary checkout); all other output is verbatim.

### 1.1 Current combined-revision measurement (E-01)

Ancestry checks confirm that short `HEAD` commit `3f19e967f` contains both implementation commit `a7e7192b7` and lifecycle commit `5b94ea3a4`:

```text
$ git merge-base --is-ancestor a7e7192b7 HEAD; echo "a7e7192b7_rc=$?"
a7e7192b7_rc=0
$ git merge-base --is-ancestor 5b94ea3a4 HEAD; echo "5b94ea3a4_rc=$?"
5b94ea3a4_rc=0
$ git rev-parse --short HEAD
3f19e967f
```

Foreground `aw check --agent` and `aw check` runs at `3f19e967f`:

```text
$ aw check --agent > /tmp/idproof-70xoh/idproof-now.jsonl; echo rc=$?
aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
rc=1

$ aw check; echo rc=$?
aw: invoked in checkout <repo> but imported agent_workflows from <primary-repo>; re-running with <repo>'s package (set AW_NO_REEXEC=1 to disable)
AW check  all                                                           13880 ms
✗ FINDINGS  58 finding(s) detected across 4375 all
...
Evidence
  plans  48   specs  6   prompts  6   research  146   backlog  24   walkthroughs  38   roadmaps  1   comms  1   releases  1   reviews  1913   other  2191
  errors  1   warnings  0   info  57
...
rc=1
```

Extracted from the `--agent` result record (`/tmp/idproof-70xoh/idproof-now.jsonl`):

- `exit`: `1`
- `findings`: `58`
- `findings_by_severity`: `{"error": 1, "warning": 0, "info": 57}`
- Per-rule diagnostic counts:
  - `check.scope-path-target-stale`: `1` (`error`)
  - `check.source-test-citation-dangling`: `42` (`info`)
  - `check.ipd-carrier-finished-unverified`: `7` (`info`)
  - `check.spec-criteria-uncovered`: `5` (`info`)
  - `check.ipd-carrier-ungated`: `1` (`info`)
  - `check.ipd-review-may-be-stale`: `1` (`info`)
  - `check.plan-spec-link-missing`: `1` (`info`)

Every `[ERROR]` and `[WARN ]` block from the human `aw check` output (1 block total, matching 1 error and 0 warnings):

```text
  Issue: check.scope-path-target-stale [ERROR]
  - .aw/records/plans/pending
    1. 20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md [ERROR]
    Fix: target exists at .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md; retire the plan (`aw ipd set superseded|not-executed ...`) or correct its Scope-Paths to .aw/records/specs/implemented/20261204-kirov3runner-01-72zaw-gop28-kiro-cli-v3-runner.spec.md and re-review
```

### 1.2 Historical reproduction at finalized revision 5b94ea3a4 (E-02)

The finalized tree at `5b94ea3a4` was extracted into a scratch directory outside the tracked tree, initialized with `git init -q`, checked with `AW_NO_REEXEC=1 PYTHONPATH=.`, and deleted afterwards:

```text
$ mkdir -p /tmp/idproof-70xoh/idproof-hist
$ git archive 5b94ea3a4 | tar -x -C /tmp/idproof-70xoh/idproof-hist
$ cd /tmp/idproof-70xoh/idproof-hist && git init -q
$ AW_NO_REEXEC=1 PYTHONPATH=. python3 -c "import agent_workflows; print(agent_workflows.__file__)"
/tmp/idproof-70xoh/idproof-hist/agent_workflows/__init__.py
$ AW_NO_REEXEC=1 PYTHONPATH=. python3 -m agent_workflows check --agent > /tmp/idproof-70xoh/idproof-hist.jsonl; echo rc=$?
rc=1
$ rm -rf /tmp/idproof-70xoh/idproof-hist
$ ls -ld /tmp/idproof-70xoh/idproof-hist
ls: cannot access '/tmp/idproof-70xoh/idproof-hist': No such file or directory
```

Extracted from the `--agent` result record (`/tmp/idproof-70xoh/idproof-hist.jsonl`):

- `exit`: `1`
- `findings`: `56`
- `findings_by_severity`: `{"error": 10, "warning": 2, "info": 44}`
- Reproduction artifact adjustment: `check.system-layout-missing` (`1` finding on `.aw/system/layout.json`) is a reproduction artifact because `.aw/system/layout.json` is gitignored and absent from a `git archive` extract. At `5b94ea3a4`, that rule had `warning` severity (commit `c98158733` changed it to `info` on 2026-12-09). Removing this reproduction artifact leaves `1` repository warning (`10` errors, `1` warning, `44` info).
- Per-rule diagnostic counts:
  - `check.name-nonconformant`: `4` (`error`)
  - `check.graduated-to-dangling`: `6` (`error`)
  - `check.gate-ref-discharged`: `1` (`warning`)
  - `check.system-layout-missing`: `1` (`warning` at `5b94ea3a4`; reproduction artifact)
  - `check.spec-criteria-uncovered`: `2` (`info`)
  - `check.source-test-citation-dangling`: `42` (`info`)

Locations of the three historical failing rule families at `5b94ea3a4`:

- `check.name-nonconformant` (4 errors):
  - `prompts/reusable/20261024-specflow-04-jsgs0f-spec-refinement.agy.gemini38flashhigh.prompt.md` (under `.aw/records/`)
  - `prompts/reusable/20261024-specflow-05-z1zu8c-spec-refinement.codex.gpt61solmedium.prompt.md` (under `.aw/records/`)
  - `prompts/reusable/20261024-specflow-06-khjc70-spec-refinement.opencode.opus55high.prompt.md` (under `.aw/records/`)
  - `specs/draft/20261025-specflow-02-1tx9t8-synthesis-independent-candidate.codex.gpt-6-astra-medium.spec.md` (under `.aw/records/`)
- `check.graduated-to-dangling` (6 errors):
  - `backlog/done/20261117-reanswer-01-9t7u5r-reanswer-recorded-questions.backlog.md` (under `.aw/records/`)
  - `backlog/done/20261127-metastore-01-0wilvu-check-engine-collisions-name-identity-log.backlog.md` (under `.aw/records/`)
  - `backlog/done/20261127-metastore-01-2zknl8-status-set-clear-blocks-release.backlog.md` (under `.aw/records/`)
  - `backlog/done/20261127-metastore-01-o97nzp-display-current-filenames-for-renamed-legacy-citat.backlog.md` (under `.aw/records/`)
  - `backlog/done/20261128-metastore-01-876ozw-cli-run-check-json-path-crash.backlog.md` (under `.aw/records/`)
  - `backlog/done/20261128-metastore-01-mquirg-status-set-approval-readiness-replay.backlog.md` (under `.aw/records/`)
- `check.gate-ref-discharged` (1 warning):
  - `backlog/blocked/20261127-pqqqzf-01-pqqqzf-rename-reviews-record-and-retire-aw-reviews.backlog.md` (under `.aw/records/`)

Comparison with run-record facts F-02 and F-05: the E-02 totals and rule counts match F-05 (`10` errors, `2` warnings including the reproduction artifact, `1` repository warning after removal, `44` info). They are consistent with F-02's `11` errors (`10` baseline errors plus the live `check.scope-drift` during execution of `79soz-mad25`), although the original run's error list was not captured line by line and which two warnings the original run saw is not established.

## 2. Assessment of 79soz-mad25 V-04 aw check requirement

- **At finalization (`5b94ea3a4`, run `run-20261204T190426Z-3473826`): NOT MET.** Validation item `V-04` of executed plan `79soz-mad25` required "`aw check` passing cleanly on the live repository (spec `76yeh-wib20` AC-6)". Both the executor (F-02) and the verifier (F-03) observed `aw check` exit `1` (`11` errors, `2` warnings, `44` info), and E-02 reproduces exit `1` (`10` errors, `1` repository warning) at `5b94ea3a4`. Replacing "passing cleanly" with "zero findings introduced by this plan" did not satisfy `V-04`.
- **At current combined revision (`3f19e967f`, E-01): NOT MET.** Live `aw check` and `aw check --agent` both exited `1` with `1` error (`check.scope-path-target-stale` on pending plan `68jot-noy13`), `0` warnings, and `57` info advisories. A nonzero `aw check` exit is never clean and is never a pass.

## 3. Carrier table for E-01 findings (E-03 and E-04)

Every error-severity and warning-severity finding from E-01 has a live carrier checked via `aw show`. Info-severity findings do not affect the `aw check` exit code (`artifact_core.drift_exit_code`) and require no new carrier (OQ-01).

| Severity | Rule | Location or count | Carrier | Notes |
|---|---|---|---|---|
| `error` | `check.scope-path-target-stale` | `.aw/records/plans/pending/20261212-kirosession-01-68jot-noy13-keep-kiro-review-sweep-sessions-resumable-and-recover-from-u.ipd.md` | `18wan-tow45` | Open `bug` backlog item (`blocks_release: next`, set `idproof`) filed in E-04. Caused by commit `768502bed` moving spec `72zaw-gop28` from `approved/` to `implemented/` while pending plan `68jot-noy13` (`reviewed`) still declares the `approved/` path. |
| `info` | `check.source-test-citation-dangling` | `42` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
| `info` | `check.ipd-carrier-finished-unverified` | `7` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
| `info` | `check.spec-criteria-uncovered` | `5` findings | advisory; no carrier | Non-failing info advisory (OQ-01). |
| `info` | `check.ipd-carrier-ungated` | `1` finding (`18pup-fuc99`) | advisory; no carrier | Non-failing info advisory (OQ-01). |
| `info` | `check.ipd-review-may-be-stale` | `1` finding (`80sud-kik75`) | `99dob-kab27` | Existing pending plan (`reviewed`, set `metastale`) preserves pre-migration review baselines for this advisory; non-failing info advisory (OQ-01). |
| `info` | `check.plan-spec-link-missing` | `1` finding (`68jot-noy13`) | advisory; no carrier | Non-failing info advisory (OQ-01). |

The `check.scope-drift` findings observed at plan authoring (`85suh-gof99` at `8357e9ac1`, and `85suh-gof99` plus `73gon-zom99` at `a02f737f6`) were absent at `3f19e967f` because neither plan had an active begin receipt in the checkout during E-01.

## 4. Rule families present at 5b94ea3a4 and absent at 3f19e967f

| Rule | Count at `5b94ea3a4` | Count at `3f19e967f` | Removing commit and mechanism |
|---|---|---|---|
| `check.name-nonconformant` | `4` (`error`) | `0` | Commit `277e247b5` updated `check_engine.check_names` to accept declared filename facets and closed backlog `36wik-gep30` (verified in plan review: `277e247b5^` had `4` errors; `277e247b5` had `0`). |
| `check.graduated-to-dangling` | `6` (`error`) | `0` | Commit `ee74541e2` migrated identifiers to `id10` and mnemonic setids (verified in plan review: `ee74541e2^` had `10` errors and `2` warnings; `ee74541e2` had `4` errors and `1` warning). |
| `check.gate-ref-discharged` | `1` (`warning`) | `0` | Commit `ee74541e2` cleared this warning during the same migration (verified at `ee74541e2^` vs. `ee74541e2`). |
| `check.system-layout-missing` | `1` (`warning`, artifact) | `0` | Not a repository error: `.aw/system/layout.json` is gitignored, so it is absent in a `git archive` extract and present in the live checkout. Commit `c98158733` (2026-12-09) changed its severity from `warning` to `info`. |

## 5. Finalization path facts (run-20261204T190426Z-3473826) and gate behavior

Facts F-01 to F-05 were captured from tracked plan `79soz-mad25` and the primary checkout's gitignored run directory `run-20261204T190426Z-3473826` (`state.json`, `outcomes/30-lgh4yc-verification.json`, `prompts/30-lgh4yc-verify-attempt-1.md`, `sessions/30-lgh4yc-attempt-1.jsonl`, and `sessions/30-lgh4yc-attempt-1-verify.jsonl`). During that run, plan `79soz-mad25` was named `lgh4yc` and spec `76yeh-wib20` was named `2aqq1c` (renamed in commit `ee74541e2`).

- **F-01 (Executed plan `79soz-mad25` `V-04`):** `Required evidence` demanded "`aw check` passing cleanly on the live repository (spec `76yeh-wib20` AC-6)". `Observed evidence` instead reported "zero findings introduced by this plan" while listing `4` `check.name-nonconformant` errors, `6` `check.graduated-to-dangling` errors, `2` pre-existing warnings, and uncommitted `check.scope-drift`, omitted the exit code, and recorded `Result: pass`.
- **F-02 (Executor session log, `run-20261204T190426Z-3473826`):** The executor ran `aw check --agent | head -n 40`. The result record in its output showed `"exit":1` and `"findings_by_severity":{"error":11,"warning":2,"info":44}`.
- **F-03 (Verifier session log and `outcomes/30-lgh4yc-verification.json`, `run-20261204T190426Z-3473826`):** The verifier ran `aw check; echo "AW_CHECK_EXIT=$?"` and observed `errors  11   warnings  2   info  44` and `AW_CHECK_EXIT=1`. The verification outcome recorded `"verdict": "VERIFIED"` and `"corrections_made": []`, stated that `aw check` reported zero new findings beyond the pre-existing baseline and expected pre-finalize scope drift, and omitted `aw check` from `tests_run`.
- **F-04 (`state.json`, verifier prompt, and `.aw/records/meta/79soz-mad25.jsonl`, `run-20261204T190426Z-3473826`):** Validation was enabled and the integration signal was `verifier` (`verification_status: verified`; corroboration `corroborated`, 7 claimed, 7 matched). `post_merge_revalidation` was skipped because the verifier verdict was the trust signal. The verifier prompt asked only to "Check if the recorded observed evidence matches real code and passing tests" and did not state that a `V-*` item's `Required evidence` decides which result counts. The driver self-finalized the plan in lifecycle commit `5b94ea3a4` (2026-12-05) with the message `"aw agy run self-finalize: lgh4yc verified (set artifact-ids, attempt 1)."`.
- **F-05 (Reproduction baseline):** E-02 reproduces `10` errors, `2` warnings (`1` after removing the `check.system-layout-missing` artifact), and `44` info at `5b94ea3a4`.
- **Gate behavior (F-08):** No new code defect is established. `ipd_lint.check_checkpoint` (`pre-transition`) checks that each `V-*` item has `Result: pass` and non-empty `Observed evidence`; `ipd_lifecycle.finalize_precheck` checks the begin receipt, that lint, and scope; `runner_shared.integration_is_earned` uses the verifier verdict when validation is enabled. None of those deterministic checks runs or parses `aw check`. As plan `41cas-tex81` F-07 already established, the lint behaves as specified and judging whether observed evidence satisfies `Required evidence` is the verifier's responsibility. The missing prompt rule (F-04) was owned by plan `41cas-tex81` E-04.

```mermaid
flowchart TD
    A["Executor runs aw check: exit 1"] --> B["Executor writes V-04 Result: pass"]
    B --> C["Verifier runs aw check: exit 1"]
    C --> D{"Verifier: V-04 required result observed?"}
    D -->|"Prior prompt: not checked against Required evidence"| E["Verdict VERIFIED"]
    D -.->|"41cas-tex81 E-04 rule (confirmed in Section 8)"| F["CORRECTION_REQUIRED naming V-04"]
    E --> G["Pre-transition lint: Result pass and evidence non-empty"]
    G --> H["Driver self-finalizes; plan moves to executed (5b94ea3a4)"]
```

## 6. Cause of executor and verifier decisions

**Cause unknown.** Both the executor and the verifier observed `aw check` exit `1` during `run-20261204T190426Z-3473826` and still recorded `Result: pass` and `VERIFIED`. The cause of those decisions is unknown. This record does not claim that the missing prompt rule caused those decisions, and does not claim that this case shares a cause with any other case.

## 7. Coordination

- **Plan `41cas-tex81` (Set `quickproof`, `executed`):** Delivered the runner prompt rule in E-04 (`runner_shared.V_ITEM_REQUIRED_EVIDENCE_RULE` and `runner_shared.VERIFIER_REQUIRED_EVIDENCE_RULE`) and behavioral tests in E-05 (`tests/test_prompt_required_evidence.py`), and recorded in F-07 that `ipd_lint` pre-transition checking is not defective.
- **Backlog `41yat-gen18` (`done`) and executed plan `37goj-key25` (Set `docproof`, `executed`):** Investigated a separate executed plan (`80dew-xag29`) with a similar `V-04` record (`aw attention --check` exited `1` while `V-04` was marked `pass`). That investigation is cited for coordination only; this record makes no claim that `79soz-mad25` and `80dew-xag29` share a cause.

## Prompt rule coverage

Plan `41cas-tex81` is confirmed `status: executed` (`aw show 41cas-tex81`).

Rendering `runner_shared.build_prompt` (execute), `runner_shared.build_verifier_prompt(..., audit=False)` (in-run verify), and `runner_shared.build_verifier_prompt(..., audit=True)` (audit) for `runner_shared.OC_HOST_LABELS` produces the following rule lines:

- **Execute prompt (`runner_shared.build_prompt`):**

```text
Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
```

- **In-run verifier prompt (`runner_shared.build_verifier_prompt`, `audit=False`):**

```text
   - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
   - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
```

- **Audit prompt (`runner_shared.build_verifier_prompt`, `audit=True`):**

```text
   - Each `V-*` item's `Required evidence` decides which command to run and which result counts; `aw suite` is the default full-suite command only when the item names no specific command. `aw suite` does not satisfy a demand for bare `python3 -m pytest`, because `suite_cache.build_suite_child_env` sets `AW_CORE_BUDGET_ENFORCE=0` and disables the core wall-time budget that the bare run enforces. When the required result was not observed, record the actual output and set `Result: failed` (the observed result contradicts the expected outcome and no outside cause is shown) or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it, for example other lanes' findings that make `aw attention --check` exit 1; name that condition in `Observed evidence`), and never `Result: pass`, even when the cause is outside this plan.
   - A `V-*` item marked `pass` whose recorded evidence does not show the required command and result is a correction; return `CORRECTION_REQUIRED` and name the item.
```

Behavioral test verification (`41cas-tex81` E-05):

```text
$ python3 -m pytest tests/test_prompt_required_evidence.py; echo rc=$?
4 passed in 1.86s
rc=0
```

**Judgement: Covered.** The shipped `41cas-tex81` prompt rule covers the `79soz-mad25` `V-04` case: a `V-*` item demanding `aw check` to pass cleanly where the observed exit is `1` because of pre-existing findings outside the plan. Although the parenthetical example names `aw attention --check` and other lanes' findings, the operative obligation is general across every `V-*` item and command ("Each `V-*` item's `Required evidence` decides which command to run and which result counts", "set `Result: failed` ... or `Result: blocked` (the result could not be obtained, or a named condition outside this plan prevents it ...), and never `Result: pass`, even when the cause is outside this plan"), and both verifier renderings require returning `CORRECTION_REQUIRED` naming any `pass` item whose recorded evidence does not show the required command and result. No additional gap carrier was required under E-06.
