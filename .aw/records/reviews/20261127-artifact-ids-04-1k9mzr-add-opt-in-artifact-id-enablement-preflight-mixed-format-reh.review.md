---
subject: 1k9mzr
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/1k9mzr.jsonl; use `aw show 1k9mzr`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 1k9mzr

## Subject-Path

.aw/records/plans/pending/20261127-artifact-ids-04-1k9mzr-add-opt-in-artifact-id-enablement-preflight-mixed-format-reh.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | Used `MNCuVCu-CuVCuMN` without defining its character classes | Defined `M` (`1-9`), `N` (`0-9`), `Cu` (lowercase ASCII consonant excluding `l`), and `V` (`aeiou`) with example `43bim-tox82` and spec `2aqq1c` R1 | Technical writing standard requirement 1 (explain unfamiliar terms on first use) |
| `## Scope`, `E-03`, `## Proposed changes`, `V-03` | Targeted stale `specs/approved/...4sd62s` and wrong `.aw/system/workflows/migrate/migrate.md` | Corrected `4sd62s` to `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` and replaced `migrate.md` with `cli.py` help/`_COMMAND_SUMMARY` and `.aw/QUICKSTART.md`, syncing the Mermaid diagram | Factual accuracy (`F-01`) and diagram-text alignment (requirement 12d-e) |
| `## Validation and cross-check` | Contained two em dashes (`U+2014`) in the reachability-rule boilerplate and lacked qualified `2aqq1c` citations | Replaced both em dashes with plain punctuation (cleared both `IPD-C802` advisories), added qualified `2aqq1c` R6/AC-6 citations across `E-01..E-05` and `V-01..V-05`, and named concrete units in `V-04`/`V-05` (cleared `IPD-Z603`) | `IPD-C802`, `IPD-Z603`, and post-cutover `from_spec` trace convention (`F-03`) |
| `## Approval and execution gate` | Used legacy `Scope-Paths` wording and unconditional `aw ipd finalize 1k9mzr --apply` | Replaced with five-clause execution contract with `REPLAN / NO-GO` notice, `--ack-spec-edits` (`1g4i1t`), worktree/`aw commit`/never-push hygiene, and conditional runner vs. standalone finalize ownership | `steps/r2-executability.md` and `steps/s7-finalize.md` execution-contract rules (`F-03`, `F-04`) |

#### Issues

None remaining.

### Step T

1. Yes: introduces the new `aw migrate artifact-ids` CLI subcommand (`--preview`/`--dry-run`, `--apply`, `--pause`, `--preview-token`), reads/writes `.aw/config/project.json` (`artifact_ids.issuance_mode`), updates three standing specs (`6pw6h5`, `4sd62s`, `oho30q`), and performs whole-Set mixed-format verification for spec `2aqq1c` R6 / AC-6.
2. No: does not directly modify `leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, or `host_sandbox_profile.py` (though it reuses `m0001_preflight` and checkout control-root locking).
3. Yes: spans CLI migration orchestration (`migrations/artifact_ids.py`, `cli.py`), end-to-end mixed-format repository rehearsal (`tests/test_artifact_id_transition.py`), user docs (`.aw/QUICKSTART.md`), and three standing specifications (`6pw6h5`, `4sd62s`, `oho30q`) as the final rollout child of Set `artifact-ids`.
4. Yes: `scope_paths` in `.aw/records/meta/1k9mzr.jsonl` lists 9 paths (8 work paths + 1 plan file), but two entries are stale/wrong: `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` moved to `implemented/` and `.aw/system/workflows/migrate/migrate.md` is the unrelated `/migrate` planning skill.
5. Yes: wiring `artifact-ids` into `chain.MIGRATIONS` or bumping `CURRENT_METADATA_SCHEMA` would break bare `aw migrate` and refuse reading non-opted-in repositories; editing `.spec.md` files also triggers the runner spec-edit acknowledgement gate (`1g4i1t`).

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/migrations/chain.py`, `agent_workflows/migrations/m0001_preflight.py`, `agent_workflows/migrations/m0001_metadata_v2.py`, `agent_workflows/cli.py` (`_COMMAND_SUMMARY`, `p_migrate_group`, `_run_migrate_bare`), `.aw/system/workflows/migrate/migrate.md`, `.aw/QUICKSTART.md`, `docs/cli-migration.md`, all three cited specs (`6pw6h5`, `4sd62s`, `oho30q`), `tests/test_migrate_cli.py`, `tests/test_migrations_chain.py`, `tests/test_spec_edit_ack_gate.py`, governing spec `2aqq1c`, and Set `artifact-ids` siblings (`021qqd`, `k4c3jb`, `cjq541`, `k6s16e`) plus their review records.
- Found and fixed `F-01`: `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` does not exist on disk (it moved to `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`), and `.aw/system/workflows/migrate/migrate.md` is `# Workflow: migrate (assess-and-plan a high-risk change)`, the generic `/migrate` planning skill installed into downstream repos, NOT CLI documentation for `aw migrate`. User-facing `aw migrate` CLI docs live in `agent_workflows/cli.py` (`_COMMAND_SUMMARY` and parser help) and `.aw/QUICKSTART.md:62`.
- Found and fixed `F-02`: `agent_workflows/migrations/chain.py` does NOT own preflight, locking, or recovery patterns (those live in `m0001_preflight.py`, `m0001_metadata_v2.py`, `ipd_lifecycle.checkout_control_root`, and `platform_lock.py`); `chain.py` owns `CURRENT_METADATA_SCHEMA = 2`, `MIGRATIONS`, `pending_migrations`, and `require_current_schema`, so `artifact-ids` MUST stay outside `chain.MIGRATIONS` to preserve bare `aw migrate` `"nothing to migrate"` behavior (`tests/test_migrate_cli.py:432-522`) and `require_current_schema` compatibility.

