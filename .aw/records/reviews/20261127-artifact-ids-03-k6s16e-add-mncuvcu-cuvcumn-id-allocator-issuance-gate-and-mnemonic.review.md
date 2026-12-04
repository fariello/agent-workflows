---
subject: k6s16e
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/k6s16e.jsonl; use `aw show k6s16e`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd k6s16e

## Subject-Path

.aw/records/plans/pending/20261127-artifact-ids-03-k6s16e-add-mncuvcu-cuvcumn-id-allocator-issuance-gate-and-mnemonic.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` and `## Scope` | Used `MNCuVCu-CuVCuMN` and `CSPRNG` without defining them on first use | Defined `M` (`1-9`), `N` (`0-9`), `Cu` (`bcdfghjkmnpqrstvwxyz`), `V` (`aeiou`) with example `43bim-tox82` and expanded `CSPRNG` | Technical writing standard requirement 1 (explain unfamiliar terms and expand acronyms on first use) |
| `## Validation and cross-check` | Contained two em dashes (`U+2014`) in the reachability-rule boilerplate | Replaced both em dashes with plain punctuation (commas and parentheses) | Cleared both `IPD-C802` advisories |
| `## Proposed changes` | Flowchart labels mentioned only `allocate_artifact_id` and omitted `project.json` schema, cross-worktree locking, and aligned existing spec tests | Synced Mermaid flowchart labels and numbered steps with revised `E-01`..`E-04` deliverables | Technical writing standard requirement 12(d)-(e) (diagram must match text) |
| `## Approval and execution gate` | Used legacy `Scope-Paths` wording and unconditional `aw ipd finalize k6s16e --apply` | Replaced with five-clause execution contract using post-cutover `scope_paths`, `OQ-01`/approval/spec/re-gated prerequisite checks, worktree isolation, never-push hygiene, and conditional runner vs. standalone finalize ownership | `steps/r2-executability.md` and `steps/s7-finalize.md` execution-contract rules |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| P-01 | `## Scope`, `E-04`, `## Scope check`, `OQ-01` | Updating `aw specs new` breaks two existing spec tests (expanding `k6s16e` to 10 work files), `agent_workflows/check_engine.py` post-cutover mnemonic `<setid>` checking (`2aqq1c` R2.3, R2.6, AC-4) has no Set owner, and `item_dependencies` still points at `executed:cjq541` (which is `REJECT - NEEDS REPLAN` / `no-go`) | Maintainer decision on whether to split `k6s16e` into `03a1` (config/allocator) and `03a2` (mnemonic `<setid>` + creators/tests/check) alongside `021qqd`/`cjq541` replanning or keep `k6s16e` whole and where to place `check_engine.py` mnemonic `<setid>` enforcement (`F-06` / `OQ-01`) | Split `k6s16e` (`REJECT - NEEDS REPLAN` / `no-go`) into `03a1` (config/issuance gate + cross-worktree lock-guarded allocator) and `03a2` (mnemonic `<setid>` helpers, `specs`/`backlog`/`ipd_authoring`/`cli` wiring, the 2 broken spec tests, and `check_engine.py` post-cutover mnemonic `<setid>` check, or assign `check_engine.py` to `03b`) so all replacement children start cleanly gated on `02d`/`02e` | medium |

### Step T

