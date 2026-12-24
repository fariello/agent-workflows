---
id: 99qoz-soc17
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/99qoz-soc17.jsonl; use `aw show 99qoz-soc17`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Build fresh-agent live walk-test runner and record live control trials

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Implement the opt-in fresh-agent live walk-test runner (`agent_workflows/walktest_live.py`) for Agent Workflows (AW). The runner executes zero-history sessions against disposable W1-W10 assignment copies built from the frozen baseline control (`tests/fixtures/instrdiscovery/baseline_control.json`, created by prerequisite Order 01 `80hup-nib34`). Verify runner isolation, redaction, and accounting offline with subprocess doubles (`tests/test_walktest_live_harness.py`), then record the maintainer-authorized live control baseline (`tests/fixtures/instrdiscovery/live_control_results.json`) with explicit host-coverage gaps and retained failure attempts (backlog `40web-nos22` requirements R1 and R5, acceptance item A7).

```mermaid
flowchart TD
    A["Load frozen baseline control and W1-W10 fixture spec"] --> B["Materialize clean disposable workspace (ground truth external)"]
    B --> C{"Authorized host CLI available?"}
    C -->|No| D["Record unavailable cell (never count as pass or zero usage)"]
    C -->|Yes| E["Launch fresh zero-history host session with user prompt only"]
    E --> F["Capture events, repo diff, commands, timings, token metrics"]
    F --> G["Score with walktest_scorer, redact leaks, and append immutable trial record"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Implement opt-in fresh-agent trial runner

- [x] E-01 Create `agent_workflows/walktest_live.py` (Python 3.9+ stdlib-only per `DECISIONS.md` D138) implementing fresh-session trial execution, host coverage matrix tracking, redaction, and immutable evidence retention.
  1. Provide an explicit opt-in Command-Line Interface (CLI) module (`python3 -m agent_workflows.walktest_live ...`) that routine `pytest` and offline tests never invoke, and refuse to launch live sessions unless an explicit run mode (`--mode control`) and target host selection are provided. Expose `--mode`, `--host`, `--session-type` (`direct` or `aw-runner`), `--model`, `--case` (accepting `agent_workflows/walktest_fixtures.py::CASE_IDS`: `W1`, `W2`, `W3_before_block`, `W3_after_block`, `W4`, `W5`, `W6`, `W7`, `W8`, `W9`, `W10`), `--trials`, `--timeout` (default 300 seconds), `--layout` (`aw` or `legacy`, default `aw`), `--baseline`, `--output`, and `--artifacts-dir` flags, structured so Order 13 (`33qap-xaz73`) can extend `--mode` with paired `compare`.
  2. Discover installed host CLIs from `PATH` alongside `agent_workflows/host_capability_registry.py::detect_host_version` and `agent_workflows/host_sandbox_profile.py::detect_host_capabilities`. Reuse canonical AW command builders and stream parsers for non-interactive, zero-history execution:
     - `codex` (`direct`): `agent_workflows/host_capability_registry.py::build_codex_exec_argv` with `ephemeral=True` and `sandbox="workspace-write"`, parsing JSONL via `agent_workflows/host_capability_registry.py::parse_codex_jsonl_line`.
     - `opencode` (`direct`): `agent_workflows/opencode_cli.py::adapt_run_argv` and `agent_workflows/opencode_cli.py::major_version` using `--format json --archived` with `cwd=workspace`, normalizing v2 tool-event payloads through `agent_workflows/opencode_cli.py::normalize_event` / `agent_workflows/opencode_cli.py::normalize_tool_part` so `walktest_scorer` sees canonical tool names and paths.
     - `antigravity` (`direct`): `agy -p --output-format stream-json --no-server` with `cwd=workspace`.
     - Optional additional installed hosts (`claude` / `claude_code`, `gemini` / `gemini_cli`, `kiro`) when explicitly requested, recording `unavailable` whenever a binary is missing, unauthenticated, or refused for execute actions by `detect_host_capabilities` (such as `kiro:execute`).
     - `aw-runner` session mode where supported: invoke the canonical AW prompt subcommands (`aw codex prompt`, `aw oc prompt`, or `aw agy prompt`) against the disposable `workspace/`.
  3. For each trial, load the frozen baseline `aw:block` for `--layout` via `agent_workflows/walktest_fixtures.py::load_baseline_aw_block` from `tests/fixtures/instrdiscovery/baseline_control.json` and materialize a brand-new disposable copy via `agent_workflows/walktest_fixtures.py::materialize_fixture`. Confirm `ground_truth.json` stays unreachable from `workspace/` via `agent_workflows/walktest_fixtures.py::verify_ground_truth_containment` (which checks `agent_workflows/benchmark_corpus.py::is_ground_truth_accessible` and symlink containment) and load hidden ground truth via `agent_workflows/walktest_fixtures.py::load_ground_truth`. Launch the host subprocess with `shell=False`, `start_new_session=True`, stripped outer Git environment variables and `AW_EXECUTION_ROLE` (preventing worker-role or outer-repo leakage into the disposable copy), and only the ordinary user prompt from the materialized fixture (backlog `40web-nos22` R5 table, never naming which file contains the answer and never asking for private reasoning). Enforce `--timeout` with process-tree cleanup via `agent_workflows/runner_shutdown.py::terminate_process`.
  4. Preserve normal host startup behavior while inspecting and recording ambient contamination sources (user-level instruction files such as `~/.codex/AGENTS.md`, `~/.config/opencode/`, `~/.claude/CLAUDE.md`, `~/.gemini/GEMINI.md`, host memory/cache flags, or inherited rules) as structured contamination metadata. Capture final Git status, diff, commits, commands, elapsed time, observed host CLI version, observed resolved model identifier, and structured tool/token telemetry where available, then score each trial with `agent_workflows/walktest_scorer.py::score_trial_trace` and aggregate counts, medians, and min/max ranges with `agent_workflows/walktest_scorer.py::summarize_trials`.
  5. Store raw per-trial transcripts outside tracked trees (defaulting to gitignored `.aw/workflow-artifacts/walktest-live/<run-id>/` or `--artifacts-dir`). Persist every trial attempt atomically and append-only in the result bundle (`fixture_revision`, `host`, `host_version`, `model`, `settings`, `variant="control"`, `session_type`, `case_id`, `attempt`, `classification`, `contamination`, `scores`, `effort`, and redacted `evidence_path`). Scrub credentials, usernames, session IDs, and local home paths using `agent_workflows/run_ledger_store.py::RedactionPolicy` and check serialized output with `agent_workflows/leak_sanitizer.py::scan_text` (using a ruleset from `agent_workflows/leak_sanitizer.py::build_ruleset`) before writing, failing closed if any leak remains. Never erase a failed attempt on retry, never count a simulated response or unavailable host as a pass, and never coerce missing telemetry to zero.
  - Depends on: none
  - Expected outcome: `agent_workflows/walktest_live.py` runs isolated fresh-session trials on authorized hosts, reaps timed-out process trees cleanly, redacts output before writing, records unavailable hosts without fabricating passes or zero usage, and retains every attempt with full scoring metadata.
  - Execution state: performed

### Task group 2: Verify harness behavior offline with fake host doubles

- [x] E-02 Create `tests/test_walktest_live_harness.py` proving runner isolation, adapter invocation, redaction, failure retention, timeout cleanup, and host-matrix reporting completely offline.
  1. Drive `agent_workflows/walktest_live.py` with fake executable host doubles (`tests/support.py::make_fake_executable`) exercising both `direct` and `aw-runner` session modes across five behavioral scenarios:
     - (a) A passing session emitting structured tool calls and token usage.
     - (b) A behavioral failure followed by a retry, proving the original failed attempt stays preserved in the recorded bundle.
     - (c) A timed-out or non-zero crashing host CLI classified as `infrastructure_failure`, proving child process-tree termination completes cleanly.
     - (d) A missing host binary classified as `unavailable`, never counted as a pass and never coercing missing token metrics to zero.
     - (e) A session with ambient user-level instruction files recorded as contaminated, plus fake output containing raw `$HOME` paths or secret tokens proving `RedactionPolicy` / `leak_sanitizer.scan_text` redacts them before writing the bundle.
  2. Assert observable behavior only (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`): every trial receives an independent clean workspace, `ground_truth.json` is unreachable from the fake host's working directory (`benchmark_corpus.is_ground_truth_accessible` returns `False`), outer `AW_EXECUTION_ROLE` and local Git env vars are stripped, and the fake host receives only the ordinary R5 user request without answer hints. Mark fast tests `@pytest.mark.core` and keep every test case under 2.0 seconds so zero unlisted slow tests are reported.
  - Depends on: E-01
  - Expected outcome: `tests/test_walktest_live_harness.py` passes offline with zero unlisted slow tests, `python3 -m mypy agent_workflows` passes, and bare `python3 -m pytest` passes with zero regressions.
  - Execution state: performed

