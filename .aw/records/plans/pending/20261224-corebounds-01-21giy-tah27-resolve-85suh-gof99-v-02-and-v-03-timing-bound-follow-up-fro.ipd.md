---
id: 21giy-tah27
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/21giy-tah27.jsonl; use `aw show 21giy-tah27`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Resolve 85suh-gof99 V-02 and V-03 timing-bound follow-up from backlog 39vof-dem47

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Resolve graduated backlog item `39vof-dem47` (timing-bound follow-up from executed Implementation Plan Document (IPD) `85suh-gof99`, Set `corebudget` Order 01) by completing the remaining Kiro command-line interface (CLI) parser split in `tests/test_kiro_runipd.py`, aligning that file's stale tier-split docstring with the actual `pytest.mark.core` selection left by executed plan `69xih-roh83`, and capturing repeated warm serial timing evidence for both `85suh-gof99` `V-02` and `V-03` without deleting tests or narrowing rule coverage. `OQ-01` is resolved to Option A (accept the relaxed `V-02` in-process floor of `>= 70%` reduction or `<= 0.45s`) under the maintainer's 2026-12-19 `/askme` ruling recorded in commit `86089923a`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Split the Kiro parser core test and align tier-split documentation

- [x] E-01 In `tests/test_kiro_runipd.py`, split `TestKiroContainmentSessionSecurityAndRedaction.test_parser_subcommands_stop_and_interruption_helpers` into two focused tests without deleting any assertion: (1) a `@pytest.mark.core` test `test_parser_subcommands_parse_all_kiro_cli_verbs` that runs only the pure in-process `agent_workflows/runners/kiro.py::build_parser` argument-parsing checks for `start`, `resume`, `status`, `report`, `stop`, `integrate`, and `audit` (zero git setup, zero fake-CLI installation, zero `initialize_run` call); and (2) a thorough-tier (unmarked) test `test_stop_and_interruption_helpers_reconcile_and_requeue` that retains the `tests/test_kiro_runipd.py::_init_git_repo`, `tests/test_kiro_runipd.py::_add_approved_plan`, `agent_workflows/runners/kiro.py::initialize_run`, `agent_workflows/runners/kiro.py::locked_run`, `agent_workflows/runners/kiro.py::handle_stop_command`, `agent_workflows/runners/kiro.py::reconcile_interrupted`, and `agent_workflows/runners/kiro.py::requeue_interrupted` assertions intact.
  - Depends on: none
  - Expected outcome: `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist` passes with 0 failures and increases the collected count by exactly 1 over the pre-edit baseline (zero tests deleted), `test_parser_subcommands_parse_all_kiro_cli_verbs` is collected under `-m core` and finishes in `< 0.05s`, and `test_stop_and_interruption_helpers_reconcile_and_requeue` stays in the thorough tier.
  - Execution state: performed

- [x] E-02 Update the module docstring at the top of `tests/test_kiro_runipd.py` ("Tier split (IPD `85suh-gof99`)") so it accurately names the five `@pytest.mark.core` invariants present after executed plan `69xih-roh83` and `E-01` (host labels, CLI parser subcommands, cross-worktree resume refusal, bare `--continue` refusal, and resume-worktree validation) and notes that qualification-refusal, lifecycle-argv, redaction, `initialize_run`/stop/interruption, and multi-turn queue tests stay in the thorough tier.
  - Depends on: E-01
  - Expected outcome: The module docstring in `tests/test_kiro_runipd.py` matches the exact five `@pytest.mark.core` tests collected by `python3 -m pytest -m core tests/test_kiro_runipd.py --collect-only -q -o addopts=""` and contains no stale claims about tests moved to thorough by `69xih-roh83`.
  - Execution state: performed

### Task group 2: Capture empirical timing verification for V-02, V-03, and core-tier health

