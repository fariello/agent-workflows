---
id: rk33e8
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/rk33e8.jsonl; use `aw show rk33e8`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add mnemonic set ID rules and wire specs, backlog, and IPD scaffold creators

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

`aw specs new`, `aw backlog new`, and `aw ipd scaffold` still mint six-character IDs via unlocked `mint_id6` instead of the lock-guarded repository issuance gate (`ffuujj`) for the current `MNCuVCu-CuVCuMN` artifact ID format (where `M` is an ASCII digit in `1-9`, `N` is an ASCII digit in `0-9`, `Cu` is a lowercase ASCII consonant excluding `l` (`bcdfghjkmnpqrstvwxyz`), and `V` is a lowercase ASCII vowel (`aeiou`), for example `43bim-tox82`, spec `2aqq1c` R1), and `aw specs new` and `aw backlog new` (when `--set` is omitted) still repeat the minted artifact ID in the `<setid>` filename and metadata slot instead of emitting a letter-first mnemonic `<setid>` (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2).

## Scope

Wire `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py` (`aw specs new --set <mnemonic>`) to `artifact_core.allocate_and_create`, `config.validate_setid_for_authoring`, and `artifact_naming.derive_mnemonic_set_id` from Order 13 (`ffuujj`); align the two existing `aw specs new` filename-pinning tests (`tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py`); and add behavioral core tests in `tests/test_mnemonic_setids.py` (7 work files). Replaces the creator-wiring half of superseded `k6s16e` (`03a2`). EXCLUDES config/allocator/naming primitives (`ffuujj`), the remaining five minting modules and `check_engine.py` `check.setid-mnemonic` (`s2hrcv`), and opt-in enablement/docs sync (`lgh4yc`).

## Goal

