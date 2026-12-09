---
id: 32hiy-ben40
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/32hiy-ben40.jsonl; use `aw show 32hiy-ben40`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Suggest and explain --retry-incomplete on no-op resume

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the shared runner continuation hint (`agent_workflows/runner_shared.py::render_continuation_hint`) and the `resume` path across all runner hosts (`aw agy run`, `aw oc run`, `aw codex run`, and `aw kiro run`) so operators receive an actionable `--retry-incomplete` command when zero runnable items remain and one or more failed, blocked, or incomplete items remain. This Implementation Plan Document (IPD) implements graduated backlog item `39fak-nib51` (`.aw/records/backlog/graduated/20261201-resumehintnoop-01-39fak-nib51-resume-hint-and-noop-retry-incomplete.backlog.md`) without changing bare `resume` behavior when runnable items remain or changing the `aw runs <run_id>` hint when all items succeeded.

```mermaid
flowchart TD
    S["Run finishes or operator runs resume"] --> A{"All items meet item_reached_success?"}
    A -->|Yes| I["render_continuation_hint prints: aw runs <run_id>"]
    A -->|No| C["classify_resume_queue counts bare-runnable and retry-only incomplete items"]
    C --> B{"bare_runnable_count == 0 and retryable_incomplete_count > 0?"}
    B -->|No| R["render_continuation_hint prints bare resume command without --retry-incomplete"]
    B -->|Yes| N{"Invoked via bare resume with 0 items dispatched and 0 deferred integrations progressed?"}
    N -->|Yes| P["format_noop_resume_notice prints 0-queued notice, skipped count, and --retry-incomplete command including any --model override"]
    N -->|No| Q["Do not print no-op resume notice"]
    P --> T["render_continuation_hint prints retry command with --retry-incomplete"]
    Q --> T
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Shared queue classification and continuation hint

- [x] E-01 Extract `RETRY_INCOMPLETE_STATUSES` and implement `ResumeQueueSummary` and `classify_resume_queue` in `agent_workflows/runner_shared.py`, replacing the inline status literal in `agent_workflows/runner_shared.py::run_queue_core`.
  - Depends on: none
  - Expected outcome:
    1. `agent_workflows/runner_shared.py` defines module-level `RETRY_INCOMPLETE_STATUSES: frozenset[str]` containing the exact set of 21 status strings currently checked in `run_queue_core`'s `if retry_incomplete:` block (`interrupted`, `substantially-complete`, `partial`, `failed-safely`, `blocked`, `dependency-blocked`, `fail-gate`, `fail-begin`, `fail-lane`, `fail-verify`, `fail-depend`, `fail-merge`, `not-run`, `failed`, `integration-blocked`, `merge-conflict`, `integration-deferred`, `merge-needs-human`, `merge-refused`, `merge-retry`, `merge-unchecked`), and `run_queue_core` references `RETRY_INCOMPLETE_STATUSES` directly.
    2. `agent_workflows/runner_shared.py` defines frozen dataclass `ResumeQueueSummary` with fields `bare_runnable_count: int`, `retryable_incomplete_count: int`, `retryable_by_status: tuple[tuple[str, int], ...]`, and read-only property `needs_retry_incomplete -> bool` returning `self.bare_runnable_count == 0 and self.retryable_incomplete_count > 0`.
    3. `agent_workflows/runner_shared.py::classify_resume_queue(state: Mapping[str, Any]) -> ResumeQueueSummary` iterates `state.get("queue", [])` safely without raising on non-mapping entries or non-list `queue` values:
       - Skips any entry that is not a `Mapping`, any entry where `item_reached_success(item)` is `True` (including `action == "skip"` items with `status == "not-run"` or `"executed"`, and `action == "review"` items with `status == "reviewed"`), and any entry with `item.get("action") == "skip"`.
       - Keying on raw normalized status (`str(item.get("status") or "").strip().lower()`, never `canonical_terminal_status`), skips any entry where `runner_stop.is_indeterminate(item)` is `True` (those require `--reconcile`, not `--retry-incomplete`).
       - Increments `bare_runnable_count` for statuses handled without `--retry-incomplete` or excluded from `--retry-incomplete` hinting: `"queued"`, `"not-run"`, `"running"`, `"interrupted"`, `"integration-deferred"`, and `"awaiting-human"`.
       - Increments `retryable_incomplete_count` and the per-status counter for any remaining status in `RETRY_INCOMPLETE_STATUSES`.
       - Leaves non-retryable statuses outside `RETRY_INCOMPLETE_STATUSES` (such as `"reviewed"` with `action == "execute"`) out of both counts.
       - Stores `retryable_by_status` as a deterministically sorted `tuple[tuple[str, int], ...]` ordered alphabetically by status name.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/runner_shared.py::render_continuation_hint` to emit the `--retry-incomplete` continuation command when `not all_success` and `classify_resume_queue(state).needs_retry_incomplete` is `True`.
  - Depends on: E-01
  - Expected outcome:
    1. When `all_success` is `True`, `render_continuation_hint` keeps printing `To inspect run summary:` and `  aw runs {run_id}` without mentioning `resume` or `--retry-incomplete`.
    2. When `all_success` is `False` and `classify_resume_queue(state).needs_retry_incomplete` is `True`, `render_continuation_hint` prints:
       - `To retry failed or blocked items in this run:`
       - `  {cmd} resume --repo {repo} {run_id} --retry-incomplete`
       where `{cmd}` comes from `driver_cmd or detect_driver_command(labels=labels)` (preserving host prefixes `aw agy run`, `aw oc run`, `aw codex run`, `aw kiro run`, and explicit `driver_cmd` overrides such as `aw oc runipd`).
    3. When `all_success` is `False` and `classify_resume_queue(state).needs_retry_incomplete` is `False` (for example, remaining `queued`, non-skip `not-run`, non-indeterminate `interrupted`, `running`, `integration-deferred`, `awaiting-human`, `reviewed` awaiting approval, indeterminate `interrupted`, or malformed non-mapping entries), `render_continuation_hint` keeps printing `To resume this run:` and `  {cmd} resume --repo {repo} {run_id}` without `--retry-incomplete`.
    4. All four host wrappers (`agent_workflows/runners/agy.py::render_continuation_hint`, `agent_workflows/runners/oc.py::render_continuation_hint`, `agent_workflows/runners/codex.py::render_continuation_hint`, and `agent_workflows/runners/kiro.py::render_continuation_hint`) inherit the updated behavior automatically without signature changes.
  - Execution state: performed

