---
id: 89jib-din39
status: reviewed
---
<!-- aw-managed: metadata lives in .aw/records/meta/89jib-din39.jsonl; use `aw show 89jib-din39`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Prevent config wipes on corrupt project.json and fix installer/rollback/rehearsal bugs

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Protect the repository policy file, `.aw/config/project.json`, during installation, upgrade and federation naming. Keep generated files out of Git. Remove stale files only from the selected installation. Keep the backup when rollback fails. Report upgrade rehearsal failures and the number of sandboxes removed accurately.

The policy stores cutover dates, which determine when new rules apply. Federation links repositories by name. A rehearsal runs an installation on a disposable copy called a sandbox.

These are findings BUG-23 through BUG-29 from the bug assessment run `20261231-183550`. The audit coordinator `84hic-huh62` assigns all seven to this plan. **Do not execute this plan directly.** Round 2 requires splitting this work into three domain-focused child plans under replacement Set `instguard26` (see the review record for `89jib-din39`, Round 2 Step R6): policy and direct federation integrity (`BUG-23`, `BUG-24`, `BUG-25`), installer Git ignore, prune override, and rollback safety (`BUG-26`, `BUG-27`, `BUG-28`), and upgrade rehearsal CLI contract, output-contract documentation, and combined validation (`BUG-29`, plus combined `E-05` checks). Carry all five `E-*`/`V-*` obligations and `blocks_release: next` across the replacement Set. Each replacement requires fresh review and explicit human approval.

```mermaid
flowchart TD
    Read["Read the resolved policy"] --> State{"Policy state"}
    State -->|Invalid or unreadable| Refuse["Report failure and preserve the file"]
    State -->|Absent| Fresh{"Fresh install without legacy records?"}
    Fresh -->|Yes| Init["Initialize schema, identifiers and cutovers"]
    Fresh -->|No| Legacy["Preserve legacy identifier behavior"]
    State -->|Object| Merge["Preserve existing policy and plan allowed changes"]
    Init --> Mode{"Preview or apply?"}
    Merge --> Mode
    Mode -->|Preview| Diff["Return proposed in-repository bytes only"]
    Mode -->|Apply| Write["Replace changed policy atomically"]
```

```mermaid
classDiagram
    class Installer
    class PolicyWizard
    class PolicyHelpers
    class Rehearsal
    PolicyWizard --> PolicyHelpers : validates and saves policy
    Installer --> PolicyHelpers : updates policy
    Rehearsal --> Installer : runs in a sandbox
```

The installer is the engine in `agent_workflows/engine.py`. The policy wizard is in `agent_workflows/install_wizard.py`. The policy helpers are in `agent_workflows/config.py`. The rehearsal command is in `agent_workflows/upgrade_rehearsal.py`.

## Detailed Implementation Checklist (TODO)

In the three replacement child plans under `instguard26`, give each step one concern and one matching check. Aim for about five execution steps and at most eight work paths per child plan. Check a step only after performing it. Record an action receipt. Validate it separately. Allowed execution states are blocked, failed, pending and performed. Completion requires performed for every step.

### Task group 1: Config and installer integrity

