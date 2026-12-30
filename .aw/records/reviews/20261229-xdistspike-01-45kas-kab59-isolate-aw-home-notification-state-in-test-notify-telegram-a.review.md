---
subject: 45kas-kab59
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/45kas-kab59.jsonl; use aw show 45kas-kab59; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 45kas-kab59

## Round 1

Reviewed `.aw/records/plans/pending/20261229-xdistspike-01-45kas-kab59-isolate-aw-home-notification-state-in-test-notify-telegram-a.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 78 checked. Four findings (`PR-001` `HIGH`, `PR-002` `MEDIUM`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02` item 1, `E-03` item 1, `## Proposed changes` item 2, `V-02`, `V-03` | `_NOTIFY_ENV_KEYS` listed only 4 `AW_NOTIFY_*` variables, omitting `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, and `AW_NOTIFY_TELEGRAM_MODE` | Expanded `_NOTIFY_ENV_KEYS` and regression test assertions to cover all 8 `AW_NOTIFY_*` variables read by `agent_workflows/notify/` | Closed ambient Telegram credential/config leak vector (`PR-001`) |
| `E-03` item 2, `## Proposed changes` diagram & item 3, `## Required tests / validation`, `V-03` | Required a hard `< 1.5s` wall-clock assertion inside the new regression unit test | Made the regression test assert deterministic isolation invariants (zero `notify.json` persistence and zero outbound non-loopback HTTPS requests) while recording observed duration in `V-03` | Prevented load-dependent CI test flakiness (`PR-002`) |
| `E-01` item 3, `E-04` expected outcome, `## Required tests / validation`, `V-01` | Used authored test count (`15 collected items`) as the `V-01` bar and used vague `"shrinks substantially"` in `E-04` | Required re-deriving collected/passed counts at execution time (keeping 14 functions / 15 items as context only) and stated observable allowlist-pruning criteria in `E-04` | Satisfied `r2-executability.md` re-derivation convention and Technical Writing Standard Requirement 6 (`PR-003`) |
| `## Proposed changes` Mermaid diagram, `## Project conventions discovered (Step 0)` | Diagram serialized `E-02` after `E-01` (disagreeing with `Depends on: none` on both) and omitted `sent.jsonl` from the `<AW_HOME>/notify/` file inventory | Made `E-01` and `E-02` parallel branches converging on `E-03` in the Mermaid flowchart and added `sent.jsonl` (`agent_workflows/notify/core.py:576`) to the inventory | Aligned diagram with checklist dependencies, Requirement 12(d)/(e), and completed file inventory (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: all four declared `scope_paths` (`conftest.py`, `tests/test_notify_telegram.py`, `tests/test_aw_home_sandbox_isolation.py`, `tests/slow_allowlist.txt`) are test-harness and test files; no production module, CLI flag, output contract, or specification changes.
2. No: none of the seven guarded production security/isolation modules are in `scope_paths` (though `conftest.py` enforces the test-session home sandbox, warranting full R3 review).
3. Yes (moderate): `conftest.py` runs an autouse fixture around every test in the repository suite, and `E-04` prunes `tests/slow_allowlist.txt` across randomized thorough-suite shuffles.
4. Yes: `scope_paths` explicitly declares all four files in `.aw/records/meta/45kas-kab59.jsonl`.
5. Yes: an error in `conftest.py::_restore_home_sandbox` could break home or suite-lock isolation across the suite, and incomplete `AW_NOTIFY_*` scrubbing could leak ambient Telegram bot tokens or trigger live outbound HTTPS calls during offline test runs. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `45kas-kab59` (0 unresolved across 78 checked pre-edit), `.aw/records/meta/45kas-kab59.jsonl` (`from_backlog: 76zud-raf26`, `item_dependencies: none`, 4 `scope_paths`), backlog `76zud-raf26`, `conftest.py` (`_restore_home_sandbox`, `_AW_TEST_SANDBOX`, `_AW_TEST_SUITE_LOCK_DIR`, `pytest_collection_modifyitems`, `pytest_terminal_summary`), `tests/test_notify_telegram.py` (14 `def test_*` functions, 15 collected items, 6 `save_user_config` calls, zero `AW_HOME` fixture), `tests/test_notify_groups.py::_per_test_aw_home`, `tests/test_home_isolation.py`, `agent_workflows/notify/config.py`, `agent_workflows/notify/telegram.py` (`ensure_receiver`, `stop_receiver`, `_CURRENT_RECEIVER`, env reads), `agent_workflows/notify/core.py:576` (`sent.jsonl`), `agent_workflows/notify/cli.py`, all 22 cited test filenames (every file exists on disk), and both deferred carriers (`42tus-fij77` pending, `87fux-now67` reviewed).
- Discovered all eight `AW_NOTIFY_*` environment variables read across `agent_workflows/notify/` (`AW_NOTIFY_WEBHOOK_URL`, `AW_NOTIFY_COMMAND`, `AW_NOTIFY_TELEGRAM_BASE_URL`, `AW_NOTIFY_TELEGRAM_POLL_TIMEOUT`, `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, `AW_NOTIFY_TELEGRAM_MODE`), showing `E-02` missed four of them (`PR-001`).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, live-artifact/test-count re-derivation rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carriers (`42tus-fij77` and `87fux-now67`, both live non-terminal), `## Approval and execution gate` (all 5 execution contract clauses, non-stopping scope-fence wording, conditional finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Fixed `PR-002` (removed flaky wall-clock assertion from the unit test while keeping deterministic isolation checks and recording duration in `V-03`) and `PR-003` (replaced authored test count bar in `V-01` with re-derivation and replaced vague `"shrinks substantially"` in `E-04`).

### Step R3

- Checked: full security and privacy rubric (identity/authorization, trust boundaries, subprocess/file safety, sensitive data minimization, privileged bypasses).
- Caught and fixed `PR-001`: expanded `_NOTIFY_ENV_KEYS` in `conftest.py` to scrub all eight `AW_NOTIFY_*` variables including `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, `AW_NOTIFY_TELEGRAM_USER_ID`, and `AW_NOTIFY_TELEGRAM_MODE`, preventing ambient real Telegram credentials or chat IDs from leaking into test runs and preventing unintended outbound HTTPS requests to `api.telegram.org`.
- Confirmed `conftest.py::_restore_home_sandbox` preserves `_AW_TEST_SUITE_LOCK_DIR` (`0o700` on POSIX) and only deletes notification paths (`notify.json`, `.notify.json.tmp.*`, `notify/`) inside process-private `_AW_TEST_SANDBOX`.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (4 `E-*` items across 4 task groups, 4 `scope_paths`, 1 focused concern per item), and `## Spec / documentation sync` (`N/A`, truthful).
- Verified `agent_workflows/notify/telegram.py::stop_receiver` acquires `_RECEIVER_LOCK` and resets `_CURRENT_RECEIVER = None` in its `finally` block, and checking `"agent_workflows.notify.telegram" in sys.modules` in `conftest.py` avoids importing the telegram module in tests that never touch it.
- Fixed `PR-004`: aligned the Mermaid flowchart with `E-01`/`E-02` independence and added `sent.jsonl` to the `<AW_HOME>/notify/` file inventory.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all four findings (`PR-001` through `PR-004`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), both deferred rows carry valid live non-terminal carriers (`42tus-fij77` and `87fux-now67`), and all four findings are `FIXED` in place at `Low` Remediation Risk with no autonomous design trade-offs requiring a `### Decisions` row.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R3/Security & R4/Correctness | `agent_workflows/notify/telegram.py:202,206,211,216,221,234`; `agent_workflows/notify/config.py:233,253`; `agent_workflows/notify/cli.py:119,134,146,270-272,631`; `45kas-kab59` `E-02` item 1 | `_NOTIFY_ENV_KEYS` in `E-02` item 1 listed only 4 of the 8 `AW_NOTIFY_*` variables read by `agent_workflows/notify/`, omitting `AW_NOTIFY_TELEGRAM_TOKEN`, `AW_NOTIFY_TELEGRAM_USER_ID`, `AW_NOTIFY_TELEGRAM_CHAT_ID`, and `AW_NOTIFY_TELEGRAM_MODE`, leaving ambient Telegram credentials or test mutations unscrubbed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `_NOTIFY_ENV_KEYS` in `E-02` item 1 (plus `## Proposed changes` item 2, `E-03` item 1, `V-02`, and `V-03`) to scrub and verify all 8 `AW_NOTIFY_*` variables. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2/Executability & R4/Testing | `45kas-kab59` `E-03` item 2, `V-03` | `E-03` item 2 required asserting a hard `< 1.5s` wall-clock ceiling inside the new regression unit test in `tests/test_aw_home_sandbox_isolation.py`, which can flake under heavy CI CPU load even when the leak is fixed. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` item 2 and `V-03` so the unit test asserts deterministic isolation invariants (zero `notify.json` persistence in `_AW_TEST_SANDBOX` and zero outbound non-loopback HTTP/HTTPS requests) without a load-sensitive wall-clock assertion, while `V-03` records observed sequential duration against the clean/poisoned baselines. Recommendation strength: strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2/Executability | `45kas-kab59` `E-01` item 3, `E-04` expected outcome, `V-01`; `.aw/system/workflows/plan-review/steps/r2-executability.md#G. Plan executability` | `V-01` used the authored collected count (`15 collected items`) directly as a V-item bar instead of requiring re-derivation at execution time, and `E-04` used the vague qualifier `"shrinks substantially"` (Technical Writing Standard Requirement 6). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-01` and `## Required tests / validation` to require re-deriving collected/passed counts at execution time (keeping 14 functions / 15 items as context only), and replaced `"shrinks substantially"` in `E-04` with observable pruning criteria. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | P/Proofread & R1/References | `45kas-kab59` `## Proposed changes` Mermaid diagram, `## Project conventions discovered (Step 0)`; `agent_workflows/notify/core.py:576` (`sent.jsonl`) | The Mermaid flowchart serialized `E-02` after `E-01` (disagreeing with `Depends on: none` on both, Requirement 12(d)/(e)), and `## Project conventions discovered (Step 0)` omitted `sent.jsonl` from the `<AW_HOME>/notify/` file inventory. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated the Mermaid diagram so `E-01` and `E-02` run independently and converge on `E-03`, and added `sent.jsonl` to the `<AW_HOME>/notify/` inventory. Recommendation strength: medium. |
