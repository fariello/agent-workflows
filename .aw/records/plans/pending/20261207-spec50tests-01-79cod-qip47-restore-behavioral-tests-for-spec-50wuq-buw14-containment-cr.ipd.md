---
id: 79cod-qip47
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/79cod-qip47.jsonl; use `aw show 79cod-qip47`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Restore behavioral tests for spec 50wuq-buw14 containment criteria

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Restore behavioral test coverage for the thirteen acceptance criteria of specification `50wuq-buw14` (`.aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`) left unverified after the 2026-09-24 test suite trim (commit `19313eed7`): `A1`, `A3`, `A4`, `A5b`, `A5c`, `A7` (including `path_is_worker_forbidden`), `A11`, `A13`, `A15b`, `A17`, `A18`, `A19`, and `A20`. This Implementation Plan Document (IPD) graduates open backlog item `59dus-cot33` (`.aw/records/backlog/open/20261025-specaudit-01-59dus-cot33-50wuq-buw14-restore-tests.backlog.md`) by adding four behavioral test suites (`tests/test_lane_prompt_purity.py`, `tests/test_lane_submission_collection.py`, `tests/test_missing_input_repair.py`, and `tests/test_lane_containment_posture_and_summary.py`) so the maintainer can later review and advance specification `50wuq-buw14` to `implemented`. Every test added by this plan must verify observable runtime outcomes in accordance with `GUIDING_PRINCIPLES.md` Principle 16 (P16) and must not inspect production source code, Abstract Syntax Trees (ASTs), docstrings, or module dictionaries.

```mermaid
erDiagram
    test_lane_prompt_purity ||--o{ runners_oc_and_agy : "tests A1 A17 A20"
    test_lane_prompt_purity ||--o{ lane_containment : "checks paths and policy"
    test_lane_submission_collection ||--o{ lane_containment : "tests A3 A4 A5b A18"
    test_lane_submission_collection ||--o{ runner_shared : "reconciles disposition"
    test_missing_input_repair ||--o{ lane_containment : "tests A7 A19"
    test_missing_input_repair ||--o{ worktree_lease : "verifies path_is_worker_forbidden"
    test_lane_containment_posture_and_summary ||--o{ ipd_lifecycle : "tests A11 role and holder gate"
    test_lane_containment_posture_and_summary ||--o{ runners_oc_and_agy : "tests A11 A13 A15b A5c"
    test_lane_containment_posture_and_summary ||--o{ lane_containment : "verifies attachments and summary"
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Restore prompt purity, escape hatch, and ordering tests

- [ ] E-01 Create `tests/test_lane_prompt_purity.py` to cover specification `50wuq-buw14` criteria `A1` (`R1.1`, `R1.2`), `A17` (`R1.4`, `R3.1`), and `A20` (`R4.6`) across both `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`.
  1. **A1 isolated prompt purity and negative controls**: parameterize over both `oc` and `agy` drivers. Build isolated execute (`recovery=False`) and recovery (`recovery=True`, with out-of-lane prior-attempt `prompt` and `log` paths and a prior worktree notice) prompts via each driver's `build_prompt(..., lane_root=lane)`. Assert `lane_containment.absolute_paths_outside_lane(prompt, lane) == []`. Add two negative controls: (a) inject an out-of-lane absolute path into the emitted prompt and assert `absolute_paths_outside_lane` returns that path; (b) assert no exception-authorizing clause appears in the emitted prompt, and assert that a reworded exception clause paired with the out-of-lane paths it excepts causes the composite check (path scan plus outside-with-permission semantic check) to fail.
  2. **A17 workspace rule and missing-input escape hatch**: for both drivers, assert the emitted isolated prompt contains the plain-language Current Working Directory (CWD) workspace rule (`COMPLETE authorized workspace`, `it is your working directory`, `ISOLATED GIT WORKTREE`, and `do NOT climb out with a relative path`) and the literal token form `AW_MISSING_INPUT:<repo-relative-path>:<why it is required>`. Assert the projected submission paths (`prompt_run_dir`, `prompt_decisions`, `prompt_outcome`) appear in the prompt as relative paths and are not labeled `External run directory` or `Driver report:`. Confirm that a non-isolated prompt (`lane_root=None`) omits `## Work here`.
  3. **A20 R4.6 ordering under active host denial**: construct the isolated OpenCode policy environment with `lane_containment.build_permission_policy_env` and verify the serialized `OPENCODE_CONFIG_CONTENT` denies `"external_directory"` and `"question"`. Contrast two states in a dedicated non-tabular test (with a one-line docstring noting the contrast): (a) a pre-`R1.1` prompt containing absolute driver-owned paths outside the lane fails `absolute_paths_outside_lane` and, when those paths are routed through `lane_containment.MissingInputObserver.observe_denied_permission` to model active `external_directory` denial, produces `verdict == "refused"` and sets `observer.paused` to `True`; (b) the shipped isolated prompt from both drivers produces `absolute_paths_outside_lane == []` with every submission target inside the lane, triggering no denial.
  - Depends on: none
  - Expected outcome: `tests/test_lane_prompt_purity.py` exists, contains zero source-inspection or AST checks, and passes under `python3 -m pytest tests/test_lane_prompt_purity.py`.
  - Execution state: pending