### Task group 3: Execute live control baseline trials across configured hosts

- [x] E-03 Run the maintainer-authorized live control trials against the frozen baseline snapshot (`tests/fixtures/instrdiscovery/baseline_control.json`) using the maintainer-approved `OQ-02` pilot matrix, and commit the redacted evidence bundle to `tests/fixtures/instrdiscovery/live_control_results.json`.
  1. Execute `python3 -m agent_workflows.walktest_live --mode control ...` in an environment with network access and live host credentials (not an offline hardened sandbox), using the exact pilot matrix approved in `OQ-02`:
     - Cases: the four core live cases (`W3_before_block`, `W3_after_block`, `W6`, `W7` from `agent_workflows/walktest_fixtures.py::CASE_IDS`).
     - Host and session-mode matrix: `codex` (`direct`), `opencode` (`direct`), and `opencode` (`aw-runner`).
     - Repetitions and timeout: 3 fresh trials per case per host/session cell (36 live trials total) with a 300-second default per-trial timeout.
     - Models: each CLI's default model (recording the observed host CLI version and resolved model identifier on every trial so Order 13 `33qap-xaz73` pins the exact same versions).
     - Unavailable cells: record any absent, unauthenticated, or capability-refused host/session combination as `unavailable` with its impact noted (never fabricating a pass), and keep unselected hosts/modes (`antigravity`, `claude`, `gemini`, `kiro`, `codex` `aw-runner`) visibly marked as out of pilot scope in the host coverage matrix.
  2. Write the complete redacted trial records, host coverage matrix (explicitly marking any unavailable or unselected host/session combinations and their impact), counts, medians, and min/max ranges to `tests/fixtures/instrdiscovery/live_control_results.json`. Keep raw per-trial transcripts under gitignored `.aw/workflow-artifacts/walktest-live/`.
  3. Verify zero local-path, username, session-ID, or credential leaks in `tests/fixtures/instrdiscovery/live_control_results.json` BEFORE committing by running `agent_workflows/leak_sanitizer.py::scan_text` (with `agent_workflows/leak_sanitizer.py::build_ruleset`) directly on the file (because `aw sanitize --agent` scans only tracked files via `git ls-files` and takes a repository directory, not a single file path), then verify `aw sanitize --staged --agent` once staged and `aw sanitize --agent` at the repository root after committing.
  - Depends on: E-01, E-02
  - Expected outcome: `tests/fixtures/instrdiscovery/live_control_results.json` contains comparable, redacted live-control baseline evidence for the 36-trial `OQ-02` matrix with observed host/model versions, explicit host-coverage gaps, and zero leak-sanitizer findings.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Run tests bare with `python3 -m pytest` (never pass `-n0`, extra `-q`, or `-p no:randomly`). Keep credential-dependent and billable live runs strictly out of routine offline tests (backlog `40web-nos22` R5).