- [ ] E-01 Protect policy updates and previews (BUG-23 and BUG-24).
  1. Distinguish a genuinely missing policy (`FileNotFoundError`) from an existing empty object, unreadable file, non-regular file (such as a directory or broken symlink), invalid UTF-8 (`UnicodeDecodeError`), malformed JSON or non-object value. Use the mapping reader with a strict presence check for installation (`agent_workflows/config.py::_read_json_mapping` currently catches `(OSError, json.JSONDecodeError)` only, leaving `UnicodeDecodeError` uncaught, and its `is_file()` check swallows `PermissionError` and treats non-regular files as absent). Leave unrelated callers unchanged. Convert read, decoding (`UnicodeDecodeError`), non-regular-file and non-`FileNotFoundError` status errors into `ConfigError` without treating them as defaults. Report the affected file and how to repair it without printing its contents.
  2. In the two configuration writers in Findings, preserve the missing-file returns (default identifier mode and empty cutovers). Preserve configured modes, existing cutover dates and unrelated keys. Use the shared atomic writer only for changed data. Raise `ConfigError` on invalid input.
  3. In `agent_workflows/engine.py::_install_into_repo_impl`, check policy before installation writes. Preserve the metadata schema checks in `agent_workflows/migrations/chain.py::read_metadata_schema`. Initialize the new identifier mode (`id10`) only for a new policy without legacy records. Keep the six-character fallback (`id6`) on existing repositories without an explicit mode.
  4. Keep the preview in Findings read-only. Never convert a policy read or metadata validation error into a proposed replacement. Handle failure in `agent_workflows/engine.py::_run_repo_roots` with a diagnostic and nonzero result for the batch. Continue with other repositories. Preserve the restriction to in-repository previews.
  5. Protect the earlier wizard write in `agent_workflows/install_wizard.py::persist_project_policy`. Validate the resolved policy before directory creation, merging or writing `local.json`, even if context resolution returned defaults. Retain support for partial objects and explicit `replace_config=True` resets. Use the same atomic writer. In `agent_workflows/cli.py::_run_install`, validate or catch policy and configuration errors (`ConfigError`, `PolicyError`) so companion attachment or further installation does not proceed for that target; report failure without a traceback, set a nonzero batch exit code and continue remaining targets.
  - Depends on: none
  - Expected outcome: Invalid input cannot trigger an implicit replacement, directory creation or companion attachment. Fresh installs receive the current metadata schema, identifier mode and cutover dates. For a fresh repository, the preview matches the subsequent direct installation byte for byte.
  - Action receipt:
  - Execution state: pending

- [ ] E-02 Protect direct federation naming (BUG-25). Apply the strict read from E-01 in both direct helpers in Findings. Reject invalid names and invalid policy with `InvalidPolicyError` before installation writes. Recheck the policy used for persistence, including a read failure after a successful precheck. Enforce `agent_workflows/project_schema.py::check_federation_backend_supported` for configured storage and clean installations that store files outside the repository. Refuse unresolved storage in those cases. Preserve the repository default for a new direct install, portable policy validation, peer names, unrelated settings and the same-name no-op. Use the atomic writer for a change.
  - Depends on: E-01
  - Expected outcome: Only repositories that store records in Git in the project itself can acquire a federation name. Refusal preserves policy and prevents registration.
  - Action receipt:
  - Execution state: pending

### Task group 2: Gitignore ordering, prune override, rollback safety, and rehearsal CLI

- [ ] E-03 Preserve the three installer repair obligations below. Assign them to the installer-repair replacement child (Order 02 of `instguard26`) as separate execution steps and test each effect independently.
  1. BUG-26. Repair missing, misplaced or duplicate `!/system/**` rules in `.aw/.gitignore`. Keep the effective inclusion before existing system exclusions, including `system/layout.json`, `system/layout.schema.json`, `system/**/__pycache__/` and `system/**/*.pyc`. Preserve unrelated rules and the user's root ignore file. Report a write only when content changes.
  2. BUG-27. Pass `sys_dir_override` through to `agent_workflows/engine.py::_system_member_destination` for each orphan. Use the same physical file for discovery, backup and deletion. Keep logical names for the manifest. Use Git only for the actual tracked in-repository destination. Preserve dry runs, ownership checks and the ordinary path when no override is given.
  3. BUG-28. Keep the latest-record selection and the fallback for backups with no record. Validate the whole `.created-files.json` list before deletion. Require nonempty relative string paths confined to the repository or the configured system or records root for that logical path. Use `agent_workflows/engine.py::_is_clean_relative_posix` and check containment after path resolution. Reject absolute paths, traversal, symlinked backup entries and symlinked removal or restore targets (including ancestor links escaping the allowed root). When `_is_dest_in_repo` holds for a validated target, pass the target's resolved repo-relative path to Git. If the record is unreadable or invalid, warn, skip all listed removals and restore safe backups only. Treat a present but unusable record as an incomplete rollback. Check restore destinations too.
  4. Accumulate removal and restoration failures, including directory creation, copying and Git updates. Handle the Git helper's failure signal at the affected operation. Continue safe independent restores. Report completed actions only after success. On incomplete rollback, return nonzero, identify the retained backup and allow retry. Remove the selected backup only after all required operations succeed. Report cleanup errors without claiming success.
  - Depends on: none
  - Expected outcome: Git still ignores generated files. Pruning leaves other installations untouched. A failed removal or restore preserves the selected backup. A successful retry restores the original bytes.
  - Action receipt:
  - Execution state: pending