- [x] E-03 Run repeated warm serial timing measurements for both targets tracked by backlog `39vof-dem47` alongside the host load average and CPU count, plus the repository core-tier test gate: (1) five consecutive warm serial runs of `python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=0` (target `V-03`); (2) five consecutive warm serial runs of `python3 -m pytest -m "" tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist` and one run of `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5` (target `V-02`, confirming no edits to `tests/test_check_engine.py` are needed under resolved `OQ-01` Option A); and (3) bare `python3 -m pytest` confirming the repository core-tier gate remains green.
  - Depends on: E-01, E-02
  - Expected outcome: All five `V-03` samples pass with 0 failures, `test_parser_subcommands_parse_all_kiro_cli_verbs` call `< 0.05s` shown in `--durations=0` output, and a median serial wall time `< 2.5s` (satisfying both the original `< 2.5s` target and the relaxed `<= 3.5s` / `>= 80%` target from commit `86089923a`), all five `V-02` targeted samples pass under the maintainer-relaxed `>= 70%` reduction / `<= 0.45s` bound without narrowing `aw check all` coverage, `tests/test_check_engine.py` core tests pass cleanly, and bare `python3 -m pytest` passes with 0 failures.
  - Execution state: performed

## Project conventions discovered (Step 0)

- Executed plan `85suh-gof99` (Set `corebudget`, Order 01) originally set absolute serial targets of `< 0.25s` for `V-02` (`tests/test_check_engine.py::CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths`) and `< 2.5s` for `V-03` (`python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist`). Backlog item `39vof-dem47` was opened on 2026-12-13 after an early execution attempt measured medians of 0.30s (`V-02`) and 2.75s (`V-03`) under load 3 to 11 on 12 CPUs.
- On 2026-12-19 (commit `86089923a`), the maintainer resolved the `/askme` question on `85suh-gof99` by relaxing `V-02` to `>= 70%` reduction from 1.12s or `<= 0.45s` and relaxing `V-03` to `>= 80%` reduction from 17.31s or `<= 3.5s` serial while instructing to keep backlog `39vof-dem47`. On 2026-12-20 (commit `80ad99c75`), `85suh-gof99` passed all five of its validation items and moved to `.aw/records/plans/executed/` (immutable).
- On 2026-12-20 (commit `7a595e302`), executed plan `69xih-roh83` (Set `corebudget`, Order 03) further rebalanced both test files: it replaced module-level `pytestmark = pytest.mark.core` in `tests/test_check_engine.py` with targeted `@pytest.mark.core` on 36 of 62 tests (moving `test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` to thorough while keeping `tests/test_check_engine.py::CollisionTests.test_identity_slot_details_normalize_paths_across_all_three_branches` and `tests/test_check_engine.py::CollisionTests.test_check_identity_slots_direct_without_repo_root_normalizes_paths` in core), and it removed `@pytest.mark.core` from five tests in `tests/test_kiro_runipd.py` including `test_parser_subcommands_stop_and_interruption_helpers`.
- `tests/test_kiro_runipd.py::qualified_v3_registry_path` is module-scoped (`@pytest.fixture(scope="module")`), so the three remaining core tests in `TestKiroContainmentSessionSecurityAndRedaction` share one 0.28s to 0.30s offline fake-Kiro qualification setup.
- `tests/test_runner_queue_binding.py` keeps 17 fast tests under `@pytest.mark.core` and 3 heavy tests in the thorough tier, matching its module docstring accurately.
- `CONTRIBUTING.md#Core-tier marker authoring` directs that heavy integration suites apply per-test `@pytest.mark.core` to fast behavioral invariants while keeping multi-subprocess or worktree setups in the thorough tier, deleting zero tests.
- Tests must assert observable behavior and outcomes only (`GEMINI.md` Rule 6: no `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or banner code-pinning tests).
- Run the core test suite bare as `python3 -m pytest` (never pass `-n0`, an extra `-q`, or `-p no:randomly`). For narrowed per-test serial measurements, clear defaults with `-o addopts="" -p no:xdist`.

## Findings

| ID | Finding | Evidence | Impact |
| --- | --- | --- | --- |
| F-01 | `V-03` already runs well under the original `< 2.5s` bound on HEAD because executed plan `69xih-roh83` moved five Kiro tests (including `test_parser_subcommands_stop_and_interruption_helpers`) to thorough, but moving the whole test also removed its `< 0.005s` pure parser-subcommand check from `tests/test_kiro_runipd.py`'s core tier. | Five consecutive warm serial runs of `python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist` at authoring (load 1.41 on 12 CPUs) finished in 1.26s, 1.81s, 1.62s, 1.31s, and 1.26s (21 passed, 26 deselected; median 1.31s). In `tests/test_kiro_runipd.py::TestKiroContainmentSessionSecurityAndRedaction.test_parser_subcommands_stop_and_interruption_helpers`, only the second half calls `_init_git_repo`, `_add_approved_plan`, `install_fake_kiro_cli`, and `agent_workflows/runners/kiro.py::initialize_run`. | Splitting the pure `agent_workflows/runners/kiro.py::build_parser` subcommand assertions into `@pytest.mark.core` restores fast Kiro CLI parser coverage in `tests/test_kiro_runipd.py` at `< 0.005s` cost while keeping `initialize_run` in thorough and `V-03` well under `< 2.5s`. |
| F-02 | The module-level tier-split docstring in `tests/test_kiro_runipd.py` drifted after executed plan `69xih-roh83` removed `@pytest.mark.core` from five tests. | The module docstring (`"Tier split (IPD 85suh-gof99)"`) in `tests/test_kiro_runipd.py` still states that qualification-refusal, lifecycle-argv, redaction, and parser invariants carry `@pytest.mark.core`, whereas `python3 -m pytest -m core tests/test_kiro_runipd.py --collect-only -q -o addopts=""` collects only four tests (`test_kiro_host_labels_local_and_runner_shared_stays_two_host`, `test_cross_worktree_resume_id_refused_before_launch`, `test_main_prompt_refuses_bare_continue_fail_closed`, and `test_validate_resume_worktree_checks_attempt_worktree_and_invalidated_session`). | Future maintainers reading `tests/test_kiro_runipd.py` are misled about which invariants run in the core merge gate. |
| F-03 | `V-02` (`tests/test_check_engine.py::CollisionTests.test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths`) already meets the maintainer-relaxed `>= 70%` / `<= 0.45s` target from commit `86089923a`, runs in `< 0.25s` once lazy imports are warm, and was moved to the thorough tier by `69xih-roh83`. | Five consecutive warm serial targeted pytest runs at authoring (load 1.41 on 12 CPUs) measured 0.30s, 0.30s, 0.30s, 0.30s, and 0.31s call (73% reduction from 1.12s). Repeated in-process invocations in the same Python interpreter measured 0.328s on iteration 0 (paying ~0.08s one-time lazy imports inside `agent_workflows/cli.py::_run_check` and `agent_workflows/check_engine.py::check_types`) and 0.236s, 0.235s, and 0.236s on iterations 1 through 3. `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist` runs 36 core tests in 1.15s and still exercises `agent_workflows/check_engine.py::check_collisions` and `agent_workflows/check_engine.py::_check_identity_slots`. | Meeting `< 0.25s` on a single cold-import targeted run without changing production code would require narrowing `aw check all` to fewer rules, weakening what the test covers. Keeping `tests/test_check_engine.py` unchanged under Option A preserves full `aw check all` CLI coverage and satisfies the 2026-12-19 ruling. |

## Proposed changes (ordered, validatable)

The flowchart below shows how this plan resolves both targets from backlog `39vof-dem47` across `tests/test_kiro_runipd.py`, `tests/test_runner_queue_binding.py`, and `tests/test_check_engine.py` under resolved `OQ-01` (Option A).

```mermaid
flowchart TD
    Backlog["Backlog 39vof-dem47: 85suh-gof99 V-02 and V-03 timing bounds"] --> Decision["OQ-01 resolved (commit 86089923a): Option A (accept relaxed V-02 floor)"]
    Decision --> KeepV2["Keep test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths unchanged in thorough tier"]
    Backlog --> E1["E-01: Split test_parser_subcommands_stop_and_interruption_helpers in tests/test_kiro_runipd.py"]
    E1 --> CoreParser["@pytest.mark.core: test_parser_subcommands_parse_all_kiro_cli_verbs (< 0.05s)"]
    E1 --> ThoroughStop["Thorough tier: test_stop_and_interruption_helpers_reconcile_and_requeue"]
    CoreParser --> E2["E-02: Align tier-split module docstring in tests/test_kiro_runipd.py"]
    ThoroughStop --> E2
    KeepV2 --> E3["E-03: Run 5-sample warm serial V-02 and V-03 timings plus bare python3 -m pytest"]
    E2 --> E3
    E3 --> Done["V-01..V-03 pass with pasted evidence; ready for finalize"]
```

1. **Split Kiro parser subcommand assertions from `initialize_run` in `tests/test_kiro_runipd.py` (`E-01`):**
   - Replace `TestKiroContainmentSessionSecurityAndRedaction.test_parser_subcommands_stop_and_interruption_helpers` with two methods inside `TestKiroContainmentSessionSecurityAndRedaction`:
     - `@pytest.mark.core def test_parser_subcommands_parse_all_kiro_cli_verbs(self) -> None:` containing the `kiro_runner.build_parser()` loop over `("start", "resume", "status", "report", "stop", "integrate", "audit")` and its `assert ns.command == subcmd` check.
     - `def test_stop_and_interruption_helpers_reconcile_and_requeue(self, tmp_path: Path, qualified_v3_registry_path: Path) -> None:` (unmarked, thorough tier) containing the `_init_git_repo`, `_add_approved_plan`, `install_fake_kiro_cli`, `kiro_runner.initialize_run`, `kiro_runner.build_parser().parse_args(["stop", "run-ctrl", "--repo", str(repo), "--after-call"])`, `kiro_runner.locked_run`, `kiro_runner.handle_stop_command`, `kiro_runner.reconcile_interrupted`, and `kiro_runner.requeue_interrupted` assertions verbatim.
   - Delete zero assertions; keep all other tests and fixtures in `tests/test_kiro_runipd.py` untouched.

2. **Align the module docstring in `tests/test_kiro_runipd.py` (`E-02`):**
   - Update the "Tier split" paragraph at the top of `tests/test_kiro_runipd.py` so it references both `85suh-gof99` and `69xih-roh83` (and this plan) and accurately lists the five `@pytest.mark.core` invariants: host-label registration, CLI parser subcommands, cross-worktree resume refusal, bare `--continue` refusal, and resume-worktree validation. State explicitly that qualification-refusal, lifecycle-argv, redaction, `initialize_run`/stop/interruption, and multi-turn fake-CLI queue tests remain in the thorough tier.

3. **Empirically verify V-02, V-03, and repository core-tier health (`E-03`):**
   - Record host load (`cat /proc/loadavg`) and CPU count (`nproc`).
   - Run five consecutive warm serial samples of `V-03` (`python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=0`) and confirm median wall time `< 2.5s` with 0 failures (`pre-edit core count + 1`; 22 core tests at authoring: 5 in `tests/test_kiro_runipd.py` and 17 in `tests/test_runner_queue_binding.py`) and `test_parser_subcommands_parse_all_kiro_cli_verbs` call `< 0.05s`.
   - Run five consecutive warm serial samples of `V-02` (`python3 -m pytest -m "" tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist`) plus `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5`, confirming `V-02` satisfies the maintainer-relaxed `>= 70%` / `<= 0.45s` bound without modifying `tests/test_check_engine.py`.
   - Run bare `python3 -m pytest` to verify the repository core-tier suite remains green.

## Deferred / out of scope (with reason)

- Modifying executed plan `85suh-gof99` (`.aw/records/plans/executed/20261211-corebudget-01-85suh-gof99-speed-up-and-rebalance-the-six-named-slow-core-test-files-fr.ipd.md`): executed plans are immutable per `AGENTS.md`, and `85suh-gof99` already records the 2026-12-19 relaxed bounds (`86089923a`) and passing verification evidence (`80ad99c75`).
  - Carrier-Declined: Executed plan records are immutable and `85suh-gof99` already contains the relaxed timing bounds and passing evidence.
- Optimizing `agent_workflows/check_engine.py::check_types` or lazy CLI imports in `agent_workflows/cli.py` to push a single cold-import targeted run of `test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` from 0.30s to `< 0.25s`: out of scope under resolved `OQ-01` (Option A) because the test already runs in 0.235s with warm imports, sits in the thorough tier since `69xih-roh83`, and meets the relaxed `>= 70%` / `<= 0.45s` bound from commit `86089923a`.
  - Carrier-Declined: Not a user-perceptible defect under `AGENTS.md` (0.05s difference in a thorough-tier test) and declined under the 2026-12-19 maintainer ruling (`86089923a`).
- Whole-suite core-tier wall-time headroom beyond `V-02` and `V-03` (for example cold-worktree `.pyc` overhead): tracked separately by `tests/tools/core_measure.py` and the core-tier headroom backlog items (`62qah-jes27` done, `15gez-jaw54` graduated).
  - Carrier-Declined: Outside backlog item `39vof-dem47`, which is scoped strictly to `85suh-gof99` `V-02` and `V-03`.

## Scope check

- Over-scope: none. Declared `scope_paths` contains only `tests/test_kiro_runipd.py`, which is the sole file modified under Option A.
- Under-scope: none. Checked `tests/test_kiro_runipd.py`, `tests/test_runner_queue_binding.py`, `tests/test_check_engine.py`, `tests/slow_allowlist.txt`, executed plan `85suh-gof99`, and executed plan `69xih-roh83`. `tests/test_runner_queue_binding.py` already matches its docstring and contributes under 0.6s to `V-03`; `tests/test_check_engine.py` requires zero edits under Option A and is verified read-only in `E-03`; `tests/slow_allowlist.txt` does not list `test_parser_subcommands_stop_and_interruption_helpers`.

## Required tests / validation

1. Full non-core-filtered pass and count delta on both `V-03` test files:
   `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist`
2. Core collection check on `tests/test_kiro_runipd.py`:
   `python3 -m pytest -m core tests/test_kiro_runipd.py --collect-only -q -o addopts=""`
3. Host load capture and five consecutive warm serial `V-03` runs:
   `cat /proc/loadavg && nproc` and five runs of `python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=0`
4. Five consecutive warm serial `V-02` targeted runs and `tests/test_check_engine.py` core run:
   five runs of `python3 -m pytest -m "" tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist` and one run of `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5`
5. Bare repository core-tier suite:
   `python3 -m pytest`
6. Paste the actual runner output for every command above into the `V-01` through `V-03` `Observed evidence` fields before finalizing.

## Spec / documentation sync

N/A: this follow-up splits one test and corrects the inline module docstring in `tests/test_kiro_runipd.py`; `CONTRIBUTING.md#Core-tier marker authoring` already documents the per-test `@pytest.mark.core` convention and requires no changes.

## Open questions

### OQ-01: Confirm Option A (accept relaxed V-02 in-process floor and complete the Kiro parser split) versus Option B (enforce original `< 0.25s` cold-import V-02 bound)

- Blocking: no
- Status: resolved
- Owner: plan reviewer
- Resolution or deferral rationale: Backlog item `39vof-dem47` offered three choices: relax both bounds to relative targets, measure on an idle host, or split `test_parser_subcommands_stop_and_interruption_helpers`'s `initialize_run` half to thorough. On 2026-12-19 (commit `86089923a`), the maintainer relaxed `85suh-gof99` `V-02` to `>= 70%` / `<= 0.45s` and `V-03` to `>= 80%` / `<= 3.5s` while keeping backlog `39vof-dem47` open without stating a further requirement, and on 2026-12-20 executed plan `69xih-roh83` moved both `test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` and `test_parser_subcommands_stop_and_interruption_helpers` to thorough. RESOLVED 2026-12-24 by evidence via /aw-plan-review: Option A (accept the relaxed `V-02` in-process floor of `>= 70%` reduction or `<= 0.45s` without weakening `aw check all` coverage, restore the `< 0.005s` pure parser-subcommand test into `tests/test_kiro_runipd.py` `@pytest.mark.core` while keeping `initialize_run` in thorough, align `tests/test_kiro_runipd.py`'s stale tier-split docstring, and record 5-sample warm serial timings for both `V-02` and `V-03`). Authorized by the maintainer's 2026-12-19 `/askme` ruling in commit `86089923a` on executed plan `85suh-gof99` ("Relax V-02 and V-03 bounds to match the measured in-process floor and keep backlog 39vof-dem47"), reinforced by executed plan `69xih-roh83` (commit `7a595e302`) moving `test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths` to the thorough tier (recorded as review decision `D-1`, `Reversible: yes`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Actual runner output of (1) pre-edit and post-edit `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist` confirming 0 failures and post-edit collected count equal to `pre-edit + 1` (zero tests deleted, both `test_parser_subcommands_parse_all_kiro_cli_verbs` and `test_stop_and_interruption_helpers_reconcile_and_requeue` passing), and (2) `python3 -m pytest -m core tests/test_kiro_runipd.py --collect-only -q -o addopts=""` confirming `test_parser_subcommands_parse_all_kiro_cli_verbs` is selected under `-m core` and `test_stop_and_interruption_helpers_reconcile_and_requeue` is deselected.
  - Observed evidence: (1) Pre-edit `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist` (exit 0, `--randomly-seed=1890964908`): `collected 47 items`, `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `47 passed in 20.05s`. Post-edit `python3 -m pytest -m "" tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist` (exit 0, `--randomly-seed=413539934`): `collected 48 items` (`pre-edit + 1`, zero tests deleted), `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `48 passed in 19.98s`. (2) `python3 -m pytest -m core tests/test_kiro_runipd.py --collect-only -q -o addopts=""` (exit 0): `5/28 tests collected (23 deselected) in 0.80s` collecting `test_kiro_host_labels_local_and_runner_shared_stays_two_host`, `test_cross_worktree_resume_id_refused_before_launch`, `test_main_prompt_refuses_bare_continue_fail_closed`, `test_validate_resume_worktree_checks_attempt_worktree_and_invalidated_session`, and `test_parser_subcommands_parse_all_kiro_cli_verbs` (`test_stop_and_interruption_helpers_reconcile_and_requeue` deselected).
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Actual `git diff tests/test_kiro_runipd.py` output confirming the module tier-split docstring names the exact five `@pytest.mark.core` invariants collected in `V-01` (host-label, parser subcommands, cross-worktree resume refusal, bare `--continue` refusal, and resume-worktree validation), accurately describes the thorough-tier remainder, and modifies only `tests/test_kiro_runipd.py`.
  - Observed evidence: Actual `git diff tests/test_kiro_runipd.py` (`+13/-9 lines`; `git status --short` shows only `M tests/test_kiro_runipd.py`) replaces the stale `IPD 85suh-gof99` tier-split paragraph with `Tier split (IPDs 85suh-gof99, 69xih-roh83, and 21giy-tah27): five fast behavioral invariants carry a per-test @pytest.mark.core: host-label registration, CLI parser subcommands, cross-worktree resume refusal, bare --continue refusal, and resume-worktree validation. Qualification-refusal, lifecycle-argv, redaction, initialize_run/stop/interruption, and multi-turn fake-CLI queue tests (two-lane end to end, terminal failures and recovery, and the heavier refusal and redaction matrices) stay in the thorough tier (make test-all, aw suite --thorough, or an explicit-path run of this file). No test was deleted.`, matching the exact five core tests collected in `V-01`.
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Actual outputs of (1) `cat /proc/loadavg && nproc`, (2) five consecutive warm serial runs of `python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=0` confirming 0 failures, `test_parser_subcommands_parse_all_kiro_cli_verbs` call `< 0.05s`, and median wall time `< 2.5s` (meeting both the original `< 2.5s` and relaxed `<= 3.5s` / `>= 80%` targets), (3) five consecutive warm serial runs of `python3 -m pytest -m "" tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist` plus one run of `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5` confirming `V-02` passes under the relaxed `>= 70%` / `<= 0.45s` target without narrowing `aw check all` coverage and `tests/test_check_engine.py` core tests pass, and (4) bare `python3 -m pytest` showing the `N passed` summary line with 0 failures and exit 0 (note: `conftest.py::pytest_sessionfinish` prints a `CORE TIER BUDGET EXCEEDED` banner only when total wall time exceeds 30.0s; if an unrelated pre-existing budget overrun occurs on a loaded host per `15gez-jaw54`, paste both the 0-test-failure summary and the diagnostic banner alongside host load).
  - Observed evidence: (1) `cat /proc/loadavg && nproc`: `1.17 1.64 1.61 1/1389 1695788` (after: `1.53 1.69 1.63 2/1395 1696820`), `12` CPUs. (2) Five consecutive warm serial V-03 runs (`python3 -m pytest -m core tests/test_kiro_runipd.py tests/test_runner_queue_binding.py -o addopts="" -p no:xdist --durations=0`, all exit 0): Run 1 `22 passed, 26 deselected in 1.76s` (`test_parser_subcommands_parse_all_kiro_cli_verbs` `< 0.005s`, hidden among 59 durations `< 0.005s`); Run 2 `22 passed, 26 deselected in 1.31s` (`< 0.005s`); Run 3 `22 passed, 26 deselected in 2.39s` (`< 0.005s`); Run 4 `22 passed, 26 deselected in 2.43s` (`< 0.005s`); Run 5 `22 passed, 26 deselected in 2.16s` (`0.01s call tests/test_kiro_runipd.py::TestKiroContainmentSessionSecurityAndRedaction::test_parser_subcommands_parse_all_kiro_cli_verbs`); median wall time `2.16s` (`< 2.5s`, 87.5% reduction from `17.31s`, parser call `<= 0.01s < 0.05s`). (3) `python3 -m pytest -m core tests/test_check_engine.py -o addopts="" -p no:xdist --durations=5` (exit 0): `36 passed, 26 deselected in 1.98s`; five consecutive warm serial V-02 runs (`python3 -m pytest -m "" tests/test_check_engine.py -k test_identity_slot_cli_json_and_agent_verbose_emit_normalized_paths --durations=5 -o addopts="" -p no:xdist`, all exit 0): Run 1 `0.34s call` (`1 passed, 61 deselected in 1.04s`), Run 2 `0.31s call` (`1 passed, 61 deselected in 0.88s`), Run 3 `0.35s call` (`1 passed, 61 deselected in 0.86s`), Run 4 `0.34s call` (`1 passed, 61 deselected in 0.62s`), Run 5 `0.32s call` (`1 passed, 61 deselected in 0.63s`); median call `0.34s` (all 5 samples `<= 0.45s`, meeting relaxed `>= 70%` or `<= 0.45s` bound from commit `86089923a` with `tests/test_check_engine.py` unchanged). (4) Bare `python3 -m pytest`: cold-worktree `.pyc` compile run (load `4.98` on `12` CPUs) had 0 failures (`3872 passed, 1 skipped, 7 warnings in 52.14s`, exit 1 due to `CORE TIER BUDGET EXCEEDED: Core tier wall time: 52.14s exceeded budget of 30.00s`); immediate warm run (load `4.22 2.52 1.92`) exited 0: `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`, `3872 passed, 1 skipped, 7 warnings in 24.82s`.
  - Result: pass


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (applies when an approved plan is executed):

