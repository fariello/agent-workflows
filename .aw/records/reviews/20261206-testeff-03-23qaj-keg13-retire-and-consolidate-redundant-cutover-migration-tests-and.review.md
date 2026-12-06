---
subject: 23qaj-keg13
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/23qaj-keg13.jsonl; use `aw show 23qaj-keg13`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 23qaj-keg13

## Subject-Path

.aw/records/plans/pending/20261206-testeff-03-23qaj-keg13-retire-and-consolidate-redundant-cutover-migration-tests-and.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-06 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0), and `aw ipd lint --phase review-finalize --agent` caught `check.ipd-uncarried-obligation` on `## Deferred / out of scope (with reason)` (fixed in `PR-003`). Every tool contract (`tools/replay_coverage_diff.py`, `tools/mutation_probe.py`), all 30 cutover/migration files (28 of 30 marked `core`), `tools/migrations/` vs. `agent_workflows/migrations/`, all 41 sleep occurrences across the 5 sleep-heavy files, and Set `testeff` sibling dependencies (`67zox-yed93`, `49sem-geh94`, `80jiy-yox90`) were verified directly from repository evidence. All six findings (`PR-001`..`PR-006`) had `Low` overall remediation risk and were fixed in place. Zero human open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`, `## Open questions` | Unexpanded acronyms (`IPD`), ungrounded Set `testeff` siblings, unqualified helper references (`support.clone_template_git_repo`, `support.run_cli_inproc`), and omitted `core`-tier status of 28/30 files | Expands acronyms on first use, grounds orchestrator `67zox-yed93` and siblings `49sem-geh94` / `80jiy-yox90`, normalizes code citations to `path::Symbol`, and states `core`-tier reach explicitly | Technical writing standard Requirements 1, 2, 4, 5, 11 and `steps/p-proofread.md` Section 11.1 |
| `## Proposed changes (ordered, validatable)` | Prose-only description of the 3-way coverage classification and mutation-probe pipeline | Adds a Mermaid `flowchart TD` matching the E-01 -> E-02 -> E-03 dual-tree classification and mutation-probe workflow | Technical writing standard Requirement 12(b), 12(d), 12(e) |
| `E-01`..`E-04`, `## Project conventions discovered`, `## Findings`, `## Deferred / out of scope`, `V-01`..`V-04`, `## Approval and execution gate` | Relied on `tools/replay_coverage_diff.py` unmodified (which omits `tools/migrations/` and replays only deleted files from `<commit>^`), misstated sleep counts/nature across the 5 sleep files, omitted `- Carrier:` / `- Carrier-Declined:` subfields, omitted `tools/mutation_probe.py` CLI form and `tools/migrations/` target, and used unconditional `aw ipd finalize` gate wording | Requires dual-tree (`agent_workflows` + `tools/migrations`) and dual-tier (`core` + whole-suite) coverage classification before deletion, classifies sleep sites before surgical replacement, adds typed carrier subfields, pins dual-tree `mutation_probe.py` invocations, and restores the full compliant execution contract | Checks R1, R2, R3, R4, R5, R6, R7, and S5 (`PR-001`..`PR-006`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/23qaj-keg13.jsonl` (`plan_role: child`, `order: 3`, `set: testeff`, `item_dependencies: executed:49sem-geh94`, 8 `scope_paths` covering 35 test files), 4 E-items across 2 task groups, Set `testeff` orchestrator `67zox-yed93` and siblings `49sem-geh94` / `80jiy-yox90`, `tools/replay_coverage_diff.py`, `tools/mutation_probe.py`, `tools/migrations/`, `agent_workflows/migrations/`, all 30 cutover/migration test files, and all 5 sleep-heavy test files.
1. No: modifies test files only, consuming `49sem-geh94`'s helpers and feeding `80jiy-yox90`'s allowlist pruning and whole-Set timing measurement.
2. Yes: touches test suites guarding commit-helper, lifecycle-gate, slot-lock, and turn-bound safety invariants (`test_cutover_log_setter_selectors_runner_commits.py`, `test_cutover_log_lifecycle_and_hooks.py`, `test_ipd_lifecycle_cli.py`, `test_suite_slot_lock.py`, `test_turn_bounds.py`).
3. Yes: although structured as 4 E-items across 2 task groups, its `scope_paths` globs span 35 test files totaling over 31,000 lines across cutover/migration, locking, watchdog, turn bounds, lifecycle CLI, and notification suites.
4. Yes: `scope_paths` declares 8 entries (2 globs covering 29 files plus 6 literal paths = 35 files total).
5. Yes: retiring tests using a coverage tool that omits `tools/migrations/` or ignores core-vs-thorough tier separation would silently drop regression detection for external migration `0001` upgrades and core safety guards; replacing real-timeout physics waits carelessly can turn watchdog/lock tests vacuous or flaky.

AW-TIER: complex

### Step R1

- Checked: `tools/replay_coverage_diff.py` (`_make_rc_content:47-55`, `build_baseline:256-280`, `main:552-618`), `tools/mutation_probe.py` (`main:658-745`), `tools/migrations/` (14 Python modules), `agent_workflows/migrations/` (2 modules), all 30 cutover/migration test files (verified exact counts: 15 `test_cutover_*.py`, 14 `test_m0001_*.py`, 1 `test_legacy_finalize.py`, 25,876 lines total, 28 of 30 carrying `pytestmark = pytest.mark.core`, 14 importing `tools/migrations`), and every `sleep(` occurrence across the 5 sleep files (`test_suite_slot_lock.py`: 12, `test_stall_progress_agy.py`: 6, `test_turn_bounds.py`: 6, `test_ipd_lifecycle_cli.py`: 13 not 5, `test_notify_cli.py`: 4).
- Surfaced two major factual defects: `tools/replay_coverage_diff.py` hardcodes `source = agent_workflows` (excluding `tools/migrations/` completely!) and its `diff` command only replays already-deleted files from `<commit>^`; and most `time.sleep` occurrences in the 5 sleep files are killed `Popen` child-process dummies or already-injected `fake_sleep` doubles rather than blind wall-clock sleeps.

### Step R2

- Checked: `aw ipd lint --phase author --agent` (clean, exit 0), `aw ipd lint --phase review-finalize --agent` (caught `check.ipd-uncarried-obligation` on `## Deferred / out of scope` before repair, clean exit 0 after adding `- Carrier-Declined:` and `- Carrier: 80jiy-yox90`), E/V 1:1 bijection (`E-01`..`E-04` -> `V-01`..`V-04`), `scope_paths` glob matching for any newly created consolidated test files (`tests/test_cutover_*.py`, `tests/test_m0001_*.py`), `item_dependencies: executed:49sem-geh94`, concrete dual-tree `V-01`..`V-03` evidence, realistic sleep classification in `V-04`, and full compliant execution gate contract (`PR-005`).

### Step R3

- Checked: preservation of safety-guard test coverage across commit-helper, lifecycle-gate, slot-lock, and turn-bound tests (`E-01`/`E-02` require zero exclusive-line loss across BOTH `agent_workflows/` and `tools/migrations/` and preserve `core`-tier coverage; `E-04` explicitly preserves killed lock-holder subprocesses, `SIGTERM` handling, and real watchdog/turn-bound physics); no production security code or trust boundaries are weakened.

### Step R4

- Checked: correctness and anti-regression (preventing false-zero deletion of `test_m0001_*.py` tests by requiring `source = agent_workflows, tools/migrations` and `core`-tier reach checks; requiring mutation-probe `"killed"` proof across BOTH `agent_workflows/` and `tools/migrations/`; preserving `pytestmark = pytest.mark.core` on surviving core invariants), P16 / `GEMINI.md` Rule 6 behavioral testing, right-sizing/cohesion (4 focused E-items, 8 `scope_paths`), and `## Spec / documentation sync` truthfulness.

### Step R5

- Checked: all eight reviewer viewpoints (`QA/QC`, `Testing/regression`, `UI/UX`, `Architect`, `Software engineer`, `Power user`, `Novice`, `Stakeholder`) against `23qaj-keg13`.
- Key persona catches consolidated into `PR-001`..`PR-006`: QA/QC & Testing/regression (`PR-001` dual-tree `agent_workflows` + `tools/migrations` coverage and core-tier reach preventing silent deletion of migration `0001` guards; `PR-002` preserving real signal/watchdog/lock physics tests in `E-04`), Architect (`PR-001` reconciling `tools/replay_coverage_diff.py`'s post-deletion design with pre-deletion classification; `PR-004` naming consolidated files inside `scope_paths` globs), Software engineer (`PR-004` exact `tools/mutation_probe.py` CLI shape on both trees), Power user & Stakeholder (`OQ-01` external-repo migration `0001` compatibility preserved), Novice (`PR-006` acronym expansion, grounded sibling IDs, synchronized Mermaid flowchart).

### Step R6

- Checked: whether `23qaj-keg13` should be split further. `23qaj-keg13` is already a bounded child plan (Order 03 of 4) inside Set `testeff` (`67zox-yed93`), with 4 sequential/cohesive E-items (`E-01` classify -> `E-02` retire/consolidate -> `E-03` mutation proof; `E-04` surgical sleep cleanup) and 8 `scope_paths` entries. Because `E-04`'s verified sleep audit narrows edits to a small handful of genuinely replaceable fixed waits across the 5 files, splitting further would add Set-coordination overhead without meaningfully reducing cognitive load. Decision: keep as one cohesive child plan (no split recommended).

### Step R7

- Checked: cross-plan alignment across Set `testeff` (`67zox-yed93` orchestrator, `37vah-sat71` Order 01, `49sem-geh94` Order 02, `23qaj-keg13` Order 03, `80jiy-yox90` Order 04). Verified `item_dependencies: executed:49sem-geh94` matches orchestrator `67zox-yed93`, `E-02` consumes the exact `tests/support.py::clone_template_git_repo` and `tests/support.py::run_cli_inproc` exports hardened in `49sem-geh94`, `## Deferred / out of scope` carries `- Carrier: 80jiy-yox90` matching Order 04's `item_dependencies: executed:23qaj-keg13, executed:37vah-sat71, executed:49sem-geh94`, and zero `scope_paths` overlap exists across the four child plans.

### Step S5

- Checked: pre-existing `OQ-01` (`Blocking: no`, `Status: resolved`, updated rationale to cover both `agent_workflows/migrations/` and `tools/migrations/`), all findings (`PR-001`..`PR-006`, all fixed in place with Low overall remediation risk), durable carrier subfields on `## Deferred / out of scope`, and reviewer judgment calls recorded in `### Decisions` (`D-1`..`D-2`, all `Reversible: yes`).

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | R1 References / R4 Correctness & Anti-regression | `tools/replay_coverage_diff.py::_make_rc_content:47-55`; `tools/replay_coverage_diff.py::main:590-597`; `tools/migrations/` (14 modules); `tests/test_m0001_*.py` (14 files importing `tools/migrations`, 13/14 marked `core`); `tests/test_cutover_*.py` (15/15 marked `core`); plan `E-01`, `E-02`, `V-01` | `E-01` instructed running `tools/replay_coverage_diff.py` across the 30 live files. However, `tools/replay_coverage_diff.py` hardcodes `source = agent_workflows` (completely excluding `tools/migrations/`, causing false zero-exclusive-reach readings for all 14 `test_m0001_*.py` files!), its `diff` subcommand only replays already-deleted files from `<commit>^`, and the plan omitted that 28 of 30 files are marked `core` (requiring core-tier reach preservation alongside whole-suite reach). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `E-01`, `E-02`, `Project conventions`, `## Goal`, and `V-01`/`V-02` to require live `coverage` (`dynamic_context = test_function`, `parallel = true`, `patch = subprocess`) over BOTH `source = agent_workflows, tools/migrations`, tracking both whole-suite and `core`-tier exclusive reach before retiring or consolidating any test (recommendation strength: very strong). |
| PR-002 | HIGH | IN-SCOPE | R1 References / R4 Correctness | `tests/test_suite_slot_lock.py` (12 calls); `tests/test_stall_progress_agy.py` (6 calls); `tests/test_turn_bounds.py` (6 calls); `tests/test_ipd_lifecycle_cli.py` (13 sleep references, not 5); `tests/test_notify_cli.py` (4 calls); plan `E-04`, `F-05`, `V-04` | `E-04` miscounted `tests/test_ipd_lifecycle_cli.py` (13 sleep references, not 5) and treated all 33 sites as removable wall-clock waits, whereas static inspection shows most occurrences are killed child-process dummies (`Popen(... time.sleep(10|60))`), already-injected `fake_sleep` doubles, or real timeout/lock physics checks. Demanding lower raw `time.sleep` counts risks weakening physics tests or failing `V-04` on child-process strings. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04`, `F-05`, Proposed change 4, and `V-04` to classify every sleep into killed child-process dummies, injected mocks, real timeout/lock physics, vs. replaceable fixed waits, directing surgical replacement of only the replaceable category and measuring fixed non-contract waits removed/shortened plus wall-clock timings (recommendation strength: very strong). |
| PR-003 | HIGH | IN-SCOPE | R2 Executability / Structural Conformance | `aw ipd lint --phase review-finalize --agent` (`check.ipd-uncarried-obligation`); plan `## Deferred / out of scope (with reason)`; sibling `80jiy-yox90` | `## Deferred / out of scope (with reason)` listed two bullets with no indented `- Carrier:` / `- Carrier-Declined:` subfields, causing `aw ipd lint --phase review-finalize` to fail with exit 1 (`check.ipd-uncarried-obligation`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `- Carrier-Declined:` for retaining `tools/migrations/` and `agent_workflows/migrations/` production code and `- Carrier: 80jiy-yox90` for `tests/slow_allowlist.txt` pruning / whole-Set verification, verified clean (exit 0) under `aw ipd lint --phase review-finalize --agent` (recommendation strength: very strong). |
| PR-004 | MEDIUM | UNDER-SCOPE | R2 Executability / R4 Testing | `tools/mutation_probe.py::main:658-745`; `.aw/records/meta/23qaj-keg13.jsonl` (`scope_paths` globs); plan `E-02`, `E-03`, `V-02`, `V-03` | `E-03` / `V-03` omitted the exact `tools/mutation_probe.py` CLI invocation and did not require probing BOTH an `agent_workflows/` target and a `tools/migrations/` target; `E-02` did not note that any new consolidated test file must match the declared `tests/test_cutover_*.py` / `tests/test_m0001_*.py` `scope_paths` globs; and `V-02` omitted `mypy` and bare `python3 -m pytest` checks. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Pinned the exact `tools/mutation_probe.py` CLI syntax and dual-tree targets (`agent_workflows/` + `tools/migrations/`) in `E-03`/`V-03`, required consolidated filenames to match `scope_paths` globs and preserve `pytestmark = pytest.mark.core` in `E-02`, and added bare `pytest` + `mypy` verification to `V-02` (recommendation strength: strong). |
| PR-005 | MEDIUM | UNDER-SCOPE | R2 Executability / Gate Contract | Plan `## Approval and execution gate`; `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`; `.aw/system/workflows/plan-review/steps/r2-executability.md:59-67` | Gate unconditionally instructed `aw ipd finalize` (violating conditional runner/executor ownership under `AW_EXECUTION_ROLE=worker`) and omitted scope-fence `--scope-reason`/`--scope-ack`, hard-MUST paste-output honesty, resolved-OQ, and never-push clauses. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the gate footer with the complete compliant execution contract matching repository rules (recommendation strength: very strong). |
| PR-006 | LOW | IN-SCOPE | Check P Technical Writing, Citations & Diagram | Plan `## Goal`, `E-01`..`E-04`, `## Findings`, `## Proposed changes`, `## Deferred / out of scope`; `.aw/system/workflows/technical-writing/technical-writing.md` Reqs 1, 2, 4, 5, 11, 12; `steps/p-proofread.md` Section 11.1 | Unexpanded acronyms (`IPD`), ungrounded Set `testeff` sibling IDs, unqualified helper references (`support.clone_template_git_repo`, `support.run_cli_inproc`), and no Mermaid flowchart illustrating the 3-way coverage classification and mutation-probe pipeline. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded acronyms on first use, grounded siblings (`67zox-yed93`, `49sem-geh94`, `80jiy-yox90`), normalized citations to `path::Symbol`, and added the synchronized Mermaid `flowchart TD` (recommendation strength: strong). |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `E-01` compute pre-retirement exclusive coverage across the 30 live files when `tools/replay_coverage_diff.py` traces only `agent_workflows` and replays only deleted files from `<commit>^`? | Require live `coverage` with `dynamic_context = test_function`, `parallel = true`, `patch = subprocess`, and `source = agent_workflows, tools/migrations`, tracking both whole-suite and `core`-tier exclusive reach per file before deleting any test. | Modifying `tools/replay_coverage_diff.py` inside this plan (out of `scope_paths`) or running `replay_coverage_diff.py` unmodified (false zero-reach readings on `tools/migrations/`, risking silent deletion of migration `0001` tests). | `tools/replay_coverage_diff.py::_make_rc_content:47-55`; `tools/replay_coverage_diff.py::main:590-597`; 14 `tests/test_m0001_*.py` files importing `tools/migrations/`. | yes |
| D-2 | Should `23qaj-keg13` be split into separate child plans for the cutover/migration cluster (`E-01`..`E-03`) and sleep cleanup (`E-04`) under Check R6? | Keep as a single cohesive child plan (Order 03 of Set `testeff`) because `E-04`'s verified sleep audit narrows edits to a small set of genuinely replaceable fixed waits across the 5 files, leaving 4 focused E-items and 8 `scope_paths`. | Splitting into two child plans (adds Set-orchestrator and Order 04 dependency churn for a small surgical cleanup in `E-04`). | Static sleep audit of all 5 files (`test_suite_slot_lock.py`, `test_stall_progress_agy.py`, `test_turn_bounds.py`, `test_ipd_lifecycle_cli.py`, `test_notify_cli.py`); `67zox-yed93` child table; `IPD-Z603`. | yes |
