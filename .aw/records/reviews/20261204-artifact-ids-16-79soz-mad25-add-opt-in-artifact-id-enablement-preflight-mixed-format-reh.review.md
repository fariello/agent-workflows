---
subject: 79soz-mad25
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79soz-mad25.jsonl; use `aw show 79soz-mad25`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 79soz-mad25

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-16-79soz-mad25-add-opt-in-artifact-id-enablement-preflight-mixed-format-reh.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | used `"id6"`/`"id10"` mode values without defining them | defines `artifact_ids.issuance_mode` and its two values on first use | undefined terms |
| E-02 first sub-bullet | cited `tests/test_migrate_cli.py:79` | cites `tests/test_migrate_cli.py::_run_cli_inproc` | bare line offset has no durable anchor (`IPD-C801`) |
| `## Scope check` Under-scope | "none" | names the three missing paths and the resulting 11-file size | the old claim was false |
| Execution contract item 1 | "three `.spec.md` files" | "four `.spec.md` files" | `53kus-woy60` amendment added |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 79soz-mad25` (8 work `scope_paths` plus the plan file, `item_dependencies: executed:70xom-bav38`), 5 E-items in 1 task group, orchestrator `12cub-gaj65` row 16.
1. Yes: adds a public CLI leaf (`aw migrate artifact-ids`), writes a configuration key (`artifact_ids.issuance_mode` in `.aw/config/project.json`), and amends four implemented specs.
2. No guarded module is edited, but the leaf writes committed repository policy and must respect the integration lock and the cross-worktree allocation lock.
3. Moderately cross-cutting: one new module, `cli.py`, `command_surface.py`, `engine.py`, quickstart docs, and four specs.
4. Partly: 8 work files are listed; three required paths are not (F-01, F-02, F-06), now named with `--scope-reason` instructions.
5. A wrong toggle could start minting the new format on a repository that is not ready, or race a concurrent mint; both are now fenced (F-04, F-05).
- AW-TIER: standard

### Step R1

- Checked: `agent_workflows/migrations/chain.py` (`CURRENT_METADATA_SCHEMA` 70, `_resolve_project_json` 99, `read_metadata_schema` 110, `write_metadata_schema` 166-198, `MIGRATIONS` 378, `pending_migrations` 389); `agent_workflows/cli.py` (`_COMMAND_SUMMARY["migrate"]` 640, `p_migrate_group` 6047-6066 with dests `migrate_dry_run`/`migrate_apply`, `migrate_sub` 6080, `_add_commit_flags` 1214, `_run_migrate_bare` 21318, dispatch 23106-23113); `agent_workflows/migrations/m0001_preflight.py` (`_check_worktree` 100, `_check_uncommitted_records` 171, `_check_integration_lock` 274, `check_preflight` 440); `agent_workflows/platform_lock.py::acquire` 553; `agent_workflows/artifact_naming.py::identity_parts` 303; `agent_workflows/command_surface.py` `migrate`/`migrate metadata` declarations 849-882; `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` 6599 (byte-identical to `.aw/QUICKSTART.md`, checked with `diff`); `agent_workflows/placement_switch.py` 1515-1535; spec `76yeh-wib20` R6 and AC-6; specs `39zak-xis24`, `45xew-rij49`, `30dir-bok93`, `53kus-woy60` at the cited lines.
- Helpers from pending prerequisites (`93day-tot39`: `is_valid_artifact_id`, `is_valid_id10`; `77wuy-hek50`: `get_artifact_id_issuance_mode`, `ARTIFACT_IDS_POLICY_KEY`, `ARTIFACT_ID_ISSUANCE_MODES`, `artifact_allocation_lock`, `ArtifactIdAllocationError`, `allocate_and_create`, `validate_mnemonic_set_id`) are defined in those plans and are transitive prerequisites through `executed:70xom-bav38`. No finding.
- `agent_workflows/migrations/artifact_ids.py` and `tests/test_artifact_id_transition.py` do not exist yet; both are created by this plan.

### Step R2

- Checked: E/V bijection (E-01..E-05 to V-01..V-05), scope fence, prerequisite gate, V-item reachability.
- F-01: the new leaf had no `CommandDeclaration`, which fails `tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves`.
- F-07: E-01 did not name the parser wiring points or how the leaf's flags avoid the group-level `--apply`/`--dry-run`.
- F-09: V-items lacked evidence for the new declaration, the quickstart byte match, and the `53kus-woy60` amendment.

### Step R3

- Checked: check-then-write race on `project.json`, linked-worktree and lane behavior, stale-preview path, malformed values.
- F-04: no lock was named; a concurrent `--apply`/`--pause` or `allocate_and_create` could observe a half-applied mode. E-01 now holds `artifact_allocation_lock` across the recheck and the write.
- F-05: preflight condition (5) said "reuse `m0001_preflight`" without saying which conditions. Calling `check_preflight` whole would refuse whenever runner lanes are active (LANES) or records are uncommitted (UNCOMMITTED), neither of which makes a mode toggle unsafe. E-01 now reuses only `_check_worktree` and `_check_integration_lock`, without force.
- F-08: `--apply` without `--preview-token` was unspecified, which would let `--apply` skip the R6.3 stale-state check. Now a usage error.

### Step R4

- Checked: anti-regression, installer parity, spec sync, KISS.
- F-02: `.aw/QUICKSTART.md` is emitted from `engine._QUICKSTART_TEMPLATE`, and uninstall removes it only on a byte match. Editing only the copy would keep the docs out of new installs and make uninstall treat the file as user-edited.
- F-03: E-02 omitted AC-6 items: `aw show` resolution, the malformed-mode warning with `id6` fallback, and mnemonic `<setid>` enforcement staying active after `--pause` (R6.4).
- F-06: spec `53kus-woy60` states that `aw specs new` takes no `--set` and that a standalone spec's setid is its id6; Order 14 `51sup-roz29` makes both false, and no Set plan amends it.
- F-10: E-03 gave no edit sites in the three specs; it now names them and the dated-amendment convention.

### Step S5

- Checked: plan `## Open questions` ("None blocking") and every finding.
- All findings fixed with bounded planning edits. The design choices (D-1..D-4) follow from spec `76yeh-wib20` R6 and repository evidence; none needs a human decision.

