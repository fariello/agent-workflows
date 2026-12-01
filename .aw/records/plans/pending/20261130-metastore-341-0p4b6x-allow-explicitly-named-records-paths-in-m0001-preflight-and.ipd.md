# IPD: Allow explicitly named records paths in m0001 preflight and include-paths

- Date: 2026-11-30
- Kind: child
- Concern: Rehearsal `5qyba0` (`run-20261130T043438Z-3007337`) showed that `.aw/system/cutover/metastore-docs.cutover.patch` modifies 9 files under `.aw/records/` (7 records `README.md` files plus 2 implemented legacy-timestamp specs). Today `agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records` unconditionally refuses all 9 paths as `UNCOMMITTED` without `--force`, `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths` and spec `4sd62s` section 5.2 step 7 refuse every path under the records root, and 5 of the 7 patched READMEs produce zero migration operations so `_collect_stageable_paths` never stages them before `_step_4a_write_marker`. This blocks `5qyba0` E-03 and `cxxmyv` E-10 from producing one cutover commit without `--force`.
- Scope: Amend spec `4sd62s` section 5.2 step 1 and step 7, update `m0001_metadata_v2.normalize_include_paths`, `m0001_preflight.check_preflight` / `_check_uncommitted_records`, `m0001_metadata_v2.run`, and `cli.py` `--include-paths` help text so explicitly named non-directory, non-gitignored files under `.aw/records/` (excluding generated `meta/` logs) pass preflight without `--force` and are staged into the single cutover commit before step 4a writes `terminal_commit_marker.json`, while unlisted dirty `.aw/records/` files and `meta/` paths still fail closed. Add behavioral tests in `tests/test_m0001_extra_paths.py` and `tests/test_m0001_preflight.py`.
- Scope-Paths: .aw/records/plans/pending/20261130-metastore-341-0p4b6x-allow-explicitly-named-records-paths-in-m0001-preflight-and.ipd.md, .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md, agent_workflows/migrations/m0001_metadata_v2.py, agent_workflows/migrations/m0001_preflight.py, agent_workflows/cli.py, tests/test_m0001_extra_paths.py, tests/test_m0001_preflight.py
- Item-Dependencies: executed:0zylig
- Status: to-review
- Review-Depth: standard
- Short-Description: Allow explicitly included .aw/records/ paths (excluding meta/) in m0001 preflight, --include-paths, and spec 4sd62s 5.2
- Work-Kind: bug
- Priority: high
- From-Spec: 4sd62s
- From-Backlog: blnx50
- Blocks-Release: next
- Set: metastore
- Order: 341
- Highest E allocated: 05
- Author: antigravity/gemini
- Id: 0p4b6x

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history

- 2026-12-01 to-review (aw set): Authored review-ready metastore cutover rehearsal prerequisite plan from 5qyba0 findings
- 2026-12-01 draft (antigravity/gemini): created.

## Goal

Enable `aw migrate metadata --apply --include-paths ...` to carry all 9 `.aw/records/` files modified by `.aw/system/cutover/metastore-docs.cutover.patch` (7 records READMEs and 2 implemented specs) into the single cutover commit without `--force`, while continuing to refuse unlisted uncommitted `.aw/records/` modifications and any path under `records_root / "meta"`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: spec amendment

- [ ] E-01 Amend `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` in Section 5.2 step 1 and Section 5.2 step 7 so that: (1) `--include-paths` accepts explicitly named tracked or existing non-ignored files under the records root except generated `meta/` log paths (`records_root / "meta"`), and still refuses directories, gitignored files, paths outside the repository, paths neither tracked nor present on disk, and `meta/` paths; and (2) the step-1 uncommitted-records preflight exempts only dirty `.aw/records/` entries explicitly listed in `--include-paths` while still refusing any unlisted dirty file under `.aw/records/` without `--force`.
  - Depends on: none
  - Expected outcome: Spec `4sd62s` Section 5.2 step 1 and step 7 define the explicit `--include-paths` records-root allowance, `meta/` exclusion, and scoped preflight exemption unambiguously.
  - Execution state: pending

### Task group 2: migration preflight and `--include-paths` handling

- [ ] E-02 Update `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths`, `agent_workflows/migrations/m0001_metadata_v2.py::run`, and `agent_workflows/cli.py` (`--include-paths` parser help). In `normalize_include_paths`, replace the blanket `records_root` refusal with a targeted refusal for `records_root / "meta"` (`resolved == meta_res or meta_res in resolved.parents`) so explicitly named tracked/existing unignored files under `records_root` (both non-record READMEs and convertible records) are accepted and passed into `_collect_stageable_paths` before `_step_4a_write_marker`. In `m0001_metadata_v2.run`, pass `allowed_uncommitted=included` to `m0001_preflight.check_preflight`. Update the `--include-paths` help string in `agent_workflows/cli.py` to match.
  - Depends on: E-01
  - Expected outcome: `normalize_include_paths` accepts explicitly named `.aw/records/` files outside `meta/`, refuses `.aw/records/meta/...`, and forwards the validated `included` paths to `check_preflight`.
  - Execution state: pending

