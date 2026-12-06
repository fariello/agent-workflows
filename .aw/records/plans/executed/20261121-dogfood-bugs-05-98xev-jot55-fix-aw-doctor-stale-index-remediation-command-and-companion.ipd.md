---
id: 98xev-jot55
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/98xev-jot55.jsonl; use `aw show 98xev-jot55`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Lock in the aw doctor companion index path and typed index remedy fixes with regression tests

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Backlog `85baj-jac23` reported two `aw doctor` defects on companion-mode repository `polyopen`: missing `INDEX.json` / `INDEX.md` files grouped under `- .` with their parent directories lost, and the remedy `Fix: run 'aw index'`, which fails because `aw index` requires a `type` argument. Both defects are already gone on HEAD, by work that landed after this plan was written, so what remains is a regression lock.

## Scope

Add behavioral regression tests in `tests/test_doctor_companion_paths.py` proving that `aw doctor` on a companion install keeps logical `.aw/records/<type>/...` directories for record findings and never emits a bare `aw index` command. Change `agent_workflows/doctor.py` only if one of those tests fails on unmodified HEAD.

## Goal

Prove, with tests that run `aw doctor` on a real companion install, that the two `polyopen` symptoms cannot return:

1. A finding about a record stored in the companion records root is listed under its logical directory (for example `.aw/records/plans/pending`), never under `- .`, and never under an absolute companion path.
2. No `aw doctor` output (human or `--agent`) contains the bare command `aw index`, which exits with `error: the following arguments are required: type`.

A companion install keeps the project's records in a separate git repository (the companion records root, returned by `agent_workflows/project_context.py::project_records_dir`), outside the target repository. Paths there cannot be made relative to the target, which is why they need explicit mapping onto `.aw/records/...`.

Both symptoms are already fixed on HEAD (see Step 0), so this plan adds no production change unless a test it adds fails.

```mermaid
flowchart TD
    A["Record finding with an absolute companion path"] --> B["doctor._normalize_rel_path delegates to artifact_core.repo_relative_posix"]
    B --> C{"Path inside project_records_dir(repo_root)?"}
    C -->|"Yes (mapping since 5acca6ce5, 2026-10-16)"| D["'.aw/records/' + relative path, for example .aw/records/plans/pending/x.ipd.md"]
    D --> E["doctor._categorize_drift groups under the parent directory, never '.'"]
    F["Former check.stale-index-* finding with bare location 'INDEX.json'"] -.->|"emitters deleted by 40bic-mav34 and 33wof-bop69; doctor branch deleted by 72jan-waw55"| G["No INDEX finding and no 'aw index' remedy on HEAD"]
    E --> H["E-01 and E-02 tests assert both outcomes"]
    G --> H
```

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Regression tests

- [x] E-01 Create `tests/test_doctor_companion_paths.py` with function-level regression tests. Build a real companion install with `_install_companion_repo` and `_patched_env` imported from `tests/test_companion_doctor_and_carriers.py`; importing helpers from a sibling test module is an existing convention, for example `tests/test_agy_runipd_cli.py`. Inside `_patched_env(env)`, set `rec = project_context.project_records_dir(target)` and assert that `rec` is inside the companion directory, so the test cannot pass on a non-companion layout. Cases: (a) `agent_workflows/doctor.py::_normalize_rel_path` on `str(rec / "plans" / "INDEX.json")` returns `.aw/records/plans/INDEX.json`, and on `str(rec / "research" / "INDEX.json")` returns `.aw/records/research/INDEX.json`; (b) `agent_workflows/doctor.py::_infer_artifact_type` on those two results returns `"plans"` and `"research"`; (c) `agent_workflows/doctor.py::_categorize_drift` on an `agent_workflows/artifact_core.py::Drift` carrying each normalized location returns directories `.aw/records/plans` and `.aw/records/research`, not `.`; (d) `agent_workflows/doctor.py::build_remediation` on `core.Drift(".aw/records/plans/INDEX.json", "check.stale-index-missing", "x")` returns a `Remediation` whose `command` is not `"aw index"` and whose `summary_fix` and `detailed_fix` do not contain the quoted bare command `'aw index'`.
  - Depends on: none
  - Expected outcome: Four test functions (or one parametrized group per case) exist and pass on unmodified `agent_workflows/doctor.py`.
  - Execution state: performed