### Task group 2: Explicit no-op bare-resume notice across all runner hosts

- [x] E-03 Implement `format_noop_resume_notice` and wire `resuming: bool = False` and `resume_model_override: str | None = None` through `agent_workflows/runner_shared.py::run_queue_core` and the four host runner modules (`agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`).
  - Depends on: E-01, E-02
  - Expected outcome:
    1. `agent_workflows/runner_shared.py::format_noop_resume_notice(state, run_dir, *, labels, driver_cmd=None, model_override=None) -> str | None` evaluates `summary = classify_resume_queue(state)`. If `not summary.needs_retry_incomplete`, it returns `None`. Otherwise it builds a multi-line notice (using `Palette(should_color(sys.stdout))` for optional styling on the `Notice:` label without relying on color alone) that:
       - States `0 queued items remain` and names the exact skipped count (`summary.retryable_incomplete_count`) plus the deterministic per-status breakdown from `summary.retryable_by_status` (for example, `1 fail-depend, 1 fail-gate`).
       - Explains that bare `resume` does not re-queue failed, blocked, or incomplete items.
       - Prints the exact re-run command `{cmd} resume --repo {repo} {run_id} --retry-incomplete`, appending ` --model {shlex.quote(model)}` when `model_override` strips to a non-empty string.
    2. `agent_workflows/runner_shared.py::run_queue_core` accepts optional keyword-only parameters `resuming: bool = False` and `resume_model_override: str | None = None`, and tracks a monotonic boolean `any_integration_progressed = False` initialized outside the `while True:` loop (set to `True` whenever `integration_progressed` becomes `True` or any deferred item transitions to `"executed"` across deferred-integration retries, because `integration_progressed` resets on each loop iteration). Immediately before printing `_render_continuation_hint(state, run_dir)`, when `resuming` is `True`, `retry_incomplete` is `False`, zero items were dispatched and zero deferred integrations progressed during this invocation (`previous_id6 is None and not any_integration_progressed`), and no graceful stop or runaway escalation terminated the loop (`wind_down is None and not stopped_at_checkpoint and not state.get("runaway_escalation")`), `run_queue_core` calls `format_noop_resume_notice(state, run_dir, labels=host_labels, model_override=resume_model_override)` and prints the notice if non-empty.
    3. Each host runner module (`agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) adds optional keyword-only `resuming: bool = False` and `resume_model_override: str | None = None` to `run_queue`, forwards them to `runner_shared.run_queue_core`, and passes `resuming=True, resume_model_override=getattr(args, "model", None)` from its `resume` subcommand branch in `main`. Direct callers of `run_queue` without the new keyword arguments remain unaffected.
    4. Invoking `start` (where `resuming=False`), invoking `resume --retry-incomplete` (where `retry_incomplete=True`), invoking bare `resume` on a queue with remaining runnable items (where `previous_id6 is not None` or `bare_runnable_count > 0`), or invoking bare `resume` on an all-success run never emits the no-op resume notice.
  - Execution state: performed

### Task group 3: Behavioral tests and regression verification

- [x] E-04 Add behavioral tests in `tests/test_resume_retry_incomplete_hint.py` covering `classify_resume_queue`, `render_continuation_hint`, `format_noop_resume_notice`, and end-to-end `resume` execution across runner hosts.
  - Depends on: E-01, E-02, E-03
  - Expected outcome:
    1. Tests verify `classify_resume_queue` and `render_continuation_hint` for all branches across both `AGY_HOST_LABELS` (`aw agy run`) and `OC_HOST_LABELS` (`aw oc run`), plus `CODEX_HOST_LABELS` and `KIRO_HOST_LABELS`:
       - Zero `queued`/`not-run` items with `fail-gate` and `fail-depend` items emits `To retry failed or blocked items in this run:` and a resume command containing `--retry-incomplete`.
       - Mixed queues containing remaining `queued` or non-skip `not-run` items alongside `fail-gate` keep omitting `--retry-incomplete` and keep printing `To resume this run:`.
       - A queue with `action == "skip"` + `status == "not-run"` alongside `fail-gate` treats the skipped item as succeeded and emits `--retry-incomplete`.
       - An all-success queue emits `aw runs <run_id>` and omits `resume` and `--retry-incomplete`.
       - Queues containing only `reviewed` (with `action == "execute"`), indeterminate `interrupted`, non-indeterminate `interrupted`, `integration-deferred`, `awaiting-human`, or malformed non-mapping entries omit `--retry-incomplete`.
    2. Tests verify `format_noop_resume_notice` directly (with and without `model_override`, including model IDs requiring and not requiring shell quoting, and returning `None` when runnable items remain or all items succeeded).
    3. End-to-end behavioral tests drive `agent_workflows.runners.agy.main(["resume", ...])` and `agent_workflows.runners.oc.main(["resume", ...])` (plus `codex` and `kiro` parity via `run_queue` with `resuming=True`) on real temporary run directories containing `state.json`:
       - Bare `resume` without `--retry-incomplete` on a run with 1 `executed`, 1 `fail-gate`, and 1 `fail-depend` item dispatches 0 turns, prints the notice stating `0 queued items remain`, naming `2` failed or blocked items skipped (`1 fail-depend, 1 fail-gate`), explaining that bare `resume` does not re-queue failed or blocked items, and showing the exact host `--retry-incomplete` command.
       - Bare `resume --model gemini-4-neon-high` (on `agy`) and `resume --model anthropic/claude-sonnet-4` (on `oc`) include `--model <value>` in the notice's suggested `--retry-incomplete` command while keeping the `resume switch:` stderr notice intact.
       - Bare `resume` on an all-success run or on a run that dispatches a `queued` item (even if that item then fails) does not emit the no-op resume notice.
       - `resume --retry-incomplete` requeues the `fail-gate`/`fail-depend` items and does not emit the no-op resume notice.
  - Execution state: performed

- [x] E-05 Run static checks, targeted regression test suites, the full repository test suite, and repository sanitization checks, and capture passing evidence.
  - Depends on: E-04
  - Expected outcome: `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py tests/test_resume_retry_incomplete_hint.py`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`, all targeted suites (`tests/test_resume_retry_incomplete_hint.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_resume_switch.py`, `tests/test_runner_shared.py`, `tests/test_runner_queue_binding.py`, `tests/test_codex_runipd.py`), the full bare `python3 -m pytest` suite, and `aw sanitize --agent` all pass with exit code 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Shared runner architecture**: All four host runner drivers live under `agent_workflows/runners/` (`agy.py`, `oc.py`, `codex.py`, `kiro.py`). Every host wraps `agent_workflows/runner_shared.py::render_continuation_hint` and `agent_workflows/runner_shared.py::run_queue_core`, and every host's `main()` `resume` branch parses `--retry-incomplete` and `--model`, invokes `runner_shared.apply_resume_host_and_model_switch`, and then calls `run_queue(...)` inside `with locked_run(run_dir):`.
- **Parser flag order compatibility**: Verified against `build_parser()` in `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`: all four parsers accept `--retry-incomplete` both before `--repo` and after `<run_id>` (including with trailing `--model <value>`). Emitting `{cmd} resume --repo {repo} {run_id} --retry-incomplete` matches existing `--retry-incomplete` hints in `agent_workflows/runner_shared.py` and preserves existing substring assertions in `tests/test_oc_runipd.py::ContinuationHintTests` and `tests/test_ipdrunner_runagy_shim.py::test_continuation_hint_rendering`.
- **Raw-token classification rule**: Spec `76hik-sih74` requires retryability checks to key on raw item status tokens (not `canonical_terminal_status`) and preserves `--retry-incomplete` as the operator's manual retry route.
- **Timing constraint already satisfied**: Backlog item `39fak-nib51` prohibited implementation until the `metastore` cutover plan `45mih-hop53` landed on `main`. `aw show 45mih-hop53 --history` confirms `45mih-hop53` transitioned `approved -> executed` on 2026-12-04 (cutover commit `5079765c0`), and `.aw/system/cutover/` no longer exists. Recording `item_dependencies: executed:45mih-hop53` in `32hiy-ben40`'s metadata log (inspected with `aw show 32hiy-ben40`) records this prerequisite as satisfied.
- **Test execution rules**: Run bare `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`). Tests must assert observable behavior and outputs, never inspect source code via Abstract Syntax Tree (AST), regex, or `inspect`.
- **Commit discipline**: Commit via `aw commit 32hiy-ben40 -- <paths>` inside the isolated worktree.

