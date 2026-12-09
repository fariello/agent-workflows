---
id: 57mam-pay35
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/57mam-pay35.jsonl; use `aw show 57mam-pay35`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update stale test comments referencing deleted selectors.read_front_matter_* readers

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the two remaining stale test comments that still name the deleted `selectors.read_front_matter_*` readers so they name their current `artifact_meta.read_loose_*` replacements (`artifact_meta.read_loose_id` and `artifact_meta.read_loose_status`). Confirm and document that the third comment site named in open backlog item `24qiq-tem33` (`agent_workflows/check_engine.py::_metadata_region`) and the cross-referenced `16bug-gac47` items are already resolved on `main`, so no production files require edits. This Implementation Plan Document (IPD) graduates open backlog item `24qiq-tem33`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Update remaining stale test comments

- [ ] E-01 In `tests/test_runner_shared.py`, update the class docstring of `CrossHostReadIdReExportTests` so it names `artifact_meta.read_loose_id` instead of the deleted `read_front_matter_id`, while preserving the `51fif-tog19 / 38suy-hoj73 E-03` provenance reference and leaving `test_cross_host_read_id_permissive_reader_reexport` unchanged.
  - Depends on: none
  - Expected outcome: `tests/test_runner_shared.py::CrossHostReadIdReExportTests` documents that both runner hosts expose `_read_id` bound to permissive `artifact_meta.read_loose_id`, zero `read_front_matter` matches remain in `tests/test_runner_shared.py`, and no executable test logic changes.
  - Execution state: pending

- [ ] E-02 In `tests/test_ipdrunner_runagy_shim.py`, update the inline comment inside `AgyParserAndDiscoveryTests.test_read_deps_and_set` so it names `artifact_meta.read_loose_status` (replacing the deleted `selectors.read_front_matter_status`) as the owner of permissive status reading tested in `tests/test_artifact_meta_legacy.py` and `tests/test_front_matter_loose_whitespace.py`, while preserving the `51fif-tog19 / 38suy-hoj73 E-04` explanation for dropping `_read_status` and leaving the test assertions unchanged.
  - Depends on: none
  - Expected outcome: `tests/test_ipdrunner_runagy_shim.py::AgyParserAndDiscoveryTests.test_read_deps_and_set` accurately describes `artifact_meta.read_loose_status` ownership, zero `read_front_matter` matches remain in `tests/test_ipdrunner_runagy_shim.py`, and no executable test logic changes.
  - Execution state: pending

### Task group 2: Verify zero stale references and run repository validation

- [ ] E-03 Run `git grep -n "read_front_matter" -- tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py agent_workflows/check_engine.py`, run the targeted test suites (`python3 -m pytest tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py`), run the bare full test suite (`python3 -m pytest`), and run `aw check all`.
  - Depends on: E-01, E-02
  - Expected outcome: The `git grep` check returns zero matches (exit `1` with empty stdout) across all three files named in backlog item `24qiq-tem33`, the targeted pytest run exits `0`, bare `python3 -m pytest` exits `0`, and `aw check all` exits `0`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- Executed IPD `64mar-tej41` (metastore Order 294, spec `45xew-rij49` C5) deleted the public loose-whitespace readers `selectors.read_front_matter_id`, `selectors.read_front_matter_status`, and `selectors.read_front_matter_blocks_release`. Their replacements are `agent_workflows/artifact_meta.py::read_loose_id`, `read_loose_status`, and `read_loose_blocks_release`.
- Both host runner modules (`agent_workflows/runners/oc.py::_read_id` and `agent_workflows/runners/agy.py::_read_id`) re-export `artifact_meta.read_loose_id`, and both document that `_read_status` is exposed on neither host because status reading is owned by `artifact_meta`.
- Permissive status reading through `artifact_meta` is covered by behavioral tests in `tests/test_artifact_meta_legacy.py` and `tests/test_front_matter_loose_whitespace.py`.
- Executed IPD `hrbbhy` (metastore Order 296, commit `bcb3c62b7`) already rewrote the stale `selectors.read_front_matter_id` comment above `agent_workflows/check_engine.py::_metadata_region` to refer to "the former `selectors` loose readers".
- Backlog item `16bug-gac47` is already `done` (2026-11-27), and its reader rows in `agent_workflows/review_basis.py`, `tests/test_artifact_meta_legacy_writer.py`, and `tests/test_readers_selectors_find.py` were retargeted onto `artifact_meta` by `64mar-tej41`.
- Intentional historical tombstone comments that explicitly mark `selectors.read_front_matter_*` as deleted or former (in the `agent_workflows/selectors.py` module docstring, the comment block below `agent_workflows/selectors.py::_read_status`, and the comment inside `agent_workflows/runner_shared.py::edge_satisfied`) explain migration continuity and are not stale claims that the deleted readers still exist.
- The repository test suite must run bare as `python3 -m pytest` (no `-n0`, no extra `-q`, no `-p no:randomly`).
- Cite code by symbol (`path::Symbol`) or by a quoted content string, with a line number only appended to one of those and never alone (`IPD-C801`).

