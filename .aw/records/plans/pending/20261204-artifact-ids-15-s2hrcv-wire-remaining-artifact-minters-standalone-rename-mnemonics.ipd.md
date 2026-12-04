---
id: s2hrcv
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/s2hrcv.jsonl; use `aw show s2hrcv`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Wire remaining artifact minters, standalone rename mnemonics, and check_engine setid-mnemonic check

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Five remaining artifact-creating and renaming modules (`releases.py`, `prompts.py`, `research_cmd.py`, `set_records.py`, and `artifact_rename.py`) still call unlocked `mint_id6` / `generate_id6` (and `artifact_rename.py` still defaults standalone `<setid>` to the minted artifact ID), while `check_engine.py` does not yet enforce the post-cutover mnemonic `<setid>` check (`cutovers.mnemonic_setid`) required by spec `2aqq1c` R2.3, R2.6, R3, and AC-4 for the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1).

## Scope

Route artifact ID allocation and creation in `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, and `agent_workflows/artifact_rename.py` through `artifact_core.allocate_and_create` / `allocate_artifact_id`, enforce mnemonic `<setid>` validation and derivation (replacing `artifact_rename.py`'s standalone `set_id=mint_id6` default with `artifact_naming.derive_mnemonic_set_id`), and add the post-cutover `check.setid-mnemonic` rule in `agent_workflows/check_engine.py` using `cutovers.mnemonic_setid` with pre-cutover legacy six-character grandfathering, with behavioral core tests in `tests/test_artifact_id_remaining_minters.py` (7 work files). Covers Order `03b` of orchestrator `021qqd` replanning. EXCLUDES spec/backlog/plan creators (`rk33e8`) and opt-in enablement/rehearsal/docs sync (`lgh4yc`).

## Goal

Ensure every remaining tracked record creator (`aw releases new`, `aw prompts new`, `aw research new`, `aw walkthrough new`, backlog promotion, and `aw rename --to-id6`) honors `.aw/config/project.json` `artifact_ids.issuance_mode` under the cross-worktree lock and emits mnemonic `<setid>` values, and ensure `aw check` enforces `check.setid-mnemonic` post-cutover while grandfathering pre-cutover six-character set IDs (spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire remaining minters, rename mnemonics, and check_engine mnemonic check

- [ ] E-01 Wire `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, and `agent_workflows/set_records.py` to `artifact_core.allocate_and_create` / `allocate_artifact_id` and mnemonic `<setid>` validation/derivation (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/releases.py`: route `_create_release_preview` (line 366) through `artifact_core.allocate_and_create` (skipping writes on dry-run) and validate/derive mnemonic `<setid>` via `config.validate_setid_for_authoring` / `artifact_naming.derive_mnemonic_set_id` instead of repeating the release ID.
  - `agent_workflows/prompts.py`: route `run_new` (line 353) through `artifact_core.allocate_and_create` (skipping writes on dry-run) and validate/derive mnemonic `<setid>` instead of repeating the prompt ID.
  - `agent_workflows/research_cmd.py`: route `_mint_research_id6` (line 67) and `_mk` (line 411) through `artifact_core.allocate_and_create` / `allocate_artifact_id` and validate/derive mnemonic `<setid>` for newly created research records.
  - `agent_workflows/set_records.py`: route `write_walkthrough` (line 285) and `promote_question_to_backlog` (line 370) through `artifact_core.allocate_and_create` and mnemonic `<setid>` validation/derivation.
  - Depends on: none
  - Expected outcome: Releases, staged prompts, research docs, walkthroughs, and promoted backlog items mint `id6` (default) or `id10` (opt-in) under the cross-worktree lock and emit letter-first mnemonic `<setid>` values.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/artifact_rename.py` and `agent_workflows/check_engine.py` for standalone rename mnemonics and post-cutover `check.setid-mnemonic` enforcement (spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, AC-4):
  - `agent_workflows/artifact_rename.py`: route `run_rename_generic` (lines 998, 1012) through `artifact_core.allocate_artifact_id` under `artifact_allocation_lock` when minting a new ID for an un-ID'd record; in `compute_target_name` (lines 120-208), replace the standalone `set_id=mint_id6` default with `artifact_naming.derive_mnemonic_set_id(slug, default="item", forbidden_ids=...)` (preserving any explicit valid `--set` validated through `config.validate_setid_for_authoring`).
  - `agent_workflows/check_engine.py`: alongside `check_setid_length`, add a post-cutover `check.setid-mnemonic` rule keyed on `config.resolve_cutover_date(repo_root, "mnemonic_setid", compact=True)` and `artifact_naming.validate_mnemonic_set_id` / `is_grandfathered_legacy_setid`: flag post-cutover records carrying ID-shaped, digit-leading, or own-ID `<setid>` values while grandfathering pre-cutover legacy six-character set IDs (and failing open when `cutovers.mnemonic_setid` is absent).
  - Depends on: E-01
  - Expected outcome: Standalone `--to-id6` renames emit mnemonic `<setid>` values under the repository issuance mode, and `aw check` flags post-cutover non-mnemonic `<setid>` values while passing on pre-cutover legacy records.
  - Execution state: pending

- [ ] E-03 Add behavioral core tests in `tests/test_artifact_id_remaining_minters.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `releases`, `prompts`, `research_cmd`, `set_records` (walkthrough + promoted backlog), and `artifact_rename` under both `id6` and `id10` issuance modes (verifying `43bim-tox82`-shape IDs when enabled, mnemonic `<setid>` instead of repeated artifact IDs, and dry-run non-mutation), plus `check_engine` `check.setid-mnemonic` flagging post-cutover ID-shaped/digit-leading set IDs while grandfathering pre-cutover legacy six-character set IDs (spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Depends on: E-02
  - Expected outcome: All tests in `tests/test_artifact_id_remaining_minters.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 7 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-4, AC-5).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted minter/rename/check tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `artifact_rename.py::compute_target_name` previously set `set_id=mint_id6` for standalone renames, directly repeating the artifact ID in the `<setid>` slot; replacing that default with `derive_mnemonic_set_id` aligns standalone renames with spec `2aqq1c` R2.
