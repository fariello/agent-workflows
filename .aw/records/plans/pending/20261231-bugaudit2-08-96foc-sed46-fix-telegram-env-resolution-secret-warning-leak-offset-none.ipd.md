---
id: 96foc-sed46
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/96foc-sed46.jsonl; use `aw show 96foc-sed46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Telegram env resolution, secret warning leak, offset None write, and lock release

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make Telegram notifications use the operator's configuration consistently. Keep credentials out of warnings. Save only valid update positions. Prevent concurrent polling for the same bot. Report Telegram errors even when a response lacks retry information.

The bug assessment `20261231-183550` assigned these five repairs (`BUG-43` through `BUG-47`) in `agent_workflows/notify/` to this child plan of audit coordinator `84hic-huh62`. Round 2 unbundled each defect into its own execution item (`E-01` through `E-05`, with regression verification in `E-06`) so this single 6-item, 5-path plan is directly executable after human approval while preserving `blocks_release: next` and the deferred `NOTE-02` carrier.

```mermaid
classDiagram
    class config {
        effective_channels()
        read_notify_policy()
    }
    class cli {
        run_status()
        run_disable()
        run_test()
        run_setup_telegram()
        run_listen()
    }
    class core {
        dispatch_checkpoint()
    }
    class TelegramReceiver {
        drain_startup()
        start()
        stop()
    }
    class TelegramChannel {
        receive()
        verify()
        _call()
    }
    cli --> config : resolves settings
    core --> config : checks policy
    cli --> TelegramReceiver : starts listener
    TelegramReceiver --> TelegramChannel : polls