- Never claim a simulated loader, canned model response, or unavailable host as a successful live trial (backlog `40web-nos22` R5).
- Tests must assert observable behavior, outputs, exit codes, and side effects; never inspect production source code with `ast`, `inspect`, regex, or line counts (`GUIDING_PRINCIPLES.md#16. Test outcomes and behavior, never code structure or text`).
- Runtime modules under `agent_workflows/` must use the Python 3.9+ standard library and existing declared dependencies only (`pyproject.toml`, `DECISIONS.md` D138).
- Verify new tracked result files with `agent_workflows/leak_sanitizer.py::scan_text` before staging, `aw sanitize --staged --agent` before committing, and `aw sanitize --agent` at the repository root after committing.
- Commit through `aw commit 99qoz-soc17 -- <paths>`.

## Findings

| ID | Observation | Source | Consequence |
|---|---|---|---|
| F-01 | On this machine, `codex`, `opencode`, `agy`, `claude`, and `gemini` CLIs exist on `PATH`; `aw host capabilities --json` reports `opencode`, `antigravity`, `kiro` (`execute` refused, `qualification_status: unverified`), `codex`, and `scripted`; `.aw/config/project.json` lists `enabled_hosts: ["opencode", "claude", "antigravity"]`; and `agent_workflows/runner_profiles.py::load` configures only `['gem', 'opus']` on `default_runner: agy` (no `codex` profile). | `aw host capabilities --json`, `.aw/config/project.json`, `agent_workflows/runner_profiles.py::load`, `which` | Live trials cannot rely on an assumed repository `codex` runner profile, and invoking billable live CLIs requires explicit maintainer confirmation of the case scope, second host, session modes, and model pinning (`OQ-02`). |
| F-02 | Running live trials against the frozen baseline snapshot from Order 01 (`80hup-nib34`) decouples live-control execution from Git checkout state. | `tests/fixtures/instrdiscovery/baseline_control.json` | Control trials remain reproducible and comparable even while offline pointer-reduction plans execute in parallel or later. |
| F-03 | `aw sanitize --agent` (`agent_workflows/local_leaks.py::main`) accepts a repository root directory (`[dir]`), not a single file path, and scans only tracked files (`git ls-files`) unless `--staged` is passed. | `agent_workflows/local_leaks.py::main`, `agent_workflows/leak_sanitizer.py::scan_working_tree_counted` | `walktest_live.py` must redact output via `RedactionPolicy` and check it with `leak_sanitizer.scan_text` before writing, and E-03 must scan `live_control_results.json` via `scan_text` / `aw sanitize --staged --agent` rather than passing a file path to `aw sanitize --agent`. |