1. Yes: adds a new `.aw/config/project.json` repository policy (`artifact_ids.issuance_mode`), registers `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS`, adds `--set` to `aw specs new`, changes default `<setid>` derivation on `aw specs new` and `aw backlog new`, enforces mnemonic `<setid>` rules across `aw specs new`, `aw backlog new`, and `aw ipd scaffold`, and defines the allocator/locking seam consumed by downstream Order `03b` and Order `04` (`1k9mzr`).
2. No: does not directly modify `leak_sanitizer.py`, `local_leaks.py`, `git_commit_helper.py`, `commit_lock.py`, `lane_containment.py`, `egress_policy.py`, or `host_sandbox_profile.py` (though it coordinates cross-worktree ID allocation via `platform_lock` and the checkout control root).
3. Yes: spans 7 declared production modules plus 1 new test file and 2 existing spec test files (10 work files total) across config, concurrency locking, naming grammar, three creator subsystems, and CLI inside Set `artifact-ids`.
4. Yes: `scope_paths` in `.aw/records/meta/k6s16e.jsonl` lists 9 paths (7 production modules, 1 new test file, 1 plan file); static audit revealed 2 existing test files (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`) that break under `E-03` and an unowned `agent_workflows/check_engine.py` validation rule (escalated as `F-06` / `OQ-01`).
5. Yes: an unlocked or worktree-local allocation lock allows concurrent worktrees to mint permanent colliding artifact IDs, a broken cutover or overly strict mnemonic check can reject valid legacy records or break existing suites, and changing `aw specs new` breaks existing tests if unaligned.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/artifact_core.py`, `agent_workflows/artifact_naming.py`, `agent_workflows/config.py`, `agent_workflows/project_schema.py`, `agent_workflows/platform_lock.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/commit_lock.py`, `agent_workflows/artifact_meta.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `agent_workflows/check_engine.py`, `agent_workflows/status_set.py`, `.aw/config/project.json`, governing spec `2aqq1c`, Set `artifact-ids` siblings (`021qqd`, `k4c3jb`, `cjq541`, `1k9mzr`) and their review records, and existing tests under `tests/`.
- Found and fixed `F-01`: `tests/test_specs.py` (cited in `E-05` and `## Required tests / validation`) does not exist on disk; real test suites are `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_specs_verbs.py`, `tests/test_specs_from_backlog.py`, `tests/test_backlog.py`, `tests/test_ipd_authoring.py`, `tests/test_id6_global_mint.py`, and `tests/test_config.py`. Furthermore, `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant:128` asserts `YYYYMMDD-<id6>-01-<id6>-my-spec.spec.md` (`setid == id6`) and `tests/test_specs_date_containment.py:354,371` patches `agent_workflows.specs.core.mint_id6` and asserts `20260929-8rt43x-01-8rt43x-conforming-spec.spec.md`; both break when `aw specs new` moves to mnemonic `<setid>` and `allocate_and_create`.
- Found and fixed `F-02`: `platform_lock.py` exposes `acquire`, `held`, `LockBusy`, `LockHandle`, and `probe_free` (not a `FileLock` wrapper class), explicitly forbids adding a second `blocking=True` caller (`platform_lock.py:44-61`, requiring bounded polling of non-blocking `acquire`), and cross-worktree locks must resolve through `ipd_lifecycle.py::checkout_control_root:583` (`<control_root>/state/runtime/locks/`) rather than `<worktree>/.aw/state/`.
- Found and fixed `F-04`: `backlog.py` has no graduation plan-creation flow (`backlog.py::run_set:1522` delegates to `status_set.run_set_command`; graduated plan creation lives in `ipd_authoring.py::run_scaffold:497-509`). Meanwhile, `backlog.py::run_new:1184` defaults `item.set = _setid_arg or item.id` (repeating the artifact ID as `<setid>` whenever `--set` is omitted!) and mints at `backlog.py:1170` before input validation; `specs.py::_existing_spec_ids:1287` (`is_valid_id6`) and `ipd_authoring.py::_declared_plan_id:363` (`ID6_RE.fullmatch`) still reject `id10`; `specs.py::run_new:1455` writes `"set": id6` into `spec_fields`; and `ipd_authoring.py::run_scaffold:574` has a second `mint_id6` site under `--legacy-name`.

### Step R2

- Checked: `E-01..E-05` / `V-01..V-05` bijection, `scope_paths` and `item_dependencies` in `.aw/records/meta/k6s16e.jsonl`, `aw ipd lint --phase author`, post-cutover `from_spec: 2aqq1c` citation qualification, `V-*` reachability, and execution-contract rules (`steps/r2-executability.md`, `steps/s7-finalize.md`).
- Found and fixed `F-05`: Execution contract unconditionally instructed `aw ipd finalize k6s16e --apply` (conflicting with runner ownership under `aw oc run`/`aw agy run`), used legacy `Scope-Paths`, and omitted `OQ-01`, human approval, governing spec `2aqq1c` approval, prerequisite re-gating off superseded `cjq541`, worktree isolation, and never-push hygiene. Also cleared `IPD-Z603` on `V-05` by naming every modified/new file and targeted test suite, cleared both `IPD-C802` em-dash advisories, added qualified `2aqq1c` R/AC citations across `E-01..E-05` and `V-01..V-05`, and made `V-02`'s grandfathering evidence reachable within `k6s16e`'s owned modules.

### Step R3

- Checked: CSPRNG usage (`secrets.choice`), regex anchoring (`\A...\Z` + `re.ASCII`), config trust boundaries, TOCTOU lock safety across concurrent threads and linked git worktrees, interruption/orphaned-reservation safety, dry-run non-mutation, and path-containment preservation.
- Verified and fixed in `F-02`/`F-03`/`F-04`:
  1. Closed the TOCTOU window where `allocate_artifact_id` releasing its lock before `artifact_meta.create` allowed two concurrent writers to claim the same candidate (`2aqq1c` R3.3), specifying `allocate_and_create` holding `artifact_allocation_lock` across both occupancy scan (including sibling linked worktrees via `git worktree list --porcelain` with zero reservation file to orphan per `2aqq1c` R3.5) and `artifact_meta.create(..., expect_seq=0)`.
  2. Required bounded polling of non-blocking `platform_lock.acquire` (never `blocking=True`) under `ipd_lifecycle.checkout_control_root(repo_root) / "state" / "runtime" / "locks" / "artifact_id_alloc.lock"`.
  3. Required `re.ASCII` + `\A...\Z` + `isinstance(set_id, str)` on `MNEMONIC_SETID_RE` to block trailing newlines, non-ASCII letters/digits, and path-traversal characters.
  4. Required `.aw/config/project.json` `artifact_ids.issuance_mode` to fail safely to `"id6"` with a stderr warning when malformed (never accidentally enabling `id10`), while explicit `mode=` rejects unknown strings with `ValueError`.
  5. Moved input validation ahead of lock acquisition in `specs.py`, `backlog.py`, and `ipd_authoring.py`, and kept dry-run (`--apply` omitted) write-free and claim-free.

### Step R4

- Checked: Correctness/data integrity, single source of truth (`GUIDING_PRINCIPLES.md` P8), module import layering, anti-regression invariants, testing (`GUIDING_PRINCIPLES.md` P16), conceptual density, and `## Spec / documentation sync`.
- Found and fixed `F-03`: Specified exact committed `.aw/config/project.json` key `artifact_ids.issuance_mode` (round-tripped by `project_schema.py::parse_portable_policy:622` via `unknown_fields`, matching `ci_checkup_interval_commits` and `ci_red_exempt_sets`; deliberately excluded from XDG user `CONFIG_SCHEMA`) and exact cutover feature key `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` (reusing `resolve_cutover_date` + `sync_cutovers_on_install` with no second stamper per `config.py:2394-2401`).
- Preserved `artifact_naming.py` purity (importing only `artifact_core`, never `config`), adding the repo-aware authoring wrapper `config.validate_setid_for_authoring` so `specs.py`, `backlog.py`, and `ipd_authoring.py` share one validator.
- Preserved `tests/test_backlog.py:42` single-character `set="s"` (explicitly allowed by `MNEMONIC_SETID_RE`, avoiding an accidental `len < 2` hard refusal) and `tests/test_id6_global_mint.py` superset behavior.
- Specified deterministic `derive_mnemonic_set_id` handling for digit-leading titles and `forbidden_ids` collisions.
- Identified right-sizing / conceptual density concern (10 work files after adding the 2 existing spec tests, or 11 with `check_engine.py`, bundling allocator/config with mnemonic `<setid>`/CLI) alongside the unowned `check_engine.py` rule and superseded `cjq541` dependency (`F-06`, escalated via `OQ-01`).

### Step R5

- Checked: All eight reviewer personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- QA/QC & Testing/Regression personas caught non-existent `tests/test_specs.py`, the two breaking `aw specs new` tests (`test_spec_id6_filenames.py:128`, `test_specs_date_containment.py:354,371`), the single-char `set="s"` regression trap in `test_backlog.py:42`, `backlog.py::run_new:1184` defaulting `item.set = item.id`, and the unowned `check_engine.py` post-cutover check (`2aqq1c` R2.3, R2.6, AC-4).
- Architect & Software Engineer personas caught the lock-release TOCTOU bug, linked-worktree working-copy visibility gap, `platform_lock` non-blocking polling contract, `artifact_naming.py` import purity, and `.aw/config/project.json` schema key alignment with Order 04 (`1k9mzr`).
- UI/UX, Power User, and Novice personas verified `--set` on `aw specs new` (zero em/en dashes in CLI help), deterministic fallback derivation on digit-leading titles, and clear refusal messages.

### Step R6

- Checked: Plan size, work-file count, conceptual density, and Set `artifact-ids` decomposition boundaries (`steps/r6-decomposition.md`).
- Adding the two breaking spec test files puts `k6s16e` at 10 work files (exceeding `IPD-Z603`'s 8-file guideline), or 11 if `check_engine.py` is included, bundling two distinct concerns: (1) `.aw/config/project.json` issuance gate, `mnemonic_setid` cutover, and cross-worktree lock-guarded allocator (`config.py`, `artifact_core.py`) and (2) mnemonic `<setid>` validation/derivation and creator/CLI wiring (`artifact_naming.py`, `specs.py`, `backlog.py`, `ipd_authoring.py`, `cli.py`, plus existing spec tests and optionally `check_engine.py`).
- Proposed split (`03a1` + `03a2`, or keeping `k6s16e` whole and assigning `check_engine.py` to `03b` or `k6s16e`) escalated to human maintainer via `OQ-01` (`F-06`) and `outcomes/03-k6s16e.json` `questions[]` (`gates_verdict: true`).

### Step R7

- Checked: Cross-plan consistency across Set `artifact-ids`: orchestrator `021qqd` (Round 2 `REJECT - NEEDS REPLAN`), reviewed Order 01 `k4c3jb`, Order 02 `cjq541` (Round 2 `REJECT - NEEDS REPLAN`), Order 04 `1k9mzr`, and governing spec `2aqq1c`.
- Confirmed `k6s16e` cleanly consumes `is_valid_id10`, `is_valid_artifact_id`, and `global_artifact_ids` from `k4c3jb` `E-01`, and exposes `artifact_ids.issuance_mode`, `config.get_artifact_id_issuance_mode`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, `artifact_core.allocate_and_create`, and `artifact_naming.validate_mnemonic_set_id` / `derive_mnemonic_set_id` for upcoming Order `03b` and Order `04` (`1k9mzr`).
- Confirmed maintainer's 2026-12-04 decisions on `021qqd` (Option 1) and `cjq541` (Option 2) already assigned the 5 remaining minting modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `artifact_rename.py`) to upcoming Order `03b` and marked `cjq541` `REJECT - NEEDS REPLAN` / `no-go` to be replaced by `02a`..`02e`.
- Found `F-06` (HIGH, UNDER-SCOPE, OPEN): `k6s16e`'s `item_dependencies` still points at superseded `executed:cjq541`, `agent_workflows/check_engine.py` has no owner in Set `artifact-ids` for enforcing `cutovers.mnemonic_setid` in `aw check` (`2aqq1c` R2.3, R2.6, AC-4), and fixing the two broken spec tests expands `k6s16e` to 10 work files. Escalated as blocking `OQ-01`.

### Step S5

- Checked: All six findings (`F-01` through `F-06`), reversibility of decisions (`D-01` through `D-04`), `askme.md` three-way sort, and non-interactive parking rules.
- Fixed `F-01` through `F-05` directly in `k6s16e` from verified repository evidence.
- Escalated `F-06` (HIGH, UNDER-SCOPE, Medium-High remediation risk) as `OQ-01` (`- Blocking: yes`, `- Status: open`, `- Finding: F-06`) in `k6s16e` and recorded it in `outcomes/03-k6s16e.json` `questions[]` (`gates_verdict: true`) so the runner parks this review as `awaiting-human` before recording a gate review event or transitioning status.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | HIGH | IN-SCOPE | references | `tests/test_specs.py` absent; `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant:128`; `tests/test_specs_date_containment.py:354,371` | Cited non-existent `tests/test_specs.py` in `E-05` and `## Required tests / validation`, and omitted two existing tests that pin `aw specs new` to `setid == id6` and patch `specs.core.mint_id6` (guaranteed regressions on execution) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_specs.py` with real spec/authoring/config/global-mint test suites and added updates for `tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py` in `E-04`/`V-03`/`V-04`/`V-05` |
| F-02 | HIGH | IN-SCOPE | concurrency | `agent_workflows/platform_lock.py:44-61`, `agent_workflows/ipd_lifecycle.py::checkout_control_root:583`, `agent_workflows/artifact_meta.py::create:8200`, `2aqq1c` R3.3/R3.5 | Releasing lock in `allocate_artifact_id` before `artifact_meta.create` leaves a TOCTOU duplicate-ID race; misdescribed `platform_lock` as a `FileLock` wrapper without bounded non-blocking polling or checkout control-root lock placement; omitted sibling linked-worktree visibility without orphanable reservation files | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified `artifact_allocation_lock` (checkout control root + bounded poll over non-blocking `platform_lock.acquire`) and `allocate_and_create` spanning occupancy scan (including sibling worktrees via `git worktree list --porcelain`, zero reservation files) and `artifact_meta.create` in `E-01`/`E-03`/`V-01` |
| F-03 | HIGH | IN-SCOPE | config | `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS:1396`, `get_setid_policy:2497`, `validate_setid_length_for_authoring:2561`; `agent_workflows/project_schema.py::parse_portable_policy:622` | Omitted exact `.aw/config/project.json` schema key for issuance mode (leaving `k6s16e` and `1k9mzr` uncoordinated), omitted `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` registration, and left stale `validate_setid_length_for_authoring` docstring claiming `aw specs new` has no `--set` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Pinned `.aw/config/project.json` key `artifact_ids.issuance_mode` (default `"id6"`, malformed warning fallback, outside XDG `CONFIG_SCHEMA`), `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` via `resolve_cutover_date`, and shared `config.validate_setid_for_authoring` in `E-01`/`V-01` |
| F-04 | HIGH | IN-SCOPE | contracts | `agent_workflows/backlog.py::run_new:1170,1184`, `run_set:1522`; `agent_workflows/specs.py::_existing_spec_ids:1287`, `run_new:1398,1455`; `agent_workflows/ipd_authoring.py::_declared_plan_id:363`, `run_scaffold:574,600`; `agent_workflows/artifact_naming.py:34-38`; `tests/test_backlog.py:42` | Misattributed backlog graduation plan creation to `backlog.py` while missing `backlog.py::run_new:1184` defaulting `item.set = item.id` and minting before validation; missed `specs.py:1287,1455`, `ipd_authoring.py:363,574`, `artifact_naming.py` import purity, `derive_mnemonic_set_id` determinism on digit-leading titles, and `set="s"` single-char compatibility | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected every site across `E-02`, `E-03`, `E-04`, `V-02`, and `V-03`: kept `artifact_naming.py` pure, specified deterministic `derive_mnemonic_set_id` and `set="s"` preservation, updated `specs.py`, `backlog.py`, `ipd_authoring.py`, and `cli.py` accurately |
| F-05 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `aw ipd lint --phase author` (`IPD-Z603` on `V-05`, two `IPD-C802` on line 125) | Execution contract unconditionally instructed `aw ipd finalize k6s16e --apply`, used legacy `Scope-Paths`, and omitted `OQ-01`/approval/spec/re-gate/isolation/never-push clauses; missing qualified `2aqq1c` R/AC citations, suite-only `V-05`, two em dashes, and undefined `MNCuVCu-CuVCuMN`/`CSPRNG` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced with five-clause execution contract (conditional runner vs. standalone finalize), added qualified `2aqq1c` citations, named all units in `V-05`, scoped `ruff`, removed em dashes, and defined `MNCuVCu-CuVCuMN` and `CSPRNG` |
| F-06 | HIGH | UNDER-SCOPE | decomposition | `tests/test_spec_id6_filenames.py:128`, `tests/test_specs_date_containment.py:354,371`; `agent_workflows/check_engine.py::check_setid_length:2781`; `.aw/records/reviews/20261127-artifact-ids-00-021qqd-...review.md` Round 2; `.aw/records/reviews/20261127-artifact-ids-02-cjq541-...review.md` Round 2; `.aw/records/meta/k6s16e.jsonl` (`executed:cjq541`) | Updating the 2 breaking spec tests pushes `k6s16e` to 10 work files across two distinct concerns; `agent_workflows/check_engine.py` post-cutover mnemonic `<setid>` checking (`2aqq1c` R2.3, R2.6, AC-4) has no owner in Set `artifact-ids`; and `k6s16e` still depends on `executed:cjq541` (`REJECT - NEEDS REPLAN` / `no-go`) | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | OPEN | Escalated to maintainer via `OQ-01` (`Blocking: yes`, `Finding: F-06`) and `outcomes/03-k6s16e.json` `questions[]` (`gates_verdict: true`). Recommendation (strength: medium): split `k6s16e` (`REJECT - NEEDS REPLAN` / `no-go`) into `03a1` (config/issuance gate + lock-guarded allocator) and `03a2` (mnemonic `<setid>` helpers, creators/CLI, 2 spec tests, and `check_engine.py` post-cutover check, or assign `check_engine.py` to `03b`) cleanly gated on `02d`/`02e` |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-01 | Where should per-repository issuance mode live and how should malformed values behave (`F-03`)? | Store under `.aw/config/project.json` at `artifact_ids.issuance_mode` (default `"id6"`, warn to stderr and fall back to `"id6"` if malformed; explicit `mode=` argument raises `ValueError`) and register `"mnemonic_setid"` in `KNOWN_FEATURE_CUTOVERS` | Add to XDG user `CONFIG_SCHEMA` (not portable across collaborators) or add a second cutover stamper (violates `config.py:2394-2401` single-stamper invariant) | `agent_workflows/config.py:1396,2388-2535` + `project_schema.py:622` + spec `2aqq1c` R6.2 | yes |
| D-02 | How should cross-worktree allocation prevent duplicate IDs without orphaned reservations (`F-02`)? | Hold a bounded-poll non-blocking lock under `ipd_lifecycle.checkout_control_root` across BOTH occupancy scan (including sibling worktrees' on-disk records via `git worktree list --porcelain`) and `artifact_meta.create` | Release lock before `artifact_meta.create` (TOCTOU race), use `platform_lock` `blocking=True` (forbidden by `platform_lock.py:44-61`), or write a separate reservation ledger (risks orphaned reservations under `2aqq1c` R3.5) | `agent_workflows/platform_lock.py:44-61` + `ipd_lifecycle.py:583,780-793` + spec `2aqq1c` R3.3, R3.5 | yes |
| D-03 | Should `MNEMONIC_SETID_RE` continue accepting single-character letter-first set IDs like `"s"` (`F-04`)? | Accept length >= 1 matching `MNEMONIC_SETID_RE` (`re.ASCII`, letter-first lowercase alphanumeric with internal single hyphens) while deriving 2..14-char mnemonics by default | Hard-refuse 1-character set IDs (contradicts `2aqq1c` R2.1 regex and breaks `tests/test_backlog.py:42`) | spec `2aqq1c` R2.1/R2.2 + `tests/test_backlog.py:42` | yes |
| D-04 | Should `k6s16e` escalate the 10-file split question, unowned `check_engine.py` mnemonic-setid check, and dead `executed:cjq541` dependency (`F-06`) as blocking `OQ-01` and park as `awaiting-human`? | Escalate via `OQ-01` (`Blocking: yes`, `Finding: F-06`) and `gates_verdict: true` in `outcomes/03-k6s16e.json` | Silently pass `k6s16e` with dead `executed:cjq541` dependency and unowned `check_engine.py` rule, or unilaterally mark `k6s16e` `REPLAN` without human choice on splitting vs. placing `check_engine.py` in `03b` | `askme.md` three-way sort + `steps/r6-decomposition.md` + `steps/s5-questions.md` | yes |

## Round 2

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Scope check`, `## Open questions` (`OQ-01`), `## Approval and execution gate` | `OQ-01` marked `Status: open` awaiting maintainer decision on `F-06` | Recorded maintainer's 2026-12-04 Option 1 answer on `OQ-01` (`Status: resolved`, preserving `Blocking: yes`) and marked `k6s16e` `REPLAN` / `NO-GO` pending split into `03a1` and `03a2` cleanly gated on `02d`/`02e` | `askme.md` decision recording rule + `steps/r6-decomposition.md` split rule |

#### Issues

None remaining.

### Step R6

- Checked: Maintainer decision on `03-k6s16e-a1-split-and-check-owner` (`Option 1`, 2026-12-04) and `steps/r6-decomposition.md` decomposition contract, aligned with orchestrator `021qqd` Round 2 (`Option 1`) and `cjq541` Round 2 (`Option 2`).
- Proposed replacement breakdown (for maintainer execution per `steps/r6-decomposition.md`, replacing `k6s16e` inside Set `artifact-ids` coordinated by orchestrator `021qqd`):
  - **Proposed Set id**: `artifact-ids` (existing Set, orchestrator `021qqd`).
  - **Orchestrator scope (`021qqd`)**: Replace row `03` (`k6s16e`) with `03a1` and `03a2` (followed by `03b` and `04` `1k9mzr`), wire `03a1` onto `executed:<02d>` and `executed:<02e>`, wire `03a2` onto `executed:<03a1>`, wire `03b` onto `executed:<03a2>`, and supersede `k6s16e` (`aw ipd set superseded k6s16e`) once replacement children are authored.
  - **Order 03a1 (replaces `k6s16e` allocator/config half; 3 work files)**: `.aw/config/project.json` issuance gate (`artifact_ids.issuance_mode`, default `"id6"`, malformed warning fallback), `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]` cutover registration, and `config.validate_setid_for_authoring` in `agent_workflows/config.py`; plus `ArtifactIdAllocationError`, uniform CSPRNG `generate_id10`, checkout control-root bounded-poll `artifact_allocation_lock`, `allocate_artifact_id`, and lock-spanning `allocate_and_create` (with sibling linked-worktree occupancy scan and zero reservation files) in `agent_workflows/artifact_core.py`, with behavioral core tests in `tests/test_artifact_id_allocator.py` (`spec 2aqq1c` R2.6, R3.1-R3.5, R4.2, AC-5). Depends on: `executed:<02d>`, `executed:<02e>`.
  - **Order 03a2 (replaces `k6s16e` mnemonic set-ID/CLI half + missing `check_engine.py` rule; 9 work files, or keep `check_engine.py` in `03b` if strictly <= 8 work files is preferred)**: pure `MNEMONIC_SETID_RE`, `is_valid_mnemonic_set_id`, `validate_mnemonic_set_id`, deterministic `derive_mnemonic_set_id`, and `is_grandfathered_legacy_setid` in `agent_workflows/artifact_naming.py`; lock-guarded allocation + mnemonic `<setid>` enforcement across `agent_workflows/specs.py` (including `--set`, `_existing_spec_ids`, `spec_fields["set"]`), `agent_workflows/backlog.py` (`run_new` default mnemonic instead of `item.id`), `agent_workflows/ipd_authoring.py` (`_declared_plan_id`, `run_scaffold` both mint sites + `--from-backlog` forbidden-ID guard), and `agent_workflows/cli.py` (`aw specs new --set` and dash-free help text); post-cutover `check.setid-mnemonic` check using `cutovers.mnemonic_setid` with pre-cutover legacy six-character grandfathering in `agent_workflows/check_engine.py`; updated existing spec tests (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`); and behavioral core tests in `tests/test_mnemonic_setids.py` (`spec 2aqq1c` R2.1-R2.6, R4.2, AC-4). Depends on: `executed:<03a1>`.
  - **Order 03b (unchanged from `021qqd` Round 2, re-gated on `03a2`)**: Remaining 5 artifact-minting modules (`releases.py:366`, `prompts.py:353`, `research_cmd.py:67,411`, `set_records.py:285,370`, `artifact_rename.py:154,206,998` standalone mnemonic default). Depends on: `executed:<03a2>`.
  - **Order 04 (existing, re-gated): `1k9mzr`** - Opt-in enablement/pause preflight, mixed-format rehearsal, and docs/spec sync. Depends on: `executed:<03b>`.

### Step S5

- Checked: `OQ-01` resolved by maintainer (`Option 1`, 2026-12-04); zero open questions remain on `k6s16e`. `F-06` transitioned from `OPEN` to `REPLAN`, which forces verdict `REJECT - NEEDS REPLAN` and readiness `no-go` per `steps/r6-decomposition.md` and `steps/s7-finalize.md`.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | HIGH | IN-SCOPE | references | `tests/test_specs.py` absent; `tests/test_spec_id6_filenames.py:128`; `tests/test_specs_date_containment.py:354,371` | Cited non-existent `tests/test_specs.py` and omitted two breaking `aw specs new` tests | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-02 | HIGH | IN-SCOPE | concurrency | `agent_workflows/platform_lock.py:44-61`; `agent_workflows/ipd_lifecycle.py:583`; `agent_workflows/artifact_meta.py:8200` | Unlocked `artifact_meta.create` TOCTOU race, inaccurate `platform_lock` blocking/wrapper claim, and missing cross-worktree occupancy scan | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-03 | HIGH | IN-SCOPE | config | `agent_workflows/config.py:1396,2497,2561`; `agent_workflows/project_schema.py:622` | Unspecified `.aw/config/project.json` issuance key, missing `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and stale docstring | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-04 | HIGH | IN-SCOPE | contracts | `agent_workflows/backlog.py:1170,1184,1522`; `agent_workflows/specs.py:1287,1398,1455`; `agent_workflows/ipd_authoring.py:363,574,600`; `agent_workflows/artifact_naming.py:34-38`; `tests/test_backlog.py:42` | Misattributed graduation flow in `backlog.py`, missed `backlog.py::run_new:1184` `item.set = item.id` default, missed direct `id6` sites, `artifact_naming.py` purity, and `set="s"` compatibility | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 |
| F-05 | HIGH | IN-SCOPE | executability | `steps/r2-executability.md`, `steps/s7-finalize.md`, `aw ipd lint --phase author` (`IPD-Z603`, `IPD-C802`) | Unconditional finalize line, legacy `Scope-Paths`, missing qualified `2aqq1c` citations, suite-only `V-05`, two em dashes, and undefined `MNCuVCu-CuVCuMN`/`CSPRNG` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed in Round 1 and updated in Round 2 with `REPLAN` / `NO-GO` gate note |
| F-06 | HIGH | UNDER-SCOPE | decomposition | Maintainer decision 2026-12-04 on `OQ-01` (`Option 1`); `tests/test_spec_id6_filenames.py:128`; `tests/test_specs_date_containment.py:354,371`; `agent_workflows/check_engine.py:2781`; `.aw/records/reviews/20261127-artifact-ids-00-021qqd-...review.md` Round 2; `.aw/records/meta/k6s16e.jsonl` (`executed:cjq541`) | Updating the 2 breaking spec tests pushes `k6s16e` to 10 work files across two distinct concerns, `check_engine.py` post-cutover mnemonic `<setid>` enforcement has no Set owner, and `k6s16e` depends on superseded `executed:cjq541` | C:Medium-High; U:Medium; S:Low; F:Medium-High; Overall:Medium-High | REPLAN | Maintainer chose Option 1 on `OQ-01` (2026-12-04): split `k6s16e` into `03a1` (config/issuance gate + cross-worktree lock-guarded allocator) and `03a2` (mnemonic `<setid>` helpers, `specs`/`backlog`/`ipd_authoring`/`cli` wiring, 2 spec tests, and `check_engine.py` post-cutover mnemonic `<setid>` check) cleanly gated on `02d`/`02e`, update orchestrator `021qqd`, and supersede `k6s16e`. Verdict: `REJECT - NEEDS REPLAN`; readiness: `no-go` (strength: very strong, directly instructed by maintainer) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-05 | How to finalize `k6s16e` after the maintainer chose Option 1 on `OQ-01` (`03-k6s16e-a1-split-and-check-owner`)? | Mark `OQ-01` `resolved`, mark `F-06` `REPLAN`, record the `03a1`/`03a2` split breakdown in Round 2, and record gate verdict `REJECT - NEEDS REPLAN` with `--readiness no-go` and status `reviewed` | Mark `APPROVE WITH REVISIONS APPLIED` / `go-pending-approval` (would authorize executing the unsplit 10-file plan against superseded `cjq541`, violating maintainer's Option 1 decision and `steps/r6-decomposition.md`) | Maintainer answer 2026-12-04 (`Option 1`) + `steps/r6-decomposition.md` + `steps/s7-finalize.md` | yes |