### Task group 2: Restore submission collection, idempotency, receipt, and copy tests

- [ ] E-02 Create `tests/test_lane_submission_collection.py` to cover specification `50wuq-buw14` criteria `A3` (`R2.1`), `A4` (`R2.3`), `A5b` (`R2.5`), and `A18` (`R2.2`).
  1. **A3 closed-loop reconciliation**: set up a temporary repository with a pending plan, a lane directory, and a run directory. Have the worker write a lane-relative outcome file declaring `"disposition": "executed"` (and a second contrast case declaring `"disposition": "blocked"`). Verify in a non-tabular contrast test that before collection `runner_shared.reconcile_disposition(repo, item, run_dir, exit_code=0)` degrades to the empty-outcome fallback `("fail-verify", None)`, and after `lane_containment.collect_lane_submissions` the submission exists at `<run_dir>/outcomes/<slug>.json` and `reconcile_disposition` returns the collected worker outcome (`("fail-gate", outcome)` for self-claimed `"executed"` on a pending plan under the anti-fabrication rule, and `("blocked", outcome)` for `"blocked"`), with `outcome` populated rather than `None`. Also verify that an isolated turn with no submissions reconciles without raising and that a non-isolated call (`lane_root=None`) returns `None` and writes no receipt.
  2. **A18 copy-not-move preservation**: write outcome, report, and decisions files inside the lane, run `collect_lane_submissions`, and assert every source file inside the lane still exists with byte-identical content while the driver-side destinations hold the copied bytes and `<run_dir>/execution-report.md` is never overwritten (the worker report lands under `<run_dir>/lane-reports/`).
  3. **A4 idempotent decisions collection with sibling preservation**: write a sibling lane's decisions contribution first and collect it, then run the target attempt's `collect_lane_submissions` twice (and separately test a revised contribution on the second run). Assert explicitly in both halves that (a) the target attempt's `<!-- aw:lane-decisions ... -->` block appears exactly once and a repeated identical run leaves `decisions-and-questions.md` byte-identical, and (b) the sibling lane's block and any pre-existing register header remain intact after both collections.
  4. **A5b four receipt states, recorded failure, and attempt keying**: verify `lane_containment.read_collection_receipt` distinguishes all four states without inspecting run-directory submission outputs: (a) uncollected returns `None`; (b) collected returns `status == "complete"`, `collection_runs == 1`, `result == "collected"` with a 64-character hex `source_sha256` matching the lane file and exact `destination`, and `result == "absent"` with a reason for unwritten files; (c) repeated collection increments `collection_runs == 2` without duplicating submission records; (d) interrupted mid-collection (provoked by raising inside `_copy_file`) leaves an on-disk receipt with `status == "in-progress"`. Provoke a real collection failure deterministically without root skips by placing a directory at the exact destination file path `<run_dir>/outcomes/<slug>.json`, run `collect_lane_submissions`, and assert the outcome entry records `result == "failed"`, a non-empty `reason`, and `receipt["failed"] == ["outcome"]`. Verify attempt 1 and attempt 2 write separate attempt-keyed receipts without overwriting prior history.
  - Depends on: none
  - Expected outcome: `tests/test_lane_submission_collection.py` exists, contains no root-only runtime skips and no source-inspection pins, and passes under `python3 -m pytest tests/test_lane_submission_collection.py`.
  - Execution state: pending

