---
subject: 70xom-bav38
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/70xom-bav38.jsonl; use `aw show 70xom-bav38`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 70xom-bav38

## Subject-Path

.aw/records/plans/pending/20261204-artifact-ids-15-70xom-bav38-wire-remaining-artifact-minters-standalone-rename-mnemonics.ipd.md

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Concern` | Did not define `id10` before `## Goal` / `E-01..E-03` used it | Defined `MNCuVCu-CuVCuMN` (`id10`) on first use in `## Concern` | Technical writing standard requirement 1 (define acronyms/labels on first use) |
| `## Scope` | Claimed "Covers Order `03b` of orchestrator `12cub-gaj65` replanning" | Replaced with "Covers Order `15` of orchestrator `12cub-gaj65`" | Orchestrator `12cub-gaj65` assigns `70xom-bav38` Order `15`, not `03b` |
| `E-01`, `E-02`, `## Project conventions discovered` | Used bare line numbers `(line 366)`, `(lines 998, 1012)` and `tests/...:178` | Replaced with `path::Symbol` anchors throughout | Section 11.1 code citation rule (`IPD-C801`) |
| `## Proposed changes` Mermaid diagram | Listed 4 minters and generic rename/check labels | Aligned node labels with the 5 minters + `ipd_authoring` backfill, `artifact_rename`/`check_engine` `RULE_SPECS`, and 3 aligned test files | Technical writing standard requirement 12(e) (diagram matches text) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `aw show 70xom-bav38` (originally 7 work `scope_paths` + plan, updated via `artifact_meta.append` to 11 work `scope_paths` + plan; `item_dependencies: executed:51sup-roz29`; `from_spec: 76yeh-wib20`; review note from `66bit-yoh27` at seq 7), 4 E-items in 1 task group.
1. Yes: changes generated filenames and `set` metadata fields of `aw releases new`, `aw prompts new`, `aw research new`/`new-comparison`, `aw walkthrough new`, promoted backlog items, and `aw rename --to-id6` (requiring alignment of 10 existing test assertions across 3 test files), enforces mnemonic `<setid>` rules on `aw rename --set` and `aw group --set`, and adds a new repository check rule `check.setid-mnemonic` in `check_engine.RULE_SPECS`.
2. No: none of the seven production modules guard private data, commits, worktree isolation, merges to main, or the sandbox (cross-worktree lock scoping in `artifact_rename` and `research_cmd` is audited under R3/R4).
3. Yes: touches 7 production modules spanning three subsystems (artifact creators + backfill, rename/group engine, and a new `check_engine` rule) plus 3 aligned test files and 1 new test file (11 work files).
4. Partially as authored: `scope_paths` omitted the 3 existing test files pinning `set == id6` and `agent_workflows/ipd_authoring.py` (carried from `66bit-yoh27`); all four were added to `scope_paths` via `artifact_meta.append`.
5. Yes: a mistake in `artifact_rename._fields_for_to_id6_create` (writing `set=inject_id6` while filename uses derived mnemonic), lock release before `git mv` / `_write_planned_research_file`, missing `RULE_SPECS` registration, or failing to grandfather pre-cutover / inherited companion `.review.md` & walkthrough `<setid>` values would cause `meta.filename-set-drift`, TOCTOU duplicate-ID races, or `aw check` regressions on existing corpora.
- AW-TIER: complex

### Step R1

- Checked: every cited symbol and line across `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/check_engine.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/migrations/m0001_renames.py`, `agent_workflows/migrations/m0001_convert.py`, spec `76yeh-wib20` (R1, R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5), orchestrator `12cub-gaj65`, sibling plans `77wuy-hek50`, `51sup-roz29`, `66bit-yoh27`, `79soz-mad25`, and tests (`test_prompts_new.py`, `test_spec_id6_filenames.py`, `test_cutover_log_selectors_and_rename.py`, `test_releases.py`, `test_prompts_set_surface.py`, `test_backlog_log_format.py`, `test_artifact_refs_rewrite.py`).
- Every cited line resolved to the named function; `artifact_core.allocate_and_create`, `allocate_artifact_id`, `artifact_allocation_lock`, `config.validate_setid_for_authoring`, `KNOWN_FEATURE_CUTOVERS["mnemonic_setid"]`, and `artifact_naming.derive_mnemonic_set_id` / `validate_mnemonic_set_id` / `is_grandfathered_legacy_setid` are defined by Order 13 `77wuy-hek50` (`77wuy-hek50` -> `51sup-roz29` -> `70xom-bav38`).
- Whole-repo `rg -n "mint_id6|generate_id6" agent_workflows/` confirmed that once `70xom-bav38` absorbs `ipd_authoring.backfill_plan_ids` / `_backfill_id`, zero live legacy-only mint sites remain outside one-time pre-v2 `m0001` migration helpers (`artifact_adopt.plan_adoption` delegates to `research_cmd.plan_new`).
- F-08: replaced stale `Order 03b`, defined `id10`, and converted bare line citations to `path::Symbol`.