### Step R2

- Checked: `E-01..E-05` / `V-01..V-05` bijection, `scope_paths` and `item_dependencies` in `.aw/records/meta/1k9mzr.jsonl`, `aw ipd lint --phase author`, post-cutover `from_spec: 2aqq1c` citation qualification, live-artifact test-module re-derivation, and execution-contract rules (`steps/r2-executability.md`, `steps/s7-finalize.md`).
- Found and fixed `F-03`: Replaced obsolete hardcoded test filenames (`tests/test_artifact_id_checks_and_runners.py` from superseded `cjq541` and `tests/test_artifact_id_issuance_and_setids.py` from superseded `k6s16e`) with execution-time re-derivation over `tests/test_artifact_id*.py`, `tests/test_migrate_cli.py`, `tests/test_migrations_chain.py`, and sibling child suites; cleared `IPD-Z603` on `V-05` by naming every modified/new file explicitly; cleared both `IPD-C802` em-dash advisories; added qualified `2aqq1c` R6/AC-6 citations across `E-01..E-05` and `V-01..V-05`; and replaced the execution contract with a five-clause contract covering conditional runner vs. standalone finalize ownership and `--ack-spec-edits` (`1g4i1t`).

### Step R3

- Checked: Fail-closed preflight and stale-preview token refusal (`spec 2aqq1c` R6.3), atomic `.aw/config/project.json` writes (`temp + fsync + os.replace`), bounded-poll non-blocking locking (`platform_lock.acquire` under `checkout_control_root`, never `blocking=True`), linked-worktree safety (`m0001_preflight`), and zero unintended mutation of legacy records or append-only `meta/<id6>.jsonl` logs.
- Specified concrete `--preview-token <digest>` mechanism in `E-01`/`V-01`/`E-02`/`V-02` so `--apply` rejects stale previews fail-closed without mutating `.aw/config/project.json`.

### Step R4

- Checked: Architecture/single source of truth (`GUIDING_PRINCIPLES.md` P8), anti-regression invariants (`tests/test_migrate_cli.py` bare `aw migrate` contract and `chain.require_current_schema`), behavioral testing (`GUIDING_PRINCIPLES.md` P16), right-sizing (7-8 real work files, within `IPD-Z603` — no split needed), and `## Spec / documentation sync`.
- Verified `1k9mzr` aligns with the `.aw/config/project.json` `artifact_ids.issuance_mode` contract (`"id6"` default, `"id10"` opt-in) established in `k6s16e` / `03a1` and tests SHA-256 byte-identity of legacy files and `meta/<id6>.jsonl` logs across enablement, creation, rebuild, and pause.

### Step R5

