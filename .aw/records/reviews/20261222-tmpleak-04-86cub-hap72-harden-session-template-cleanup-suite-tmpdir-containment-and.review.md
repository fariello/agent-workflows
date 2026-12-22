---
subject: 86cub-hap72
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/86cub-hap72.jsonl; use `aw show 86cub-hap72`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 86cub-hap72

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-02`, `## Proposed changes` item 2, `V-02` | Wrapped only the three primary execution branches in `suite_tmp`, leaving `_confirm_failing_node_ids` outside the context | Required `suite_tmp` (`with tempfile.TemporaryDirectory(...)`) to span both the primary branches and `_confirm_failing_node_ids` | Prevents `child_env["TMPDIR"]` from pointing to a deleted directory during failure confirmation re-runs (`PR-001`) |
| `E-01`, `E-03` (1), `## Proposed changes` items 1 & 3, `V-01` | Registered `_AW_TEST_SANDBOX` via `tests/support.py` from `conftest.py` and called `cleanup_process_tempdirs()` in-process in `E-03` (1) | Kept `_AW_TEST_SANDBOX` teardown directly in `conftest.py` (`pytest_unconfigure`, before `os.execv`, and `_atexit.register`), drained `tests.support.cleanup_process_tempdirs()` only when `"tests.support"` is in `sys.modules`, and moved `E-03` (1) template cleanup verification into an isolated subprocess | Prevents eager `tests.support`/`record_builder` import during `conftest.py` load and prevents deleting `_AW_TEST_SANDBOX`/`CONFORMING_ORCHESTRATOR` under sibling tests in the same xdist worker (`PR-002`) |
| `E-03` (3), `## Proposed changes` item 3, `V-03` | Ran all four representative modules (53 tests) in one subprocess test with no `@pytest.mark.core` marker or `pinscan` check | Narrowed `E-03` (3) to one targeted repaired test per representative module (4 node IDs), added `@pytest.mark.core` (<2.0 s per test), and required `0 unlisted slow tests` plus `python3 -m tests.tools.pinscan --json` (0 candidates) in `V-03` | Avoids >2.0 s unlisted slow-test failure (`tests/slow_allowlist.txt` not in scope), runs guards in core tier, and verifies zero code-pinning (`PR-003`) |
| `E-04`, `E-05`, `V-04`, `V-05`, `## Approval and execution gate` | Omitted discharged-carrier update guidance for `- Carrier: 66jop-cek67` and omitted exact `TMPDIR` / `--basetemp` / `ls -A` command pattern | Added execution-time instruction to swap `- Carrier: 66jop-cek67` to `- Carrier-Evidence:` once `66jop-cek67` executes before pre-transition, added exact `TMPDIR=... python3 -m pytest --basetemp=...` + `ls -A` pattern, and noted `@pytest.mark.livecorpus` skip behavior | Prevents pre-transition refusal on discharged sibling carrier and aligns validation command shape with Orders 01-03 (`PR-004`) |
| `## Goal`, `## Validation and cross-check` | Used undefined `TMPDIR` in Goal and unspaced hyphens `-as distinct from ... by construction-` | Defined `TMPDIR` on first use in Goal and used parentheses `(as distinct from ... by construction)` | Technical writing standard clarity (`PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. No. Internal test-harness cleanup registry (`tests/support.py`, `conftest.py`) and per-invocation `TMPDIR` containment in `agent_workflows/suite_cache.py::run_full_suite` alter no spec, CLI option, output schema, or config key.
2. No (none of `quickpipe.excluded_paths` are touched, though `conftest.py` owns the test home sandbox and `agent_workflows/suite_cache.py` runs merge-gate suites).
3. Yes. Five E-items across 2 task groups touching 7 files (`conftest.py`, 4 test support modules, `agent_workflows/suite_cache.py`, and 1 new regression suite), serving as the integrating Order 04 child of the 4-child Set `tmpleak` (`10fet-voq47`).
4. Yes. `.aw/records/meta/86cub-hap72.jsonl` declares all 7 `scope_paths` and `item_dependencies: executed:66jop-cek67, executed:70ris-cok76, executed:72wes-fib69`.
5. Yes. An import-order bug in `conftest.py`, mid-session deletion of `_AW_TEST_SANDBOX`/`CONFORMING_ORCHESTRATOR` in an xdist worker, or deleting `suite_tmp` before `_confirm_failing_node_ids` runs in `suite_cache.py` would break core test runs and merge-gate failure confirmation.
- Selected tier: `complex` (questions 3 and 5 are "yes" and Order 04 integrates a 4-child Set requiring `R7` cross-plan verification; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on the plan (0 unresolved across 44 checked), `.aw/records/meta/86cub-hap72.jsonl`, backlog `.aw/records/backlog/graduated/20261222-tmpleak-01-40puz-wod72-tests-leak-tmp-inodes-mkdtemp.backlog.md`, orchestrator `.aw/records/plans/pending/20261222-tmpleak-00-10fet-voq47-coordinate-set-tmpleak-to-eliminate-pytest-tmp-inode-leaks.ipd.md`, sibling review records for `66jop-cek67`, `72wes-fib69`, and `70ris-cok76`, `agent_workflows/suite_cache.py` (`build_suite_child_env`, `_confirm_failing_node_ids`, `run_full_suite` lines 1465-1700), `conftest.py` (`pytest_sessionfinish` lines 215-275, `_AW_TEST_SANDBOX` and `_restore_home_sandbox` lines 480-545, `_ensure_xdist_then_reexec` lines 897-976), `tests/support.py` (`_conforming_orchestrator_path` lines 25-58, `_get_init_repo_template` lines 320-355, `_get_template_git_repo` lines 412-455), `tests/repo_template.py` (`get_template_repo`, `get_installed_template_repo`, `_get_installed_world_template`), `tests/conformance_matrix.py` (`get_seeded_project_template`, `get_installed_project_template`), `tests/record_builder.py` (`_get_dry_run_context`), `tests/test_suite_cache.py` (lines 1-120 confirming `atexit` cleanup on `aw-suite-fixture-tpl-*`), `tests/test_ipd_lint.py:49` and `tests/test_ipd_schema.py:48` (`CONFORMING_ORCHESTRATOR` imports), markers across all 21 Order 01-03 test modules plus `tests/test_suite_cache.py`, `python3 -m pytest --co -q` on the 4 representative modules (53 tests total), and `aw attention --check` (4122 items, 0 violations, exit 0).
- Confirmed all 10 process-cached template directories exist exactly as named, and caught `_confirm_failing_node_ids` lifetime bug (`PR-001`), `conftest.py` eager-import + xdist-worker poisoning (`PR-002`), 53-test subprocess slow-test risk (`PR-003`), and discharged sibling carrier at finalize (`PR-004`).

### Step R2

- Checked: `E-01`..`E-05` to `V-01`..`V-05` 1:1 bijection, `scope_paths` (7 files, zero overlap with Orders 01-03), `blocks_release: next`, `from_backlog: 40puz-wod72`, `item_dependencies: executed:66jop-cek67, executed:70ris-cok76, executed:72wes-fib69`, `aw ipd lint --phase author --verbose --agent` (clean, exit 0, 0 findings), `IPD-Q502` (no disguised human preconditions), live-artifact re-derivation convention, runtime-demonstration reachability, and execution contract in `## Approval and execution gate` (all five required elements present and conformant).
- Repaired `PR-001` (`_confirm_failing_node_ids` inside `suite_tmp`), `PR-002` (lazy `tests.support` drain + subprocess isolation in `E-03` (1)), `PR-003` (fast targeted 4-test subprocess + `@pytest.mark.core` + `pinscan`), and `PR-004` (discharged-carrier update step in `E-05`/`V-05` + concrete `TMPDIR`/`--basetemp`/`ls -A` commands).

### Step R3

- Checked: full security and privacy rubric across `conftest.py`, `tests/support.py`, `agent_workflows/suite_cache.py`, and `tests/test_tmp_inode_cleanup.py`.
- `tempfile.TemporaryDirectory(prefix="aw-st-", dir=caller_tmpdir)` creates a `0o700` per-invocation temp directory with no predictable path or symlink race, preserving `AW_PROJECT_CEILING` and caller-supplied `TMPDIR`. In `run_id is not None`, temporary `os.environ` updates for `TMPDIR` (and `TEMP`/`TMP` on Windows) are restored in `finally`, matching the existing pattern for `PYTEST_ADDOPTS`/`PYTHONPATH`. `conftest.py` continues isolating `AW_HOME`/`XDG_CONFIG_HOME`/`XDG_DATA_HOME`/`AW_SUITE_LOCK_DIR` before any `agent_workflows` module loads (preserved by `PR-002`). `E-04` verifies zero local leaks via `aw sanitize --agent`.

### Step R4

- Checked: correctness and data integrity (`suite_tmp` now wraps both primary subprocess execution and `_confirm_failing_node_ids`; `conftest.py` removes `_AW_TEST_SANDBOX` directly in `pytest_unconfigure`, before `os.execv`, and via `_atexit.register`, while draining `tests.support` only when loaded), architecture and KISS (minimal registry in `tests/support.py`, zero new dependencies, clean reuse of `tempfile.TemporaryDirectory`), anti-regression and domain invariants (preserves `CONFORMING_ORCHESTRATOR` and `_AW_TEST_SANDBOX` integrity for sibling tests in xdist workers, preserves `AW_PROJECT_CEILING` and short `aw-st-*` prefix for Unix socket limits, keeps `atexit` backstop for `python3 -m unittest`), testing and verification (fast `@pytest.mark.core` behavioral tests <2.0 s each, 0 `pinscan` candidates, plus full 23-module isolated-`TMPDIR` zero-leak sweep on combined HEAD), right-sizing (5 focused E-items, 7 scope paths, well within `IPD-Z603` guidance), Mermaid `flowchart TD` alignment with normative prose (`technical-writing.md` requirement 12), `## Deferred / out of scope (with reason)` (both rows carry valid carrier/declined entries), and `## Spec / documentation sync` (`N/A` verified).

### Step R5

- Checked: evaluated through all eight reviewer personas (`.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`).
- QA / QC & Testing: caught `_confirm_failing_node_ids` deleted-`TMPDIR` crash (`PR-001`), in-process `cleanup_process_tempdirs()` xdist-worker poisoning (`PR-002`), 53-test subprocess slow-test failure (`PR-003`), and missing `pinscan` check (`PR-003`).
- Architect & Software engineer: prevented `conftest.py` top-level import of `tests.support` (which eagerly triggers `RecordBuilder` / `artifact_meta`), verified all 10 template caches and `tests/test_suite_cache.py` `atexit` cleanup, and caught the `pre-transition` discharged-carrier refusal (`PR-004`).
- Power user, Novice, UI / UX & Stakeholder: eliminates `/tmp` inode exhaustion during long unattended runner sessions (`40puz-wod72`) with zero behavioral regression to bare `pytest` or `unittest`.

### Step R6

- Checked: plan size (5 E-items, 2 task groups, 7 `scope_paths`, 0 `IPD-Z603` advisories) and single cohesive objective (Order 04 integration/hardening child of Set `tmpleak`).
- Split-Recommended: no
- Rationale: Already right-sized as Order 04 of Set `tmpleak` (5 E-items, 7 scope paths), with every E-item scoped to one cohesive concern.

### Step R7

- Checked: consistency with orchestrator `10fet-voq47` (Order 00) and reviewed sibling children `66jop-cek67` (Order 01, 7 test files), `72wes-fib69` (Order 02, 8 test files), and `70ris-cok76` (Order 03, 6 test files; total 21 repaired test files).
- Verified strictly disjoint `scope_paths` across all four children, exact dependency declaration (`executed:66jop-cek67, executed:70ris-cok76, executed:72wes-fib69`), consistent deferral of per-module `atexit`-cleaned template helpers (matching `70ris-cok76` review `D-1`), consistent isolated-`TMPDIR` + `--basetemp` + `ls -A` validation pattern (aligned via `PR-004`), and explicit handling of the discharged `- Carrier: 66jop-cek67` transition to `- Carrier-Evidence:` once Order 01 executes (`PR-004`).

### Step S5

- Checked: `## Open questions` (`No open questions`), `IPD-Q502` (zero disguised human preconditions), `## Deferred / out of scope (with reason)` (`Carrier: 66jop-cek67` valid while pending, with explicit execution-time update to `Carrier-Evidence:` in `E-05`; second row `Carrier-Declined` verified), and Round 1 findings (`PR-001` through `PR-005`).
- All five findings had `Overall: Low` remediation risk and were fixed in place. Zero findings remain `OPEN` or `DEFERRED`, and zero human decisions are required (`questions: []` in the outcome JSON). One reversible review-time decision resolved from repository evidence is recorded in `### Decisions`.

### Step S6

- Checked: No `E-*` or `V-*` items were added or removed, `scope_paths` and `item_dependencies` did not change, all five findings were fixed cleanly in place with no new questions or ambiguities, and `aw ipd lint --phase review-finalize --agent` plus `aw check citations` pass cleanly.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R4 Correctness / R2 Executability | `agent_workflows/suite_cache.py::run_full_suite:1679-1686` (`_confirm_failing_node_ids`) | `E-02` wrapped only the three primary execution branches in `suite_tmp`, omitting `_confirm_failing_node_ids(..., env=child_env)` so a failing suite's confirming re-run would receive a deleted `TMPDIR`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `## Proposed changes` item 2, and `V-02` to require `suite_tmp` to span both the three primary branches and `_confirm_failing_node_ids`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 Anti-Regression / Test Isolation | `conftest.py:482-495,976`; `tests/support.py:58` (`CONFORMING_ORCHESTRATOR`); `tests/test_ipd_lint.py:49`; `tests/test_ipd_schema.py:48` | Importing `tests.support` from `conftest.py` would eagerly run `_conforming_orchestrator_path()` / `RecordBuilder` at `conftest.py` load time, and calling `cleanup_process_tempdirs()` in-process in `E-03` (1) would delete `_AW_TEST_SANDBOX` and `CONFORMING_ORCHESTRATOR` under sibling tests in the same xdist worker. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Kept `_AW_TEST_SANDBOX` teardown directly in `conftest.py`, drained `tests.support.cleanup_process_tempdirs()` in `pytest_unconfigure` only when `"tests.support"` is in `sys.modules`, and moved `E-03` (1) real-template cleanup verification into an isolated subprocess. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability / R4 Testing | `python3 -m pytest --co -q` on 4 representative modules (53 tests); `conftest.py:343` (2.0 s slow-test report); `conftest.py::pytest_collection_modifyitems` | Running all 53 tests of the 4 representative modules in one subprocess test in `E-03` (3) risks exceeding 2.0 s (`tests/slow_allowlist.txt` not in scope), leaving `tests/test_tmp_inode_cleanup.py` unmarked excludes it from bare core-tier runs, and `V-03` lacked a `pinscan` check. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Narrowed `E-03` (3) to one targeted repaired test per representative module (4 node IDs), marked `tests/test_tmp_inode_cleanup.py` tests `@pytest.mark.core` (<2.0 s each), and required `0 unlisted slow tests` plus `python3 -m tests.tools.pinscan --json` (0 candidates) in `V-03`. Recommendation strength: strong. |
| PR-004 | MEDIUM | IN-SCOPE | R2 Executability / R7 Cross-Plan | `.aw/records/plans/README.md#Discharged carriers and the Carrier-Evidence remedy`; `.aw/records/meta/86cub-hap72.jsonl` (`item_dependencies`); sibling reviews `66jop-cek67`, `70ris-cok76` | `- Carrier: 66jop-cek67` will trigger a `pre-transition` refusal once prerequisite `66jop-cek67` executes before Order 04 runs, and `E-04` / `V-04` omitted the concrete `TMPDIR=... python3 -m pytest --basetemp=...` + `ls -A` command shape and `@pytest.mark.livecorpus` skip note. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added execution-time instruction in `E-05`, `V-05`, and `## Approval and execution gate` to swap `- Carrier: 66jop-cek67` to `- Carrier-Evidence:` once `66jop-cek67` executes, and added exact `TMPDIR`/`--basetemp`/`ls -A` command shape plus livecorpus note to `E-04`/`V-04`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P Technical Writing | Plan `## Goal` and `## Validation and cross-check` | `TMPDIR` was undefined on first mention in `## Goal`, and `## Validation and cross-check` used unspaced hyphens `-as distinct from ... by construction-`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Defined `TMPDIR` on first mention in `## Goal` and replaced unspaced hyphens with parentheses. Recommendation strength: medium. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | How should `E-03` (3) exercise representative repaired modules from Orders 01 through 03 without triggering >2.0 s unlisted slow-test failures (`tests/slow_allowlist.txt` not in `scope_paths`)? | Run one targeted repaired test node ID from each of the 4 representative modules (4 tests total) inside one isolated-`TMPDIR` subprocess test marked `@pytest.mark.core`, leaving full 21-module execution to `E-04`. | Running all 53 tests of the 4 modules and marking the test `@pytest.mark.slow` (rejected because it would require widening `scope_paths` to `tests/slow_allowlist.txt` and would remove the test from routine core-tier runs). | `python3 -m pytest --co -q` on the 4 representative modules (53 tests), `conftest.py:343` (2.0 s threshold), and `.aw/records/meta/86cub-hap72.jsonl` `scope_paths` | yes |
