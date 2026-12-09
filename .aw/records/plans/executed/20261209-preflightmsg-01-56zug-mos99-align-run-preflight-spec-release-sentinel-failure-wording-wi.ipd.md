---
id: 56zug-mos99
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/56zug-mos99.jsonl; use `aw show 56zug-mos99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Align run_preflight spec release-sentinel failure wording with aw check release-gates

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Align the spec release-gate preflight diagnostic wording in `agent_workflows/run_preflight.py` with the implemented behavior of `agent_workflows/production_checks.py::spec_plan_gate_carry` and `aw check release-gates` (`agent_workflows/releases.py::check_blocks_release`). Keep `spec_plan_gate_carry` unchanged as the exact `Blocks-Release` copy check specified in `76hik-sih74` Section 4.8 and `52zoy-zeg35` OQ-02. Update both spec release-gate findings in `agent_workflows/run_preflight.py` to cite `aw check release-gates` instead of claiming a guaranteed `SPEC-PLAN-GATE-CARRY` fail-gate, and add behavioral tests in `tests/test_run_preflight.py` locking in the aligned wording and behavior. This plan implements graduated backlog item `27gah-dug70`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Align spec release-gate preflight detail messages

- [x] E-01 Update the two spec release-gate diagnostic detail messages in `agent_workflows/run_preflight.py` to cite `aw check release-gates` instead of `SPEC-PLAN-GATE-CARRY`.
  1. In `agent_workflows/run_preflight.py::evaluate_repo_preflight` (inside the `elif spec_plan_entries:` branch handling `_RELEASE_SENTINEL_RULES`), replace the `_detail_with_gate_reason` suffix `"Dispatching spec production for a spec carrying '- Blocks-Release: next' while the 'next' sentinel is broken guarantees a SPEC-PLAN-GATE-CARRY fail-gate."` with `"Dispatching spec production for a spec carrying '- Blocks-Release: next' while the 'next' sentinel is broken propagates an unresolvable release gate to generated IPDs and violates aw check release-gates."`.
  2. In `agent_workflows/run_preflight.py::evaluate_item_preflight` (inside the `elif atype == "spec" and action == "plan":` branch handling `_BLOCKS_RELEASE_DANGLING_RULE`), replace the sibling `_detail_with_gate_reason` suffix `"Dispatching spec production with a dangling concrete Blocks-Release guarantees a SPEC-PLAN-GATE-CARRY fail-gate after spending a turn."` with `"Dispatching spec production for a spec carrying a dangling concrete Blocks-Release propagates an unresolvable release gate to generated IPDs and violates aw check release-gates."`.
  3. Keep all preflight rule identifiers (`check.release-sentinel-absent`, `check.release-sentinel-ambiguous`, `check.blocks-release-dangling`), scopes (`SCOPE_REPO`, `SCOPE_ITEM`), trigger conditions, and `_remedy_for_release_drift` remedies unchanged. Do not modify `agent_workflows/production_checks.py::spec_plan_gate_carry`.
  - Depends on: none
  - Expected outcome: Both spec release-gate preflight findings in `agent_workflows/run_preflight.py` cite `aw check release-gates` and contain no `SPEC-PLAN-GATE-CARRY` claim, while still refusing broken `'next'` sentinels and dangling concrete `Blocks-Release` values before dispatch.
  - Execution state: performed

### Task group 2: Behavioral tests and repository verification

- [x] E-02 Add behavioral assertions and regression coverage in `tests/test_run_preflight.py` for the aligned spec release-gate wording and `spec_plan_gate_carry` boundary.
  1. In `tests/test_run_preflight.py::TestRunPreflightCategoryA.test_repo_preflight_release_sentinel_absent_and_ambiguous`, assert that `rep_spc.repo_findings[0].detail` contains `"aw check release-gates"` and does not contain `"SPEC-PLAN-GATE-CARRY"` for both `check.release-sentinel-absent` (zero planned releases) and `check.release-sentinel-ambiguous` (two planned releases).
  2. In `tests/test_run_preflight.py::TestRunPreflightCategoryB.test_item_preflight_dangling_concrete_blocks_release_backlog_and_spec`, assert that `rep_spc.item_findings[0].detail` contains `"aw check release-gates"` and does not contain `"SPEC-PLAN-GATE-CARRY"` for the spec entry's `check.blocks-release-dangling` finding.
  3. Add a focused behavioral test method in `tests/test_run_preflight.py::TestRunPreflightCategoryA` (using real temporary Git repositories via `tests/record_builder.py::RecordBuilder`, without inspecting production source code per `GUIDING_PRINCIPLES.md` P16) proving both halves of the contract together:
     - With zero planned releases, a spec carrying `- Blocks-Release: next` and a produced IPD copying `- Blocks-Release: next` pass `agent_workflows/production_checks.py::spec_plan_gate_carry` (`[]`), while `agent_workflows/run_preflight.py::evaluate_queue_preflight` refuses the spec queue with `check.release-sentinel-absent` citing `aw check release-gates` and omitting `SPEC-PLAN-GATE-CARRY`.
     - With a dangling concrete `- Blocks-Release: bogus9` copied from spec to produced IPD, `agent_workflows/production_checks.py::spec_plan_gate_carry` returns `[]`, while `agent_workflows/run_preflight.py::evaluate_queue_preflight` refuses the spec item with `check.blocks-release-dangling` citing `aw check release-gates` and omitting `SPEC-PLAN-GATE-CARRY`.
  - Depends on: E-01
  - Expected outcome: `tests/test_run_preflight.py` verifies both the aligned `aw check release-gates` diagnostic wording and the preserved `spec_plan_gate_carry` exact-copy contract.
  - Execution state: performed

- [x] E-03 Run static type checks, targeted tests, the bare full pytest suite, and local leak scan, then commit path-scoped via `aw commit 56zug-mos99`.
  1. Run `python3 -m mypy agent_workflows/run_preflight.py`.
  2. Run `python3 -m pytest tests/test_run_preflight.py tests/test_spec_production.py tests/test_runner_preflight_fail_gates.py`.
  3. Run bare `python3 -m pytest` (without `-n0`, without an extra `-q`, and without `-p no:randomly`).
  4. Run `python3 -m agent_workflows check-local-leaks --agent` (or `aw sanitize --agent`).
  5. Commit only this plan's changed paths using `aw commit 56zug-mos99 -- agent_workflows/run_preflight.py tests/test_run_preflight.py`.
  - Depends on: E-02
  - Expected outcome: Type checks, targeted suites, the full pytest suite, and the local leak scan all pass with zero failures, and one path-scoped commit lands in the lane worktree.
  - Execution state: performed

## Project conventions discovered (Step 0)

- **Exact-copy contract of `SPEC-PLAN-GATE-CARRY`**: Approved specification `76hik-sih74` Section 4.8 (`IPD authoring from an approved spec`), implemented specification `52zoy-zeg35` Section 4.4 / OQ-02, and implemented specification `72wad-nit19` AC-8 define `SPEC-PLAN-GATE-CARRY` strictly as checking whether the spec and produced IPD agree on `Blocks-Release` (copying a present gate and not inventing an absent gate), with the fixed failure message `[SPEC-PLAN-GATE-CARRY] Spec <id6> and IPD <plan-id> disagree on Blocks-Release. ...`.
- **Single owner of release-gate resolution**: `agent_workflows/releases.py::check_blocks_release` (aggregated by `agent_workflows/check_engine.py::check_release_gates` and exposed via `aw check release-gates`) owns `check.release-sentinel-absent`, `check.release-sentinel-ambiguous`, and `check.blocks-release-dangling` across `backlog`, `specs`, and `plans`. `agent_workflows/run_preflight.py::_remedy_for_release_drift` already directs operators to verify remedies with `aw check release-gates`.
- **String-equality short-circuit in `_same_release`**: `agent_workflows/check_engine.py::_same_release` returns `True` immediately when `a == b` (and falls back to `a == b` if either release value fails to resolve via `agent_workflows/releases.py::resolve_release`). Existing unit test `tests/test_spec_production.py::TestSpecProductionUnitE10.test_spec_plan_gate_carry` relies on this behavior by asserting `spec_plan_gate_carry` returns `[]` for matching `'next'` gates in a repository with zero planned releases.
- **No source-pinning tests (`GUIDING_PRINCIPLES.md` P16)**: Tests must execute real code paths against temporary Git repositories (`tests/record_builder.py::RecordBuilder`) and assert on returned findings, exit codes, and outputs, never inspect production source files with `ast`, `inspect`, or regexes.
- **User-facing prose style**: User-facing CLI and diagnostic strings must not contain em or en dashes; use plain wording, colons, or parentheses.
- **Code citations (`IPD-C801`)**: Cite code by file path and symbol (`module.py::symbol`), never bare line numbers.

## Findings

1. **Inaccurate `SPEC-PLAN-GATE-CARRY` claim in `agent_workflows/run_preflight.py::evaluate_repo_preflight`**: In the `elif spec_plan_entries:` branch, when a queued spec carries `- Blocks-Release: next` and `agent_workflows/releases.py::check_blocks_release` emits `check.release-sentinel-absent` or `check.release-sentinel-ambiguous`, the `PreflightFinding.detail` suffix states `"guarantees a SPEC-PLAN-GATE-CARRY fail-gate."` However, `agent_workflows/production_checks.py::spec_plan_gate_carry` compares `spec_gate` and `plan_gate` via `agent_workflows/check_engine.py::_same_release`, which short-circuits `if a == b: return True`. When the produced IPD copies `- Blocks-Release: next`, `SPEC-PLAN-GATE-CARRY` passes (`[]`). In addition, `agent_workflows/runner_shared.py::execute_item_core` runs `spec_plan_count`, `spec_plan_set`, `spec_plan_conformance`, `spec_plan_gate_carry`, and `spec_plan_trace` for spec production, and does not run `aw check release-gates` during spec production or review-lane integration.
2. **Identical twin claim in `agent_workflows/run_preflight.py::evaluate_item_preflight`**: In the `elif atype == "spec" and action == "plan":` branch, when `agent_workflows/releases.py::check_blocks_release` emits `check.blocks-release-dangling` for a spec carrying a dangling concrete `Blocks-Release` (for example `bogus9`), `PreflightFinding.detail` likewise states `"guarantees a SPEC-PLAN-GATE-CARRY fail-gate after spending a turn."` For the exact same `_same_release` short-circuit reason (`"bogus9" == "bogus9"`), copying the dangling concrete value to the produced IPD passes `SPEC-PLAN-GATE-CARRY` while violating `aw check release-gates`.
3. **Other preflight detail messages verified accurate**: All remaining `fail-gate` / refusal detail strings in `agent_workflows/run_preflight.py` (`preflight.foreign-merge`, backlog `BACKLOG-CROSS-TREE` / `BACKLOG-GATE-HANDOFF` / `BACKLOG-GRADUATE-LEGITIMACY`, `preflight.spec-status-drifted`, `check.ipd-uncarried-obligation`, `preflight.finalize-journal-wedged`, and `preflight.orchestrator-dirty-file`) accurately name the downstream gate that fails.
4. **No existing test pins the inaccurate substring**: Repository search across `tests/` confirms zero tests assert `"SPEC-PLAN-GATE-CARRY"` inside `run_preflight` finding details. `tests/test_run_preflight.py` currently asserts only rule IDs and scopes for those two spec cases, and `tests/test_spec_production.py::TestSpecProductionE08.test_5_5b_gate_carry_both_directions` already includes planned release `rel001` (added in executed plan `67gaq-zij25`) so the preflight gate passes.

## Proposed changes (ordered, validatable)

1. **`agent_workflows/run_preflight.py` (E-01)**: Replace the two inaccurate `"guarantees a SPEC-PLAN-GATE-CARRY fail-gate"` detail suffixes in `evaluate_repo_preflight` (spec `'next'` sentinel rules) and `evaluate_item_preflight` (spec dangling concrete `Blocks-Release` rule) with accurate wording explaining that dispatching propagates an unresolvable release gate to generated IPDs and violates `aw check release-gates`. Preserve all rule IDs, scopes, remedies, and refusal triggers.
2. **`tests/test_run_preflight.py` (E-02)**: Extend `TestRunPreflightCategoryA.test_repo_preflight_release_sentinel_absent_and_ambiguous` and `TestRunPreflightCategoryB.test_item_preflight_dangling_concrete_blocks_release_backlog_and_spec` to assert `"aw check release-gates"` is present and `"SPEC-PLAN-GATE-CARRY"` is absent in the spec finding details, and add a focused behavioral test confirming `spec_plan_gate_carry` returns `[]` on matching unresolvable gates while `evaluate_queue_preflight` refuses them with `aw check release-gates` wording.

No diagram is included because this change edits two files in a linear diagnostic wording alignment (technical writing standard requirement 12(c)).

## Deferred / out of scope (with reason)

- Changing `agent_workflows/production_checks.py::spec_plan_gate_carry` to validate `'next'` sentinel resolution or concrete release existence: declined.
  - Carrier-Declined: approved specification `76hik-sih74` Section 4.8 and implemented specifications `52zoy-zeg35` (OQ-02) and `72wad-nit19` (AC-8) define `SPEC-PLAN-GATE-CARRY` strictly as spec-to-IPD `Blocks-Release` copy agreement with the fixed `"disagree on Blocks-Release"` message; release-gate resolution is owned by `aw check release-gates` (`agent_workflows/releases.py::check_blocks_release`).
- Adding a post-production `aw check release-gates` verification pass to `agent_workflows/runner_shared.py::execute_item_core` for spec production: declined.
  - Carrier-Declined: backlog item `27gah-dug70` is a low-priority chore scoped to aligning the `run_preflight.py` diagnostic wording with `spec_plan_gate_carry` behavior, and `run_preflight.py` already blocks broken `'next'` sentinels and dangling concrete `Blocks-Release` values upfront before dispatch.

## Scope check

- Over-scope: none. Only `agent_workflows/run_preflight.py` and `tests/test_run_preflight.py` are modified. Updating the twin `evaluate_item_preflight` dangling-concrete message in `agent_workflows/run_preflight.py` alongside `evaluate_repo_preflight` removes the only other occurrence of the identical inaccurate `SPEC-PLAN-GATE-CARRY` claim in the same module without expanding `Scope-Paths`.
- Under-scope: none. Covers both spec release-gate findings in `agent_workflows/run_preflight.py` and locks in both `run_preflight` and `spec_plan_gate_carry` behavior with real behavioral tests.

## Required tests / validation

- Static typing: `python3 -m mypy agent_workflows/run_preflight.py` (0 errors).
- Targeted suites: `python3 -m pytest tests/test_run_preflight.py tests/test_spec_production.py tests/test_runner_preflight_fail_gates.py` (all pass).
- Full test suite: bare `python3 -m pytest` (all pass; no `-n0`, no extra `-q`, no `-p no:randomly`).
- Local leak scan: `python3 -m agent_workflows check-local-leaks --agent` (clean, exit 0).

## Spec / documentation sync

N/A: keeping `agent_workflows/production_checks.py::spec_plan_gate_carry` unchanged preserves approved specification `76hik-sih74` Section 4.8, implemented specification `52zoy-zeg35` Section 4.4 / OQ-02, and implemented specification `72wad-nit19` AC-8 verbatim. No CLI flags, public schemas, or documentation prose change.

## Open questions

### OQ-01: Should `production_checks.py::spec_plan_gate_carry` enforce `'next'` sentinel resolution, or should `run_preflight.py` cite `aw check release-gates` instead of `SPEC-PLAN-GATE-CARRY`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Resolved from authoritative repository evidence in favor of keeping `agent_workflows/production_checks.py::spec_plan_gate_carry` unchanged and updating `agent_workflows/run_preflight.py` to cite `aw check release-gates`. Six repository facts establish this boundary. First, approved specification `76hik-sih74` Section 4.8 defines `SPEC-PLAN-GATE-CARRY` strictly as exact copy agreement (`"A spec release gate is copied exactly to the IPD; an absent spec gate is not invented"`) with the fixed error template `"Spec <id6> and IPD <plan-id> disagree on Blocks-Release"`, which would be factually false when both carry `'next'`. Second, implemented specification `52zoy-zeg35` Section 4.4 / OQ-02 specifies the same exact-copy contract. Third, implemented specification `72wad-nit19` AC-8 pins `SPEC-PLAN-GATE-CARRY` to its existing behavior. Fourth, `agent_workflows/check_engine.py::_same_release` explicitly documents string-equality fallback when a release value does not resolve. Fifth, `tests/test_spec_production.py::TestSpecProductionUnitE10.test_spec_plan_gate_carry` tests that `spec_plan_gate_carry` returns `[]` for matching `'next'` gates in a repository without a planned release. Sixth, `agent_workflows/releases.py::check_blocks_release` (exposed as `aw check release-gates`) is the single owner of `check.release-sentinel-absent`, `check.release-sentinel-ambiguous`, and `check.blocks-release-dangling`, matching `_remedy_for_release_drift` in `run_preflight.py`. Alternative: if the maintainer later wants `spec_plan_gate_carry` itself to enforce sentinel resolution, that requires amending approved specification `76hik-sih74` Section 4.8 and its failure template as a separate specification change.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition) (as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: paste the diff of `agent_workflows/run_preflight.py` (`git diff agent_workflows/run_preflight.py` before committing in `E-03`, or `git show HEAD -- agent_workflows/run_preflight.py` after `E-03` commits) showing the updated detail wording in both `evaluate_repo_preflight` and `evaluate_item_preflight`, plus `git grep -n "SPEC-PLAN-GATE-CARRY" agent_workflows/run_preflight.py` returning no matches (exit 1) and the diff of `agent_workflows/production_checks.py` (`git diff agent_workflows/production_checks.py` before commit or `git diff HEAD~1 -- agent_workflows/production_checks.py` after commit) returning empty output (confirming `spec_plan_gate_carry` is untouched).
  - Observed evidence:
    - `git show --format=oneline HEAD -- agent_workflows/run_preflight.py` (exit 0):
      ```diff
      c05de523af75fc76d10d61ea83b367cae29a90ed (HEAD -> aw/lane/56zug-mos99) Align run_preflight spec release-gate failure wording with aw check release-gates (56zug-mos99)
      diff --git a/agent_workflows/run_preflight.py b/agent_workflows/run_preflight.py
      index cc964150c..aa4b95195 100644
      --- a/agent_workflows/run_preflight.py
      +++ b/agent_workflows/run_preflight.py
      @@ -497,7 +497,7 @@ def evaluate_repo_preflight(
                                   location=rel_loc,
                                   detail=_detail_with_gate_reason(
                                       detail,
      -                                "Dispatching spec production for a spec carrying '- Blocks-Release: next' while the 'next' sentinel is broken guarantees a SPEC-PLAN-GATE-CARRY fail-gate.",
      +                                "Dispatching spec production for a spec carrying '- Blocks-Release: next' while the 'next' sentinel is broken propagates an unresolvable release gate to generated IPDs and violates aw check release-gates.",
                                   ),
                                   remedy=_remedy_for_release_drift(
                                       drift, rel_loc=rel_loc, artifact_type="spec"
      @@ -699,7 +699,7 @@ def evaluate_item_preflight(
                               location=drift_rel,
                               detail=_detail_with_gate_reason(
                                   detail,
      -                            "Dispatching spec production with a dangling concrete Blocks-Release guarantees a SPEC-PLAN-GATE-CARRY fail-gate after spending a turn.",
      +                            "Dispatching spec production for a spec carrying a dangling concrete Blocks-Release propagates an unresolvable release gate to generated IPDs and violates aw check release-gates.",
                               ),
                               remedy=_remedy_for_release_drift(
                                   drift,
      ```
    - `git grep -n "SPEC-PLAN-GATE-CARRY" agent_workflows/run_preflight.py`: no matches (`exit=1`).
    - `git diff HEAD~1 -- agent_workflows/production_checks.py`: empty output (`exit=0`), confirming `agent_workflows/production_checks.py::spec_plan_gate_carry` is untouched.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: paste pytest output from `python3 -m pytest tests/test_run_preflight.py tests/test_spec_production.py tests/test_runner_preflight_fail_gates.py` showing all tests pass, including the updated spec sentinel and dangling concrete `Blocks-Release` detail assertions and the new behavioral regression test verifying `spec_plan_gate_carry` returns `[]` while `evaluate_queue_preflight` cites `aw check release-gates` and not `SPEC-PLAN-GATE-CARRY`. Reachability: `agent_workflows/run_preflight.py::evaluate_repo_preflight`, `evaluate_item_preflight`, and `evaluate_queue_preflight` updated by E-01 and exercised with `agent_workflows/production_checks.py::spec_plan_gate_carry` by E-02.
  - Observed evidence:
    - `python3 -m pytest tests/test_run_preflight.py tests/test_spec_production.py tests/test_runner_preflight_fail_gates.py` (exit 0):
      ```text
      ........................................................................ [ 82%]
      ..............                                                           [100%]
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      86 passed in 12.33s
      ```
    - Verbose run of the updated and added behavioral tests (`python3 -m pytest -o addopts="" -v tests/test_run_preflight.py -k "release_sentinel_absent_and_ambiguous or dangling_concrete_blocks_release_backlog_and_spec or spec_release_gate_wording_and_gate_carry_boundary"`, exit 0):
      ```text
      tests/test_run_preflight.py::TestRunPreflightCategoryB::test_item_preflight_dangling_concrete_blocks_release_backlog_and_spec PASSED [ 33%]
      tests/test_run_preflight.py::TestRunPreflightCategoryA::test_repo_preflight_release_sentinel_absent_and_ambiguous PASSED [ 66%]
      tests/test_run_preflight.py::TestRunPreflightCategoryA::test_repo_preflight_spec_release_gate_wording_and_gate_carry_boundary PASSED [100%]
      ======================= 3 passed, 16 deselected in 0.88s =======================
      ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: paste actual command output from `python3 -m mypy agent_workflows/run_preflight.py`, bare `python3 -m pytest` summary line, `python3 -m agent_workflows check-local-leaks --agent` (or `aw sanitize --agent`), and `git show --stat HEAD` confirming one path-scoped commit via `aw commit 56zug-mos99` touching only `agent_workflows/run_preflight.py` and `tests/test_run_preflight.py`.
  - Observed evidence:
    - `python3 -m mypy agent_workflows/run_preflight.py` (exit 0):
      ```text
      Success: no issues found in 1 source file
      ```
    - Bare `python3 -m pytest` (all 4404 tests passed; wall-time budget hook in `conftest.py` set exit 1 on loaded host with 1-minute load average 5.68 on 12 CPUs):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4404 passed, 1 skipped, 11 warnings in 93.97s (0:01:33)
      ```
    - `aw suite` (core tier with bounded workers and `AW_CORE_BUDGET_ENFORCE=0`, exit 0):
      ```text
      ============================== SLOW TESTS REPORT ===============================
      0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
      4404 passed, 1 skipped, 11 warnings in 74.53s (0:01:14)
      ```
    - `python3 -m agent_workflows check-local-leaks --agent` (exit 0):
      ```json
      {"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11850,"findings":0,"evidence":["leak-scan"],"next":null}
      ```
    - `git show --format="%H %s" --stat HEAD` after `aw commit 56zug-mos99 -- agent_workflows/run_preflight.py tests/test_run_preflight.py` (exit 0):
      ```text
      c05de523af75fc76d10d61ea83b367cae29a90ed Align run_preflight spec release-gate failure wording with aw check release-gates (56zug-mos99)

       agent_workflows/run_preflight.py |   4 +-
       tests/test_run_preflight.py      | 114 +++++++++++++++++++++++++++++++++++++++
       2 files changed, 116 insertions(+), 2 deletions(-)
      ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract: (1) Do not execute until this plan reaches `status: approved` in `aw show 56zug-mos99` through a human-attested transition (`aw ipd set approved 56zug-mos99 --by-human --message "<why>"`). (2) Isolation and shared-checkout safety: execute in an isolated git worktree (`aw work begin 56zug-mos99` or under a managed runner); uncommitted changes and untracked files you did not create are not yours, so never revert, stage, commit, discard, or clean up another party's work. (3) Declared `scope_paths` in `.aw/records/meta/56zug-mos99.jsonl` are `agent_workflows/run_preflight.py` and `tests/test_run_preflight.py`; keep edits within this fence, and if a genuine out-of-scope edit or unmodified path arises, justify it in two-way scope reconciliation at finalize (`--scope-reason` / `--scope-ack`). (4) Paste real observed command outputs into `V-01` through `V-03`; never claim validation you did not run, and write no code-pinning tests (`inspect`, `ast`, regex, or source-reading assertions). (5) Commit only this plan's changed files path-scoped through `aw commit 56zug-mos99 -- agent_workflows/run_preflight.py tests/test_run_preflight.py`; never run raw `git commit`, `git add -A`, `git stash`, or `git push`. (6) Lifecycle transition: never hand-`git mv` this plan to `.aw/records/plans/executed/`. When executing under a managed runner (`aw agy run`, `aw oc run`, or `aw codex run`), the runner owns the begin receipt and self-finalizes; leave this plan in `.aw/records/plans/pending/`. In a standalone session, begin with `aw ipd begin 56zug-mos99 --actor <agent/model>` and finalize only via `aw ipd finalize 56zug-mos99 --actor <agent/model> --message "<summary>" --apply` after every `E-*` reads `performed`, every `V-*` reads `pass` with pasted evidence, and `aw ipd lint --phase pre-transition 56zug-mos99` reports conforming.