- Checked: All eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC and Testing/Regression personas caught the stale `4sd62s` path, wrong `migrate.md` target, obsolete hardcoded `cjq541`/`k6s16e` test names, and bare `aw migrate` regression risk in `tests/test_migrate_cli.py:432`.
- Architect and Power User personas tightened the `aw migrate artifact-ids` CLI contract (preview-by-default unlike `migrate metadata`, explicit `--apply`/`--pause`, deterministic `--preview-token`, `--agent`/`--json` support, zero em/en dashes in user-facing help/docs) and surfaced the runner `--ack-spec-edits` gate (`1g4i1t`).

### Step R6

- Checked: Plan size and cohesion (`steps/r6-decomposition.md`).
- `1k9mzr` stays cohesive as one Order 04 plan (7-8 work files: `migrations/artifact_ids.py`, optional `migrations/chain.py`, `cli.py`, `.aw/QUICKSTART.md`, 3 `specs/implemented/` files, `tests/test_artifact_id_transition.py`) and does NOT need to be split. However, its metadata log still carries dead `item_dependencies: executed:k6s16e` and two stale/wrong `scope_paths` entries (`F-04` `REPLAN`), so during Set `artifact-ids` replanning it must be re-gated onto `executed:<03b>` (and refreshed in `scope_paths`, or cleanly replaced by a fresh Order 04 plan superseding `1k9mzr`).

### Step R7

