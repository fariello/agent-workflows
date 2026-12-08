---
subject: 63gij-nek86
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/63gij-nek86.jsonl; use `aw show 63gij-nek86`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 63gij-nek86

## Subject-Path

.aw/records/plans/pending/20261208-revsteps2-04-63gij-nek86-retire-plan-review-long-workflow-shims-index-installer-entri.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 3 advisory `IPD-Z603` info diagnostics: 23 work `scope_paths` > 8 guidance, `E-01` 12 units > 8, `E-03` 9 units > 8). A repository-wide `git grep -l plan-review-long` enumerated all 30 non-record tracked files referencing `plan-review-long` and all 11 files named `*plan-review-long*`. All cited specs (`34var-nim29` MD-4, AC-15, Section 15 Order 07), backlog (`43hiw-kiz68`), prerequisites (`17wuj-buc76`, `53kuj-pem47`, `87poz-yew40` - all `executed`), `.aw/system/managed-sections.json`, `agent_workflows/migration_inventory.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/engine.py`, all 9 test files referencing `plan-review-long`, and Set `revsteps2` siblings were verified directly from repository files. Five findings (`PR-001`..`PR-005`) were identified, all with `Low` overall Remediation Risk, and fixed in place (including adding `tests/test_compat_migration_rollback.py` to `scope_paths` via `aw ipd set`). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `E-04`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` item 4, `## Deferred / out of scope`, `## Scope check`, `V-04`, `scope_paths` | Excluded `tests/test_compat_migration_rollback.py` as synthetic-only; did not name `steps/r2-executability.md` as the replacement for deleted `plan-review-long/review-rubric.md` | Adds `tests/test_compat_migration_rollback.py` to `scope_paths` (via `aw ipd set`) to update live-manifest `test_surface_manifest_commands_preserved` (L181-188) while preserving synthetic `AliasDiagnostics` tests (L556-613), and redirects the 3 rubric tests to `.aw/system/workflows/plan-review/steps/r2-executability.md` | Check R1 & R4 Anti-Regression (`PR-001`, `PR-004`) |
| `E-01`, `E-03`, `## Proposed changes` items 1 & 3, `V-01`, `V-03` | Removed the 9 deleted `plan-review-long` entries from `.aw/system/managed-sections.json` without updating `sha256` digests for edited managed files | Requires refreshing `sha256` digests in `.aw/system/managed-sections.json` for `.aw/system/workflows/index.md`, `plan-review/plan-review.md`, and `templates/plans-README.md` | Check R4 Correctness (`PR-002`) |
| `E-02`, `E-04`, `## Proposed changes` items 2 & 4 | Left `migration_inventory.py::_command_disposition` `aliases` update and `tests/test_migration_inventory_shared.py` alias-test retargeting unspecified | Specifies removing `plan-review-long` from `_COMMAND_FAMILY`, setting `aliases = ()` for `plan-review` in `_command_disposition`, and retargeting alias-invariant tests in `tests/test_migration_inventory_shared.py` onto surviving `release-review-plan` | Check R4 Correctness (`PR-003`) |
| `## Goal`, `E-01`, `E-03`, `## Scope check`, `## Spec / documentation sync`, `OQ-01`, `V-05`, `## Approval and execution gate` | Omitted explicit `scope_paths` fence in gate, used unqualified `MD-4`/`AC-15`, and pinned `-k plan_review_long` filter in `V-05` | Adds `scope_paths` fence (`--scope-reason`/`--scope-ack`), qualifies `34var-nim29` citations, requires plain hyphens in user-facing doc edits, and updates `V-05` to behavioral proof (`tests/test_installer.py` + `tests/test_manifest.py`) | Check P & Check R2 Executability (`PR-004`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/63gij-nek86.jsonl` (`plan_role: child`, `order: 4`, `set: revsteps2`, `from_backlog: 43hiw-kiz68`, `from_spec: 34var-nim29`, `blocks_release: next`, `item_dependencies: executed:17wuj-buc76, executed:53kuj-pem47, executed:87poz-yew40`, 24 `scope_paths` after adding `tests/test_compat_migration_rollback.py`), plan file (5 `E-*` items across 2 task groups, 5 `V-*` items, 1 resolved non-blocking `OQ-01`).

1. Yes - retires the public `/plan-review-long` workflow, host command shims (`.claude/commands/`, `.opencode/commands/`), skills (`.agents/skills/`), `.aw/system/workflows/index.md` row, `.aw/system/managed-sections.json` entries, and `agent_workflows/migration_inventory.py` command family.
2. No - does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. Yes - cross-cutting retirement spanning 24 declared `scope_paths` across workflows, shims, skills, manifest, production modules, current docs, and 8 test suites.
4. Yes - `scope_paths` in `.aw/records/meta/63gij-nek86.jsonl` declares all 24 affected paths/globs (after adding `tests/test_compat_migration_rollback.py` under `PR-001`).
5. Yes - removing `plan-review-long` from `index.md` without reconciling `migration_inventory.py::_command_disposition`, `managed-sections.json` digests, and live-manifest tests (`test_compat_migration_rollback.py`, `test_migration_inventory_shared.py`) would break manifest checks and the test suite.

Tier: `complex`.

### Step R1

- Checked: Repository-wide `git grep -l plan-review-long` (30 non-record tracked files) and `git ls-files *plan-review-long*` (11 files), spec `34var-nim29` (MD-4, AC-15, Section 15 Order 07), backlog `43hiw-kiz68` (`graduated`), prerequisites `17wuj-buc76`, `53kuj-pem47`, and `87poz-yew40` (all `executed`), `.aw/system/managed-sections.json` (confirmed exact 9 `plan-review-long` entries AND confirmed `sha256` entries for `index.md`, `plan-review/plan-review.md`, and `templates/plans-README.md`), `agent_workflows/migration_inventory.py` (`_COMMAND_FAMILY` L209-214, `_command_disposition` L420-455, `check_completeness` L644), `agent_workflows/ipd_lint.py` (L2070, L2843), `agent_workflows/engine.py` (`build_install_plan` L1017, `install_into_repo` L8945), `tests/test_compat_migration_rollback.py` (L173-189 live manifest assertion vs L556-613 synthetic `AliasDiagnostics`), `tests/test_migration_inventory_shared.py` (L179-198, L414, L455, L1066), `tests/test_installer.py` (L1368 synthetic string literal), `tests/test_plan_review_step_files.py`, `tests/test_workflow_bodies_writing_standard.py`, `tests/test_plan_review_feasibility_rule.py`, `tests/test_v_item_evidence_durability.py`, `tests/test_v_item_demonstration_reachability.py`, and `tests/test_workflow_schema_compiler.py`. Fixed missing test file (`PR-001`), manifest digests (`PR-002`), inventory alias logic (`PR-003`), and rubric redirects (`PR-004`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (updated via `aw ipd set` to all 24 affected paths/globs including `tests/test_compat_migration_rollback.py`), `item_dependencies` (`executed:17wuj-buc76, executed:53kuj-pem47, executed:87poz-yew40` all verified `executed`), `SPEC-PLAN-TRACE` qualified citations (`34var-nim29 G1`, `34var-nim29 MD-4`, `34var-nim29 AC-15`), `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (clean, exit 0), runtime-demonstration reachability (`V-05` names `agent_workflows/engine.py::install_into_repo` invoked by `tests/test_installer.py`), re-derivation convention (removed binding `-k plan_review_long` filter from `V-05` under `PR-004`), and execution contract in `## Approval and execution gate` (added `scope_paths` fence with `--scope-reason`/`--scope-ack` under `PR-005`).

### Step R3

- Checked: File deletion scope strictly bounded to the 11 tracked `*plan-review-long*` paths; historical immutability preserved (`CHANGELOG.md`, `DECISIONS.md`, `.aw/records/` untouched); managed-sections manifest integrity preserved by refreshing `sha256` digests for modified managed files (`PR-002`). No secrets, credentials, or trust-boundary changes.

### Step R4

- Checked: Anti-regression across all 30 non-record references to `plan-review-long` (caught live-manifest failure in `tests/test_compat_migration_rollback.py:188` under `PR-001`, dangling alias in `migration_inventory.py:441-443` under `PR-003`, stale `sha256` hashes in `managed-sections.json` under `PR-002`, and rubric-file redirects to `steps/r2-executability.md` under `PR-004`), P16 behavioral scratch-repo installation test in `tests/test_installer.py` (`E-05`/`V-05`), right-sizing (5 E-items, single atomic retirement sweep), and truthful `## Spec / documentation sync` (no em/en dashes in user-facing doc edits).

### Step R5

- Checked: Eight reviewer viewpoints (`00-run-protocol.md#Review mindset: the eight reviewer personas`):
  1. **QA / QC**: Caught live-manifest test failure in `tests/test_compat_migration_rollback.py:188` (`PR-001`), stale `managed-sections.json` `sha256` hashes (`PR-002`), and dangling alias in `migration_inventory.py:441-443` (`PR-003`).
  2. **Testing & regression**: Ensured alias-invariant tests in `test_migration_inventory_shared.py` retarget onto `release-review-plan` rather than losing coverage (`PR-003`), rubric tests redirect to `steps/r2-executability.md` (`PR-004`), and `tests/test_manifest.py` is validated alongside `tests/test_installer.py`.
  3. **UI / UX**: Confirmed current user-facing docs (`README.md`, `ARCHITECTURE.md`, `docs/*`, `templates/plans-README.md`) point cleanly to `/plan-review` with zero em/en dashes.
  4. **Architect**: Verified single-source manifest/inventory/shim alignment with zero orphaned `plan-review-long` entries.
  5. **Software engineer**: Verified every file in `git grep -l plan-review-long` and `git ls-files *plan-review-long*` is accounted for in `scope_paths` or explicitly justified as historical/synthetic.
  6. **Power user**: Confirmed synthetic alias-deprecation machinery (`AliasDiagnostics`, workflow compiler) remains intact for future deprecations.
  7. **Novice**: Eliminates confusion between `/plan-review` and deprecated `/plan-review-long` in docs, shims, and `aw/SKILL.md`.
  8. **Stakeholder**: Delivers `34var-nim29 MD-4` and `AC-15` cleanly in one atomic pass.

### Step R6

- Checked: Evaluated decomposition in light of `IPD-Z603` advisories (24 work `scope_paths`, `E-01` 12 units, `E-03` 9 units; E-item count is 5, within <=5 guidance). Decision: **do not split**. Retiring `/plan-review-long` from `index.md` immediately affects shims, `managed-sections.json`, `migration_inventory.py`, and the 7 workflow/manifest test files; splitting the deletion across multiple child plans would break `main`'s test suite between merges. Keeping the atomic 5-item retirement intact as Order 04 of Set `revsteps2` is the minimal safe boundary.

### Step R7

- Checked: Cross-plan consistency across Set `revsteps2` (`86pac-diy28`, `79rov-coh11`, `72gor-hay50`, `34daj-tek48`, `63gij-nek86`, `26yaj-mek30`). Orchestrator `86pac-diy28` lists `63gij-nek86` at Order 04 with exact matching prerequisites (`executed:53kuj-pem47`, `executed:17wuj-buc76`, `executed:87poz-yew40`). Shared files with Order 05 (`26yaj-mek30`: `.aw/system/managed-sections.json`, `.aw/system/workflows/templates/plans-README.md`) touch disjoint entries/text and are serialized cleanly by isolated worktrees and the merge-and-revalidate gate; Orders 01 through 03 are completely disjoint.

### Step S5

- Checked: Pre-existing resolved open question `OQ-01` (non-blocking, managed-file pruning on `aw update` + AC-15 fresh install check) and all five findings (`PR-001`..`PR-005`, all `Low` overall Remediation Risk and fixed in place). One reversible choice (`D-1`: retargeting alias-invariant tests in `test_migration_inventory_shared.py` onto surviving `release-review-plan`) was recorded in `### Decisions`. Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | UNDER-SCOPE | R1 References / R4 Anti-Regression | `tests/test_compat_migration_rollback.py:173-189` (`test_surface_manifest_commands_preserved`), plan `## Project conventions discovered` (`L51`), `## Deferred / out of scope` (`L100`), `.aw/records/meta/63gij-nek86.jsonl` | Plan excluded `tests/test_compat_migration_rollback.py` from `E-04` and `scope_paths` as synthetic-only, but `test_surface_manifest_commands_preserved` (L181-188) reads the LIVE `.aw/system/workflows/index.md` via `engine.parse_manifest` and asserts `self.assertIn("plan-review-long", commands)`, which will fail as soon as `E-01` removes that row. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_compat_migration_rollback.py` to `63gij-nek86`'s `scope_paths` via `aw ipd set`, updated `E-04`, `## Findings`, `## Proposed changes` item 4, and `V-04` to update `test_surface_manifest_commands_preserved` (asserting `plan-review` present and `plan-review-long` retired), and narrowed `## Deferred / out of scope` to the synthetic `AliasDiagnostics` tests at L556-613 (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R4 Correctness / Manifest Integrity | `.aw/system/managed-sections.json` (`files` map entries for `.aw/system/workflows/index.md`, `plan-review/plan-review.md`, `templates/plans-README.md`), plan `E-01` (`L20`), `E-03` (`L32`), `V-01`, `V-03` | `.aw/system/managed-sections.json` tracks `sha256` digests for `.aw/system/workflows/index.md`, `.aw/system/workflows/plan-review/plan-review.md`, and `.aw/system/workflows/templates/plans-README.md` in addition to the 9 deleted `plan-review-long` entries. `E-01`/`E-03` instructed deleting the 9 entries without refreshing `sha256` hashes for the three modified managed files. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-03`, `## Proposed changes` items 1 & 3, `V-01`, `V-03`, and `V-05` to refresh `sha256` digests in `.aw/system/managed-sections.json` for all three edited managed files and validate with `tests/test_manifest.py` (recommendation strength: very strong). |
| PR-003 | HIGH | IN-SCOPE | R4 Correctness / Inventory | `agent_workflows/migration_inventory.py:212-213,441-443,644` (`_COMMAND_FAMILY`, `_command_disposition`, `check_completeness`), `tests/test_migration_inventory_shared.py:179-198,414,455`, plan `E-02` (`L25`), `E-04` (`L37`) | `_command_disposition` hardcodes `aliases = ("plan-review-long",)` on `cmd == "plan-review"`, which triggers a dangling-alias failure in `check_completeness` once `plan-review-long` is removed from `index.md`, and `tests/test_migration_inventory_shared.py` mutates/asserts `plan-review-long` as a live alias. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified removing `plan-review-long` from `_COMMAND_FAMILY`, emitting `aliases = ()` for `plan-review` in `_command_disposition`, and retargeting alias-invariant tests in `tests/test_migration_inventory_shared.py` onto surviving `release-review-plan` in `E-02`, `E-04`, and `## Proposed changes` items 2 & 4 (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / R4 Testing | `tests/test_plan_review_feasibility_rule.py:44`, `tests/test_v_item_evidence_durability.py:30`, `tests/test_v_item_demonstration_reachability.py:36`, plan `E-04` (`L37`), `V-05` (`L153`) | Three workflow tests read `REVIEW_RUBRIC_FILE = WORKFLOWS_DIR / "plan-review-long" / "review-rubric.md"` and `E-04` did not specify their replacement target (`.aw/system/workflows/plan-review/steps/r2-executability.md`), while `V-05` pinned a specific `-k plan_review_long` test name filter. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified redirecting `REVIEW_RUBRIC_FILE` in those three tests to `.aw/system/workflows/plan-review/steps/r2-executability.md` in `E-04` and `## Proposed changes` item 4, and rephrased `V-05` to demand behavioral scratch-repo install proof via `tests/test_installer.py` and `tests/test_manifest.py` (recommendation strength: strong). |
| PR-005 | MEDIUM | IN-SCOPE | R2 Executability / Check P | Plan `## Goal` (`L12`), `E-01` (`L20`), `E-03` (`L32`), `## Spec / documentation sync` (`L117`), `OQ-01` (`L126`), `## Approval and execution gate` (`L162`) | `## Approval and execution gate` omitted the `scope_paths` fence (`--scope-reason`/`--scope-ack`), prose used unqualified `MD-4`/`AC-15`, and `E-03` did not explicitly call out no em/en dashes for user-facing doc edits. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the `scope_paths` fence (`--scope-reason`/`--scope-ack`, no STOP-on-scope wording) to the gate, qualified `34var-nim29` citations, and added the plain-hyphen / no-em-or-en-dash requirement to `E-03` and `V-03` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should alias-invariant mutation tests in `tests/test_migration_inventory_shared.py` (L179-198) be updated after `plan-review-long` is removed from the live manifest? | Retarget those alias-invariant checks onto the surviving live alias `release-review-plan` while asserting `plan-review` has `aliases = ()`. | Deleting the alias-invariant tests (loses regression protection on `check_completeness` alias validation) or keeping `plan-review-long` in `_COMMAND_FAMILY` (contradicts retirement). | `agent_workflows/migration_inventory.py:210-213,416-417,644`, `tests/test_migration_inventory_shared.py:179-198`. | yes |
