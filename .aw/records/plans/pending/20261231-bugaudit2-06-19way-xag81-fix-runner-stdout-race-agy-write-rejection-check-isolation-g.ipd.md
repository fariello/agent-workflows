---
id: 19way-xag81
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/19way-xag81.jsonl; use `aw show 19way-xag81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix runner stdout race, agy write-rejection check, isolation gates, and resume state

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Keep each research participant's output separate and save complete lists of participants (rosters). Require evidence of a successful workspace write before treating an Antigravity rejection as harmless. Reject unsafe integrations and inconsistent handoff packets. Apply the same rerun rules to tracked prompts by file and by identifier. Preserve Kiro and Codex session bindings when resuming with the same model.

The bug assessment `20261231-183550` assigned the roster half of BUG-22 and BUG-30 through BUG-36 to this child of the audit coordinator `84hic-huh62`. **Do not execute this plan directly.** Round 2 requires splitting this 10-path, 8-bug plan into four zero-source-overlap domain child plans under replacement Set `runguard26` (see the review record for `19way-xag81`, Round 2 Step R6): concurrent research turns and roster saves (`BUG-22` part 2, `BUG-30`), Antigravity write-rejection verification (`BUG-31`), orchestration isolation gates and handoff packet integrity (`BUG-32`, `BUG-33`, `BUG-34`), and tracked prompt guards, Kiro/Codex session continuity, runner-guide updates, and combined validation (`BUG-35`, `BUG-36`, plus combined `E-05` checks). Carry all five `E-*`/`V-*` obligations, the `BUG-22` roster carrier link with `21vay-mef19` (slated for `storlock26`), and `blocks_release: next` across the replacement Set. Each replacement requires fresh review and explicit human approval.

A host adapter calls the selected runner. The integration gate checks completed implementation lanes before merging. A lane is an isolated Git working tree. A handoff packet carries the inputs for a separate session. A resume handoff records a host or model switch. These records serve different purposes.

```mermaid
classDiagram
    class ResearchRunner
    class PromptAdapter
    class HostRunner
    class IntegrationGate
    ResearchRunner --> PromptAdapter : submits one turn per participant
    PromptAdapter --> HostRunner : selects a host
    HostRunner --> IntegrationGate : submits completed implementation lanes
```

```mermaid
flowchart TD
    Resume["Resume Kiro or Codex"] --> Switch{"New handoff in this invocation?"}
    Switch -->|No| Keep["Keep session bindings"]
    Switch -->|Yes| Clear{"Did this handoff clear sessions?"}
    Clear -->|No| Keep
    Clear -->|Yes| Reset["Clear the affected host bindings"]
    Keep --> Check["Enforce session and worktree isolation"]
    Reset --> Check
