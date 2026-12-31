---
id: 90for-xub20
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/90for-xub20.jsonl; use `aw show 90for-xub20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Fix destructive agy cleanup, Landlock ancestor overlap, relay timeout, and leak-scan crash

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Fix five verified bugs in `agy_clean_sessions.py`, `agy_sessions.py`, `host_sandbox_profile.py`, `egress_policy.py`, and `leak_sanitizer.py` (`BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, `BUG-42` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    AC["agy_clean_sessions.run_from_args"] --> DB["Prune brain/<cid>/ only after conversations/<cid>.db confirmed deleted"]
    HS["host_sandbox_profile.build_sandbox_plan"] --> LL["Fail closed on ancestor/exact inaccessible overlap (no additive Landlock leak)"]
    EP["egress_policy._relay_sockets"] --> Sel["Single select/selector loop or non-mutating timeout"]
    AS["agy_sessions.get_sessions"] --> Rel["Path boundary check (is_relative_to / commonpath)"]
    LS["leak_sanitizer.scan_history_counted"] --> Dec["Decode bytes with UTF-8 errors='replace'"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Destructive cleanup and session filtering

- [ ] E-01 Fix `BUG-37` in `agent_workflows/agy_clean_sessions.py::run_from_args` and `_run_agy_clean_chunks`: track actually deleted IDs (and/or verify `conversations/<cid>.db` is absent before removing each brain directory in `_prune_brain_dirs`) so a failed `agy conversations clean` batch never deletes live `brain/<cid>/`, `presence/<cid>.lock`, or `annotations/<cid>*`. Keep pre-clean preview matching in dry-run mode only.
  - Depends on: none
  - Expected outcome: When `agy conversations clean` fails, exit code is 1 and the failed conversation's `brain/<cid>/` directory remains intact.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix `BUG-41` in `agent_workflows/agy_sessions.py::get_sessions`: replace the substring check `target_ws not in hist_ws_resolved` with a path-boundary check (`Path(hist_ws_resolved).is_relative_to(Path(target_ws))` or `os.path.commonpath`).
  - Depends on: none
  - Expected outcome: Filtering for `ws/app` returns `ws/app` and `ws/app/sub`, never sibling `ws/app2`.
  - Action receipt:
  - Execution state: pending

### Task group 2: Sandbox, egress relay, and leak-scan correctness

- [ ] E-03 Fix `BUG-38` in `agent_workflows/host_sandbox_profile.py::build_sandbox_plan` and `_readonly_rule_paths`: replace the false Landlock deepest-rule comment with accurate additive-union semantics, and raise `SandboxProfileError` in `build_sandbox_plan` / `SandboxPlan.validate()` when any explicitly `inaccessible` path equals or lies inside a `readonly` or `writable` root (unless explicitly carved out by policy). Leave `bwrap --tmpfs` descendant masking deferred (`BUG-39`).
  - Depends on: none
  - Expected outcome: Passing `control_root` equal to or nested inside a `readonly`/`writable` root fails closed with `SandboxProfileError`.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix `BUG-40` and `BUG-42` in `agent_workflows/egress_policy.py::_relay_sockets` and `agent_workflows/leak_sanitizer.py::scan_history_counted`: use a single `select`/`selectors` loop (or set socket timeouts once before spawning relay threads) so peer close wakes `_relay_sockets` promptly instead of waiting 30s; and capture raw bytes (`text=False`) decoded with `.decode("utf-8", "replace")` in `scan_history_counted`.
  - Depends on: none
  - Expected outcome: `_relay_sockets(..., timeout=10.0)` returns promptly on peer close (< 2.5s), and `scan_history_counted` completes cleanly on non-UTF-8 git history while detecting leaks.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_sandbox_and_utility_bugs_bugaudit2.py` covering `BUG-37`, `BUG-38`, `BUG-40`, `BUG-41`, and `BUG-42`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: New test file and `mypy` pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- Linux Landlock has no deny rules; granting `RO` on an ancestor makes descendants readable.
- `leak_sanitizer.scan_working_tree_counted` and `scan_staged_counted` already decode raw bytes with `.decode("utf-8", "replace")`.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-37 | High | Low (functionality) | Reliability, destructive-action safety | `agy_clean_sessions.py::run_from_args` (912-940) | Deletes `brain/<cid>/` even when `agy conversations clean` fails. |
| BUG-38 | High | Medium (security) | Security, sandbox | `host_sandbox_profile.py::_readonly_rule_paths`, `build_sandbox_plan` (2084-2116) | False Landlock deepest-rule assumption; silently strips exact `inaccessible` overlaps instead of failing closed. |
| BUG-40 | Medium | Low (functionality) | Concurrency, reliability | `egress_policy.py::_relay_sockets` (309-345) | Sibling thread overwrites `1.0s` timeout with `relay_timeout` (`30s`). |
| BUG-41 | Medium | Low (functionality) | Correctness | `agy_sessions.py::get_sessions` (192-202) | Raw substring check (`app` matches `app2`). |
| BUG-42 | Medium | Low (functionality) | Reliability, correctness | `leak_sanitizer.py::scan_history_counted` (904) | `text=True` crashes with `UnicodeDecodeError` on non-UTF-8 history. |

## Proposed changes (ordered, validatable)

1. Guard brain-dir pruning on confirmed `.db` deletion in `agy_clean_sessions.py` (E-01).
2. Fix workspace path-boundary matching in `agy_sessions.py` (E-02).
3. Fail closed on ancestor/exact `inaccessible` overlaps in `host_sandbox_profile.py` (E-03).
4. Fix `_relay_sockets` timeout overwrite and `scan_history_counted` decoding (E-04).
5. Add `tests/test_sandbox_and_utility_bugs_bugaudit2.py` (E-05).

## Deferred / out of scope (with reason)

- `BUG-39`: `bwrap --tmpfs` descendant masking inside read-only bind mounts (`host_sandbox_profile.py` lines 2163-2174) - Remediation Risk `Medium-High` on `security`/`complexity` because dynamic mount-namespace masking requires verifying mount permissions across host environments and existing sandbox tests. `BUG-38` delivers the safe fail-closed ancestor check now.

## Scope check

- Over-scope: none.
- Under-scope: confirm `agy_clean_sessions.py` dry-run mode still previews orphan brain dirs accurately.

## Required tests / validation

- `python3 -m pytest tests/test_sandbox_and_utility_bugs_bugaudit2.py`
- `python3 -m mypy agent_workflows/agy_clean_sessions.py agent_workflows/agy_sessions.py agent_workflows/host_sandbox_profile.py agent_workflows/egress_policy.py agent_workflows/leak_sanitizer.py`

## Spec / documentation sync

- N/A with reason: aligns runtime enforcement with Landlock semantics and existing cleanup/leak-scan contracts.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing failed `agy conversations clean` returns exit 1 and keeps failed conversation's `brain/<uuid>/` directory.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing `ws/app` matches `ws/app` and `ws/app/sub` while excluding `ws/app2`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output showing `build_sandbox_plan` raises `SandboxProfileError` on exact and ancestor overlaps of `inaccessible`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output showing `_relay_sockets(..., timeout=10.0)` completes in < 2.5s on peer close and `scan_history_counted` handles invalid UTF-8 bytes without crashing.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste full targeted pytest and `mypy` output showing 0 errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (do not execute before explicit human approval):

1. Proposed by `/assess-bugs` run `20261231-183550`. Explicit human approval is required before execution.
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/agy_clean_sessions.py`, `agent_workflows/agy_sessions.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/egress_policy.py`, `agent_workflows/leak_sanitizer.py`, and `tests/test_sandbox_and_utility_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 90for-xub20 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 90for-xub20 --actor <agent/model> --message "<summary>" --apply`.
