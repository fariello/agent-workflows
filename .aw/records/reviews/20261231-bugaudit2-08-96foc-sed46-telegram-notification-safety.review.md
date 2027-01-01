---
subject: 96foc-sed46
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/96foc-sed46.jsonl; use aw show 96foc-sed46; agents read .aw/AGENT_QUICKSTART.md -->

# Plan review of Telegram configuration, privacy and receiver ownership

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal and diagrams | Listed modules and disconnected fixes. | Describe user outcomes and show the receiver shutdown branches and component relationships. | Make the point of ownership transfer clear. |
| Configuration | Mentioned optional settings and policy without precedence. | Specify the source of each setting and safe behavior for incomplete identities. | Avoid sending content to an unintended recipient. |
| Validation | Required aggregate results for unrelated actions. | Describe the command effects, files, errors, locks and positive controls to observe. | Make each obligation independently verifiable. |
| References and gate | Used incomplete paths and an assessment export. | Use package symbols, name the follow-up owner and specify the replacement lifecycle. | Keep evidence and future work traceable. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: All plan sections against the writing standard. Preserved the five defect assignments, four action and validation pairs, pending states and empty evidence. The offset is the next update position. The separate process ID file reports lock ownership. No editorial decisions remain open.

### Step T

- Checked: Four original scope paths, three task groups and the four proposed actions.
1. Yes. The operator sees different configuration, warnings and shutdown behavior.
2. Yes. The channel uses private credentials, sends content and accepts answers under a per-bot lock.
3. Yes. Five independent repairs span configuration, commands, persistent state, concurrency and transport errors.
4. Yes. The original paths missed the guide. The revision includes it.
5. Yes. A mistaken destination can disclose questions. Overlapping receivers can disrupt answer processing.

AW-TIER: complex

### Step R1

- Checked: Author lint was clean. Seven of 24 initial citations omitted the package path. All symbols resolve in the notification package. The assessment CSV is absent in this lane. The plan and coordinator identify the grouped observations, and the code independently establishes the relevant behavior. The proposed regression module does not yet exist.

The implemented question-handling specification `21bis-mex58` covers opt-in, privacy, verification, locking and update processing in R10.2 through R10.9. The earlier Telegram work `48jup-fez64` specifies a 45-second stop budget. The command plan `34cun-fux65` distinguishes configured mode from project policy. `docs/notifications.md#Telegram Setup` describes an environment token for setup but omits runtime resolution.

### Step R2

- Checked: Each action has a corresponding behavioral check. The dependency on all repairs for final verification remains. `agent_workflows/notify/cli.py::run_setup_telegram` (708, 753, 869) requires a successful pairing before the second verification wait. The last wait starts with a position already established by pairing. The revised check verifies that position survives. `tests/fake_telegram.py::FakeTelegramHandler` (143, 166) emits HTTP errors for scripted failures. A local response substitute must exercise a failure inside an HTTP 200 response.

### Step R3

- Checked: Secret-bearing URLs, environment tokens, user and chat identities, default terse delivery, project policy and lock ownership. The configuration must keep incomplete overrides from inheriting an unrelated destination. `agent_workflows/notify/telegram.py::TelegramChannel.verify` (623) checks both identifiers and a private chat. `agent_workflows/notify/core.py::dispatch_checkpoint` (565) can start a receiver before it builds a message. A policy test must check both polling and delivery. Use loopback and synthetic secrets only.

### Step R4

- Checked: Configured versus effective state, missing and malformed input, atomic writes, consumed updates, stop deadlines, cleanup after a timeout, takeover and error classification. `agent_workflows/notify/telegram.py::TelegramReceiver._run` (920) releases ownership itself. A join timeout cannot prove termination. `agent_workflows/notify/telegram.py::stop_receiver` (996) currently clears the global reference unconditionally. `agent_workflows/runner_shared.py::stop_active_samplers` (37546) unregisters stopped objects independently, so cleanup cannot rely solely on that registry. No migration, new service or graphical interface is needed.

Apply guiding principles 1 to 3 through direct fixes and operator guidance, 4 and 5 through evidence and persistent state, 6 to 8 through existing resolution and local test fixtures, 9 through focused actions, 10 through guarded transfer and retry, 11 and 16 through observable tests, 12 and 13 through clear choices and wording, 14 through consistent severity reporting and 15 through conservative failure behavior.

