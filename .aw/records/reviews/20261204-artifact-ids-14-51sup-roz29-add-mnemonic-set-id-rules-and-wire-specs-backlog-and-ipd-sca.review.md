---
subject: 51sup-roz29
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/51sup-roz29.jsonl; use `aw show 51sup-roz29`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 51sup-roz29

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-14-51sup-roz29-add-mnemonic-set-id-rules-and-wire-specs-backlog-and-ipd-sca.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern`, `## Scope`, `E-01`, `E-02`, `## Findings` | Used bare symbol names (`mint_id6`, `specs.run_new`, `backlog.run_new`, `ipd_authoring.run_scaffold`, `build_clustered_name`) and ellipsis `forbidden_ids=...` | Standardized to `path::Symbol` citations and replaced `forbidden_ids=...` with the explicit union of `core.global_artifact_ids(repo_root)`, `existing_ids`, and `{allocated_id}` | `steps/p-proofread.md` Section 11.1 citation form and technical writing standard requirement 5 (explicit meaning) |
| `## Proposed changes` | Linear 4-node Mermaid flowchart with no branches | Branching Mermaid flowchart covering raw `--set` validation, explicit clustered `--path` vs. `allocate_and_create`, omitted `--set` derivation, and containment/overwrite before `artifact_meta.create` | Technical writing standard requirement 12(b), 12(d), 12(e) (branching flow matching normative text) |
| `.aw/records/meta/51sup-roz29.jsonl` (`short_description`) | Claimed `51sup-roz29` adds pure mnemonic setid helpers in `artifact_naming` | Updated via `aw describe 51sup-roz29 --apply` to describe creator/CLI wiring and aligned spec tests | `artifact_naming` helpers belong to Order 13 (`77wuy-hek50`), not `51sup-roz29` (`F-04`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 51sup-roz29` (initially 7 work `scope_paths` plus plan file = 8 paths, updated to 8 work `scope_paths` plus plan file = 9 paths; `item_dependencies: executed:77wuy-hek50`, `from_spec: 76yeh-wib20`), 4 E-items in 1 task group.
1. Yes: adds `--set <mnemonic>` to `aw specs new`, updates CLI help on `aw specs new` and `aw backlog new`, changes default `<setid>` on `aw specs new` and `aw backlog new` from the artifact ID to a derived letter-first mnemonic, and enforces mnemonic `<setid>` validation across `aw specs new`, `aw backlog new`, and `aw ipd scaffold`.
2. No: does not touch private-data, commit-lock, worktree-isolation, merge-to-main, or sandbox-guard modules (though it preserves destination containment in `agent_workflows/specs.py::run_new` and staged-records containment in `agent_workflows/ipd_authoring.py::run_scaffold`).
3. No: 4 E-items in 1 task group across 4 related creator/CLI modules and 4 test files (8 work files, matching `IPD-Z603`).
4. Yes: all 8 work files plus the plan file are declared in `scope_paths` in `.aw/records/meta/51sup-roz29.jsonl` after adding `tests/test_cutover_log_cli_creators_and_find.py`.
5. Yes: an error in allocation locking, raw `--set` validation, `ArtifactIdAllocationError` handling, destination containment, or explicit clustered `--path` vs. minting branches could break existing creator tests, bypass path containment, or emit colliding/invalid `<setid>` records.

AW-TIER: complex

### Step R1

- Checked: `agent_workflows/specs.py::run_new`, `agent_workflows/backlog.py::run_new`, `agent_workflows/ipd_authoring.py::run_scaffold`, `agent_workflows/ipd_authoring.py::_setid_length_guard`, `agent_workflows/cli.py` (`p_specs_new`, `p_backlog_new`, `p_ipd_scaffold`), `agent_workflows/config.py::validate_setid_length_for_authoring`, `agent_workflows/artifact_naming.py::build_clustered_name`, `agent_workflows/plans_refs.py`, governing spec `76yeh-wib20` (R1, R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5), sibling plans `12cub-gaj65`, `66bit-yoh27`, `77wuy-hek50`, `70xom-bav38`, superseded `57wuc-fon53` review record, and existing test suites (`tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_cutover_log_cli_creators_and_find.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_backlog.py`, `tests/test_ipd_authoring.py`, `tests/test_writers_create_summary.py`, `tests/test_specs_status_dirs.py`, `tests/test_history_date_clock.py`).
- Confirmed `allocate_and_create`, `ArtifactIdAllocationError`, `config.validate_setid_for_authoring`, and `artifact_naming.derive_mnemonic_set_id` are defined by direct prerequisite Order 13 (`77wuy-hek50`), which is declared in `item_dependencies: executed:77wuy-hek50`.
- Found `F-01`: `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields:123` asserts `assert spec_st.set_id == spec_st.id6` for `aw specs new --slug new-spec --apply` and was missing from `51sup-roz29`.
- Found `F-02`: `agent_workflows/cli.py:7351` (`p_backlog_new` `--set` help) still reads `"Set id (default: a singleton from the item id)."` and `agent_workflows/cli.py:7864-7868` (`p_specs_new`) still names `"- Id:"` metadata and `id6`-as-`<setid>`.
- Found `F-04`: `.aw/records/meta/51sup-roz29.jsonl:1` `short_description` still claimed `51sup-roz29` adds pure helpers in `artifact_naming` (owned by `77wuy-hek50`).
- Found `F-05`: `tests/test_specs_date_containment.py:364` passes `--slug conforming-spec` (15 chars, clamping to 14-char word boundary `"conforming"` under `derive_mnemonic_set_id`), and `tests/test_usage_refusal_agent_record.py` exercises all early refusal arms including `_invoke_specs_unreachable_containment`.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0) and `aw ipd lint --phase review-finalize --agent` (clean, exit 0); E/V 1:1 bijection (`E-01..E-04` -> `V-01..V-04`); `scope_paths` (9 paths: 8 work files + plan file); `item_dependencies` (`executed:77wuy-hek50`); qualified `76yeh-wib20` citations on all `E-*` and `V-*`; V-item reachability; execution contract (all 5 clauses present with conditional runner/standalone finalize and non-STOP scope fence).
- Verified all V-item evidence demands are reachable by construction via named CLI help commands and pytest targets created or updated in `E-01..E-03`.
- Strengthened `E-03`, `## Required tests / validation`, `V-01`, `V-02`, `V-03`, and `V-04` to include `tests/test_cutover_log_cli_creators_and_find.py` and `tests/test_usage_refusal_agent_record.py` and concrete per-behavior assertions (including `ArtifactIdAllocationError`, raw trailing-newline `--set`, explicit clustered `--path` `--set == plan_id`, and `id6`-mode own-ID non-collision).

### Step R3

- Checked: trust-boundary input validation on `--set` (raw unstripped value before `validate_setid_for_authoring`), path containment in `agent_workflows/specs.py::run_new:1415-1432` and `agent_workflows/ipd_authoring.py::run_scaffold:714-719`, lock-guarded TOCTOU prevention via `allocate_and_create`, `ArtifactIdAllocationError` fail-closed handling without partial writes, and dry-run non-mutation.
- Fixed in `F-03`: required passing raw unstripped `--set` to `validate_setid_for_authoring` (preventing `.strip()` from masking trailing newlines), required preserving `specs.py::run_new`'s destination-containment guard before `artifact_meta.create` on both dry-run and `--apply`, required explicit `ArtifactIdAllocationError` exit-2 handling in all three creators, and eliminated `id6`-mode `own_id == set_id` collisions by excluding explicit `--set` from allocation and excluding `allocated_id` during mnemonic derivation.

### Step R4

- Checked: correctness/data integrity, KISS/single source of truth (`GUIDING_PRINCIPLES.md` P6, P8), anti-regression invariants, testing (`GUIDING_PRINCIPLES.md` P16, zero `inspect`/`ast` checks), right-sizing/conceptual density (4 E-items, 8 work files), and `## Spec / documentation sync`.
- Fixed `F-01`, `F-02`, `F-03`, `F-04`, and `F-05` in place: aligned all three existing `aw specs new` tests, updated `p_backlog_new` and `p_specs_new` help text (zero em/en dashes), made all three `run_scaffold` path branches explicit (never re-minting when an explicit clustered `--path` already supplies `plan_id`), and updated `short_description`.

### Step R5

- Checked: all eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- QA/QC and Testing/Regression caught `tests/test_cutover_log_cli_creators_and_find.py:123`, `tests/test_usage_refusal_agent_record.py::_invoke_specs_unreachable_containment`, and the 15-char `"conforming-spec"` -> `"conforming"` clamping detail in `tests/test_specs_date_containment.py:364`.
- Architect and Software Engineer caught the `id6`-mode `own_id` collision window, unspecified `forbidden_ids=...`, missing `ArtifactIdAllocationError` handlers, and the non-minting explicit clustered `--path` branch in `ipd_authoring.py::run_scaffold`.
- UI/UX, Power User, and Novice caught the stale `p_backlog_new` `--set` help text (`cli.py:7351`), stderr routing for 15-24 char `--set` warnings under `--agent`/`--json`, and stale `short_description`.

### Step R6

- Checked: decomposition and sizing (`steps/r6-decomposition.md`).
- Adding `tests/test_cutover_log_cli_creators_and_find.py` brings `51sup-roz29` to 8 work files across 4 E-items in 1 task group, right at `IPD-Z603`'s 8-work-file guideline and cleanly partitioned from `77wuy-hek50` (Order 13) and `70xom-bav38` (Order 15). No split needed.

### Step R7

- Checked: Set `artifact-ids` orchestrator `12cub-gaj65`, prerequisite `77wuy-hek50` (Order 13), reader sibling `66bit-yoh27` (Order 08), downstream `70xom-bav38` (Order 15), and `79soz-mad25` (Order 16).
- Confirmed exact interface alignment with `77wuy-hek50`: consumes `artifact_core.allocate_and_create`, `artifact_core.ArtifactIdAllocationError`, `config.validate_setid_for_authoring`, and `artifact_naming.derive_mnemonic_set_id`; `item_dependencies: executed:77wuy-hek50` matches `12cub-gaj65`'s table.
- Noted cross-plan observation for Order 15 (`70xom-bav38`): `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields:146` asserts `rel_st.set_id == rel_st.id6` for `aw releases new`, which will need alignment in `70xom-bav38` (left untouched here to respect `51sup-roz29`'s scope and avoid concurrent-lane conflicts on `70xom-bav38`'s metadata log; documented in `51sup-roz29` `## Deferred / out of scope`).

### Step S5

- Checked: `## Open questions` ("None blocking") and all five findings (`F-01` through `F-05`).
- All five findings had Low Remediation Risk and were fixed directly from verified repository evidence. Recorded reversible judgement calls `D-1` through `D-3` below. No human decision is required (`questions[]` is empty).

### Pass 2

- Re-read the complete revised plan after updating `scope_paths` (`tests/test_cutover_log_cli_creators_and_find.py`) and `short_description`, per `steps/s6-rereview.md` Rule 1.
- Re-ran `aw ipd lint --phase review-finalize --agent`: exit 0 (`outcome: clean`, `findings: 0`). Front-matter values, H2 order, E/V IDs, checkbox states, and `Execution state` values are preserved.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | HIGH | UNDER-SCOPE | testing | `tests/test_cutover_log_cli_creators_and_find.py::test_cli_creators_populate_log_fields:123` (`assert spec_st.set_id == spec_st.id6`); `.aw/records/meta/51sup-roz29.jsonl` `scope_paths` | Plan aligned only 2 of the 3 existing `aw specs new` tests that pin `set_id == id6`, omitting `test_cli_creators_populate_log_fields:123` which fails bare `python3 -m pytest` once `specs.run_new` emits mnemonic `<setid>` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_cutover_log_cli_creators_and_find.py` to `scope_paths` (8 work files total), `## Scope`, `E-03`, `E-04`, `## Required tests / validation`, `V-01`, `V-03`, and `V-04`, aligning line 123 to `new-spec` while deferring line 146 (`releases new`) to `70xom-bav38` (recommendation strength: very strong) |
| F-02 | MEDIUM | IN-SCOPE | UX / doc sync | `agent_workflows/cli.py:7351` (`p_backlog_new` `--set` help: `"Set id (default: a singleton from the item id)."`); `agent_workflows/cli.py:7864-7868` (`p_specs_new` description) | `E-01` updated `p_specs_new` help text but missed `p_backlog_new`'s `--set` help text, which becomes false once `backlog.run_new` derives a mnemonic `<setid>`, and left `p_specs_new`'s `"- Id:"` wording unspecified | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `## Spec / documentation sync`, `V-01`, and `V-02` to update both `p_specs_new` and `p_backlog_new` `--set` help strings (zero em/en dashes) inside already-scoped `agent_workflows/cli.py` (recommendation strength: strong) |
| F-03 | HIGH | IN-SCOPE | correctness / security | `agent_workflows/specs.py::run_new:1393-1475`; `agent_workflows/backlog.py::run_new:1155-1352`; `agent_workflows/ipd_authoring.py::run_scaffold:454-738`; `tests/test_specs_date_containment.py:528-617`; `tests/test_usage_refusal_agent_record.py:352-376`; spec `76yeh-wib20` R2.1, R2.3, R2.4, R3.3-R3.5 | Four contract gaps: `forbidden_ids=...` was unspecified and allowed `id6`-mode `own_id == set_id` collisions; missing raw-unstripped `--set` requirement (trailing newlines); missing `ArtifactIdAllocationError` exit-2 handling across all three creators; missing explicit preservation of `specs.run_new` containment check inside `allocate_and_create` and `ipd_authoring.run_scaffold`'s non-minting explicit clustered `--path` branch | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Specified exact `forbidden_ids` and `existing` unions, raw unstripped `--set` validation before locking, stderr routing for warning notes under `--agent`/`--json`, `ArtifactIdAllocationError` exit-2 handling, `specs.run_new` containment preservation on dry-run and apply, and all three `run_scaffold` path branches in `E-01`/`E-02`, with behavioral tests in `E-03` and `V-01`/`V-02` (recommendation strength: very strong) |
| F-04 | MEDIUM | IN-SCOPE | metadata / cross-plan | `.aw/records/meta/51sup-roz29.jsonl:1` (`short_description`: `"Add pure mnemonic setid helpers in artifact_naming..."`); `77wuy-hek50` `E-01`; `51sup-roz29` `## Scope` | Stale `short_description` in `.aw/records/meta/51sup-roz29.jsonl` claimed `51sup-roz29` adds pure helpers in `artifact_naming`, contradicting `51sup-roz29`'s `## Scope` and `77wuy-hek50`'s ownership of `agent_workflows/artifact_naming.py` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `short_description` via `aw describe 51sup-roz29 --apply` to accurately summarize creator/CLI wiring and aligned spec tests (recommendation strength: strong) |
| F-05 | LOW | IN-SCOPE | references / writing | `51sup-roz29` `## Concern`, `E-01`..`E-03`, `## Proposed changes`, `## Required tests / validation`; `tests/test_specs_date_containment.py:354,364`; `tests/test_usage_refusal_agent_record.py:295-955` | Bare symbol citations instead of `path::Symbol`, omitted `tests/test_usage_refusal_agent_record.py` from targeted validation, unspecified alignment for `test_specs_date_containment.py` (`mint_id6` patch and 15-char `"conforming-spec"` -> `"conforming"` clamping), and linear Mermaid flowchart | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Standardized `path::Symbol` citations, added `tests/test_usage_refusal_agent_record.py` to targeted validation and `V-01`/`V-02`, specified `test_specs_date_containment.py` alignment in `E-03`, and replaced the linear flowchart with a branching creator decision flow matching the text (recommendation strength: medium) |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `51sup-roz29` handle the third breaking `aw specs new` assertion at `tests/test_cutover_log_cli_creators_and_find.py:123` (`F-01`)? | Add `tests/test_cutover_log_cli_creators_and_find.py` to `51sup-roz29`'s `scope_paths` (8 work files total, within `IPD-Z603`) and update line 123 while leaving line 146 (`releases new`) to Order 15 `70xom-bav38` | Leave it out (guarantees bare `python3 -m pytest` fails in `E-04`) or also change `releases new` at line 146 (out of scope; `releases.py` belongs to `70xom-bav38`) | `tests/test_cutover_log_cli_creators_and_find.py:123,146`; `12cub-gaj65` child table | yes |
| D-2 | Should `51sup-roz29` append a same-status note to `70xom-bav38` from this review lane regarding `tests/test_cutover_log_cli_creators_and_find.py:146`? | Record the cross-plan hand-off in `51sup-roz29`'s `## Deferred / out of scope` and review record `### Step R7` without modifying `.aw/records/meta/70xom-bav38.jsonl` | Edit `.aw/records/meta/70xom-bav38.jsonl` inside `51sup-roz29`'s isolated review lane (risks merge conflict with parallel `70xom-bav38` review lane and violates single-plan review commit scoping) | `steps/s7-finalize.md:104`; isolated parallel review-sweep lane protocol | yes |
| D-3 | How should `specs.run_new`, `backlog.run_new`, and `ipd_authoring.run_scaffold` prevent `id6`-mode `own_id == set_id` collisions (`F-03`)? | Pass `{explicit_set}` into `allocate_and_create(..., existing=...)` when `--set` is explicit, and call `derive_mnemonic_set_id` inside `allocate_and_create`'s callback with `forbidden_ids` set to the union of `global_artifact_ids`, `existing_ids`, and `{allocated_id}` when `--set` is omitted | Derive `<setid>` before allocation without excluding `allocated_id` (leaves a window where an all-letter `id6` equals the derived or explicit `<setid>`) | spec `76yeh-wib20` R2.3, R2.4; `77wuy-hek50` E-01, E-03 | yes |
