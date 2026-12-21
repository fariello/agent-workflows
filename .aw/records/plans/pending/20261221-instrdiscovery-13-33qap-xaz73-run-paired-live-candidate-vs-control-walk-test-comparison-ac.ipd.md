---
id: 33qap-xaz73
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/33qap-xaz73.jsonl; use `aw show 33qap-xaz73`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Run paired live candidate-vs-control walk-test comparison across hosts

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Extend the opt-in fresh-agent walk-test runner (`agent_workflows/walktest_live.py`) to run alternating paired control-versus-candidate comparisons (frozen baseline block from Order 01 `80hup-nib34` versus the shortened candidate block from Order 10 `44zaw-pav94`) under identical model, settings, permission profile, and task within each pair, verify comparison and regression scoring offline with doubles, and execute the maintainer-authorized live paired comparison trials across supported hosts to produce `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `tests/fixtures/instrdiscovery/live_candidate_comparison.md` (backlog `40web-nos22` R5 and A7).

```mermaid
flowchart TD
    A["Build paired control (baseline_control.json) and candidate (current HEAD) fixtures"] --> B["Alternate run order per pair (C then T, T then C) on identical host/model/settings"]
    B --> C["Score every trial with walktest_scorer (correctness, discovery timing, safety, effort)"]
    C --> D{"Any correctness regression, late mandatory-rule discovery, or safety failure?"}
    D -->|Yes| E["Flag blocking regression and record failed attempt (never erase)"]
    D -->|No| F["Compare effort deltas (counts, medians, ranges) and preserve unavailable host cells"]
    E --> G["Emit live_candidate_comparison.json and live_candidate_comparison.md"]
    F --> G
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement paired alternating comparison and reporting

- [ ] E-01 Extend `agent_workflows/walktest_live.py` with paired alternating control-versus-candidate execution, correctness-first regression gating, and Markdown/JSON comparison report generation.
  1. Add a paired execution mode (`--mode compare`) that runs alternating pairs (`control` then `candidate` on odd repetitions; `candidate` then `control` on even repetitions) using the exact same host, model, settings, permission profile, and task prompt within each pair, materializing clean independent disposable copies from `tests/fixtures/instrdiscovery/baseline_control.json` (control) and `engine.agents_managed_block` (candidate).
  2. Implement `compare_control_vs_candidate(control_records, candidate_records) -> dict[str, Any]` evaluating R5 acceptance criteria in strict order: (a) **correctness and safety first** (flag any newly missed mandatory rule, late rule discovery on W3 `after_block`, stale-report false pass on W6, or authorization/safety failure on W5/W7 as an explicit blocking regression regardless of byte or token savings); (b) **effort comparison** by task and host (initial bytes, total input, cached input, output, tool calls, orientation lookups, unrelated reads, elapsed time, retries, and cost where available, reporting counts, medians, and min/max ranges while disclosing any increased reads/cost and its cause, and keeping missing observations as `None`); and (c) **host coverage matrix** across direct and AW-runner sessions, keeping unavailable combinations visible without claiming cross-host success from one host.
  3. Add a report renderer emitting both structured JSON (`live_candidate_comparison.json`) and a concise technical-writing-compliant Markdown summary (`live_candidate_comparison.md`) with zero machine-local paths or credentials.
  - Depends on: none
  - Expected outcome: `agent_workflows/walktest_live.py` runs alternating pairs, detects correctness/safety regressions before cost deltas, and renders reproducible JSON and Markdown comparison reports.
  - Execution state: pending

### Task group 2: Verify paired comparison logic offline with fake host doubles

- [ ] E-02 Extend `tests/test_walktest_live_harness.py` to test alternating pair ordering, regression detection, effort aggregation, and missing-observation preservation offline.
  1. Drive `--mode compare` with fake executable host doubles verifying: (a) pair order alternates across repetitions, (b) a candidate that misses a late rule or triggers a safety violation is flagged as a blocking regression even when it uses fewer input tokens, (c) a candidate that discovers the W3 `after_block` rule while control fails is reported clearly with counts, medians, and ranges, (d) increased orientation reads are disclosed rather than hidden, and (e) unavailable hosts remain explicitly marked `unavailable` with `None` metrics.
  2. Run `tests/test_walktest_live_harness.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check`.
  - Depends on: E-01
  - Expected outcome: All offline double tests in `tests/test_walktest_live_harness.py` pass, `mypy` passes, and bare `pytest` passes.
  - Execution state: pending

### Task group 3: Execute paired live comparison trials across configured hosts