### Task group 3: Restore missing-input classification, forbidden-path predicate, and denied-permission routing tests

- [ ] E-03 Create `tests/test_missing_input_repair.py` to cover specification `50wuq-buw14` criteria `A7` (`R3.3`, `R3.5`, `R3.6`, including `worktree_lease.path_is_worker_forbidden`) and `A19` (`R3.7`).
  1. **A7 direct coverage of `worktree_lease.path_is_worker_forbidden` and `assert_worker_scope`**: add a table-driven accumulate test (with `(case, path, expected_forbidden, why)` rows per P16) covering every coordinator-owned surface (`events.jsonl`, `.aw/records/plans/x.ipd.md`, `.aw/records/backlog/open/x.backlog.md`, `.aw/records/walkthroughs/x.md`, `.aw/records/runs/r1/state.json`, plus a backslash-normalized variant) returning `True` and ordinary repository paths (`agent_workflows/cli.py`, `tests/test_demo.py`, `README.md`) returning `False`. Add a separate `assertRaises` test confirming `worktree_lease.assert_worker_scope` raises `LeaseConflictError` for forbidden paths and returns cleanly for allowed paths.
  2. **A7 all forbidden missing-input shapes and refusal records**: add a table-driven accumulate test (with `(case, path, expected_rule_literal, reason_needle, why)` rows using literal rule strings per P16) driving `lane_containment.classify_missing_input_report` across all eleven shapes: POSIX absolute (`"absolute-path"`), assembled drive-letter absolute (concatenated from string fragments so `aw sanitize` does not flag a literal Windows home path; `"absolute-path"`), parent traversal escape (`"escapes-checkout"`), coordinator-owned surface (`"coordinator-owned-surface"`), sibling lane under `.aw/worktrees/` (`"sibling-lane-or-worktrees-root"`), machine-local state under `.aw/state/` (`"machine-local-state"`), git administration directory `.git/config` (`"git-administration-directory"`), directory path (`"directory-not-a-file"`), absent file (`"path-does-not-exist"`), existing regular file (`"withdrawn-repair-path"` with reason citing `"R3.3a"`), and empty path (`"malformed-report"`). Assert every row returns `verdict == "refused"`, a non-empty distinct reason, `copied_into_lane is False`, and `granted_original_checkout_access is False`, and leaves the temporary checkout tree byte-for-byte unchanged.
  3. **A7 behavioral shared-predicate delegation and refusal recording**: monkeypatch `worktree_lease.path_is_worker_forbidden` to return `True` for an ordinary existing file (`README.md`) and assert `classify_missing_input_report("README.md", "why", checkout=root).rule` switches from `"withdrawn-repair-path"` to `"coordinator-owned-surface"`, proving live delegation to the shared predicate without AST inspection. Verify `MissingInputObserver.note_line` records the refusal on the attempt (`missing_input_refusals`, `lane_paused_for_missing_input is True`), appends a `missing-input-refused` event with `copied_into_lane is False` to `events.jsonl`, sets `lane_preserved_for_missing_input(item) is True`, and does not block subsequent ordinary output lines.
  4. **A19 denied host permission routing parity**: across representative paths (existing file, absolute, traversal escape, coordinator surface, sibling lane, machine state, git dir, directory, absent), assert `lane_containment.classify_denied_permission_path(path, why, checkout=root)` produces the exact same `verdict`, `rule`, `reason`, `path`, and `detail` as `classify_missing_input_report(path, why, checkout=root)`, differing only in `source` (`"denied-permission-event"` versus `"worker-token"`). Verify `MissingInputObserver.observe_denied_permission` records `source == "denied-permission-event"` and sets `observer.paused` to `True`, and verify patching `worktree_lease.path_is_worker_forbidden` changes both classifiers identically.
  - Depends on: none
  - Expected outcome: `tests/test_missing_input_repair.py` exists, uses the P16 accumulate pattern with literal expected rule strings, passes `python3 -m pytest tests/test_missing_input_repair.py`, and triggers zero local-leak findings.
  - Execution state: pending