### Step R5

- Checked: Quality and testing reviewers need real lock contention, synthetic response controls and a bounded clock. New users need setup and recovery instructions. Power users need predictable override precedence and unchanged machine output fields. Engineering and architecture checks cover single ownership and shared resolution. The release owner needs evidence for all five repairs.

### Step R6

- Checked: E-01 combines Telegram configuration and webhook redaction. E-02 needs command and storage checks for one state invariant. E-03 combines thread ownership and HTTP decoding. E-04 aggregates five independent test surfaces. The small structural count hides separate deliverables.
- Split-Recommended: yes
- Proposed-Set: notifyguard
- Orchestrator-Scope: Preserve the five audit obligations, next-release gate and coordinator's completion checks. Retain the NOTE-02 follow-up. Keep implementation, operator guidance and combined tests in the children.
- Child-Plans:
  - 01 Fix BUG-44. Remove webhook values from warnings and test invalid, empty and valid overrides with a saved channel.
  - 02 Complete E-01 after 01. Fix BUG-43. Share source selection, protect identities, apply policy and verify status, disable, test, listen and dispatch. Document the configuration and confirm warning coverage.
  - 03 Own E-02. Fix BUG-45. Guard the three command writes, validate integer offsets and verify timeouts, atomic persistence and consumed positions.
  - 04 Fix BUG-47. Test HTTP 200 failures with malformed parameters, sanitized descriptions, valid retry delays and the HTTP error control.
  - 05 Complete E-03 after 04. Fix BUG-46. Coordinate receiver exit, bounded waits, lock transfer, owner records and foreground reporting. Update shutdown guidance and verify error handling with the receiver.
  - 06 Own E-04 after all repairs. Complete the regression module, verify the five behaviors together and run the notification suites, type checks and core suite.

Recovery case **split**. The recommendation is strong. Assign the four original actions once to children 02, 03, 05 and 06 respectively. Each owner must verify the contributions of its prerequisites. Sequence edits to shared source, test and guide files. The split step owns replacement, link transfer and retirement. Each replacement needs review and explicit human approval.

### Step R7

- Checked: Audit coordinator `84hic-huh62` assigns BUG-43 through BUG-47 to child 08 and retains NOTE-02 for triage. The sibling scopes require no prerequisite here. The new guide path belongs with the notification changes. Reconcile the coordinator's eighth tracking row, coverage, completion and dependency references with the new orchestrator during replacement. No source backlog or specification link needs transfer.

### Step S5

- Checked: Existing requirements settle the safety constraints. The choices below are reversible proposals for implementation review. No live pairing, human decision or approval to execute is part of this review.

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should mixed credentials work? | A nonblank environment token selects the bot. Reuse saved identities only for that bot. Require a complete pair and default a new pairing to terse. | Merge each field independently or inherit the saved full mode for a new recipient. | Specification `21bis-mex58` R10.2, R10.4 and R10.5 require opt-in and identity checks. `agent_workflows/notify/telegram.py::TelegramChannel.__init__` (200) currently falls back field by field. | yes |
| D-2 | How should a malformed URL be reported? | Name the variable and omit its value. | Format a summary of an untrusted URL. | `agent_workflows/notify/webhook.py::safe_url_summary` (26) retains the host. The warning needs no host. | yes |
| D-3 | What should happen if no update arrived? | Keep an absent position absent and accept integer zero. | Write a sentinel or test truthiness. | `agent_workflows/notify/telegram.py::TelegramChannel.receive` (553) returns the original cursor for an empty response. | yes |
| D-4 | When can the lock change hands? | After poller exit, with one cleanup owner and bounded caller waits. | Treat elapsed time as proof of termination. | Specification `21bis-mex58` R10.6 requires one poller. `agent_workflows/notify/telegram.py::TelegramChannel.receive` (551) allows 40 seconds. The earlier receiver plan `48jup-fez64` sets a 45-second wait. | yes |
| D-5 | How should independent repairs be planned? | Five repair plans and one combined verification plan. | Retain four aggregate items. | `.aw/system/workflows/plan-review/steps/r4-engineering.md#Executability: Right-sizing and conceptual density` requires a split for independent test surfaces. | yes |

### Step S6

