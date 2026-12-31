---
id: 89jib-din39
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/89jib-din39.jsonl; use `aw show 89jib-din39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prevent config wipes on corrupt project.json and fix installer/rollback/rehearsal bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Prevent three `project.json`-wiping paths during install/upgrade/federation writes and fix `.aw/.gitignore` ordering, `prune_stale` override handling, `run_rollback` backup deletion, and `upgrade_rehearsal` JSON exit codes (`BUG-23`, `BUG-24`, `BUG-25`, `BUG-26`, `BUG-27`, `BUG-28`, `BUG-29` from assess-bugs run `20261231-183550`).

```mermaid
flowchart TD
    PJ["Existing .aw/config/project.json"] --> FC["Fail closed on OSError/ValueError/non-dict JSON"]
    FC --> AW["config._write_json_mapping_atomic (no fixed .tmp_project.json)"]
    GI["engine._ensure_aw_gitignore"] --> Ord["Place !/system/** before first system/ exclusion"]
    RB["engine.run_rollback"] --> Keep["Preserve latest_backup on OSError; return nonzero"]
    UR["upgrade_rehearsal cmd_new/cmd_clean"] --> Ex["Compute exit_code before --json/--agent output"]
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Config and installer integrity

- [ ] E-01 Fix `BUG-23` and `BUG-24` in `agent_workflows/config.py::stamp_artifact_ids_mode_on_install` and `sync_cutovers_on_install` (plus preview `agent_workflows/engine.py::plan_project_json_update`): fail closed (leave file untouched and raise/warn) when an existing `project.json` fails to read or parse as a JSON `dict`, and write via `config._write_json_mapping_atomic()` instead of fixed `.tmp_project.json`.
  - Depends on: none
  - Expected outcome: Malformed or non-dict `project.json` is never overwritten with a minimal cutovers-only or `artifact_ids`-only object, and no shared `.tmp_project.json` race remains.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Fix `BUG-25` in `agent_workflows/engine.py::_check_direct_federation_prewrite` and `_persist_direct_federation_name`: read `project.json` via `config._read_json_mapping()` (fail closed so the D8(b) backend guard cannot be bypassed) and write via `config._write_json_mapping_atomic()`.
  - Depends on: none
  - Expected outcome: Calling `install_into_repo(..., federation_name="demo")` against malformed `project.json` fails closed without overwriting repository policy or backend.
  - Action receipt:
  - Execution state: pending

### Task group 2: Gitignore ordering, prune override, rollback safety, and rehearsal CLI