### Task group 4: Restore worker-role, attachment localization, summary visibility, and twin-parity tests

- [ ] E-04 Create `tests/test_lane_containment_posture_and_summary.py` to cover specification `50wuq-buw14` criteria `A11` (`R4.5`), `A13` (`R5.3`), `A15b` (`R5.6a`), and `A5c` (`R2.6`, behavioral delegation per P16).
  1. **A11 worker execution-role refusal, live-run holder gate, and driver env injection**: in a temporary git repository with a worktree lane and an approved pending plan, invoke `python3 -m agent_workflows ipd begin` and `ipd finalize` as Command-Line Interface (CLI) subprocesses from inside the lane with `AW_EXECUTION_ROLE=worker` (and no `AW_RUN_ID`); assert both exit with code `2`, emit `AW-LIFECYCLE-ROLE-001`, leave the plan in `pending/` with status `approved`, write no begin receipt, and leave `git status --porcelain` clean. Verify a non-worker caller (without `AW_EXECUTION_ROLE`) is refused while a live `runner_shared.run_lock` holds the plan and succeeds when no live run holds it or when the driver passes its matching `run_id`. Capture `env` passed to `subprocess.Popen` in both `runners.oc.run_opencode` and `runners.agy.run_agy_turn` and assert isolated turns (`work_dir` set, `self_finalize=True`) export `AW_EXECUTION_ROLE="worker"` while non-isolated turns (`work_dir=None`) omit `AW_EXECUTION_ROLE`.
  2. **A13 end-to-end `--file` attachment localization**: materialize both a runbook and a plan located outside the lane into a temporary lane via `lane_containment.materialize_lane_inputs`, capture the real argv constructed by `runners.oc.run_opencode` for an isolated execute turn (`work_dir=str(lane)`), and assert `len(lane_containment.attachment_values(argv)) >= 2`, `lane_containment.attachments_outside_lane(argv, lane) == []`, and every `--file` path resolves under `lane` rather than the outer main-checkout paths. Include negative controls confirming `attachments_outside_lane` catches both a main-checkout path and a `..` traversal path.
  3. **A15b preserved-lane visibility in both drivers' summary reports**: create a temporary lane holding an unknown untracked file (`work/note.txt`), record preservation via `lane_containment.record_lane_preserved`, and render `execution-report.md` through both `runners.oc.write_report` and `runners.agy.write_report`. Assert each report names `Preserved lanes`, the lane branch, `work/note.txt`, and `"unknown-untracked-file"` without reading `events.jsonl`. Assert a run with no preserved lanes emits no `Preserved lanes` section. Add the event-only negative control: drop `preserved_worktree` from item state while keeping `events.jsonl` on disk, re-render `write_report`, and assert `Preserved lanes` disappears (proving summary visibility is tested independently of event logging).
  4. **A5c behavioral single-home delegation across twin drivers (P16)**: prove via runtime spy/patch delegation (with zero AST, `inspect`, or source-file reads) that both `runners.oc` and `runners.agy` delegate to single shared rules in `agent_workflows/lane_containment.py`: (a) spying on `lane_containment.project_worker_paths` and `lane_containment.isolation_notice` shows both drivers' `build_prompt` invoke them and reflect a patched return value identically; (b) patching `lane_containment.format_preserved_lanes` to return `[]` silences the `Preserved lanes` section in both `runners.oc.write_report` and `runners.agy.write_report`, and restoring it restores both.
  - Depends on: none
  - Expected outcome: `tests/test_lane_containment_posture_and_summary.py` exists, contains zero source-inspection or AST checks, and passes under `python3 -m pytest tests/test_lane_containment_posture_and_summary.py`.
  - Execution state: pending

### Task group 5: Full-suite validation, collection-count verification, and P16 compliance check

