---
id: 45kas-kab59
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/45kas-kab59.jsonl; use `aw show 45kas-kab59`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Isolate AW_HOME notification state in test_notify_telegram and conftest to eliminate intermittent xdist runner slowdowns

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Eliminate the repeatable intermittent +2.0s to +4.0s per-test runner slowdown observed across 6-worker `pytest-xdist` (parallel pytest worker plugin) shuffles during `make test-all` (backlog item `76zud-raf26`). Empirical profiling on this checkout proved the root cause: `tests/test_notify_telegram.py` has no per-test `AW_HOME` (the agent-workflows user home directory environment variable) isolation fixture, so five tests write an enabled Telegram configuration to the worker's shared `<AW_HOME>/notify.json` file. When `monkeypatch` clears `AW_NOTIFY_TELEGRAM_BASE_URL` at test teardown, `conftest.py::_restore_home_sandbox` leaves `<AW_HOME>/notify.json` on disk for the rest of that worker's lifetime. Every subsequent runner test on that worker enters `agent_workflows/runner_shared.py::run_queue_core`, which calls `agent_workflows/notify/telegram.py::ensure_receiver` and `agent_workflows/notify/core.py::dispatch_checkpoint`, making seven or more live Hypertext Transfer Protocol Secure (HTTPS) and Transport Layer Security (TLS) requests to `https://api.telegram.org` per test (+2.0s to +4.0s wall time per test, roughly 100s to 150s aggregate waste per thorough run, plus unintended outbound network traffic during offline tests).