Ensure `aw specs new`, `aw backlog new`, and `aw ipd scaffold` (including `--from-backlog` graduation) allocate IDs through the lock-guarded repository issuance gate (supporting both `id6` default and `id10` opt-in) and always write letter-first mnemonic `<setid>` values instead of repeating an artifact ID (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Wire specs, backlog, and IPD scaffold creators to allocator and mnemonic set IDs

- [ ] E-01 Update `agent_workflows/specs.py` and `agent_workflows/cli.py` (`aw specs new`) to support `--set <mnemonic>`, derive mnemonic `<setid>` values by default, and allocate/create under `artifact_core.allocate_and_create` (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/cli.py`: add `--set <mnemonic>` to `p_specs_new` and update `p_specs_new`'s help text (zero em/en dashes) to describe `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md`.
  - `agent_workflows/specs.py`: in `run_new`, validate all inputs (including explicit `--set` via `config.validate_setid_for_authoring`, emitting a warning note on 15-24 chars and refusing invalid/ID-shaped `--set` with exit 2) BEFORE locking/allocating; when `--set` is omitted, derive a mnemonic via `artifact_naming.derive_mnemonic_set_id(slug_arg or title, default="spec", forbidden_ids=...)`; run ID allocation and `artifact_meta.create` inside `artifact_core.allocate_and_create` (skipping writes on dry-run) and write the mnemonic `set_id` to BOTH `build_clustered_name(set_id=...)` AND `spec_fields["set"]` (never repeating the spec ID).
  - Depends on: none
  - Expected outcome: `aw specs new` (with and without `--set`, including digit-leading titles) writes `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md` under both `id6` and `id10` issuance modes while refusing invalid or ID-shaped `--set` values.
  - Execution state: pending

- [ ] E-02 Update `agent_workflows/backlog.py` and `agent_workflows/ipd_authoring.py` to allocate/create under `artifact_core.allocate_and_create` and enforce mnemonic `<setid>` rules (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5):
  - `agent_workflows/backlog.py`: in `run_new`, move lock-guarded ID allocation and `artifact_meta.create` AFTER all input validations; validate explicit `--set` via `config.validate_setid_for_authoring`; when `--set` is omitted, derive a mnemonic via `artifact_naming.derive_mnemonic_set_id(slug or item.summary, default="item", forbidden_ids=...)` instead of `item.set = _setid_arg or item.id`; assemble the filename via `artifact_naming.build_clustered_name(..., artifact_type="backlog")`; run allocation and `artifact_meta.create` under `artifact_core.allocate_and_create` (skipping writes on dry-run).
  - `agent_workflows/ipd_authoring.py`: in `run_scaffold`, validate `--set` through `config.validate_setid_for_authoring` (also passing `from_backlog` in `forbidden_ids` so graduating a backlog item refuses copying the backlog item's artifact ID as the new plan's `<setid>`, and checking `plan_id` when `--path` supplies one); route BOTH mint sites (default path and `--legacy-name` fallback) plus `artifact_meta.create` through `artifact_core.allocate_and_create` (skipping writes on dry-run).
  - Depends on: E-01
  - Expected outcome: `aw backlog new` and `aw ipd scaffold` (including `--from-backlog`) mint IDs through the lock-guarded issuance gate and always write valid letter-first mnemonic `<setid>` values.
  - Execution state: pending

- [ ] E-03 Align the two existing `aw specs new` filename-pinning tests (`tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py`) and add behavioral core tests in `tests/test_mnemonic_setids.py` (`pytestmark = pytest.mark.core`, fast in-process, zero `inspect`/`ast` checks per `GUIDING_PRINCIPLES.md` P16) covering `aw specs new` (with/without `--set`, digit-leading titles), `aw backlog new` (with/without `--set`), and `aw ipd scaffold` (including `--from-backlog <id>`) under both `id6` default and `id10` opt-in modes, refusing ID-shaped, own-ID, existing-ID, backlog-ID, uppercase, digit-leading, `> 24`-char, and newline-bearing `--set` values, warning on 15-24 chars, and confirming dry-run writes zero files and zero claims (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Depends on: E-02
  - Expected outcome: Aligned existing spec tests and all tests in `tests/test_mnemonic_setids.py` pass deterministically under the `core` tier.
  - Execution state: pending

- [ ] E-04 Run static, leak, targeted pytest, and full core-suite verification across the declared work `scope_paths`: `ruff check` and `ruff format --check` on the 7 work files, `python3 -m mypy agent_workflows`, `aw check-local-leaks`, the targeted pytest suite in `## Required tests / validation`, and bare `python3 -m pytest` (spec `2aqq1c` AC-4, AC-5).
  - Depends on: E-03
  - Expected outcome: Static checks, leak checks, targeted spec/backlog/ipd-authoring tests, and the core pytest suite pass cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_spec_id6_filenames.py::TestSpecProducer.test_new_preview_then_apply_conformant` and `tests/test_specs_date_containment.py` pin `aw specs new` to the old `YYYYMMDD-<id6>-01-<id6>-<slug>.spec.md` shape and patch `specs.core.mint_id6`; both must be aligned in the same commit that switches `aw specs new` to mnemonic `<setid>` and `allocate_and_create`.
- `agent_workflows/backlog.py::run_new` previously called `core.mint_id6` before input validation and defaulted `item.set = _setid_arg or item.id`.
- `agent_workflows/ipd_authoring.py::run_scaffold` has two mint sites (clustered path and `--legacy-name`); both must route through `allocate_and_create`.

## Findings

| Finding | Evidence | Impact on this plan |
| --- | --- | --- |
| `aw specs new` and `aw backlog new` repeat artifact IDs as `<setid>` and two existing spec tests pin that old shape | `specs.run_new`, `backlog.run_new`, `ipd_authoring.run_scaffold`, `TestSpecProducer.test_new_preview_then_apply_conformant` (`tests/test_spec_id6_filenames.py`), `tests/test_specs_date_containment.py` | Wire all three creators to `allocate_and_create` and `validate_setid_for_authoring`/`derive_mnemonic_set_id`, and align both spec tests in the same plan |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    A["specs.py & cli.py: add --set, default mnemonic setid, allocate_and_create"] --> B["backlog.py & ipd_authoring.py: validate before lock, default mnemonic, --from-backlog guard, allocate_and_create"]
    B --> C["tests/test_mnemonic_setids.py + aligned spec tests: spec 2aqq1c AC-4 & AC-5 tests"]
    C --> D["Validation: ruff, mypy, check-local-leaks, targeted pytest, bare pytest"]
```

1. Add `--set` and mnemonic/allocator wiring to `specs.py` and `cli.py` (`aw specs new`).
2. Wire `backlog.py` (`run_new`) and `ipd_authoring.py` (`run_scaffold`, both mint sites and `--from-backlog` guard) to `allocate_and_create` and mnemonic `<setid>` validation/derivation.
3. Align `tests/test_spec_id6_filenames.py` and `tests/test_specs_date_containment.py`, add `tests/test_mnemonic_setids.py`, and run full verification.

## Deferred / out of scope (with reason)

- Config policy, cross-worktree allocator, and pure `artifact_naming` mnemonic helpers: owned by Order 13 (`ffuujj`).
  - Carrier: ffuujj
- Remaining five minting modules (`releases`, `prompts`, `research_cmd`, `set_records`, `artifact_rename`) and `check_engine.py` `check.setid-mnemonic`: owned by Order 15 (`s2hrcv`).
  - Carrier: s2hrcv
- Opt-in enablement preflight, mixed-format rehearsal, and docs/spec sync: owned by Order 16 (`lgh4yc`).
  - Carrier: lgh4yc

## Scope check

- Over-scope: none. Bounded to 7 work files (4 production modules + 3 test files); default issuance remains `"id6"`.
- Under-scope: none. All spec, backlog, and plan creation flows and their breaking tests are covered cleanly.

## Required tests / validation

- `python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py tests/test_specs_verbs.py tests/test_specs_from_backlog.py tests/test_backlog.py tests/test_ipd_authoring.py`
- `ruff check` and `ruff format --check` on `agent_workflows/specs.py`, `agent_workflows/backlog.py`, `agent_workflows/ipd_authoring.py`, `agent_workflows/cli.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, and `tests/test_mnemonic_setids.py`
- `python3 -m mypy agent_workflows`
- `aw check-local-leaks`
- Bare `python3 -m pytest`

## Spec / documentation sync

- Updates `aw specs new --help` in `agent_workflows/cli.py` (with zero em/en dashes). Standing specs and quickstart updates are owned by Order 16 (`lgh4yc`).

## Open questions

None blocking.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result (which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw specs new --help` showing `--set` (zero em/en dashes) plus passing test output from `tests/test_mnemonic_setids.py`, `tests/test_spec_id6_filenames.py`, `tests/test_specs_date_containment.py`, `tests/test_specs_verbs.py`, and `tests/test_specs_from_backlog.py` proving `aw specs new` (with and without `--set`) writes `YYYYMMDD-<mnemonic>-01-<id>-<slug>.spec.md` under `id6` and `id10` modes (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste passing output from `python3 -m pytest -v tests/test_backlog.py tests/test_ipd_authoring.py` plus test nodes in `tests/test_mnemonic_setids.py` proving `aw backlog new` and `aw ipd scaffold` (including `--from-backlog`) allocate via `allocate_and_create`, emit mnemonic `<setid>` values, and refuse ID-shaped or backlog-ID `--set` arguments (spec `2aqq1c` R2.1-R2.5, R3.1-R3.5, R4.2, AC-4, AC-5).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `python3 -m pytest -v tests/test_mnemonic_setids.py tests/test_spec_id6_filenames.py tests/test_specs_date_containment.py` showing every test node PASSED (0 failed) under `@pytest.mark.core` (spec `2aqq1c` AC-4, AC-5), and `rg -n "^(import|from) (inspect|ast)\b" tests/test_mnemonic_setids.py` returning exit 1.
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
1. **Approval & prerequisite gate:** Execute only after human approval (`status: approved`), governing spec `2aqq1c` approval, and `executed:ffuujj` reached `executed` on disk.
2. **Scope fence:** Limit all edits to declared `scope_paths` (recorded in `.aw/records/meta/rk33e8.jsonl`, inspected with `aw show rk33e8`). Any necessary extra path or omitted declared path must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** Paste actual post-final-edit command output into every `V-01..V-04` `Observed evidence:` field after re-running every required check. Never mark a `V-*` item `pass` from memory or before the final edit.
4. **Isolation, commit, and push hygiene:** Do all editing, test runs, and commits inside an isolated git worktree (never edit directly on `main`). Commit only modified paths through `aw commit rk33e8 -- <paths>` (never raw `git commit`, `git add -A`, `-a`, or `--no-verify`), and never push, tag, or release without an explicit human directive.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner owns the terminal transition to `.aw/records/plans/executed/`; do NOT run `aw ipd finalize` or `git mv` into `executed/`. In a standalone (non-runner) execution after all `E-*` are `performed` and all `V-*` are `pass`, finalize via `aw ipd finalize rk33e8 --apply` (never raw `git mv`).