```

```mermaid
flowchart TD
    A["Request shutdown"] --> B["Signal the receiver and wait within the deadline"]
    B --> C{"Has the polling thread exited?"}
    C -->|No| D["Keep the lock and owner record"]
    D --> E["Finish cleanup after thread exit"]
    C -->|Yes| E
    E --> F["Remove this owner's record and release its lock once"]
    F --> G["Allow another receiver to take over"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Notify config resolution and secret redaction

- [ ] E-01 Unify Telegram environment, saved user configuration and project policy resolution (BUG-43). Share Telegram source selection between `agent_workflows/notify/config.py::effective_channels`, `agent_workflows/notify/cli.py::run_status` and `agent_workflows/notify/cli.py::run_disable`, and stop `agent_workflows/notify/telegram.py::TelegramChannel.__init__` from re-reading `AW_NOTIFY_TELEGRAM_*` field by field over resolved settings. Apply the precedence, numeric bot ID (`^[1-9][0-9]*$`) and policy rules in `### Configuration and policy` below, and update `docs/notifications.md#Telegram Setup` and the privacy, status and disable guidance.
  - Depends on: none
  - Expected outcome: Status reports source, configured state, mode and policy separately. Test, listen and dispatch use the same permitted settings. Disable explains how to remove an environment override without changing the user file, and a blank token does not block disabling a saved channel.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Stop webhook warning secret leaks in `agent_workflows/notify/config.py::effective_channels` (BUG-44). Emit a fixed `UserWarning` naming `AW_NOTIFY_WEBHOOK_URL` and stating that the empty or malformed override was ignored. Never format or include any part of the environment variable value.
  - Depends on: none
  - Expected outcome: No warning or stderr message reveals any secret fragment from `AW_NOTIFY_WEBHOOK_URL`, while saved channels and valid overrides keep working.
  - Action receipt:
  - Execution state: pending

### Task group 2: Telegram offset, lock lifetime, and error handling

- [ ] E-03 Guard all three optional update positions in `agent_workflows/notify/cli.py::run_test` and `agent_workflows/notify/cli.py::run_setup_telegram` (BUG-45). Save only when the offset is present (`is not None`). In `agent_workflows/notify/telegram.py::save_offset`, reject non-integers (including `bool` and `None`) before creating directories or temporary files. Preserve the existing atomic replacement and the processing order for consumed updates.
  - Depends on: none
  - Expected outcome: A first poll without updates creates no offset file. A previous integer remains valid. Zero is valid. A failed pairing or verification never saves a new channel configuration.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Coordinate Telegram receiver shutdown and lock ownership (BUG-46). Use the receiver's 45-second stop budget in `agent_workflows/notify/cli.py::run_listen`, restore signal handlers in an inner `finally` block even on error, and return exit 1 with a safe diagnostic when `receiver.is_alive()` remains true after stopping. Coordinate `TelegramReceiver.stop`, `_run`, `_release_lock` (synchronized and idempotent, guarded so cleanup runs only after poller exit or when never started, never removing a successor's owner sidecar) and `stop_receiver` (releasing `_RECEIVER_LOCK` before joining the thread and clearing `_CURRENT_RECEIVER` only after thread exit) in `agent_workflows/notify/telegram.py` as specified in `### Receiver ownership` below. Update `docs/notifications.md` listen and shutdown retry guidance.
  - Depends on: none
  - Expected outcome: A timed wait cannot transfer ownership while the poller lives. Cleanup completes automatically on thread exit without deadlocking or removing a successor's record. Clean signal stops return 0; incomplete foreground stops return 1.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Guard non-object `parameters` in HTTP 200 failure responses in `agent_workflows/notify/telegram.py::TelegramChannel._call` (BUG-47). Check `isinstance(params_obj, dict)` before reading `retry_after` and safely parse integer delays (excluding booleans, yielding `None` when absent, null or invalid). Preserve the error code, token-sanitized description, valid retry delay and HTTP error path.
  - Depends on: none
  - Expected outcome: A missing, null, list or non-object parameter block on an HTTP 200 failure raises `TelegramError` with `retry_after=None` instead of `AttributeError`. Successful responses and HTTP 429 handling remain unchanged.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-06 Add behavioral regression tests for BUG-43 through BUG-47 in `tests/test_notify_bugs_bugaudit2.py` (proposed) and run all commands under Required tests / validation. Use temporary user and project directories, synthetic credentials, the local fake Telegram service, a local HTTP 200 failure substitute, scripted input and controlled clocks.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: The new cases demonstrate the prior failures and preserve working behavior. The notification suites, type checks and core suite pass without contacting a live service.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- The implemented question-handling specification `21bis-mex58` requires user opt-in, terse defaults, sender verification, one receiver per bot and safe update handling (R10.2, R10.4 to R10.6 and R10.8).
- `agent_workflows/notify/core.py::_redact_secrets` uses `agent_workflows/notify/webhook.py::safe_url_summary` for known URLs. This does not protect a warning emitted earlier during configuration.
- `agent_workflows/notify/telegram.py::TelegramChannel.receive` defaults to a 25-second poll with a 40-second request timeout. `agent_workflows/notify/telegram.py::TelegramChannel._call` already checks the parameter type for HTTP errors.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-43 | High | Low (functionality) | CLI correctness | `agent_workflows/notify/config.py::effective_channels` | Status and disable recognize an environment token that channel selection ignores. |
| BUG-44 | Medium | Low (security) | Privacy | `agent_workflows/notify/config.py::effective_channels` | A warning includes the invalid webhook URL. |
| BUG-45 | Medium | Low (functionality) | State integrity | `agent_workflows/notify/telegram.py::save_offset` | Setup and test can save the text `None` when no update has arrived. |
| BUG-46 | Medium | Low (functionality) | Concurrency | `agent_workflows/notify/telegram.py::TelegramReceiver.stop` | The listener waits only 10 seconds. Stop releases ownership even if the thread remains active. |
| BUG-47 | Medium | Low (functionality) | Reliability | `agent_workflows/notify/telegram.py::TelegramChannel._call` | A null parameter block on an HTTP 200 failure causes `AttributeError`. |

