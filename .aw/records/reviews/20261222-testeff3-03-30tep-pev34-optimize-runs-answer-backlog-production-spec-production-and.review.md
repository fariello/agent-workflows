---
subject: 30tep-pev34
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/30tep-pev34.jsonl; use `aw show 30tep-pev34`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 30tep-pev34

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` item 1, `V-01` | Treated keeping `test_live_run_questions_and_answer_with_barrier` on subprocesses as an optional example | Required `test_live_run_questions_and_answer_with_barrier` to stay on a real subprocess helper (`_run_cli_subprocess`) while migrating single-threaded `_run_cli` tests onto `run_cli_inproc` | Prevents a process-global `os.environ`/`os.chdir`/`sys.std*` race between `run_cli_inproc` and the live `driver_thread` (`PR-001`) |
| `E-05`, `## Proposed changes` item 3, `V-05` | Omitted updating `- Carrier: 48nes-neh55` after prerequisite `48nes-neh55` executes | Added explicit `E-05`/`V-05` instruction to replace `- Carrier: 48nes-neh55` with `- Carrier-Evidence: <executed path>` before finalization | Prevents guaranteed `pre-transition` discharged-carrier refusal because `item_dependencies: executed:48nes-neh55` (`PR-002`) |
| `E-01`..`E-04`, `## Project conventions discovered`, `## Proposed changes` items 1 & 2 | Omitted `register_process_tempdir` cleanup, assumed existing `setUp` methods, and claimed `test_spec_production.py` had direct CLI subprocess helpers to migrate | Required `tests/support.py::register_process_tempdir` and transient-lock filtering for all 4 cached templates, specified adding `setUp` methods with `addCleanup` across the exact end-to-end classes, and noted `TestSpecProductionUnitE10` already uses `cli.main` | Matches actual test implementations and repository tempdir-cleanup convention (`PR-003`) |
| `E-01`..`E-04`, `V-01`..`V-04` | Used rigid "identical collected test counts" bars in `V-01`..`V-04` | Replaced with execution-time re-derived non-deletion bars (`after >= before`) plus explicit pinned behaviors for each suite | Follows R2 re-derivation convention (`PR-004`) |
| `## Goal`, `E-01`, `E-02`, `E-04`, `E-05`, `## Project conventions`, `## Deferred` | Three `tests/support.py::inproc_pinned_cli` (proposed) citations lacked `(proposed)`, synthetic "rel001" was formatted like an id6, bare external `E-07`/`E-10` labels parsed as same-plan leaves, and `ANSI`/`JSON` were unexpanded | Added `(proposed)` to all `tests/support.py::inproc_pinned_cli` (proposed) citations, quoted synthetic release "rel001", named concrete test classes instead of bare `E-*` labels, and expanded `ANSI` and `JSON` on first use | Resolves all 6 `aw check citations` findings and meets `technical-writing.md` (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. Test-only optimization across four test modules; alters no spec, CLI option, output format, or production contract.
2. No. None of the 4 `scope_paths` touch `quickpipe.excluded_paths` or any production file under `agent_workflows/`.
3. No. Five E-items across 3 task groups touching 4 test suites in one cohesive Order 03 child plan.
4. Yes. `.aw/records/meta/30tep-pev34.jsonl` declares all 4 `scope_paths` (`tests/test_runs_answer.py`, `tests/test_backlog_production.py`, `tests/test_spec_production.py`, `tests/test_production_correction_turn.py`) and `item_dependencies: executed:48nes-neh55`.
5. Yes (test reliability / race hazard). Migrating multithreaded `test_live_run_questions_and_answer_with_barrier` onto `run_cli_inproc` would introduce a process-global `os.environ`/`os.chdir` race against the background driver thread, and leaving `- Carrier: 48nes-neh55` un-updated after `executed:48nes-neh55` would block finalization.
- Selected tier: `standard` (question 5 is "yes"; questions 1 through 3 are "no"; full `R1` through `R4` checks applied).

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on the plan (initial 6 `[not-found]` hits; 0 unresolved after `PR-005`), `.aw/records/meta/30tep-pev34.jsonl`, orchestrator `77meg-kiq16`, prerequisite `48nes-neh55`, backlog `38fax-dub38`, `tests/support.py::run_cli_inproc:721-806`, `tests/test_runs_answer.py` (`_create_test_repo:55-85`, `_run_cli:122-143`, `test_runs_answer_color_flags_style_question_and_keep_answer_recording:187-235`, `test_live_run_questions_and_answer_with_barrier:766-927`), `tests/test_backlog_production.py` (`_make_test_repo:48-63`, `TestBacklogProductionUnitE10:197-844` including line 494 `python3 -m agent_workflows backlog set`, `TestBacklogProductionE07`..`E09`), `tests/test_spec_production.py` (`_make_test_repo:36-46`, `TestSpecProductionUnitE10:236-658`, `TestSpecProductionE08`, `TestSpecProductionLifecycleArmAndReportE09`, `TestActionPlanEnforcementE07`, `TestSpecProductionDeferredAndTracePrompt`), `tests/test_production_correction_turn.py` (`_make_test_repo:32-40`, `TestProductionCorrectionTurn:308-1506`), and all 4 mutation targets (`agent_workflows/question_inbox.py::write_answer:1437`, `agent_workflows/production_checks.py::backlog_graduate_count:1297`, `agent_workflows/production_checks.py::spec_plan_count:480`, `agent_workflows/runner_shared.py::production_set_retry_decision:40999`).
- Verified all 4 mutation targets exist and are killed by `--op return-none`, caught the background-thread `run_cli_inproc` race in `test_live_run_questions_and_answer_with_barrier` (`PR-001`), caught the guaranteed discharged-carrier refusal on `48nes-neh55` (`PR-002`), and verified missing `setUp` methods and `cli.main` usage (`PR-003`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (4 test files, strictly disjoint from Set `testeff3` Orders 01-02 and 04-06), `item_dependencies: executed:48nes-neh55`, `from_backlog: 38fax-dub38`, `aw ipd lint --phase author --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised prose preconditions), live-artifact/test-count re-derivation convention (`PR-004`), runtime-demonstration reachability (`V-05` mutation probes), carrier validity (`48nes-neh55` and `17fej-puq13` both live pending plans; explicit execution-time update to `- Carrier-Evidence:` added for `48nes-neh55` per `PR-002`), and `## Approval and execution gate` execution contract (all 5 required elements present and conformant).

### Step R3

- Checked: full security and privacy rubric across the 4 test files.
- Zero production files are modified; no secrets, credentials, or trust boundaries are altered.
- `PR-001` keeps the live-run barrier test on a real isolated subprocess (eliminating cross-thread `os.environ` clobbering of `AW_EXECUTION_ROLE` while `driver_thread` runs).
- `PR-003` ensures all per-worker cached template directories register with `tests/support.py::register_process_tempdir` so no `/tmp` directories leak.

### Step R4

- Checked: correctness and concurrency safety (`PR-001` thread-safe subprocess retention on `test_live_run_questions_and_answer_with_barrier`; `PR-002` discharged-carrier transition for `48nes-neh55`; `PR-003` `register_process_tempdir` cleanup, lock-file filtering, and `addCleanup` teardown in new `setUp` methods), architecture and KISS (reuses `tests/support.py::clone_template_git_repo`, `run_cli_inproc`, `register_process_tempdir`, and Order 02's `inproc_pinned_cli`), anti-regression and domain invariants (preserves ANSI color/plain, stdin/EOF, `--agent` schema, host-pair `oc`/`agy` coverage, rollback, `run_suite_check` non-invocation, and correction-turn assertions), testing and verification (behavioral-only under P16, four post-commit `tools/mutation_probe.py` killed verdicts, `mypy`), right-sizing (5 E-items, 4 `scope_paths`), Mermaid `flowchart TD` alignment (`technical-writing.md` requirement 12), and `## Spec / documentation sync` (`N/A` verified).

### Step S5

- Checked: `## Open questions` (`No open questions`), `IPD-Q502` (zero disguised human preconditions), `## Deferred / out of scope (with reason)` (`48nes-neh55` and `17fej-puq13` valid while pending, with explicit execution-time `Carrier-Evidence` transition added for `48nes-neh55`), and Round 1 findings (`PR-001` through `PR-005`).
- All five findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, zero human decisions are needed (`questions: []` in the outcome JSON), and no open questions were autonomously resolved from evidence (`### Decisions` omitted).

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all five findings were fixed cleanly in place without introducing new ambiguities or questions, and `aw ipd lint --phase review-finalize --agent` plus `aw check citations` pass cleanly.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness & Concurrency Safety | `tests/test_runs_answer.py::test_live_run_questions_and_answer_with_barrier:766-927`; `tests/support.py::run_cli_inproc:721-806` | `E-01` treated keeping `test_live_run_questions_and_answer_with_barrier` on subprocesses as an optional example, overlooking that `driver_thread` runs `oc_runipd.run_queue` under `coordinator_role()` in a background thread while the main thread calls `_run_cli`, so `run_cli_inproc` would race on process-global `os.environ`, `os.chdir`, and `sys.std*`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Project conventions discovered`, `## Proposed changes` item 1, and `V-01` to require `test_live_run_questions_and_answer_with_barrier` to stay on a real subprocess helper (`_run_cli_subprocess`) while migrating single-threaded tests onto `run_cli_inproc`. Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability / Cross-Plan Carrier Lifecycle | `.aw/records/meta/30tep-pev34.jsonl` (`item_dependencies: executed:48nes-neh55`); `.aw/records/plans/README.md#Discharged carriers and the Carrier-Evidence remedy` | `30tep-pev34` declares both `item_dependencies: executed:48nes-neh55` and `- Carrier: 48nes-neh55`, guaranteeing a `pre-transition` discharged-carrier refusal at finalize unless swapped to `- Carrier-Evidence:` during execution. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added explicit execution-time instruction in `E-05`, `## Proposed changes` item 3, and `V-05` to replace `- Carrier: 48nes-neh55` with `- Carrier-Evidence: <executed path>` before finalization. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1 References / R4 Anti-Regression | `tests/test_backlog_production.py` (`TestBacklogProductionE07`..`E09`); `tests/test_spec_production.py` (`TestSpecProductionE08`, `TestSpecProductionUnitE10`); `tests/test_production_correction_turn.py` (`TestProductionCorrectionTurn`) | None of the target end-to-end classes currently define `setUp`, `TestSpecProductionUnitE10` already uses `cli.main` in-process, and `E-01`..`E-04` omitted `tests/support.py::register_process_tempdir` cleanup and lock-file ignore filtering for the four new per-worker cached templates. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`..`E-04` and `## Proposed changes` items 1 & 2 to require `register_process_tempdir` cleanup, lock-file filtering, new `setUp` methods with `addCleanup`, and exact `test_spec_production.py` class names. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / Re-derivation | Plan `E-01`..`E-04`, `V-01`..`V-04`; `.aw/system/workflows/plan-review/steps/r2-executability.md` | `V-01` through `V-04` used rigid "identical collected test counts" bars without execution-time re-derivation or explicit pinned behavioral requirements. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`..`E-04` and `V-01`..`V-04` to require zero removed tests (`after >= before`, re-derived at execution time) plus explicit pinned behaviors for each suite. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / R1 Citations | `aw check citations` (6 `[not-found]` hits at lines 12, 27, 29, 52, 80); `.aw/system/workflows/technical-writing/technical-writing.md` | Three `tests/support.py::inproc_pinned_cli` (proposed) citations lacked `(proposed)`, synthetic release "rel001" was formatted like an id6, bare external `E-07`/`E-10` labels parsed as same-plan leaves, and `ANSI`/`JSON` were unexpanded. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `(proposed)` to all `tests/support.py::inproc_pinned_cli` (proposed) citations, quoted synthetic release "rel001", named concrete test classes instead of bare `E-*` labels, and expanded `ANSI` and `JSON` on first use. Recommendation strength: strong. |
