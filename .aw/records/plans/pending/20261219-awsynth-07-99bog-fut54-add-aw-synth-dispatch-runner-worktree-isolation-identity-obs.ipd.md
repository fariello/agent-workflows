---
id: 99bog-fut54
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/99bog-fut54.jsonl; use `aw show 99bog-fut54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add aw synth dispatch runner, worktree isolation, identity observation, retries, and unknown-outcome recovery

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create `agent_workflows/synth_dispatch.py` to execute headless OpenCode (`oc`) and Antigravity (`agy`) Agent Coding Environment (ACE) participant dispatches inside isolated detached git worktrees of the frozen commit, enforce argv-only launch safety and OpenCode permission confinement, observe host identity and isolation labels, classify failures with bounded retry backoff, handle `SIGINT` and `unknown-outcome` recovery, and capture per-dispatch timing, token, and cost metrics.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Detached worktrees, outbox capture, and argv builders

- [x] E-01 Create `agent_workflows/synth_dispatch.py` with detached worktree management, input/outbox staging, and argv-only launch builders for `oc` and `agy` (`37jip-mej96 R-26`, `37jip-mej96 R-27`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-80`, `37jip-mej96 R-81`, `37jip-mej96 R-83`).
  1. Manage one detached git worktree (`git worktree add --detach`) of the frozen source commit per `(participant, stage)` at `agent_workflows/worktree_lease.py::worktrees_root(repo) / f"synth-{run_id}-{label}-{stage}"` after validating that `run_id`, `label`, and `stage` contain safe identifier tokens only (reusable across retries of the same stage attempt). Stage dispatch inputs under `<run_dir>/dispatches/<did>/inputs/` and mirror them to `.aw/state/synth-inputs/<did>/` in the worktree (recording the pre-dispatch input directory manifest Secure Hash Algorithm 256-bit (SHA-256) digest). Designate `.aw/state/lane-submissions/<did>/` (`agent_workflows/lane_containment.py::LANE_SUBMISSION_SUBDIR`) as the sole outbox.
  2. Build shell-free argv lists (never `shell=True`, exposing injectable binary/subprocess launcher seams for scripted ACE doubles):
     - `oc`: `[oc_bin, "run", "--format", "json", "--model", model, *( ["--variant", variant] if variant else [] ), *( ["--agent", agent] if agent else [] ), "--file", worktree_rel_prompt, fixed_message]`, constructing `OPENCODE_CONFIG_CONTENT` (`agent_workflows/lane_containment.py::OPENCODE_RUNTIME_CONFIG_ENV`) via `agent_workflows/lane_containment.py::build_permission_policy_env(os.environ.get(OPENCODE_RUNTIME_CONFIG_ENV), LANE_PERMISSION_POLICY)` (preserving operator config keys while enforcing `external_directory: deny` and `question: deny`, never blind-overwriting), and recording isolation label `enforced`.
     - `agy`: `[agy_bin, "-p", prompt_text, "--output-format", "stream-json", "--model", model, *( ["--effort", variant] if variant else [] ), "--dangerously-skip-permissions"]`, refusing any `-p` prompt exceeding 96 kibibytes (KiB) (`96 * 1024` UTF-8 bytes) with `prompt-too-large` before launch, refusing inline documents or absolute paths in `-p`, and recording isolation label `instruction-only`.
  3. Provide `format_independence_label(independence, isolation)` enforcing `R-29a` so no independence label reads `independent` without the `instruction-only` qualifier when `isolation == "instruction-only"`, and guarantee identical generation inputs across all participants (differing only by budget and unit assignment) with zero peer output visible before the generation barrier.
  4. After each dispatch exits, copy the outbox safely (non-symlink-following, rejecting any symlink or entry resolving outside the worktree outbox) to `<run_dir>/dispatches/<did>/outbox/` before reading it, check `git status --porcelain` in the worktree (recording warning `worktree-modified` if nonempty and never copying modified tracked files into records), re-hash `.aw/state/synth-inputs/<did>/` against its pre-dispatch manifest digest (recording warning `inputs-modified` if any file was added, removed, or edited), and provide `remove_dispatch_worktree` / `cleanup_run_worktrees` using `git worktree remove --force` (plus `git worktree prune`) on stage completion, resume, cancel, finalize, and prune.
  - Depends on: none
  - Expected outcome: Dispatches run in isolated detached worktrees with shell-free argv lists, non-destructive `oc` permission confinement, honest `enforced` vs `instruction-only` labeling, symlink-safe outbox-only reads, and deterministic worktree cleanup.
  - Execution state: performed