- [x] E-02 In the same file, add end-to-end tests that drive the CLI through `_run_aw_inproc(["doctor", "--dir", str(target), ...], env=env)` on a companion install. Cases: (e) a fresh companion install: neither the human output nor the `--agent` output contains a diagnostic rule starting `check.stale-index-`, a line whose stripped text is `- .`, or the quoted bare command (`'aw index'` or `"aw index"`); (f) write a malformed plan `20261121-zzprobe-01-q9q9q9-probe.ipd.md` with `- Status: bogus` and `- Id: q9q9q9` (and no metadata log, triggering `attention.missing-status` and `check.ipd-lint-diagnostic` under metadata-v2) under `rec / "plans" / "pending"`. The human output must list the group directory `.aw/records/plans/pending`, the `--agent` `diagnostics[]` must contain location `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md`, and neither output may contain `str(companion)`; (g) write `rec / "research" / "badname.md"` with no front matter: both the human output and the `--agent` `diagnostics[]` must name `.aw/records/research/badname.md`, and neither output may contain `str(companion)`.
  - Depends on: E-01
  - Expected outcome: Three end-to-end tests exist and pass on unmodified `agent_workflows/doctor.py`. Review probes at `34792ea0b` and post-metadata-v2 HEAD `c553cae44` observed these exact outcomes.
  - Execution state: performed

### Task group 2: Conditional production fix

- [x] E-03 Run `python3 -m pytest -o addopts="" -v tests/test_doctor_companion_paths.py` on unmodified `agent_workflows/doctor.py`. If every case passes, make no change to `agent_workflows/doctor.py`, and acknowledge it at finalize with `--scope-ack agent_workflows/doctor.py`. If a case fails, make the smallest change to `agent_workflows/doctor.py` that makes it pass without weakening the test, and re-run.
  - Depends on: E-01, E-02
  - Expected outcome: All seven cases pass. `git diff --stat` for this plan lists `agent_workflows/doctor.py` only if a case failed first, and the failing output is pasted in V-03.
  - Execution state: performed

## Project conventions discovered (Step 0)

- The plan as first written targeted code that no longer exists or never caused the symptom. Measured at `34792ea0b` and re-verified post-metadata-v2 at `c553cae44`:
  - `agent_workflows/doctor.py::build_remediation` has no `stale-index` branch. `72jan-waw55` (executed, commit `972cff4cf`, 2026-11-23) deleted it, together with the `cmd = f"aw index {art_type}" if art_type else "aw index"` line and `summary_fix="aw index"`. Searching `agent_workflows/doctor.py` for `stale-index` or `aw index` matches only one allowlist comment in `_DANGLING_REF_ALLOWLIST` (`# Generated metadata cache created on demand by aw index rebuild (spec 45xew-rij49 4.5)`).
  - The `check.stale-index-*` emitters are gone: `40bic-mav34` (`a5707f414`) deleted them from `plans_index` and `prompts_index`, and `33wof-bop69` (`419e01d67`) deleted the `research_index` emitter and both registry entries.
  - `agent_workflows/doctor.py::_normalize_rel_path` delegates to `agent_workflows/artifact_core.py::repo_relative_posix`, which already maps an absolute path inside `agent_workflows/project_context.py::project_records_dir` to `.aw/records/<rel>` (added by `5acca6ce5` on 2026-10-16). The original Step 0 claim that it "cannot relativize a path outside `repo_root`" was false.
- Root cause of the `polyopen` `- .` grouping: the deleted emitters set the drift location to the bare constant `INDEX.json` / `INDEX.md` (`plans_index.py` and `research_index.py` before those commits). `agent_workflows/doctor.py::_categorize_drift` then falls back to `repo_root.rglob(fname)`, finds nothing in the target (the files live in the companion), and returns directory `.`. Removing those emitters removed the symptom; `_normalize_rel_path` was never involved.
- `aw index` with no argument still exits 2 (`error: the following arguments are required: type`, verified at `c553cae44`), so the bare command must stay out of every remedy. The E-02 test pins that.
- `tests/test_companion_doctor_and_carriers.py` already provides `_install_companion_repo`, `_patched_env`, and `_run_aw_inproc`, and its `TestCompanionDoctorDiagnostics.test_fresh_companion_install_has_zero_dangling_doc_refs_and_no_abs_leak` asserts a companion README finding location of `.aw/records/plans/README.md`. E-01 and E-02 reuse those helpers.