## Findings

| Finding | Location | Evidence | Impact |
| --- | --- | --- | --- |
| Stale test class docstring still names deleted `read_front_matter_id`. | `tests/test_runner_shared.py::CrossHostReadIdReExportTests` | Class docstring reads: `51fif-tog19 / 38suy-hoj73 E-03: both hosts expose _read_id bound to permissive read_front_matter_id.` Both `oc_runipd._read_id` and `agy_runipd._read_id` now bind `artifact_meta.read_loose_id`. | Misleads future maintainers and agents reading the cross-host `_read_id` parity test about which symbol the runners bind. |
| Stale inline test comment still names deleted `selectors.read_front_matter_status`. | `tests/test_ipdrunner_runagy_shim.py::AgyParserAndDiscoveryTests.test_read_deps_and_set` | Inline comment reads: `status reading is owned by selectors.read_front_matter_status and tested in tests/.` That reader was deleted by `64mar-tej41`; permissive status reading is now owned by `artifact_meta.read_loose_status`. | Misleads readers about where status reading lives and causes grep audits for deleted `selectors.read_front_matter_*` names to hit live test comments. |
| Third site named in `24qiq-tem33` is already resolved on `main`. | `agent_workflows/check_engine.py::_metadata_region` | Commit `bcb3c62b7` (IPD `hrbbhy`) rewrote `documented at selectors.read_front_matter_id happened before.` to `between the former selectors loose readers and their callers happened before.` `git grep -n "read_front_matter" agent_workflows/check_engine.py` returns zero matches. | No edit to `agent_workflows/check_engine.py` is required; keeping it out of `Scope-Paths` avoids unnecessary churn on a core module. |
| Cross-referenced `16bug-gac47` rows are already resolved on `main`. | `agent_workflows/review_basis.py`, `tests/test_artifact_meta_legacy_writer.py`, `tests/test_readers_selectors_find.py` | Backlog item `16bug-gac47` is `done` (2026-11-27); `64mar-tej41` retargeted all three files to `artifact_meta`, and `git grep` shows zero `read_front_matter` matches in them. | Informational note only; no work remains for these files. |

## Proposed changes (ordered, validatable)

1. **`tests/test_runner_shared.py` (`CrossHostReadIdReExportTests`, E-01):**
   - Replace the stale class docstring:
     `"""51fif-tog19 / 38suy-hoj73 E-03: both hosts expose `_read_id` bound to permissive `read_front_matter_id`."""`
   - With an accurate docstring naming the current binding:
     `"""51fif-tog19 / 38suy-hoj73 E-03: both hosts expose `_read_id` bound to permissive `artifact_meta.read_loose_id`."""`
   - Leave `test_cross_host_read_id_permissive_reader_reexport` and all other classes in `tests/test_runner_shared.py` unchanged.

2. **`tests/test_ipdrunner_runagy_shim.py` (`AgyParserAndDiscoveryTests.test_read_deps_and_set`, E-02):**
   - Replace the stale second line of the inline comment:
     `# status reading is owned by selectors.read_front_matter_status and tested in tests/.`
   - With an accurate ownership comment:
     `# permissive status reading is owned by artifact_meta.read_loose_status and tested in tests/test_artifact_meta_legacy.py and tests/test_front_matter_loose_whitespace.py.`
   - Preserve the preceding line (`# 51fif-tog19 / 38suy-hoj73 E-04: _read_status was dropped because neither runner host exposes it;`) and the following legacy-dependency note, and leave all test statements unchanged.

3. **Verification pass (E-03):**
   - Confirm via `git grep` that zero `read_front_matter` matches remain in `tests/test_runner_shared.py`, `tests/test_ipdrunner_runagy_shim.py`, and `agent_workflows/check_engine.py`.
   - Run the targeted test files, the bare full test suite, and `aw check all`.

## Deferred / out of scope (with reason)

- `agent_workflows/check_engine.py::_metadata_region`: already fixed by commit `bcb3c62b7` (IPD `hrbbhy`), with zero `read_front_matter` matches remaining.
- `agent_workflows/selectors.py` (module docstring and tombstone comment below `_read_status`) and `agent_workflows/runner_shared.py::edge_satisfied` (dependency-status precedence comment): these explicitly label `selectors.read_front_matter_*` as "deleted", "used to live here", or "the former ... (now `artifact_meta.read_loose_status`)". They are accurate historical migration notes, not stale claims, and are outside the files named by `24qiq-tem33`.
- `agent_workflows/review_basis.py`, `tests/test_artifact_meta_legacy_writer.py`, and `tests/test_readers_selectors_find.py`: already retargeted by `64mar-tej41`, and backlog item `16bug-gac47` is already `done`.

## Scope check