```

## Detailed Implementation Checklist (TODO)

In the four replacement child plans under `runguard26`, give each step one concern and a matching validation. Aim for about five steps and at most eight work paths per child plan. Record an action receipt and check a step only after performing it. Allowed states are blocked, failed, pending and performed. Completion requires performed for every step.

### Task group 1: Research and Antigravity turn safety

- [ ] E-01 Protect concurrent research turns and roster saves in `agent_workflows/research_run.py` (Order 01 of `runguard26`, as separate steps inside that child).
  1. BUG-22, roster portion. In `save_rosters`, pass the version 1 payload to `agent_workflows/runner_shared.py::atomic_write_json`. This helper writes a unique temporary file in the destination directory, closes it before replacement and removes leftovers on failure. Keep the sorted output, trailing newline and returned path.
  2. BUG-30. In `_default_host_turn_runner`, validate the runner through `agent_workflows/prompt_run.py::_prompt_adapter_for` before spawn, then isolate each default host adapter invocation in its own process with a separate standard output pipe using `agent_workflows/runner_shared.py::pinned_module_argv` and `agent_workflows/runner_shared.py::pinned_child_env` to invoke `[<canonical-runner>, "prompt", *argv]`. Pass an argument list without a shell, using `start_new_session=True` on POSIX. Use the existing host selection and argument builder. Preserve the lane, profile, file-based prompt, sandbox, extra directories, timeout and stall options. Drain output while the child runs. Keep diagnostics separate. Use the shared tracking and cleanup in `agent_workflows/runner_shutdown.py::tracked_child` and `agent_workflows/runner_shutdown.py::terminate_process`. Ensure cancellation or failure also stops the host process, including a host in its own process group. Keep the injected turn runner available for offline tests.
  3. Preserve parallel dispatch and report ordering. Prefer the participant's report file (outbox). Fall back to that participant's standard output. Map the prompt transport success code 10 to 0 only at this boundary. Preserve failures. Adapt the in-process adapter fixture in `tests/test_research_run.py` to exercise the process boundary offline.
  - Depends on: none
  - Expected outcome: Each participant receives only its own result. The parent keeps its standard output throughout. Each successful roster save publishes one complete document.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Correct Antigravity write classification (BUG-31). In `agent_workflows/runners/agy.py::run_agy_turn`, use the active worktree when supplied and the repository otherwise. Compare the final file to a pre-launch baseline. Use the initial Git tree for known clean tracked files and private content fingerprints for dirty or untracked files. Distinguish confirmed absence from gaps in coverage, including ignored paths. The rejection can name a previously unknown path. Cover tracked, dirty and untracked files and changes committed before exit.
  1. Keep the narrow artifact-path error match and strict workspace containment in `agent_workflows/runners/agy.py::_is_sandboxed_repo_write_rejection`. Require a regular file and reliable evidence that it was absent before the turn or that its contents changed during the turn. Do not rely on existence, modification time, or final Git status alone. Refuse uncertain evidence, path escapes, and unrelated errors. Keep baseline data private and avoid copying file contents into logs.
  2. Only downgrade the matching terminal error when the process exited 0 and the write is confirmed. Warn with the workspace-relative path and the basis for the decision. Leave nonzero process exits intact. Change the existing parity fixture in `tests/test_runner_parity_capabilities.py` so its successful fake host actually writes during the turn. Retain the untouched case as a failure test.
  - Depends on: none
  - Expected outcome: An unchanged file yields exit 1 for the rejected write. A demonstrated creation or content change yields 0 with a warning. A normal successful turn stays successful.
  - Action receipt:
  - Execution state: pending

### Task group 2: Isolation gates, prompt guard, and resume state

- [ ] E-03 Repair three checks in `agent_workflows/orchestrate_isolation.py`.
  1. BUG-32. In `diff_has_conflict_markers`, recognize raw conflict lines and lines with one leading addition sign in a unified Git diff. Preserve the existing rule of exactly seven identical marker characters followed by whitespace or the end of the line. Exclude removed lines, context, headers, embedded examples and long test separators.
  2. BUG-33. In `execute_merge_and_revalidate_gate`, keep presence and status checks first. Compare every selected lane's starting commit with the supplied integration base in merge order. On the first mismatch, identify that lane and both commits in `stale_base_check`. Return `INTEGRATION_FAILED_STALE_BASE` before combining changes or calling validation. Keep the current single-lane caller and independent Git merge checks.
  3. BUG-34. Share the canonical payload encoding between `build_handoff_packet` and `validate_handoff_packet`. Use all fields from the builder's original payload, including the original timestamp. Exclude `packet_digest`. Keep the builder's requirements normalization, sorted compact JSON and UTF-8 encoding. Validate required fields and types before conversion. For both packet objects and mappings, reject non-ASCII or non-string digests before comparison (or compare UTF-8 bytes) and compare the SHA-256 hexadecimal digest with the supplied string using `hmac.compare_digest` so non-ASCII strings never raise `TypeError`. Catch `(TypeError, ValueError)` during canonical encoding and return a failed validation result with no packet on malformed input, encoding errors or mismatch. Keep the identity checks. Never invoke the isolated session callback on failure.
  - Depends on: none
  - Expected outcome: Added markers and stale lanes block integration. A valid packet survives a JSON round trip. Modified payloads with stale digests fail. The checksum detects inconsistency and provides no proof of who sent the packet.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Protect tracked prompts and session bindings (Order 04 of `runguard26`, as separate steps inside that child).
  1. BUG-35. In `agent_workflows/prompt_run.py::run_prompt_command`, use one shared tracked-prompt guard immediately after tracked resolution for both positional selectors and `--file`. Before reading or stripping the body for dispatch, resolving a host or changing records, return 2 for a status in `TERMINAL_PROMPT_STATUSES` unless `--allow-terminal` is set, and keep the `prompt_kind == "research"` informational notice consistent across both routes. Identify the record, status and override. Preserve untracked inputs, header removal, preview and explicit execution marking rules.
  2. BUG-36. In `agent_workflows/runners/kiro.py::main` and `agent_workflows/runners/codex.py::main`, distinguish a new handoff from older history. Safely check whether `state.get("resume_handoffs")` is a list before and after applying the shared switch, and compare its length. Only a newly appended dict entry whose `sessions_cleared` value is true authorizes clearing this host's bindings. Protect absent, empty or malformed history. Preserve explicit model persistence, switch notices, launch provenance and explicit session handling. Retain worktree checks, Kiro scratch directory containment and fresh verifier sessions.
  3. Update the runner guide under Spec / documentation sync to explain refused turns, prompt reruns and session continuity.
  - Depends on: none
  - Expected outcome: A tracked terminal prompt requires the override through either route. Same-model resume preserves `kiro_session_worktrees`, `kiro_session_scratch` and `codex_session_worktrees`. Real switches that clear sessions also clear the corresponding host bindings.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regressions for the roster portion of BUG-22 and BUG-30 through BUG-36 in `tests/test_runner_and_isolation_bugs_bugaudit2.py` (proposed) or per-child regression modules under `runguard26`. Each implementing child owns and runs the regression tests for its own fixes, and Order 04 runs the combined checks under Required tests / validation after Orders 01 through 03 finish. Use temporary Git repositories, isolated configuration and fake host executables. Bound all synchronization waits, collect worker failures and release workers even when assertions fail.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Every failure case has a positive control. All required tests and static type checks pass without a live host or network.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/research_run.py::run_research_command` dispatches concurrent turns. `agent_workflows/research_run.py::_execute_participant_in_lane` reads the report file first and uses captured output as a fallback. `agent_workflows/prompt_run.py::_prompt_adapter_for` selects the host adapter.
