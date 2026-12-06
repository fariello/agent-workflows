---
id: 62tim-vaj20
status: superseded
---
<!-- aw-managed: metadata lives in .aw/records/meta/62tim-vaj20.jsonl; use `aw show 62tim-vaj20`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add opt-in artifact ID enablement preflight, mixed-format rehearsal, and docs sync

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Enabling `MNCuVCu-CuVCuMN` artifact ID issuance (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l`, and `V` is a lowercase ASCII vowel `aeiou`, for example `43bim-tox82`, spec `76yeh-wib20` R1) on an existing repository needs an explicit, fail-closed preflight and pause flow, an end-to-end mixed-format rehearsal proving zero damage to legacy records and append-only logs, and synchronized naming/metadata specs and CLI documentation (spec `76yeh-wib20` R6).

## Scope

Implement the opt-in enablement preflight, stale-preview refusal, explicit apply, and pause-issuance path in `agent_workflows/migrations/artifact_ids.py` and `agent_workflows/cli.py` (keeping `agent_workflows/migrations/chain.py`'s mandatory `MIGRATIONS` chain untouched or adding at most a separate read-only opt-in helper); rehearse the full mixed-format transition in an isolated repository fixture in `tests/test_artifact_id_transition.py`; and synchronize `agent_workflows/cli.py` help text/`_COMMAND_SUMMARY`, `.aw/QUICKSTART.md` (NOT `.aw/system/workflows/migrate/migrate.md`, which is the unrelated `/migrate` migration-planning workflow), `.aw/records/specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, and `.aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md` with spec `76yeh-wib20`. EXCLUDES core readers (`93day-tot39`), dual-format checks/lint/runners/consumer modules (`02a`..`02e` replacing `25gob-ceh80`), allocator/config/mnemonic set-ID enforcement (`03a1`/`03a2` replacing `57wuc-fon53`), and the remaining five minting modules (`03b`), all coordinated under orchestrator `12cub-gaj65`.

## Goal

Provide an explicit, fail-closed opt-in enablement and pause flow for `MNCuVCu-CuVCuMN` issuance without altering bare `aw migrate`, prove mixed-format compatibility end-to-end in an isolated repository rehearsal, and align all affected `agent-workflows` specifications and CLI documentation with spec `76yeh-wib20` (spec `76yeh-wib20` R6, AC-6).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Opt-in enablement, mixed-format rehearsal, and docs sync

- [ ] E-01 Implement `agent_workflows/migrations/artifact_ids.py` and wire `aw migrate artifact-ids` into `agent_workflows/cli.py` (keeping `agent_workflows/migrations/chain.py`'s mandatory `MIGRATIONS` and `CURRENT_METADATA_SCHEMA` untouched) (spec `76yeh-wib20` R6.1-R6.4, AC-6):
  - Keep bare `aw migrate` (`cli.py::_run_migrate_bare`) strictly non-destructive and backwards-compatible: NEVER add `artifact-ids` to `chain.MIGRATIONS` or bump `CURRENT_METADATA_SCHEMA` (so `chain.require_current_schema` never refuses non-opted-in repos, bare `aw migrate` never silently flips `artifact_ids.issuance_mode` to `"id10"`, and `tests/test_migrate_cli.py` `"nothing to migrate"` assertions stay green). Leave `chain.py` unmodified (acknowledged with `--scope-ack` at finalize) unless a separate read-only opt-in helper outside `MIGRATIONS` is needed.
  - Provide `aw migrate artifact-ids` defaulting to preview/dry-run (`--preview` / `--dry-run`), with explicit `--apply` to enable `.aw/config/project.json` `artifact_ids.issuance_mode = "id10"` and `--pause` to revert `artifact_ids.issuance_mode = "id6"` (preserving dual-format reads of already-issued `MNCuVCu-CuVCuMN` artifacts), supporting human, `--agent`, and `--json` output.
  - Check prerequisites fail-closed in preflight: (1) dual-format reader/allocator readiness (`artifact_core.is_valid_id10`, `artifact_core.allocate_and_create`, `artifact_naming.validate_mnemonic_set_id`), (2) no pending legacy `.agents/` layout (`m0001_discover._compute_layout_stage_needed` / `engine.detect_split_brain_layout`), (3) `chain.read_metadata_schema` at `>= CURRENT_METADATA_SCHEMA` with no pending `m0001`, (4) readable/writable `.aw/config/project.json` JSON object, and (5) linked-worktree / repository-lock safety reusing `m0001_preflight` and bounded-poll non-blocking `platform_lock.acquire` under `ipd_lifecycle.checkout_control_root`.
  - Compute a deterministic preview fingerprint/token (`--preview-token <digest>`) over preflight inputs (`metadata_schema`, current `artifact_ids.issuance_mode`, `project.json` SHA-256, layout state, reader readiness) so `--apply --preview-token <stale>` refuses fail-closed without modifying `.aw/config/project.json` if repo state drifted after preview.
  - Write `.aw/config/project.json` atomically (temp file + `fsync` + `os.replace`), make repeat `--apply` / `--pause` idempotent no-ops, and explicitly report in preflight that zero legacy records or append-only history logs will be rewritten.
  - Depends on: none
  - Expected outcome: Repositories can preview with a verifiable fingerprint, fail closed on unmet prerequisites or stale preview tokens, explicitly enable `id10`, idempotently re-run, and safely pause back to `id6` while bare `aw migrate` never enables `id10`.
  - Execution state: pending

- [ ] E-02 Add end-to-end mixed-format rehearsal tests in `tests/test_artifact_id_transition.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` source-pinning checks per `GUIDING_PRINCIPLES.md` P16) covering spec `76yeh-wib20` R6.1-R6.4, AC-6, and whole-Set cross-IPD verification:
  - Seed an isolated git repository containing legacy six-character plans, specs, backlog items, reviews, releases, prompts, research reports, dependencies, and append-only `meta/<id6>.jsonl` logs, recording SHA-256 digests of every legacy file and log.
  - Verify preflight refuses enablement when prerequisites are missing (for example unmigrated `metadata_schema < 2`, legacy `.agents/` layout, malformed `project.json`, or a stale `--preview-token`), and confirm bare `aw migrate` leaves `artifact_ids.issuance_mode` unchanged and mutates zero files.
  - Verify preview/abort before any `id10` issuance leaves the repository SHA-256 byte-identical.
  - Explicitly enable `id10` via `aw migrate artifact-ids --apply` (and verify idempotent repeat `--apply`), create new `MNCuVCu-CuVCuMN` artifacts (specs with mnemonic `<setid>`, plans, backlog items, and other tracked types), and verify `aw find`, `aw check`, `aw attention`, and `aw index rebuild` all succeed while every legacy record and `meta/<id6>.jsonl` log remains SHA-256 byte-identical.
  - Pause issuance back to `id6` via `aw migrate artifact-ids --pause`, create another artifact (confirming legacy `id6` minting resumes), and confirm every already-issued `MNCuVCu-CuVCuMN` artifact remains readable, checkable, and resolvable across `aw find`, `aw check`, `aw attention`, and `aw index rebuild`.
  - Depends on: E-01
  - Expected outcome: Full mixed-format transition, prerequisite/stale-preview refusal, bare-migrate non-enablement, byte-identical legacy preservation, rebuild, and pause safety are proven deterministically in `tests/test_artifact_id_transition.py`.
  - Execution state: pending

- [ ] E-03 Synchronize CLI help, quickstart docs, and standing specifications with spec `76yeh-wib20` (keeping all user-facing prose and help text free of em/en dashes per `AGENTS.md`) (spec `76yeh-wib20` R6, AC-6):
  - Update `agent_workflows/cli.py` (`_COMMAND_SUMMARY["migrate"]`, `_COMMAND_SUMMARY["migrate artifact-ids"]`, and `aw migrate artifact-ids --help`) and `.aw/QUICKSTART.md` to explain opt-in `MNCuVCu-CuVCuMN` enablement, prerequisite checks, stale-preview refusal, and pausing issuance. Do NOT edit `.aw/system/workflows/migrate/migrate.md` (that file is the unrelated generic `/migrate` migration-planning workflow; acknowledge it unmodified with `--scope-ack` if still in `scope_paths`).
  - Update `.aw/records/specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, and `.aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md` with aligned cross-references to spec `76yeh-wib20` for dual-format artifact IDs and mnemonic `<setid>` rules.
  - Depends on: E-02
  - Expected outcome: CLI help, `.aw/QUICKSTART.md`, and all three standing naming/organization/metadata specs accurately match the implemented behavior with zero em/en dashes in user-facing text.
  - Execution state: pending

- [ ] E-04 Re-derive and run all Set `artifact-ids` test suites (every `tests/test_artifact_id*.py`, `tests/test_mnemonic_setids.py` or equivalent child suites authored by `02a`..`02e`, `03a1`, `03a2`, and `03b`, plus `tests/test_migrate_cli.py`, `tests/test_migrations_chain.py`, and `tests/test_artifact_id_transition.py`) and run `aw check`, confirming zero drift on the live repository (spec `76yeh-wib20` AC-6).
  - Depends on: E-03
  - Expected outcome: Every Set `artifact-ids` and migration test module and live `aw check` pass cleanly with zero regressions.
  - Execution state: pending

- [ ] E-05 Run static, leak, hook, and full core-suite verification across all modified and new files: scoped `ruff check` and `ruff format --check` on the modified/new files listed in `## Required tests / validation`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, `pre-commit run --files ...`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-6).
  - Depends on: E-04
  - Expected outcome: All static checks, leak checks, pre-commit hooks, and the core pytest suite pass cleanly within budget.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Bare `aw migrate` (`agent_workflows/cli.py::_run_migrate_bare`) runs pending layout and `chain.pending_migrations` upgrades by default (with `--dry-run` to preview) and prints `"nothing to migrate"` with `applied=False` when up to date (`tests/test_migrate_cli.py::test_bare_migrate_case5_migrated_repo_prints_nothing_to_migrate`); opt-in `artifact-ids` MUST stay outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA` so bare `aw migrate` never flips `artifact_ids.issuance_mode` and `chain.require_current_schema` never refuses non-opted-in repos.
- `agent_workflows/migrations/chain.py` owns `CURRENT_METADATA_SCHEMA = 2`, `read_metadata_schema`, `write_metadata_schema`, `require_current_schema`, `MIGRATIONS`, and `pending_migrations`; preflight and locking patterns live in `agent_workflows/migrations/m0001_preflight.py`, `agent_workflows/ipd_lifecycle.py::checkout_control_root`, and `agent_workflows/platform_lock.py` (bounded-poll non-blocking `acquire`, never `blocking=True`).
- `.aw/system/workflows/migrate/migrate.md` is the generic `/migrate` migration-planning workflow for user repositories, NOT CLI documentation for `aw migrate`; user-facing `aw migrate` CLI docs live in `agent_workflows/cli.py` (`_COMMAND_SUMMARY` and parser help) and `.aw/QUICKSTART.md`.
- Spec `45xew-rij49` (`artifact-metadata-store`) now lives under `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` (moved from `approved/`); modifying `.spec.md` files under a runner requires `--ack-spec-edits` (`tests/test_spec_edit_ack_gate.py`, spec `72bir-bef11`).
- User-facing prose and CLI help must contain zero em or en dashes (`AGENTS.md`).

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Bare `aw migrate` auto-applies `chain.MIGRATIONS` and prints `"nothing to migrate"` when v2 is stamped | `agent_workflows/cli.py::_run_migrate_bare`, `agent_workflows/migrations/chain.py::MIGRATIONS`, `tests/test_migrate_cli.py::test_bare_migrate_case5_migrated_repo_prints_nothing_to_migrate` | Keep `artifact-ids` strictly outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA`; require explicit `aw migrate artifact-ids --apply` |
| `.aw/system/workflows/migrate/migrate.md` is the generic `/migrate` planning skill, not `aw migrate` CLI docs | `.aw/system/workflows/migrate/migrate.md` (`# Workflow: migrate (assess-and-plan a high-risk change)`), `.aw/QUICKSTART.md`, `agent_workflows/cli.py::_COMMAND_SUMMARY` | Do not edit `.aw/system/workflows/migrate/migrate.md`; document `aw migrate artifact-ids` in `cli.py` help/`_COMMAND_SUMMARY` and `.aw/QUICKSTART.md` |
| Spec `45xew-rij49` moved from `specs/approved/` to `specs/implemented/` | `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` | Target the `implemented/` path in `E-03` and refresh stale `scope_paths` metadata during Set replanning |
| Prerequisite `57wuc-fon53` is `REJECT - NEEDS REPLAN` (`no-go`) and Set `artifact-ids` is expanding to `02a`..`02e`, `03a1`, `03a2`, `03b` | `.aw/records/reviews/20261127-artifact-ids-00-12cub-gaj65-...review.md` Round 2, `.aw/records/reviews/20261127-artifact-ids-03-57wuc-fon53-...review.md` Round 2, `.aw/records/meta/62tim-vaj20.jsonl` (`executed:57wuc-fon53`) | Re-gate Order 04 onto `executed:<03b>` and refresh stale `scope_paths` (`45xew-rij49` path and `.aw/QUICKSTART.md`) before approval/execution (`F-04` `REPLAN`) |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["migrations/artifact_ids.py + cli.py: preview token, preflight checks, explicit --apply, --pause"] --> B["tests/test_artifact_id_transition.py: mixed-format repo rehearsal + SHA-256 preservation + pause"]
    B --> C["cli.py help + .aw/QUICKSTART.md + 3 implemented specs: docs and contract sync"]
    C --> D["Whole-Set verification: all artifact-id/migration tests + aw check + mypy + ruff + leaks + core pytest"]
```

1. Implement `agent_workflows/migrations/artifact_ids.py` (preflight, stale-preview token refusal, atomic `.aw/config/project.json` toggle, idempotent apply/pause) and wire `aw migrate artifact-ids` into `agent_workflows/cli.py` without touching `chain.MIGRATIONS`.
2. Add end-to-end mixed-format rehearsal tests in `tests/test_artifact_id_transition.py`.
3. Synchronize `cli.py` help/`_COMMAND_SUMMARY`, `.aw/QUICKSTART.md`, and the three `specs/implemented/` naming/organization/metadata specs with spec `76yeh-wib20`.
4. Re-derive and run whole-Set validation across all Set `artifact-ids` and migration test suites, `aw check`, `mypy`, `ruff`, `aw check-local-leaks`, `pre-commit`, and bare `python3 -m pytest`.

## Deferred / out of scope (with reason)

- Core dual-format grammar and readers: owned by Order 01 (`93day-tot39`).
  - Carrier: 93day-tot39
- Dual-format checks, lint, runners, consumer modules (`02a`..`02e` replacing `25gob-ceh80`), allocator/config/mnemonic set-ID enforcement (`03a1`/`03a2` replacing `57wuc-fon53`), and the remaining five minting modules (`03b`): tracked under orchestrator `12cub-gaj65` replanning.
  - Carrier: 12cub-gaj65
- Enabling `id10` issuance on this repository itself: an explicit operator decision after Order 04 lands, not performed automatically during execution.
  - Carrier-Declined: intentional operator opt-in decision per spec `76yeh-wib20` R6

## Scope check

- Over-scope: none. Does not flip issuance on this repository automatically, does not rekey any legacy artifact, and does not touch `.aw/system/workflows/migrate/migrate.md`.
- Under-scope: REPLAN (`F-04`). `62tim-vaj20`'s metadata log (`.aw/records/meta/62tim-vaj20.jsonl`) still declares `item_dependencies: executed:57wuc-fon53` (which was marked `REJECT - NEEDS REPLAN` / `no-go` on 2026-12-04 to be split into `03a1` and `03a2`, followed by `03b`, and superseded) and still carries two stale/wrong `scope_paths` entries (`.aw/records/specs/approved/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` instead of `specs/implemented/...`, and `.aw/system/workflows/migrate/migrate.md` instead of `.aw/QUICKSTART.md`). Re-gate onto `executed:<03b>` and refresh `scope_paths` (or scaffold a clean Order 04 replacement superseding `62tim-vaj20`) once `03b` is authored under `12cub-gaj65` replanning.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id*.py tests/test_migrate_cli.py tests/test_migrations_chain.py` (re-derived at execution time to include all child test modules authored by `02a`..`02e`, `03a1`, `03a2`, and `03b`, such as `tests/test_mnemonic_setids.py`)
- `ruff check` and `ruff format --check` on `agent_workflows/migrations/artifact_ids.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/cli.py`, and `tests/test_artifact_id_transition.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- `pre-commit run --files agent_workflows/migrations/artifact_ids.py agent_workflows/cli.py .aw/QUICKSTART.md .aw/records/specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md .aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md .aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md tests/test_artifact_id_transition.py`
- `aw check`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates `agent_workflows/cli.py` help text and `_COMMAND_SUMMARY`, `.aw/QUICKSTART.md`, and the three `specs/implemented/` naming/organization/metadata specs (`39zak-xis24`, `45xew-rij49`, `30dir-bok93`). Does not modify `.aw/system/workflows/migrate/migrate.md`.

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste CLI and `tests/test_artifact_id_transition.py` output proving `aw migrate artifact-ids` preview (with preview token and zero-record-rewrite notice), prerequisite refusal, stale `--preview-token` refusal, explicit `--apply` (`artifact_ids.issuance_mode == "id10"`), idempotent repeat `--apply`, `--pause` (`"id6"`), `--agent`/`--json` output, and `tests/test_migrate_cli.py` confirming bare `aw migrate` never silently enables `id10` (spec `76yeh-wib20` R6.1-R6.4, AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_transition.py` showing every test node PASSED (0 failed), including prerequisite/stale-preview refusal, bare-migrate non-enablement, rollback/abort before issuance leaving tree SHA-256 byte-identical, mixed-format creation across record types, `aw find`, `aw check`, `aw attention`, `aw index rebuild`, byte-identical legacy files and `meta/<id6>.jsonl` logs, and reads surviving after `--pause`, plus `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_transition.py` returning exit 1 (spec `76yeh-wib20` R6.1-R6.4, AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff --stat` covering `agent_workflows/cli.py`, `.aw/QUICKSTART.md`, `.aw/records/specs/implemented/20260817-fixnamingspec-01-39zak-xis24-uniform-artifact-naming-grammar.spec.md`, `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`, and `.aw/records/specs/implemented/20260730-agentsorg-01-30dir-bok93-agents-artifact-organization.spec.md` (confirming `.aw/system/workflows/migrate/migrate.md` is untouched), plus `aw migrate artifact-ids --help` and confirmation of zero em/en dashes (`U+2013`/`U+2014`) in added user-facing prose and CLI help lines (spec `76yeh-wib20` R6, AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the re-derived list of Set `artifact-ids` and migration test modules run (`tests/test_artifact_id*.py`, `tests/test_migrate_cli.py`, `tests/test_migrations_chain.py`, plus all sibling child test modules authored by `02a`..`02e`/`03a1`/`03a2`/`03b`), `python3 -m pytest -v ...` passing with 0 failures, and `aw check` passing cleanly on the live repository (spec `76yeh-wib20` AC-6).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on `agent_workflows/migrations/artifact_ids.py`, `agent_workflows/migrations/chain.py`, `agent_workflows/cli.py`, and `tests/test_artifact_id_transition.py`, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, `pre-commit run --files ...` on all modified/new files, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-6).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval, prerequisite, and spec-edit gate (REPLAN / NO-GO):** Per the maintainer's 2026-12-04 Set `artifact-ids` replanning decisions (`12cub-gaj65` Option 1, `25gob-ceh80` Option 2, `57wuc-fon53` Option 1; finding `F-04` `REPLAN`), do NOT approve or execute `62tim-vaj20` while its metadata log still depends on superseded `executed:57wuc-fon53` and carries stale `scope_paths` (`specs/approved/...45xew-rij49` and `.aw/system/workflows/migrate/migrate.md`). Once `03b` is authored under `12cub-gaj65`, either replace `62tim-vaj20` with a clean Order 04 plan carrying updated `scope_paths` and `executed:<03b>` (superseding `62tim-vaj20`), or re-gate `62tim-vaj20` via `aw ipd dependencies set 62tim-vaj20 executed:<03b>` and re-review. Execution requires human approval (`status: approved`), governing spec `76yeh-wib20` approval, `executed:<03b>` on disk, and runner spec-edit acknowledgement (`--ack-spec-edits` per spec `72bir-bef11` because this plan updates three `.spec.md` files).
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/62tim-vaj20.jsonl`, inspected with `aw show 62tim-vaj20`). Any necessary extra path (such as `.aw/QUICKSTART.md` or `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md` if `62tim-vaj20` is executed rather than re-scaffolded) or omitted declared path (such as unmodified `.aw/system/workflows/migrate/migrate.md` or `agent_workflows/migrations/chain.py`) must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-05` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 62tim-vaj20 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 62tim-vaj20 --apply` (never raw `git mv`).
