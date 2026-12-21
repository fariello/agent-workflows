---
id: 99qoz-soc17
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99qoz-soc17.jsonl; use `aw show 99qoz-soc17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build fresh-agent live walk-test runner and record live control trials

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the opt-in fresh-agent live walk-test runner (`agent_workflows/walktest_live.py`) that executes zero-history sessions against disposable W1-W10 copies built from the frozen baseline control (`tests/fixtures/instrdiscovery/baseline_control.json`), verify its isolation and accounting rules offline using subprocess doubles, and record the maintainer-authorized live control baseline (`tests/fixtures/instrdiscovery/live_control_results.json`) with explicit host-coverage gaps and retained failure attempts (backlog `40web-nos22` R1, R5, A7).

```mermaid
flowchart TD
    A["Load frozen baseline control and W1-W10 fixture spec"] --> B["Materialize clean disposable workspace (ground truth external)"]
    B --> C{"Authorized host CLI available?"}
    C -->|No| D["Record unavailable cell (never count as pass or zero usage)"]
    C -->|Yes| E["Launch fresh zero-history host session with user prompt only"]
    E --> F["Capture events, repo diff, commands, timings, token metrics"]
    F --> G["Score with walktest_scorer and append immutable trial record"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement opt-in fresh-agent trial runner

- [ ] E-01 Create `agent_workflows/walktest_live.py` implementing fresh-session trial execution, host coverage matrix tracking, and immutable evidence retention.
  1. Support explicit opt-in CLI/module execution (`python3 -m agent_workflows.walktest_live ...`) that is never invoked by bare `pytest` or offline tests. Accept host adapter selection (supporting installed hosts discovered from `agent_workflows/host_capability_registry.py` and `PATH`, prioritizing `codex` direct loading, a second available host with distinct discovery behavior such as `opencode`, `antigravity`, `claude`, `gemini`, or `kiro`, and distinguishing `direct` sessions with no runner assistance from `aw-runner` sessions where supported).
  2. For each trial: materialize a brand-new disposable copy via `agent_workflows/walktest_fixtures.py` using the frozen baseline `aw:block`, verify `ground_truth.json` stays outside `workspace/`, launch a fresh conversation with no prior history and only the ordinary user prompt from the R5 table (never naming which file contains the answer and never asking for private reasoning), enforce the configured per-trial timeout, record any system-wide rules/caching/memory observed in the environment, capture final Git status/diff/commits and structured host tool/token telemetry where available, and score via `agent_workflows/walktest_scorer.py::score_trial_trace`.
  3. Record every trial attempt in an append-only result bundle (`fixture_revision`, `host`, `host_version`, `model`, `settings`, `variant="control"`, `session_type`, `case_id`, `attempt`, `classification`, `contamination`, `scores`, `effort`, and redacted `evidence_path`). Never erase a failed attempt on retry, never count a simulated/canned response or unavailable host as a pass, and never turn missing telemetry into zero.
  - Depends on: none
  - Expected outcome: `agent_workflows/walktest_live.py` runs isolated fresh-session trials on authorized hosts, records unavailable hosts cleanly, enforces timeouts, and retains every attempt with full scoring metadata.
  - Execution state: pending

### Task group 2: Verify harness behavior offline with fake host doubles

- [ ] E-02 Create `tests/test_walktest_live_harness.py` proving runner isolation, scoring integration, failure retention, and host-matrix reporting without live credentials or network calls.
  1. Drive `agent_workflows/walktest_live.py` with fake executable host doubles (`tests/support.py::make_fake_executable`) that simulate: (a) a passing direct session emitting structured tool calls and token usage, (b) a session that fails behaviorally and is retried (proving the original failed attempt remains in the recorded bundle), (c) a timed-out or crashing host CLI (`infrastructure_failure`), (d) a missing host binary (`unavailable`, never counted as pass and never reporting zero tokens), and (e) a session with ambient user-level rules recorded as contaminated.
  2. Assert that every trial receives an independent clean workspace, that `ground_truth.json` is never readable inside the fake host's working directory, and that the fake host receives only the ordinary user request from R5 without answer hints. Mark tests `@pytest.mark.core`.
  - Depends on: E-01
  - Expected outcome: `tests/test_walktest_live_harness.py` passes completely offline, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: pending

### Task group 3: Execute live control baseline trials across configured hosts

- [ ] E-03 Run the live control trials against the frozen baseline snapshot (`tests/fixtures/instrdiscovery/baseline_control.json`) using the R5 pilot configuration and commit the redacted evidence bundle to `tests/fixtures/instrdiscovery/live_control_results.json`.
  1. Execute the R5 cases (including W3 `before_block` and `after_block` variants, W6, W7, and W1-W10) across the available configured hosts resolved from `aw host capabilities` and `PATH` (prioritizing default `codex` direct loading, one second available host with distinct discovery behavior such as `opencode` or `antigravity`, and both `direct` and `aw-runner` session modes where supported) for 3 fresh trials per case and host with a 300-second per-trial timeout (overrideable via CLI flags when approved). Record any absent or unauthenticated host/session combination as `unavailable` with its impact noted, never fabricating a pass.
  2. Write the complete redacted trial records, host coverage matrix (explicitly marking any unavailable host/session combinations and their impact), counts, medians, and ranges to `tests/fixtures/instrdiscovery/live_control_results.json`.
  3. Run `aw sanitize --agent` on `tests/fixtures/instrdiscovery/live_control_results.json` to ensure no local paths, usernames, session IDs, or credentials leak into tracked files.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/fixtures/instrdiscovery/live_control_results.json` contains comparable, redacted live-control baseline evidence with explicit host-coverage gaps and zero sanitizer findings.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest`; keep credential-dependent and billable live runs strictly out of routine offline tests (`40web-nos22` R5).
- Never claim a simulated loader, canned model response, or unavailable host as a successful live trial (`40web-nos22` R5).
- Always run `aw sanitize --agent` on committed trial records before committing.
- Commit through `aw commit 99qoz-soc17 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | This host environment currently has `codex`, `opencode`, `agy`, `claude`, and `gemini` CLIs installed, and `aw host capabilities` reports `opencode`, `antigravity`, `kiro`, `codex`, and `scripted`. | `aw host capabilities --json`, `which` | Live trials can target default Codex loading plus a second host and both direct and AW-runner sessions, but invoking live models consumes maintainer accounts and quota and requires explicit pre-execution authorization. |
| F-02 | Running live trials against the frozen baseline snapshot from `80hup-nib34` decouples live-control execution from git checkout state. | `tests/fixtures/instrdiscovery/baseline_control.json` | Control trials remain reproducible and comparable even while offline pointer-reduction plans execute in parallel or later. |

## Proposed changes (ordered, validatable)

1. Implement `agent_workflows/walktest_live.py` for isolated fresh-agent live trial execution and evidence recording (E-01).
2. Add offline subprocess-double tests in `tests/test_walktest_live_harness.py` (E-02).
3. Run the maintainer-authorized live control baseline trials and record redacted results in `tests/fixtures/instrdiscovery/live_control_results.json` (E-03).

## Deferred / out of scope (with reason)

- Running the paired alternating candidate-vs-control live comparison after the managed block is shortened is owned by Set `instrdiscovery` Order 13 (`33qap-xaz73`).
  - Carrier: 33qap-xaz73
- Reconciling live results with offline results in the final A1-A9 acceptance report is owned by Set `instrdiscovery` Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. This plan owns only the live trial runner, its offline double tests, and the live-control baseline record.
- Under-scope: none for live control capture.

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v`
- Leak check: `aw sanitize --agent`
- Type check: `python3 -m mypy agent_workflows`
- Full core suite: bare `python3 -m pytest`
- Repo check: `aw check`

## Spec / documentation sync

N/A with reason: operator instructions for re-running live walk tests are documented in Order 14 (`98zin-fuy39`).

## Open questions

### OQ-01: Which hosts, models, session modes, cases, repetition count, and per-trial timeout govern the live control walk-test trials?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from backlog `40web-nos22` R5 and `aw host capabilities`. Backlog `40web-nos22` R5 specifies the host priority (default `codex` loading, a second available host with distinct discovery behavior from AW's supported hosts such as `opencode` or `antigravity`, and at least one direct session with no runner assistance), the ten representative assignments W1-W10 (including paired W3 `before_block`/`after_block` variants, W6, and W7), the 3-trial pilot repetition count per case and host, and explicit `unavailable` recording whenever a host CLI or account is absent. Default per-trial timeout is 300 seconds, using the repo's configured host profiles. Explicit human approval of this IPD (`aw ipd set approved 99qoz-soc17 --by-human`) authorizes executing E-03 with these defaults (or any CLI-flag override specified at approval).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/walktest_live.py` output (exit 0) and `python3 -m agent_workflows.walktest_live --help` output confirming opt-in host, session-type, case, repetition, and timeout controls.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v`, `python3 -m mypy agent_workflows`, and bare `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the host-coverage summary and per-case classification counts from `tests/fixtures/instrdiscovery/live_control_results.json` (produced by running `agent_workflows.walktest_live` per E-03), confirming every failed attempt and unavailable cell is preserved and `aw sanitize --agent` exits 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

This plan must be reviewed and explicitly approved by a human (`aw ipd set approved 99qoz-soc17 --by-human`) before execution because E-03 invokes live configured host CLIs. After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence, commit through `aw commit 99qoz-soc17 -- <paths>` and finalize via `aw ipd finalize 99qoz-soc17`.