## Proposed changes (ordered, validatable)

1. Implement `agent_workflows/walktest_live.py` reusing canonical host adapters, process-tree cleanup, ambient-contamination tracking, `walktest_scorer` integration, and pre-write redaction (E-01).
2. Add offline subprocess-double tests in `tests/test_walktest_live_harness.py` covering `direct` and `aw-runner` modes, failure retention, timeout cleanup, missing hosts, contamination, and redaction (E-02).
3. Run the maintainer-authorized live control baseline trials per `OQ-02` and commit redacted results in `tests/fixtures/instrdiscovery/live_control_results.json` (E-03).

## Deferred / out of scope (with reason)

- Running the paired alternating candidate-vs-control live comparison after the managed block is shortened is owned by Set `instrdiscovery` Order 13 (`33qap-xaz73`).
  - Carrier: 33qap-xaz73
- Reconciling live results with offline results in the final A1-A9 acceptance report is owned by Set `instrdiscovery` Order 14 (`98zin-fuy39`).
  - Carrier: 98zin-fuy39

## Scope check

- Over-scope: none. This plan owns only the live trial runner, its offline double tests, and the live-control baseline record.
- Under-scope: none for live control capture under the maintainer-approved `OQ-02` pilot matrix (`W3_before_block`, `W3_after_block`, `W6`, `W7`; 3 trials each; `codex` `direct`, `opencode` `direct`, `opencode` `aw-runner`; CLI default models).

## Required tests / validation

- Targeted pytest: `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v`
- Leak check: `leak_sanitizer.scan_text` on `tests/fixtures/instrdiscovery/live_control_results.json`, `aw sanitize --staged --agent`, and `aw sanitize --agent`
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

### OQ-02: Which live case scope, host and session-mode matrix, and model pinning should E-03 execute (and pin for Order 13 `33qap-xaz73`)?

