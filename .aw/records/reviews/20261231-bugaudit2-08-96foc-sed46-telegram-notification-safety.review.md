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