### Step R2

- Checked: E/V bijection (`E-01..E-04` to `V-01..V-04`), updated `scope_paths` (11 work files + plan), `item_dependencies` (`executed:51sup-roz29`), qualified `76yeh-wib20` citations, execution contract (all 5 clauses with conditional finalize ownership and no `STOP` clause on scope), and V-item reachability.
- F-01: three existing core test files (`tests/test_prompts_new.py`, `tests/test_spec_id6_filenames.py`, `tests/test_cutover_log_selectors_and_rename.py`) pin `set == id6` across 10 assertions and would fail bare `python3 -m pytest` unless aligned in `70xom-bav38`.
- F-07: `## Required tests / validation`, V-01, and V-02 omitted existing regression suites for `set_records`, `artifact_rename --to-id6`, and `ipd_authoring` backfill, and E-03 lacked concrete per-module behavioral assertions.

### Step R3

- Checked: lock scoping and TOCTOU safety across `releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, `ipd_authoring.py`, and `artifact_rename.py`, dry-run non-mutation, and input validation ordering before locking.
- F-02 & F-04: releasing `artifact_allocation_lock` inside `research_cmd._mint_research_id6`/`_mk` before `_write_planned_research_file`, or inside `artifact_rename.run_rename_generic` before `git_mv` + `_meta.create`, would re-open the TOCTOU duplicate-ID race spec `76yeh-wib20` R3.3 closes; both now hold `artifact_allocation_lock` across the write transaction on `--apply` and validate inputs before locking (and claim nothing on dry-run).

### Step R4

- Checked: correctness, concurrency, anti-regression, KISS, spec/doc sync (`79soz-mad25` owns docs/spec sync), and right-sizing.
- F-02: `artifact_rename._fields_for_to_id6_create:719` fell back to `fields["set"] = inject_id6` (would cause `meta.filename-set-drift`), `compute_target_name:154` ignored explicit `new_set`/`new_order` on legacy-timestamp names, and `run_rename_generic` / `run_group_generic:1447` did not validate `--set` via `validate_setid_for_authoring`.
- F-03: `check_engine.py` needed `RULE_SPECS["check.setid-mnemonic"]` registration, full-sweep seam wiring beside `check_setid_length`, checking both log-backed `st_obj.set_id` and filename `<setid>`, non-duplication with pure length findings, and spec `76yeh-wib20` R2.6 grandfathering of both pre-cutover digit-leading/six-character records and inherited `.review.md`/walkthrough subject `<setid>`s.
- F-04 & F-05: `research_cmd.plan_new` raw `slug_k` fallback, `plan_new_comparison::_mk` hardcoded `generate_id6`, `releases._create_release_preview` hardcoded filename f-string + `set=id6`, `prompts._resolve_set_id:226` `return id6, None` fallback, `set_records.promote_question_to_backlog:371` `set_val = set_id or minted_id`, and `set_records.new_walkthrough:645` R2.6 inherited grandfathered target `<setid>` exemption were all unspecified or missing.

### Step R5

- Checked: evaluated through all eight personas (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder) per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
- Testing/regression caught the 10 breaking `set == id6` assertions across 3 existing test files (F-01) and missing regression suites (F-07).
- Architect / QA caught the `artifact_rename` filename-vs-log drift (`_fields_for_to_id6_create:719`), TOCTOU lock boundaries in `research_cmd` and `artifact_rename`, and `check.setid-mnemonic` `RULE_SPECS` + R2.6 inherited companion exemption (F-02, F-03, F-04).
- Power user / novice verified `aw walkthrough new` targeting a grandfathered pre-cutover record and non-`--set` (`--slug`/`--order`) renames of pre-cutover records stay ergonomic and non-breaking per spec `76yeh-wib20` R2.6 (F-02, F-05).

### Step R6

- Checked: evaluated whether 11 work files (after adding `ipd_authoring.py` and the 3 breaking test files) warrants splitting `70xom-bav38` into two child plans (minters vs `artifact_rename` + `check_engine`).
- Decision (D-1): keep `70xom-bav38` as one Order 15 child plan rather than recommending a split. The maintainer just replanned Set `12cub-gaj65` into 13 child plans today (2026-12-04); `70xom-bav38` has 4 E-items in 1 task group, 3 of the 11 work files are 10-line assertion updates on `set == id6` pins required to keep `pytest` green, every production change is mechanical wiring onto helpers already built in `77wuy-hek50` (Order 13), and `IPD-Z603` is advisory-only (`aw ipd lint --phase review-finalize` exits 0).

### Step R7

- Checked: cross-plan consistency across Set `artifact-ids` (`12cub-gaj65`, `77wuy-hek50`, `51sup-roz29`, `66bit-yoh27`, `70xom-bav38`, `79soz-mad25`).
- Absorbing `ipd_authoring.backfill_plan_ids` / `_backfill_id` closes `66bit-yoh27`'s seq 7 carrier note cleanly without touching `51sup-roz29` (which runs earlier and owns `ipd_authoring.run_scaffold`).
- Confirmed one-time pre-v2 `m0001_renames.py` / `m0001_convert.py` minters cannot run on an `id10`-enabled repo (`79soz-mad25` preflight requires `metadata_schema >= 2`) and recorded them as `Carrier-Declined` in `## Deferred / out of scope`.
- Confirmed `79soz-mad25` (`executed:70xom-bav38`) depends cleanly on every deliverable of `70xom-bav38` (`aw releases new`, `aw prompts new`, `aw research new`, `aw check` with `check.setid-mnemonic`).

