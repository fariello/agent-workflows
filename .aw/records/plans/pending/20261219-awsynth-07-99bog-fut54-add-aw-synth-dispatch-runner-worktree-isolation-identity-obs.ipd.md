---
id: 99bog-fut54
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99bog-fut54.jsonl; use `aw show 99bog-fut54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth dispatch runner, worktree isolation, identity observation, retries, and unknown-outcome recovery

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_dispatch.py` to execute headless OpenCode (`oc`) and Antigravity (`agy`) participant dispatches inside isolated detached git worktrees of the frozen commit, enforce argv-only launch safety and OpenCode permission confinement, observe host identity and isolation labels, classify failures with bounded retry backoff, handle `SIGINT` and `unknown-outcome` recovery, and capture per-dispatch timing, token, and cost metrics.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Detached worktrees, outbox capture, and argv builders

- [ ] E-01 Create `agent_workflows/synth_dispatch.py` with detached worktree management, input/outbox staging, and argv-only launch builders for `oc` and `agy` (`37jip-mej96 R-26`, `37jip-mej96 R-27`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-80`, `37jip-mej96 R-81`, `37jip-mej96 R-83`).
  1. Manage one detached git worktree of the frozen source commit per `(participant, stage)` at `worktree_lease.worktrees_root(repo) / f"synth-{run_id}-{label}-{stage}"` (reusable across retries of the same stage attempt). Stage dispatch inputs under `<run_dir>/dispatches/<did>/inputs/` and mirror them to `.aw/state/synth-inputs/<did>/` in the worktree (recording the pre-dispatch input directory digest). Designate `.aw/state/lane-submissions/<did>/` (`lane_containment.LANE_SUBMISSION_SUBDIR`) as the sole outbox.
  2. Build shell-free argv lists (never `shell=True`):
     - `oc`: `opencode run --format json --model <model> [--variant <variant>] [--agent <agent>] --file <worktree-rel-prompt> <fixed-message>`, injecting `OPENCODE_CONFIG_CONTENT` with `lane_containment.LANE_PERMISSION_POLICY` (`external_directory: deny`, `question: deny`), and recording isolation label `enforced`.
     - `agy`: `agy -p <instructions-and-worktree-rel-input-paths> --output-format stream-json --model <model> [--effort <variant>] --dangerously-skip-permissions`, refusing any `-p` prompt exceeding 96 KiB with `prompt-too-large` before launch, never placing inline documents or absolute paths in `-p`, and recording isolation label `instruction-only`.
  3. Enforce that no independence label reads `independent` without the `instruction-only` qualifier for any participant whose isolation is `instruction-only`, and guarantee identical generation inputs across all participants (differing only by budget and unit assignment) with zero peer output visible before the generation barrier.
  4. After each dispatch exits, copy the outbox to `<run_dir>/dispatches/<did>/outbox/` before reading it, check `git status --porcelain` in the worktree (recording warning `worktree-modified` if nonempty and ignoring modified tracked files), re-hash `.aw/state/synth-inputs/<did>/` (recording warning `inputs-modified` if changed), and remove finished worktrees via `git worktree remove --force` (plus stale-worktree cleanup on resume, cancel, finalize, and prune).
  - Depends on: none
  - Expected outcome: Dispatches run in isolated detached worktrees with shell-free argv lists, `oc` permission confinement, honest `enforced` vs `instruction-only` labeling, outbox-only reads, and deterministic worktree cleanup.
  - Execution state: pending

### Task group 2: Execution monitoring, identity observation, metrics, and SIGINT

- [ ] E-02 Add process monitoring, stall watchdog, host identity observation, metrics extraction, and `SIGINT` handling to `agent_workflows/synth_dispatch.py` (`37jip-mej96 R-08`, `37jip-mej96 R-71`, `37jip-mej96 R-89`).
  1. Write the `launched` event (with pid and process start token) before spawning each dispatch, monitor with `stall_progress` observers and `StallWatchdog` (`--stall-timeout`, default 1800 s, `0` disables) plus wall-clock `--dispatch-timeout` (at most `lane_containment.MAX_TURN_TIMEOUT`), and record wall time split into queue wait, dispatch duration, and validation duration.
  2. Observe host model identity after completion using `runners.oc.observe_host_model` (`confirmed` when export matches requested model, `mismatch` when it differs, `unobservable` when absent) and `runners.agy.observe_host_model` (`echoed` when init echo matches, `mismatch` when it differs). Record requested identity in the run directory only, observed identity and `identity_class` in dispatch summaries and events, and fail any `mismatch` with `identity-mismatch` (never retried automatically).
  3. Extract tokens and cost via `run_viewer.extract_log_metrics` when available, otherwise record `cost: "unknown"` and track the count of dispatches with unknown cost in run totals. Write dispatch summaries (argv with prompt replaced by path and digest, exit code, timings, identity class, isolation label, failure class, metrics, raw log SHA-256, and zero session IDs) to both the run directory and `<C>/dispatches/<did>.json`.
  4. Handle `SIGINT`: on first `SIGINT`, stop queuing new dispatches, terminate active dispatches via `runner_shared.terminate_process` using the launching host's `_SIGINT_GRACE_SECONDS` (5.0 s) and `_SIGTERM_GRACE_SECONDS` (2.0 s), record `interrupted`, and exit 1; on a second `SIGINT`, terminate immediately and still record `interrupted`.
  - Depends on: E-01
  - Expected outcome: Every dispatch records split timings, host identity verification, cost coverage, and clean `SIGINT` termination within host grace windows.
  - Execution state: pending

### Task group 3: Failure classification, backoff, concurrency, and `unknown-outcome` recovery

- [ ] E-03 Add failure classification, retry backoff, bounded concurrency, and interrupted-dispatch `unknown-outcome` recovery to `agent_workflows/synth_dispatch.py` (`37jip-mej96 R-84`, `37jip-mej96 R-86a`).
  1. Classify every failed dispatch into one of `spawn-failure`, `nonzero-exit`, `timeout`, `stall`, `truncated`, `malformed`, `provenance-invalid`, `host-auth`, `host-rate-limit`, `identity-mismatch`, or `leak-detected`, detecting `host-auth` and `host-rate-limit` from documented substrings of `render_stream.scan_last_host_error` (defaulting unrecognized errors to `nonzero-exit`).
  2. Retry every class except `host-auth`, `identity-mismatch`, and `leak-detected` within the per-attempt `--retry-budget`, injecting a clock/sleep hook for tests: wait 30 s before retry 1, 120 s before retry 2, and 300 s before later retries, with `host-rate-limit` waiting at least 300 s before every retry.
  3. Enforce `--concurrency` (1 to 8) across parallel generation and candidate-refinement dispatches while checking `cancel-requested.json` between dispatch events.
  4. Implement interrupted-dispatch classification (`launched` without `finished`) for resume: if process pid + start token is alive, refuse with `dispatch-alive`; if dead and outbox copy or worktree outbox holds a valid outcome, adopt with event `recovered-output`; if dead and outbox is empty and host confirms session ended, mark `lost` (consuming one retry); otherwise (including release-1 `oc`/`agy` "cannot say" posture) mark `unknown-outcome`, stopping the run in `waiting-for-human` until resolved via `--recover-result <file>` (validating envelope/digests and recording `recovered-output`) or `--abandon-attempt --reason <text> --by-human` (recording `abandoned` so the attempt may retry within budget).
  - Depends on: E-02
  - Expected outcome: Dispatches retry with exact failure classification and backoff, respect concurrency bounds, and handle crashed dispatches without silently double-charging remote sessions.
  - Execution state: pending

### Task group 4: Behavioral tests and verification

- [ ] E-04 Add `tests/test_synth_dispatch.py`, run full verification, and commit path-scoped (`37jip-mej96 R-08`, `37jip-mej96 R-26`, `37jip-mej96 R-27`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-71`, `37jip-mej96 R-80`, `37jip-mej96 R-81`, `37jip-mej96 R-83`, `37jip-mej96 R-84`, `37jip-mej96 R-86a`, `37jip-mej96 R-89`).
  1. Create `tests/test_synth_dispatch.py` (marked `pytestmark = pytest.mark.core`) using scripted ACE doubles to prove:
     - three parallel generation dispatches receive byte-identical brief blocks and cannot see each other's outputs through their worktrees;
     - `oc` dispatch env sets `OPENCODE_CONFIG_CONTENT` with `external_directory: deny` and `question: deny` (`isolation: enforced`), `agy` dispatch passes `--model ... --effort ...` (`isolation: instruction-only`), `agy` `-p` >96 KiB refuses `prompt-too-large`, shell metacharacters `$(touch /tmp/x)` in a brief create no file, and `worktree-modified` and `inputs-modified` warnings trigger without leaking files to records;
     - worktrees are removed cleanly after completion and stale worktrees are reclaimed on resume;
     - OpenCode export model mismatch fails with `identity-mismatch`, is not retried, and stops in `waiting-for-human`;
     - `429` classifies as `host-rate-limit` waiting >=300 s (test clock), `401` classifies as `host-auth` with zero retries, and `SIGINT` records `interrupted` and exits 1;
     - missing cost reports `cost: unknown` with unknown-cost counts in totals and split queue/dispatch/validation timings;
     - killed dispatch with empty outbox and "cannot say" host enters `unknown-outcome` (`unknown-outcome-unresolved` on bare resume), resolved cleanly by `--recover-result` or `--abandon-attempt --reason --by-human`.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 99bog-fut54 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Headless host drivers moved to `agent_workflows/runners/oc.py` (`observe_host_model`, `_SIGINT_GRACE_SECONDS = 5.0`, `_SIGTERM_GRACE_SECONDS = 2.0`) and `agent_workflows/runners/agy.py` (`observe_host_model`, `_SIGINT_GRACE_SECONDS`, `_SIGTERM_GRACE_SECONDS`).