## Proposed changes (ordered, validatable)

1. Unify Telegram configuration, policy ceiling and operator guide updates (E-01).
2. Replace the malformed webhook warning with a fixed secret-free warning (E-02).
3. Validate update positions at the command and offset-storage boundaries (E-03).
4. Preserve receiver lock/owner lifetime across shutdown and update listen guidance (E-04).
5. Guard non-object `parameters` on HTTP 200 Telegram failures (E-05).
6. Add behavioral regressions for all five fixes and run the notification, static and core checks (E-06).

### Configuration and policy

Treat a trimmed, nonempty `AW_NOTIFY_TELEGRAM_TOKEN` as the environment override. A blank or absent token leaves saved enablement in force. With an override, read `AW_NOTIFY_TELEGRAM_USER_ID` and `AW_NOTIFY_TELEGRAM_CHAT_ID` as a pair. Validate the numeric bot ID before deriving lock and offset paths. Compare numeric bot IDs, never fallback names. Use saved IDs only for the same bot when neither ID is supplied. Do not mix partial identities or inherit full mode across a change of bot or recipient. Require positive numeric private-chat and user IDs before activating the environment channel. For incomplete settings, identify the missing configuration without values and do not send or poll. Keep interactive pairing available.

Use explicit `AW_NOTIFY_TELEGRAM_MODE` with the override. Preserve a saved mode only for the same pairing when no mode is supplied. An invalid mode or a missing preference defaults to `terse`. Prevent a second environment lookup in `TelegramChannel` from undoing the resolved settings. Never persist runtime overrides through status, test, listen, disable or dispatch.

Apply the existing project ceiling after resolution. `forbid` and unreadable or invalid policy suppress delivery and receiver startup. `terse-only` excludes question text and buttons from dispatched messages. Project configuration cannot enable Telegram. Keep private sender and chat verification. Status distinguishes configured settings from the policy ceiling. A blank token must not block disabling a saved channel.

### Receiver ownership

The lock file enforces exclusive polling. The separate owner file records the holder's process ID. A timeout indicates only that the caller stopped waiting. Keep both resources and a reference to the receiver until the polling thread exits. In particular, `stop_receiver` must not discard a live receiver after a short wait. Use a single synchronized cleanup path after joining the poller. Arrange completion even after a timed return or independent worker failure. Prevent repeated cleanup from deleting a successor's owner file. A receiver that never started can release its own resources immediately.

Keep short explicit stop timeouts usable for callers. Avoid waiting for a thread while holding a mutex that the thread needs to exit. Restore signal handlers even on errors. Report an incomplete foreground shutdown with exit 1 and a safe diagnostic. Return 0 for a clean signal stop. Keep notification failures independent of the runner's result.

## Deferred / out of scope (with reason)

- The audit coordinator tracks three other observations under NOTE-02. Review the health report's webhook URL, startup after a failed authentication check and poll settings above the 40-second request timeout separately. They concern separate reporting, startup and timeout policies. The ownership fix must remain safe on those paths. Preserve the follow-up when the coordinator retires.
  - Carrier: 84hic-huh62

## Scope check

- Limit changes to the five repairs, their tests and operator guidance. Keep the existing command names, configuration format, sender checks and network policy.
- Do not change the question registry, enable channels through project settings, send real messages or use live credentials during validation.

## Required tests / validation

Run each regression against the original behavior and after its repair. Capture the failure and passing controls. Use a loopback service or a local response substitute. Use bounded waits and always stop receivers and restore signal handlers. Run the following checks on the combined changes.

- `python3 -m pytest -v tests/test_notify_bugs_bugaudit2.py`
- `python3 -m pytest tests/test_notify_cli.py tests/test_notify_core.py tests/test_notify_groups.py tests/test_notify_telegram.py`
- `python3 -m mypy agent_workflows/notify/config.py agent_workflows/notify/telegram.py agent_workflows/notify/cli.py`
- `python3 -m pytest`

