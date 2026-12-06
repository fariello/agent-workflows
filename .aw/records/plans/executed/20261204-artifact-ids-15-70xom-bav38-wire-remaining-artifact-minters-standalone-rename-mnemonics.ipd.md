---
id: 70xom-bav38
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/70xom-bav38.jsonl; use `aw show 70xom-bav38`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire remaining artifact minters, standalone rename mnemonics, and check_engine setid-mnemonic check

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Six remaining artifact-minting and renaming modules (`agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, `agent_workflows/ipd_authoring.py` `- Id:` backfill, and `agent_workflows/artifact_rename.py`) still call unlocked `mint_id6` / `generate_id6` (and `releases.py`, `prompts.py`, `set_records.py`, and `artifact_rename.py` still emit or fall back to artifact-ID-shaped `<setid>` values), while `agent_workflows/check_engine.py` does not yet enforce the post-cutover mnemonic `<setid>` check (`cutovers.mnemonic_setid`) required by spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, and AC-4 for the current `MNCuVCu-CuVCuMN` (`id10`) artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `76yeh-wib20` R1).

## Scope

Route remaining artifact ID allocation and creation in `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, `agent_workflows/ipd_authoring.py` (`backfill_plan_ids` and `_backfill_id` only; carried from `66bit-yoh27`), and `agent_workflows/artifact_rename.py` through `artifact_core.allocate_and_create` / `allocate_artifact_id` under `artifact_allocation_lock`; enforce mnemonic `<setid>` validation (`config.validate_setid_for_authoring`) and deterministic derivation (`artifact_naming.derive_mnemonic_set_id`) across those creators, `aw rename`, and `aw group`; add and register the post-cutover `check.setid-mnemonic` rule in `agent_workflows/check_engine.py` using `cutovers.mnemonic_setid` with pre-cutover and inherited companion grandfathering; align the three existing test files pinning legacy `set == id6` (`tests/test_prompts_new.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_cutover_log_selectors_and_rename.py`); and add behavioral core tests in `tests/test_artifact_id_remaining_minters.py` (11 work files). Covers Order `15` of orchestrator `12cub-gaj65`. EXCLUDES `specs.py`, `backlog.py`, and `ipd_authoring.run_scaffold` creator wiring (`51sup-roz29`), one-time pre-v2 `m0001` migration helpers (`m0001_renames.py`, `m0001_convert.py`, which only run before `metadata_schema == 2`), and opt-in enablement/rehearsal/docs sync (`79soz-mad25`).

## Goal

Ensure every remaining tracked record creator, `- Id:` backfill, rename, and regroup verb (`aw releases new`, `aw prompts new`, `aw research new`/`new-comparison`, `aw walkthrough new`, backlog promotion, `aw ipd sync` backfill, `aw rename --to-id6`/`--set`, and `aw group --set`) honors `.aw/config/project.json` `artifact_ids.issuance_mode` under the cross-worktree lock and enforces mnemonic `<setid>` rules, and ensure `aw check` enforces `check.setid-mnemonic` post-cutover while grandfathering pre-cutover set IDs and inherited companion subject set IDs (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire remaining minters, rename mnemonics, and check_engine mnemonic check

- [x] E-01 Wire `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, and `agent_workflows/ipd_authoring.py` (backfill only) to lock-guarded allocation (`artifact_core.allocate_and_create` / `allocate_artifact_id` under `artifact_allocation_lock`) and mnemonic `<setid>` validation/derivation (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/releases.py::_create_release_preview`: validate status/inputs before locking; derive a deterministic letter-first mnemonic via `artifact_naming.derive_mnemonic_set_id(version, default="release", forbidden_ids=...)` (or validate an optional explicit `set_id` via `config.validate_setid_for_authoring`), build the filename through `artifact_naming.build_clustered_name(..., artifact_type="release")` instead of `f"{today}-{id6}-01-{id6}-{slug}.release.md"`, write that mnemonic to `release_fields["set"]`, and run ID allocation + `_meta.create` inside `_core.allocate_and_create(..., dry_run=dry_run)` (preserving `plan_release`/`create_release` preview-vs-apply byte identity).
  - `agent_workflows/prompts.py::_resolve_set_id` and `run_new`: validate explicit `--set` via `config.validate_setid_for_authoring` (instead of `validate_setid_length_for_authoring`) BEFORE locking/allocating; when `--set` is omitted, derive a deterministic letter-first mnemonic via `artifact_naming.derive_mnemonic_set_id(slug, default="prompt", forbidden_ids=...)` instead of falling back to `id6` on long/invalid slugs; route ID allocation and `_meta.create` in `run_new` through `core.allocate_and_create(..., dry_run=not apply)` so dry-run writes no files and claims no ID.
  - `agent_workflows/research_cmd.py::plan_new`, `plan_new_comparison`, `run_new`, `run_new_comparison`, `_setid_length_guard`, and `_emit_and_write`: validate explicit `--set` via `config.validate_setid_for_authoring` in BOTH `run_new`/`plan_new` and `run_new_comparison`/`plan_new_comparison` before locking; when `--set` is omitted in `plan_new`, derive `derived_set` via `artifact_naming.derive_mnemonic_set_id(slug_k, default="research", forbidden_ids=...)` instead of raw `slug_k`; in `plan_new_comparison::_mk`, allocate each ID via `_core.allocate_artifact_id` (or repository `issuance_mode`) against the shared `existing` pool instead of hardcoded `generate_id6`; on `--apply`, hold `_core.artifact_allocation_lock(repo_root)` across BOTH ID allocation and `_write_planned_research_file` (closing the TOCTOU window between planning and writing), while preview (`not apply`) writes no files and claims no ID.
  - `agent_workflows/set_records.py::write_walkthrough`, `new_walkthrough`, and `promote_question_to_backlog`: in `new_walkthrough`, validate `set_tok` via `config.validate_setid_for_authoring` EXCEPT when `set_tok` equals a grandfathered pre-cutover target artifact's own `<setid>` (spec `76yeh-wib20` R2.6 inherited companion join key); in `write_walkthrough`, route ID allocation and `_meta.create` through `_core.allocate_and_create`; in `promote_question_to_backlog`, replace `set_val = set_id or minted_id` with `config.validate_setid_for_authoring` (when explicit `set_id` is given) or `artifact_naming.derive_mnemonic_set_id(summary or "question", default="question", forbidden_ids=...)`, assemble the filename via `artifact_naming.build_clustered_name(..., artifact_type="backlog")`, and route allocation + `_meta.create` through `_core.allocate_and_create`.
  - `agent_workflows/ipd_authoring.py::backfill_plan_ids`, `_backfill_id`, and `run_sync` (absorbing `66bit-yoh27` carrier note): in `backfill_plan_ids`, route each plan needing a missing `- Id:` through `_core.allocate_and_create(repo_root, create_fn, existing=existing, dry_run=False)` so `insert_id_line` + `_atomic_write` executes under `artifact_allocation_lock` in the repo's configured `issuance_mode`; add an optional `repo_root: Optional[Path] = None` keyword parameter to `_backfill_id` (preserving existing 2-argument callers) and pass `repo_root` from `run_sync` so single-file `aw ipd sync` honors `issuance_mode` and holds `artifact_allocation_lock` across write on `--apply` without claiming an ID on dry-run.
  - Depends on: none
  - Expected outcome: Releases, staged prompts, research docs (single and comparison sets, including `aw adopt` via `plan_new`), walkthroughs, promoted backlog items, and `aw ipd sync` `- Id:` backfills mint `id6` (default) or `id10` (opt-in) under the cross-worktree lock spanning writes, emit letter-first mnemonic `<setid>` values (while allowing walkthroughs to inherit a grandfathered pre-cutover target's `<setid>`), and leave zero files or claimed IDs on dry-run.
  - Execution state: performed

- [x] E-02 Update `agent_workflows/artifact_rename.py` and `agent_workflows/check_engine.py` for standalone rename/group mnemonics, lock-spanning `--to-id6` allocation, and post-cutover `check.setid-mnemonic` enforcement (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/artifact_rename.py::compute_target_name`, `_fields_for_to_id6_create`, `run_rename_generic`, and `run_group_generic`:
    - Validate any explicit `--set` in BOTH `run_rename_generic` (for `--to-id6` and non-`--to-id6` renames alike) and `run_group_generic` (replacing `validate_setid_length_for_authoring`) through `config.validate_setid_for_authoring` BEFORE locking/mutating, while preserving grandfathered pre-cutover `<setid>` values unchanged on non-`--set` renames (`--slug` or `--order`, spec `76yeh-wib20` R2.6).
    - In BOTH `--to-id6` branches of `compute_target_name` (legacy timestamp AND dated non-clustered), honor explicit validated `new_set` (and `new_order`) first, else derive a letter-first mnemonic via `artifact_naming.derive_mnemonic_set_id(slug, default="item", forbidden_ids=...)` instead of `set_id=mint_id6`.
    - Pass the resolved target `<setid>` into `_fields_for_to_id6_create` so `fields["set"]` in `meta/<id>.jsonl` matches the renamed filename's `<setid>` (replacing the `else: fields["set"] = inject_id6` fallback that would cause `meta.filename-set-drift`).
    - When `to_id6` mints a new ID in `run_rename_generic`, allocate without locking/claiming on preview (`not apply`), and on `--apply` hold `_core.artifact_allocation_lock(repo_root)` across the entire occupancy scan, `_core.allocate_artifact_id` mint, `git_mv`, and `_meta.create` transaction (reusing `existing` without re-minting when an ID is already present).
  - `agent_workflows/check_engine.py::RULE_SPECS`, `check_setid_mnemonic`, and full-sweep seam:
    - Register `"check.setid-mnemonic"` in `RULE_SPECS` as `RuleSpec("error", ASSURANCE_REPOSITORY, DET_DETERMINISTIC, "I-16")` (matching its setid-policy neighbours so `enrich_drift` resolves it deterministically).
    - Implement `check_setid_mnemonic(repo_root, include_untracked=False, include_retired=False)` alongside `check_setid_length` and wire it in its own `try/except` block on the once-per-full-sweep seam right beside `check_setid_length`.
    - Key enforcement on `config.resolve_cutover_date(repo_root, "mnemonic_setid", compact=True)`: fail open (zero findings) when unstamped; grandfather pre-cutover artifacts (date `< cutover_date`) carrying legacy six-character or digit-leading `<setid>` values; exempt post-cutover derived companion records (`.review.md` records and walkthroughs whose `subject` / `target_id` resolves to a grandfathered pre-cutover artifact carrying that same `<setid>`, spec `76yeh-wib20` R2.6); read both log-backed `st_obj.set_id` / `st_obj.legacy_raw_set` and `_filename_setid(p.name)`; and flag post-cutover non-mnemonic `<setid>` values (non-letter-first, invalid syntax, `id10`-shaped, equal to `own_id`, or matching any issued repository artifact ID) without double-reporting pure length findings already owned by `check.setid-length-warn`/`error`.
  - Depends on: E-01
  - Expected outcome: Standalone `--to-id6` renames emit matching mnemonic `<setid>` values in both filename and metadata log under lock in the configured issuance mode, `aw rename --set` and `aw group --set` enforce mnemonic `<setid>` rules while non-`--set` renames preserve grandfathered `<setid>` values, and `aw check` enforces `check.setid-mnemonic` post-cutover while failing open when unstamped and grandfathering pre-cutover and inherited companion `<setid>` values.
  - Execution state: performed

- [x] E-03 Align the three existing test files pinning legacy `set == id6` and add behavioral core tests in `tests/test_artifact_id_remaining_minters.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, and AC-5:
  - Align existing `set == id6` assertions without weakening other checks:
    - `tests/test_prompts_new.py::PromptsNewTests.test_an_over_long_derived_set_id_falls_back_to_the_id6_instead_of_refusing`: assert an over-long `--slug` without `--set` derives a valid `<= 14`-character letter-first mnemonic `<setid>` (not equal to `id6`) while preserving the full `long_slug` in the slug slot and keeping explicit over-long `--set` refusal green.
    - `tests/test_spec_id6_filenames.py` (`TestToId6Rename.test_to_id6_preview_then_apply_injects_and_rewrites`, `TestToId6DatedLegacyNames.test_dated_walkthrough_with_bullets_gets_a_clustered_name_and_an_id_bullet`, `test_bulletless_file_is_renamed_but_gets_no_id_in_its_body`, `test_a_spec_still_gets_its_bullet`): update filename expectations from `YYYYMMDD-{id6}-01-{id6}-<slug>` to the derived letter-first mnemonic `<setid>` (keeping `test_to_id6_idempotent_on_clustered_spec` unchanged).
    - `tests/test_cutover_log_selectors_and_rename.py::test_artifact_rename_to_id6_spec_walkthrough_prompt_and_idempotence`: update the five `--to-id6` destination filename expectations (legacy spec, dated walkthrough, bulletless walkthrough, legacy prompt, commentless prompt) to use the derived mnemonic `<setid>` and assert `meta/<id>.jsonl` `set_id` matches the filename `<setid>`.
  - Add `tests/test_artifact_id_remaining_minters.py` exercising in `tmp_path` repos:
    - `releases` (`plan_release`/`create_release`), `prompts` (`run_new` with/without `--set`, digit-leading and >24-char slugs), `research_cmd` (`run_new` and `run_new_comparison` with/without `--set`), `set_records` (`new_walkthrough`, `write_walkthrough`, `promote_question_to_backlog`), `ipd_authoring` (`backfill_plan_ids` and `run_sync` backfill), and `artifact_rename` (`--to-id6` with and without `--set`, filename+log `set` agreement, and `aw group --set`) under BOTH `id6` (default) and `id10` (opt-in) issuance modes, verifying canonical `MNCuVCu-CuVCuMN` IDs when enabled, mnemonic `<setid>` values, refusal of ID-shaped/digit-leading explicit `--set`, and zero files/claims on dry-run.
    - Spec `76yeh-wib20` R2.6 preservation: non-`--set` (`--slug`/`--order`) rename of a grandfathered pre-cutover record succeeds keeping its legacy `<setid>`, and `set_records.new_walkthrough` targeting a grandfathered pre-cutover record accepts inheriting that target's `<setid>` while refusing an unrelated non-mnemonic `--set`.
    - `check_engine.check_setid_mnemonic` (and `RULE_SPECS["check.setid-mnemonic"]`): fails open (0 findings) when `cutovers.mnemonic_setid` is absent; when stamped, flags post-cutover ID-shaped, digit-leading, own-ID, and existing-ID `<setid>` values (without double-reporting a 16-char valid mnemonic), grandfathers pre-cutover legacy six-character and digit-leading records, and exempts post-cutover `.review.md` and walkthrough companions inheriting a grandfathered pre-cutover subject's `<setid>`.
  - Depends on: E-02
  - Expected outcome: Aligned existing test files and all tests in `tests/test_artifact_id_remaining_minters.py` pass deterministically under the `core` tier.
  - Execution state: performed

- [x] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on all 11 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted minter/rename/backfill/check tests, and the core pytest suite pass cleanly.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/prompts.py` imports `artifact_core as core`; `releases.py`, `research_cmd.py`, `set_records.py`, `ipd_authoring.py`, `artifact_rename.py`, and `check_engine.py` import `artifact_core as _core`.
- `agent_workflows/artifact_rename.py::compute_target_name` set `set_id=mint_id6` in both `--to-id6` branches (and ignored `new_set` in the legacy-timestamp branch), while `_fields_for_to_id6_create` fell back to `fields["set"] = inject_id6`; both must write the same resolved mnemonic `<setid>` so `aw check meta` never reports `meta.filename-set-drift`.
- `agent_workflows/artifact_rename.py::run_group_generic` and `run_rename_generic` enforce `--set` rules on regroup and rename; `tests/test_prompts_new.py::PromptsNewTests.test_an_over_long_derived_set_id_falls_back_to_the_id6_instead_of_refusing`, `tests/test_spec_id6_filenames.py::TestToId6Rename` / `TestToId6DatedLegacyNames`, and `tests/test_cutover_log_selectors_and_rename.py::test_artifact_rename_to_id6_spec_walkthrough_prompt_and_idempotence` currently pin `set == id6` and must be aligned in this plan.
- `agent_workflows/check_engine.py::check_setid_length` models per-artifact cutover grandfathering on the once-per-full-sweep seam and registers its rules in `RULE_SPECS`; `check.setid-mnemonic` must likewise register in `RULE_SPECS`, wire into that full-sweep seam, check both log-backed `st_obj.set_id` and filename `<setid>`, and exempt `.review.md` and walkthrough companions inheriting a grandfathered pre-cutover subject's `<setid>` (spec `76yeh-wib20` R2.6).
- `agent_workflows/ipd_authoring.py::backfill_plan_ids` and `_backfill_id` are the sole remaining non-`m0001` `generate_id6` mint sites (`66bit-yoh27` review note carried to `70xom-bav38`); `agent_workflows/artifact_adopt.py::plan_adoption` delegates to `research_cmd.plan_new` and is covered automatically.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Six remaining minting modules bypass `allocate_and_create`/`artifact_allocation_lock`, several repeat artifact IDs as `<setid>`, and `artifact_rename._fields_for_to_id6_create` falls back to `fields["set"] = inject_id6` | `agent_workflows/releases.py::_create_release_preview`, `agent_workflows/prompts.py::_resolve_set_id`, `agent_workflows/research_cmd.py::plan_new`, `agent_workflows/research_cmd.py::plan_new_comparison`, `agent_workflows/set_records.py::promote_question_to_backlog`, `agent_workflows/ipd_authoring.py::backfill_plan_ids`, `agent_workflows/artifact_rename.py::compute_target_name`, `agent_workflows/artifact_rename.py::_fields_for_to_id6_create` | Route all six through lock-spanning allocation and mnemonic `<setid>` validation/derivation, syncing filename and metadata log `<setid>` and aligning the 3 test files that pin `set == id6` |
| `check_engine.py` lacked post-cutover `check.setid-mnemonic` registration, full-sweep wiring, and inherited companion grandfathering | `agent_workflows/check_engine.py::RULE_SPECS`, `agent_workflows/check_engine.py::check_setid_length`, spec `76yeh-wib20` R2.1-R2.6/AC-4 | Register `check.setid-mnemonic` in `RULE_SPECS`, wire `check_setid_mnemonic` on the full-sweep seam keyed on `cutovers.mnemonic_setid`, grandfather pre-cutover records and inherited `.review.md`/walkthrough subject `<setid>`s |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["releases, prompts, research_cmd, set_records, ipd_authoring backfill: lock-spanning allocation and mnemonic setids"] --> B["artifact_rename & check_engine: aligned rename/group mnemonics, RULE_SPECS, and check.setid-mnemonic"]
    B --> C["Align 3 set==id6 test files + tests/test_artifact_id_remaining_minters.py: spec 76yeh-wib20 AC-4 & AC-5 tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Wire `releases.py`, `prompts.py`, `research_cmd.py` (single and comparison sets, holding the lock across writes), `set_records.py` (including R2.6 walkthrough target exemption), and `ipd_authoring.py` (`backfill_plan_ids`/`_backfill_id`) to lock-spanning allocation and mnemonic `<setid>` helpers.
2. Update `artifact_rename.py` (`compute_target_name`, `_fields_for_to_id6_create`, `run_rename_generic`, `run_group_generic`) and add/register/wire `check.setid-mnemonic` in `check_engine.py`.
3. Align `tests/test_prompts_new.py`, `tests/test_spec_id6_filenames.py`, and `tests/test_cutover_log_selectors_and_rename.py`, add `tests/test_artifact_id_remaining_minters.py`, and run static, leak, targeted regression, and core-suite validation.

## Deferred / out of scope (with reason)

- Spec, backlog, and IPD scaffold creator wiring (`specs.run_new`, `backlog.run_new`, `ipd_authoring.run_scaffold`): owned by Order 14 (`51sup-roz29`).
  - Carrier: 51sup-roz29
  - Carrier-Evidence: .aw/records/plans/executed/20261204-artifact-ids-14-51sup-roz29-add-mnemonic-set-id-rules-and-wire-specs-backlog-and-ipd-sca.ipd.md
- One-time pre-v2 metadata migration minters (`agent_workflows/migrations/m0001_renames.py`, `m0001_convert.py`): only execute on pre-v2 repositories before `id10` enablement is permitted by `79soz-mad25` preflight (`metadata_schema >= 2`).
  - Carrier-Declined: pre-v2 one-time migration only; cannot run on an `id10`-enabled repository
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`79soz-mad25`).
  - Carrier: 79soz-mad25

## Scope check

- Over-scope: none. Bounded to 11 work files (7 production modules + 3 existing test alignments + 1 new test file); default issuance remains `"id6"`.
- Under-scope: none. Closes every remaining live minting surface (including `ipd_authoring` backfill carried from `66bit-yoh27`, and `artifact_adopt` via `research_cmd.plan_new`), rename/group mnemonic validation, the post-cutover `aw check` mnemonic `<setid>` rule, and all three existing test files pinning `set == id6`.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_remaining_minters.py tests/test_releases.py tests/test_prompts_new.py tests/test_prompts_set_surface.py tests/test_research_cmd_create.py tests/test_walkthrough_id6.py tests/test_reviews_record_walkthrough_new.py tests/test_backlog_log_format.py tests/test_slug_slice_trailing_hyphen.py tests/test_ipd_authoring.py tests/test_artifact_rename.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_refs_rewrite.py tests/test_check_engine.py`
- `ruff check` and `ruff format --check` on `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/check_engine.py`, `tests/test_prompts_new.py`, `tests/test_spec_id6_filenames.py`, `tests/test_cutover_log_selectors_and_rename.py`, and `tests/test_artifact_id_remaining_minters.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Standing specs and CLI help updates are owned by Order 16 (`79soz-mad25`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_releases.py tests/test_prompts_new.py tests/test_research_cmd_create.py tests/test_walkthrough_id6.py tests/test_reviews_record_walkthrough_new.py tests/test_backlog_log_format.py tests/test_slug_slice_trailing_hyphen.py tests/test_ipd_authoring.py` plus test nodes in `tests/test_artifact_id_remaining_minters.py` proving `releases`, `prompts`, `research_cmd` (single and comparison sets), `set_records` (including R2.6 grandfathered target `<setid>` inheritance), and `ipd_authoring` (`backfill_plan_ids` / `run_sync` backfill) allocate `id6` (default) and `id10` (opt-in) under lock spanning writes, emit mnemonic `<setid>` values, and leave zero files/claims on dry-run (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_releases.py tests/test_prompts_new.py tests/test_research_cmd_create.py tests/test_walkthrough_id6.py tests/test_reviews_record_walkthrough_new.py tests/test_backlog_log_format.py tests/test_slug_slice_trailing_hyphen.py tests/test_ipd_authoring.py tests/test_artifact_id_remaining_minters.py
    Using --randomly-seed=2034609318
    6 workers [157 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 157 passed in 5.92s ==============================
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_artifact_rename.py tests/test_prompts_set_surface.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_refs_rewrite.py tests/test_check_engine.py` plus test nodes in `tests/test_artifact_id_remaining_minters.py` proving `artifact_rename` (`--to-id6` filename + metadata log `<setid>` agreement under lock, `aw rename --set` / `aw group --set` mnemonic enforcement, and non-`--set` grandfathered preservation) and `check_engine` (`RULE_SPECS["check.setid-mnemonic"]`, fail-open when unstamped, post-cutover non-mnemonic flagging without double-reporting length, pre-cutover grandfathering, and `.review.md`/walkthrough inherited companion exemption) work as specified (spec `76yeh-wib20` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_artifact_rename.py tests/test_prompts_set_surface.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_refs_rewrite.py tests/test_check_engine.py tests/test_artifact_id_remaining_minters.py
    Using --randomly-seed=911951902
    6 workers [150 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================= 150 passed in 5.53s ==============================
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_prompts_new.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_id_remaining_minters.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `76yeh-wib20` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_remaining_minters.py` returning exit 1.
  - Observed evidence:
    ```text
    $ python3 -m pytest -v tests/test_prompts_new.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_id_remaining_minters.py
    Using --randomly-seed=449946648
    6 workers [69 items]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    ============================== 69 passed in 3.35s ==============================

    $ rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_remaining_minters.py; echo "rg_exit=$?"
    rg_exit=1
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 11 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `76yeh-wib20` AC-4, AC-5).
  - Observed evidence:
    ```text
    $ ruff check --select E4,E7,E9,F agent_workflows/releases.py agent_workflows/prompts.py agent_workflows/research_cmd.py agent_workflows/set_records.py agent_workflows/ipd_authoring.py agent_workflows/artifact_rename.py agent_workflows/check_engine.py agent_workflows/artifact_adopt.py tests/test_prompts_new.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_id_remaining_minters.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cutover_log_research_writers.py
    All checks passed!

    $ ruff format --check agent_workflows/releases.py agent_workflows/prompts.py agent_workflows/research_cmd.py agent_workflows/set_records.py agent_workflows/ipd_authoring.py agent_workflows/artifact_rename.py agent_workflows/check_engine.py agent_workflows/artifact_adopt.py tests/test_prompts_new.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_id_remaining_minters.py tests/test_cutover_log_cli_creators_and_find.py tests/test_cutover_log_research_writers.py
    14 files already formatted

    $ python3 -m mypy agent_workflows
    Success: no issues found in 236 source files

    $ aw check-local-leaks
    No local leaks found. 11339 files checked.

    $ python3 -m pytest -v tests/test_artifact_id_remaining_minters.py tests/test_releases.py tests/test_prompts_new.py tests/test_prompts_set_surface.py tests/test_research_cmd_create.py tests/test_walkthrough_id6.py tests/test_reviews_record_walkthrough_new.py tests/test_backlog_log_format.py tests/test_slug_slice_trailing_hyphen.py tests/test_ipd_authoring.py tests/test_artifact_rename.py tests/test_spec_id6_filenames.py tests/test_cutover_log_selectors_and_rename.py tests/test_artifact_refs_rewrite.py tests/test_check_engine.py
    ============================= 287 passed in 8.02s ==============================

    $ aw suite
    3887 passed, 1 skipped, 11 warnings in 62.05s (0:01:02)
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `76yeh-wib20` approval, and `executed:51sup-roz29` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/70xom-bav38.jsonl`, inspected with `aw show 70xom-bav38`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit 70xom-bav38 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize 70xom-bav38 --apply` (never raw `git mv`).