- `check_engine.py::check_setid_length` already models per-artifact cutover grandfathering via `SetidPolicy`; `check.setid-mnemonic` follows the same per-artifact date-cutover pattern using `cutovers.mnemonic_setid`.
- `releases.py`, `prompts.py`, `research_cmd.py`, and `set_records.py` are the final five minting modules outside `specs`/`backlog`/`ipd_authoring`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| Five remaining minting modules bypass `allocate_and_create` and `artifact_rename` repeats `mint_id6` as `set_id` | `releases._create_release_preview`, `prompts.run_new`, `research_cmd._mint_research_id6`, `set_records.write_walkthrough`, `artifact_rename.compute_target_name` | Route all five through `allocate_and_create`/`allocate_artifact_id` and mnemonic `<setid>` validation/derivation |
| `check_engine.py` lacked post-cutover `check.setid-mnemonic` enforcement | `check_engine.check_setid_length`, spec `2aqq1c` R2.3/R2.6/AC-4 | Add `check.setid-mnemonic` keyed on `cutovers.mnemonic_setid` with pre-cutover grandfathering |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["releases, prompts, research_cmd, set_records: wire allocate_and_create and mnemonic setids"] --> B["artifact_rename & check_engine: standalone mnemonic default and check.setid-mnemonic"]
    B --> C["tests/test_artifact_id_remaining_minters.py: spec 2aqq1c AC-4 & AC-5 tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Wire `releases.py`, `prompts.py`, `research_cmd.py`, and `set_records.py` to `allocate_and_create` and mnemonic `<setid>` helpers.
2. Update `artifact_rename.py` (`compute_target_name`, `run_rename_generic`) and add `check.setid-mnemonic` in `check_engine.py`.
3. Add `tests/test_artifact_id_remaining_minters.py` and run static, leak, targeted, and core-suite validation.

## Deferred / out of scope (with reason)

- Spec, backlog, and IPD scaffold creator wiring: owned by Order 14 (`rk33e8`).
  - Carrier: rk33e8
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`lgh4yc`).
  - Carrier: lgh4yc

## Scope check

- Over-scope: none. Bounded to 7 work files (6 production modules + 1 test file); default issuance remains `"id6"`.
- Under-scope: none. Closes every remaining minting surface and the post-cutover `aw check` mnemonic `<setid>` rule across the repository.

## Required tests / validation

- `python3 -m pytest -v tests/test_artifact_id_remaining_minters.py tests/test_releases.py tests/test_prompts_new.py tests/test_research_cmd_create.py tests/test_artifact_rename.py tests/test_check_engine.py`
- `ruff check` and `ruff format --check` on `agent_workflows/releases.py`, `agent_workflows/prompts.py`, `agent_workflows/research_cmd.py`, `agent_workflows/set_records.py`, `agent_workflows/artifact_rename.py`, `agent_workflows/check_engine.py`, and `tests/test_artifact_id_remaining_minters.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Standing specs and CLI help updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_releases.py tests/test_prompts_new.py tests/test_research_cmd_create.py` plus test nodes in `tests/test_artifact_id_remaining_minters.py` proving `releases`, `prompts`, `research_cmd`, and `set_records` allocate `id6` (default) and `id10` (opt-in) under lock and emit mnemonic `<setid>` values (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_artifact_rename.py tests/test_check_engine.py` plus test nodes in `tests/test_artifact_id_remaining_minters.py` proving `artifact_rename` derives mnemonic `<setid>` values for standalone renames and `check_engine` `check.setid-mnemonic` flags post-cutover non-mnemonic set IDs while grandfathering pre-cutover legacy six-character set IDs (spec `2aqq1c` R2.1-R2.6, R3.1-R3.5, AC-4).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_artifact_id_remaining_minters.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_artifact_id_remaining_minters.py` returning exit 1.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste passing output of `ruff check` and `ruff format --check` on all 7 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest pass, and the summary line of bare `python3 -m pytest` (spec `2aqq1c` AC-4, AC-5).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:rk33e8` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/s2hrcv.jsonl`, inspected with `aw show s2hrcv`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit s2hrcv -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize s2hrcv --apply` (never raw `git mv`).