- Checked: The guide path changed the scope and required a second pass. The four action IDs, their matching checks and the external dependency declaration remain intact.

### Pass 2

Rechecked the five paths, diagrams, earlier specification, security, receiver ownership, tests, verification feasibility, sibling responsibilities and questions. Confirmed that a fallback bot name cannot establish identity. The revised plan requires a numeric bot ID before selecting lock and offset paths. No additional scope or human decision is needed.

AW-REVIEW: DONE

### Step S7

- Checked: The plan corrects eight findings. One decomposition finding remains for replacement. The existing minor observations retain a carrier. No review finding requires human escalation. No implementation evidence has been entered.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Environment resolution | `agent_workflows/notify/cli.py::run_status` (119), `agent_workflows/notify/cli.py::run_disable` (275), `agent_workflows/notify/config.py::effective_channels` (220) | Editing only the resolver leaves blank token handling, source selection and mode inconsistent. | C:Medium, U:Medium, S:Medium, F:Medium, Overall:Medium | FIXED | Share source selection. Check all commands, policy limits, dispatch and saved state. |
| PR-002 | BLOCKER | UNDER-SCOPE | Recipient privacy | `agent_workflows/notify/telegram.py::TelegramChannel.__init__` (200), `agent_workflows/notify/telegram.py::TelegramChannel.verify` (623) | Independent fallback can pair an override with another bot's recipient or full-content preference. | C:Medium, U:Medium, S:Medium, F:Medium, Overall:Medium | FIXED | Bind saved identities to the same bot, require a complete pair and default new pairings to terse. |
| PR-003 | HIGH | IN-SCOPE | Warning privacy | `agent_workflows/notify/config.py::effective_channels` (242), `agent_workflows/notify/webhook.py::safe_url_summary` (26) | A URL summary can still echo sensitive text from a malformed host. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Use a fixed warning. Verify captured warnings and standard error with synthetic secrets. |
| PR-004 | MEDIUM | UNDER-SCOPE | Offset persistence | `agent_workflows/notify/cli.py::run_setup_telegram` (753, 869), `agent_workflows/notify/telegram.py::save_offset` (128) | Checking only for the text None misses lost positions, invalid writes and the second setup wait. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Check absent and previous positions, pairing and verification timeouts, zero and invalid direct inputs. |
| PR-005 | HIGH | IN-SCOPE | Receiver ownership | `agent_workflows/notify/telegram.py::TelegramReceiver.stop` (781), `agent_workflows/notify/telegram.py::TelegramReceiver._release_lock` (788), `agent_workflows/notify/telegram.py::stop_receiver` (996) | A longer wait cannot guarantee exit. Repeated cleanup can erase the next holder's record. | C:Medium, U:Low, S:Medium, F:Medium, Overall:Medium | FIXED | Retain ownership across timeouts. Verify eventual release, a competing lock, takeover and repeated stop. |
| PR-006 | MEDIUM | UNDER-SCOPE | Response handling | `agent_workflows/notify/telegram.py::TelegramChannel._call` (277, 294), `tests/fake_telegram.py::FakeTelegramHandler` (166) | The scripted HTTP 429 response bypasses the HTTP 200 failure path. Exception type alone misses lost error details. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Supply a controlled HTTP 200 body. Check code, redaction, retry delay and successful results. |
| PR-007 | MEDIUM | UNDER-SCOPE | Traceability | `.aw/records/plans/pending/20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md#Findings` (99), `.aw/records/plans/pending/20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md#Deferred / out of scope (with reason)` (132) | Seven citations failed and the assessment export alone cannot carry the remaining observations. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Use package symbols and assign follow-up to the existing audit coordinator. |
| PR-008 | MEDIUM | UNDER-SCOPE | Verification and guidance | `docs/notifications.md#Telegram Setup` (45), `.aw/records/plans/pending/20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md#Required tests / validation` (140) | The plan omitted guide changes, Telegram and group suites, core validation and full scope reconciliation. | C:Low, U:Low, S:Low, F:Low, Overall:Low | FIXED | Declare the guide, require the suites and strengthen the completion contract. |
| PR-009 | HIGH | IN-SCOPE | Decomposition | `.aw/records/plans/pending/20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md#Detailed Implementation Checklist (TODO)` (65, 79, 87) | Three actions bundle unrelated deliverables and independent tests. | C:Medium, U:Low, S:Low, F:Medium, Overall:Medium | REPLAN | Strong recommendation to split into the six children in Step R6 and retain the release gate. |


## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| Goal, Proposed changes, Approval and execution gate | Carried Round 1's "Do not execute this combined plan / Split the work before execution" directives. | Make the 6-item, 5-path plan directly executable after human approval (`aw ipd set approved 96foc-sed46 --by-human`) with path-scoped commits (`aw commit 96foc-sed46 -- <paths>`). | Unbundling `E-01` and `E-03` in place keeps all 5 `agent_workflows/notify/` fixes cohesive and sound under R6. |
| E-01..E-06 and V-01..V-06 | Bundled `BUG-43`+`BUG-44` inside `E-01` and `BUG-46`+`BUG-47` inside `E-03`. | Split in place into `E-01`/`V-01` (`BUG-43`), `E-02`/`V-02` (`BUG-44`), `E-03`/`V-03` (`BUG-45`), `E-04`/`V-04` (`BUG-46`), `E-05`/`V-05` (`BUG-47`), and `E-06`/`V-06` (regression tests + combined checks). | Give each defect its own dedicated action and validation item without over-splitting into 7 plans. |
| E-01, E-04, E-05 | Omitted explicit `_RECEIVER_LOCK` deadlock avoidance, inner `finally` signal restoration in `run_listen`, numeric bot-ID regex guard, and boolean exclusion on `retry_after`. | Require numeric positive bot IDs, `_RECEIVER_LOCK` release before `join`, idempotent synchronized `_release_lock`, inner `finally` signal restoration in `run_listen`, and boolean/invalid `retry_after` exclusion in `TelegramChannel._call`. | Close concrete concurrency, parsing, and signal-restoration edge cases. |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|

### Step P

- Checked: Full plan body, Mermaid diagrams, citations, and all six `E-*`/`V-*` pairs against `.aw/system/workflows/technical-writing/technical-writing.md` (including requirement 12). Preserved front matter, H2 order, pending states, blank receipts/evidence, and the deferred `NOTE-02` carrier. No editorial ambiguity remains.

### Step T

- Checked: Plan body, `aw show 96foc-sed46 --history`, and declared `scope_paths` (5 work paths).
1. Yes. Changes Telegram environment-override resolution, `aw notify status`/`disable`/`listen` behavior, webhook warning wording, and `docs/notifications.md#Telegram Setup`.
2. Yes. Handles bot tokens, webhook URLs, user/chat sender verification, and per-bot exclusive receiver lock ownership.
3. No. Five tightly related bugs all inside one subpackage (`agent_workflows/notify/`) plus one doc and one test file (5 work paths, 6 E-items after unbundling, three of which are 1-6 lines each).
4. Yes. `scope_paths` declares all 5 work paths (`agent_workflows/notify/config.py`, `agent_workflows/notify/telegram.py`, `agent_workflows/notify/cli.py`, `tests/test_notify_bugs_bugaudit2.py`, `docs/notifications.md`).
5. Yes. A mistake could leak webhook secrets, send questions to a mismatched bot/recipient, corrupt offset state, or drop the exclusive receiver lock while polling continues.

AW-TIER: complex

### Step R1

- Checked: Ran `aw check citations` (0 unresolved) and statically verified every cited symbol and test: `agent_workflows/notify/config.py::effective_channels` (L220, webhook leak at L240); `agent_workflows/notify/cli.py::run_status` (L97), `run_disable` (L242, blank-env check at L275), `run_test` (`save_offset` at L493), `run_setup_telegram` (`save_offset` at L753, L869), `run_listen` (L1056, `timeout=10.0` at L1157); `agent_workflows/notify/telegram.py::_get_bot_id` (L99), `save_offset` (L128), `TelegramChannel.__init__` (L190), `TelegramChannel._call` (L246, HTTP 200 `parameters` crash at L278), `TelegramReceiver.stop` (L781), `TelegramReceiver._release_lock` (L788), `TelegramReceiver._run` (L795, `finally` at L908), `stop_receiver` (L996, holds `_RECEIVER_LOCK` across `stop` at L1000); `docs/notifications.md#Telegram Setup`; and `tests/test_notify_{cli,core,groups,telegram}.py`. Verified no existing test depends on `TelegramChannel.__init__` field-by-field `AW_NOTIFY_TELEGRAM_*` fallback. Found bounded precision gaps recorded as PR-201..PR-203.