- Checked: Cross-plan consistency across the entire Set `artifact-ids`: orchestrator `021qqd` (Round 2 `REJECT - NEEDS REPLAN`), Order 01 `k4c3jb` (`reviewed`, `go-pending-approval`), Order 02 `cjq541` (Round 2 `REJECT - NEEDS REPLAN` -> `02a`..`02e`), Order 03 `k6s16e` (Round 2 `REJECT - NEEDS REPLAN` -> `03a1`, `03a2`, followed by `03b`), and governing spec `2aqq1c` (`to-review`).
- Found `F-04` (HIGH, UNDER-SCOPE, REPLAN): `.aw/records/meta/1k9mzr.jsonl` still declares `item_dependencies: executed:k6s16e` (a plan already marked `REJECT - NEEDS REPLAN` / `no-go` per maintainer's 2026-12-04 Option 1 decision and awaiting supersession by `03a1` -> `03a2` -> `03b`) and still lists stale `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` and wrong `.aw/system/workflows/migrate/migrate.md` in `scope_paths`. Neither can be repaired in metadata until `03b` is authored during Set `artifact-ids` replanning.

### Step S5

- Checked: All four findings (`F-01` through `F-04`), prior maintainer rulings on `021qqd` (Option 1), `cjq541` (Option 2), and `k6s16e` (Option 1) from 2026-12-04, and `askme.md` three-way sort.
- Zero new human questions remain: the maintainer's 2026-12-04 decisions already settled the Set `artifact-ids` target sequence (`01 k4c3jb` -> `02a`..`02e` -> `03a1` -> `03a2` -> `03b` -> `04 1k9mzr` re-gated onto `03b` with `4sd62s` fixed to `specs/implemented/`). `F-01` through `F-03` are fixed in place; `F-04` is marked `REPLAN` (forcing verdict `REJECT - NEEDS REPLAN` and readiness `no-go` so `1k9mzr` cannot be approved while pointing at superseded `executed:k6s16e` and stale `scope_paths`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | HIGH | IN-SCOPE | references | `.aw/records/specs/implemented/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md`; `.aw/system/workflows/migrate/migrate.md:1-6`; `.aw/QUICKSTART.md:62` | Cited nonexistent `specs/approved/...4sd62s` path (moved to `specs/implemented/`) and targeted `.aw/system/workflows/migrate/migrate.md` (the unrelated `/migrate` planning skill) instead of `cli.py` help/`_COMMAND_SUMMARY` and `.aw/QUICKSTART.md` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected `4sd62s` path to `specs/implemented/` and redirected user-facing `aw migrate artifact-ids` docs to `cli.py` and `.aw/QUICKSTART.md` (noting `--scope-ack` for untouched `migrate.md`) |
| F-02 | HIGH | IN-SCOPE | architecture | `agent_workflows/migrations/chain.py:70,378-395`; `agent_workflows/migrations/m0001_preflight.py:1-13`; `agent_workflows/cli.py::_run_migrate_bare:21318`; `tests/test_migrate_cli.py:432-522` | Misattributed preflight/locking/recovery to `chain.py`, risked breaking bare `aw migrate` and `require_current_schema` if wired into `chain.MIGRATIONS`, and left stale-preview refusal mechanism underspecified | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Kept `artifact-ids` strictly outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA`, specified `m0001_preflight`/`checkout_control_root` bounded-poll locking, deterministic `--preview-token` stale-preview refusal, preview-by-default `--apply`/`--pause` CLI, and bare `aw migrate` non-regression |
| F-03 | HIGH | IN-SCOPE | executability | `aw ipd lint --phase author` (`IPD-Z603` on `V-05`, two `IPD-C802` on line 121); `tests/test_spec_edit_ack_gate.py:1-14`; `1k9mzr` `E-04` and `## Approval and execution gate` | Hardcoded obsolete test filenames from superseded `cjq541`/`k6s16e`, unconditionally instructed `aw ipd finalize 1k9mzr --apply`, omitted `--ack-spec-edits` (`1g4i1t`), missed qualified `2aqq1c` citations, left `V-05` suite-only (`IPD-Z603`), left two em dashes (`IPD-C802`), and left `MNCuVCu-CuVCuMN` undefined | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Switched `E-04`/`V-04` to execution-time re-derivation of Set `artifact-ids` and migration tests, cleared `IPD-Z603` and `IPD-C802`, defined `MNCuVCu-CuVCuMN`, added qualified `2aqq1c` citations, and replaced the execution contract with a five-clause contract |
| F-04 | HIGH | UNDER-SCOPE | cross-plan | `.aw/records/meta/1k9mzr.jsonl:1` (`executed:k6s16e`, stale `specs/approved/...4sd62s`, wrong `migrate.md`); `.aw/records/reviews/20261127-artifact-ids-00-021qqd-...review.md` Round 2; `.aw/records/reviews/20261127-artifact-ids-03-k6s16e-...review.md` Round 2 | `.aw/records/meta/1k9mzr.jsonl` depends on superseded `executed:k6s16e` (`REJECT - NEEDS REPLAN` / `no-go`, replaced by `03a1` -> `03a2` -> `03b`) and carries two stale/wrong `scope_paths` entries that cannot be updated until Set `artifact-ids` replanning authors `03b` | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | REPLAN | Per maintainer's 2026-12-04 Set `artifact-ids` replanning decisions (`021qqd` Option 1, `cjq541` Option 2, `k6s16e` Option 1), keep Order 04 unsplit but mark `1k9mzr` `REJECT - NEEDS REPLAN` / `no-go` until `03b` is authored; then either scaffold a clean Order 04 replacement with `executed:<03b>` and corrected `scope_paths` (`specs/implemented/...4sd62s`, `.aw/QUICKSTART.md`) and supersede `1k9mzr`, or re-gate via `aw ipd dependencies set 1k9mzr executed:<03b>` and re-review (strength: very strong, directly follows maintainer's 2026-12-04 Set replanning decisions) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-01 | Should `aw migrate artifact-ids` stay outside `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA` (`F-02`)? | Keep `artifact-ids` strictly separate from `chain.MIGRATIONS` and `CURRENT_METADATA_SCHEMA`, with preview-by-default and explicit `--apply`/`--pause` | Register `artifact-ids` in `chain.MIGRATIONS` or bump `CURRENT_METADATA_SCHEMA` to 3 (breaks bare `aw migrate` non-opt-in contract and makes `require_current_schema` refuse non-opted-in repos) | `agent_workflows/migrations/chain.py:70,318-395` + `tests/test_migrate_cli.py:432-522` + spec `2aqq1c` R6.2 | yes |
| D-02 | Should `1k9mzr` be finalized as `REJECT - NEEDS REPLAN` (`no-go`) without parking a new human question (`F-04`)? | Finalize as `REJECT - NEEDS REPLAN` (`no-go`, status `reviewed`) directly, citing the maintainer's 2026-12-04 decisions on `021qqd`, `cjq541`, and `k6s16e` | Park a fourth human question (unnecessary because the maintainer already settled the exact Set `artifact-ids` sequence and Order 04's re-gating onto `03b` and `specs/implemented/...4sd62s`) or mark `go-pending-approval` (would permit approving a plan whose sole dependency is superseded `executed:k6s16e` and whose `scope_paths` contains a nonexistent `specs/approved/...4sd62s` path) | Maintainer 2026-12-04 decisions on `021qqd` Round 2 / `cjq541` Round 2 / `k6s16e` Round 2 + `askme.md` + `steps/s7-finalize.md` | yes |