## Findings

| ID | Surface | Current implementation defect | Observed operator impact (`run-20261201T041846Z-3200633`) |
| --- | --- | --- | --- |
| F-01 | `agent_workflows/runner_shared.py::render_continuation_hint` | Checks only `all_success = all(item_reached_success(item) for item in queue)`. Whenever `all_success` is `False`, it prints `To resume this run:` and `{cmd} resume --repo {repo} {run_id}` without checking whether any bare-runnable items remain or whether only retry-only failed or blocked items remain. | Printed bare `resume` even when the queue held 0 `queued`/`not-run` items, 1 `fail-gate` item (`58vom-qon62`), and 1 `fail-depend` item (`14quz-rur79`). |
| F-02 | `agent_workflows/runner_shared.py::run_queue_core` and `main()` `resume` branches in `agy.py`, `oc.py`, `codex.py`, `kiro.py` | `run_queue_core` enters its dispatch loop without distinguishing bare `resume` from `start` and exits immediately when `queued` and `deferred_integration_items(state)` are empty, printing the prior summary table and the same non-working bare `resume` hint with no explanation that bare `resume` skips failed or blocked items. | Running `aw agy run resume <run_id> --model gemini-4-neon-high` and `aw oc run resume <run_id>` printed `resume switch: ...`, ran 0 items, exited with the prior FAILED summary, and repeated the bare `resume` hint without mentioning `--retry-incomplete`. |
| F-03 | `agent_workflows/runner_shared.py::run_queue_core` (`if retry_incomplete:` block) | The 21 retryable status strings are defined as an inline set literal inside `run_queue_core` with no shared module constant or classification helper. | Any hint or notice helper written independently would risk drifting from the exact status set `run_queue_core` actually requeues under `--retry-incomplete`. |