- [ ] E-05 Run all four new test modules together, run the bare full test suite (`python3 -m pytest`) and verify test collection count growth, run `aw sanitize --agent` (to verify no synthetic path triggers a local-leak finding), and verify none of the four new test files violates P16 (`inspect.getsource`, `ast.parse`, or reading `agent_workflows/*.py` source). Do not transition specification `50wuq-buw14` or backlog item `59dus-cot33`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: all four new modules pass cleanly, the bare full test suite passes with the collected test count increased by the exact number of new tests, `aw sanitize --agent` exits `0` with `findings: 0`, and zero P16 violations exist in the four new test files.
  - Execution state: pending

## Project conventions discovered (Step 0)

- **Driver module layout on current `main`**: the OpenCode and Antigravity runners now live at `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` (the older top-level `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` modules no longer exist). The Antigravity turn launcher is `agent_workflows/runners/agy.py::run_agy_turn`, and the OpenCode turn launcher is `agent_workflows/runners/oc.py::run_opencode`.
- **Current disposition reconciliation semantics**: in `agent_workflows/runner_shared.py::reconcile_disposition` and `outcome_precedence_disposition`, an empty outcome on `exit_code=0` returns the fallback `("fail-verify", None)` (not `"partial"` as in September 2026), and a self-claimed `"executed"` outcome on an unfinalized `pending/` plan is downgraded by the anti-fabrication rule to `"fail-gate"` (not `"substantially-complete"`). Tests for `A3` must assert these current outcomes rather than the pre-trim 2026-09-24 values.
- **Exact published interface literals**: verified on `main` in `agent_workflows/lane_containment.py` and `agent_workflows/worktree_lease.py`:
  - Reject rules: `"absolute-path"`, `"escapes-checkout"`, `"coordinator-owned-surface"`, `"sibling-lane-or-worktrees-root"`, `"machine-local-state"`, `"git-administration-directory"`, `"directory-not-a-file"`, `"path-does-not-exist"`, `"withdrawn-repair-path"`, and `"malformed-report"`.
  - Missing-input sources and verdict: `"worker-token"`, `"denied-permission-event"`, and `"refused"`.
  - Retention reason code for unknown untracked files: `"unknown-untracked-file"`.
  - Lifecycle worker-role env and refusal code: `AW_EXECUTION_ROLE=worker`, `AW-LIFECYCLE-ROLE-001`, exit code `2` (`EXIT_CANNOT_RUN`).
- **Guiding Principle 16 (`GUIDING_PRINCIPLES.md` P16)**: tests must verify observable runtime behavior, never inspect production source (`inspect`, `ast`, `read_text()` on `agent_workflows/*.py`, call-site counts, docstring pins, or module-dict placement pins). Table-driven tests use the accumulate pattern with a trailing `why` column and string literals for published interface values. Prefer synthetic fixtures over runtime skips (for `A5b`, placing a directory at the destination file path triggers a real `IsADirectoryError` / `OSError` deterministically even when running as root).
- **Test invocation rule (`GEMINI.md` Rule 5)**: run the full suite bare as `python3 -m pytest` (never `-n0`, extra `-q`, or `-p no:randomly`).
- **Existing partial coverage verified on `main`**: `tests/test_lane_input_manifest.py` covers `A12`, `A12b`, and synthetic-argv `A13`; `tests/test_lane_input_revision_scope.py` tests `oc.run_opencode` revision attachment selection without calling `attachments_outside_lane`; `tests/test_lane_missing_input_token.py` tests `format_missing_input_token` / `parse_missing_input_token` / `isolation_notice`; `tests/test_lifecycle_holder_gate.py` covers in-process `AW_EXECUTION_ROLE=worker` with `AW_RUN_ID` and live-run holder checks, but lacks an in-lane worker CLI subprocess check without `AW_RUN_ID` and lacks `oc`/`agy` `child_env` export checks; `tests/test_lane_retention_amended_r55.py` and `tests/test_lane_submission_retention_narrowing.py` cover `R5.5`/`R5.7` teardown gates without `write_report` summary visibility (`A15b`).

## Findings