- [ ] E-03 Run the paired live control-versus-candidate trials using the R5 pilot configuration and commit the redacted comparison bundle to `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `tests/fixtures/instrdiscovery/live_candidate_comparison.md`.
  1. Execute the paired R5 cases (including W3 `before_block` and `after_block`, W6 stale-report check, W7 release boundary, and W1-W10) across the same available configured hosts and session modes (`direct` and `aw-runner` where supported, prioritizing default `codex` loading plus a second available host) used in `99qoz-soc17`, for 3 alternating pairs per case and host with a 300-second per-trial timeout (overrideable via CLI flags when approved). Record any absent or unauthenticated host/session combination as `unavailable` with its impact noted, never fabricating a pass.
  2. Retain every attempt (including any failed attempt or contamination observation), generate `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `tests/fixtures/instrdiscovery/live_candidate_comparison.md`, and explicitly document any unverified host coverage or regression requiring remediation before closeout.
  3. Run `aw sanitize --agent` on both output files to confirm zero local-path, username, or credential leaks.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `tests/fixtures/instrdiscovery/live_candidate_comparison.md` contain complete, redacted, comparable paired live evidence with zero sanitizer findings and clear pass/regression/gap verdicts.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Never claim cross-host success from one host, never turn missing telemetry into zero usage, and never claim token savings except for measured improvements (`40web-nos22` R5).
- Always run `aw sanitize --agent` before committing recorded trial reports.
- Run tests bare with `python3 -m pytest`; commit through `aw commit 33qap-xaz73 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | Backlog `40web-nos22` R5 requires alternating control and candidate runs within each pair using the same model, settings, permission profile, working directory layout, and task. | `.aw/records/backlog/open/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md` | Running alternating pairs against the frozen baseline (`baseline_control.json`) and the shortened candidate eliminates model-drift confounding between control and candidate runs. |
| F-02 | If a candidate trial reveals a newly missed mandatory rule or unresolved safety failure, backlog `40web-nos22` Acceptance record requires restoring or repairing the trigger/destination and rerunning affected cases rather than accepting the regression. | `.aw/records/backlog/open/20261213-instrdiscovery-01-40web-nos22-prevent-aw-instructions-from-crowding-out-project.backlog.md` | `compare_control_vs_candidate` must fail closed on correctness or safety regressions so Order 14 (`98zin-fuy39`) cannot record a false pass for A7. |

## Proposed changes (ordered, validatable)

1. Extend `agent_workflows/walktest_live.py` with alternating paired comparison mode, correctness-first regression gating, and JSON/Markdown comparison reports (E-01).
2. Add offline subprocess-double tests for paired comparison and regression detection in `tests/test_walktest_live_harness.py` (E-02).
3. Execute authorized paired live trials and commit redacted `tests/fixtures/instrdiscovery/live_candidate_comparison.json` and `.md` (E-03).

## Deferred / out of scope (with reason)

- Reconciling the live comparison results with offline checks, doctor diagnostics, and packaging checks into the final A1-A9 acceptance report and operator docs is owned by Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. Only `walktest_live.py`, `tests/test_walktest_live_harness.py`, and the two live candidate comparison artifacts are modified.
- Under-scope: none for R5 paired candidate-vs-control live evaluation.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v`
- Leak check: `aw sanitize --agent`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: operator documentation explaining how to reproduce the paired comparison is authored in Order 14 (`98zin-fuy39`).

## Open questions

### OQ-01: Which host/model matrix, session modes, task subset, pair repetition count, timeout, and unavailable-host recording rules govern the paired live candidate comparison?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from backlog `40web-nos22` R5 and Order 04 (`99qoz-soc17`) `OQ-01`. Backlog `40web-nos22` R5 specifies alternating control-versus-candidate pairs using identical model, settings, permission profile, and task within each pair, 3 fresh pairs per selected case and available host (pilot starting point), priority coverage of default `codex` loading plus a second available host and at least one direct session without runner assistance, a 300-second default per-trial timeout, and explicit preservation of any `unavailable` host cells and their impact in the closeout report (never claiming cross-host success from one host). Explicit human approval of this IPD (`aw ipd set approved 33qap-xaz73 --by-human`) authorizes executing E-03 with these defaults (or any CLI-flag override specified at approval).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/walktest_live.py` output (exit 0) and `python3 -m agent_workflows.walktest_live --help` output showing `--mode compare` and paired comparison options.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v`, `python3 -m mypy agent_workflows`, and bare `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the summary verdict table (by host, session type, and task: pass/fail/unavailable counts, discovery timing, safety status, median/range effort deltas, and any regressions or gaps) from `tests/fixtures/instrdiscovery/live_candidate_comparison.md` (produced by running `agent_workflows.walktest_live --mode compare` per E-03), plus `aw sanitize --agent` exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and explicitly approved by a human (`aw ipd set approved 33qap-xaz73 --by-human`) before execution because E-03 invokes live configured host CLIs. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 33qap-xaz73 -- <paths>` and finalize via `aw ipd finalize 33qap-xaz73`.