## Spec / documentation sync

Update `docs/notifications.md#Telegram Setup` and the privacy, status, disable and listen guidance. Explain environment variables, paired IDs, mode precedence, the project ceiling, incomplete configuration and retry after a shutdown timeout. Distinguish the saved user file from temporary settings. Use no secret examples. Verify the documented commands with the existing parser test. The implementation must meet the existing notification specification without changing it.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Exercise environment-only, saved-only, disabled, blank, mixed, changed-bot, partial and malformed settings (including non-numeric bot IDs). Verify `run_status` output and `run_disable` exits and file effects (including blank token not blocking disable). Drive `run_test`, `run_listen` and `dispatch_checkpoint` against loopback. Check the recipient and accepted sender, reject an unpaired sender, and verify full, default and forced terse payloads. Check both malformed policy and `forbid`. Require no Telegram requests when forbidden or incomplete. Check that status and error output exclude tokens and identifiers for users and chats. Show the matching `docs/notifications.md` updates.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Capture warning text and standard error for an empty and a malformed `AW_NOTIFY_WEBHOOK_URL` containing synthetic secrets. Require the fixed warning naming `AW_NOTIFY_WEBHOOK_URL` without any secret fragment, preserved saved settings and a valid override control.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Use scripted time and empty polls for `run_test` and the first pairing wait in `run_setup_telegram`. Check exit 1, no new configuration and absent or unchanged offset contents. Complete pairing, then time out waiting for verification. Check that the consumed position survives. Call `save_offset` directly with invalid values (`None`, `True`, `"10"`, `1.5`) and check rejection without replacement or temporary files. Round-trip zero and a later integer with `read_offset`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Block a real receiver poll with events. Force a short join timeout through both `TelegramReceiver.stop` and `stop_receiver` (verifying no deadlock on `_RECEIVER_LOCK`). Confirm a second nonblocking lock fails and the holder record persists. Unblock polling, verify automatic cleanup and takeover, then repeat the old stop and verify the new holder survives. Cover startup refusal, independent worker exit and clean (exit 0) and timed-out (exit 1) `run_listen` results with signal restoration even on error. Show the matching `docs/notifications.md` shutdown guidance.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Feed `TelegramChannel._call` an HTTP 200 failure via a local HTTP response substitute with null, absent, list, boolean `retry_after` and valid integer `retry_after` parameters. Assert `TelegramError`, code, token-free description and expected `retry_after` (`None` for invalid/missing, integer for valid). Check a successful HTTP 200 result and the HTTP 429 error path.
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste actual output and exit codes for each listed command in Required tests / validation. Identify the cases that demonstrate each repair (`BUG-43` through `BUG-47`) and its controls. Explain skips. Require passing tests and zero type errors. Confirm the documentation matches the observed outcomes.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Six focused execution steps (one per bug plus regression verification, including 1-line, 3-line and 6-line fixes) all inside `agent_workflows/notify/` across five work paths with zero cross-plan file overlap.

1. No open questions remain. Obtain explicit human approval before execution (`aw ipd set approved 96foc-sed46 --by-human`). Follow `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` for the start receipt and validation gates. Record each action and validate it separately.
2. **Scope fence:** `agent_workflows/notify/config.py`, `agent_workflows/notify/telegram.py`, `agent_workflows/notify/cli.py`, `tests/test_notify_bugs_bugaudit2.py` (proposed) and `docs/notifications.md`. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Supply `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for each check. Never claim an unrun check passed.
4. **Path-scoped commits:** Use `aw commit 96foc-sed46 -- <paths>` only for your own changes. Never stage the whole tree. Never push.
5. **Lifecycle transition:** After all required checks pass, let the runner finalize in a managed lane. Otherwise run `aw ipd finalize 96foc-sed46 --actor <agent/model> --message "<summary>" --apply`.