## Proposed changes (ordered, validatable)

1. **`agent_workflows/runner_shared.py` (`RETRY_INCOMPLETE_STATUSES`, `ResumeQueueSummary`, `classify_resume_queue`)**:
   - Define `RETRY_INCOMPLETE_STATUSES: frozenset[str]` once at module scope and replace the inline set literal in `run_queue_core`'s `if retry_incomplete:` block with `RETRY_INCOMPLETE_STATUSES`.
   - Define `ResumeQueueSummary` (`bare_runnable_count`, `retryable_incomplete_count`, `retryable_by_status`, and `needs_retry_incomplete`) and `classify_resume_queue(state)` using `item_reached_success`, `runner_stop.is_indeterminate`, and raw normalized status strings.
2. **`agent_workflows/runner_shared.py` (`render_continuation_hint`)**:
   - When `not all_success`, compute `resume_summary = classify_resume_queue(state)`.
   - If `resume_summary.needs_retry_incomplete` is `True`, append `To retry failed or blocked items in this run:` and `  {cmd} resume --repo {repo} {run_id} --retry-incomplete`.
   - Otherwise keep `To resume this run:` and `  {cmd} resume --repo {repo} {run_id}`.
3. **`agent_workflows/runner_shared.py` (`format_noop_resume_notice`, `run_queue_core`) and host drivers (`agent_workflows/runners/agy.py`, `oc.py`, `codex.py`, `kiro.py`)**:
   - Add `format_noop_resume_notice(state, run_dir, *, labels, driver_cmd=None, model_override=None) -> str | None` (importing `shlex` for `shlex.quote(model)`) returning a multi-line notice that states `0 queued items remain`, reports the skipped failed/blocked count and status breakdown, explains that bare `resume` does not re-queue failed, blocked, or incomplete items, and prints `{cmd} resume --repo {repo} {run_id} --retry-incomplete` (plus ` --model {shlex.quote(model)}` when `model_override` is non-empty).
   - Add optional keyword-only `resuming: bool = False` and `resume_model_override: str | None = None` to `run_queue_core` and to each host's `run_queue` wrapper; pass `resuming=True, resume_model_override=getattr(args, "model", None)` from each host's `resume` branch in `main()`.
   - In `run_queue_core`, track a monotonic `any_integration_progressed = False` outside `while True:` (setting it `True` whenever `integration_progressed` becomes `True` or any deferred item transitions to `"executed"` after `_retry_deferred`), and print the notice immediately before `_render_continuation_hint(state, run_dir)` when `resuming and not retry_incomplete and previous_id6 is None and not any_integration_progressed and wind_down is None and not stopped_at_checkpoint and not state.get("runaway_escalation")`.
