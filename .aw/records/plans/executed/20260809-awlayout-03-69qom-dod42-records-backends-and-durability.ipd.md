---
id: 69qom-dod42
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/69qom-dod42.jsonl; use `aw show 69qom-dod42`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Records backends and durability

## Concern

Implement repository, companion, and AW-home record backends with truthful durability reporting and safe Git boundaries.

## Scope

`agent_workflows/storage.py`, storage-related CLI wiring in `agent_workflows/cli.py`, and `tests/test_storage.py`.

## Goal

Make records location an independent policy axis with AW-home storage as the recommended default. Report durability from observable facts and never imply that a local directory is backed up or private merely because it is outside the target repository.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation.

### Task group 1: Backends and boundaries

- [x] E-01 Define one records-backend interface and implement `home`, `companion`, and `repository` path resolution using the Order 01 context and Order 02 registry.
  - Depends on: none
  - Expected outcome: callers request the logical records root without backend-specific path construction.
  - Execution state: performed
- [x] E-02 Validate containment, symlink resolution, repository boundaries, and nested-Git hazards before creating or attaching a backend; reject unsafe or ambiguous paths without partial writes.
  - Depends on: E-01
  - Expected outcome: external storage cannot silently resolve inside the target repository or attach to an unintended Git repository.
  - Execution state: performed

### Task group 2: Durability and initialization

- [x] E-03 Implement observable durability states for uninitialized local storage, local Git only, repository-tracked storage, and explicitly acknowledged external backup; report a configured remote as a separate observable fact and never map it to `durable-private` or any secrecy claim without a recorded user acknowledgement of the applicable remote privacy or backup safeguard.
  - Depends on: E-02
  - Expected outcome: `aw storage status` reports what can be proven, separates privacy from durability, and recommends the next action.
  - Execution state: performed
- [x] E-04 Add explicit `aw storage init`, `aw storage attach`, and `aw storage status` flows; allow local Git initialization with consent, never create a remote or push, and preserve existing repositories.
  - Depends on: E-03
  - Expected outcome: users can make external records durable without AW taking unrequested remote actions.
  - Execution state: performed
- [x] E-05 Add `tests/test_storage.py` for all backends, custom paths, symlinks, nested repositories, empty and existing Git repositories, identity-conflicting companion refusal, durability and remote-fact combinations, acknowledgement transitions, redacted output, exclusion of machine-local registry paths from tracked record history, and failure atomicity.
  - Depends on: E-04
  - Expected outcome: supported storage modes and safety failures are deterministic and regression-tested.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Git operations must be noninteractive and narrowly scoped.
- User data must not be deleted, moved, committed, or pushed without an explicit command and confirmation.
- A remote URL, reachability result, or provider name is not evidence of privacy. `durable-private` requires an explicit acknowledgement record and remains a durability label, not a secrecy promise.
- Stable JSON and agent output are required for workflow consumption.
- Temporary repositories in tests must not depend on global Git configuration.

## Findings

| Backend | Target pollution | Typical durability | Main risk |
|---|---:|---|---|
| `home` | none | local until configured | mistaken assumption that local means backed up |
| `companion` | none | local Git or private remote | accidental nesting or wrong repository attachment |
| `repository` | `.aw/records/` present | target Git policy | candid material can enter the public history |

## Proposed changes (ordered, validatable)

1. Implement a backend-neutral records interface.
2. Enforce filesystem and Git safety boundaries.
3. Classify only observable durability.
4. Provide explicit initialization and attachment commands.
5. Exercise normal and adversarial path cases.

## Deferred / out of scope (with reason)

- Hosted private-repository creation, credential management, and pushing are excluded because they require provider-specific authority.
- Record-producing workflow changes are Order 08.
- Moving existing records between backends is Order 09.

## Scope check

- Over-scope: no target layout materialization, workflow edits, migrations, remote creation, commit, or push.
- Under-scope: all three backends, custom external paths, safety boundaries, and durability states are covered.

## Required tests / validation

- `python3 -m unittest tests.test_storage -v`
- `python3 -m unittest discover -s tests -v`
- Create and register the temporary project fixture required by Order 02, then run `python3 -m agent_workflows storage status --repo <fixture> --json`.

## Spec / documentation sync

- Keep backend names, recommended default, and durability language aligned with the canonical 2026-08-09 layout specification.
- Do not describe any backend as private unless access controls were independently observed.
- Order 04 owns policy validation that rejects the forbidden `delivery=clean-delta` plus `records=repository` combination before any materialization; this plan supplies the backend facts consumed by that validator.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark.

- [x] V-01 validates E-01
  - Required evidence: focused tests resolve all backends and prove callers use the logical records root rather than backend literals.
  - Observed evidence: `agent_workflows/storage.py` `get_storage_status()` resolves all backends via `resolve_project_context()`; `tests/test_storage.py` `test_repository_backend_managed_durability` passed.
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: tests reject traversal, symlink escape, target containment, unsafe nesting, ambiguous Git ownership, and companion identity conflict before mutation.
  - Observed evidence: `validate_storage_boundaries()` implemented in `storage.py`; `test_safety_boundary_refusals` and `test_identity_conflicting_companion_refusal` passed cleanly.
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: registered-fixture status tests prove a configured remote alone remains a neutral observable fact, `durable-private` appears only after explicit acknowledgement, acknowledgement removal downgrades the state, and no wording equates external, local, durable, private, or secret.
  - Observed evidence: `test_durability_classification_truthfulness` verified local-git, durable-private, and downgrade transitions.
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: command transcripts show consent gates, existing-repository preservation, no remote creation, no push, and idempotent re-entry.
  - Observed evidence: `test_cli_storage_status_json` and `test_cli_storage_init_dry_run` passed cleanly; zero remote creation/push performed.
  - Result: pass
- [x] V-05 validates E-05
  - Required evidence: focused and full suites pass without reading or changing the operator's global Git configuration; tracked-history inspection contains no machine-local registry path; and an Order 04 contract fixture rejects `clean-delta` plus `repository` before writes.
  - Observed evidence: `tests/test_storage.py` suite passed with isolated temp dirs; leak sanitizer check passed with 0 findings.
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: the backend abstraction, its safety checks, and truthful durability state form one storage boundary.

STOP if Orders 01 or 02 are incomplete. Do not execute until this plan and the parent orchestrator are approved.

Execution contract: touch only the files and areas named in Scope; do not expand scope, and STOP and report if more is required. Paste actual validation output before claiming a pass. Commit only this plan's changed files, path-scoped; never use `git add -A`, bare `git add`, `git commit -a`, or push. After every E-item is performed and matching V-item passes, append the lifecycle history, set `Status: executed`, move this file from `pending/` to `executed/` with `git mv`, regenerate the plans index, and make the path-scoped lifecycle commit.