- [ ] E-03 Update `agent_workflows/migrations/m0001_preflight.py::check_preflight` and `_check_uncommitted_records` to accept `allowed_uncommitted: Optional[Sequence[str]] = None`. In `_check_uncommitted_records`, run `git status --porcelain -z` (handling both ordinary `XY path\0` entries and rename/copy `XY new\0old\0` entries) and resolve dirty paths relative to the repository root (or companion records git root). Exempt an entry only when every path in that entry appears in the normalized `allowed_uncommitted` set; if any unlisted dirty entry remains under `records_root` and `force=False`, append the `UNCOMMITTED` failure naming only the unlisted entries.
  - Depends on: E-02
  - Expected outcome: Dirty `.aw/records/` files explicitly named in `--include-paths` pass step-1 preflight without `--force`, while any unlisted dirty `.aw/records/` file still fails closed with `UNCOMMITTED`.
  - Execution state: pending

### Task group 3: behavioral tests and validation

- [ ] E-04 Update `tests/test_m0001_extra_paths.py` (including `test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing`) and `tests/test_m0001_preflight.py` with behavioral tests proving: (1) `.aw/records/meta/...` is refused by `--include-paths`; (2) explicitly included dirty `.aw/records/` READMEs (with zero migration operations) and patched convertible legacy records pass dry-run and `--apply` preflight without `--force` and are staged in the single migration commit alongside converted logs before `_step_4a_write_marker`; and (3) an unlisted dirty file under `.aw/records/` still refuses with `UNCOMMITTED` without `--force`.
  - Depends on: E-03
  - Expected outcome: Targeted preflight and extra-path test modules pass and cover all allow, exempt, stage, and fail-closed paths.
  - Execution state: pending

- [ ] E-05 Run `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py tests/test_m0001_roundtrip.py tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py` and then the bare core test suite (`python3 -m pytest`). Verify both cutover patches still apply cleanly against `HEAD` and no regressions were introduced.
  - Depends on: E-04
  - Expected outcome: All targeted suites, both cutover patch guard suites, and the bare core test suite exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `.aw/system/cutover/metastore-docs.cutover.patch` modifies 9 paths inside `.aw/records/`: 7 `README.md` files (`backlog`, `plans`, `prompts`, `releases`, `reviews`, `specs`, `walkthroughs`) and 2 implemented legacy-timestamp specs (`20260726-1340-01-ipd-spec.spec.md`, `20260802-1904-01-ipd-structure-and-linting.spec.md`).
- `agent_workflows/migrations/m0001_metadata_v2.py::run` already validates `include_paths` via `normalize_include_paths` before calling `m0001_preflight.check_preflight`, so the normalized allowlist is available in step 1 without changing phase ordering.
- For the 2 patched implemented specs, `_stage_scratch` copies working-tree bytes into scratch before step-3 rename and step-4 conversion; `_collect_stageable_paths` deduplicates `rename_rm` (`src`) with `include_paths` via `seen`, and `git add -A` stages both the removal of the old path and addition of the renamed/converted path cleanly.
- Neither `agent_workflows/migrations/m0001_preflight.py` nor `tests/test_m0001_extra_paths.py` is modified by either cutover patch. `agent_workflows/migrations/m0001_metadata_v2.py` has one EOF hunk in `.aw/system/cutover/metastore-code.cutover.patch` (`def rollback(...)`), and `agent_workflows/cli.py` has hunks far away from the `--include-paths` parser definition.
- `tests/test_m0001_extra_paths.py::test_include_paths_are_inert_without_apply_and_bad_paths_refuse_before_writing` currently asserts `"inside the records root"` for a plan path and must be updated to assert the new `meta/` refusal and records-root inclusion contract.

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/migrations/m0001_preflight.py::_check_uncommitted_records` | Unconditionally appends `UNCOMMITTED` for any dirty path under `records_root` when `force=False`, blocking all 9 `.aw/records/` files patched by `metastore-docs.cutover.patch`. |
| F-02 | `agent_workflows/migrations/m0001_metadata_v2.py::normalize_include_paths` and spec `4sd62s` Section 5.2 step 7 | Refuses every path under `records_root`, leaving the 5 zero-operation patched READMEs unable to enter `_collect_stageable_paths` even when `--force` is passed. |
| F-03 | `agent_workflows/migrations/m0001_metadata_v2.py::run` | Already invokes `normalize_include_paths` prior to `m0001_preflight.check_preflight`, enabling a clean `allowed_uncommitted=included` hand-off without altering migration order. |

## Proposed changes (ordered, validatable)

1. E-01: Amend spec `4sd62s` Section 5.2 step 1 and step 7 for explicitly included records-root paths (excluding `meta/`).
2. E-02: Update `m0001_metadata_v2.normalize_include_paths`, `m0001_metadata_v2.run`, and `cli.py` `--include-paths` help text.
3. E-03: Add `allowed_uncommitted` filtering using `git status --porcelain -z` in `m0001_preflight.check_preflight` and `_check_uncommitted_records`.
4. E-04: Update and expand behavioral tests in `tests/test_m0001_extra_paths.py` and `tests/test_m0001_preflight.py`.
5. E-05: Run targeted suites, both cutover patch guards, and the bare core test suite.

```mermaid
flowchart TD
    A["E-01: Amend spec 4sd62s 5.2 step 1 & step 7"] --> B["E-02: normalize_include_paths allows .aw/records/ except meta/"]
    B --> C{"Path under records_root/meta/?"}
    C -->|Yes| D["Refuse run before preflight"]
    C -->|No| E["E-03: _check_uncommitted_records exempts listed paths"]
    E --> F{"Any unlisted dirty .aw/records/ file?"}
    F -->|Yes & not force| G["Refuse with UNCOMMITTED"]
    F -->|No| H["Stage migration ops + included paths before step 4a marker"]
    H --> I["E-04 & E-05: Behavioral tests & cutover patch guards pass"]
