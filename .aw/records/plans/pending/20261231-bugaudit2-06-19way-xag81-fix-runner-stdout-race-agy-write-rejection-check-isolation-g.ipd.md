---
id: 19way-xag81
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/19way-xag81.jsonl; use `aw show 19way-xag81`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix runner stdout race, agy write-rejection check, isolation gates, and resume state

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix runner concurrency, false-success, isolation-gate, prompt-guard, and session-resume bugs across `research_run.py`, `runners/agy.py`, `orchestrate_isolation.py`, `prompt_run.py`, `runners/kiro.py`, and `runners/codex.py` (`BUG-22` part 2, `BUG-30` through `BUG-36` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    RR["research_run._default_host_turn_runner"] --> Sub["Isolate stdout (no global redirect_stdout in threads) + mkstemp save_rosters"]
    AGY["runners/agy._is_sandboxed_repo_write_rejection"] --> Mod["Require proof file created/modified during current turn"]
    OI["orchestrate_isolation"] --> G["Match '+<<<' conflict markers, check all lanes stale_base, verify SHA-256 digest"]
    PR["prompt_run.run_prompt_command"] --> Term["Enforce TERMINAL_PROMPT_STATUSES on --file branch"]
    KC["runners/{kiro,codex}.py resume"] --> Sess["Clear session maps only when sessions_cleared is True"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Research and Antigravity turn safety

- [ ] E-01 Fix `BUG-30` and the `research_run.py` half of `BUG-22` in `agent_workflows/research_run.py`: replace `contextlib.redirect_stdout(buf)` inside `ThreadPoolExecutor` worker `_default_host_turn_runner` with subprocess isolation (`stdout=subprocess.PIPE`) or an explicit stream parameter so parallel participants never cross-contaminate stdout or corrupt `sys.stdout`; and change `save_rosters` from fixed `.json.tmp` to `tempfile.mkstemp` in `path.parent` with cleanup before `os.replace`.
  - Depends on: none
  - Expected outcome: Concurrent participant turns isolate stdout cleanly and restore `sys.stdout`, and concurrent `save_rosters` writes never race on a shared temp file.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix `BUG-31` in `agent_workflows/runners/agy.py::_is_sandboxed_repo_write_rejection` and `run_agy_turn`: instead of treating `target_resolved.exists()` as proof the write succeeded, require proof that the rejected file was created or modified during the current turn (e.g. `stat().st_mtime_ns >= turn_start_ns` or git status/diff change relative to pre-turn state); otherwise keep `rc = 1`.
  - Depends on: none
  - Expected outcome: A failed `write_to_file` against a pre-existing unmodified file returns nonzero (`rc == 1`), while a file actually modified during the turn still succeeds.
  - Action receipt:
  - Execution state: pending

### Task group 2: Isolation gates, prompt guard, and resume state

- [ ] E-03 Fix `BUG-32`, `BUG-33`, and `BUG-34` in `agent_workflows/orchestrate_isolation.py`: update `_CONFLICT_MARKER_RE` to `r"^\+?(?:<{7}|={7}|>{7})(?:\s|$)"` so unified-diff added conflict markers are caught while pytest banners remain ignored; extend `stale_base_check` in `execute_merge_and_revalidate_gate` to check every lane in `merge_order` (not just `merge_order[0]`); and verify canonical SHA-256 equality with `hmac.compare_digest` in `validate_handoff_packet`.
  - Depends on: none
  - Expected outcome: Added conflict markers fail integration, stale lane 2+ fails `stale_base_check`, and tampered handoff packets fail `validate_handoff_packet`.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix `BUG-35` and `BUG-36` in `agent_workflows/prompt_run.py`, `agent_workflows/runners/kiro.py`, and `agent_workflows/runners/codex.py`: apply the `TERMINAL_PROMPT_STATUSES` / `--allow-terminal` guard to tracked prompts resolved via `--file` in `run_prompt_command`; and clear `kiro_session_worktrees`, `kiro_session_scratch`, and `codex_session_worktrees` on `resume` only when `handoffs[-1]["sessions_cleared"]` is `True`.
  - Depends on: none
  - Expected outcome: `--file` refuses terminal tracked prompts without `--allow-terminal`, and `--model <same_model>` resume on Kiro/Codex preserves session worktree/scratch maps.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_runner_and_isolation_bugs_bugaudit2.py` covering `BUG-22` (`save_rosters`), `BUG-30`, `BUG-31`, `BUG-32`, `BUG-33`, `BUG-34`, `BUG-35`, and `BUG-36`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: New test file and `mypy` on all 6 modified Python files pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `runner_shared.build_lane_outcome` produces unified `git diff` output where added lines start with `+`.
- `runner_shared.apply_resume_host_and_model_switch` returns `switched=True` with `sessions_cleared=False` when Kiro/Codex resume passes `--model <same_model>` without switching hosts.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-22 (part 2) | Medium | Low (functionality) | Concurrency | `research_run.py::save_rosters` (155-159) | Fixed `.json.tmp` race (`write_lane_owner` is in Order 04). |
| BUG-30 | High | Medium (functionality) | Concurrency, operator | `research_run.py::_default_host_turn_runner` (840) | `contextlib.redirect_stdout` inside `ThreadPoolExecutor` mutates process-global `sys.stdout`. |
| BUG-31 | High | Low (functionality) | Correctness, operator | `runners/agy.py::_is_sandboxed_repo_write_rejection` (2574-2612) | `.exists()` returns `True` for unmodified pre-existing files, masking failed writes as `rc=0`. |
| BUG-32 | High | Low (functionality) | Integration gatekeeper | `orchestrate_isolation.py::_CONFLICT_MARKER_RE` (58) | Misses leading `+` on unified-diff added conflict marker lines. |
| BUG-33 | High | Low (functionality) | Integration gatekeeper | `orchestrate_isolation.py::execute_merge_and_revalidate_gate` (1054-1071) | `stale_base_check` checks only `merge_order[0]`. |
| BUG-34 | Medium | Low (security) | Security, correctness | `orchestrate_isolation.py::validate_handoff_packet` (616-647) | Checks only truthiness of `packet_digest`, never SHA-256 equality. |
| BUG-35 | Medium | Low (functionality) | Operator, policy | `prompt_run.py::run_prompt_command` (363-378 vs 389-396) | `--file` path bypasses `TERMINAL_PROMPT_STATUSES` guard. |
| BUG-36 | Medium | Low (functionality) | Operator, state integrity | `runners/kiro.py` (3302-3308); `runners/codex.py` (3204-3209) | Clears session maps on `--model <same_model>` resume without host switch. |

## Proposed changes (ordered, validatable)

1. Isolate `research_run` participant stdout and make `save_rosters` use `mkstemp` (E-01).
2. Require turn-local creation/modification proof in `runners/agy.py::_is_sandboxed_repo_write_rejection` (E-02).
3. Fix conflict-marker regex, multi-lane stale-base check, and SHA-256 digest verification in `orchestrate_isolation.py` (E-03).
4. Enforce terminal guard on `prompt_run --file` and gate session-map clears on `sessions_cleared` (E-04).
5. Add `tests/test_runner_and_isolation_bugs_bugaudit2.py` (E-05).

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none.
- Under-scope: confirm pytest summary separator lines (`+=== 3 passed ===`) still pass `diff_has_conflict_markers`.

## Required tests / validation

- `python3 -m pytest tests/test_runner_and_isolation_bugs_bugaudit2.py`
- `python3 -m mypy agent_workflows/research_run.py agent_workflows/runners/agy.py agent_workflows/orchestrate_isolation.py agent_workflows/prompt_run.py agent_workflows/runners/kiro.py agent_workflows/runners/codex.py`

## Spec / documentation sync

- N/A with reason: restores existing isolation, handoff-integrity, terminal-prompt refusal, and resume-continuity contracts.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing concurrent `research_run` turns never cross-contaminate stdout and `sys.stdout` stays intact, plus concurrent `save_rosters` succeeding cleanly.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing untouched pre-existing file yields `rc=1` and turn-modified file yields `rc=0`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output covering `+<<<<<<<` rejection, `+==== 3 passed ====` pass, stale lane 2 rejection, and tampered packet digest rejection.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output covering `prompt_run --file` on executed prompt (exit 2 without `--allow-terminal`) and Kiro/Codex same-model resume preserving session maps.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/research_run.py`, `agent_workflows/runners/agy.py`, `agent_workflows/orchestrate_isolation.py`, `agent_workflows/prompt_run.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/runners/codex.py`, and `tests/test_runner_and_isolation_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 19way-xag81 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 19way-xag81 --actor <agent/model> --message "<summary>" --apply`.