- `lane_containment.LANE_PERMISSION_POLICY`, `LANE_SUBMISSION_SUBDIR`, `MAX_TURN_TIMEOUT`, `worktree_lease.worktrees_root`, `runner_shared.terminate_process`, `stall_progress`, `render_stream.scan_last_host_error`, and `run_viewer.extract_log_metrics` are all available for direct reuse.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` | Since `37jip-mej96` was pinned, `oc_runipd.py` and `agy_runipd.py` relocated under `agent_workflows/runners/{oc,agy}.py` while keeping `observe_host_model` and the `_SIGINT_GRACE_SECONDS`/`_SIGTERM_GRACE_SECONDS` constants. |
| F-02 | `37jip-mej96` `R-86a` | Neither `oc` nor `agy` currently proves a dead local process terminated its remote session, so `synth_dispatch.py` defaults both hosts to "cannot say" unless an explicit host probe hook confirms termination in tests or future host updates. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_dispatch.py` with worktree/outbox lifecycle and `oc`/`agy` argv builders.
2. `E-02`: Add watchdog monitoring, host identity observation, split timings/cost metrics, and `SIGINT` handling.
3. `E-03`: Add failure classification, backoff retries, concurrency bounds, and `unknown-outcome` recovery.
4. `E-04`: Add `tests/test_synth_dispatch.py`, run full verification, and commit path-scoped.