```

## Deferred / out of scope (with reason)

- Preserving inline `Short-Description` and adding cached-only journal reuse (`--describe-limit 0`).
  - Carrier: wej4v0
- Clearing the 21 post-migration `aw check meta` findings.
  - Carrier: n8c11t
- Clearing AC-1, AC-1b, and AC-9 failures in `metastore-acceptance-demo.sh` and the cutover patches.
  - Carrier: i1gsan
- Honoring `terminal_commit_marker.json` in `ipd-status-untooled-gate`, preserving executable file modes in `m0001`, and formatting/linting `metastore-code.cutover.patch` under `ruff v0.4.4`.
  - Carrier: 3xpxrk
- Full clone cutover rehearsal.
  - Carrier: 5qyba0

## Scope check

- Over-scope: none. Only the `--include-paths` allowance, step-1 uncommitted-records exemption, matching spec `4sd62s` text, and tests are touched.
- Under-scope: none. Covers all 9 `.aw/records/` paths in `metastore-docs.cutover.patch` (both non-record READMEs and convertible implemented specs) and keeps `meta/` and unlisted dirty files fail-closed.

## Required tests / validation

- `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py tests/test_m0001_roundtrip.py`
- `python3 -m pytest tests/test_metastore_cutover_patch.py tests/test_metastore_cutover_code_patch.py`
- `python3 -m pytest` (bare core gate)

## Spec / documentation sync

- Updates `.aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` Section 5.2 step 1 and step 7 (E-01) and `agent_workflows/cli.py` `--include-paths` help text (E-02). No user-facing README edits are required here; post-cutover README updates remain in `metastore-docs.cutover.patch`.

## Open questions

None open.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) - as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction - name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff -- .aw/records/specs/approved/20260925-metastore-01-4sd62s-artifact-metadata-store.spec.md` showing the Section 5.2 step 1 and step 7 updates permitting explicitly named non-`meta/` records-root files and preserving fail-closed behavior for `meta/` and unlisted dirty files.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_metadata_v2.py agent_workflows/cli.py` showing `normalize_include_paths` refusing `records_root / "meta"` while accepting other records-root files, `run` passing `allowed_uncommitted=included` to `check_preflight`, and updated `--include-paths` help text.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `git diff -- agent_workflows/migrations/m0001_preflight.py` showing `allowed_uncommitted` in `check_preflight` and `_check_uncommitted_records` with `git status --porcelain -z` parsing and fail-closed `UNCOMMITTED` reporting for unlisted entries.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: paste `python3 -m pytest tests/test_m0001_extra_paths.py tests/test_m0001_preflight.py -v` output showing every test passing, including the `meta/` refusal test, the zero-op README + patched record inclusion test without `--force`, and the unlisted dirty file refusal test.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: paste the actual pytest summary output for `tests/test_m0001_roundtrip.py`, `tests/test_metastore_cutover_patch.py`, `tests/test_metastore_cutover_code_patch.py`, and the bare core gate `python3 -m pytest` (all 0 failed).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after `executed:0zylig`. Commit all changes path-scoped through `aw commit 0p4b6x -- <paths>`, verify `aw ipd lint --phase pre-transition`, and finalize via `aw ipd finalize`. Never push.