- [ ] E-04 Align `aw upgrade-test` outcomes across human, JSON and agent output (BUG-29). In the handlers in Findings, compute the result once before rendering completed runs or removals. Return 1 for any failed installer run or any refused removal. Keep success at 0, including no runs, no targets, skips and previews. Preserve existing JSON payloads, sandbox safeguards and usage errors. Keep informational notices off machine stdout.
  1. Count only `removed` actions from `agent_workflows/upgrade_rehearsal.py::clean`. Use that count in the cleanup summary (`Cleaned 1 sandbox(es)` for one removal) and pass it through `agent_workflows/upgrade_rehearsal.py::_emit_agent` as numeric `Evidence` with key `removed`. Compact records omit free-text summaries.
  2. Document the outcomes, recovery steps and count in the output contract listed below.
  - Depends on: none
  - Expected outcome: The process status matches the result in every mode. Default compact agent output includes the actual removal count even for mixed results.
  - Action receipt:
  - Execution state: pending

### Task group 3: Regression tests

- [ ] E-05 Add behavioral regression tests for BUG-23 through BUG-29 in `tests/test_installer_and_config_bugs_bugaudit2.py` (proposed) or per-child regression modules under `instguard26`. Each implementing child owns and runs the regression tests for its own fixes, and Order 03 runs the combined checks under Required tests / validation after Orders 01 and 02 finish. Use temporary repositories, an isolated home, real Git for ignore and index checks, and controlled input/output failures.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: The tests distinguish each defect from its corrected behavior and protect the valid cases. All required checks pass.
  - Action receipt:
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/config.py::_read_json_mapping` returns an empty object for paths that fail the file check. It raises a configuration error for read failures, JSON syntax errors and non-objects after that check.
- `agent_workflows/config.py::_write_json_mapping_atomic` uses a unique temporary file and atomic replacement. This prevents collisions on `.tmp_project.json`. It does not serialize concurrent read and update operations.
- `agent_workflows/engine.py::git_run` raises `SystemExit` on Git failure. The rollback caller must distinguish that from a filesystem exception.

## Findings

| ID | Severity | Remediation Risk | Persona | Location | Summary |
|---|---|---|---|---|---|
| BUG-23 | High | Low (functionality) | Data integrity | `agent_workflows/config.py::stamp_artifact_ids_mode_on_install` | A failed read can become an identifier-only policy. The writer shares a temporary name. |
| BUG-24 | High | Low (functionality) | Reliability | `agent_workflows/config.py::sync_cutovers_on_install`, `agent_workflows/engine.py::plan_project_json_update` | Synchronization can replace unreadable policy with cutover dates and shares a temporary name. Preview can propose an invalid replacement. |
| BUG-25 | High | Low (security) | Policy | `agent_workflows/engine.py::_check_direct_federation_prewrite`, `agent_workflows/engine.py::_persist_direct_federation_name` | Read errors can hide storage restrictions and permit a new policy to replace the old one. |
| BUG-26 | Medium | Low (functionality) | Git user | `agent_workflows/engine.py::_ensure_aw_gitignore` | A late inclusion can expose generated files to Git. |
| BUG-27 | Medium | Low (functionality) | Installer user | `agent_workflows/engine.py::prune_stale` | Orphan discovery honors the selected directory but destination resolution omits it. |
| BUG-28 | Medium | Low (functionality) | Recovery | `agent_workflows/engine.py::run_rollback` | An invalid list can cause an exception or wrong deletion. A failed restore can still discard the backup. |
| BUG-29 | Low | Low (functionality) | Automation | `agent_workflows/upgrade_rehearsal.py::cmd_new`, `agent_workflows/upgrade_rehearsal.py::cmd_clean` | JSON returns success on failure. The cleanup summary counts the wrong action and does not reach compact output. |

## Proposed changes (ordered, validatable)

1. Protect policy updates, previews and wizard persistence (E-01). Apply the same rules when naming a project (E-02).
2. Repair ignore rules, prune destinations and rollback in separate changes (E-03).
3. Align rehearsal output and document the observable behavior (E-04).
4. Verify each change with its regression cases, then run the combined checks (E-05).

## Deferred / out of scope (with reason)

- None.

## Scope check

Keep storage placement, identifier migration, consent, sandbox authorization and the shared output schema unchanged. Use the existing repository and external configuration resolvers. Keep the wizard's explicit reset separate from normal reinstall behavior. No new locking protocol or data migration is required.

The audit's planning shortcut and dependency command work (`60hix-pos26`, currently `reviewed` with `APPROVE WITH REVISIONS APPLIED`) also uses `agent_workflows/cli.py`. Limit this plan's change there to the installation handler (`agent_workflows/cli.py::_run_install`), owned by Order 01 of `instguard26`. Verify both changes after integration. The audit coordinator (`84hic-huh62`) must retain coverage of all seven defects and the next-release gate when this plan is replaced.

## Required tests / validation

Run these commands from the repository root in the development environment with Git available. Use the relevant selections for each replacement, then run the entire list on the combined changes.

- `python3 -m pytest -v tests/test_installer_and_config_bugs_bugaudit2.py` (proposed)
- `python3 -m pytest tests/test_config.py tests/test_install_id10_default.py tests/test_reinstall_preserves_config.py tests/test_installer_scaffold_preview_parity.py tests/test_federation_install_and_project_cli.py`
- `python3 -m pytest tests/test_installer.py tests/test_clean_target_config_home.py tests/test_aw_upgrade_test.py tests/test_doctor_doc_parity.py tests/test_retired_scaffold_readme_hashes.py`
- `python3 -m mypy agent_workflows/config.py agent_workflows/engine.py agent_workflows/install_wizard.py agent_workflows/cli.py agent_workflows/upgrade_rehearsal.py`
- `python3 -m pytest`

## Spec / documentation sync

Keep the fresh-install rule in the artifact identifier specification `76yeh-wib20` AC-6 and the repository storage restriction in the federation specification `13yeb-tub67` AC-16. Preserve the warning and recovery behavior in installation decision D85. No specification change is needed.

Update `docs/cli-output-contract.md#3. Exit Code Semantics` with the rehearsal cases, how to read the compact removal count, and how to recover from invalid policy or incomplete rollback. Use the existing evidence format in `agent_workflows/result_types.py::CommandResult.to_agent_record` and `agent_workflows/agent_schema.py::sanitize_evidence_item`.