### Pass 2

- Re-read the revised plan. `aw ipd lint --phase review-finalize` exits 0 (`clean`); one advisory remains (`IPD-Z603`, E-04 names 9 test units), accepted because E-04 is a single run-the-suites step. E/V ids, checkbox states, headings, and execution states are unchanged.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | high | under-scope | executability | `agent_workflows/command_surface.py::COMMAND_INVENTORY` (`migrate metadata` ~866); `tests/test_command_surface_declarations.py::test_zero_undeclared_parser_leaves` | New `migrate artifact-ids` leaf had no declaration, so the core suite would fail | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 adds the declaration (mutation, preview, confirmation, exit 0/1/2); `--scope-reason` for `command_surface.py`; tests added to E-04/V-01 |
| F-02 | high | under-scope | anti-regression | `agent_workflows/engine.py::_QUICKSTART_TEMPLATE` ~6599, `collect_scaffold_members` ~7721; `agent_workflows/placement_switch.py` ~1515-1535 | Editing only `.aw/QUICKSTART.md` breaks installer parity and uninstall cleanup | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 edits the template identically; V-03 pastes a `diff` exit 0 and the parity tests |
| F-03 | medium | under-scope | spec conformance | spec `76yeh-wib20` AC-6, R6.4 | Rehearsal omitted `aw show`, malformed-mode fallback, and post-pause mnemonic enforcement | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-02 and V-02 cover each |
| F-04 | medium | in-scope | reliability | `77wuy-hek50` E-02 `artifact_allocation_lock`; plan E-01 | No lock across check-then-write of `issuance_mode` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 holds the allocation lock (bounded poll) across recheck and atomic write; timeout is exit 1 |
| F-05 | medium | in-scope | correctness | `agent_workflows/migrations/m0001_preflight.py` `check_preflight` 440, `_check_worktree` 100, `_check_integration_lock` 274 | "Reuse `m0001_preflight`" was ambiguous; full reuse would refuse routinely on lanes/uncommitted records | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 reuses WORKTREE and LOCK only, no force, own remedy text; E-02 tests both refusals |
| F-06 | medium | under-scope | spec sync | `.aw/records/specs/implemented/20260910-sharedtopic-01-53kus-woy60-setid-shared-topic-label-and-type-scoped-resolution.spec.md` ~189-193 | `53kus-woy60` contradicts Order 14 behavior and no Set plan amends it | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 adds a dated amendment; scope fence and spec-sync section updated |
| F-07 | low | in-scope | executability | `agent_workflows/cli.py` ~6050-6066, ~6080, ~23106, `_add_commit_flags` 1214 | Wiring points and flag dests unnamed; group `--apply` could be misread as enabling | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-01 names each site, own dests, and the commit offer; E-02 tests `aw migrate --apply artifact-ids` |
| F-08 | low | in-scope | security | spec `76yeh-wib20` R6.3 | `--apply` without a token would bypass the stale-preview check | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Token required for `--apply` (exit 2 when absent) |
| F-09 | low | in-scope | testing | plan V-01, V-03, V-04, V-05 | V-items lacked evidence for the new edits | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | V-items and `## Required tests / validation` extended |
| F-10 | low | in-scope | executability | `39zak-xis24` ~40-55, `45xew-rij49` ~30/~548, `30dir-bok93` ~252 | E-03 named no edit sites in the specs | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | E-03 lists passages and the `AMENDED` convention |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Which `m0001_preflight` conditions gate the toggle? | WORKTREE and integration LOCK, no force | Full `check_preflight` (refuses on lanes/uncommitted records the toggle never rewrites) | The toggle rewrites no records; dual-format readers keep lane records valid | yes |
| D-2 | Does `--pause` run readiness checks? | Only `project.json` validity and worktree/lock safety | Full preflight (could block reverting when a reader breaks) | Reverting to `id6` is the safe direction and must stay available | yes |
| D-3 | Is `--preview-token` required for `--apply`? | Yes, usage error when absent | Optional token (skips R6.3 stale-state refusal) | Spec `76yeh-wib20` R6.3 | yes |
| D-4 | How to add paths missing from `scope_paths`? | `--scope-reason` per path in the execution contract | Edit the metadata log (no `aw` verb sets `scope_paths`; hand edits forbidden) | Existing finalize contract allows justified extra paths | yes |
