---
id: 26noy-dec38
status: auto-approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/26noy-dec38.jsonl; use `aw show 26noy-dec38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Restore behavioral tests and amend spec 62zek-fof27 graceful-quit criteria

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Restore behavioral test coverage for specification `62zek-fof27` (`.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md`) criteria `A1`, `A2`, `A4` (`--after-set`), and `A7` (`BudgetBreachWatch` and `EscalationWatch`) left uncovered after the 2026-09-24 test suite trim (commit `19313eed7`), alongside `A5` (out-of-band `stop` on an unknown run), behavioral `A9` (single cleanup delegation), and the Portable Operating System Interface (POSIX)-verifiable loud-failure half of `A10`. In the same pass, amend specification `62zek-fof27` to replace `A9`'s Abstract Syntax Tree (AST) and import-graph pin with a behavioral criterion under `GUIDING_PRINCIPLES.md` Principle 16 (P16), record `A10`'s non-POSIX verification as a gated deferral, and disposition open questions `OQ-02` and `OQ-04`. This Implementation Plan Document (IPD) implements graduated backlog item `83pej-miv10` (`.aw/records/backlog/graduated/20261025-specaudit-01-83pej-miv10-62zek-fof27-restore-tests.backlog.md`) so the maintainer can later review and advance specification `62zek-fof27` to `implemented`. Every test added or modified by this plan must verify observable runtime outcomes per P16 and must not inspect production source code, ASTs, docstrings, or module dictionaries.

```mermaid
erDiagram
    test_runner_stop_triggers_e2e ||--o{ runners_oc_and_agy : "tests A1 A2 A3"
    test_runner_stop_triggers_e2e ||--o{ runner_stop : "verifies SIGINT ladder and history"
    test_runner_stop_triggers_e2e ||--o{ runner_shutdown : "verifies R1-R4 invariants"
    test_runner_stop_after_set ||--o{ runners_oc_and_agy : "tests A4 A5 stop CLI"
    test_runner_stop_after_set ||--o{ runner_stop : "verifies WindDown and stop_command"
    test_runner_stop_escalation ||--o{ runner_stop : "tests A7 watches and A10 loud failure"
    test_runner_stop_escalation ||--o{ runner_shutdown : "verifies A9 single cleanup delegation"
    test_runner_stop_escalation ||--o{ runners_oc_and_agy : "tests A7 end-to-end and A9 parity"
    spec_62zek_fof27 ||--o{ test_runner_stop_triggers_e2e : "governs A1 A2 A3"
    spec_62zek_fof27 ||--o{ test_runner_stop_after_set : "governs A4 A5"
    spec_62zek_fof27 ||--o{ test_runner_stop_escalation : "governs A7 A9 A10"
```

```mermaid
flowchart TD
    L1[Level 1 after-call requested] --> Check1{In-flight turn finishes before budget?}
    Check1 -->|Yes| Stop1[deliberate-stop event, next item stays queued, exit 0]
    Check1 -->|No| Esc1[EscalationWatch escalates 1 to 3, records stop-escalated]
    Esc1 --> L3[Level 3 now active with level 3 budget]
    L3 --> Check3{Safe checkpoint observed before budget?}
    Check3 -->|Yes| Stop3[deliberate-stop-at-checkpoint, certainty known]
    Check3 -->|No| Breach3[BudgetBreachWatch records stop-budget-breached]
    Breach3 --> Esc3[EscalationWatch escalates 3 to 4, records stop-escalated]
    Esc3 --> L4[Level 4 now-force cuts turn via ForceStopWatch]
    L4 --> Stop4[Item interrupted with unknown_outcome and requires_reconciliation]
    Stop1 --> Clean[runner_shutdown.clean_shutdown enforces R1-R4]
    Stop3 --> Clean
    Stop4 --> Clean
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Restore A1 and A2 end-to-end SIGINT trigger tests

- [x] E-01 Extend `tests/test_runner_stop_triggers_e2e.py` to cover specification `62zek-fof27` criteria `A1` (single `SIGINT` ends after the current turn) and `A2` (three `SIGINT`s reach level 4 with escalation history `[1, 3, 4]` and `unknown_outcome`), preserving the existing `A3` (`SIGTERM`) and terminal-rung tests.
  1. **Deterministic finish-after-signal child mode**: add a `wait_stop` mode to `_FAKE_CHILD` that emits `step_start`, emits a non-checkpoint line, writes `CHILD_READY_<id6>`, polls for `<run_dir>/stop-request.json` up to a bounded 30-second deadline (never using a blind sleep to define a boundary), and then calls `finish_turn()` and exits `0`.
  2. **A1 single `SIGINT` end-to-end (non-interactive ladder `R12.2`) across `oc` and `agy`**: spawn a real driver (`_spawn_driver`) over a two-item set (`sa0001`, `sa0002`) with `CHILD_MODE=wait_stop` and `STOP_AFTER=sa0001`, wait for `CHILD_READY_sa0001`, send one real `signal.SIGINT`, wait for level `1` (`after-call`) in `stop-request.json`, and wait for driver exit. Assert for both `oc` and `agy` drivers: `sa0001` reaches `"executed"`, `sa0002` stays `"queued"`, driver exit code is `0`, `events.jsonl` contains one `"deliberate-stop"` event with `level == 1`, `deliberate is True`, `failure is False`, and `not_started == ["sa0002"]`, no queue item satisfies `runner_stop.is_indeterminate(item)` (`R20`), and `assert_phase0_invariants` passes (`R1`-`R4`: zero surviving descendants in `ps`, `driver.lock` gone and free, coherent ledger, untouched dirty set with empty git stash).
  3. **A2 triple `SIGINT` escalation ladder `1 -> 3 -> 4` with `unknown_outcome` across `oc` and `agy`**: add a test that spawns a real driver over a two-item set (`sb0001`, `sb0002`) with `CHILD_MODE=ready` and `STOP_AFTER=sb0001`, waits for `CHILD_READY_sb0001`, sends three real `signal.SIGINT` signals rung-by-rung (waiting for recorded level `1`, then `3`, then `4` between presses so POSIX signal coalescing does not collapse them), and waits for driver exit. Assert for `oc` (and add an `agy` parity test): (a) `stop-request.json` ends at `level == 4` with `[entry["level"] for entry in record.history] == [1, 3, 4]`; (b) the interrupted item `sb0001` has `status == "interrupted"`, `runner_stop.is_indeterminate(item) is True`, `item["stopped"]["certainty"] == "indeterminate"`, `item["stopped"]["disposition"] == "unknown_outcome"`, and `item["stopped"]["requires_reconciliation"] is True`; (c) `sb0002` stays `"queued"`; (d) driver exit code is nonzero; and (e) `assert_phase0_invariants` passes (`R1`-`R4`).
  4. **Monotonic non-downgrade under rapid `SIGINT` bursts (`R9`)**: add a test verifying that rapid repeated `SIGINT` signals never produce a non-monotonic `record.history` (every entry satisfies `levels == sorted(levels)`), then escalate to terminal level `4` and confirm `assert_phase0_invariants`.
  - Depends on: none
  - Expected outcome: `tests/test_runner_stop_triggers_e2e.py` passes all existing and new `A1`, `A2`, and `A3` tests under `python3 -m pytest -v tests/test_runner_stop_triggers_e2e.py` with zero P16 source-inspection pins.
  - Execution state: performed

### Task group 2: Restore A4 (`--after-set`) and A5 out-of-band `stop` tests

- [x] E-02 Create `tests/test_runner_stop_after_set.py` to cover specification `62zek-fof27` criteria `A4` (`stop <run-id> --after-set` on multi-set runs and `WindDown` boundary rules) and `A5` (`stop <bogus-run-id>` error honesty), plus `R14`, `R15`, `R17`, `R20`, `R21`, and `oc`/`agy` driver parity.
  1. **Shared between-turn `WindDown` and exit-code table tests (P16 accumulate pattern)**: add a table-driven accumulate test (with `(case, level, captured_setid, candidate_setid, expected_permits, why)` rows) verifying `runner_stop.WindDown.permits`: level `1` permits nothing; level `2` permits only `candidate_setid == captured_setid`; level `2` with `captured_setid=None` permits nothing; levels `3` and `4` return `False`. Add a second table-driven accumulate test (with literal status strings and trailing `why`) for `runner_stop.deliberate_stop_exit_code`: deliberate stop with `["executed", "queued"]` exits `0`, deliberate stop with `["fail-gate", "queued"]` exits `1`, and non-stopped `["executed", "queued"]` exits `1`.
  2. **A4 real out-of-band `stop <run-id> --after-set` on multi-set runs (`oc` and `agy`)**: spawn a real driver over two sets (`saa` with `ba0001`, `ba0002` and `sbb` with `bb0001`, `bb0002`) with `CHILD_MODE=wait_stop` on `ba0001`. Once `CHILD_READY_ba0001` appears, invoke the real Command-Line Interface (CLI) stop subcommand in a second subprocess via `tests/support.py::run_cli` (passing `module="agent_workflows.runners.<driver>"` and `"stop", run_id, "--repo", str(repo), "--after-set"`, per `CONTRIBUTING.md`). Assert for both `oc` and `agy`: (a) the `stop` command exits `0` and prints the `R16` report naming level `2` (`"after-set"`), the awaited boundary, and how to escalate; (b) the live driver completes both `ba0001` and `ba0002` (`"executed"`), leaves `bb0001` and `bb0002` `"queued"`, exits `0`, produces zero indeterminate items (`R20`), records one `"deliberate-stop"` event with `level == 2`, `current_setid == "saa"`, `deliberate is True`, `failure is False`, and `not_started == ["bb0001", "bb0002"]` (`R21`), and satisfies all `R1`-`R4` invariants.
  3. **Level-2 interleave and final-set edge cases**:
     - *Interleave case* (non-tabular, one-line docstring explaining sequence dependence): build a repo using `RecordBuilder` with set `sca` (`ca0001` approved, `ca0002` approved with `item_dependencies="state:backlog:done:bl0001"` pointing to a real open backlog item `bl0001` created via `RecordBuilder`) and set `scb` (`cb0001` approved, runnable). Issue out-of-band `stop <run-id> --after-set` during `ca0001`. Assert only `ca0001` runs (`"executed"`), `cb0001` stays `"queued"` (not dequeued despite being runnable), `ca0002` stays `"queued"`, driver exits `0`, and `R1`-`R4` hold.
     - *Final-set edge case*: issue `stop <run-id> --after-set` during the first item of a single-set two-item run (`sda`). Assert both items reach `"executed"`, driver exits `0`, `events.jsonl` still records a `"deliberate-stop"` event with `level == 2` and `not_started == []` (`R21`), and `R1`-`R4` hold.
  4. **A5 unknown run, finished run, already-stopping monotonicity, and `oc`/`agy` `stop --help` parity**:
     - Invoke `tests/support.py::run_cli("stop", "bogus-run-id-xyz", "--repo", str(repo), "--after-call", module="agent_workflows.runners.<driver>")` for both `oc` and `agy`; assert nonzero exit code, stderr naming `bogus-run-id-xyz`, and zero directories or `stop-request.json` files created under `<repo>/.aw/records/runs/`.
     - Invoke `stop` against a finished run (including one carrying a leftover dead `driver.lock` file whose lock is free); assert nonzero exit (`1`), message reporting no live run holding the lock, and no `stop-request.json` written (`R17`).
     - Against a live lock-held run directory, verify `runner_stop.stop_command` with level `3` then lower level `1` exits `0` with `recorded is False` and preserves level `3` (`R9`), then level `4` exits `0` with `recorded is True` and raises level to `4`.
     - Build both `oc.build_parser()` and `agy.build_parser()`, extract their `"stop"` subparsers, and assert both expose all four flags (`--after-call`, `--after-set`, `--now`, `--now-force`), require a level flag, state that cleanup is unconditional (`R15`), and render identical normalized `--help` text (normalizing only host command prefix and program name).
  - Depends on: none
  - Expected outcome: `tests/test_runner_stop_after_set.py` exists, contains zero P16 source-inspection pins, and passes under `python3 -m pytest -v tests/test_runner_stop_after_set.py`.
  - Execution state: performed

### Task group 3: Restore A7 budget-breach/escalation, behavioral A9, and A10 loud-failure tests

- [x] E-03 Create `tests/test_runner_stop_escalation.py` to cover specification `62zek-fof27` criteria `A7` (`BudgetBreachWatch` and `EscalationWatch`), behavioral `A9` (single cleanup routine delegation per P16), and the POSIX-verifiable loud-failure half of `A10`.
  1. **Deterministic unit tests for `deadline_seconds_remaining`, `BudgetBreachWatch`, and `EscalationWatch`**:
     - Table-driven accumulate test for `runner_stop.deadline_seconds_remaining`: future deadline returns `> 0`, past deadline returns `<= 0`, and unparseable deadline fails bounded (`0.0`).
     - `BudgetBreachWatch` tests: fires `on_breach` exactly once when `deadline_monotonic` passes while `is_alive()` is `True` and sets `watch.breached is True`; does not fire when exited before the deadline or when `is_alive()` returns `False`; `runner_stop.budget_breach_event` emits `event == "stop-budget-breached"`, `escalation_required is True`, `escalation_performed is False`, and `escalation_to_level == 4`.
     - `EscalationWatch.check_once()` tests (non-tabular sequence, using deterministic injected `now` timestamps and a temporary `run_dir`): returns `None` when no stop request exists; returns `None` before deadline expires; on expired level `1` returns `(1, 3)`, writes level `3` carrying level `3`'s own budget (`600.0` seconds), and invokes `on_escalate(1, 3, reason)` once; on expired level `3` returns `(3, 4)` and invokes `on_escalate(3, 4, reason)` once; at terminal level `4` returns `None` without re-escalating; `runner_stop.escalation_event` emits `event == "stop-escalated"`, `deliberate is True`, `failure is False`, `escalation_required is True`, and `escalation_performed is True`.
  2. **A7 end-to-end level-1 wind-down overrun escalating `1 -> 3 -> 4` on a silent child**: spawn a real `oc` driver (plus an `agy` parity test) over a single item with `CHILD_MODE=silent` (`CHILD_SILENCE=45.0`). After `CHILD_READY` appears, record a level-1 stop (`runner_stop.request_stop(run_dir, runner_stop.LEVEL_AFTER_CALL, "operator")`) and age `stop-request.json`'s `deadline` into the past under `runner_stop._sidecar_lock(run_dir)` using `runner_stop._atomic_write_json`. Wait for `EscalationWatch` to record level `3` out-of-band, then age the level-3 `deadline` into the past and wait for level `4` and driver exit. Assert: (a) `CHILD_RAN_TO_COMPLETION` does not exist (escalation cut the silent child); (b) `events.jsonl` contains two `"stop-escalated"` events with `[(e["from_level"], e["level"]) for e in escalations] == [(1, 3), (3, 4)]`, each carrying `escalation_performed is True`, `deliberate is True`, `failure is False`; (c) `stop-request.json` ended at `level == 4` with monotonic `history` `[1, 3, 4]`; (d) the item is not in `SUCCESS_STATES` and satisfies `runner_stop.is_indeterminate(item) is True`; (e) driver exits nonzero; and (f) `assert_phase0_invariants` passes (`R1`-`R4`).
  3. **A7 end-to-end `BudgetBreachWatch` firing on a silent level-3 turn plus negative control**:
     - Have the fake child emit a non-checkpoint line after writing a level-3 request whose `budget_seconds` is `0.25` and `deadline` is `0.25` seconds ahead, then sleep silently (`4.0` seconds) while holding `SIGINT` for a brief grace window (`0.2` seconds before exiting, well above the `0.05`-second watch poll interval and well within reaper grace) so `BudgetBreachWatch` always observes `is_alive() is True` at deadline expiry without racing `ForceStopWatch` under load. Assert `events.jsonl` contains one `"stop-budget-breached"` event with `level == 3`, `escalation_required is True`, `escalation_performed is False`, `escalation_to_level == 4`, AND `"stop-escalated"` with `from_level == 3`, `level == 4`, `escalation_performed is True`; assert `deliberate-stop-at-checkpoint` is empty, the silent child did not run to completion, and `assert_phase0_invariants` passes.
     - *Negative control*: run a level-3 stop against a child that emits a completed checkpoint immediately and assert zero `"stop-budget-breached"` events are recorded while one `"deliberate-stop-at-checkpoint"` event is recorded.
  4. **A9 behavioral single-cleanup delegation proof across drivers and wrappers (P16)**: prove via runtime spy/patch delegation (with zero AST, `inspect`, or production file reads) that: (a) `oc.terminate_process` and `agy.terminate_process` both delegate to `runner_shutdown.terminate_process` and forward their grace constants when `runner_shutdown.terminate_process` is spied via `monkeypatch`; (b) `runner_shared.locked_run` invokes `runner_shutdown.clean_shutdown` on both normal exit and raised exception (`R6`, with the patched spy returning a `runner_shutdown.ShutdownReport()` so `locked_run`'s `report.all_satisfied` check succeeds), and `runner_stop.handle_interactive_interrupt` (cleanup choice, with a registered or patched paused child from `pause_live_children` since `handle_interactive_interrupt` loops over `paused_children`) and `lane_containment.bound_expiry_reaper` (omitted `reap`) invoke `runner_shutdown.clean_shutdown` when patched; and (c) `runner_shutdown.clean_shutdown` executes all four invariants (`children_reaped`, `lock_released`, `ledger_coherent`, `tree_observed`) best-effort even when child reaping raises (`R6`, `R23`).
  5. **A10 verifiable loud-failure half**: call `runner_stop.install_stop_signal_handlers` from a worker thread (non-main thread) and separately with `signal.signal` monkeypatched to raise `OSError("unsupported")`. Assert the returned status map marks `"SIGINT"` and `"SIGTERM"` as `"unsupported: ..."` (never raising), and assert `runner_stop.render_trigger_support(status)` returns a non-empty string naming the unsupported triggers and the unaffected out-of-band `stop` command; assert `render_trigger_support({"SIGINT": "installed", "SIGTERM": "installed"})` returns `None`.
  - Depends on: none
  - Expected outcome: `tests/test_runner_stop_escalation.py` exists, contains zero P16 source-inspection pins, and passes under `python3 -m pytest -v tests/test_runner_stop_escalation.py`.
  - Execution state: performed

### Task group 4: Amend specification `62zek-fof27` (`A9`, `A10`, `OQ-02`, `OQ-04`)

- [x] E-04 Edit `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` and record a dated audit note in `.aw/records/meta/62zek-fof27.jsonl` via `aw specs note` without changing the specification's status (`implementing`).
  1. **Amend `A9` away from AST/import-graph pinning**: rewrite `A9` in Section 5 so it requires behavioral runtime delegation verification (spying or patching `runner_shutdown.clean_shutdown` and `runner_shutdown.terminate_process` across `oc`, `agy`, `runner_shared.locked_run`, and `lane_containment.bound_expiry_reaper` to prove all four stop levels and crash/expiry cleanup converge on the single shared implementation, per `GUIDING_PRINCIPLES.md` P16, with zero AST or production source inspection). Preserve a brief dated amendment note recording the pre-amendment AST/import-graph wording and citing P16 and plan `26noy-dec38`.
  2. **Record `A10` as a gated deferral**: annotate `A10` in Section 5 as `DEFERRED (gated)` for non-POSIX/Windows runtime verification, naming the gate inline inside the `- A10.` prose bullet (`Gate-Kind: external`; requires a Windows test host and verification of Windows process-tree reaping after the retirement of unlanded `wtiso` Phase 5 plan `86juy-git27`; never as a standalone top-level `- Gate-Kind:` metadata bullet, which `specs.validate_spec` rejects on a non-deferred spec), citing walkthrough `36dap-tun79` and `agent_workflows/runner_stop.py`'s platform-honesty note, and stating what is already implemented and verified on POSIX (`platform_lock` removes the import-time `fcntl` barrier per `22pik-raj19`, out-of-band `stop` writes `<run_dir>/stop-request.json` without POSIX signals, and `install_stop_signal_handlers` + `render_trigger_support` fail loudly on unsupported triggers).
  3. **Disposition `OQ-02` and `OQ-04` in Section 6**:
     - Update `OQ-02` (`stop --all`) to `- Status: deferred` and record the deferral rationale: per-run-id `stop <run-id>` shipped in `runner_stop.add_stop_parser` per the original note; `--all` carries a broad blast radius across concurrent independent runs and remains deferred until an operator files an explicit request and safety design.
     - Update `OQ-04` (`unknown_outcome` reconciliation automatic vs operator-gated) to `- Status: resolved` and record the resolution grounded in shipped repository behavior and `GUIDING_PRINCIPLES.md` P10: reconciliation is operator-gated. `runner_shared.requeue_interrupted` refuses blind resume for every `runner_stop.is_indeterminate(item)` item (including when git state is clean, verified by `tests/test_interrupt_reconcile.py` and `tests/test_runner_resume_clears_stop.py`) and requires explicit operator acknowledgement via `aw <host> run resume <run-id> --reconcile <id6>`; automatic clean-tree reconciliation is not performed.
  4. **Record history note and validate**: run `aw specs note .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md --message "Amended A9 to behavioral single-cleanup verification per P16, recorded A10 non-POSIX gated deferral, deferred OQ-02, and resolved OQ-04 as operator-gated (plan 26noy-dec38)."` and run `aw specs check 62zek-fof27`. Do not transition `62zek-fof27` to `implemented`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` has updated `A9`, `A10`, `OQ-02`, and `OQ-04`, `.aw/records/meta/62zek-fof27.jsonl` contains the `aw specs note` entry, `62zek-fof27` remains `implementing`, and `aw specs check 62zek-fof27` exits `0`.
  - Execution state: performed

### Task group 5: Slow-allowlist alignment, full validation, and P16 / leak verification

- [x] E-05 Validate the complete stop-test suite, align `tests/slow_allowlist.txt` if needed, and verify specification conformance, leak hygiene, and P16 compliance.
  1. Run `python3 -m pytest -v tests/test_runner_stop_triggers_e2e.py tests/test_runner_stop_after_set.py tests/test_runner_stop_escalation.py` confirming `0 deselected`, `0 skipped` (on POSIX), and `0 failed` under default `pyproject.toml` `addopts` (`-m 'not slow and not livecorpus'`). If any new end-to-end (E2E) subprocess test exceeds the 2.0-second reporting threshold (`conftest.py::pytest_terminal_summary`), add its node ID and a concise tab-separated reason to `tests/slow_allowlist.txt` and re-run to confirm `0 unlisted slow tests` in `SLOW TESTS REPORT`. If every new test completes under 2.0 seconds, leave `tests/slow_allowlist.txt` untouched and acknowledge it at finalize with `--scope-ack`.
  2. Run the bare core test suite (`python3 -m pytest`, the runner merge gate per `CONTRIBUTING.md` and `GEMINI.md` Rule 5), `aw specs check 62zek-fof27`, and `aw sanitize --agent`.
  3. Audit `tests/test_runner_stop_triggers_e2e.py`, `tests/test_runner_stop_after_set.py`, and `tests/test_runner_stop_escalation.py` via `git grep --no-index -n -E` (scanning working-tree files whether tracked or untracked) to confirm zero P16 source-inspection pins (`inspect.getsource`, `inspect.getsourcelines`, `ast.parse`, `__dict__`, or reads of `agent_workflows/*.py`).
  4. Leave backlog item `83pej-miv10`, parked duplicate `58bob-vuw75`, specification `62zek-fof27`'s status (`implementing`), and all files under `agent_workflows/` unchanged.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all three stop test suites execute and pass with `0 deselected`, `0 skipped` (on POSIX), `0 failed`, and `0 unlisted slow tests`, bare `python3 -m pytest` passes the core tier with `0 failed`, `aw specs check 62zek-fof27` exits `0`, `aw sanitize --agent` exits `0` with `findings: 0`, and zero P16 violations appear in the three test files.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Driver module layout on current `main`**: the OpenCode and Antigravity runners live at `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (with `agent_workflows/runners/kiro.py` as a third host); the pre-trim `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` modules no longer exist. Shared stop-trigger, wind-down, interrupt-reconciliation, and `handle_stop_command` helpers live in `agent_workflows/runner_shared.py`, durable stop-request and watch classes live in `agent_workflows/runner_stop.py`, and the single shared clean-shutdown routine lives in `agent_workflows/runner_shutdown.py`.
- **Verified terminal-rung (`A2`) behavior on `main`**: `agent_workflows/runner_shared.py::install_stop_triggers` raises `KeyboardInterrupt` carrying `FORCED_INTERRUPT_SENTINEL` (`"unrequested-force-stop"`) on the third `SIGINT`, and `agent_workflows/runner_shared.py::reconcile_item_on_interrupt` unconditionally sets `item["status"] = "interrupted"` with an indeterminate level-4 record from `runner_stop.forced_disposition` (`certainty == "indeterminate"`, `disposition == "unknown_outcome"`, `requires_reconciliation is True`), even on a clean tree. Both `oc.py` and `agy.py` also arm `runner_stop.ForceStopWatch` and `runner_stop.EscalationWatch` for the full turn and arm `runner_stop.BudgetBreachWatch` when level `>= 3` is observed inside the stdout read loop.
- **Existing `62zek-fof27` test coverage verified on `main`**:
  - `A1`: unit-only in `tests/test_interrupt_tty_wedge.py::HandlerDoesNotBlockTests::test_the_ladder_still_requests_a_stop_in_the_unsafe_case`; no end-to-end single-`SIGINT` test exists.
  - `A2`: `tests/test_runner_stop_triggers_e2e.py::PreExistingInterruptContractTests::test_the_terminal_rung_still_records_the_item_interrupted` checks `status == "interrupted"`, nonzero exit, and R1-R4, but does not assert the `[1, 3, 4]` escalation path in `stop-request.json` history or `is_indeterminate(item)` / `unknown_outcome`.
  - `A3`: covered end-to-end by `tests/test_runner_stop_triggers_e2e.py::SigtermTests::test_a_real_sigterm_records_level_3_and_stops_at_a_checkpoint`.
  - `A4` (`--after-set`) and `A5` (`stop <bogus-run-id>`): zero tests cover `WindDown`, `--after-set`, or `oc`/`agy` `handle_stop_command`.
  - `A6`: covered by `tests/test_runner_resume_clears_stop.py` and `tests/test_interrupt_reconcile.py`.
  - `A7`: zero tests cover `BudgetBreachWatch`, `EscalationWatch`, `deadline_seconds_remaining`, `budget_breach_event`, or `escalation_event`.
  - `A8`: covered by `tests/test_platform_lock.py` (`runner_shutdown.lock_is_free` vs `run_viewer.driver_holder_state`) and `tests/test_run_recovery_cli.py` / `tests/test_interrupt_reconcile.py`.
  - `A9`: `tests/test_lane_reaper_callshape.py` covers `bound_expiry_reaper` default delegation to `runner_shutdown.clean_shutdown`, but no test verifies `oc`/`agy` `terminate_process` and `locked_run` delegation; specification `62zek-fof27` `A9` still asks for an AST/import-graph check prohibited by P16.
  - `A10`: zero tests cover `install_stop_signal_handlers` / `render_trigger_support` loud failure, and no gated deferral is recorded in specification `62zek-fof27`.
- **Fixture requirements for `A4` interleave test**: `tests/record_builder.py::RecordBuilder` writes metadata-v2 conformant plans and backlog items (with `.aw/records/meta/<id6>.jsonl`). Pre-trim tests that wrote raw `- Id:` / `- Status:` markdown bullets without metadata logs fail under current `main`'s metadata-v2 reader; new fixtures must use `RecordBuilder`.
- **Slow-test allowlist (`conftest.py::pytest_terminal_summary`)**: any test exceeding `2.0` seconds prints a warning in `SLOW TESTS REPORT` unless its node ID is listed in `tests/slow_allowlist.txt` (tab-separated `node_id<TAB>reason`). `tests/test_runner_stop_triggers_e2e.py` currently has both existing tests listed in `tests/slow_allowlist.txt` and passed in `3.38s` on `main`.
- **Worker path-fencing (`agent_workflows/worktree_lease.py::FORBIDDEN_WORKER_PATH_HINTS`)**: `.aw/records/backlog/` is a coordinator-owned forbidden surface for isolated worker lanes, whereas `.aw/records/specs/` and `.aw/records/meta/` are writable when declared in `scope_paths`. Declaring a specification in `scope_paths` triggers the unattended `--ack-spec-edits` gate (`agent_workflows/runner_shared.py`, specification `76hik-sih74` Section 2.5c).
- **Local-leak hygiene**: assemble synthetic session IDs (for example `"ses" + "_" + "triggers"`, matching `tests/test_runner_stop_triggers_e2e.py`) and use `TemporaryDirectory()` / `tmp_path` rather than hardcoded absolute paths so `aw sanitize --agent` stays clean.
- **Pytest tier selection and CLI subprocess helper (`conftest.py::pytest_collection_modifyitems`, `CONTRIBUTING.md`, `GEMINI.md` Rule 5)**: bare `python3 -m pytest` applies the core-tier filter and runs only `@pytest.mark.core` tests (budgeted under 30s; run bare with no `-n0`, extra `-q`, or `-p no:randomly`). Explicit-path runs (`python3 -m pytest tests/...` and `python3 -m pytest tests/`) run all tests matching default `addopts` (`-m 'not slow and not livecorpus'`) without core-tier deselection. Consistent with `tests/test_runner_stop_triggers_e2e.py`, all three stop test modules remain unmarked so multi-second spawned-driver E2E tests do not bloat the 30s core budget while still executing in explicit-path runs, CI (`pytest tests/`), and `make test-all`. Tests spawning a runner CLI subcommand must use `tests/support.py::run_cli` (`CONTRIBUTING.md`).

## Findings

| Finding | Evidence source | Measured state at `main` | Resolution in this plan |
| --- | --- | --- | --- |
| `A1` lacks end-to-end single-`SIGINT` test | `tests/test_interrupt_tty_wedge.py`, `tests/test_runner_stop_triggers_e2e.py`, `agent_workflows/runner_stop.py::SIGINT_LADDER` | Only a mocked handler unit test covers level-1 `SIGINT`; no spawned driver test proves in-flight completion, queued next item, exit `0`, `deliberate-stop` level 1, zero `unknown_outcome`, and `R1`-`R4`. | Restored in `E-01` (`tests/test_runner_stop_triggers_e2e.py`) for both `oc` and `agy`. |
| `A2` lacks escalation-history and `unknown_outcome` end-to-end (E2E) assertions | `tests/test_runner_stop_triggers_e2e.py::PreExistingInterruptContractTests`, `agent_workflows/runner_shared.py::reconcile_item_on_interrupt` | Existing test checks `status == "interrupted"` and nonzero exit via `escalate_to_terminal()`, but does not assert `record.history` levels `[1, 3, 4]` or `runner_stop.is_indeterminate(item)` / `unknown_outcome`. | Restored in `E-01` (`tests/test_runner_stop_triggers_e2e.py`) for `oc` and `agy`, plus rapid-burst monotonicity. |
| `A4` (`--after-set`) and `A5` (`stop <bogus-run-id>`) have zero `oc`/`agy` tests | `grep` over `tests/` for `WindDown`, `stop_command`, `handle_stop_command` | Zero tests exercise `WindDown`, out-of-band `stop --after-set` on multi-set or interleaved runs, `stop <bogus-run-id>`, finished-run lock-free refusal, or `oc`/`agy` `stop --help` parity. | Restored in `E-02` (`tests/test_runner_stop_after_set.py`). |
| `A7` (`BudgetBreachWatch` / `EscalationWatch`) has zero tests | `agent_workflows/runner_stop.py::BudgetBreachWatch`, `agent_workflows/runner_stop.py::EscalationWatch`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py` | Both watches and their callbacks (`_budget_breach_recorder`, `_escalation_recorder`) are wired in both drivers, but zero tests exercise them at unit or end-to-end level. | Restored in `E-03` (`tests/test_runner_stop_escalation.py`) at both deterministic unit and real-driver E2E levels. |
| `A9` in `62zek-fof27` conflicts with `GUIDING_PRINCIPLES.md` P16 | `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` Section 5, `GUIDING_PRINCIPLES.md` P16 | `A9` currently demands a structural/AST or import-graph check, which P16 prohibits. | Amended to behavioral runtime delegation in `E-04` and verified by spy/patch tests in `E-03`. |
| `A10` deferral and `OQ-02` / `OQ-04` remain undispositioned in `62zek-fof27` | `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` Sections 5-6, walkthrough `36dap-tun79` | `A10` has no recorded gated deferral despite zero Windows runs; `OQ-02` and `OQ-04` remain `Status: open` even though `stop --all` is absent and `--reconcile` is operator-gated on `main`. | Recorded `A10` gated deferral, deferred `OQ-02`, and resolved `OQ-04` in `E-04`; loud-failure half of `A10` tested in `E-03`. |
| Parked duplicate `58bob-vuw75` sits in coordinator-owned `.aw/records/backlog/` | `.aw/records/backlog/parked/20260921-slowtestfail-01-58bob-vuw75-runner-stop-trigger-slow-tests-fail.backlog.md`, `agent_workflows/worktree_lease.py::FORBIDDEN_WORKER_PATH_HINTS` | `58bob-vuw75` is a release-gate-free duplicate of already-`done` item `26hok-pus72`, but `.aw/records/backlog/` is forbidden to isolated worker lanes. | Explicitly deferred to the maintainer/coordinator with the exact closure command in `## Deferred / out of scope`. |

## Proposed changes (ordered, validatable)

1. `E-01`: Extend `tests/test_runner_stop_triggers_e2e.py` with `wait_stop` fake-child mode and end-to-end `A1` (single `SIGINT`) and `A2` (triple `SIGINT` `[1, 3, 4]` history plus `unknown_outcome`, and rapid-burst monotonicity) tests for `oc` and `agy`.
2. `E-02`: Create `tests/test_runner_stop_after_set.py` covering `WindDown`, `deliberate_stop_exit_code`, out-of-band `A4` (`stop --after-set` on multi-set, interleaved-dependency, and final-set runs for `oc` and `agy`), `A5` (`stop <bogus-run-id>`), finished-run liveness refusal, already-stopping monotonicity, and `oc`/`agy` `stop --help` parity.
3. `E-03`: Create `tests/test_runner_stop_escalation.py` covering `A7` (`deadline_seconds_remaining`, `BudgetBreachWatch`, `EscalationWatch`, real-driver level-1 overrun `1 -> 3 -> 4` escalation, real-driver level-3 `BudgetBreachWatch` breach plus checkpoint negative control), behavioral `A9` single-cleanup delegation spies, and `A10`'s POSIX-verifiable loud-failure path.
4. `E-04`: Amend specification `62zek-fof27` (`A9` behavioral wording, `A10` gated deferral, `OQ-02` deferred, `OQ-04` resolved operator-gated) and append an audit entry via `aw specs note` without changing the specification's status.
5. `E-05`: Align `tests/slow_allowlist.txt` for any new E2E test exceeding 2.0 seconds, run the three stop suites, bare `python3 -m pytest`, `aw specs check 62zek-fof27`, `aw sanitize --agent`, and a P16 source-inspection audit.

## Deferred / out of scope (with reason)

- Transitioning specification `62zek-fof27` from `implementing` to `implemented`: moving a specification to `implemented` requires explicit human attestation with cited evidence after this plan executes; an executing agent must not perform that transition.
  - Carrier-Declined: maintainer-only lifecycle gate, not a code or test defect.
- Closing parked duplicate backlog item `58bob-vuw75` (`.aw/records/backlog/parked/20260921-slowtestfail-01-58bob-vuw75-runner-stop-trigger-slow-tests-fail.backlog.md`, duplicate of already-`done` item `26hok-pus72` with no `Blocks-Release` gate): `.aw/records/backlog/` is listed in `agent_workflows/worktree_lease.py::FORBIDDEN_WORKER_PATH_HINTS`, so an isolated worker lane is prohibited from modifying backlog files. The maintainer can close it directly in the coordinator checkout with `aw backlog set done 58bob-vuw75 --message "Closed duplicate of done item 26hok-pus72 (restored in tests/test_runner_stop_triggers_e2e.py by 96nav-zas16)."`.
  - Carrier-Declined: coordinator-only backlog housekeeping, forbidden to isolated worker lanes.
- Executing `A10` on a Windows host or implementing Windows process-tree reaping: no Windows test host is available in this environment, and Windows process-tree kill has no active owner after unlanded `wtiso` Phase 5 (`86juy-git27`) was retired on 2026-09-02; `E-04` records this explicitly as a gated deferral on `A10` while `E-03` verifies the loud-failure behavior.
  - Carrier-Declined: external Windows host prerequisite and unowned platform feature, captured as a gated deferral in `62zek-fof27`.
- Modifying production code under `agent_workflows/`: every required stop-request, wind-down, watch, escalation, and clean-shutdown symbol already exists and is wired on `main`.
  - Carrier-Declined: no product defect was measured; if execution uncovers a real product bug, stop and report rather than widening scope silently.

## Scope check

- Over-scope: none. Declared `scope_paths` (inspected with `aw show 26noy-dec38`) include only the three stop test modules, `tests/slow_allowlist.txt` (if needed for >2s E2E nodes), specification `62zek-fof27`, and `62zek-fof27`'s metadata log (updated by `aw specs note`), with zero production files and zero forbidden `.aw/records/backlog/` paths.
- Under-scope: none. Every item named in backlog `83pej-miv10` and the operator directive (`A1`, `A2`, `A4 --after-set`, `A7 BudgetBreachWatch/EscalationWatch`, amending `A9` away from AST/import-graph pinning, recording `A10` deferral, dispositioning `OQ-02` and `OQ-04`, and linking `from_spec: 62zek-fof27`) is explicitly covered, plus `A5`, behavioral `A9` delegation tests, and `A10`'s loud-failure test.

## Required tests / validation

- Targeted runs of each stop test module via `python3 -m pytest -v`:
  - `python3 -m pytest -v tests/test_runner_stop_triggers_e2e.py`
  - `python3 -m pytest -v tests/test_runner_stop_after_set.py`
  - `python3 -m pytest -v tests/test_runner_stop_escalation.py`
- Combined run of all three stop test modules confirming `0 deselected`, `0 failed`, `0 skipped` on POSIX, and `0 unlisted slow tests` in `SLOW TESTS REPORT`.
- Bare core test suite (`python3 -m pytest`) confirming the core behavioral regression tier passes with `0 failed` and no regressions.
- Specification conformance check (`aw specs check 62zek-fof27`) confirming exit `0` and status unchanged (`implementing`).
- Local-leak check (`aw sanitize --agent`) confirming exit `0` and `findings: 0`.
- P16 verification (`git grep --no-index -n -E`) confirming zero occurrences of `inspect.getsource`, `inspect.getsourcelines`, `ast.parse`, `__dict__`, or production source file reads in the three test files (scanning working-tree files even before staging/commit).

## Spec / documentation sync

Specification `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` is updated in `E-04` (and noted in `.aw/records/meta/62zek-fof27.jsonl` via `aw specs note`) to amend `A9` per P16, record `A10` as a gated deferral, defer `OQ-02`, and resolve `OQ-04` as operator-gated. No user-facing CLI flags, runtime behavior, or user-facing documentation change. After this plan executes, the maintainer can transition `62zek-fof27` to `implemented` and close parked duplicate `58bob-vuw75`.

## Open questions

### OQ-01: How should `OQ-02` and `OQ-04` in specification `62zek-fof27` be dispositioned during `E-04`?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Resolved from shipped repository behavior on `main` and the operator directive ("disposition OQ-02/OQ-04"). `OQ-02` (`stop --all`) is marked `deferred` because per-run-id `stop <run-id>` shipped in `agent_workflows/runner_stop.py::add_stop_parser` and `--all` carries a broad blast radius across concurrent runs. `OQ-04` (`unknown_outcome` reconciliation) is marked `resolved` as operator-gated per `GUIDING_PRINCIPLES.md` P10 because `agent_workflows/runner_shared.py::requeue_interrupted` refuses blind resume for every indeterminate item (even on a clean tree, verified by `tests/test_interrupt_reconcile.py` and `tests/test_runner_resume_clears_stop.py`) and requires explicit `--reconcile <id6>` acknowledgement.

### OQ-02: Should this plan close parked duplicate backlog item `58bob-vuw75`?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Resolved by `agent_workflows/worktree_lease.py::FORBIDDEN_WORKER_PATH_HINTS`: `.aw/records/backlog/` is a coordinator-owned surface forbidden to isolated worker lanes, and closing `58bob-vuw75` inside an isolated execution lane would violate path-fencing. `58bob-vuw75` (a release-gate-free duplicate of already-`done` item `26hok-pus72`) is recorded in `## Deferred / out of scope` with the exact coordinator closure command.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_runner_stop_triggers_e2e.py` showing every test passing (0 failed, 0 skipped on POSIX), explicitly listing passing verdicts for `A1` (single `SIGINT` completes in-flight turn, leaves next item queued, exits `0`, records level-1 `deliberate-stop`, zero `unknown_outcome`, and satisfies `R1`-`R4` on both `oc` and `agy`), `A2` (three `SIGINT`s record `[1, 3, 4]` escalation history, `status == "interrupted"`, `is_indeterminate(item) is True`, `unknown_outcome`, nonzero exit, and `R1`-`R4` on both `oc` and `agy`, plus rapid-burst monotonicity), and existing `A3` (`SIGTERM`) and terminal-rung tests.
  - Observed evidence: `python3 -m pytest -vv tests/test_runner_stop_triggers_e2e.py` (seed `3829656877`, 6 workers, 7 items):
    ```text
    [gw2] [ 14%] PASSED tests/test_runner_stop_triggers_e2e.py::SigintA2EscalationTests::test_a2_triple_sigint_escalates_1_3_4_unknown_outcome_agy
    [gw5] [ 28%] PASSED tests/test_runner_stop_triggers_e2e.py::SigintA1SinglePressTests::test_a1_single_sigint_completes_inflight_turn_agy
    [gw3] [ 42%] PASSED tests/test_runner_stop_triggers_e2e.py::SigintA2EscalationTests::test_rapid_sigint_burst_remains_monotonic_and_cleans_up
    [gw4] [ 57%] PASSED tests/test_runner_stop_triggers_e2e.py::SigintA2EscalationTests::test_a2_triple_sigint_escalates_1_3_4_unknown_outcome_oc
    [gw0] [ 71%] PASSED tests/test_runner_stop_triggers_e2e.py::SigtermTests::test_a_real_sigterm_records_level_3_and_stops_at_a_checkpoint
    [gw1] [ 85%] PASSED tests/test_runner_stop_triggers_e2e.py::PreExistingInterruptContractTests::test_the_terminal_rung_still_records_the_item_interrupted
    [gw5] [100%] PASSED tests/test_runner_stop_triggers_e2e.py::SigintA1SinglePressTests::test_a1_single_sigint_completes_inflight_turn_oc
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 7 passed in 4.04s ===============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_runner_stop_after_set.py` showing every test passing (0 failed, 0 skipped on POSIX), explicitly listing passing verdicts for `WindDown` and `deliberate_stop_exit_code` accumulate tables, `A4` (out-of-band `stop <run-id> --after-set` via `tests/support.py::run_cli` completing current set and leaving next set queued with exit `0` and `R1`-`R4` on both `oc` and `agy`, interleaved-dependency case leaving set B's runnable item queued, and final-set case still recording `deliberate-stop`), `A5` (`stop <bogus-run-id>` via `tests/support.py::run_cli` exiting nonzero naming the unknown run with zero filesystem mutation on both `oc` and `agy`), finished-run liveness refusal, already-stopping monotonicity, and `oc`/`agy` identical normalized `stop --help`.
  - Observed evidence: `python3 -m pytest -vv tests/test_runner_stop_after_set.py` (seed `427703377`, 6 workers, 10 items; interleave fixture uses in-queue `executed:cb0001` per recorded decision D-01 so dependency preflight admits the queue while leaving `cb0001` as the sole runnable item after `ca0001`):
    ```text
    [gw5] [ 10%] PASSED tests/test_runner_stop_after_set.py::WindDownAndExitCodeTableTests::test_deliberate_stop_exit_code_table
    [gw5] [ 20%] PASSED tests/test_runner_stop_after_set.py::WindDownAndExitCodeTableTests::test_wind_down_permits_table
    [gw4] [ 30%] PASSED tests/test_runner_stop_after_set.py::StopCommandHonestyAndParityTests::test_already_stopping_live_run_preserves_monotonic_escalation
    [gw1] [ 40%] PASSED tests/test_runner_stop_after_set.py::StopCommandHonestyAndParityTests::test_oc_and_agy_stop_subparsers_and_help_parity
    [gw4] [ 50%] PASSED tests/test_runner_stop_after_set.py::StopCommandHonestyAndParityTests::test_finished_run_with_stale_lock_refuses_stop_and_writes_nothing
    [gw1] [ 60%] PASSED tests/test_runner_stop_after_set.py::StopCommandHonestyAndParityTests::test_a5_unknown_run_exits_nonzero_and_mutates_nothing
    [gw3] [ 70%] PASSED tests/test_runner_stop_after_set.py::OutOfBandAfterSetTests::test_level2_interleaved_dependency_does_not_dequeue_second_set
    [gw0] [ 80%] PASSED tests/test_runner_stop_after_set.py::OutOfBandAfterSetTests::test_a4_out_of_band_after_set_multi_set_agy
    [gw2] [ 90%] PASSED tests/test_runner_stop_after_set.py::OutOfBandAfterSetTests::test_a4_out_of_band_after_set_multi_set_oc
    [gw3] [100%] PASSED tests/test_runner_stop_after_set.py::OutOfBandAfterSetTests::test_level2_final_set_still_records_deliberate_stop_event
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 10 passed in 5.35s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_runner_stop_escalation.py` showing every test passing (0 failed, 0 skipped on POSIX), explicitly listing passing verdicts for `A7` (deterministic `deadline_seconds_remaining`, `BudgetBreachWatch`, `budget_breach_event`, `EscalationWatch.check_once()`, `escalation_event`, real-driver level-1 silent-child overrun escalating `1 -> 3 -> 4` with two `stop-escalated` events and `R1`-`R4` on `oc` and `agy`, and real-driver level-3 `BudgetBreachWatch` emitting `stop-budget-breached` with `escalation_performed: False` alongside escalation without racing `ForceStopWatch` plus checkpoint negative control), behavioral `A9` (runtime spy/patch delegation to `runner_shutdown.terminate_process` and `runner_shutdown.clean_shutdown` across `oc`, `agy`, `runner_shared.locked_run` with a `ShutdownReport` return value, `handle_interactive_interrupt` with a registered/patched paused child, and `bound_expiry_reaper`, plus best-effort `R6`/`R23` fault tolerance), and `A10` (unsupported trigger status map and non-empty `render_trigger_support` naming out-of-band `stop`).
  - Observed evidence: `python3 -m pytest -vv tests/test_runner_stop_escalation.py` (seed `2695271989`, 6 workers, 13 items):
    ```text
    [gw2] [  7%] PASSED tests/test_runner_stop_escalation.py::test_a9_oc_and_agy_terminate_process_delegate_with_grace_constants
    [gw3] [ 15%] PASSED tests/test_runner_stop_escalation.py::test_a9_interactive_interrupt_and_bound_expiry_delegate_to_clean_shutdown
    [gw4] [ 23%] PASSED tests/test_runner_stop_escalation.py::test_a9_locked_run_delegates_to_clean_shutdown_on_normal_and_exception_exit
    [gw5] [ 30%] PASSED tests/test_runner_stop_escalation.py::DeadlineAndWatchUnitTests::test_escalation_watch_check_once_walks_1_to_3_to_4_and_stops_at_terminal
    [gw4] [ 38%] PASSED tests/test_runner_stop_escalation.py::DeadlineAndWatchUnitTests::test_deadline_seconds_remaining_table
    [gw3] [ 46%] PASSED tests/test_runner_stop_escalation.py::test_a10_unsupported_signal_triggers_fail_loudly_from_worker_thread_and_oserror
    [gw2] [ 53%] PASSED tests/test_runner_stop_escalation.py::test_a9_clean_shutdown_runs_all_four_invariants_best_effort_when_reap_raises
    [gw5] [ 61%] PASSED tests/test_runner_stop_escalation.py::DeadlineAndWatchUnitTests::test_budget_breach_watch_does_not_fire_on_early_exit_or_dead_child
    [gw2] [ 69%] PASSED tests/test_runner_stop_escalation.py::DeadlineAndWatchUnitTests::test_budget_breach_watch_fires_once_when_alive_past_deadline
    [gw0] [ 76%] PASSED tests/test_runner_stop_escalation.py::EscalationAndBreachE2ETests::test_a7_silent_child_level1_overrun_escalates_1_3_4_oc
    [gw1] [ 84%] PASSED tests/test_runner_stop_escalation.py::EscalationAndBreachE2ETests::test_a7_level3_budget_breach_watch_emits_breach_and_escalates
    [gw0] [ 92%] PASSED tests/test_runner_stop_escalation.py::EscalationAndBreachE2ETests::test_a7_level3_checkpoint_negative_control_emits_no_budget_breach
    [gw1] [100%] PASSED tests/test_runner_stop_escalation.py::EscalationAndBreachE2ETests::test_a7_silent_child_level1_overrun_escalates_1_3_4_agy
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 13 passed in 5.45s ==============================
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste (a) `git diff -- .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` confirming `A9` is amended to behavioral single-cleanup verification under P16, `A10` carries an inline gated deferral naming the Windows host/process-tree gate and POSIX-verified subset (with no standalone `- Gate-Kind:` metadata bullet), `OQ-02` is `deferred`, `OQ-04` is `resolved` as operator-gated, and `status: implementing` is unchanged; (b) `aw show 62zek-fof27 --history` tail confirming the new `aw specs note` entry in `.aw/records/meta/62zek-fof27.jsonl`; and (c) `aw specs check 62zek-fof27` output confirming exit `0`.
  - Observed evidence:
    - (a) `git diff -- .aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` (`status: implementing` unchanged; `A9` amended to behavioral delegation under P16 with pre-amendment quote; `A10` annotated `DEFERRED (gated)` with inline `Gate-Kind: external` and POSIX-verified subset; `OQ-02` set to `deferred`; `OQ-04` set to `resolved` as operator-gated):
      ```diff
      @@ -134,8 +134,8 @@ The only difference between 3 and 4 is outcome CERTAINTY, not cleanliness.
      -- A9. Assert exactly ONE cleanup implementation exists (a structural/AST or import-graph check), satisfying R5 and preventing per-level drift.
      -- A10. On a platform without POSIX signal semantics, the documented portable subset still provides level 1 and the out-of-band `stop` command, and the unsupported triggers fail loudly rather than silently doing nothing.
      +- A9. Verify by behavioral runtime delegation (spying or patching `runner_shutdown.clean_shutdown` and `runner_shutdown.terminate_process` across `agent_workflows.runners.oc`, `agent_workflows.runners.agy`, `runner_shared.locked_run`, `runner_stop.handle_interactive_interrupt`, and `lane_containment.bound_expiry_reaper`, plus fault-injected best-effort continuation across all four invariants in `runner_shutdown.clean_shutdown`) that all four stop levels and crash or expiry cleanup converge on the single shared cleanup implementation, satisfying R5, R6, and R23 without Abstract Syntax Tree (AST) or production source inspection (per `GUIDING_PRINCIPLES.md` Principle 16 (P16)). AMENDED 2026-12-07 by plan `26noy-dec38` under `GUIDING_PRINCIPLES.md` P16; the pre-amendment wording read "Assert exactly ONE cleanup implementation exists (a structural/AST or import-graph check), satisfying R5 and preventing per-level drift."
      +- A10. DEFERRED (gated) for non-Portable Operating System Interface (POSIX)/Windows runtime verification (inline gate: `Gate-Kind: external`; requires a Windows test host and verification of Windows process-tree reaping after unlanded `wtiso` Phase 5 plan `86juy-git27` was retired on 2026-09-02; see walkthrough `36dap-tun79` and the platform-honesty note in `agent_workflows/runner_stop.py`). Already implemented and verified on POSIX: `agent_workflows/platform_lock.py` removes the import-time `fcntl` barrier (plan `22pik-raj19`), the out-of-band `stop` command writes `<run_dir>/stop-request.json` without POSIX signals, and `runner_stop.install_stop_signal_handlers` together with `runner_stop.render_trigger_support` fail loudly when signal triggers cannot be installed rather than silently doing nothing.
      @@ -149,9 +149,10 @@ The only difference between 3 and 4 is outcome CERTAINTY, not cleanliness.
      -- Status: open
      +- Status: deferred
      +- Deferral rationale (2026-12-07, plan `26noy-dec38`): per-run-id `stop <run-id>` shipped in `runner_stop.add_stop_parser` per the original note. A `--all` flag carries a broad blast radius across concurrent independent runs and remains deferred until an operator files an explicit request and safety design.
      @@ -164,6 +165,7 @@ The only difference between 3 and 4 is outcome CERTAINTY, not cleanliness.
      -- Status: open
      +- Status: resolved
      +- Resolution (2026-12-07, plan `26noy-dec38`, from shipped repository behavior and `GUIDING_PRINCIPLES.md` Principle 10 (P10)): reconciliation is operator-gated. `agent_workflows/runner_shared.py::requeue_interrupted` refuses blind resume for every item matching `runner_stop.is_indeterminate(item)`, including when the git working tree is clean (verified by `tests/test_interrupt_reconcile.py` and `tests/test_runner_resume_clears_stop.py`), and requires explicit operator acknowledgement via `aw <host> run resume <run-id> --reconcile <id6>`. Automatic clean-tree reconciliation is not performed.
      ```
    - (b) `aw show 62zek-fof27 --history` tail:
      ```text
      == specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md (62zek-fof27, status implementing)
      8  2026-12-07T23:14:51.078061+00:00  note        aw specs  Amended A9 to behavioral single-cleanup verification per P16, recorded A10 non-POSIX gated deferral, deferred OQ-02, and resolved OQ-04 as operator-gated (plan 26noy-dec38).
      ```
    - (c) `aw specs check 62zek-fof27` (exit `0`):
      ```text
      aw specs check: all specs conform. 1 specs checked.
      ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: paste (a) the combined run output of `python3 -m pytest -v tests/test_runner_stop_triggers_e2e.py tests/test_runner_stop_after_set.py tests/test_runner_stop_escalation.py` showing all tests passing with `0 deselected`, `0 skipped` (on POSIX), `0 failed`, and `0 unlisted slow tests` in `SLOW TESTS REPORT`; (b) the summary line of bare `python3 -m pytest` confirming the core tier passes with `0 failed` and no regressions; (c) `aw specs check 62zek-fof27` output (exit `0`); (d) `aw sanitize --agent` output confirming `"outcome":"clean"` and `"findings":0`; and (e) exit status and output of `git grep --no-index -n -E 'inspect\.getsource|inspect\.getsourcelines|ast\.parse|__dict__' tests/test_runner_stop_triggers_e2e.py tests/test_runner_stop_after_set.py tests/test_runner_stop_escalation.py` confirming zero P16 source-inspection or AST-pinning matches (and confirm by inspection that none of the three files reads production files under `agent_workflows/`).
  - Observed evidence:
    - (a) Combined run `python3 -m pytest -vv tests/test_runner_stop_triggers_e2e.py tests/test_runner_stop_after_set.py tests/test_runner_stop_escalation.py` (seed `3804225155`, exit `0`, 0 deselected, 0 skipped, 0 failed):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      ============================== 30 passed in 8.91s ==============================
      ```
    - (b) Core tier runs (`python3 -m pytest` and `aw suite`, 0 failed, 0 unlisted slow tests; bare `python3 -m pytest` exited 1 solely on pre-existing wall-clock core budget under host load 5.69, and `aw suite` exited `0` with `AW_CORE_BUDGET_ENFORCE=0`):
      ```text
      # python3 -m pytest
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3919 passed, 1 skipped, 11 warnings in 77.58s (0:01:17)

      # aw suite (exit 0)
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      3919 passed, 1 skipped, 11 warnings in 62.57s (0:01:02)
      ```
    - (c) `aw specs check 62zek-fof27` (exit `0`):
      ```text
      aw specs check: all specs conform. 1 specs checked.
      ```
    - (d) `aw sanitize --agent` (exit `0`):
      ```text
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11518,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - (e) P16 audit (`git grep --no-index -n -E 'inspect\.getsource|inspect\.getsourcelines|ast\.parse|__dict__' tests/test_runner_stop_triggers_e2e.py tests/test_runner_stop_after_set.py tests/test_runner_stop_escalation.py`): exit `1` (`p16_exit=1`, zero matches). Inspection and `git grep --no-index -n -E 'agent_workflows/.*\.py|read_text'` over the three files confirmed only two `read_text` calls, both reading runtime `state.json` and `events.jsonl` under `self.run_dir`, and zero production source file reads.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required (5 E-items and 6 work `scope_paths`, within the `IPD-Z603` followability guidance).

Execution contract:

1. **Open questions and human approval**: all open questions are resolved (`OQ-01` and `OQ-02` resolved). Execute only after human approval (`status: approved`). Note for unattended runner execution: this plan declares specification `.aw/records/specs/implementing/20260829-runnergrace-01-62zek-fof27-runner-lifecycle-graceful-quit.spec.md` in `scope_paths` (inspected with `aw show 26noy-dec38`) for the bounded `A9`, `A10`, `OQ-02`, and `OQ-04` updates, so unattended execution requires `--ack-spec-edits '<justification>'` (specification `76hik-sih74` Section 2.5c).
2. **Lifecycle ownership (conditional)**: work in an isolated git worktree, never directly on `main`. In a standalone or hand-run session outside a managed worker lane, start with `aw ipd begin 26noy-dec38 --actor <actor>` before writing files and complete the terminal transition with `aw ipd finalize 26noy-dec38 --actor <actor> -m "<message>" --apply` only after every `E-*` item is `performed` and every `V-*` item is `pass` with pasted actual command output. In a runner-managed worker lane (`AW_EXECUTION_ROLE=worker`), do not invoke `aw ipd begin` or `aw ipd finalize` (both refuse with `AW-LIFECYCLE-ROLE-001`); write the required lane-relative outcome JSON and let the runner perform lifecycle transitions from the coordinator role. Never hand-run `git mv` to `executed/`.
3. **Scope fence, path-scoped commits, and never push**: commit only declared `scope_paths` through `aw commit 26noy-dec38 -- <paths>` (never `git add -A`/`-a`, and never push; if `tests/slow_allowlist.txt` needs no new entries, acknowledge it at finalize with `--scope-ack tests/slow_allowlist.txt="all new stop tests completed under 2.0s"`). Do not modify any production file under `agent_workflows/`, backlog item `83pej-miv10`, parked duplicate `58bob-vuw75`, or `62zek-fof27`'s lifecycle status (`implementing`). If any test reveals an actual production defect on `main`, stop and report the failure with pasted output rather than widening scope. Any authorized out-of-scope edit requires explicit `--scope-reason` at finalize.
4. **Honesty rule and P16**: paste actual runner output in every `V-*` `Observed evidence:` field (never claim un-run passes). Follow `GUIDING_PRINCIPLES.md` P16 strictly: test observable outcomes only, use literal strings for published interface expectations in accumulate tables, and keep every non-tabular test annotated with a one-line docstring explaining why it is not tabulated.