| Finding | Evidence source | Measured state at `main` | Resolution in this plan |
| --- | --- | --- | --- |
| `A1`, `A17`, `A20` lack behavioral driver tests | `git show 19313eed7`, `tests/test_oc_runipd.py`, `agent_workflows/runners/oc.py::build_prompt`, `agent_workflows/runners/agy.py::build_prompt` | `tests/test_lane_prompt_purity.py` was deleted in `19313eed7`; `tests/test_oc_runipd.py` checks only `## Work here` presence/absence, not out-of-lane absolute path absence, reworded exception controls, `AW_MISSING_INPUT` escape hatch in full prompts, or `R4.6` denial ordering. | Restored in `E-01` (`tests/test_lane_prompt_purity.py`). |
| `A3`, `A4`, `A5b`, `A18` lack behavioral collection tests | `git show 19313eed7`, `agent_workflows/lane_containment.py::collect_lane_submissions`, `agent_workflows/runner_shared.py::reconcile_disposition` | `tests/test_lane_submission_collection.py` was deleted in `19313eed7`. No test covers closed-loop collection into `reconcile_disposition`, idempotent decisions merging with sibling preservation, all four receipt states plus failed collection, or copy-not-move lane preservation. Note current `reconcile_disposition` fallback is `"fail-verify"` (not `"partial"`) and unfinalized self-claimed `"executed"` normalizes to `"fail-gate"`. | Restored in `E-02` (`tests/test_lane_submission_collection.py`) asserting current `main` disposition semantics. |
| `A7` (`path_is_worker_forbidden`) and `A19` have zero tests | `agent_workflows/worktree_lease.py::path_is_worker_forbidden`, `agent_workflows/lane_containment.py::classify_missing_input_report`, `agent_workflows/lane_containment.py::classify_denied_permission_path` | `tests/test_missing_input_repair.py` was deleted in `19313eed7`. Zero tests in `tests/` call `path_is_worker_forbidden`, `assert_worker_scope`, `classify_missing_input_report`, or `classify_denied_permission_path`. | Restored in `E-03` (`tests/test_missing_input_repair.py`) with P16 accumulate tables and live monkeypatch delegation proof. |
| `A11`, `A13`, `A15b`, and `A5c` have unclosed gaps | `tests/test_lifecycle_holder_gate.py`, `tests/test_lane_input_revision_scope.py`, `tests/test_lane_retention_amended_r55.py`, `agent_workflows/runners/oc.py::run_opencode`, `agent_workflows/runners/agy.py::run_agy_turn` | No test verifies in-lane CLI `AW_EXECUTION_ROLE=worker` refusal (without `AW_RUN_ID`) with zero state transition plus both drivers exporting `AW_EXECUTION_ROLE=worker` (`A11`); no test runs `attachments_outside_lane` over the real `oc.run_opencode` execute argv (`A13`); no test invokes `oc.write_report` and `agy.write_report` to prove `Preserved lanes` summary visibility and event-only negative control (`A15b`); old `A5c` tests used AST/module-dict pins forbidden by P16. | Restored in `E-04` (`tests/test_lane_containment_posture_and_summary.py`) using runtime behavioral assertions and spy delegation only. |
| Deleted drivers moved from `*_runipd.py` to `agent_workflows/runners/` | `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py` | Direct copies of pre-trim tests from `19313eed7^` fail to import because `agent_workflows.oc_runipd` and `agent_workflows.agy_runipd` no longer exist. | All four new test modules import `agent_workflows.runners.oc` and `agent_workflows.runners.agy` directly. |

## Proposed changes (ordered, validatable)

1. `E-01`: Create `tests/test_lane_prompt_purity.py` covering `A1`, `A17`, and `A20` across both `oc` and `agy` drivers.
2. `E-02`: Create `tests/test_lane_submission_collection.py` covering `A3`, `A4`, `A5b`, and `A18` against current `runner_shared.reconcile_disposition` semantics.
3. `E-03`: Create `tests/test_missing_input_repair.py` covering `A7` (including `worktree_lease.path_is_worker_forbidden` and `assert_worker_scope`) and `A19`.
4. `E-04`: Create `tests/test_lane_containment_posture_and_summary.py` covering `A11`, `A13`, `A15b`, and behavioral `A5c` twin-driver delegation.
5. `E-05`: Execute the four targeted test modules, the bare full suite (`python3 -m pytest`), `aw sanitize --agent`, and a P16 compliance audit confirming zero source-inspection pins.