This Implementation Plan Document (IPD) isolates `AW_HOME` and receiver teardown in `tests/test_notify_telegram.py`, hardens `conftest.py::_restore_home_sandbox` and session startup against notification file and environment leakage across all tests, adds behavioral regression tests in `tests/test_aw_home_sandbox_isolation.py`, and prunes the resulting sub-2.0s temporary runner entries from `tests/slow_allowlist.txt` alongside Wave 7 (`46fuz-mey44` / Set `testeff7`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Eliminate the `AW_HOME/notify.json` worker leak in `tests/test_notify_telegram.py`

- [ ] E-01 Add per-test `AW_HOME` isolation and Telegram receiver teardown cleanup to `tests/test_notify_telegram.py`:
  1. Add a module-level `@pytest.fixture(autouse=True)` fixture `_per_test_aw_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch)` in `tests/test_notify_telegram.py` mirroring `tests/test_notify_groups.py::_per_test_aw_home`: set `AW_HOME` to `str(tmp_path / "aw_home")` via `monkeypatch.setenv` before `yield`.
  2. In the fixture's `finally` block (after `yield`), call `agent_workflows/notify/telegram.py::stop_receiver` (with a bounded timeout, such as `timeout=2.0`) and clear `agent_workflows/notify/telegram.py::_CURRENT_RECEIVER` to `None` even if a test fails mid-execution, so no receiver thread or singleton reference outlives a test.
  3. Preserve every existing test function and assertion (14 `def test_*` functions / 15 collected items at authoring, including `[oc]` and `[agy]` parametrization on `tests/test_notify_telegram.py::test_end_to_end_scripted_run`) with zero deleted tests or weakened checks.
  - Depends on: none
  - Expected outcome: Every test in `tests/test_notify_telegram.py` writes `notify.json`, `notify/registry.json`, `notify/telegram-*.offset`, and `notify/telegram-*.lock` exclusively inside its own `tmp_path / "aw_home"` directory, leaves the worker's shared `_AW_TEST_SANDBOX` untouched, and passes with 0 failures.
  - Execution state: pending

### Task group 2: Harden `conftest.py` notification sandbox cleanup and env scrubbing

- [ ] E-02 Harden `conftest.py` at session import time and in `conftest.py::_restore_home_sandbox` so no test in the suite can leak notification files, notification environment variables, or a live Telegram receiver across `pytest-xdist` worker tests:
  1. Define a module-level tuple `_NOTIFY_ENV_KEYS = ("AW_NOTIFY_WEBHOOK_URL", "AW_NOTIFY_COMMAND", "AW_NOTIFY_TELEGRAM_BASE_URL", "AW_NOTIFY_TELEGRAM_POLL_TIMEOUT", "AW_NOTIFY_TELEGRAM_TOKEN", "AW_NOTIFY_TELEGRAM_USER_ID", "AW_NOTIFY_TELEGRAM_CHAT_ID", "AW_NOTIFY_TELEGRAM_MODE")` in `conftest.py` (covering all eight `AW_NOTIFY_*` variables read by `agent_workflows/notify/`) and pop every key in `_NOTIFY_ENV_KEYS` at import time (preventing ambient shell notification settings or bot tokens from entering test runs) and before and after `yield` inside `conftest.py::_restore_home_sandbox`.
  2. In `conftest.py::_restore_home_sandbox` teardown (after `yield`), if `"agent_workflows.notify.telegram"` is already present in `sys.modules` (do not import it if absent), stop and clear any non-`None` `_CURRENT_RECEIVER` via `stop_receiver(timeout=2.0)` inside a defensive `try`/`except` block, ensuring `_CURRENT_RECEIVER` is reset to `None`.
  3. In `conftest.py::_restore_home_sandbox` teardown (after `yield`), remove notification state written into `_AW_TEST_SANDBOX`:
     - delete `<_AW_TEST_SANDBOX>/notify.json` if it exists;
     - delete any atomic-write temp files matching `<_AW_TEST_SANDBOX>/.notify.json.tmp.*`;
     - recursively remove `<_AW_TEST_SANDBOX>/notify/` (`shutil.rmtree(..., ignore_errors=True)`) if it exists.
     Preserve `_AW_TEST_SUITE_LOCK_DIR` (`suite-locks`, mode `0o700` on Portable Operating System Interface (POSIX) hosts) and leave `_AW_TEST_SANDBOX/config` and `_AW_TEST_SANDBOX/projects` intact so class-scoped and module-scoped repository fixtures remain undisturbed.
  - Depends on: none
  - Expected outcome: After every test in any worker process, `_AW_TEST_SANDBOX` contains neither `notify.json`, nor `.notify.json.tmp.*`, nor `notify/`, none of the eight `AW_NOTIFY_*` variables remains in `os.environ`, no Telegram receiver singleton stays alive, and `suite-locks` remains present with `0o700` permissions on POSIX.
  - Execution state: pending

### Task group 3: Add behavioral regression tests for `AW_HOME` notification isolation

- [ ] E-03 Create `tests/test_aw_home_sandbox_isolation.py` containing behavioral regression tests (zero `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or code-pinning checks):
  1. Add a `@pytest.mark.core` subprocess test running a two-test temporary module against the repository's root `conftest.py` (`-o addopts="" -p no:xdist` with `--rootdir` pointing at the repository root or `-c pyproject.toml` so the real `conftest.py::_restore_home_sandbox` runs):
     - Test 1 writes an enabled Telegram configuration to `Path(os.environ["AW_HOME"]) / "notify.json"`, writes a route file under `Path(os.environ["AW_HOME"]) / "notify" / "registry.json"`, writes a stale `.notify.json.tmp.test` file, and sets all eight `AW_NOTIFY_*` variables (`AW_NOTIFY_WEBHOOK_URL`, `AW_NOTIFY_COMMAND`, `AW_NOTIFY_TELEGRAM_BASE_URL`, `AW_NOTIFY_TELEGRAM_POLL_TIMEOUT`, `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, `AW_NOTIFY_TELEGRAM_MODE`) directly in `os.environ` without cleanup.
     - Test 2 (immediately following in the same pytest process) asserts that `notify.json`, `.notify.json.tmp.test`, and `notify/` are all absent from `AW_HOME`, that all eight `AW_NOTIFY_*` variables are absent from `os.environ`, and that `AW_SUITE_LOCK_DIR` still exists (with mode `0o700` on POSIX).
  2. Add an end-to-end sequential-order regression test running `tests/test_notify_telegram.py::test_end_to_end_scripted_run` strictly before `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` in a single serial pytest process (`-o addopts="" -p no:xdist`). Because `conftest.py::pytest_collection_modifyitems` front-loads tests listed in `tests/slow_allowlist.txt`, do not rely on bare CLI node-ID ordering alone: assert explicitly that `test_end_to_end_scripted_run` executed first (for example via a tiny pytest spy plugin or a temporary two-test module that drives `test_end_to_end_scripted_run` in test 1 and `TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` in test 2 under the root `conftest.py`, intercepting `urllib.request.OpenerDirector.open` and `http.client.HTTPSConnection.connect` to fail on any non-loopback host). Prove deterministically (without a load-sensitive wall-clock timeout assertion inside the test) that:
     - `tests/test_notify_telegram.py::test_end_to_end_scripted_run` leaves zero `notify.json` in the worker's `_AW_TEST_SANDBOX`;
     - `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` runs strictly after `test_end_to_end_scripted_run`, passes with 0 failures, and makes zero outbound non-loopback HTTPS requests (including `api.telegram.org`).
  - Depends on: E-01, E-02
  - Expected outcome: Both new regression tests pass reliably in `tests/test_aw_home_sandbox_isolation.py`, would fail immediately if either the new `_per_test_aw_home` fixture in `tests/test_notify_telegram.py` or `conftest.py::_restore_home_sandbox` notification cleanup were removed, and keep bare `python3 -m pytest` within the 30.00s core budget.
  - Execution state: pending

### Task group 4: Verify across randomized `make test-all` shuffles, prune `tests/slow_allowlist.txt`, and run repository gates

- [ ] E-04 Verify elimination of the intermittent runner slowdown across two randomized thorough runs, prune temporary sub-2.0s runner entries from `tests/slow_allowlist.txt`, and run all repository gates:
  1. Run two independent randomized 6-worker `make test-all` shuffles with `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all`, recording host central processing unit (CPU) count, 1-minute load average, overall wall time, pass/fail summary (noting any unrelated pre-existing failure on `main` honestly if still present, and confirming 0 failures introduced by this plan), and per-file `>= 0.5s` call-duration sums for all seven runner modules cited in `76zud-raf26` (`tests/test_fixfirst_end_to_end.py`, `tests/test_turn_fix_it.py`, `tests/test_backlog_production.py`, `tests/test_spec_review_dispatch.py`, `tests/test_production_correction_turn.py`, `tests/test_red_ci_stop.py`, `tests/test_fix_it_lane_adoption_snapshot.py`) plus `tests/test_kiro_runipd.py`.
  2. Cross-check every non-comment entry in `tests/slow_allowlist.txt` against `python3 -m pytest tests/ -m "" --collect-only -q -o addopts=""`, confirming 0 nonexistent node IDs, 0 duplicate entries, and valid `<node_id>\t<reason>` tab formatting. Remove every nonexistent entry and every temporary runner entry added during `50kiw-pah77` (especially across the seven cited runner modules and `tests/test_kiro_runipd.py`, `tests/test_orchestrator_retirement.py`, `tests/test_ipdrunner_runagy_shim.py`, `tests/test_question_drain.py`, `tests/test_question_resume.py`, `tests/test_run_exit_aggregate.py`, `tests/test_production_set_check.py`, `tests/test_backlog_graduate_ipd_retry_and_remedies.py`) that stays `< 2.0s` across both post-fix shuffles. Keep any entry that still legitimately exceeds `2.0s`, and document any newly observed `> 2.0s` unlisted test in `<node_id>\t<reason>` format. This live re-derivation coordinates cleanly with Wave 7 (`46fuz-mey44` / `57vex-wix23`) regardless of execution order.
  3. Commit the four declared scope paths (`conftest.py`, `tests/test_notify_telegram.py`, `tests/test_aw_home_sandbox_isolation.py`, `tests/slow_allowlist.txt`) via `aw commit 45kas-kab59 -- conftest.py tests/test_notify_telegram.py tests/test_aw_home_sandbox_isolation.py tests/slow_allowlist.txt`, then run a post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` confirming `SLOW TESTS REPORT` prints `0 unlisted slow tests`.
  4. Run bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (recording CPU count and 1-minute load average; `< 30.00s` on an unloaded `>= 12`-CPU host), `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 errors or warnings introduced by this plan), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `findings: 0`, `"leak-scan"` `fails == 0`).
  - Depends on: E-01, E-02, E-03
  - Expected outcome: Both post-fix `make test-all` shuffles show stable sub-spike durations across all seven cited runner modules and `tests/test_kiro_runipd.py`; every temporary runner entry staying `< 2.0s` across both post-fix shuffles is pruned from `tests/slow_allowlist.txt` (delivering a measurable entry-count reduction with 0 nonexistent, duplicate, or malformed entries and `0 unlisted slow tests` on the post-prune thorough run); and bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose` all pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Empirical root cause measured during authoring (2026-12-29):** An instrumented 6-worker `make test-all` run captured worker `gw4` executing `tests/test_notify_telegram.py` at test #288-#302 and subsequently spiking on every runner module scheduled on `gw4`, while workers `gw0`, `gw1`, `gw2`, `gw3`, and `gw5` remained fast:
  - `tests/test_fixfirst_end_to_end.py` on `gw4`: `wall_sum=65.27s`, `cpu_sum=9.84s`, `sub_sum=16.05s` (+39.38s unaccounted wall time across 26 tests); specifically `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` (which mocks out `execute_item` completely) took `2.074s` wall (`0.183s` CPU, `0.038s` subprocesses across 13 git commands = `+1.853s` idle wait).
  - `tests/test_fix_it_lane_adoption_snapshot.py` on `gw4`: `wall_sum=33.99s`, `cpu_sum=6.93s`, `sub_sum=12.49s` (+14.57s unaccounted wall time across 10 tests, max `5.42s`).
  - `tests/test_red_ci_stop.py` on `gw4`: `wall_sum=7.51s`, `cpu_sum=1.51s`, `sub_sum=0.99s` (+5.01s unaccounted wall time).
  - Meanwhile, on unpoisoned workers in the exact same run, `tests/test_backlog_production.py` (`gw3`: `wall_sum=10.24s`, `cpu=7.35s`, `sub=3.00s`), `tests/test_spec_review_dispatch.py` (`gw1`: `wall_sum=3.37s`, `cpu=2.35s`, `sub=1.10s`), `tests/test_turn_fix_it.py` (`gw5`: `wall_sum=3.74s`, `cpu=2.45s`, `sub=1.81s`), and `tests/test_kiro_runipd.py` (`gw2`: `wall_sum=8.82s`, `cpu=4.82s`, `sub=4.18s`) had zero unaccounted wall gap.
- **Deterministic 2-second reproducer and `cProfile` proof:** Running `tests/test_notify_telegram.py::test_end_to_end_scripted_run` followed by `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` under a shared `AW_HOME` sandbox jumped `test_tool_identity_item_failure_agy` from `0.19s` to `2.29s` (+2.10s). `cProfile` proved `2.188s` in `agent_workflows/runner_shared.py::run_queue_core`, of which `1.984s` was spent in 7 calls to `agent_workflows/notify/telegram.py::ensure_receiver` -> `agent_workflows/notify/telegram.py::TelegramChannel._call` -> `urllib.request.OpenerDirector.open` -> `http.client.HTTPSConnection.connect` (`1.245s`) + `ssl.SSLContext.wrap_socket` (`0.634s`) making live HTTPS requests to `https://api.telegram.org`.
- **Why only `tests/test_notify_telegram.py` leaked and why shuffles varied:** `tests/test_notify_core.py`, `tests/test_notify_cli.py`, and `tests/test_notify_groups.py` (`tests/test_notify_groups.py::_per_test_aw_home`) all isolate `AW_HOME` per test; only `tests/test_notify_telegram.py` omits `AW_HOME` isolation while calling `agent_workflows/notify/config.py::save_user_config` in six functions (`test_receiver_lock_and_takeover`, `test_receiver_409_conflict_stops_loop`, `test_receiver_start_of_run_drain`, `test_no_telegram_starts_no_thread`, `test_webhook_refusal`, and `test_end_to_end_scripted_run`). Five of those write `telegram.enabled = True`; `test_no_telegram_starts_no_thread` writes `{}`. Depending on random test order within `tests/test_notify_telegram.py` and which worker runs it, `notify.json` either remained enabled on that worker's `_AW_TEST_SANDBOX` for every subsequent runner test or was overwritten with `{}`. None of the five enabled-Telegram tests are marked `@pytest.mark.core`, which is why bare `python3 -m pytest` never reproduced the spike.
- **Notification file layout under `AW_HOME`:** All `agent_workflows/notify/` persistent state lives in `<AW_HOME>/notify.json` (plus `.notify.json.tmp.*` staging files from `agent_workflows/notify/config.py::save_user_config`) and `<AW_HOME>/notify/` (`registry.json`, `registry.lock`, `sent.jsonl`, `telegram-*.offset`, `telegram-*.lock`, `telegram-*.lock.sidecar`, `listen.jsonl`). Cleaning only those paths in `conftest.py::_restore_home_sandbox` avoids disturbing `_AW_TEST_SUITE_LOCK_DIR` (`suite-locks`) or class/module-scoped fixtures that use `_AW_TEST_SANDBOX/config` or `_AW_TEST_SANDBOX/projects`.
- **Allowlist and Wave 7 coordination:** `tests/slow_allowlist.txt` uses tab-separated `<node_id>\t<reason>` lines consumed by `conftest.py::pytest_collection_modifyitems` and `conftest.py::pytest_terminal_summary`. Set `testeff6` Order 07 (`50kiw-pah77`) added 130 entries (mostly runner tests across the spiked modules) across five shuffles to silence `SLOW TESTS REPORT`. Wave 7 (`46fuz-mey44` / Set `testeff7`, Order 07 `57vex-wix23`) also re-derives `tests/slow_allowlist.txt` on combined HEAD; pruning live sub-2.0s entries here coordinates safely in either execution order without adding a blocking cross-Set dependency.
- **Behavioral tests only:** Per `AGENTS.md` and `GEMINI.md`, new tests in `tests/test_aw_home_sandbox_isolation.py` must assert on real runtime outputs, files, and side effects, never source inspection (`inspect`, `ast`, regex, or line counting).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Performance / QA | `tests/test_notify_telegram.py` omits per-test `AW_HOME` isolation and writes enabled Telegram configs via `agent_workflows/notify/config.py::save_user_config` directly into the worker's shared `_AW_TEST_SANDBOX/notify.json`, causing every later runner test on that `pytest-xdist` worker to make 7+ live HTTPS calls to `https://api.telegram.org` (+2.0s to +4.0s per test, roughly 100s to 150s per thorough run). |
| F-02 | High | Low | Security / Isolation | Leaving `<AW_HOME>/notify.json` enabled after `monkeypatch` removes `AW_NOTIFY_TELEGRAM_BASE_URL` causes offline test runs to transmit repeated live HTTPS requests with fake bot tokens to `https://api.telegram.org`. |
| F-03 | Medium | Low | QA | `conftest.py::_restore_home_sandbox` removes `XDG_CONFIG_HOME` and `XDG_DATA_HOME` after each test but never cleans `<_AW_TEST_SANDBOX>/notify.json`, `<_AW_TEST_SANDBOX>/notify/`, `AW_NOTIFY_*` environment variables, or a loaded `agent_workflows/notify/telegram.py::_CURRENT_RECEIVER`, leaving the entire test suite exposed to cross-test notification leaks. |
| F-04 | Medium | Low | Performance / QA | Set `testeff6` Order 07 (`50kiw-pah77`) had to add roughly 100+ temporary runner entries to `tests/slow_allowlist.txt` to absorb the intermittent spikes across shuffles; once F-01 through F-03 are fixed, those temporary sub-2.0s entries must be pruned. |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    T["tests/test_notify_telegram.py (6 save_user_config tests)"] --> Iso["E-01: autouse _per_test_aw_home fixture isolates AW_HOME to tmp_path/aw_home and stops _CURRENT_RECEIVER"]
    Conf["E-02: conftest.py scrubs all 8 AW_NOTIFY_* env vars and _restore_home_sandbox removes _AW_TEST_SANDBOX/notify.json, .notify.json.tmp.*, and notify/"] --> Keep{"suite-locks and config/projects intact?"}
    Keep -- "Yes" --> Reg["E-03: tests/test_aw_home_sandbox_isolation.py verifies zero notify.json/env leak and zero non-loopback HTTPS calls"]
    Keep -- "No" --> FixConf["Preserve suite-locks (0o700) and non-notify sandbox directories"]
    FixConf --> Conf
    Iso --> Reg
    Reg --> Shuf["E-04: Run 2 randomized make test-all shuffles, prune sub-2.0s entries in tests/slow_allowlist.txt, verify 0 unlisted slow tests and core/repo gates"]
