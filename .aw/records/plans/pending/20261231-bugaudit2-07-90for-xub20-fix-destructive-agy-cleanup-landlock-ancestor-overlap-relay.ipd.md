---
id: 90for-xub20
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/90for-xub20.jsonl; use `aw show 90for-xub20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix destructive agy cleanup, Landlock ancestor overlap, relay timeout, and leak-scan crash

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Protect Antigravity session files when cleanup fails. List only sessions in the selected workspace and its subdirectories. Refuse sandbox permissions that expose protected paths. End a network relay promptly when either peer closes. Continue checking Git history for leaks when a patch contains invalid UTF-8.

The bug assessment `20261231-183550` assigned these five repairs (`BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, and `BUG-42`) to this child plan of the audit coordinator `84hic-huh62`. Round 2 unbundled the relay and history-scanner repairs into separate execution items (`E-04` and `E-05`, with regression tests in `E-06`) so this single 6-item, 7-path plan is directly executable after human approval while preserving `blocks_release: next` and the deferred `BUG-39` carrier.

```mermaid
classDiagram
    class SandboxPlan {
        writable
        readonly
        inaccessible
        device_roots
        validate()
    }
    class HostSandboxCapabilities {
        supports_os_sandbox
        sandbox_mechanism
    }
    class SandboxProfileError
    class host_sandbox_profile {
        build_sandbox_plan()
        enter_sandbox()
    }
    host_sandbox_profile --> SandboxPlan : builds and validates
    host_sandbox_profile --> HostSandboxCapabilities : checks before launch
    SandboxPlan ..> SandboxProfileError : raises on conflict
```

```mermaid
flowchart TD
    A["Prune requested for an eligible session"] --> B{"Preview only?"}
    B -->|Yes| C["Show predicted orphans without deleting anything"]
    B -->|No| D["Run requested cleanup batches and keep each result"]
    D --> E{"Already orphaned or in a successful batch?"}
    E -->|No| F["Keep the session files"]
    E -->|Yes| G{"Database absent and safety checks still pass?"}
    G -->|No or unknown| F
    G -->|Yes| H["Prune the directory and stale files for this ID"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Destructive cleanup and session filtering

- [ ] E-01 Protect session files in `agent_workflows/agy_clean_sessions.py::run_from_args` (BUG-37). Use predicted deletions only for the dry run. Have `_run_agy_clean_chunks` return the IDs from successful batches and retain all errors. For apply, run `_run_agy_clean_chunks` first, remove only the confirmed successful batch IDs from the live list, and run orphan discovery (`find_orphaned_brain_dirs`) against current disk contents without `extra_orphan_ids`. Keep the age, current session, active run and lock checks. Fail closed on `OSError` when inspecting `conversations/` in both `find_orphaned_brain_dirs` and `_prune_brain_dirs`, reporting inspection errors. In `_prune_brain_dirs` confirm database absence and recheck the lock immediately before removal, and increment `removed` and `reclaimed` only when `item.path` is actually removed. Skip the entire ID on a conflict or an uncertain check. Preserve the existing output fields.
  - Depends on: none
  - Expected outcome: A failed invocation or batch returns exit 1 and preserves its session directories, presence files and annotations. A remaining or recreated database prevents pruning even after exit 0. Count only actual removals toward reclaimed space. Keep successful batches and older independent orphans eligible.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Restrict `agent_workflows/agy_sessions.py::get_sessions` to the resolved workspace or its descendants (BUG-41). Compare path components with `Path.is_relative_to`. Preserve the exact-match fallback on history path resolution errors and exclude missing workspace entries when filtering.
  - Depends on: none
  - Expected outcome: Selecting `ws/app` includes that directory and `ws/app/sub`. It excludes `ws/app2` and unrelated paths containing the same text. An unfiltered listing still includes entries without a workspace.
  - Action receipt:
  - Execution state: pending

### Task group 2: Sandbox, egress relay, and leak-scan correctness

- [ ] E-03 Reject conflicting sandbox grants in `agent_workflows/host_sandbox_profile.py::build_sandbox_plan` (BUG-38). Retain all protected paths through validation. Remove the `inaccessible` filtering that hides exact conflicts (while keeping `readonly` deduplication against `writable`). In `SandboxPlan.validate` compare canonical paths for every protected path and effective grant (`writable`, `readonly`, `device_roots`), and in `enter_sandbox` check the implicit Bubblewrap `/dev` mount before creating any bootstrap script or command. Reject any protected path equal to or below a grant. Apply this rule to direct plans and to both launchers before any bootstrap or command creation. Correct the description in `_readonly_rule_paths` and document refusal and recovery in `docs/security.md#Limitations`.
  - Depends on: none
  - Expected outcome: Raise `SandboxProfileError` with the conflicting path classes. Never silently relax isolation. Keep the permitted lane, scratch directory and read-only Git directory under the main worktree when no grant exposes a protected path. Keep driver ownership of Git writes.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix bidirectional relay shutdown in `agent_workflows/egress_policy.py::_relay_sockets` (BUG-40). Give `_relay_sockets` one owner of socket mode and deadlines using a single non-blocking readiness loop (`selectors.DefaultSelector`) with bounded per-direction buffers, backpressure, partial writes and a monotonic idle timeout. Handle EOF and socket errors in either direction without blocking on the other socket: flush already-buffered bytes (bounded), call `shutdown(SHUT_WR)`, and return promptly.
  - Depends on: none
  - Expected outcome: The relay transfers data both ways and exits within 2.5 seconds of either peer closing with a 10-second timeout. Preserve idle expiry, broker policy and socket cleanup.
  - Action receipt:
  - Execution state: pending