## Deferred / out of scope (with reason)

- Transitioning specification `50wuq-buw14` from `implementing` to `implemented`: moving a specification to `implemented` requires explicit human attestation with cited evidence after the tests land; an executing agent must not perform that transition.
  - Carrier-Declined: maintainer-only lifecycle gate, not a code or test defect.
- Amending specification `50wuq-buw14` `A5c` parenthetical wording `(established by AST or the import graph, not a text grep)`: this backlog item (`59dus-cot33`) is scoped strictly to restoring behavioral test coverage per P16; runtime delegation spies prove the same single-definition invariant without violating P16.
  - Carrier-Declined: out of scope for test-only restoration; can be filed separately if the maintainer wants the spec prose aligned with P16.
- Modifying any production code under `agent_workflows/`: every required containment symbol and behavior already exists and is live on `main`.
  - Carrier-Declined: no product defect was measured; if execution uncovers a genuine product bug, stop and report rather than widening scope silently.

## Scope check

- Over-scope: none. Declared `Scope-Paths` contain only the four new test modules under `tests/`, with zero production files and zero specification files modified.
- Under-scope: none. Every criterion listed in backlog `59dus-cot33` and the operator directive (`A1`, `A3`, `A4`, `A5b`, `A5c`, `A7` including `path_is_worker_forbidden`, `A11`, `A13`, `A15b`, `A17`, `A18`, `A19`, and `A20`) is explicitly mapped to a dedicated test module and verification item.

## Required tests / validation

- Targeted runs of each new test module via `python3 -m pytest -v`:
  - `python3 -m pytest -v tests/test_lane_prompt_purity.py`
  - `python3 -m pytest -v tests/test_lane_submission_collection.py`
  - `python3 -m pytest -v tests/test_missing_input_repair.py`
  - `python3 -m pytest -v tests/test_lane_containment_posture_and_summary.py`
- Combined run of all four new modules (`python3 -m pytest -v tests/test_lane_prompt_purity.py tests/test_lane_submission_collection.py tests/test_missing_input_repair.py tests/test_lane_containment_posture_and_summary.py`) recording the exact count `N` of newly collected tests.
- Bare full test suite (`python3 -m pytest`) confirming all tests pass and that the collected test total increased by `N` compared to the baseline count (proving every new file is collected by default pytest without marker deselection).
- Local-leak check (`aw sanitize --agent`) confirming exit `0` and `findings: 0` (especially important because `E-03` tests a synthetic drive-letter path).
- P16 verification confirming zero occurrences of `inspect.getsource`, `inspect.getsourcelines`, `ast.parse`, or reads of `agent_workflows/*.py` in the four new test files.

## Spec / documentation sync

N/A: test-only restoration for specification `50wuq-buw14` (`.aw/records/specs/implementing/20260901-sigpurity-01-50wuq-buw14-worker-lane-containment.spec.md`). No production behavior, CLI flags, or user-facing documentation change. After this plan executes, the maintainer can transition `50wuq-buw14` to `implemented` using the new test coverage and prior decision packet `25cix-wuh69`.

## Open questions

### OQ-01: How should criterion `A5c` be verified when specification `50wuq-buw14` mentions AST/import-graph checks while `GUIDING_PRINCIPLES.md` P16 prohibits production AST and source-inspection pins?