4. **`tests/test_resume_retry_incomplete_hint.py`**:
   - Add deterministic behavioral tests covering `classify_resume_queue`, `render_continuation_hint`, `format_noop_resume_notice`, and end-to-end `resume` invocations on `agy` and `oc` (plus `codex` and `kiro` parity).

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none. Declared scope is strictly `agent_workflows/runner_shared.py`, the four thin host runner wrappers (`agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`), and the new behavioral test file `tests/test_resume_retry_incomplete_hint.py`. No new Command-Line Interface (CLI) flag is added, no status semantics change, `--retry-incomplete` remains an explicit operator opt-in (bare `resume` never auto-re-queues failed items), `apply_resume_host_and_model_switch` stderr reporting remains unchanged, and no existing test file needs modification.
- Under-scope: none. Both `render_continuation_hint` and the no-op bare `resume` notice are covered across `agy` and `oc` (as well as `codex` and `kiro` via the shared `run_queue_core` path), including `--model` override forwarding, mixed `queued`/`not-run` preservation, `skip` and `reviewed` handling, indeterminate exclusions, and all-success preservation.

## Required tests / validation

- Static checks on modified and added files:
  ```sh
  python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py tests/test_resume_retry_incomplete_hint.py
  python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py
  ```
- Targeted regression suites:
  ```sh
  python3 -m pytest tests/test_resume_retry_incomplete_hint.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_ipdrunner_runagy_shim.py tests/test_resume_switch.py tests/test_runner_shared.py tests/test_runner_queue_binding.py tests/test_codex_runipd.py
  ```
- Full repository test suite (bare invocation; if exit 1 occurs solely from the core-tier wall-time budget under host load, corroborate with `aw suite` exit 0 and paste both summaries):
  ```sh
  python3 -m pytest
  ```
- Repository sanitization check:
  ```sh
  aw sanitize --agent
  ```

## Spec / documentation sync