- `agent_workflows/runner_shared.py::build_lane_outcome` obtains a unified Git diff. `agent_workflows/runner_shared.py::integrate_lane_branch` passes one lane to the gate. Exercise the multi-lane case directly through the gate.
- `agent_workflows/runner_shared.py::apply_resume_host_and_model_switch` can report changed options for the same model without appending a handoff. On an actual switch, an explicit session prevents automatic clearing.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-22 (part 2) | Medium | Low (functionality) | Concurrency | `agent_workflows/research_run.py::save_rosters` | Writers share one temporary name. The storage plan `21vay-mef19` (slated for replacement Set `storlock26`) owns the separate lane owner writer. |
| BUG-30 | High | Medium (functionality) | Operator | `agent_workflows/research_run.py::_default_host_turn_runner` | Redirecting process-wide output can mix concurrent reports. |
| BUG-31 | High | Low (functionality) | Operator | `agent_workflows/runners/agy.py::_is_sandboxed_repo_write_rejection` | An untouched file can make a rejected write appear successful. |
| BUG-32 | High | Low (functionality) | Integrator | `agent_workflows/orchestrate_isolation.py::diff_has_conflict_markers` | The detector misses the addition sign on new conflict lines. |
| BUG-33 | High | Low (functionality) | Integrator | `agent_workflows/orchestrate_isolation.py::execute_merge_and_revalidate_gate` | Only the first selected lane receives a base check. |
| BUG-34 | Medium | Low (security) | Reviewer | `agent_workflows/orchestrate_isolation.py::validate_handoff_packet` | The validator accepts any nonempty digest. |
| BUG-35 | Medium | Low (functionality) | Operator | `agent_workflows/prompt_run.py::run_prompt_command` | The file route skips the terminal status check. |
| BUG-36 | Medium | Low (functionality) | Operator | `agent_workflows/runners/kiro.py::main`, `agent_workflows/runners/codex.py::main` | Both hosts discard session bindings on a redundant model override. |

## Proposed changes (ordered, validatable)

1. Publish complete rosters and isolate participant output (E-01).
2. Verify the rejected write against the current turn (E-02).
3. Check added markers, every selected base and handoff integrity (E-03).
4. Enforce prompt status and use only the current resume decision (E-04).
5. Verify the eight assigned repairs individually and together (E-05).

## Deferred / out of scope (with reason)

- None.

## Scope check

The roster repair guarantees complete replacement. Separate read and update operations can still overwrite each other's changes. This plan introduces no roster transaction protocol, new host, packet format, authentication scheme or session migration. Preserve all sandbox boundaries. No other audit child supplies a prerequisite.

## Required tests / validation

Run these commands from the repository root in the development environment with Git installed. Use the relevant tests for each change and run all commands on the combined result.

- `python3 -m pytest -v tests/test_runner_and_isolation_bugs_bugaudit2.py` (proposed)
- `python3 -m pytest tests/test_research_run.py tests/test_codex_workflows_parity.py tests/test_runner_parity_capabilities.py tests/test_agy_runipd_cli.py`
- `python3 -m pytest tests/test_orchestrate_isolation.py tests/test_ipd_set_executor.py tests/test_prompt_runner.py tests/test_resume_switch.py tests/test_kiro_review_session_continuity.py tests/test_codex_runipd.py`
- `python3 -m mypy agent_workflows/research_run.py agent_workflows/runners/agy.py agent_workflows/orchestrate_isolation.py agent_workflows/prompt_run.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`
- `python3 -m pytest`