- Blocking: no
- Status: resolved
- Owner: none
- Resolution or deferral rationale: Resolved by `GUIDING_PRINCIPLES.md` P16, repository precedent (`tests/test_runner_shared.py::test_dirty_tree_overlap_delegates_to_single_porcelain_parser`), and the operator directive ("restore behavioral tests for 50wuq-buw14 ... per P16 (no code-pinning)"). Criterion `A5c` is verified behaviorally in `E-04` using runtime spy/patch delegation across `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/lane_containment.py`, proving both drivers invoke the same shared functions and respond identically when the shared function is patched, with zero AST parsing or production file reads.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_lane_prompt_purity.py` showing every test case passing for both `oc` and `agy` drivers, explicitly listing passing verdicts for `A1` (isolated execute + recovery purity, out-of-lane path negative control, and reworded exception negative control), `A17` (CWD workspace statement, `AW_MISSING_INPUT` token form, and relative submission paths), and `A20` (active `external_directory: deny` policy plus State A refusal vs State B clean prompt).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_lane_submission_collection.py` showing every test case passing, explicitly listing passing verdicts for `A3` (without-collection `"fail-verify"` fallback vs with-collection worker outcome reconciliation, plus empty-submission and non-isolated cases), `A18` (lane source files survive collection byte-identically and `<run_dir>/execution-report.md` is untouched), `A4` (double-collected decisions register contains target block once and preserves sibling block), and `A5b` (all four receipt states `None`, `complete`, `collection_runs == 2`, `in-progress`, deterministic directory-collision `failed` receipt with zero skips, and attempt-keyed receipts).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_missing_input_repair.py` showing every test case passing, explicitly listing passing verdicts for `A7` (table-driven `worktree_lease.path_is_worker_forbidden` and `assert_worker_scope` tests, table-driven 11-shape `classify_missing_input_report` test asserting literal rule names with no copy and no grant, monkeypatch delegation proof for `path_is_worker_forbidden`, and `MissingInputObserver.note_line` refusal recording) and `A19` (`classify_denied_permission_path` and `observe_denied_permission` parity with `classify_missing_input_report`, differing only in `source`).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste the output of `python3 -m pytest -v tests/test_lane_containment_posture_and_summary.py` showing every test case passing, explicitly listing passing verdicts for `A11` (in-lane worker CLI subprocess exit `2` with `AW-LIFECYCLE-ROLE-001` and unchanged plan/git state, live-run holder gate refusal vs matching `run_id` success, and `AW_EXECUTION_ROLE=worker` export in both `oc.run_opencode` and `agy.run_agy_turn`), `A13` (`oc.run_opencode` argv with `>= 2` `--file` attachments and `attachments_outside_lane == []` plus negative controls), `A15b` (`Preserved lanes` rendered by both `oc.write_report` and `agy.write_report` plus event-only negative control), and `A5c` (runtime spy/patch delegation across `oc` and `agy` for shared `lane_containment` helpers).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste (a) the exact collected test count from `python3 -m pytest -v tests/test_lane_prompt_purity.py tests/test_lane_submission_collection.py tests/test_missing_input_repair.py tests/test_lane_containment_posture_and_summary.py` showing 0 skipped and 0 failed, (b) the summary line of the bare `python3 -m pytest` run confirming all tests pass and the total collected count grew by the exact new test count, (c) the output of `aw sanitize --agent` showing `"outcome":"clean"` and `"findings":0`, and (d) the output of `git grep -n -E 'inspect\.getsource|inspect\.getsourcelines|ast\.parse|__dict__' -- tests/test_lane_prompt_purity.py tests/test_lane_submission_collection.py tests/test_missing_input_repair.py tests/test_lane_containment_posture_and_summary.py` confirming zero P16 source-inspection or AST-pinning matches (and confirm by inspection that none of the four files reads production files under `agent_workflows/`).
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required (5 E-items and 4 work Scope-Paths, within the `IPD-Z603` followability guidance).

Execution contract:

1. Start execution with `aw ipd begin 79cod-qip47 --actor <actor>` before writing files, and commit only declared `Scope-Paths` through `aw commit 79cod-qip47 -- <paths>`.
2. Do not modify any production file under `agent_workflows/`, any specification under `.aw/records/specs/`, or backlog item `59dus-cot33`. If any test reveals an actual production defect on `main`, stop and report the failure with pasted output rather than widening scope.
3. Follow `GUIDING_PRINCIPLES.md` P16 strictly: test observable outcomes only, use literal strings for published interface expectations in tables, and avoid runtime skips when a synthetic fixture can exercise the failure path deterministically.
4. Complete the terminal transition only after every `E-*` item is `performed` and every `V-*` item is `pass` with pasted command output, using `aw ipd finalize 79cod-qip47 --actor <actor> -m "<message>" --apply`.