### Step R2

- Checked: E/V 1:1 bijection (`E-01`..`E-06` to `V-01`..`V-06`), `highest_e_allocated` synced via `aw ipd sync --apply`, `scope_paths` (5 work paths), `item_dependencies` (`none`), `blocks_release: next`, durable carrier `Carrier: 84hic-huh62` on deferred `NOTE-02`, execution contract in gate, runtime-demonstration reachability, and `aw ipd lint --phase review-finalize --agent` (exit 0, conforming, 0 errors, 0 warnings, 1 info advisory `IPD-Z603` at 6 E-items).

### Step R3

- Checked: Secret-free fixed warning on `AW_NOTIFY_WEBHOOK_URL`, strict numeric positive bot ID validation before deriving offset/lock paths, bot-bound recipient identity pairing and terse default for new pairings (`21bis-mex58` R10.2..R10.8), project policy ceiling (`forbid` / unreadable policy blocking both polling and delivery), and single-owner exclusive receiver lock retention across join timeouts.

### Step R4

- Checked: Shared Telegram source selection across `effective_channels`, `run_status`, and `run_disable`; atomic offset writes with pre-write integer validation; deadlock-free `_RECEIVER_LOCK` handoff and idempotent `_release_lock`; inner `finally` signal restoration and exit-1 reporting on incomplete `run_listen` shutdown; safe HTTP 200 `parameters` parsing; and `docs/notifications.md` sync. Right-sizing check: **6 focused E-items across 5 work paths** in one cohesive subpackage (`agent_workflows/notify/`), well below the 8-item / 8-path thresholds, with three 1-to-6-line fixes.

### Step R5

- Checked: Evaluated across all eight personas (QA/QC, Testing and regression, UI/UX, Architect, Software engineer, Power user, Novice, Stakeholder). Each of the five defects has an isolated action and observable behavioral verification; Architect and Software engineer caught the `_RECEIVER_LOCK` join-deadlock trap, inner `finally` signal restoration, and `retry_after` boolean edge case (PR-202, PR-203); Operator and Novice get consistent `status`/`disable`/`listen` behavior and updated `docs/notifications.md`; Stakeholder retains `blocks_release: next` and `NOTE-02` follow-up.

### Step R6