- Over-scope: none. Only the two test files that still contain stale `read_front_matter_*` comments (`tests/test_runner_shared.py` and `tests/test_ipdrunner_runagy_shim.py`) are in `Scope-Paths`. Production code and already-fixed files are excluded.
- Under-scope: none. A repository-wide `git grep -n "read_front_matter"` across `agent_workflows/`, `tests/`, `tools/`, `docs/`, and `.aw/system/` confirmed that these two test comments are the only remaining stale references claiming `selectors.read_front_matter_*` still exists.

## Required tests / validation

- Zero-hit stale-reference check across all three files named in `24qiq-tem33`: `git grep -n "read_front_matter" -- tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py agent_workflows/check_engine.py` (expect empty output, exit `1`)
- Targeted test suites for both edited files: `python3 -m pytest tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py` (expect exit `0`)
- Full repository test suite (bare invocation): `python3 -m pytest` (expect exit `0`)
- Repository integrity gate: `aw check all` (expect exit `0`)

## Spec / documentation sync

- N/A. This chore updates two internal test comments to match the `artifact_meta.read_loose_*` ownership already established by executed IPD `64mar-tej41` and spec `45xew-rij49` C5. No specification or user-facing documentation changes are required.

## Open questions

### OQ-01: Should `agent_workflows/check_engine.py` be included in `Scope-Paths` even though backlog item `24qiq-tem33` names it?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Commit `bcb3c62b7` (IPD `hrbbhy`, metastore Order 296) already rewrote the stale `selectors.read_front_matter_id` comment above `agent_workflows/check_engine.py::_metadata_region` to reference "the former `selectors` loose readers", and `git grep -n "read_front_matter" agent_workflows/check_engine.py` returns zero matches. Keeping `agent_workflows/check_engine.py` out of `Scope-Paths` while confirming zero matches in E-03 / V-03 avoids editing a file that needs no change. Recommendation strength: very strong.

### OQ-02: Should the historical migration comments mentioning deleted `read_front_matter_*` readers in `agent_workflows/selectors.py` and `agent_workflows/runner_shared.py` also be edited?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: No. Those three sites explicitly mark the old names as deleted or former ("which replaced this module's deleted `read_front_matter_*` readers", "that used to live here ... were deleted by metastore `64mar-tej41`", and "the former `selectors.read_front_matter_status` (now `artifact_meta.read_loose_status`)"). They preserve migration traceability, are factually accurate, and are not named in backlog item `24qiq-tem33`. Recommendation strength: very strong.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `git diff tests/test_runner_shared.py` showing only the `CrossHostReadIdReExportTests` class docstring updated from `read_front_matter_id` to `artifact_meta.read_loose_id` with `51fif-tog19 / 38suy-hoj73 E-03` preserved and no executable lines altered, together with the passing pytest output for `tests/test_runner_shared.py::CrossHostReadIdReExportTests`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff tests/test_ipdrunner_runagy_shim.py` showing only the inline comment inside `AgyParserAndDiscoveryTests.test_read_deps_and_set` updated from `selectors.read_front_matter_status` to `artifact_meta.read_loose_status` (citing `tests/test_artifact_meta_legacy.py` and `tests/test_front_matter_loose_whitespace.py`) with `51fif-tog19 / 38suy-hoj73 E-04` preserved and no executable lines altered, together with the passing pytest output for `tests/test_ipdrunner_runagy_shim.py::AgyParserAndDiscoveryTests::test_read_deps_and_set`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the command and empty output (exit `1`) of `git grep -n "read_front_matter" -- tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py agent_workflows/check_engine.py`, the passing output of `python3 -m pytest tests/test_runner_shared.py tests/test_ipdrunner_runagy_shim.py` (exit `0`), the pass summary of bare `python3 -m pytest` (exit `0`), and the output of `aw check all` (exit `0`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after explicit human approval (`status: approved`). EXECUTION CONTRACT:
1. Open questions: all open questions are resolved (`OQ-01` and `OQ-02` resolved, non-blocking).
2. Scope fence: restrict edits to the declared `scope_paths` (`tests/test_runner_shared.py`, `tests/test_ipdrunner_runagy_shim.py`). Do not expand scope casually; if the work genuinely requires a file outside the fence, justify it in the two-way scope reconciliation at finalize.
3. Honesty rule: every `E-*` and `V-*` item must be performed and validated with real pasted command output before finalization; never claim a test or check passed without running it and pasting its output.
4. Commit discipline: commit all changes inside an isolated worktree using `aw commit 57mam-pay35 -- <paths>`; never use `git add -A`, bare `git add`, `git commit -a`, or raw `git commit`, and never push without an explicit human request.
5. Lifecycle transition: never perform a hand-rolled `git mv` to `.aw/records/plans/executed/`. Under runner-driven execution (`aw oc run` / `aw agy run`), the runner owns the begin receipt and finalization, so leave the plan in `.aw/records/plans/pending/` after recording all `E-*` and `V-*` evidence. Under standalone execution, run `aw ipd begin 57mam-pay35 --actor <agent/model>` before editing and run `aw ipd lint --phase pre-transition` followed by `aw ipd finalize 57mam-pay35 --actor <agent/model> --message "<summary>" --apply` on completion.