- [ ] E-05 Fix Git history UTF-8 decoding in `agent_workflows/leak_sanitizer.py::scan_history_counted` (BUG-42). Capture raw bytes from `subprocess.run` (omit `text=True`) and decode standard output with UTF-8 replacement (`errors="replace"`) before splitting lines. Retain `check=True`, commit and path attribution, `allow_line_substrings`, `max_commits` and `include_warn`.
  - Depends on: none
  - Expected outcome: The scanner reports matching additions with commit and path even when a patch contains invalid UTF-8 bytes, preserves counts, limits and warning controls, and propagates Git failures.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-06 Add behavioral regression tests for all five repairs (`BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, and `BUG-42`) in `tests/test_sandbox_and_utility_bugs_bugaudit2.py` (proposed) and run the commands under Required tests / validation. Use temporary session data, a stub for the Antigravity command, local socket pairs and a temporary Git repository with synthetic contents.
  - Depends on: E-01, E-02, E-03, E-04, E-05
  - Expected outcome: Each defect has a failing case on the original behavior and a control for intended behavior. The targeted tests, type checks and core suite pass on the combined changes.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- A grant on an ancestor can cover its descendants. The Landlock launcher adds permissions and supplies no exclusion rule for protected children. See `agent_workflows/host_sandbox_profile.py::landlock_bootstrap_source`.
- The existing partition fixture in `tests/test_host_sandbox_profile.py::SandboxPlanTests` places the lane and Git directory inside the main worktree. This is the reverse of the forbidden relationship.
- `agent_workflows/leak_sanitizer.py::scan_staged_counted` and the binary fallback in `agent_workflows/leak_sanitizer.py::scan_working_tree_counted` already decode bytes with replacement.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-37 | High | Low (functionality) | Reliability | `agent_workflows/agy_clean_sessions.py::run_from_args` | Apply can prune predicted orphans even when the cleanup command fails. |
| BUG-38 | High | Medium (security) | Security | `agent_workflows/host_sandbox_profile.py::build_sandbox_plan` and `agent_workflows/host_sandbox_profile.py::_readonly_rule_paths` | Filtering hides exact conflicts. A broader grant can expose a protected directory. |
| BUG-40 | Medium | Low (functionality) | Reliability | `agent_workflows/egress_policy.py::_relay_sockets` | The two relay threads change the same sockets' timeouts. A read can wait for the 30-second relay timeout. |
| BUG-41 | Medium | Low (functionality) | Correctness | `agent_workflows/agy_sessions.py::get_sessions` | A substring comparison includes sibling workspaces. |
| BUG-42 | Medium | Low (functionality) | Reliability | `agent_workflows/leak_sanitizer.py::scan_history_counted` | Text mode can raise `UnicodeDecodeError` before the scanner sees a patch. |

## Proposed changes (ordered, validatable)

1. Separate cleanup previews from confirmed results and check disk state before pruning (E-01).
2. Filter by workspace path components (E-02).
3. Check access before selecting a sandbox launcher and explain refusal in `docs/security.md#Limitations` (E-03).
4. Replace the threaded relay timeout race with a single readiness loop (E-04).
5. Decode Git history bytes with UTF-8 replacement (E-05).
6. Add behavioral regressions for all five fixes and run the targeted, static and core checks (E-06).

## Deferred / out of scope (with reason)

- BUG-39 covers masking nested paths inside read-only Bubblewrap mounts with `bwrap --tmpfs`. Security and complexity risk are Medium-High. Mount permissions and masking behavior need tests across supported hosts before an overlapping mount can be safe. Until then, reject conflicting plans for both backends. The audit coordinator tracks this separate work. Preserve its follow-up when the coordinator retires.
  - Carrier: 84hic-huh62

## Scope check

- Keep the five fixes and their regression checks. Preserve the command options, output formats, access policy and scanner rules.
- Include dry-run accuracy, partial cleanup, guarded launch and operator guidance. Do not introduce mount masking or a sandbox bypass.

## Required tests / validation

Run each repair's cases against the original behavior and again after the change. Capture the failure and passing control results. Use a UTF-8 environment for the history regression. Run these commands on the combined changes.

- `python3 -m pytest -v tests/test_sandbox_and_utility_bugs_bugaudit2.py`
- `python3 -m pytest tests/test_agy_clean_sessions.py tests/test_agy_tools_graduation.py tests/test_host_sandbox_profile.py tests/test_egress_policy.py tests/test_leak_sanitizer.py tests/test_local_leaks.py`
- `python3 -m mypy agent_workflows/agy_clean_sessions.py agent_workflows/agy_sessions.py agent_workflows/host_sandbox_profile.py agent_workflows/egress_policy.py agent_workflows/leak_sanitizer.py`
- `python3 -m pytest`

## Spec / documentation sync

In `docs/security.md#Limitations` explain why a broad grant can prevent a hardened launch. Show how to narrow the toolchain or import path and retry without disabling protection. Check the instructions against the conflicting and valid fixtures. These changes enforce existing access and cleanup rules. They require no new specification, configuration key or output field.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Use `run_from_args` with `--apply --prune-orphaned-brain`. Mix successful, nonzero and failed-to-start batches. Verify exit 1, reported errors, retained contents of `brain/<id>/`, `presence/<id>.lock` and `annotations/<id>*` for failed IDs, and counts and bytes for actual pruning. Cover a failed ID without a database, a successful ID with a retained or returning database, an inspection error, a lock acquired before pruning, an independent old orphan and a safe retry. Dry run must predict eligible removals without invoking cleanup or changing files.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Call `get_sessions` on temporary history. Assert the exact IDs for the workspace, its child, a sibling sharing the prefix, an unrelated path containing the workspace text and an entry without a workspace. Check a normalized path, the exact-match fallback on a resolution error and the unfiltered result.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Exercise `build_sandbox_plan` and direct `SandboxPlan.validate` with equal and nested protected paths under read-only and writable roots. Include canonical aliases, a device grant, a credential path and a default import root. With simulated capabilities, verify that `enter_sandbox` raises `SandboxProfileError` for both backends before creating a launcher. Check valid siblings, a nested lane, read-only Git access and discovery mode. Compare the refusal and retry with the guide.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Use two socket pairs and confirm traffic both ways before timing either peer's closure separately. Keep the other open. Measure elapsed time with a monotonic clock and require return in under 2.5 seconds with `timeout=10.0`. Bound test waits and close all sockets. Check idle expiry, byte integrity under backpressure and shutdown on a socket error. Verify that the broker still denies unlisted destinations and closes both sockets after relaying.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Commit a text patch with an invalid UTF-8 byte and a synthetic match on the same added line in a temporary Git repository. Assert the rule, commit prefix, path and count from `scan_history_counted`. Check clean history, commit limits (`max_commits`), optional warnings (`include_warn`), allowlisted substrings and a failing Git command (`check=True`).
  - Observed evidence:
  - Result: pending
- [ ] V-06 validates E-06
  - Required evidence: Paste actual output and exit codes for all commands in Required tests / validation. Identify each regression and control by test name. Explain skips. Require passing tests and zero type errors. Confirm no test reads real session data or needs an external service.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: Six focused execution steps (one per bug plus regression verification, including two 2-to-5-line fixes) across seven work paths with zero cross-plan file overlap.

1. No open questions remain. Obtain explicit human approval before execution (`aw ipd set approved 90for-xub20 --by-human`). Follow `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` for the start receipt and validation gates. Record each action and validate it separately.
2. **Scope fence:** `agent_workflows/agy_clean_sessions.py`, `agent_workflows/agy_sessions.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/egress_policy.py`, `agent_workflows/leak_sanitizer.py`, `docs/security.md` and `tests/test_sandbox_and_utility_bugs_bugaudit2.py` (proposed). Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Supply `--scope-reason` for each extra path and `--scope-ack` for each unchanged declared path.
3. **Honesty rule:** You MUST paste the actual runner output for each check. Never claim an unrun check passed.
4. **Path-scoped commits:** Use `aw commit 90for-xub20 -- <paths>` only for your changes. Never stage the whole tree. Never push.
5. **Lifecycle transition:** After all required checks pass, let the runner finalize a managed lane. Otherwise run `aw ipd finalize 90for-xub20 --actor <agent/model> --message "<summary>" --apply`.