## Open questions

None.

<!-- To add an open question that requires a human decision, run:
     aw oq add <id6> --from-json <FILE|->
     (uses the structured aw.question/v2 schema; do not write legacy ### OQ-* Markdown blocks). -->

## Validation and cross-check (verify before reporting done)

Check evidence separately from execution. Record the actual result for each case. Allowed results are blocked, failed, pass and pending. Completion requires pass for every check.

- [ ] V-01 validates E-01
  - Required evidence: Paste named test results for both writers, preview, direct installation, wizard persistence and the install command. Test missing files (`FileNotFoundError`), empty objects, non-regular files (directory or broken symlink) and `PermissionError` status errors separately. Check that `persist_project_policy` does not create directories or mutate `local.json` on invalid policy, and that `_run_install` reports failure without exposing policy data, running companion attachment or printing a traceback, while setting nonzero exit and continuing remaining targets in a multi-repo batch. Exercise malformed JSON, a non-object, invalid UTF-8 (`UnicodeDecodeError`) and injected read failure. Compare original bytes and confirm a diagnostic with no proposed replacement. Exercise preview metadata validation and a second valid batch target. For successful writes, protect a pre-existing sentinel at `.tmp_project.json`. Inject replacement failure and verify unchanged policy and no new temporary files. Show fresh preview and apply byte parity, current schema, id10 and cutovers. Check repeat installation, partial policy, existing id6, unrelated keys, prior dates, explicit reset, legacy records and external policy placement.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste test results for direct installation with `federation_name="demo"`. Prove rejection precedes framework changes or registration on bad policy, invalid name and unsupported storage (home, companion and repository-untracked). Fail a later read during persistence and compare policy bytes immediately before and after that call. Show successful new and existing repository naming, registry updates, preserved peers and settings, an unchanged temporary-file sentinel and an unchanged repeat.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste separate results for all three repairs. (a) Use `git check-ignore --no-index` on fresh, partial, misordered and duplicate rules. Check unrelated patterns and the root file remain unchanged. Expect 0 for both layouts, bytecode and cache contents and 1 for a workflow starting with an underscore under a root `_*` rule. A second call must leave identical bytes and report no write. (b) Seed matching logical files with different bytes in the default and override roots. Check dry run, backup bytes, actual deletion, manifest and Git index, including external and in-repository overrides, a tracked default and a control without an override. (c) Supply invalid JSON, a non-list, a mixed list and an unsafe path. Verify a warning, no listed deletions, safe backup restoration, nonzero exit and backup retention. Check that neither a symlink inside the backup directory nor a symlinked removal/restore target or ancestor can redirect reads, deletions or restores outside the allowed root, and that Git receives the resolved in-repo path when `_is_dest_in_repo` holds. Inject unlink, directory creation, copy and Git failures separately. Verify nonzero status, no success report, retained bytes, successful retry and cleanup. Inject a cleanup error and confirm a nonzero exit. Check an ordinary undo and a backup without a record.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste command results for successful, failed and mixed runs, no run, empty cleanup, preview and actual cleanup with removal, skip and refusal. Compare human, `--json` and `--agent` statuses. Parse stdout, check unchanged JSON shapes and validate compact records with `agent_workflows/agent_schema.py::validate_agent_record`. Require matching process and embedded exits, refusal safety and `removed:1` in evidence for one removal plus one refusal. Include a large-copy notice case and show the matching documentation change.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Paste the commands and actual outputs from Required tests / validation with exit codes. Map each defect to the observed failure and success controls in V-01 through V-04. Identify any skipped cases and the effect on coverage. Confirm the required cases ran, the core tests passed and mypy reported no errors.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: The count fits the standard size. Independent failure modes require separate replacement plans.

1. No human decisions remain open. This plan requires a split into three domain-focused child plans under replacement Set `instguard26` (Round 2 Step R6). Each replacement requires a new review, resolved blocking questions and explicit human approval before execution. Follow `.aw/system/workflows/ipd-lifecycle/ipd-lifecycle.md` for the start receipt and completion checks.
2. **Scope fence:** Declare the applicable subset of `agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, `agent_workflows/upgrade_rehearsal.py`, `tests/test_installer_and_config_bugs_bugaudit2.py` (proposed) and `docs/cli-output-contract.md` in each replacement. Do not expand scope casually. If the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize. Give a `--scope-reason` for each extra path and a `--scope-ack` for each unchanged declared path.
3. **Evidence:** You MUST paste the actual runner output for every reported test, type check and validation. Never report a pass for a check you did not run.
4. **Commits:** Commit only your own changed paths with `aw commit <replacement-plan> -- <paths>`. Never stage the whole tree. Never push.
5. **Completion:** Finalization is mandatory after all actions and validations pass. The runner owns it in a managed lane. Otherwise the executor runs `aw ipd finalize <replacement-plan> --actor <agent/model> --message "<summary>" --apply`.