### Step S5

- Checked: plan `## Open questions` ("None blocking") and all eight findings (`F-01..F-08`).
- Every finding had Low remediation risk and was fixed in place with reversible planning edits. No human decision is required.

### Pass 2

- Re-read the full revised plan and ran `aw ipd lint --phase review-finalize` twice: first pass flagged two `IPD-C801` advisories on bare line numbers in `## Project conventions discovered`; replaced them with symbol anchors so `aw ipd lint --phase review-finalize --agent` exits 0 with 0 errors, 0 warnings, and only the single expected advisory `IPD-Z603` (11 work Scope-Paths).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F-01 | blocker | under-scope | anti-regression | `tests/test_prompts_new.py:178-198`; `tests/test_spec_id6_filenames.py:280,367,390,441`; `tests/test_cutover_log_selectors_and_rename.py:477,513,554,576,605` | Switching `prompts._resolve_set_id` and `artifact_rename.compute_target_name` away from `set == id6` breaks 10 assertions across three existing core test files omitted from E-03 and `scope_paths` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all three test files to `scope_paths` (via `artifact_meta.append`), E-03, `## Required tests / validation`, and V-01..V-04 with exact test names to align |
| F-02 | high | under-scope | correctness | `agent_workflows/artifact_rename.py::_fields_for_to_id6_create:713-719`, `compute_target_name:142-164,206`, `run_rename_generic:979-1035,1200-1290`, `run_group_generic:1447` | `_fields_for_to_id6_create:719` fell back to `fields["set"] = inject_id6` (causing `meta.filename-set-drift`), legacy-timestamp `compute_target_name:154` ignored explicit `new_set`/`new_order`, `run_rename_generic`/`run_group_generic` did not enforce `validate_setid_for_authoring` on `--set`, and lock scope did not span `git_mv` + `_meta.create` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-02, E-03, and V-02 to pass resolved `<setid>` to `_fields_for_to_id6_create`, honor `new_set`/`new_order` in both branches, validate `--set` in rename and group while preserving non-`--set` grandfathered renames, and span `artifact_allocation_lock` across `git_mv` + `_meta.create` on `--apply` |
| F-03 | high | under-scope | correctness | `agent_workflows/check_engine.py::RULE_SPECS:206-229`, `check_setid_length:2770-2894`, `5747`; spec `76yeh-wib20` R2.1-R2.6 | E-02 omitted registering `"check.setid-mnemonic"` in `RULE_SPECS`, wiring `check_setid_mnemonic` into the full-sweep seam, reading log-backed `st_obj.set_id`, avoiding double-reporting pure length findings, and exempting post-cutover `.review.md` and walkthrough companions inheriting a grandfathered pre-cutover subject's `<setid>` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-02, E-03, and V-02 with `RULE_SPECS` registration (`I-16`), full-sweep seam wiring, `st_obj.set_id` + filename checks, non-duplication with length rules, and R2.6 pre-cutover and inherited companion grandfathering |
| F-04 | high | under-scope | concurrency | `agent_workflows/research_cmd.py::plan_new:269,295`, `plan_new_comparison:368,405-412`, `_setid_length_guard:1120`, `run_new:1161`, `run_new_comparison:1220`, `_emit_and_write:752-807` | Locking inside `_mint_research_id6`/`_mk` releases the lock before `_write_planned_research_file` (TOCTOU race); `plan_new:269` used raw `slug_k` instead of `derive_mnemonic_set_id`; `plan_new_comparison::_mk` hardcoded `generate_id6` and `run_new_comparison` never validated `--set` | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-01, E-03, and V-01 to hold `artifact_allocation_lock` across allocation and `_write_planned_research_file` on `--apply`, validate `--set` in both verbs via `validate_setid_for_authoring`, derive mnemonics in `plan_new`, and allocate comparison sets in configured `issuance_mode` |
| F-05 | high | under-scope | spec-compliance | `agent_workflows/releases.py::_create_release_preview:366-381`; `agent_workflows/prompts.py::_resolve_set_id:203-229`; `agent_workflows/set_records.py::promote_question_to_backlog:370-371`, `new_walkthrough:645` | Missing concrete details for `releases` filename builder (`build_clustered_name`) and preview-vs-apply parity, `prompts._resolve_set_id:226` removing the `return id6, None` fallback, `set_records.promote_question_to_backlog:371` removing `set_val = set_id or minted_id`, and `set_records.new_walkthrough:645` R2.6 grandfathered target `<setid>` inheritance | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Detailed all three modules in E-01, E-03, and V-01 |
| F-06 | medium | under-scope | cross-plan | `.aw/records/meta/70xom-bav38.jsonl` seq 7 (`66bit-yoh27` carrier note); `agent_workflows/ipd_authoring.py::backfill_plan_ids:951-976`, `_backfill_id:979-991`, `run_sync:1153` | Unowned `aw ipd sync` `- Id:` backfill mint (`generate_id6`) carried to `70xom-bav38` by `66bit-yoh27` was not addressed | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Absorbed `agent_workflows/ipd_authoring.py` (`backfill_plan_ids` / `_backfill_id` / `run_sync`) into `scope_paths`, E-01, E-03, and V-01 |
| F-07 | medium | under-scope | testing | `tests/test_prompts_set_surface.py`; `tests/test_walkthrough_id6.py`; `tests/test_reviews_record_walkthrough_new.py`; `tests/test_backlog_log_format.py`; `tests/test_slug_slice_trailing_hyphen.py`; `tests/test_ipd_authoring.py`; `tests/test_artifact_refs_rewrite.py` | Existing regression suites for `set_records`, `artifact_rename --to-id6`, and `ipd_authoring` were omitted, and E-03 lacked per-module assertions | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added all existing regression suites to `## Required tests / validation`, V-01, and V-02, and enumerated per-module test assertions in E-03 |
| F-08 | low | in-scope | proofreading | plan `## Concern`, `## Scope` (`Order 03b`), `E-01`, `E-02`, `## Project conventions discovered` | Stale `Order 03b` reference, undefined `id10` before first use, and bare line-number citations (`IPD-C801`) | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Fixed `Order 15`, defined `id10` in `## Concern`, converted all citations to `path::Symbol`, and synced Mermaid diagram labels |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `70xom-bav38` (now 11 work files including 3 aligned test files and `ipd_authoring.py` backfill) be split into two child plans or kept as Order 15? | Keep `70xom-bav38` as one unified Order 15 child plan | Split into `15a` (minters) and `15b` (`artifact_rename` + `check_engine`), forcing `NO-GO` and manual re-wiring of `12cub-gaj65` and `79soz-mad25` | Maintainer replanned `12cub-gaj65` into 13 children on 2026-12-04; 4 E-items in 1 task group; 3 added test files are 10-line assertion updates; `IPD-Z603` is advisory-only (exit 0) | yes |
| D-2 | Absorb `ipd_authoring.backfill_plan_ids` / `_backfill_id` (from `66bit-yoh27`'s carrier note) into `70xom-bav38`, or push it onto `51sup-roz29`? | Absorb into `70xom-bav38` | Add a same-status note on `51sup-roz29` (risks concurrent review-lane merge conflict on `51sup-roz29.jsonl` and leaves the carrier unclosed until `51sup-roz29` is reviewed) | `.aw/records/meta/70xom-bav38.jsonl` seq 7 explicitly names `70xom-bav38` as carrier; `70xom-bav38` depends on `executed:51sup-roz29` so execution order is conflict-free | yes |
| D-3 | Decline `m0001_renames.py` and `m0001_convert.py` `generate_id6` mint sites? | Decline (`Carrier-Declined` in `## Deferred / out of scope`) | Update `m0001` migration helpers to `allocate_artifact_id` | `m0001` only executes on pre-v2 repositories (`metadata_schema < 2`), while `79soz-mad25` preflight forbids enabling `id10` until `metadata_schema >= 2` | yes |
| D-4 | Which catalog invariant should `RULE_SPECS["check.setid-mnemonic"]` reference? | `"I-16"` (setid semantics: shared topic label, not an artifact ID), with severity `"error"` | `"I-17"` (setid length policy only) or `""` | `agent_workflows/check_engine.py:206-215` documents `I-16` as setid semantics ("shared cross-type topic label, not a unique identity") and `I-17` as length-only | yes |