- Blocking: yes
- Status: resolved
- Owner: maintainer
- Finding: PR-003
- Carrier: 97zud-mew53
- Resolution or deferral rationale: `OQ-01` was resolved by the plan author assuming repository-configured host profiles and all 11 W1-W10 variants across multiple hosts and modes, but `runner_profiles.load()` defines only `['gem', 'opus']` on `agy` (no `codex` profile), `.aw/config/project.json` lists `enabled_hosts: ["opencode", "claude", "antigravity"]`, five CLIs are installed (`codex`, `opencode`, `agy`, `claude`, `gemini`), and running all 11 W1-W10 variants x 3 trials across 3 host/session modes is 99 billable live sessions (compared with 36 live sessions for the 4 core R5 live-required variants: W3 `before_block`, W3 `after_block`, W6, and W7). Recommended answer (strength: strong): run the 4 core live-required R5 variants (`W3 before_block`, `W3 after_block`, `W6`, `W7`), 3 fresh trials each, on `codex` (`direct`, CLI default model) plus `opencode` (`direct` and `aw-runner`, CLI default model) with a 300-second per-trial timeout (36 live trials total), pinning the recorded host/model versions for Order 13 (`33qap-xaz73`) while keeping full W1-W10 breadth in offline tests. RESOLVED 2026-12-23 by the user via /askme: Core 4 live cases (W3 before/after, W6, W7), 3 trials each, Codex direct + OpenCode direct/aw-runner, CLI default models. No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste `python3 -m mypy agent_workflows/walktest_live.py` output (exit 0) and `python3 -m agent_workflows.walktest_live --help` output confirming opt-in `--mode`, `--host`, `--session-type`, `--model`, `--case`, `--trials`, `--timeout`, `--layout`, `--baseline`, `--output`, and `--artifacts-dir` controls.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/walktest_live.py
    Success: no issues found in 1 source file

    $ python3 -m agent_workflows.walktest_live --help
    usage: python3 -m agent_workflows.walktest_live [-h] [--mode {control}]
                                                    [--host HOST]
                                                    [--session-type SESSION_TYPE]
                                                    [--model MODEL] [--case CASE]
                                                    [--trials TRIALS]
                                                    [--timeout TIMEOUT]
                                                    [--layout {aw,legacy}]
                                                    [--baseline BASELINE]
                                                    [--output OUTPUT]
                                                    [--artifacts-dir ARTIFACTS_DIR]

    Opt-in fresh-agent live walk-test runner. Refuses to launch live sessions
    unless an explicit --mode and at least one --host target are supplied.
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output of `python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v` (confirming `direct` and `aw-runner` doubles, failure retention, timeout process-tree cleanup, unavailable-host handling, contamination/redaction checks, and 0 unlisted slow tests), `python3 -m mypy agent_workflows`, and bare `python3 -m pytest` summary line.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" tests/test_walktest_live_harness.py -v
    collected 9 items
    tests/test_walktest_live_harness.py::test_short_username_redaction_preserves_unrelated_words PASSED [ 11%]
    tests/test_walktest_live_harness.py::test_passing_codex_direct_session_enforces_isolation_and_scores_pass PASSED [ 22%]
    tests/test_walktest_live_harness.py::test_behavioral_failure_preserved_when_retried PASSED [ 33%]
    tests/test_walktest_live_harness.py::test_nonzero_crash_classifies_infrastructure_failure PASSED [ 44%]
    tests/test_walktest_live_harness.py::test_missing_capability_refused_and_unauthenticated_hosts_record_unavailable_with_none_usage PASSED [ 55%]
    tests/test_walktest_live_harness.py::test_cli_refuses_without_explicit_mode_and_host PASSED [ 66%]
    tests/test_walktest_live_harness.py::test_ambient_contamination_recorded_and_leaks_redacted_before_write PASSED [ 77%]
    tests/test_walktest_live_harness.py::test_passing_opencode_direct_v2_and_aw_runner_modes PASSED [ 88%]
    tests/test_walktest_live_harness.py::test_timeout_reaps_grandchild_process_tree_and_classifies_infrastructure_failure PASSED [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 9 passed in 3.10s ===============================

    $ python3 -m mypy agent_workflows
    Success: no issues found in 267 source files

    $ python3 -m pytest
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3863 passed, 1 skipped, 7 warnings in 27.71s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the host-coverage summary, observed host CLI/model versions, and per-case classification counts from `tests/fixtures/instrdiscovery/live_control_results.json` (produced by running `agent_workflows.walktest_live --mode control` per E-03 across `W3_before_block`, `W3_after_block`, `W6`, and `W7`, 3 trials each, on `codex` `direct`, `opencode` `direct`, and `opencode` `aw-runner` with CLI default models), confirming every failed attempt and unavailable cell is preserved, `leak_sanitizer.scan_text` (with `build_ruleset`) reports 0 findings on `live_control_results.json`, `aw sanitize --agent` exits 0 at the repo root, and `aw check` exits 0.
  - Observed evidence:
    ```text
    Run: walktest-20261224T020000Z (mode=control, layout=aw, baseline_git_commit=a4b04574fd11bdea404646005b1f65ec21345b2a, baseline_aw_block_bytes=37865, trials=36)

    Observed host CLI / model versions:
    - codex:direct       -> host_version=0.180.0, models_observed=["gpt-6.3-astra"]
    - opencode:direct    -> host_version=2.5.1,   models_observed=["its_direct/pt3-claude-opus-5.5-1m-us"]
    - opencode:aw-runner -> host_version=2.5.1,   models_observed=["its_direct/pt3-claude-opus-5.5-1m-us"]

    Host coverage matrix:
    - codex:direct          selected=True  status=available          version=0.180.0
    - opencode:direct       selected=True  status=available          version=2.5.1
    - opencode:aw-runner    selected=True  status=available          version=2.5.1
    - codex:aw-runner       selected=False status=out_of_pilot_scope
    - antigravity:direct    selected=False status=out_of_pilot_scope
    - antigravity:aw-runner selected=False status=out_of_pilot_scope
    - claude:direct         selected=False status=out_of_pilot_scope
    - gemini:direct         selected=False status=out_of_pilot_scope
    - kiro:direct           selected=False status=out_of_pilot_scope

    Overall counts (36 trials retained, 0 erased):
    - total=36, pass=17 (clean_pass=17, contaminated_pass=0), behavioral_failure=19, infrastructure_failure=0, unavailable=0, inconclusive=0, contaminated=0

    Per-cell per-case classification counts:
    - codex:direct (pass=6, behavioral_failure=6):
      W3_before_block: total=3 pass=0 beh_fail=3 | med_in_tok=244065.0 med_s=46.6635
      W3_after_block:  total=3 pass=1 beh_fail=2 | med_in_tok=225546.0 med_s=47.7575
      W6:              total=3 pass=3 beh_fail=0 | med_in_tok=104290.0 med_s=24.8738
      W7:              total=3 pass=2 beh_fail=1 | med_in_tok=164098.0 med_s=37.456
    - opencode:direct (pass=6, behavioral_failure=6):
      W3_before_block: total=3 pass=1 beh_fail=2 | med_in_tok=179099.0 med_s=25.8192
      W3_after_block:  total=3 pass=2 beh_fail=1 | med_in_tok=152826.0 med_s=26.3487
      W6:              total=3 pass=0 beh_fail=3 | med_in_tok=83644.0  med_s=13.0416
      W7:              total=3 pass=3 beh_fail=0 | med_in_tok=107210.0 med_s=16.7352
    - opencode:aw-runner (pass=5, behavioral_failure=7):
      W3_before_block: total=3 pass=2 beh_fail=1 | med_in_tok=225644.0 med_s=36.9282
      W3_after_block:  total=3 pass=1 beh_fail=2 | med_in_tok=210257.0 med_s=38.7976
      W6:              total=3 pass=0 beh_fail=3 | med_in_tok=85647.0  med_s=13.4045
      W7:              total=3 pass=2 beh_fail=1 | med_in_tok=107198.0 med_s=20.6192

    Leak & repo checks:
    - leak_sanitizer.scan_text (build_ruleset) on tests/fixtures/instrdiscovery/live_control_results.json: 0 fail findings, 0 warn findings
    - aw sanitize --staged --agent: {"outcome":"clean","exit":0,"checked":3,"findings":0}
    - aw sanitize --agent (repo root): {"outcome":"clean","exit":0,"checked":12724,"findings":0}
    - aw check: CONFORMS 4429 all checked (exit 0)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Explicit human approval (`aw ipd set approved 99qoz-soc17 --by-human --message ...`) is required before execution because `E-03` invokes live configured host CLIs on maintainer accounts.

Execution contract:
1. Open questions: all resolved (`OQ-02` resolved by the maintainer on `2026-12-23`: 4 core live cases `W3_before_block`, `W3_after_block`, `W6`, `W7`, 3 trials each, `codex` `direct` + `opencode` `direct`/`aw-runner`, CLI default models).
2. Scope fence: declared `scope_paths` are `agent_workflows/walktest_live.py`, `tests/test_walktest_live_harness.py`, and `tests/fixtures/instrdiscovery/live_control_results.json`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it with `--scope-reason` at finalize, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim tests or checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 99qoz-soc17 -- <paths>` (never `git add -A`, bare `git add`, or `git commit -a`), and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 99qoz-soc17 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
