---
id: 23qup-qot76
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/23qup-qot76.jsonl; use `aw show 23qup-qot76`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Enforce distinct transport-only exit code and unverified contract on aw host prompt

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Enforce the transport-only, unverified contract from backlog item `26wog-yab82` and specification `76hik-sih74` Section 1.3 on `aw {oc,agy,kiro,codex} prompt`: return a distinct non-run-and-verify exit code (`agent_workflows/runner_shared.py::EXIT_PROMPT_TRANSPORT_OK = 10`) on host transport completion instead of run-and-verify exit `0`, record `verification_status="unavailable"` (never `"verified"`), perform no lifecycle transitions, and adapt internal callers (`agent_workflows/prompt_run.py` - which also serves `agent_workflows/drain_cmd.py` - and `agent_workflows/research_run.py`) so they consume the new exit code cleanly.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Distinct transport-only exit code and unverified record state

- [x] E-01 Enforce the distinct transport-only exit code and unverified state in `agent_workflows/runner_shared.py` (`initialize_adhoc_prompt_run` and `run_adhoc_prompt_turn`).
  1. Define module-level constant `EXIT_PROMPT_TRANSPORT_OK: int = 10` (outside `{0..7}` used by `run_cli` and spec `76hik-sih74` Section 5.6, and outside POSIX timeout/signal codes `124..255`).
  2. In `initialize_adhoc_prompt_run`, initialize `item["verification_status"] = "unavailable"` and `item["transport_only"] = True` (never `"verified"`).
  3. In `run_adhoc_prompt_turn`, keep `item["verification_status"] = "unavailable"` on every completion path (single turn, `--audit`, `--verify-only`, interrupt, and `DriverError`/`WorktreeError`/`LeaseConflictError`), set `item["outcome"] = "transport-ok"` when the host turn exits `0` (`"failed"` on non-zero or driver error, `"interrupted"` on interrupt), and emit one terminal `prompt-run-finished` event in `events.jsonl` carrying `"verification_status": "unavailable"` and `"outcome"` (leaving shared `continue_session_turn` untouched so mid-run prompt injection is unaffected).
  4. Map the process return code of `run_adhoc_prompt_turn` as follows:
     - When the host turn succeeds (`returncode == 0` for single turn or `--verify-only`, or both Turn 1 and Turn 2 exit `0` for `--audit`): print a plain ASCII status line to `file=out` (the function's `out` stdout stream) stating transport completion without verification (for example `Transport: ok (unverified; exit 10, no lifecycle transition)`, using plain hyphens and no em/en dashes) and return `EXIT_PROMPT_TRANSPORT_OK` (`10`).
     - When the host turn fails (`returncode != 0`): if `int(returncode) == EXIT_PROMPT_TRANSPORT_OK`, remap the return code to `1` so a failing child subprocess can never spoof transport success; otherwise return `int(returncode)`.
     - Preserve exit `2` on `DriverError` / `WorktreeError` / `LeaseConflictError` and exit `130` on `KeyboardInterrupt` / cooperative stop exceptions.
     - Perform zero repository lifecycle transitions (never modify `.aw/records/plans/`, `.aw/records/specs/`, `.aw/records/backlog/`, or `.aw/records/prompts/`).
  - Depends on: none
  - Expected outcome: `aw oc prompt`, `aw agy prompt`, `aw kiro prompt`, and `aw codex prompt` never return exit `0` on execution, never emit `verified`, perform no lifecycle transitions, and return `EXIT_PROMPT_TRANSPORT_OK` (`10`) exclusively on host transport completion.
  - Execution state: performed

### Task group 2: Adapt internal callers of `main_prompt`

- [x] E-02 Adapt internal callers `agent_workflows/prompt_run.py::run_prompt_command` and `agent_workflows/research_run.py::_default_host_turn_runner` to handle `EXIT_PROMPT_TRANSPORT_OK` cleanly.
  1. In `agent_workflows/prompt_run.py::run_prompt_command`, treat `rc in (0, runner_shared.EXIT_PROMPT_TRANSPORT_OK)` as transport success when checking whether to run `--mark-executed` or print the `Next: aw prompt set executed <id6>` hint, and normalize `rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK` to `0` on `aw prompt run`'s return value so `aw prompt run` (and `agent_workflows/drain_cmd.py::run_drain_command`, which delegates to `run_prompt_command`) preserves its `(0, 1, 2)` exit contract and existing tracked-prompt execution behavior.
  2. In `agent_workflows/research_run.py::_default_host_turn_runner`, translate `rc == runner_shared.EXIT_PROMPT_TRANSPORT_OK` to `0` before returning `(rc, buf.getvalue())` so `_execute_participant_in_lane` recognizes completed headless research turns as successful rather than failed.
  - Depends on: E-01
  - Expected outcome: `aw prompt run` (including `--mark-executed`), `aw drain`, and `aw research run` continue to treat successful host `main_prompt` turns as transport-ok without regression.
  - Execution state: performed

### Task group 3: Behavioral tests and validation

- [x] E-03 Update existing transport-success exit assertions and add behavioral contract tests in `tests/test_adhoc_prompt_runner.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_kiro_runipd.py`, and `tests/test_codex_runipd.py`.
  1. Update existing transport-success exit assertions on `run_adhoc_prompt_turn`, `oc.main_prompt`, `agy.main_prompt`, `kiro.main_prompt`, `codex.main_prompt`, and `cli.main([host, "prompt", ...])` from `0` to `runner_shared.EXIT_PROMPT_TRANSPORT_OK` (preserving `--help` exit `0`, usage/`DriverError` exit `2`, interrupt exit `130`, and non-zero child exit propagation such as `5` and `7`).
  2. Add behavioral tests in `tests/test_adhoc_prompt_runner.py` verifying: (a) transport completion returns `EXIT_PROMPT_TRANSPORT_OK` (`10`), never `0`, across `oc`, `agy`, `kiro`, and `codex`; (b) a failing child exiting with `EXIT_PROMPT_TRANSPORT_OK` (`10`) is remapped to `1` and recorded as `status="failed"`; (c) `state.json`, `events.jsonl`, `execution-report.md`, and `run_viewer.load_run_summary(run_dir)` record `verification_status="unavailable"` and never `"verified"`; (d) stdout (`file=out`) emits the unverified transport notice; and (e) running `aw <host> prompt --file <tracked-prompt-or-plan>` performs zero lifecycle transitions on the file or its metadata log.
  - Depends on: E-01
  - Expected outcome: All ad-hoc prompt, parity, Kiro prompt, and Codex prompt tests pass against the distinct exit-`10` unverified transport contract.
  - Execution state: performed

- [x] E-04 Add behavioral caller-adaptation tests in `tests/test_prompt_runner.py` and `tests/test_research_run.py`, and verify Codex end-to-end caller parity in `tests/test_codex_workflows_parity.py`.
  1. In `tests/test_prompt_runner.py`, add a test where the host prompt adapter returns `runner_shared.EXIT_PROMPT_TRANSPORT_OK` and verify `aw prompt run` returns `0` and transitions a pending prompt to `executed` when `--mark-executed` is passed.
  2. In `tests/test_research_run.py`, add a test exercising `research_run._default_host_turn_runner` with a host adapter returning `runner_shared.EXIT_PROMPT_TRANSPORT_OK` and verify `_default_host_turn_runner` returns `(0, <stdout>)`.
  - Depends on: E-02
  - Expected outcome: Both internal callers are pinned by behavioral tests proving clean translation of `EXIT_PROMPT_TRANSPORT_OK`, and `tests/test_codex_workflows_parity.py` passes end-to-end.
  - Execution state: performed

- [x] E-05 Run static type checking, targeted prompt and research test suites, the bare core pytest suite, and leak scanning, then commit path-scoped via `aw commit 23qup-qot76 -- <changed paths>`.
  - Depends on: E-03, E-04
  - Expected outcome: `mypy`, targeted pytest suites, bare `python3 -m pytest`, and `aw sanitize --agent` pass cleanly, and one path-scoped commit lands inside the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Specification `76hik-sih74` Section 1.3 requires: `"The prompt verb may report transport success, but it must not emit verified, perform lifecycle transitions, or use the run-and-verify success exit code."`
- Existing exit-code tables occupy `0..7` (`agent_workflows/run_cli.py::EXIT_OK` through `EXIT_NOT_A_LEDGER`, `agent_workflows/run_evidence.py::_CLASSIFICATION_EXITS` codes `0..4`, and `agent_workflows/host_capability_registry.py` Kiro codes `3..4`) and `124..143` (timeouts and signals). Code `10` (`EXIT_PROMPT_TRANSPORT_OK`) collides with none of them.
- `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` currently returns `int(returncode)` (which is `0` on transport success) and leaves `item["verification_status"]` unset.
- `agent_workflows/run_viewer.py` renders `[verified]` only when `step.verification_status == "verified"` and renders `-` (neutral) when `step.verification_status == "unavailable"`; `agent_workflows/runner_shared.py::write_report` writes `item["verification_status"]` directly into the `Verify` column.
- Two internal production callers invoke `oc/agy/kiro/codex.main_prompt` directly: `agent_workflows/prompt_run.py::run_prompt_command` (checks `if rc == 0:` before `--mark-executed`, and also backs `agent_workflows/drain_cmd.py::run_drain_command`) and `agent_workflows/research_run.py::_default_host_turn_runner` (feeds `_execute_participant_in_lane`, which checks `if rc != 0:`).
- Existing tests asserting `rc == 0` for `main_prompt` / `run_adhoc_prompt_turn` live in `tests/test_adhoc_prompt_runner.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_kiro_runipd.py`, and `tests/test_codex_runipd.py` (`tests/test_kiro_integration.py` and `tests/test_codex_cli_surface.py` mock `main_prompt` directly; `tests/test_codex_workflows_parity.py` drives `prompt_run` and `research_run` end-to-end through `codex.main_prompt`).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` | Returns `int(returncode)` (`0` on host success), violating specification `76hik-sih74` Section 1.3's prohibition against using the run-and-verify success exit code (`0`). |
| F-02 | `agent_workflows/runner_shared.py::initialize_adhoc_prompt_run` and `run_adhoc_prompt_turn` | Neither sets `item["verification_status"] = "unavailable"` nor prints an explicit transport-only/unverified notice to stdout. |
| F-03 | `agent_workflows/prompt_run.py::run_prompt_command` and `agent_workflows/research_run.py::_default_host_turn_runner` | Both production callers check `rc == 0` / `rc != 0` on host `main_prompt` return values and must translate `EXIT_PROMPT_TRANSPORT_OK` (`10`) to avoid breaking `aw prompt run --mark-executed` and `aw research run`. |
| F-04 | `agent_workflows/runner_shared.py::run_adhoc_prompt_turn` child exit propagation | Without a collision guard, a failing host subprocess that happens to exit `10` would be indistinguishable from transport success; remapping child exit `10` to `1` keeps `EXIT_PROMPT_TRANSPORT_OK` unforgeable by failing children. |

## Proposed changes (ordered, validatable)

1. `E-01`: Add `EXIT_PROMPT_TRANSPORT_OK = 10`, stamp `verification_status="unavailable"` and `outcome="transport-ok"`, print the transport-only stdout notice, and apply the exit-code mapping with collision guard in `agent_workflows/runner_shared.py`.
2. `E-02`: Translate `EXIT_PROMPT_TRANSPORT_OK` cleanly in `agent_workflows/prompt_run.py::run_prompt_command` and `agent_workflows/research_run.py::_default_host_turn_runner`.
3. `E-03`: Update existing exit assertions and add behavioral contract and collision-guard tests in `tests/test_adhoc_prompt_runner.py`, `tests/test_runner_parity_capabilities.py`, `tests/test_kiro_runipd.py`, and `tests/test_codex_runipd.py`.
4. `E-04`: Add caller-adaptation behavioral tests in `tests/test_prompt_runner.py` and `tests/test_research_run.py`, and verify `tests/test_codex_workflows_parity.py` end-to-end.
5. `E-05`: Run mypy, targeted and bare core pytest suites, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart TD
    A["Host turn completes in run_adhoc_prompt_turn"] --> B{"Exception raised?"}
    B -->|KeyboardInterrupt / Stop| INT["status=interrupted, return 130"]
    B -->|DriverError / WorktreeError| ERR2["status=failed, return 2"]
    B -->|No| C{"Host returncode == 0?"}
    C -->|Yes| OK["status=completed, verification_status=unavailable,<br/>outcome=transport-ok, print Transport: ok notice,<br/>return EXIT_PROMPT_TRANSPORT_OK (10)"]
    C -->|No| COL{"returncode == 10?"}
    COL -->|Yes| MAP1["status=failed, verification_status=unavailable,<br/>remap collision to return 1"]
    COL -->|No| PROP["status=failed, verification_status=unavailable,<br/>propagate int(returncode)"]
    OK --> CALL{"Internal caller?"}
    CALL -->|aw prompt run / aw drain / research_run| TRANS["Translate 10 -> 0 internally"]
    CALL -->|Direct aw host prompt| CLI["Process exits 10 (not run-and-verify 0)"]
```

## Deferred / out of scope (with reason)

- Updating `agent_workflows/command_surface.py` `exit_contract` (for `"oc prompt"`, `"agy prompt"`, `"kiro prompt"`, and `"codex prompt"`), `tests/test_exit_vocabulary_boundary.py` allowlist, host prompt `--help` descriptions (including `codex`), `docs/cli-output-contract.md`, and specification `76hik-sih74` preamble alignment: owned by sibling child `32wub-tic83` (Set `hostprompt`, Order 03).
  - Carrier: 32wub-tic83

## Scope check

- Over-scope: none. Only the shared ad-hoc prompt engine, its two internal production callers, and the six test files that assert or pin its exit code are touched.
- Under-scope: none for the runtime exit-code and unverified-contract gap. All four host prompt entrypoints (`oc`, `agy`, `kiro`, `codex`) route through `runner_shared.run_adhoc_prompt_turn`, so updating the shared engine enforces the contract uniformly across all four hosts.

## Required tests / validation

- `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_runipd.py tests/test_codex_runipd.py tests/test_prompt_runner.py tests/test_research_run.py tests/test_codex_workflows_parity.py` (`V-01`, `V-02`, `V-03`, `V-04`).
- `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/prompt_run.py agent_workflows/research_run.py`, bare `python3 -m pytest`, and `aw sanitize --agent` (`V-05`).

## Spec / documentation sync

This child implements specification `76hik-sih74` Section 1.3's transport-only exit and unverified contract in runtime code. Declaration and documentation updates (`agent_workflows/command_surface.py`, `docs/cli-output-contract.md`, host `--help` text, and the specification `76hik-sih74` preamble correction) are performed immediately afterward by sibling child `32wub-tic83`.

## Open questions

### OQ-01: Choice of exact integer `10` for `EXIT_PROMPT_TRANSPORT_OK`

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Specification `76hik-sih74` Section 1.3 forbids using the run-and-verify success exit code (`0`) for `aw <host> prompt` transport completion without naming a specific replacement integer. Codes `0..7` are occupied across `agent_workflows/run_cli.py`, `agent_workflows/run_evidence.py`, and `agent_workflows/host_capability_registry.py`, and `124..255` are reserved for timeouts and POSIX signals. Defaulting `runner_shared.EXIT_PROMPT_TRANSPORT_OK = 10` avoids every collision and stays below `sysexits.h` (`64..78`). Set `hostprompt` orchestrator `83giy-nag36`, which explicitly names `EXIT_PROMPT_TRANSPORT_OK = 10`, was human-approved on `2026-12-12`, and this child plan still awaits human approval before execution so the maintainer may substitute another unused integer in `8..63` with zero structural change.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_adhoc_prompt_runner.py` exercising `runner_shared.run_adhoc_prompt_turn` (`E-01`), proving: host exit `0` returns `EXIT_PROMPT_TRANSPORT_OK` (`10`), child exit `10` remaps to `1` (`status="failed"`), `state.json`/`events.jsonl`/`execution-report.md`/`run_viewer.load_run_summary` record `verification_status="unavailable"` and never `"verified"`, stdout emits the transport-only notice, and zero lifecycle transitions occur on a tracked file passed via `--file`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_adhoc_prompt_runner.py -k "TestTransportOnlyUnverifiedContract"
    [gw0] [ 16%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_all_four_hosts_return_exit_10_unverified_and_emit_notice[oc]
    [gw1] [ 33%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_all_four_hosts_return_exit_10_unverified_and_emit_notice[agy]
    [gw2] [ 50%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_all_four_hosts_return_exit_10_unverified_and_emit_notice[codex]
    [gw3] [ 66%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_host_prompt_file_performs_zero_lifecycle_transitions_on_tracked_records
    [gw5] [ 83%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_all_four_hosts_return_exit_10_unverified_and_emit_notice[kiro]
    [gw4] [100%] PASSED tests/test_adhoc_prompt_runner.py::TestTransportOnlyUnverifiedContract::test_child_exit_10_collision_remapped_to_1_and_all_paths_stay_unverified

    NOTE: 31 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 6 passed in 2.83s ===============================
    ```
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_prompt_runner.py` and `tests/test_research_run.py` exercising `prompt_run.run_prompt_command` and `research_run._default_host_turn_runner` (`E-02`) with a host adapter returning `EXIT_PROMPT_TRANSPORT_OK`, proving `aw prompt run` returns `0` and applies `--mark-executed` while `_default_host_turn_runner` returns `(0, stdout)`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -vv tests/test_prompt_runner.py tests/test_research_run.py -k "test_prompt_run_translates_exit_prompt_transport_ok_and_marks_executed or test_default_host_turn_runner_translates_exit_prompt_transport_ok"
    [gw5] [ 50%] PASSED tests/test_research_run.py::test_default_host_turn_runner_translates_exit_prompt_transport_ok
    [gw4] [100%] PASSED tests/test_prompt_runner.py::test_prompt_run_translates_exit_prompt_transport_ok_and_marks_executed

    NOTE: 21 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 2 passed in 1.97s ===============================
    ```
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: paste the full `python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_runipd.py tests/test_codex_runipd.py` output showing all tests pass with 0 failures and 0 errors against `EXIT_PROMPT_TRANSPORT_OK`.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_runipd.py tests/test_codex_runipd.py
    ........................................................................ [ 56%]
    .......................................................                  [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    127 passed in 10.73s
    ```
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: paste the full `python3 -m pytest tests/test_prompt_runner.py tests/test_research_run.py tests/test_codex_workflows_parity.py` output showing all tests pass with 0 failures and 0 errors.
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_prompt_runner.py tests/test_research_run.py tests/test_codex_workflows_parity.py
    ..................................                                       [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    34 passed in 4.02s
    ```
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: paste actual outputs of `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/prompt_run.py agent_workflows/research_run.py` (0 issues), bare `python3 -m pytest` (pass summary with 0 failures), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), `git status --short`, the `aw commit 23qup-qot76` commit hash, and `git show --stat HEAD` confirming only declared `scope_paths`, this plan file, and optionally `.aw/records/meta/23qup-qot76.jsonl`.
  - Observed evidence:
    ```text
    $ python3 -m mypy agent_workflows/runner_shared.py agent_workflows/prompt_run.py agent_workflows/research_run.py
    Success: no issues found in 3 source files

    $ python3 -m pytest
    NOTE: 11667 tests were deselected by core filter/-m/-k and did not run (default bare run selects 'core' and marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3637 passed, 1 skipped, 7 warnings in 22.84s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12353,"findings":0,"evidence":["leak-scan"],"next":null}

    $ aw commit 23qup-qot76 -m "Enforce distinct transport-only exit code 10 and unverified contract on aw host prompt (23qup-qot76)" -- agent_workflows/runner_shared.py agent_workflows/prompt_run.py agent_workflows/research_run.py tests/test_adhoc_prompt_runner.py tests/test_runner_parity_capabilities.py tests/test_kiro_runipd.py tests/test_codex_runipd.py tests/test_prompt_runner.py tests/test_research_run.py
    aw commit: committed 9 path(s): bf3146576e0d3c3870c29bc4442d5f1627214d2e

    $ git status --short
    (clean working tree after code commit bf3146576e0d3c3870c29bc4442d5f1627214d2e; this plan file updated for E-01..E-05 / V-01..V-05 evidence)

    $ git show --stat --format="%H %s" HEAD
    bf3146576e0d3c3870c29bc4442d5f1627214d2e Enforce distinct transport-only exit code 10 and unverified contract on aw host prompt (23qup-qot76)

     agent_workflows/prompt_run.py            |   7 +-
     agent_workflows/research_run.py          |   4 +
     agent_workflows/runner_shared.py         | 111 +++++++-
     tests/test_adhoc_prompt_runner.py        | 475 ++++++++++++++++++++++++++++++-
     tests/test_codex_runipd.py               |   4 +-
     tests/test_kiro_runipd.py                |   4 +-
     tests/test_prompt_runner.py              |  50 ++++
     tests/test_research_run.py               |  56 ++++
     tests/test_runner_parity_capabilities.py |  10 +-
     9 files changed, 692 insertions(+), 29 deletions(-)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`status: approved` in `aw show 23qup-qot76`) and with prerequisite child `79qed-xof87` in `executed` status (already `executed`); open questions: none blocking (`OQ-01` resolved with default `EXIT_PROMPT_TRANSPORT_OK = 10`). Work in an isolated git worktree under `.aw/worktrees/`, never directly on `main`. Scope fence (declared in `.aw/records/meta/23qup-qot76.jsonl`): only the declared work files plus this plan file (and, implicitly, `.aw/records/meta/23qup-qot76.jsonl`); justify any required edit outside `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: you MUST paste the actual runner output of every command named in `V-01` through `V-05`; never claim a result you did not run. Commit only through `aw commit 23qup-qot76 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 23qup-qot76 --actor <agent/model> --message <summary> --apply` (never use a raw `git mv` to `executed/`).
