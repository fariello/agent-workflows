---
subject: 15ved-bug88
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/15ved-bug88.jsonl; use aw show 15ved-bug88; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 15ved-bug88

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 63 checks. All three findings (`PR-001` through `PR-003`) were fixed in place with zero remaining open questions and no `scope_paths` or `E-*`/`V-*` count changes.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `E-01` items 2 and 3(d), `E-02` item 3, `## Proposed changes` item 1 | Described `detect_host_capabilities` wrapper without specifying its full keyword signature, uncached override pass-through, or captured original reference; omitted `env=support.clean_git_env()` on template commit and cache-reset callback on `_make_fake_agent_script` | Referenced the `tests/test_oc_runipd.py::_cached_detect_host_capabilities` signature/override/captured-original pattern, specified `env=support.clean_git_env()` for `_create_test_repo` template commit, and required a cache-reset callback on `_make_fake_agent_script` | Technical writing Requirements 4, 5, and `PR-001` |
| `E-02` items 4-5, `## Proposed changes` item 2 | Referenced `test_e11` generically without naming its second `start` command (`cmd2`) and second fixture (`bkl014`) or `dirs_exist_ok=True` on `shutil.copytree` | Made both `cmd`/`cmd2` `"--quiet"` additions, both `bkl013`/`bkl014` seed clones, and `dirs_exist_ok=True` explicit | Technical writing Requirements 5, 6, and `PR-002` |
| `E-01` item 1, `E-02` item 1, `E-03`, `## Proposed changes` diagram and item 3, `## Required tests / validation`, `V-01`, `V-02` | Omitted `--durations=0` and `>= 0.5s` call-duration totals and committed before running `mypy` and `pytest` | Added `--durations=0` and `>= 0.5s` call-duration recording across both files and reordered `E-03` to verify `mypy` and test suites before `aw commit` and post-commit mutation probes | Technical writing Requirements 3, 6, 12(d)-(e), and `PR-003` |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: `scope_paths` contains only two test files (`tests/test_question_parking.py` and `tests/test_production_fix_it.py`) and zero production modules or specifications.
2. Indirectly: modifies regression suites that guard non-terminal question parking, review sweep-lane parking/refusal, and production fix-it lane preservation/retry behavior across `oc` and `agy`.
3. Moderate: 3 E-items in 3 task groups across 2 test suites, Order 05 of 7-child Set `testeff6` (`61juv-poc94`).
4. Yes: `scope_paths` explicitly declares both modified test files and is strictly disjoint from all parallel siblings in Set `testeff6`.
5. Yes: an incomplete `detect_host_capabilities` wrapper signature or recursive patch would fail preflight capability checks, and cross-host seed sharing would break isolation if any committed fixture embedded `host_label` (verified false across all 13 `TestProductionFixIt` methods).

AW-TIER: complex

### Step R1

- Checked: `aw check citations` on `15ved-bug88` (0 unresolved across 63 citations), `tests/test_question_parking.py` (`_create_test_repo`, `_create_plan_file`, `_make_fake_agent_script`, `TestStatusVocabulary`, and all 6 runner tests verifying `"output_mode": "quiet"` and no mutation of `fake_bin`), `tests/test_production_fix_it.py` (`_get_production_fix_it_base_template`, `_make_test_repo`, `TestProductionFixIt.setUp`, all 12 `test_e10_*` methods and `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` verifying zero `host_label` references in committed repo setup and zero `buf.getvalue()` statusline assertions), `tests/test_production_correction_turn.py::_patch_host_agent`, `tests/test_oc_runipd.py::_cached_detect_host_capabilities`, `agent_workflows/host_sandbox_profile.py::detect_host_capabilities` and `HostSandboxCapabilities.from_dict`, `agent_workflows/runners/oc.py::observe_opencode_policy` and `detect_host_capabilities`, `agent_workflows/runner_shared.py::run_queue_core` and `execute_item_core`, backlog `24hat-yih93`, orchestrator `61juv-poc94`, and sibling `50kiw-pah77`.
- Verified `detect_host_capabilities` accepts keyword arguments `(kiro_registry, kiro_version_runner, now)`; verified `test_e11` builds two independent repos (`bkl013` and `bkl014`) and two `"start"` commands (`cmd` and `cmd2`); verified all 13 `TestProductionFixIt` committed repo setups are host-independent.

### Step R2

- Checked: `E-01`..`E-03` and `V-01`..`V-03` 1:1 bijection, `scope_paths`, `item_dependencies` (`none`), `## Approval and execution gate` (execution contract, non-stopping scope fence, conditional runner/executor `aw ipd finalize`), `## Deferred / out of scope` carrier (`50kiw-pah77`, live pending plan), mutation probe targets (`agent_workflows/runner_shared.py::run_queue_core --op raise` and `agent_workflows/runner_shared.py::execute_item_core --op raise`), and runtime-demonstration reachability.
- Fixed wrapper signature/override/env details (`PR-001`), clarified `test_e11` dual seeds/commands and `dirs_exist_ok=True` (`PR-002`), added `--durations=0`, and reordered `E-03` to verify before committing (`PR-003`).

### Step R3

- Checked: test isolation and safety boundaries across `tests/test_question_parking.py` and `tests/test_production_fix_it.py`.
- Confirmed neither suite asserts OS sandbox probing or `observe_opencode_policy` behavior, confirmed worker-cached `HostSandboxCapabilities` returns fresh copies via `from_dict(cached.to_dict())` without mutating shared state, confirmed `fake_agent` reads all configuration from per-test `os.environ` without mutating its executable directory, and confirmed `env=support.clean_git_env()` prevents ambient `GIT_DIR` leakage during template creation.

### Step R4