## Spec / documentation sync

Update `docs/runner-profiles.md#When something is wrong` with the Antigravity warning and failure conditions, the terminal prompt override and the same-model resume behavior. Correct affected function descriptions. Keep the Kiro session isolation specification `72zaw-gop28` R-03 and the prompt exit convention in `docs/cli-output-contract.md#3.1 Run-Execution Exit Vocabulary`. The fixes require no specification change.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Inspect the evidence separately from execution. Allowed results are blocked, failed, pass and pending. Completion requires pass for every check. Paste actual named test results for each case.

- [ ] V-01 validates E-01
  - Required evidence: Force two default adapter turns to overlap and finish out of order. Use distinct output and diagnostic tokens, a separate parent print, one outbox and a fallback case. Also run two participants that both need fallback and require their exact distinct reports. Verify isolated captures, correct report selection, stable parent output identity during and after overlap, exit 10 translation, failures and cleanup. Exercise timeout or cancellation without leaving a child running. Use a bounded barrier just before replacement to overlap two roster saves with distinct payloads. Require both to finish and the final bytes to match one entire expected version 1 document. Inject replacement failure and check prior bytes, an untouched legacy temporary-file sentinel and no new leftovers.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Drive the fake Antigravity executable through `run_agy_turn`. For the same terminal rejection with process exit 0, verify exit 1 for an untouched file with a future timestamp, unchanged dirty file, missing target, directory, unreadable evidence and path outside the lane including a symlink escape. Verify exit 0 with a warning for creation, a changed untracked file, an existing file changed with unchanged timestamp and a change committed during the turn. Check a nonmatching error, normal success and a nonzero process exit.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Show raw and Git-generated added forms of all three markers fail the gate. Show removals, context, headers, near misses and short and long pytest separators pass, including `+=== 3 passed ===` and `+==== 3 passed ====`. With disjoint successful lanes, make only the second or last base stale. Verify the status, offending lane and zero validation calls. For matching bases verify one combined validation. Round-trip a built packet as an object and mapping with reordered keys. Change a nested requirement, scope, timestamp, identity or diff separately. Verify that the validator returns a failure without raising for stale, empty, malformed and non-ASCII digests and invalid field types. Verify that `agent_workflows/orchestrate_isolation.py::run_isolated_session_double` raises `IsolationPolicyViolationError` for an invalid packet before calling the runner. A valid packet must reach the callback.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Test each terminal status (executed, superseded and not-executed) by identifier and relative and absolute file paths. Require exit 2, guidance, no adapter call and unchanged records without permission. Check allowed reruns, pending and untracked files, dry runs and stripped bodies. Drive both hosts through resume and reload state. Test no override, same model with empty history and with an old clearing handoff, actual model and host switches, and explicit sessions. Verify an old clearing entry cannot clear current bindings. Verify that a real switch clears bindings unless an explicit session prevents clearing. Check persisted options and maps, cross-worktree refusal before launch and successful reuse of the original Kiro scratch directory. Show the matching guide change.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste each command, exit status and actual output. Map BUG-22 (rosters) and BUG-30 through BUG-36 to named results for the controls in V-01 through V-04. Explain any skips and verify required cases ran. Show the core test summary and zero type errors in the six source modules.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The count fits the structural limit. The independent changes require a split before execution.

1. No human decisions remain open. This plan requires a split into four zero-source-overlap child plans under replacement Set `runguard26` (Round 2 Step R6). Each replacement requires review, resolution of blocking questions and explicit human approval. Follow `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` for the start receipt and validation gates.
2. **Scope fence:** Each replacement must declare its subset of `agent_workflows/research_run.py`, `agent_workflows/runners/agy.py`, `agent_workflows/orchestrate_isolation.py`, `agent_workflows/prompt_run.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, `tests/test_runner_and_isolation_bugs_bugaudit2.py` (proposed), `tests/test_research_run.py`, `tests/test_runner_parity_capabilities.py` and `docs/runner-profiles.md`. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Give a `--scope-reason` for each extra path and a `--scope-ack` for each unchanged declared path.
3. **Evidence:** You MUST paste the actual runner output for all reported tests, type checks and validation. Never claim an unrun check passed.
4. **Commits:** Use `aw commit <replacement-plan> -- <paths>` only for your own changed paths. Never stage the whole tree. Never push.
5. **Completion:** Finalization is mandatory after every step and validation passes. The runner owns it in a managed lane. Otherwise the executor runs `aw ipd finalize <replacement-plan> --actor <agent/model> --message "<summary>" --apply`.
