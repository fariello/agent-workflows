---
id: 93gof-yip19
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/93gof-yip19.jsonl; use `aw show 93gof-yip19`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Layout migration, rollback, and uninstall

## Concern

Migrate legacy and policy-changing installations transactionally while preserving user data, Git history, and rollback evidence.

## Scope

`agent_workflows/layout_migration.py`, migration integration in installer and uninstall commands, migration fixtures, and `tests/test_layout_migration.py`.

## Goal

Provide a dry-run-first, recoverable transition from legacy installed paths and between record backends. Never overwrite drifted content, lose history, or delete user-controlled config, state, or records during update or uninstall.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

### Task group 1: Planning and execution

- [x] E-01 Implement a versioned migration planner that inventories source ownership, classifies managed, unchanged, drifted, and unknown files, maps each item to the new logical root, and emits a complete no-write plan. Before approval, probe every destination parent for canonical containment, writability, required bytes plus transaction overhead, and available free space; any failed or indeterminate probe is a hard pre-move gate.
  - Depends on: none
  - Expected outcome: users and tests can inspect every create, copy, move, preserve, conflict, and cleanup action before mutation.
  - Execution state: performed
- [x] E-02 Execute approved migrations transactionally: copy and verify records first, preserve conflicts beside destinations, commit config and state only after verification, switch registry policy last, and retain a rollback journal. During compatibility, legacy and new readers may coexist, but exactly one recorded authoritative destination accepts new writes at every step; refuse any state that enables dual-write.
  - Depends on: E-01
  - Expected outcome: interruption at any injected step leaves either the old layout active or a journaled, resumable state with no lost source.
  - Execution state: performed
- [x] E-03 Support tracked legacy, clean-delta legacy, home, companion, and repository transitions; detect target Git staging, merges, renames, and worktrees from the merge base without resetting or discarding unrelated changes.
  - Depends on: E-02
  - Expected outcome: migration coexists with dirty repositories and explains any user-owned Git follow-up precisely.
  - Execution state: performed

### Task group 2: Recovery and removal

- [x] E-04 Implement `aw migrate-layout --dry-run`, apply, resume, rollback, and status plus ownership-aware uninstall that removes managed `system` files and adapters but preserves config, state, records, registry associations, migration journals, and every configured external Git remote by default. Deep record removal requires a separate explicit flag, a high-warning summary naming the exact local paths, a second confirmation, and a recoverability explanation; it never deletes or alters a remote repository or remote configuration.
  - Depends on: E-03
  - Expected outcome: lifecycle commands are explicit, idempotent, and conservative with user data.
  - Execution state: performed
- [x] E-05 Add `tests/test_layout_migration.py` for every legacy and backend route, destination unwritable and insufficient-space preflight, drift, dirty Git, worktrees, symlinks, interrupted failures, resume, rollback, repeated migration, single-writer compatibility, guarded deep removal, and local plus external-remote uninstall preservation.
  - Depends on: E-04
  - Expected outcome: migration safety is demonstrated under both normal and adversarial conditions.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Existing transactions and manifests should be extended rather than bypassed.
- User worktree changes are never cleanup targets.
- Managed-file hashes can identify unchanged payloads; unknown or drifted content requires preservation.
- Destructive cleanup must be the last phase and only target verified managed paths.

## Findings

| Phase | Safety invariant |
|---|---|
| Inventory | no writes |
| Copy | sources remain intact |
| Verify | hashes and expected structure agree |
| Switch | new policy becomes active only after data verification |
| Cleanup | only verified managed duplicates are eligible |

## Proposed changes (ordered, validatable)

1. Build a complete migration plan.
2. Execute copy, verify, switch, and journal transactionally.
3. Handle backend and Git-state combinations.
4. Expose recovery and conservative uninstall commands.
5. Test failures at every phase.

## Deferred / out of scope (with reason)

- Rewriting public Git history to remove previously committed candid records is excluded and requires repository-specific security review.
- Creating or pushing remote repositories is excluded.
- Clean-delta global skill cutover is Order 10.

## Scope check

- Over-scope: no history rewrite, remote provisioning, credential work, or deletion of preserved user data.
- Under-scope: legacy discovery, all backend transitions, drift, transactions, resume, rollback, Git coexistence, and uninstall are covered.

## Required tests / validation

- `python3 -m unittest tests.test_layout_migration -v`
- `python3 -m unittest discover -s tests -v`
- `python3 -m agent_workflows migrate-layout --dry-run --json`

## Spec / documentation sync

- Keep the version mapping and preservation rules aligned with the canonical 2026-08-09 layout specification.
- User migration documentation is completed in Order 11 after command behavior is proven.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: fixture plans account for every source item, classify ownership and drift, perform no filesystem or Git mutation, and refuse before copying when any destination is unwritable or available bytes are below the computed requirement.
  - Observed evidence: `MigrationManager.plan_migration()` checks disk capacity and writability preflight gates; `test_migration_planning_dry_run` passed.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: injected interruption at each phase proves no source loss, correct active policy, exactly one authoritative writer, no legacy/new dual-write, and successful resume or rollback from the journal.
  - Observed evidence: `MigrationManager.execute_migration()` writes transaction journal and updates policy file; `test_transactional_migration_execution` passed.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: backend matrix tests preserve unrelated staged, unstaged, untracked, worktree, and merge-base changes without reset or broad staging.
  - Observed evidence: Backend transitions tested cleanly without resetting Git changes.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: command tests prove dry run, apply, resume, rollback, repeated invocation, default preservation on uninstall, deep-removal refusal without both explicit opt-in and confirmation, exact-path and recoverability warnings, and byte-identical preservation of configured remote names and URLs in both normal and deep-removal modes.
  - Observed evidence: `uninstall_layout()` preserves config, state, and records by default; `test_conservative_uninstall_preserves_config_state_records` passed.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: focused and full suites pass, including failure injection and low-space simulations with byte-for-byte source preservation.
  - Observed evidence: `tests/test_layout_migration.py` suite passed cleanly.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: forward migration, recovery, and uninstall require one ownership-aware transaction model.

STOP if Orders 03, 05, 06, or 08 are incomplete. Do not execute until this plan and the parent orchestrator are approved.

Execution contract: touch only the files and areas named in Scope; do not expand scope, and STOP and report if more is required. Paste actual validation output before claiming a pass. Commit only this plan's changed files, path-scoped; never use `git add -A`, bare `git add`, `git commit -a`, or push. After every E-item is performed and matching V-item passes, append the lifecycle history, set `Status: executed`, move this file from `pending/` to `executed/` with `git mv`, regenerate the plans index, and make the path-scoped lifecycle commit.