```

1. **`tests/test_notify_telegram.py` (Remediation Risk: Low):** Add an autouse `_per_test_aw_home` fixture isolating `AW_HOME` to `tmp_path / "aw_home"` and stopping/clearing `agent_workflows/notify/telegram.py::_CURRENT_RECEIVER` in teardown, matching `tests/test_notify_groups.py::_per_test_aw_home`.
2. **`conftest.py` (Remediation Risk: Low):** Scrub all eight `_NOTIFY_ENV_KEYS` (`AW_NOTIFY_WEBHOOK_URL`, `AW_NOTIFY_COMMAND`, `AW_NOTIFY_TELEGRAM_BASE_URL`, `AW_NOTIFY_TELEGRAM_POLL_TIMEOUT`, `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, `AW_NOTIFY_TELEGRAM_MODE`) at session import and in `conftest.py::_restore_home_sandbox`; in `_restore_home_sandbox` teardown, stop/clear any loaded `agent_workflows/notify/telegram.py::_CURRENT_RECEIVER` and remove `<_AW_TEST_SANDBOX>/notify.json`, `<_AW_TEST_SANDBOX>/.notify.json.tmp.*`, and `<_AW_TEST_SANDBOX>/notify/` while preserving `_AW_TEST_SUITE_LOCK_DIR` (`0o700`), `config/`, and `projects/`.
3. **`tests/test_aw_home_sandbox_isolation.py` (Remediation Risk: Low):** Add deterministic behavioral regression tests verifying both `conftest.py::_restore_home_sandbox` notification cleanup (including all eight `AW_NOTIFY_*` variables and `suite-locks` preservation) and sequential execution of `tests/test_notify_telegram.py::test_end_to_end_scripted_run` followed by `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy` with zero `notify.json` persistence and zero outbound non-loopback HTTPS requests (including `api.telegram.org`).
4. **`tests/slow_allowlist.txt` (Remediation Risk: Low):** Measure two randomized `make test-all` shuffles after `E-01` through `E-03`, prune temporary sub-2.0s runner entries from `tests/slow_allowlist.txt`, verify `--collect-only` hygiene, and confirm `0 unlisted slow tests` on a post-prune `make test-all` run alongside bare `python3 -m pytest`, `mypy`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent --verbose`.

## Deferred / out of scope (with reason)

- Remaining non-spike thorough-suite speedups across the top-10 slowest test files toward the 120s ceiling: owned by Wave 7 backlog item `46fuz-mey44` and pending Set `testeff7` (`42tus-fij77`, Orders 01 through 07).
  - Carrier: 42tus-fij77
- Pre-existing unrelated test failure on `main` observed during authoring (`tests/test_run_index_cli_and_coverage.py::test_tracked_34yef_mak44_tables_labeled_tracked_alongside_local_runs` failing with `sqlite3.OperationalError: table changed_paths already exists`): belongs to Set `execrecord` (`54muw-kan51` / `87fux-now67`), unrelated to `AW_HOME` notification leakage or `pytest-xdist` runner slowdowns.
  - Carrier: 87fux-now67

## Scope check

- Over-scope: none. Declared `scope_paths` contain only four concrete files: `conftest.py`, `tests/test_notify_telegram.py`, `tests/test_aw_home_sandbox_isolation.py`, and `tests/slow_allowlist.txt`. Production notification behavior in `agent_workflows/notify/` is unchanged.
- Under-scope: none. Covers the proven root cause in `tests/test_notify_telegram.py`, defense-in-depth worker-sandbox hardening in `conftest.py`, behavioral regression tests in `tests/test_aw_home_sandbox_isolation.py`, multi-shuffle verification across all cited runner modules, and pruning of temporary runner entries in `tests/slow_allowlist.txt`.

## Required tests / validation

- `python3 -m pytest -m "" tests/test_notify_telegram.py` (all collected items passing under per-test `AW_HOME` isolation, re-derived at execution time; 15 items at authoring).
- `python3 -m pytest -m "" tests/test_aw_home_sandbox_isolation.py` (new behavioral regression tests passing, confirming zero `notify.json` leak, zero leak across all eight `AW_NOTIFY_*` variables, `suite-locks` preservation, and zero outbound non-loopback `api.telegram.org` calls).
- Targeted regression suites for `conftest.py` sandbox and notification behavior: `python3 -m pytest -m "" tests/test_notify_core.py tests/test_notify_groups.py tests/test_notify_cli.py tests/test_home_isolation.py tests/test_suite_slot_lock.py`.
- Two post-fix randomized `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` shuffles confirming elimination of the +2.0s to +4.0s spikes across all seven cited runner modules and `tests/test_kiro_runipd.py`, followed by `tests/slow_allowlist.txt` `--collect-only` cross-check and a post-prune `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` run confirming `0 unlisted slow tests`.
- Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (core merge gate, `< 30.00s` on an unloaded `>= 12`-CPU host, pasting the `N passed` summary line), `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors/warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` `fails == 0`).

## Spec / documentation sync

N/A: isolates test-only `AW_HOME` notification state in `tests/test_notify_telegram.py` and `conftest.py`, adds behavioral regression tests, and prunes `tests/slow_allowlist.txt`; no Command-Line Interface (CLI) flags, runtime contracts, specifications, or user-facing documentation change.

## Open questions

No open questions. Empirical instrumentation and `cProfile` reproduction established the exact root cause (`tests/test_notify_telegram.py` leaking `<AW_HOME>/notify.json` into the shared worker sandbox and `conftest.py::_restore_home_sandbox` not clearing notification state), and no human design choice is required.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual output from `python3 -m pytest -m "" tests/test_notify_telegram.py` confirming 0 failures across all collected items (re-derived at execution time; 14 `def test_*` functions / 15 collected items at authoring as context only), plus `git diff tests/test_notify_telegram.py` confirming the autouse `_per_test_aw_home` fixture isolates `AW_HOME` to `tmp_path / "aw_home"`, stops/clears `_CURRENT_RECEIVER` on teardown, and deletes zero tests or assertions.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual output from `python3 -m pytest -m "" tests/test_notify_core.py tests/test_notify_groups.py tests/test_notify_cli.py tests/test_home_isolation.py tests/test_suite_slot_lock.py tests/test_cli_layout.py tests/test_doctor_companion_paths.py` confirming 0 failures, plus `git diff conftest.py` confirming all eight `_NOTIFY_ENV_KEYS` variables are scrubbed at import and around `yield`, `_CURRENT_RECEIVER` is stopped/cleared when already imported, `notify.json`, `.notify.json.tmp.*`, and `notify/` inside `_AW_TEST_SANDBOX` are removed, and `_AW_TEST_SUITE_LOCK_DIR` (`0o700`), `config/`, and `projects/` are preserved.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual output from `python3 -m pytest -m "" -v --durations=0 tests/test_aw_home_sandbox_isolation.py` confirming all behavioral regression tests pass (zero `notify.json` / `notify/` / eight-variable `AW_NOTIFY_*` leak across consecutive tests under root `conftest.py`, `suite-locks` `0o700` preserved, zero outbound non-loopback HTTPS requests when running `tests/test_notify_telegram.py::test_end_to_end_scripted_run` strictly before `tests/test_fixfirst_end_to_end.py::TestFixFirstEndToEnd.test_tool_identity_item_failure_agy`, and observed sequential duration recorded against the `2.29s` poisoned and `0.19s` clean baselines), plus confirmation that `tests/test_aw_home_sandbox_isolation.py` contains zero `inspect`, `ast`, regex, or line-count code-pinning checks.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual outputs on the final committed HEAD showing:
    1. Host CPU count and 1-minute load average plus per-file `>= 0.5s` call-duration sums across both post-fix randomized `PYTEST_ADDOPTS="--durations=0 --durations-min=0.5" make test-all` shuffles for all seven runner modules cited in `76zud-raf26` and `tests/test_kiro_runipd.py`, demonstrating elimination of the +2.0s to +4.0s intermittent spikes and recording overall wall times and pass/fail summaries honestly.
    2. Before and after entry counts for `tests/slow_allowlist.txt`, the `--collect-only` cross-check confirming 0 nonexistent node IDs, 0 duplicates, and 0 malformed tab lines, and the post-prune `make test-all` `SLOW TESTS REPORT` confirming `0 unlisted slow tests`.
    3. Bare `env -u AW_CORE_BUDGET_ENFORCE -u AW_TEST_TIER python3 -m pytest` (with CPU/load recorded and the `N passed` summary line, `< 30.00s` on an unloaded `>= 12`-CPU host).
    4. `python3 -m mypy agent_workflows` (0 issues), `aw check --agent` (0 introduced errors or warnings), `aw attention --check` (exit 0), and `aw sanitize --agent --verbose` (exit 0, `outcome: "clean"`, `"leak-scan"` `fails == 0`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 45kas-kab59 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none.
2. Scope fence: declared `scope_paths` are `conftest.py`, `tests/test_notify_telegram.py`, `tests/test_aw_home_sandbox_isolation.py`, and `tests/slow_allowlist.txt`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize with `--scope-reason`, and acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs for every `V-*` item; never claim checks passed without running them and pasting their output.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your own modified paths through `aw commit 45kas-kab59 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 45kas-kab59 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