## Findings

| ID | Severity | Area | Finding |
|---|---|---|---|
| DF-05 | Medium | `aw doctor` on companion installs | Observed on `polyopen` before 2026-11-23: `aw doctor` grouped companion missing index files under `- .` as `1. INDEX.json, 2. INDEX.md, 3. INDEX.json, 4. INDEX.md` and printed `Fix: run 'aw index'`, which fails with `error: the following arguments are required: type`. Fixed on HEAD by `40bic-mav34`, `33wof-bop69`, and `72jan-waw55`; this plan locks the fix in with tests. |

## Proposed changes (ordered, validatable)

1. `tests/test_doctor_companion_paths.py` (`E-01`): function-level tests for path normalization, type inference, grouping, and remediation text on a companion install.
2. `tests/test_doctor_companion_paths.py` (`E-02`): end-to-end `aw doctor` tests (human and `--agent`) on a companion install.
3. `agent_workflows/doctor.py` (`E-03`): no change unless a test from 1 or 2 fails on unmodified HEAD.

## Deferred / out of scope (with reason)

- Deleting legacy `INDEX.json`/`INDEX.md` manifest generation and `check.stale-index-*` rules altogether is owned by the `metastore` Set: `19bip-xat53` (the INDEX writers). `40bic-mav34` (executed) deleted the plans and prompts emitters, `33wof-bop69` (executed) deleted the `research_index` emitter and the two registry entries, and `72jan-waw55` (executed) deleted the `doctor` stale-index sites.
  - Carrier: 19bip-xat53
  - Carrier-Evidence: .aw/records/plans/executed/20261108-metastore-42-19bip-xat53-delete-the-index-writers-the-status-code-and-the-audit-index.ipd.md
- Making `agent_workflows/doctor.py::_categorize_drift` search the companion records root when a finding carries only a bare filename. No live emitter was found that passes a bare filename for a companion record (the E-02 probes show plan and research findings carry full logical paths), so the change would have no user today.
  - Carrier-Declined: no live caller produces the input; E-02 case (e) fails if a bare-filename index finding returns.

## Scope check

- Over-scope: none. The plan adds one test module and changes `agent_workflows/doctor.py` only if a test fails.
- Under-scope: corrected at review. The original E-01 and E-02 edited code that `72jan-waw55` had already deleted or that never caused the symptom; they are replaced with regression tests that fail if either symptom returns. Orchestrator `54vap-ran14` (E-05 expected outcome, child table row 05, and completion criteria) has already been updated to match this regression-lock scope.

## Required tests / validation

- Run `python3 -m pytest -o addopts="" -v tests/test_doctor_companion_paths.py` and paste the per-test lines.
- Run `python3 -m pytest -o addopts="" -q tests/test_doctor.py tests/test_companion_doctor_and_carriers.py tests/test_record_residual_helpers.py` and paste the summary line.
- Run `aw sanitize --agent`. Run `make typecheck` only if `agent_workflows/doctor.py` changed.

## Spec / documentation sync

N/A with reason: the plan adds tests only and changes no user-visible behavior. No spec describes `doctor` remediation strings for index files (spec `45xew-rij49` 4.5 deleted the rules).

## Open questions