### Task group 2: Execution monitoring, identity observation, metrics, and SIGINT

- [x] E-02 Add process monitoring, stall watchdog, host identity observation, metrics extraction, and `SIGINT` handling to `agent_workflows/synth_dispatch.py` (`37jip-mej96 R-08`, `37jip-mej96 R-71`, `37jip-mej96 R-89`).
  1. Write the `launched` event (with process identifier (PID), process start token via `agent_workflows/worktree_lease.py::_process_start_token`, and attempt number) before spawning each dispatch and decrement the shared run dispatch counter (`R-37`) on every attempt and retry. Monitor with `agent_workflows/runner_shared.py::StallWatchdog` (using `agent_workflows/stall_progress.py` observers and a host-bound reaper calling `agent_workflows/runner_shared.py::terminate_process` with the launching host's grace constants; `--stall-timeout` default 1800 s, `0` disables) plus wall-clock `--dispatch-timeout` (default 90 min for generate/synthesize, 45 min otherwise, capped at `agent_workflows/lane_containment.py::MAX_TURN_TIMEOUT` = 28800 s). Record wall time split into `queue_wait_s`, `dispatch_s`, and `validation_s`.
  2. Observe host model identity after completion:
     - For `oc`: extract `session_id` from the JSON Lines (JSONL) attempt log and call `agent_workflows/runners/oc.py::observe_host_model(session_id, options, launcher=oc_export_launcher, repo_root=repo_root)` behind an injectable seam (because `oc.observe_host_model` skips spawning under pytest unless `launcher` is injected). Normalize `f"{host_model_provider}/{host_model}"` when `host_model_provider` is non-empty and `host_model` contains no `/`, classifying `confirmed` on match, `mismatch` on disagreement, and `unobservable` when absent.
     - For `agy`: parse the `agy` `stream-json` attempt log's `init` event directly (matching `agent_workflows/runners/agy.py` lines 3375-3389, because `runners.agy.observe_host_model` only reads `_INIT_MODEL_ECHO` populated by `run_agy_turn`, which synth does not call), classifying `echoed` on match, `mismatch` on disagreement, and `unobservable` when absent.
     Record `requested` identity (profile, runner, model ID, variant) strictly in the gitignored run directory (`<run_dir>/dispatches/<did>/request.json`), record `observed` identity and `identity_class` in dispatch summaries and events, and fail any `mismatch` with `identity-mismatch` (zero automatic retries, stopping the run in `waiting-for-human` reason `identity-mismatch`).
  3. Extract tokens and cost via `agent_workflows/run_viewer.py::extract_log_metrics(log_path)` (`(cost, tokens)`), recording `cost: "unknown"` whenever `cost is None` and accumulating `unknown_cost_dispatches` in run totals. Write `<C>/dispatches/<did>.json` (`synth_schema: 1`, mirrored atomically) and `<run_dir>/dispatches/<did>/summary.json` containing sanitized `argv` (prompt text replaced by companion/worktree-relative path and SHA-256 digest, zero absolute paths), exit code, split timings, observed identity and `identity_class`, isolation label, failure class, tokens/cost, raw log SHA-256, and zero session IDs.
  4. Handle `SIGINT`: install a scoped signal handler (always restoring the previous handler in `finally`); on first `SIGINT`, stop queuing new dispatches, terminate active dispatches via `runner_shared.terminate_process` passing the launching host's `_SIGINT_GRACE_SECONDS` (5.0 s) and `_SIGTERM_GRACE_SECONDS` (2.0 s) from `agent_workflows/runners/oc.py` or `agent_workflows/runners/agy.py`, record `interrupted` in `events.jsonl` (mirrored to `<C>`), and return/exit 1; on a second `SIGINT`, terminate immediately (`kill`) and still record `interrupted`.
  - Depends on: E-01
  - Expected outcome: Every dispatch records split timings, accurate `oc` and `agy` host identity verification, cost coverage, zero-session-ID companion summaries, and clean `SIGINT` termination within host grace windows.
  - Execution state: performed

### Task group 3: Failure classification, backoff, concurrency, and `unknown-outcome` recovery

- [x] E-03 Add failure classification, retry backoff, bounded concurrency, and interrupted-dispatch `unknown-outcome` recovery to `agent_workflows/synth_dispatch.py` (`37jip-mej96 R-84`, `37jip-mej96 R-86a`).
  1. Classify every failed dispatch into one of the eleven closed classes: `spawn-failure`, `nonzero-exit`, `timeout`, `stall`, `truncated`, `malformed`, `provenance-invalid`, `host-auth`, `host-rate-limit`, `identity-mismatch`, or `leak-detected`. Inspect `agent_workflows/render_stream.py::scan_last_host_error(log_path)` (returning `(name, message) | None`, with fallback to captured stderr) for documented `host-auth` (`401`, `403`, `unauthorized`, `authentication`, `invalid api key`) and `host-rate-limit` (`429`, `rate limit`, `too many requests`, `quota`, `overloaded`) substrings, defaulting unrecognized nonzero exits to `nonzero-exit`.
  2. Retry every class except `host-auth`, `identity-mismatch`, and `leak-detected` within the per-attempt `--retry-budget` (and shared dispatch counter), injecting `clock_fn` and `sleep_fn` hooks for deterministic tests: wait 30 s before retry 1, 120 s before retry 2, and 300 s before retry 3+, with `host-rate-limit` waiting at least 300 s (`max(schedule, 300.0)`) before every retry.
  3. Enforce `--concurrency` (1 to 8) across parallel generation and candidate-refinement dispatches while checking `<run_dir>/cancel-requested.json` between dispatch events and stopping cleanly on cancel request.
  4. Implement interrupted-dispatch classification (`reconcile_interrupted_dispatches`, `launched` without `finished`) plus `recover_unknown_outcome` and `abandon_unknown_outcome`:
     - Check process liveness via `agent_workflows/platform_lock.py::pid_alive(pid)` AND matching `worktree_lease._process_start_token(pid) == recorded_start_token` (so recycled PIDs do not false-trigger); if alive and matching, refuse with exit 2 `dispatch-alive`.
     - If dead and `<run_dir>/dispatches/<did>/outbox/` or worktree outbox holds a valid outcome (`agent_workflows/synth_outcome.py`), adopt with event `recovered-output` (no relaunch).
     - If dead and outbox holds no valid outcome, query an injectable `host_session_probe(host, session_id)` (defaulting to `"cannot-say"` for release-1 `oc` and `agy` per `R-86a`): if `"ended"`, mark `lost` (consuming one retry); otherwise mark `unknown-outcome`, stop in `waiting-for-human` (`unknown-outcome`), and refuse bare resume with exit 2 `unknown-outcome-unresolved`.
     - `recover_unknown_outcome(run_dir, did, result_file)` validates the file against the dispatch's `input_digest` via `synth_outcome` and adopts it with event `recovered-output` (no relaunch); `abandon_unknown_outcome(run_dir, did, *, reason, by_human)` exits 2 if `not by_human` or empty `reason`, else records `abandoned` so the next resume may retry within budget.
  - Depends on: E-02
  - Expected outcome: Dispatches retry with exact failure classification and backoff, respect concurrency and cancel requests, and handle crashed dispatches without silently double-charging remote sessions.
  - Execution state: performed

### Task group 4: Behavioral tests and verification

- [x] E-04 Add `tests/test_synth_dispatch.py`, run full verification, and commit path-scoped (`37jip-mej96 R-08`, `37jip-mej96 R-26`, `37jip-mej96 R-27`, `37jip-mej96 R-29`, `37jip-mej96 R-29a`, `37jip-mej96 R-71`, `37jip-mej96 R-80`, `37jip-mej96 R-81`, `37jip-mej96 R-83`, `37jip-mej96 R-84`, `37jip-mej96 R-86a`, `37jip-mej96 R-89`).
  1. Create `tests/test_synth_dispatch.py` (marked `pytestmark = pytest.mark.core`) using scripted ACE doubles to prove:
     - three parallel generation dispatches receive byte-identical brief blocks and cannot see each other's outputs through their worktrees;
     - `oc` dispatch env merges `LANE_PERMISSION_POLICY` (`external_directory: deny`, `question: deny`) into `OPENCODE_CONFIG_CONTENT` via `build_permission_policy_env` preserving existing operator keys (`isolation: enforced`), `agy` dispatch passes `--model ... --effort ...` (`isolation: instruction-only`, never labelled `independent` without `instruction-only`), `agy` `-p` >96 KiB UTF-8 bytes refuses `prompt-too-large`, shell metacharacters `$(touch /tmp/x)` in a brief create no file, symlink escaping outbox is rejected, and `worktree-modified` and `inputs-modified` warnings trigger without leaking files to records;
     - finished worktrees are removed cleanly (`git worktree list` shows no `synth-<run>-*`) and stale worktrees are reclaimed by `cleanup_run_worktrees`;
     - OpenCode export model mismatch (via injected `oc_export_launcher`) fails with `identity-mismatch`, is not retried, and stops in `waiting-for-human`, while matching OpenCode export classifies `confirmed` and matching/mismatched `agy` `init` stream-json events classify `echoed`/`mismatch`;
     - `429` classifies as `host-rate-limit` waiting >=300 s (test clock), `401` classifies as `host-auth` with zero retries, and `SIGINT` terminates active dispatches within host grace, records `interrupted`, restores the signal handler, and exits 1;
     - missing cost reports `cost: unknown` with `unknown_cost_dispatches` in run totals, split `queue_wait_s`/`dispatch_s`/`validation_s` timings, and zero session IDs or absolute paths in `<C>/dispatches/<did>.json`;
     - killed dispatch with empty outbox and "cannot say" host enters `unknown-outcome` (bare resume refusal `unknown-outcome-unresolved`), `recover_unknown_outcome` adopts a valid result with no relaunch, `abandon_unknown_outcome` exits 2 without `by_human=True` and records `abandoned` with `by_human=True` allowing retry, and a confirmed-ended host probe marks `lost`.
  2. Run targeted pytest, `mypy`, bare `python3 -m pytest`, and `aw sanitize --agent`, verify `git diff --cached --name-only`, and commit via `aw commit 99bog-fut54 -- <paths>`.
  - Depends on: E-03
  - Expected outcome: All targeted tests, full test suite, type checks, and leak sanitizer pass cleanly, and one path-scoped commit lands.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Headless host drivers live under `agent_workflows/runners/oc.py` (`observe_host_model`, `_SIGINT_GRACE_SECONDS = 5.0`, `_SIGTERM_GRACE_SECONDS = 2.0`) and `agent_workflows/runners/agy.py` (`_SIGINT_GRACE_SECONDS = 5.0`, `_SIGTERM_GRACE_SECONDS = 2.0`, `init` event echo parsing). `runners.agy.observe_host_model` reads only `_INIT_MODEL_ECHO` populated by `run_agy_turn`, and `runners.oc.observe_host_model` skips spawning under pytest unless `launcher=` is injected.
- `agent_workflows/lane_containment.py` provides `LANE_PERMISSION_POLICY`, `OPENCODE_RUNTIME_CONFIG_ENV`, `build_permission_policy_env` (non-destructive merge preserving operator keys), `LANE_SUBMISSION_SUBDIR`, and `MAX_TURN_TIMEOUT` (`28800.0`).
- `agent_workflows/runner_shared.py::StallWatchdog` (not `stall_progress.py`) owns stall enforcement with injectable `reaper=` and `progress_checker=`, paired with `agent_workflows/stall_progress.py` observers and `agent_workflows/runner_shared.py::terminate_process`.
- `agent_workflows/worktree_lease.py::worktrees_root` and `_process_start_token`, `agent_workflows/platform_lock.py::pid_alive`, `agent_workflows/render_stream.py::scan_last_host_error`, and `agent_workflows/run_viewer.py::extract_log_metrics` are available for direct reuse.

## Findings

| Id | Evidence | Finding |
| --- | --- | --- |
| F-01 | `agent_workflows/runners/oc.py::observe_host_model` (lines 4284-4506) and `agent_workflows/runners/agy.py::observe_host_model` (lines 3385-3426) | `runners.agy.observe_host_model` only consumes `_INIT_MODEL_ECHO` written by `run_agy_turn`, so `synth_dispatch.py` must parse the `agy` attempt log's `init` event directly; `runners.oc.observe_host_model` returns `{host_model, host_model_provider, ...}` and requires an injected `launcher=` under pytest. |
| F-02 | `agent_workflows/runner_shared.py::StallWatchdog` (line 53732) and `agent_workflows/lane_containment.py::build_permission_policy_env` (line 2663) | `StallWatchdog` lives in `runner_shared.py` (not `stall_progress.py`), and `lane_containment.build_permission_policy_env` merges `LANE_PERMISSION_POLICY` into `OPENCODE_CONFIG_CONTENT` without blindly discarding operator keys. |
| F-03 | `37jip-mej96` `R-86a` and `agent_workflows/worktree_lease.py::_process_start_token` | Neither `oc` nor `agy` currently proves a dead local process terminated its remote session, so `synth_dispatch.py` defaults both hosts to `"cannot-say"` behind an injectable `host_session_probe` and pairs `platform_lock.pid_alive` with `_process_start_token` for stale-PID-safe liveness checks. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `agent_workflows/synth_dispatch.py` with detached worktree/symlink-safe outbox lifecycle, `oc`/`agy` argv builders, `build_permission_policy_env`, and `R-29a` independence-label qualification.
2. `E-02`: Add `runner_shared.StallWatchdog` monitoring, `oc` (`observe_host_model` + seam) and `agy` (`init`-event) identity observation, split timings/cost metrics, privacy-safe companion summaries, and scoped `SIGINT` handling.
3. `E-03`: Add failure classification (`scan_last_host_error`), backoff retries, concurrency + cancel polling, and `unknown-outcome` reconciliation/recovery/abandonment.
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
- Finalizing `## Synthesis provenance` text and full `resume --apply` stage-loop integration (end-to-end limbs of `AC-8`, `AC-44c`, `AC-91`, and `AC-96`) are owned by sibling children `18piz-mus56` (Order 10), `95wan-xax29` (Order 11), and `43fuv-pec81` (Order 13).
  - Carrier: 18piz-mus56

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

- [x] V-01 validates E-01
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) three generation dispatches receive byte-identical brief blocks and cannot read peer outputs through their worktrees (`37jip-mej96 AC-3`); (b) worktree writes trigger `worktree-modified` without reaching records (`37jip-mej96 AC-44`), input edits trigger `inputs-modified` (`37jip-mej96 AC-72`), outbox symlink escapes are rejected, `oc` carries merged `OPENCODE_CONFIG_CONTENT` deny policy via `build_permission_policy_env` while `agy` is `instruction-only` and `format_independence_label` never emits unqualified `independent` for `instruction-only` (`37jip-mej96 AC-44b`, `37jip-mej96 AC-96`; `## Synthesis provenance` rendering is proven in `95wan-xax29`), and `agy` passes `--model ... --effort ...` (`37jip-mej96 AC-10`); (c) `remove_dispatch_worktree` / `cleanup_run_worktrees` leave no `synth-<run>-*` worktrees in `git worktree list` (`37jip-mej96 AC-44c`; full finalize/resume orchestration is proven in `18piz-mus56`/`95wan-xax29`); and (d) argv lists never invoke a shell and `$(touch /tmp/x)` creates no file (`37jip-mej96 AC-73`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_dispatch.py
    tests/test_synth_dispatch.py::test_parallel_generation_byte_identical_briefs_and_worktree_isolation PASSED [ 50%]
    tests/test_synth_dispatch.py::test_worktree_modified_inputs_modified_symlink_escape_and_shell_safety PASSED [ 14%]
    tests/test_synth_dispatch.py::test_worktree_cleanup_and_stale_reclamation PASSED [ 35%]
    tests/test_synth_dispatch.py::test_cleanup_run_worktrees_preserves_keep_stages_with_hyphenated_labels PASSED [ 21%]
    tests/test_synth_dispatch.py::test_copy_outbox_safely_leaves_no_partial_files_on_late_symlink PASSED [ 42%]
    tests/test_synth_dispatch.py::test_oc_permission_merge_and_agy_argv_guards_and_independence_labels PASSED [100%]
    tests/test_synth_dispatch.py::test_agy_launch_rejects_inline_doc_from_synth_templates_and_accepts_staged PASSED [  7%]
    14 passed in 3.69s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) `SIGINT` during a dispatch terminates active dispatches within host grace, records `interrupted`, restores the prior signal handler, and exits 1 (`37jip-mej96 AC-8`; subsequent `resume --apply` completion is proven in `18piz-mus56`/`43fuv-pec81`); (b) OpenCode export model mismatch (via injected `oc_export_launcher`) fails as `identity-mismatch`, is not retried, and stops in `waiting-for-human`, while matching `oc` export classifies `confirmed` and `agy` `init` stream-json echoes classify `echoed`/`mismatch` (`37jip-mej96 AC-41`); and (c) missing cost reports `cost: unknown` with `unknown_cost_dispatches` total count, split `queue_wait_s`/`dispatch_s`/`validation_s` timings, and zero session IDs or absolute paths in `<C>/dispatches/<did>.json` (`37jip-mej96 AC-74`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_dispatch.py
    tests/test_synth_dispatch.py::test_sigint_terminates_active_dispatch_restores_handler_and_exits_1 PASSED [ 64%]
    tests/test_synth_dispatch.py::test_sigint_interrupts_real_retry_backoff_immediately PASSED [ 71%]
    tests/test_synth_dispatch.py::test_host_identity_observation_oc_and_agy_and_mismatch_stops_run PASSED [ 57%]
    tests/test_synth_dispatch.py::test_metrics_unknown_cost_split_timings_and_companion_privacy PASSED [ 85%]
    14 passed in 3.69s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste pytest output from `tests/test_synth_dispatch.py` proving: (a) `429` classifies as `host-rate-limit` waiting >=300 s (test clock) and `401` classifies as `host-auth` with zero retries (`37jip-mej96 AC-46`); and (b) killed dispatch with empty outbox and `"cannot-say"` host enters `unknown-outcome` via `reconcile_interrupted_dispatches`, bare resume refusal returns `unknown-outcome-unresolved`, `recover_unknown_outcome` adopts a valid result with no relaunch, `abandon_unknown_outcome` exits 2 without `by_human=True` and records `abandoned` with `by_human=True` allowing retry, and confirmed-ended host probe marks `lost` (`37jip-mej96 AC-91`; CLI `aw synth decide` wiring is proven in `18piz-mus56`/`12boz-zix68`).
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -v tests/test_synth_dispatch.py
    tests/test_synth_dispatch.py::test_failure_classification_backoff_and_shared_counter PASSED [ 28%]
    tests/test_synth_dispatch.py::test_cancel_request_stops_batch_between_dispatches PASSED [ 92%]
    tests/test_synth_dispatch.py::test_reconcile_interrupted_unknown_outcome_recover_abandon_and_lost PASSED [ 78%]
    14 passed in 3.69s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste final summary lines of `python3 -m pytest -o addopts="" -q -n auto tests/test_synth_dispatch.py`, `python3 -m mypy agent_workflows/synth_dispatch.py`, bare `python3 -m pytest`, `aw sanitize --agent`, and `git diff --cached --name-only` recorded before `aw commit 99bog-fut54`.
  - Observed evidence:
    ```text
    $ python3 -m pytest -o addopts="" -q -n auto tests/test_synth_dispatch.py
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    14 passed in 2.60s

    $ python3 -m mypy agent_workflows/synth_dispatch.py
    Success: no issues found in 1 source file

    $ python3 -m pytest
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3963 passed, 1 skipped, 7 warnings in 28.89s

    $ aw sanitize --agent
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":12551,"findings":0,"evidence":["leak-scan"],"next":null}

    $ git diff --cached --name-only
    (empty index before path-scoped `aw commit 99bog-fut54 -- agent_workflows/synth_dispatch.py tests/test_synth_dispatch.py .aw/records/plans/pending/20261219-awsynth-07-99bog-fut54-add-aw-synth-dispatch-runner-worktree-isolation-identity-obs.ipd.md`)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) or an authorized automated clear (`Status: auto-approved`) and after prerequisite children `67ras-gic15`, `38cay-zon70`, and `80kev-sec91` reach `executed`. Scope fence (declared `scope_paths`, inspect with `aw show 99bog-fut54`): `agent_workflows/synth_dispatch.py`, `tests/test_synth_dispatch.py`, plus this plan; justify any out-of-scope edit with `--scope-reason` and any declared-but-unmodified path with `--scope-ack` on `aw ipd finalize`. This plan has no blocking open questions. Paste actual command output for every `V-*` item; never claim that an unrun check passed. Commit only this plan's changed files through `aw commit 99bog-fut54 -- <paths>`; never push without an explicit human instruction. Lifecycle transition: when running as an isolated runner worker (`AW_EXECUTION_ROLE=worker`), fill the `E-*` and `V-*` items, commit, and leave finalization to the runner. When running standalone, after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass`, run `aw ipd finalize 99bog-fut54 --actor <agent/model> --message "<summary>" --apply`; never hand-run `git mv` to `executed/`.