- [ ] E-03 Fix `BUG-26`, `BUG-27`, and `BUG-28` in `agent_workflows/engine.py`: in `_ensure_aw_gitignore()`, place `!/system/**` before the first existing `system/` exclusion line (or re-emit `system/layout.json`, `system/layout.schema.json`, `system/**/__pycache__/`, and `system/**/*.pyc` after `!/system/**`); in `prune_stale()`, pass `sys_dir_override=sys_dir_override` to `_system_member_destination()`; in `run_rollback()`, validate `created_files` is a list of strings, track `errors` across removal/restore `OSError` paths, preserve `latest_backup` on error, and return nonzero.
  - Depends on: none
  - Expected outcome: Existing `system/` ignores stay ignored after `_ensure_aw_gitignore`; `prune_stale` deletes from `sys_dir_override`; failed `run_rollback` keeps `latest_backup` and exits nonzero.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Fix `BUG-29` in `agent_workflows/upgrade_rehearsal.py`: in `cmd_new()` and `cmd_clean()`, compute `exit_code` once before the `--json`/`--agent`/human branches and return it; in `cmd_clean()` `--agent` summary, count `r["action"] == "removed"` instead of `"remove"`.
  - Depends on: none
  - Expected outcome: `--json` returns exit 1 on failed install/refused clean, and `--agent` reports the true cleaned sandbox count.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests in `tests/test_installer_and_config_bugs_bugaudit2.py` covering `BUG-23` through `BUG-29`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: New regression suite, relevant installer/config/rehearsal tests, and `mypy` pass with 0 errors.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::_read_json_mapping` and `_write_json_mapping_atomic` already implement fail-closed JSON object reading and `mkstemp` + `os.replace` atomic writes.
- Run tests bare with `python3 -m pytest`.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-23 | High | Low (functionality) | Data integrity, reliability | `config.py::stamp_artifact_ids_mode_on_install` (3748-3772) | Wipes corrupt/unreadable `project.json` and races on fixed `.tmp_project.json`. |
| BUG-24 | High | Low (functionality) | Data integrity, reliability | `config.py::sync_cutovers_on_install` (2283-2314); `engine.py::plan_project_json_update` | Wipes corrupt/unreadable `project.json` on every install/upgrade and races on `.tmp_project.json`. |
| BUG-25 | High | Low (security) | Data integrity, policy | `engine.py::_check_direct_federation_prewrite` (9970-9985), `_persist_direct_federation_name` (10001-10049) | Swallows parse errors, bypasses D8(b) backend guard, overwrites `project.json`. |
| BUG-26 | Medium | Low (functionality) | Reliability, git hygiene | `engine.py::_ensure_aw_gitignore` (9540-9564) | Inserts `!/system/**` after existing `system/` ignore lines, un-ignoring them. |
| BUG-27 | Medium | Low (functionality) | Correctness, companion | `engine.py::prune_stale` (3337-3352) | Drops `sys_dir_override` when resolving orphan destinations. |
| BUG-28 | Medium | Low (functionality) | Data integrity, reliability | `engine.py::run_rollback` (5578-5596, 5625-5636) | Deletes `latest_backup` after restore `OSError`; crashes on non-list `.created-files.json`. |
| BUG-29 | Low | Low (functionality) | Correctness, automation | `upgrade_rehearsal.py` (`cmd_new`, `cmd_clean`, `clean`) | `--json` exits 0 on failures; `--agent` counts `'remove'` instead of `'removed'`. |

## Proposed changes (ordered, validatable)

1. Fail closed and use `_write_json_mapping_atomic` in `config.py` and `engine.plan_project_json_update` (E-01).
2. Fail closed and write atomically in `engine.py` direct-federation helpers (E-02).
3. Fix `_ensure_aw_gitignore` ordering, `prune_stale` override forwarding, and `run_rollback` backup retention (E-03).
4. Align `upgrade_rehearsal.py` exit codes and `'removed'` summary count (E-04).
5. Add `tests/test_installer_and_config_bugs_bugaudit2.py` (E-05).

## Deferred / out of scope (with reason)

- None.

## Scope check

- Over-scope: none.
- Under-scope: confirm fresh install (absent `project.json`) still initializes `project.json` with `artifact_ids.issuance_mode: "id10"` and current `cutovers`.

## Required tests / validation

- `python3 -m pytest tests/test_installer_and_config_bugs_bugaudit2.py tests/test_doctor_doc_parity.py tests/test_retired_scaffold_readme_hashes.py`
- `python3 -m mypy agent_workflows/config.py agent_workflows/engine.py agent_workflows/upgrade_rehearsal.py`

## Spec / documentation sync

- N/A with reason: restores existing fail-closed config preservation, atomic write, backup retention, and CLI exit-code contracts.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output showing invalid/non-dict `project.json` survives `stamp_artifact_ids_mode_on_install`, `sync_cutovers_on_install`, and `install_into_repo(..., dry_run=False)` untouched with no `.tmp_project.json` left behind.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output showing `install_into_repo(..., federation_name="demo")` fails closed on malformed `project.json` without modifying it.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output covering `git check-ignore` after `_ensure_aw_gitignore`, `prune_stale` with `sys_dir_override`, and `run_rollback` preserving `latest_backup` on `OSError`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output showing `cmd_new --json` and `cmd_clean --json` return exit 1 on failure/refusal, and `cmd_clean --agent` reports `Cleaned 1 sandbox(es)`.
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
2. **Scope fence:** Declared `scope_paths` are `agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/upgrade_rehearsal.py`, and `tests/test_installer_and_config_bugs_bugaudit2.py`.
3. **Honesty rule:** Paste actual runner output for every test and mypy check.
4. **Path-scoped commits:** Commit only via `aw commit 89jib-din39 -- <paths>`. Never push without explicit authorization.
5. **Lifecycle transition:** Let the runner finalize in a managed lane, or run `aw ipd finalize 89jib-din39 --actor <agent/model> --message "<summary>" --apply`.