None.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction) name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste the `python3 -m pytest -o addopts="" -v tests/test_doctor_companion_paths.py` lines for cases (a) through (d), each `PASSED`. Paste the test source lines that assert `rec` is inside the companion directory, and the expected strings `.aw/records/plans/INDEX.json`, `.aw/records/research/INDEX.json`, `.aw/records/plans`, and `.aw/records/research`. Fail if any case is missing or not `PASSED`.
  - Observed evidence:
    ```text
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_a_normalize_rel_path_maps_companion_index_paths PASSED [ 57%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_c_categorize_drift_preserves_logical_directories PASSED [ 71%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_d_build_remediation_never_emits_bare_aw_index PASSED [ 85%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_b_infer_artifact_type_on_normalized_companion_paths PASSED [100%]
    ```
    Test source lines from `tests/test_doctor_companion_paths.py` (`TestDoctorCompanionPathHelpers`):
    ```python
            rec = project_context.project_records_dir(target)
            self.assertTrue(
                rec.resolve().is_relative_to(companion.resolve()),
                f"Expected records dir {rec} inside companion {companion}",
            )
            self.assertEqual(plans_norm, ".aw/records/plans/INDEX.json")
            self.assertEqual(research_norm, ".aw/records/research/INDEX.json")
            self.assertEqual(doctor._infer_artifact_type(plans_norm), "plans")
            self.assertEqual(doctor._infer_artifact_type(research_norm), "research")
            self.assertEqual(plans_dir, ".aw/records/plans")
            self.assertNotEqual(plans_dir, ".")
            self.assertEqual(research_dir, ".aw/records/research")
            self.assertNotEqual(research_dir, ".")
            self.assertNotEqual(rem.command, "aw index")
            self.assertNotIn("'aw index'", rem.summary_fix)
            self.assertNotIn("'aw index'", rem.detailed_fix)
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste the same run's lines for cases (e), (f), and (g), each `PASSED`. Paste the assertion lines that check for the absent `check.stale-index-` rule, the absent `- .` line, the absent quoted bare `aw index`, the location `.aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md`, `.aw/records/research/badname.md` (in both human and `--agent` output), and the absence of `str(companion)`. Fail if any case is missing or not `PASSED`.
  - Observed evidence:
    ```text
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_e_fresh_companion_install_has_no_stale_index_dot_group_or_bare_aw_index PASSED [ 14%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_g_badname_companion_research_reports_logical_path_without_abs_leak PASSED [ 28%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_f_malformed_companion_plan_reports_logical_pending_path_without_abs_leak PASSED [ 42%]
    ```
    Assertion lines from `tests/test_doctor_companion_paths.py` (`TestDoctorCompanionEndToEnd`):
    ```python
        # Case (e): absent check.stale-index-, absent '- .', absent quoted bare 'aw index' / "aw index"
        self.assertNotIn("check.stale-index-", human_out)
        self.assertNotIn("check.stale-index-", agent_out)
        stale_rules = [
            d.get("rule")
            for d in payload.get("diagnostics", [])
            if str(d.get("rule", "")).startswith("check.stale-index-")
        ]
        self.assertEqual(stale_rules, [])
        self.assertNotIn("- .", [line.strip() for line in human_out.splitlines()])
        self.assertNotIn("- .", [line.strip() for line in agent_out.splitlines()])
        self.assertNotIn("'aw index'", human_out)
        self.assertNotIn('"aw index"', human_out)
        self.assertNotIn("'aw index'", agent_out)
        self.assertNotIn('"aw index"', agent_out)
        _assert_no_quoted_bare_aw_index_in_payload(self, payload)

        # Case (f): logical pending directory and location, no str(companion)
        self.assertIn(".aw/records/plans/pending", human_out)
        self.assertNotIn("- .", [line.strip() for line in human_out.splitlines()])
        locations = [d.get("location") for d in payload.get("diagnostics", [])]
        self.assertIn(
            ".aw/records/plans/pending/20261121-zzprobe-01-q9q9q9-probe.ipd.md",
            locations,
        )
        self.assertNotIn(str(companion), human_out)
        self.assertNotIn(str(companion), agent_out)

        # Case (g): logical research path in human and --agent output, no str(companion)
        self.assertIn(".aw/records/research/badname.md", human_out)
        locations = [d.get("location") for d in payload.get("diagnostics", [])]
        self.assertIn(".aw/records/research/badname.md", locations)
        self.assertNotIn(str(companion), human_out)
        self.assertNotIn(str(companion), agent_out)
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste `git diff --stat` for this plan's commits. If it does not list `agent_workflows/doctor.py`, paste the first `-v` run on unmodified HEAD showing all seven cases `PASSED`. If it does list `agent_workflows/doctor.py`, paste the failing run first, then the diff, then the passing run. Paste the summary line of `python3 -m pytest -o addopts="" -q tests/test_doctor.py tests/test_companion_doctor_and_carriers.py tests/test_record_residual_helpers.py` with 0 failed and 0 errors, and the `aw sanitize --agent` JSONL result record with `"exit": 0` and `"outcome"` not `"fail"` or `"error"` (plus `make typecheck` with 0 errors if `agent_workflows/doctor.py` changed).
  - Observed evidence:
    `git diff --stat 511df24e1603ad6061f04ca1ea092a0bc6980edf..03f5c19e6ae1a3fabdd33338d95beafab9979c11` (does not list `agent_workflows/doctor.py`; runner acknowledges `--scope-ack agent_workflows/doctor.py` at finalize):
    ```text
     tests/test_doctor_companion_paths.py | 326 +++++++++++++++++++++++++++++++++++
     1 file changed, 326 insertions(+)
    ```
    First `python3 -m pytest -o addopts="" -v tests/test_doctor_companion_paths.py` run on unmodified HEAD (`agent_workflows/doctor.py` unchanged; seed 3095679393):
    ```text
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_f_malformed_companion_plan_reports_logical_pending_path_without_abs_leak PASSED [ 14%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_e_fresh_companion_install_has_no_stale_index_dot_group_or_bare_aw_index PASSED [ 28%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_g_badname_companion_research_reports_logical_path_without_abs_leak PASSED [ 42%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_a_normalize_rel_path_maps_companion_index_paths PASSED [ 57%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_c_categorize_drift_preserves_logical_directories PASSED [ 71%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_b_infer_artifact_type_on_normalized_companion_paths PASSED [ 85%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_d_build_remediation_never_emits_bare_aw_index PASSED [100%]
    7 passed in 11.74s
    ```
    Final `python3 -m pytest -o addopts="" -v tests/test_doctor_companion_paths.py` run after moving companion fixture setup to `setUpClass` (seed 675868888; 0 unlisted slow tests):
    ```text
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_e_fresh_companion_install_has_no_stale_index_dot_group_or_bare_aw_index PASSED [ 14%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_g_badname_companion_research_reports_logical_path_without_abs_leak PASSED [ 28%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionEndToEnd::test_case_f_malformed_companion_plan_reports_logical_pending_path_without_abs_leak PASSED [ 42%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_a_normalize_rel_path_maps_companion_index_paths PASSED [ 57%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_c_categorize_drift_preserves_logical_directories PASSED [ 71%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_d_build_remediation_never_emits_bare_aw_index PASSED [ 85%]
    tests/test_doctor_companion_paths.py::TestDoctorCompanionPathHelpers::test_case_b_infer_artifact_type_on_normalized_companion_paths PASSED [100%]
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    7 passed in 3.89s
    ```
    Summary line of `python3 -m pytest -o addopts="" -q tests/test_doctor.py tests/test_companion_doctor_and_carriers.py tests/test_record_residual_helpers.py`:
    ```text
    54 passed in 12.49s
    ```
    `aw sanitize --agent` JSONL result record:
    ```json
    {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11282,"findings":0,"evidence":["leak-scan"],"next":null}
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required. Three E-items in one test module, with one conditional production file.

Execution contract:
- Approval and open questions: this plan must reach `approved` with all blocking open questions resolved before execution.
- Scope fence: `Scope-Paths` declares `tests/test_doctor_companion_paths.py`, `agent_workflows/doctor.py`, and this plan file. Justify any out-of-scope edit with `--scope-reason` and acknowledge any unmodified declared path (expected: `--scope-ack agent_workflows/doctor.py` when all seven tests pass on unmodified HEAD) at finalize; stop only for genuinely unsafe conditions (such as an unresolvable concurrent-edit conflict or missing prerequisite symbols), not for a scope-boundary question.
- Honesty and evidence: paste actual runner and command output into each `V-*` Observed evidence block; never claim a check passed without running it.
- Commits and push: execute inside an isolated worktree, commit path-scoped through `aw commit 98xev-jot55 -- <paths>`, and never push without an explicit human request.
- Lifecycle transition: every executed plan must complete the `aw ipd finalize 98xev-jot55` lifecycle transition (never hand-roll `git mv` to `.aw/records/plans/executed/`). When run by a runner (`aw oc run` / `aw agy run`), commit the code changes and updated checklist/evidence and leave `aw ipd finalize 98xev-jot55` to the runner; when executed standalone outside a runner, run `aw ipd finalize 98xev-jot55` after all `E-*` and `V-*` items are complete.
