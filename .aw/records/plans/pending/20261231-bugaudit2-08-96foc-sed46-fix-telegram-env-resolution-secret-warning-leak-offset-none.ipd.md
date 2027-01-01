---
id: 96foc-sed46
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/96foc-sed46.jsonl; use `aw show 96foc-sed46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix Telegram env resolution, secret warning leak, offset None write, and lock release

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make Telegram notifications use the operator's configuration consistently. Keep credentials out of warnings. Save only valid update positions. Prevent concurrent polling for the same bot. Report Telegram errors even when a response lacks retry information.

The bug assessment `20261231-183550` assigned five repairs to this child of audit coordinator `84hic-huh62`. Split the work before execution. The actions below preserve the obligations and next-release gate for the replacement plans.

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

- [ ] E-01 Separate configuration and warning changes in the replacements. For BUG-43, share Telegram source selection between `agent_workflows/notify/config.py::effective_channels`, `agent_workflows/notify/cli.py::run_status` and `agent_workflows/notify/cli.py::run_disable`. Apply the precedence and policy rules below. For BUG-44, issue a fixed warning that names `AW_NOTIFY_WEBHOOK_URL` and explains that the invalid override was ignored. Never format its value.
  - Depends on: none
  - Expected outcome: Status reports source, configured state, mode and policy separately. Test, listen and dispatch use the same permitted settings. Disable explains how to remove an environment override without changing the user file. No warning reveals a secret.
  - Action receipt:
  - Execution state: pending

### Task group 2: Telegram offset, lock lifetime, and error handling

- [ ] E-02 Guard all three optional update positions in `agent_workflows/notify/cli.py::run_test` and `agent_workflows/notify/cli.py::run_setup_telegram` (BUG-45). Save only when the offset is present. In `agent_workflows/notify/telegram.py::save_offset` reject non-integers, including booleans, before touching files. Preserve the existing atomic replacement and the processing order for consumed updates.
  - Depends on: none
  - Expected outcome: A first poll without updates creates no offset file. A previous integer remains valid. Zero is valid. A failed pairing or verification never saves a new channel configuration.
  - Action receipt:
  - Execution state: pending

- [ ] E-03 Separate receiver shutdown from response parsing. For BUG-46, use the receiver's 45-second stop budget in `agent_workflows/notify/cli.py::run_listen`. Coordinate `TelegramReceiver.stop`, `_run`, `_release_lock` and `stop_receiver` in `agent_workflows/notify/telegram.py` as specified below. For BUG-47, check that `parameters` is a dictionary before reading `retry_after` from an HTTP 200 failure in `TelegramChannel._call`. Preserve the error code, sanitized description and valid retry delay.
  - Depends on: none
  - Expected outcome: A timed wait cannot transfer ownership while the poller lives. Cleanup still completes on exit. A missing, null or non-object parameter block yields `TelegramError` with no retry delay. Successful responses remain unchanged.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-04 Add separate behavioral cases for BUG-43 through BUG-47 in `tests/test_notify_bugs_bugaudit2.py` (proposed). Sequence edits to this shared module. Use temporary user and project directories, synthetic credentials, the local fake Telegram service, scripted input and controlled clocks. Verify the combined changes after all repairs.
  - Depends on: E-01, E-02, E-03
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

1. Resolve Telegram settings and protect malformed webhook warnings (E-01). Update the operator guide.
2. Validate positions at the command and storage boundaries (E-02).
3. Preserve ownership through shutdown and parse Telegram failures in separate children (E-03).
4. Verify each change and the combined behavior (E-04).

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
  - Required evidence: Exercise environment-only, saved-only, disabled, blank, mixed, changed-bot, partial and malformed settings. Verify `run_status` output and `run_disable` exits and file effects. Drive `run_test`, `run_listen` and `dispatch_checkpoint` against loopback. Check the recipient and accepted sender, reject an unpaired sender, and verify full, default and forced terse payloads. Check both malformed policy and `forbid`. Require no Telegram requests when forbidden or incomplete. Check that status and error output exclude tokens and identifiers for users and chats. Capture warning text and standard error for an invalid webhook containing synthetic secrets. Require the warning without any secret fragment, preserved saved settings and a valid override control.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Use scripted time and empty polls for `run_test` and the first pairing wait in `run_setup_telegram`. Check exit 1, no new configuration and absent or unchanged offset contents. Complete pairing, then time out waiting for verification. Check that the consumed position survives. Call `save_offset` with invalid values and check rejection without replacement or temporary files. Round-trip zero and a later integer with `read_offset`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Block a real receiver poll with events. Force a short join timeout through both stop paths. Confirm a second nonblocking lock fails and the holder record persists. Unblock polling, verify automatic cleanup and takeover, then repeat the old stop and verify the new holder survives. Cover startup refusal, independent worker exit and clean and timed-out `run_listen` results with signal restoration. Separately feed `TelegramChannel._call` an HTTP 200 failure with null, absent, list and valid retry parameters. Assert `TelegramError`, code, token-free description and retry delay. Use a local HTTP response substitute for the 200 failure. Check a successful result and the HTTP 429 error path.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual output and exit codes for each listed command. Identify the cases that demonstrate each repair and its controls. Explain skips. Require passing tests and zero type errors. Confirm the documentation matches the observed outcomes.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract for replacement plans:

1. Do not execute this combined plan. Resolve all open questions, review the replacements and obtain explicit human approval before execution. Follow `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md`.
2. **Scope fence:** Allocate `agent_workflows/notify/config.py`, `agent_workflows/notify/telegram.py`, `agent_workflows/notify/cli.py`, `tests/test_notify_bugs_bugaudit2.py` (proposed) and `docs/notifications.md` to the appropriate children. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Supply `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for each check. Never claim an unrun check passed.
4. **Path-scoped commits:** Use `aw commit <replacement-plan> -- <paths>` only for your own changes. Never push.
5. **Lifecycle transition:** After all checks pass, let the runner finalize in a managed lane. Otherwise run `aw ipd finalize <replacement-plan> --actor <agent/model> --message "<summary>" --apply`.