1. **Open questions:** All open questions are resolved (`OQ-01` resolved to Option A from the 2026-12-19 maintainer ruling in commit `86089923a`). Execute under Option A once approved; do not switch to Option B during execution without revising and re-approving the plan.
2. **Scope fence:** Declared `scope_paths` is `tests/test_kiro_runipd.py`. Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize (`--scope-reason`), and acknowledge any unmodified declared path with `--scope-ack`. Stop and report only for a genuinely unsafe condition, such as an unresolvable conflict with a concurrent edit or a missing prerequisite whose symbols do not exist.
3. **Honesty and verification:** Run every command in `## Required tests / validation` and paste the actual runner output into `Observed evidence`. Never claim un-run tests passed. Test observable behavior and outcomes only (no `inspect`, `ast`, regex, substring, caller-count, symbol-census, line-count, or banner code-pinning tests).
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 21giy-tah27 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without an explicit human request or directive.
5. **Post-gate lifecycle transition:** After all `E-*` items are `performed` and all `V-*` items are `pass` with pasted evidence and `aw ipd lint --phase pre-transition` conforms, finalize through `aw ipd finalize` (never hand-run `git mv` to `.aw/records/plans/executed/`): under a managed runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker leaves the plan in `pending/` after committing its path-scoped changes; outside a managed runner, run `aw ipd finalize 21giy-tah27 --actor <agent/model> --message "<summary>" --apply` to pass the pre-transition and post-transition gates, reconcile scope, move the plan to `.aw/records/plans/executed/`, and create the path-scoped lifecycle commit.