- Checked: correctness, test isolation, reuse of `tests/support.py::clone_template_git_repo` / `register_process_tempdir` / `inproc_pinned_cli` / `clean_git_env` and the `tests/test_oc_runipd.py::_cached_detect_host_capabilities` pattern, anti-regression preservation (zero deleted tests, subtests, or assertions), KISS, right-sizing (3 focused E-items across 2 test files), and `## Spec / documentation sync` truthfulness (confirmed test-only changes).

### Step R5

- Checked: all eight reviewer personas against `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas` (QA/QC, testing/regression, UI/UX, architect, software engineer, power user, novice, stakeholder).
- Confirmed every parking, queue-continuation, sweep-lane isolation, fix-it retry, lane-preservation, and report assertion remains intact with post-commit `tools/mutation_probe.py` killed verdicts.

### Step R6

- Checked: conceptual density and decomposition across `E-01`..`E-03` and 2 `scope_paths`.
- Split-Recommended: no
- Rationale: `E-01` (`tests/test_question_parking.py`), `E-02` (`tests/test_production_fix_it.py`), and `E-03` (verify, commit, and mutation probes) each focus on one file/concern and share identical capability-caching and fixture-isolation mechanics.

### Step R7

- Checked: orchestrator `61juv-poc94` and sibling plans `68saj-yaw69`, `67cif-cos34`, `79gan-fok54`, `80zub-qub21`, `41nuc-cuk50`, and `50kiw-pah77` via `.aw/records/meta/*.jsonl`.
- Confirmed strictly disjoint `scope_paths` across parallel Orders 01 through 06, confirmed Order 07 (`50kiw-pah77`) depends on `executed:15ved-bug88` and owns `tests/slow_allowlist.txt` pruning (`Carrier: 50kiw-pah77`), and confirmed `blocks_release: next` and `from_backlog: 24hat-yih93` match Set `testeff6` conventions.

### Step S5

- Checked: open-question three-way sort under `.aw/system/workflows/askme/askme.md` and disguised prose preconditions (`IPD-Q502`).
- All three findings have Low overall remediation risk and deterministic codebase-grounded fixes; zero blocking or non-blocking human decisions remain.

### Pass 2

- Checked: re-read revised `.aw/records/plans/pending/20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md` end-to-end after applying `PR-001` through `PR-003` fixes.
- Confirmed `E-01`..`E-03`, `## Proposed changes` (including Mermaid diagram), `## Required tests / validation`, and `V-01`..`V-03` are mutually consistent, all checkboxes remain unchecked with `pending` states, `aw ipd lint --phase review-finalize --agent` passes cleanly, and `aw check citations` passes with 0 unresolved citations.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R2.G/R4.A Capability Wrapper Signature & Clean Git Env | `.aw/records/plans/pending/20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md:26-31,42`, `agent_workflows/host_sandbox_profile.py::detect_host_capabilities`, `tests/test_oc_runipd.py::_cached_detect_host_capabilities` | `E-01` step 3(d) and `E-02` step 3 omitted the full `(host, platform_name=None, *, kiro_registry=None, kiro_version_runner=None, now=None)` signature, uncached override pass-through, and captured unwrapped original reference (risking `TypeError` or recursive calls); `E-01` step 2 also omitted `env=support.clean_git_env()` on the cached base template commit and a cache-reset callback on `_make_fake_agent_script`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` steps 2 and 3(d), `E-02` step 3, and `## Proposed changes` item 1 to match `tests/test_oc_runipd.py::_cached_detect_host_capabilities`, pass `env=support.clean_git_env()` for the base template commit, and attach a cache-reset callback to `_make_fake_agent_script`'s `register_process_tempdir`. Recommendation strength: strong. |
| PR-002 | LOW | IN-SCOPE | R2.G/R4.A Dual Fixtures and Commands in `test_e11` | `.aw/records/plans/pending/20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md:43-44`, `tests/test_production_fix_it.py::TestProductionFixIt.test_e11_reclaimed_lane_not_in_report_preserved_lane_is` | `test_e11_reclaimed_lane_not_in_report_preserved_lane_is` runs two `"start"` commands (`cmd` and `cmd2`) against two separate committed repos (`bkl013` and `bkl014`) inside `_HOSTS`, and cloning into `TemporaryDirectory()` requires `dirs_exist_ok=True`; `E-02` steps 4-5 did not make both fixtures/commands or `dirs_exist_ok=True` explicit. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` steps 4-5 and `## Proposed changes` item 2 to cover both `cmd`/`cmd2` `"--quiet"` additions, both `bkl013`/`bkl014` seed clones, and `dirs_exist_ok=True`. Recommendation strength: medium. |
| PR-003 | MEDIUM | IN-SCOPE | R2.G/R4.E Timing Reproducibility & Commit Order | `.aw/records/plans/pending/20261229-testeff6-05-15ved-bug88-optimize-test-question-parking-and-test-production-fix-it-po.ipd.md:25,40,51,126-132`, `.aw/records/backlog/graduated/20261227-testeff5-01-24hat-yih93-wave6-thorough-suite-speedup.backlog.md` | `E-01` step 1, `E-02` step 1, `E-03`, `V-01`, and `V-02` omitted `--durations=0` and the `>= 0.5s` call-duration metric tracked by `24hat-yih93` and Order 07 (`50kiw-pah77`), and `E-03` committed edits before running `mypy` and `pytest`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `--durations=0` and `>= 0.5s` call-duration recording across `E-01`, `E-02`, `E-03`, `## Proposed changes`, `## Required tests / validation`, `V-01`, and `V-02`, and reordered `E-03` to verify `mypy` and test suites before `aw commit` and post-commit mutation probes. Recommendation strength: medium. |