```mermaid
stateDiagram-v2
    [*] --> planned
    planned --> launched: write launched event and spawn
    launched --> finished_valid: outcome and identity valid
    launched --> finished_invalid: classified failure (R-84)
    launched --> lost: dead, empty outbox, host confirms ended
    launched --> unknown_outcome: dead, empty outbox, host cannot say
    unknown_outcome --> recovered: decide --recover-result
    unknown_outcome --> abandoned: decide --abandon-attempt --by-human
    finished_invalid --> planned: retryable and budget > 0
    lost --> planned: budget > 0
    abandoned --> planned: budget > 0
    finished_valid --> [*]
    recovered --> [*]
```

## Deferred / out of scope (with reason)

- Codex and Claude Code dispatch adapters are deferred past release 1 (`37jip-mej96` Section 1.6); external execution uses `--prepare-only` plus `import --returns` (sibling child `18piz-mus56`).
  - Carrier: 18piz-mus56
- Measuring `agy --sandbox` enforcement was completed separately in backlog `80waj-nam76`.
  - Carrier: 80waj-nam76
  - Carrier-Evidence: .aw/records/backlog/done/20261106-specflow-01-80waj-nam76-measure-agy-sandbox.backlog.md

## Scope check

- Over-scope: none. Only `agent_workflows/synth_dispatch.py` and `tests/test_synth_dispatch.py` are in scope.
- Under-scope: none.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_dispatch.py` (`V-01` through `V-04`).
- `python3 -m mypy agent_workflows/synth_dispatch.py` (`V-04`).
- Bare `python3 -m pytest` and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Implements specification `37jip-mej96` dispatch, isolation, identity, retry, and recovery requirements (`R-08`, `R-26`, `R-27`, `R-29`, `R-29a`, `R-71`, `R-80`, `R-81`, `R-83`, `R-84`, `R-86a`, `R-89`).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) three generation dispatches receive byte-identical brief blocks and cannot read peer outputs through their worktrees (`37jip-mej96 AC-3`); (b) worktree writes trigger `worktree-modified` without reaching records (`37jip-mej96 AC-44`), input edits trigger `inputs-modified` (`37jip-mej96 AC-72`), `oc` carries `OPENCODE_CONFIG_CONTENT` deny policy while `agy` is `not-controlled` / `instruction-only` (`37jip-mej96 AC-44b`, `37jip-mej96 AC-96`), and `agy` passes `--model ... --effort ...` (`37jip-mej96 AC-10`); (c) no `synth-<run>-*` worktrees remain after finalize or crash-resume (`37jip-mej96 AC-44c`); and (d) argv lists never invoke a shell and `$(touch /tmp/x)` creates no file (`37jip-mej96 AC-73`).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) `SIGINT` during a dispatch records `interrupted` and exits 1 (`37jip-mej96 AC-8`); (b) OpenCode export model mismatch fails as `identity-mismatch`, is not retried, and stops in `waiting-for-human` (`37jip-mej96 AC-41`); and (c) missing cost reports `cost: unknown` with unknown-cost total count and split queue/dispatch/validation timings (`37jip-mej96 AC-74`).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) `429` classifies as `host-rate-limit` waiting >=300 s (test clock) and `401` classifies as `host-auth` with zero retries (`37jip-mej96 AC-46`); and (b) killed dispatch with empty outbox and "cannot say" host enters `unknown-outcome`, bare resume exits 2 `unknown-outcome-unresolved`, `--recover-result` adopts a valid result with no relaunch, and `--abandon-attempt --reason` requires `--by-human` and allows retry (`37jip-mej96 AC-91`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_dispatch.py`, `python3 -m mypy agent_workflows/synth_dispatch.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 99bog-fut54`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `67ras-gic15`, `38cay-zon70`, and `80kev-sec91` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 99bog-fut54`): `agent_workflows/synth_dispatch.py`, `tests/test_synth_dispatch.py`, plus this plan; do not expand scope casually. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 99bog-fut54 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 99bog-fut54 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
