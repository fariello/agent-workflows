---
id: 96foc-sed46
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/96foc-sed46.jsonl; use `aw show 96foc-sed46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Telegram env resolution, secret warning leak, offset None write, and lock release

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix five verified bugs in `agent_workflows/notify/{config,telegram,cli}.py` (`BUG-43`, `BUG-44`, `BUG-45`, `BUG-46`, `BUG-47` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    CFG["notify/config.effective_channels"] --> TG["Honor AW_NOTIFY_TELEGRAM_TOKEN (matching status/disable)"]
    CFG --> RED["Redact raw AW_NOTIFY_WEBHOOK_URL in warning"]
    CLI["notify/cli run_test / run_setup_telegram"] --> OFF["Guard offset is not None before save_offset"]
    CLI --> STOP["Stop receiver with timeout >= poll_timeout_cap + margin"]
    CALL["notify/telegram._call"] --> NULL["Guard isinstance(params_obj, dict) for HTTP 200 parameters: null"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Notify config resolution and secret redaction

- [ ] E-01 Fix `BUG-43` and `BUG-44` in `agent_workflows/notify/config.py::effective_channels`: add `AW_NOTIFY_TELEGRAM_TOKEN` handling (reading optional `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, `AW_NOTIFY_TELEGRAM_MODE` and honoring `notify_policy`) so `effective_channels` matches `run_status` and `run_disable`, and stop interpolating the raw `AW_NOTIFY_WEBHOOK_URL` value into the malformed-URL warning (use a generic message or `safe_url_summary` when a scheme is present).
  - Depends on: none
  - Expected outcome: Env-configured Telegram resolves consistently across `status`, `disable`, `test`, `listen`, and `dispatch_checkpoint`; malformed secret URLs never leak to stderr.
  - Action receipt:
  - Execution state: pending

### Task group 2: Telegram offset, lock lifetime, and error handling

- [ ] E-02 Fix `BUG-45` in `agent_workflows/notify/cli.py` (`run_test`, `run_setup_telegram`) and `agent_workflows/notify/telegram.py::save_offset`: guard all call sites with `if offset is not None:` and reject `None` / non-int inside `save_offset` so `"None\n"` is never written.
  - Depends on: none
  - Expected outcome: Zero-update timeouts leave no offset file containing `"None\n"`.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Fix `BUG-46` and `BUG-47` in `agent_workflows/notify/cli.py::run_listen` and `agent_workflows/notify/telegram.py` (`TelegramReceiver.stop`, `TelegramChannel._call`): pass a stop timeout `>= poll_timeout_cap + margin` (matching `stop_receiver`'s 45s default), avoid releasing the `FileLock` sidecar while `self._thread.is_alive()` is still `True`, and check `isinstance(params_obj, dict)` in `TelegramChannel._call` for HTTP 200 error bodies with `"parameters": null`.
  - Depends on: none
  - Expected outcome: Shutdown never releases the bot lock while the poller thread is alive, and `"parameters": null` raises `TelegramError` instead of `AttributeError`.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-04 Add behavioral regression tests in `tests/test_notify_bugs_bugaudit2.py` covering `BUG-43` through `BUG-47`.
  - Depends on: E-01, E-02, E-03
  - Expected outcome: New test file, existing `tests/test_notify_*.py`, and `mypy` pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/notify/webhook.py::safe_url_summary` and `core.py::_redact_secrets` establish the notify redaction contract.
- `TelegramChannel._call`'s `HTTPError` branch already checks `isinstance(params_obj, dict)`.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-43 | High | Low (functionality) | Correctness, CLI contract | `notify/config.py::effective_channels` (220-298) vs `notify/cli.py` (119, 270) | Omits `AW_NOTIFY_TELEGRAM_TOKEN` while `status` and `disable` treat it as enabled. |
| BUG-44 | Medium | Low (security) | Security, secret redaction | `notify/config.py::effective_channels` (239-243) | Leaks raw secret `AW_NOTIFY_WEBHOOK_URL` in malformed-URL warning. |
| BUG-45 | Medium | Low (functionality) | Correctness, state integrity | `notify/cli.py` (493, 753, 869); `notify/telegram.py::save_offset` (128-139) | Persists literal `"None\n"` when no updates arrive. |
| BUG-46 | Medium | Low (functionality) | Concurrency, lock correctness | `notify/cli.py::run_listen` (1157); `notify/telegram.py::TelegramReceiver.stop` (779-785) | Stops with 10s timeout (< 25s poll cap) and releases lock while thread is still alive. |
| BUG-47 | Medium | Low (functionality) | Reliability, error handling | `notify/telegram.py::TelegramChannel._call` (277-281) | Raises `AttributeError` on HTTP 200 JSON with `"parameters": null`. |

## Proposed changes (ordered, validatable)

1. Add `AW_NOTIFY_TELEGRAM_TOKEN` handling and redact malformed webhook warning in `notify/config.py` (E-01).
2. Guard `save_offset` against `None` in `notify/cli.py` and `notify/telegram.py` (E-02).
3. Align receiver stop timeout / lock release and guard `parameters: null` in `notify/telegram.py` (E-03).
4. Add `tests/test_notify_bugs_bugaudit2.py` (E-04).

## Deferred / out of scope (with reason)

- Lower-severity notify observations (`health()` URL redaction, `ensure_receiver` calling `start()` after auth failure, `poll_timeout_cap > 40s`) are recorded as `NOTE-02` in `.aw/workflow-artifacts/assess-bugs/20261231-183550/findings.csv`.

## Scope check

- Over-scope: none.
- Under-scope: confirm `effective_channels` respects `notify_policy = "forbid"` / `"terse-only"` for env Telegram configuration.

## Required tests / validation

- `python3 -m pytest tests/test_notify_bugs_bugaudit2.py tests/test_notify_cli.py tests/test_notify_core.py`
- `python3 -m mypy agent_workflows/notify/config.py agent_workflows/notify/telegram.py agent_workflows/notify/cli.py`

## Spec / documentation sync

- N/A with reason: aligns `notify/` behavior with its existing env-config, redaction, and lock-safety contracts.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing env-only Telegram resolves in `effective_channels()` honoring `notify_policy`, and malformed webhook URL warnings omit secret tokens.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing `run_test` / `run_setup_telegram` with zero updates never write `"None\n"` to `telegram-<bot_id>.offset`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output showing lock is not released while receiver thread stays alive and HTTP 200 `"parameters": null` raises `TelegramError`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/notify/config.py`, `agent_workflows/notify/telegram.py`, `agent_workflows/notify/cli.py`, and `tests/test_notify_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 96foc-sed46 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 96foc-sed46 --actor <agent/model> --message "<summary>" --apply`.