- Checked: Compared (A) keeping the submitted 4-item plan (bundled `BUG-43`+`BUG-44` in `E-01` and `BUG-46`+`BUG-47` in `E-03` and carried Round 1's "Do not execute" text), (B) unbundling in place into **6 focused `E-*` items across 5 work paths** all inside `agent_workflows/notify/` (`E-01` BUG-43, `E-02` BUG-44 [1 line], `E-03` BUG-45 [~6 lines], `E-04` BUG-46, `E-05` BUG-47 [3 lines], `E-06` regression tests + combined validation), and (C) Round 1's 6-child split `notifyguard` (7 plans serializing on the exact same 3 files, including standalone plans for a 1-line warning, a 3-line dict guard, a 6-line offset guard, and a test-only child).
- Split-Recommended: no
- Bounded in-place repair (Option B: 6 focused E-items across 5 work paths in a single cohesive subpackage, zero cross-plan file overlap, exit-0 lint with info-only `IPD-Z603` advisory) keeps the plan clear, self-contained, and directly executable by a modest executor without artificial serial splitting.

### Step R7

- Checked: Cross-checked audit coordinator `84hic-huh62` (Order 00, `reviewed`, assigns `BUG-43`..`BUG-47` to `96foc-sed46` in `E-08`/`V-08`). Zero declared file overlap with any sibling child plan in `bugaudit2`. Noted that `96foc-sed46` names `Carrier: 84hic-huh62` for deferred `NOTE-02` while `84hic-huh62` currently names `Carrier: 96foc-sed46`; this passes `96foc-sed46`'s finalize gate while `84hic-huh62` remains pending, and as `84hic-huh62` already records, a dedicated live follow-up record must be filed for `NOTE-02` before `84hic-huh62` retires.

### Step S5

- Checked: No open human decisions, no disguised prose preconditions (`IPD-Q502`), and no `attended: required` live interaction needed. All three findings (PR-201..PR-203) were fixed in place. Recorded one reversible evidence-based decision (`D-1`).

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | Should `96foc-sed46` be repaired in place or split into child plans? | Unbundle `E-01` and `E-03` in place into 6 focused E-items (`E-01`..`E-06`) across 5 work paths in `agent_workflows/notify/` and clear for human approval (`Split-Recommended: no`). | Keep Round 1's 6-child split `notifyguard` (7 serial plans touching the same 3 files, including 1-to-6-line fixes and a test-only child). | `.aw/system/workflows/plan-review/steps/r6-decomposition.md#Shared grouping rule` ("Keep a sound plan executable when bounded in-place edits suffice, including splitting or merging `E-*` items"). | yes |

### Step S6

- Checked: Adding `E-05`/`V-05` and `E-06`/`V-06` and restoring an executable Gate contract triggered a second pass per `steps/s6-rereview.md`.

### Pass 2

Rechecked all six `E-*`/`V-*` items, `highest_e_allocated` (`06` via `aw ipd sync --apply`), citations, technical writing standard compliance, security invariants, execution contract, and `aw ipd lint --phase review-finalize --agent`. Confirmed zero stale Round-1 "Do not execute / split" directives remain and no new finding, scope change, or open question arose.

AW-REVIEW: DONE

### Step S7

- Checked: PR-201, PR-202, and PR-203 are all `FIXED` in place; zero `OPEN`, `DEFERRED`, or `REPLAN` findings remain. Verified `aw ipd lint --phase review-finalize --agent` (exit 0, 0 errors, 0 warnings, 1 info advisory `IPD-Z603`) and `aw check citations` (0 unresolved) pass cleanly before recording the Round 2 gate review event (`APPROVE WITH REVISIONS APPLIED`, `go-pending-approval`, `complex`) and transitioning status to `reviewed`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-201 | HIGH | IN-SCOPE | R4/R6 Right-sizing and stale rejection directives | `.aw/records/plans/pending/20261231-bugaudit2-08-96foc-sed46-fix-telegram-env-resolution-secret-warning-leak-offset-none.ipd.md#Detailed Implementation Checklist (TODO)` (65, 79, 87) | `E-01` bundled `BUG-43`+`BUG-44`, `E-03` bundled `BUG-46`+`BUG-47`, and Goal/Gate carried Round 1's "Do not execute / split" text for an over-fragmented 6-child serial split (`notifyguard`) despite all 5 fixes sitting in 5 work paths inside `agent_workflows/notify/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Unbundled in place into 6 focused E/V items (`E-01`..`E-06`) via `aw ipd sync --apply`, synced `highest_e_allocated` to `06`, and restored an executable Gate contract awaiting human approval (`Split-Recommended: no`). |
| PR-202 | MEDIUM | UNDER-SCOPE | Receiver lock deadlock and signal restoration | `agent_workflows/notify/telegram.py::stop_receiver` (996-1005), `agent_workflows/notify/cli.py::run_listen` (1156-1160) | `stop_receiver` holds `_RECEIVER_LOCK` while calling `stop()` (risking deadlock if `_run`'s `finally` acquires `_RECEIVER_LOCK` to clear `_CURRENT_RECEIVER`), and `run_listen` calls `receiver.stop` and `signal.signal` in the same `finally` block without guarding signal restoration or returning exit 1 when `is_alive()` remains true. | C:Low; U:Low; S:Low; F:Medium; Overall:Medium | FIXED | Updated E-04 and V-04 to require releasing `_RECEIVER_LOCK` before joining, synchronized idempotent `_release_lock`, inner `finally` signal restoration in `run_listen`, and exit 1 with a safe diagnostic on incomplete shutdown. |
| PR-203 | LOW | UNDER-SCOPE | Numeric bot-ID validation and `retry_after` type guard | `agent_workflows/notify/telegram.py::_get_bot_id` (99-105), `agent_workflows/notify/telegram.py::TelegramChannel._call` (277-281) | `_get_bot_id` accepts any non-empty prefix before `:` (including path separators) and `TelegramChannel._call` HTTP 200 error parsing did not exclude boolean/non-integer `retry_after` values. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-01, E-05, V-01, and V-05 to require positive numeric bot IDs (`^[1-9][0-9]*$`) and safe non-boolean integer `retry_after` parsing. |