N/A - no specification or user-facing documentation file defines the exact wording of `render_continuation_hint` or mandates silence on a no-op bare `resume`. Spec `76hik-sih74` preserves `--retry-incomplete` as the operator's manual retry route and requires keying on raw status tokens; this plan conforms to both constraints.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `git diff -- agent_workflows/runner_shared.py` hunks showing `RETRY_INCOMPLETE_STATUSES`, `ResumeQueueSummary`, `classify_resume_queue`, and the updated `if retry_incomplete:` check in `run_queue_core`, plus the pasted `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k classify` command and passing summary confirming all status classification branches (bare-runnable, retry-only incomplete, `skip`, `reviewed`, indeterminate, and malformed entries).
  - Observed evidence:
    Diff hunks from `git diff -- agent_workflows/runner_shared.py`:
    ```diff
    @@ -45217,6 +45217,141 @@ def no_turn_was_attempted(state: Mapping[str, Any]) -> bool:
         return True


    +RETRY_INCOMPLETE_STATUSES: frozenset[str] = frozenset(
    +    {
    +        "interrupted",
    +        "substantially-complete",
    +        "partial",
    +        "failed-safely",
    +        "blocked",
    +        "dependency-blocked",
    +        "fail-gate",
    +        "fail-begin",
    +        "fail-lane",
    +        "fail-verify",
    +        "fail-depend",
    +        "fail-merge",
    +        "not-run",
    +        "failed",
    +        "integration-blocked",
    +        "merge-conflict",
    +        "integration-deferred",
    +        "merge-needs-human",
    +        "merge-refused",
    +        "merge-retry",
    +        "merge-unchecked",
    +    }
    +)
    +
    +_BARE_RESUME_STATUSES: frozenset[str] = frozenset(
    +    {
    +        "queued",
    +        "not-run",
    +        "running",
    +        "interrupted",
    +        "integration-deferred",
    +        INTEGRATION_DEFERRED_STATUS,
    +        "awaiting-human",
    +    }
    +)
    +
    +
    +@dataclass(frozen=True)
    +class ResumeQueueSummary:
    +    """Queue classification for choosing between bare `resume` and `resume --retry-incomplete`."""
    +
    +    bare_runnable_count: int
    +    retryable_incomplete_count: int
    +    retryable_by_status: tuple[tuple[str, int], ...]
    +
    +    @property
    +    def needs_retry_incomplete(self) -> bool:
    +        return self.bare_runnable_count == 0 and self.retryable_incomplete_count > 0
    +
    +
    +def classify_resume_queue(state: Mapping[str, Any]) -> ResumeQueueSummary:
    +    """Classify unfinished queue items for bare `resume` versus `resume --retry-incomplete`.
    +
    +    Keys on raw normalized item status strings (never `canonical_terminal_status`) and skips
    +    succeeded items, `action == "skip"` entries, indeterminate entries (which require
    +    `--reconcile`), and non-mapping entries.
    +    """
    +    if not isinstance(state, Mapping):
    +        return ResumeQueueSummary(0, 0, ())
    +    queue = state.get("queue", [])
    +    if not isinstance(queue, list):
    +        return ResumeQueueSummary(0, 0, ())
    +
    +    from agent_workflows import runner_stop
    +
    +    bare_runnable_count = 0
    +    retryable_incomplete_count = 0
    +    counts: dict[str, int] = {}
    +
    +    for item in queue:
    +        if not isinstance(item, Mapping):
    +            continue
    +        if item_reached_success(item):
    +            continue
    +        if item.get("action") == "skip":
    +            continue
    +        status = str(item.get("status") or "").strip().lower()
    +        if runner_stop.is_indeterminate(item):
    +            continue
    +        if status in _BARE_RESUME_STATUSES:
    +            bare_runnable_count += 1
    +        elif status in RETRY_INCOMPLETE_STATUSES:
    +            retryable_incomplete_count += 1
    +            counts[status] = counts.get(status, 0) + 1
    +
    +    return ResumeQueueSummary(
    +        bare_runnable_count=bare_runnable_count,
    +        retryable_incomplete_count=retryable_incomplete_count,
    +        retryable_by_status=tuple(sorted(counts.items())),
    +    )
    @@ -62593,29 +62735,7 @@ def run_queue_core(
                     continue
                 if item.get("action") == "skip":
                     continue
    -            if item["status"] in {
    -                "interrupted",
    -                "substantially-complete",
    -                "partial",
    -                "failed-safely",
    -                "blocked",
    -                "dependency-blocked",
    -                "fail-gate",
    -                "fail-begin",
    -                "fail-lane",
    -                "fail-verify",
    -                "fail-depend",
    -                "fail-merge",
    -                "not-run",
    -                "failed",
    -                "integration-blocked",
    -                "merge-conflict",
    -                "integration-deferred",
    -                "merge-needs-human",
    -                "merge-refused",
    -                "merge-retry",
    -                "merge-unchecked",
    -            }:
    +            if item["status"] in RETRY_INCOMPLETE_STATUSES:
    ```
    Note (Decision D-01): `_BARE_RESUME_STATUSES` includes live `INTEGRATION_DEFERRED_STATUS` (`"merge-retry"`) alongside its legacy alias `"integration-deferred"`, because `deferred_integration_items(state)` handles `"merge-retry"` automatically on bare `resume`.
    Command: `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k classify` (exit 0)
    ```text
    ..........                                                               [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    10 passed in 2.26s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the `git diff -- agent_workflows/runner_shared.py` hunk for `render_continuation_hint`, plus the pasted `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k continuation_hint` and `python3 -m pytest tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py -k "ContinuationHintTests or continuation_hint"` commands and passing summaries confirming `--retry-incomplete` is emitted on `fail-gate`/`fail-depend`-only runs for both `agy` and `oc` (and `codex`/`kiro`), omitted when `queued` or non-skip `not-run` items remain, and omitted on all-success runs (`aw runs <run_id>`).
  - Observed evidence:
    Diff hunk from `git diff -- agent_workflows/runner_shared.py`:
    ```diff
    @@ -45296,8 +45431,13 @@ def render_continuation_hint(
             lines.append("To inspect run summary:")
             lines.append(f"  aw runs {run_id}")
         else:
    -        lines.append("To resume this run:")
    -        lines.append(f"  {cmd} resume --repo {repo} {run_id}")
    +        resume_summary = classify_resume_queue(state)
    +        if resume_summary.needs_retry_incomplete:
    +            lines.append("To retry failed or blocked items in this run:")
    +            lines.append(f"  {cmd} resume --repo {repo} {run_id} --retry-incomplete")
    +        else:
    +            lines.append("To resume this run:")
    +            lines.append(f"  {cmd} resume --repo {repo} {run_id}")
    ```
    Command: `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k continuation_hint` (exit 0)
    ```text
    ...........                                                              [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 2.20s
    ```
    Command: `python3 -m pytest tests/test_oc_runipd.py tests/test_ipdrunner_runagy_shim.py -k "ContinuationHintTests or continuation_hint"` (exit 0)
    ```text
    ......                                                                   [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 2.86s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste the `git diff -- agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py` hunks for `format_noop_resume_notice`, `run_queue_core`, `run_queue`, and the four `resume` call sites, plus the pasted `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k noop_resume` command and passing summary (exercising the real `main(["resume", ...])` and `run_queue_core` paths created in E-03) confirming the notice prints on bare no-op `resume` with skipped count and `--model` preservation, and stays silent on `resume --retry-incomplete`, active dispatch, `start`, and all-success runs.
  - Observed evidence:
    Diff hunks from `git diff -- agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`:
    ```diff
    +def format_noop_resume_notice(
    +    state: Mapping[str, Any],
    +    run_dir: Path,
    +    *,
    +    labels: HostLabels,
    +    driver_cmd: str | None = None,
    +    model_override: str | None = None,
    +) -> str | None:
    +    """Format an operator notice when bare `resume` has zero queued items and only retry-only items."""
    +    summary = classify_resume_queue(state)
    +    if not summary.needs_retry_incomplete:
    +        return None
    +    pal = Palette(should_color(sys.stdout))
    +    cmd = driver_cmd or detect_driver_command(labels=labels)
    +    repo = state.get("repo", ".")
    +    run_id = state.get("run_id", "run-...")
    +    count = summary.retryable_incomplete_count
    +    item_word = "item" if count == 1 else "items"
    +    breakdown = ", ".join(
    +        f"{status_count} {status}"
    +        for status, status_count in summary.retryable_by_status
    +    )
    +    retry_cmd = f"{cmd} resume --repo {repo} {run_id} --retry-incomplete"
    +    clean_model = model_override.strip() if isinstance(model_override, str) else ""
    +    if clean_model:
    +        retry_cmd = f"{retry_cmd} --model {shlex.quote(clean_model)}"
    +    notice_label = pal("Notice:", "bold", "yellow")
    +    return "\n".join(
    +        [
    +            "",
    +            (
    +                f"{notice_label} 0 queued items remain; skipped {count} failed, blocked, "
    +                f"or incomplete {item_word} ({breakdown})."
    +            ),
    +            "Bare `resume` does not re-queue failed, blocked, or incomplete items.",
    +            "Re-run with --retry-incomplete to retry them:",
    +            f"  {retry_cmd}",
    +        ]
    +    )
    @@ -62332,6 +62472,8 @@ def run_queue_core(
         replace: Any = None,
         package_root: Path | str | None = None,
         invocation_start_mono: float | None = None,
    +    resuming: bool = False,
    +    resume_model_override: str | None = None,
     ) -> int:
    @@ -62646,6 +62766,7 @@ def run_queue_core(
         current_setid: str | None = None
         previous_id6: str | None = None
         integration_progressed = False
    +    any_integration_progressed = False
    @@ -62707,6 +62828,7 @@ def run_queue_core(
                     for it in state.get("queue", [])
                 ):
                     integration_progressed = True
    +                any_integration_progressed = True
    @@ -62751,10 +62873,19 @@ def run_queue_core(
                 if deferred_integration_items(state):
    +                deferred_wait_before = {
    +                    it.get("id6") for it in deferred_integration_items(state)
    +                }
                     _retry_deferred(run_dir, state, poll=True, ask=True)
                     _save_state(run_dir, state)
                     state = _load_state(run_dir)
                     _register_signal_report(run_dir, state)
    +                if any(
    +                    it.get("id6") in deferred_wait_before
    +                    and it.get("status") == "executed"
    +                    for it in state.get("queue", [])
    +                ):
    +                    any_integration_progressed = True
    @@ -63115,6 +63246,23 @@ def run_queue_core(
         if state.get("lanes_summary"):
             print(state["lanes_summary"])
    +    if (
    +        resuming
    +        and not retry_incomplete
    +        and previous_id6 is None
    +        and not any_integration_progressed
    +        and wind_down is None
    +        and not stopped_at_checkpoint
    +        and not state.get("runaway_escalation")
    +    ):
    +        noop_notice = format_noop_resume_notice(
    +            state,
    +            run_dir,
    +            labels=host_labels,
    +            model_override=resume_model_override,
    +        )
    +        if noop_notice:
    +            print(noop_notice)
         print(_render_continuation_hint(state, run_dir))
    ```
    All four host runner modules (`agent_workflows/runners/agy.py`, `oc.py`, `codex.py`, `kiro.py`) add optional keyword-only `resuming: bool = False` and `resume_model_override: str | None = None` to `run_queue`, forward them to `runner_shared.run_queue_core`, and pass `resuming=True, resume_model_override=getattr(args, "model", None)` from each `resume` branch in `main()`.
    Command: `python3 -m pytest tests/test_resume_retry_incomplete_hint.py -k noop_resume` (exit 0)
    ```text
    ........                                                                 [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    8 passed in 5.07s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste the `python3 -m pytest -v tests/test_resume_retry_incomplete_hint.py` command and full test-case list showing every behavioral test across `classify_resume_queue`, `render_continuation_hint`, `format_noop_resume_notice`, and end-to-end `agy`/`oc` (plus `codex`/`kiro`) `resume` flows passed with 0 failures and 0 skips.
  - Observed evidence:
    Command: `python3 -m pytest -v tests/test_resume_retry_incomplete_hint.py` (exit 0: `29 passed in 2.71s`) and `python3 -m pytest -vv tests/test_resume_retry_incomplete_hint.py` (exit 0: `29 passed in 1.90s`, full 29-item pass list):
    ```text
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[awaiting-human]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[integration-deferred]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[interrupted]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[merge-retry]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[not-run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[queued]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_bare_runnable_statuses_disable_retry_hint[running]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_indeterminate_and_malformed_entries
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_retry_only_statuses_and_sorted_breakdown
    PASSED tests/test_resume_retry_incomplete_hint.py::test_classify_resume_queue_skip_review_and_non_retryable_entries
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_all_success_and_excluded_states
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_emits_retry_incomplete_for_all_hosts[agent_workflows.runners.agy-aw agy run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_emits_retry_incomplete_for_all_hosts[agent_workflows.runners.codex-aw codex run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_emits_retry_incomplete_for_all_hosts[agent_workflows.runners.kiro-aw kiro run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_emits_retry_incomplete_for_all_hosts[agent_workflows.runners.oc-aw oc run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_omits_retry_incomplete_when_bare_runnable_remains[not-run-agent_workflows.runners.agy-aw agy run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_omits_retry_incomplete_when_bare_runnable_remains[not-run-agent_workflows.runners.oc-aw oc run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_omits_retry_incomplete_when_bare_runnable_remains[queued-agent_workflows.runners.agy-aw agy run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_omits_retry_incomplete_when_bare_runnable_remains[queued-agent_workflows.runners.oc-aw oc run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_preserves_explicit_driver_cmd_override
    PASSED tests/test_resume_retry_incomplete_hint.py::test_continuation_hint_skip_not_run_alongside_fail_gate_emits_retry_incomplete
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_codex_and_kiro_parity[agent_workflows.runners.codex-codex-gpt-5-codex-aw codex run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_codex_and_kiro_parity[agent_workflows.runners.kiro-kiro-claude-sonnet-4-aw kiro run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_end_to_end_agy_and_oc_main[agent_workflows.runners.agy-agy-aw agy run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_end_to_end_agy_and_oc_main[agent_workflows.runners.oc-oc-aw oc run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_end_to_end_preserves_model_override_and_switch_stderr[agent_workflows.runners.agy-agy-gemini-4-neon-high-aw agy run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_end_to_end_preserves_model_override_and_switch_stderr[agent_workflows.runners.oc-oc-anthropic/claude-sonnet-4-aw oc run]
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_notice_formatting_and_model_quoting
    PASSED tests/test_resume_retry_incomplete_hint.py::test_noop_resume_silent_on_start_all_success_active_dispatch_and_retry_incomplete
    ============================== 29 passed in 1.90s ==============================
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste the exact command and final pass summary for static checks (`python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py tests/test_resume_retry_incomplete_hint.py`, `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py`), the targeted regression suite (`tests/test_resume_retry_incomplete_hint.py`, `tests/test_oc_runipd.py`, `tests/test_agy_runipd_cli.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_resume_switch.py`, `tests/test_runner_shared.py`, `tests/test_runner_queue_binding.py`, `tests/test_codex_runipd.py`), the full bare `python3 -m pytest` suite (plus `aw suite` if the core-tier wall-time budget triggers under host load), and `aw sanitize --agent`, all showing exit code 0.
  - Observed evidence:
    - `python3 -m ruff check --select F agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py tests/test_resume_retry_incomplete_hint.py` -> exit 0: `All checks passed!`
    - `python3 -m mypy agent_workflows/runner_shared.py agent_workflows/runners/agy.py agent_workflows/runners/oc.py agent_workflows/runners/codex.py agent_workflows/runners/kiro.py` -> exit 0: `Success: no issues found in 5 source files`
    - `python3 -m pytest tests/test_resume_retry_incomplete_hint.py tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_ipdrunner_runagy_shim.py tests/test_resume_switch.py tests/test_runner_shared.py tests/test_runner_queue_binding.py tests/test_codex_runipd.py` -> exit 0: `489 passed in 38.26s`
    - `python3 -m pytest` -> `4445 passed, 1 skipped, 11 warnings in 88.90s (0:01:28)` (exit 1 solely from core-tier wall-time budget of 30.00s under host load 7.13 on 12 CPUs; 0 test failures). Corroborated with `aw suite` -> exit 0: `4445 passed, 1 skipped, 11 warnings in 71.78s (0:01:11)`.
    - `aw sanitize --agent` -> exit 0: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11863,"findings":0,"evidence":["leak-scan"],"next":null}`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: zero open questions remain.
2. Scope fence: restrict edits to the declared `scope_paths` (`agent_workflows/runner_shared.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `tests/test_resume_retry_incomplete_hint.py`). Do not expand scope casually; if the work genuinely requires editing a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`).
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with pasted command output before finalization. Never claim a test or static check passed without running it on the final code and pasting its real output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 32hiy-ben40 -- <paths>`. Never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a manual `git mv` to `.aw/records/plans/executed/` or hand-edit front matter or metadata logs. Under runner-driven execution (`aw oc run` or `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 32hiy-ben40 --actor <agent/model>` before editing, then run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 32hiy-ben40 --actor <agent/model> --message "<summary>" --apply` on completion.
