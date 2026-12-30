---
subject: 79xez-nug49
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/79xez-nug49.jsonl; use aw show 79xez-nug49; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: IPD 79xez-nug49

## Round 1

Reviewed `.aw/records/plans/pending/20261229-testeff7-06-79xez-nug49-optimize-test-research-index-name-fm-mismatch-test-orchestra.ipd.md` in an isolated non-interactive review-sweep lane. The target plan was at `to-review`, committed and unchanged on entry, so the pre-review snapshot commit was skipped. Structural preflight `aw ipd lint --phase author --agent` returned `clean` (exit 0), and `aw check citations` reported 0 unresolved citations across 62 checked. Four findings (`PR-001` `HIGH`, `PR-002` `HIGH`, `PR-003` `MEDIUM`, `PR-004` `LOW`, all `Overall:Low` Remediation Risk) were identified and fixed in place, leaving zero open questions and zero unfixed findings (verdict: `APPROVE WITH REVISIONS APPLIED`, readiness: `go-pending-approval`, review depth: `standard`).

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` items 1-3 | Single long multi-clause sentences; item 2 said `11 tests` for `tests/test_orchestrator_status_gate.py`; item 3 omitted `mutate_active` from the fixture cache key | Split into short complete sentences; corrected `tests/test_orchestrator_status_gate.py` count to `11 >= 0.5s tests out of 13 def test_* methods`; aligned cache key to `(setid, orch_id6, child_id6, mutate_active)` | Technical Writing Standard Requirements 2, 4, and 5; corrected factual test count and cache-key consistency (`PR-002`, `PR-003`, `PR-004`) |
| `E-01` items 2-4, `E-02` items 2-3, `E-03` items 2-4 | Omitted template `HOME`/`XDG_CONFIG_HOME`/`AW_HOME` isolation and returncode checks; omitted `_run_cli` return annotation update; skipped stale `.pyc` refresh and left lightweight `--prepare-only` repo contents, driver env stripping, capability-cache wrapper, and re-rooted fixture paths implicit | Specified isolated template env and returncode checks in `E-01`, `support.RunResult` return type in `E-02`, `compileall.compile_dir(..., quiet=1, workers=1)` in `E-03` item 2, lightweight seeded repo + stripped driver `AW_*` env + cached `detect_host_capabilities` in `E-03` item 3, and re-rooted paths + `clean_git_env()` + lock-file ignore patterns in `E-03` item 4 | Closed host registry pollution and fixture/cache correctness hazards (`PR-001`, `PR-002`, `PR-004`) |
| `## Proposed changes` Mermaid diagram and numbered list | Diagram omitted `E-01` baseline-capture prerequisite edges into `E-02` and `E-03` | Added `E-01 step 1` baseline node feeding `E-01`, `E-02`, and `E-03` before `E-04`, and synced summary bullets | Aligned diagram with `Depends on: E-01` edges in the checklist, Requirement 12(d)/(e) (`PR-004`) |
| `V-01`, `V-02`, `V-03`, `E-01`/`E-02` expected outcomes | Used authored test counts (`7`, `11`, `6`) as V-item bars and used vague qualifiers (`large`, `substantial`) | Required re-deriving collected/passed counts against the `E-01` pre-edit baseline (keeping authoring counts as context only, corrected to `13` for `test_orchestrator_status_gate.py`), stated observable reduction criteria, and named pinned behaviors and mechanisms explicitly | Satisfied `r2-executability.md` re-derivation convention and Technical Writing Standard Requirement 6 (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |

### Step T

1. No: declared `scope_paths` (`tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, and `tests/test_runfresh_end_to_end.py`) contain only test files; no specification, CLI flag, output format, or production contract changes.
2. No: none of the seven guarded security/isolation modules are in `scope_paths`.
3. Yes: 4 `E-*` items across 4 task groups spanning 3 independent test suites, including an end-to-end `os.execv` driver-restart integration harness.
4. Yes: `scope_paths` explicitly declares all three test files in `.aw/records/meta/79xez-nug49.jsonl`.
5. Yes: an unisolated `aw install` inside `_get_research_mismatch_template()` could write into the host's `<AW_HOME>/config/registry.json`, and a flawed cache or fake-host edit in `tests/test_runfresh_end_to_end.py` or `tests/test_orchestrator_status_gate.py` could weaken end-to-end restart, policy-probe, or status-gate defect detection. Rated `standard` to run full R1, R2, R3, and R4 checks.

AW-TIER: standard

### Step R1

- Checked: `aw check citations` on `79xez-nug49` (0 unresolved across 62 checked pre-edit), `.aw/records/meta/79xez-nug49.jsonl` (`from_backlog: 46fuz-mey44`, `item_dependencies: none`, 3 `scope_paths`), backlog `46fuz-mey44`, Set `testeff7` orchestrator `42tus-fij77`, sibling Order 07 `57vex-wix23`, all three target test files (`tests/test_research_index_name_fm_mismatch.py`, `tests/test_orchestrator_status_gate.py`, `tests/test_runfresh_end_to_end.py`), `tests/support.py`, `tests/test_production_fix_it.py`, `tests/test_ctrlc_prompt_injection.py`, `tools/mutation_probe.py`, and cited production symbols (`agent_workflows/research_index.py::check_drift`, `agent_workflows/status_set.py::run_set_command`, `agent_workflows/runner_shared.py::restart_decision`, `agent_workflows/runner_shared.py::_initialize_run_core_once`, `agent_workflows/runners/oc.py::observe_opencode_policy`, `agent_workflows/host_sandbox_profile.py::detect_host_capabilities`, `agent_workflows/loaded_code.py::loaded_code_record`, and `agent_workflows/engine.py`).
- Verified all three `V-04` mutation-probe targets exist and are functions (`agent_workflows/research_index.py::check_drift`, `agent_workflows/status_set.py::run_set_command`, `agent_workflows/runner_shared.py::restart_decision`), and verified the `--` / `-p` early-exit pattern against `agent_workflows/runners/oc.py::observe_opencode_policy`, `agent_workflows/runners/agy.py::run_agy_turn`, and `tests/test_ctrlc_prompt_injection.py`.
- Found factual count error: `tests/test_orchestrator_status_gate.py` defines 13 `def test_*` methods (not 11; 11 was the `>= 0.5s` subset in backlog `46fuz-mey44`) (`PR-003`).

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection, `scope_paths` alignment, `item_dependencies: none`, concrete non-tautological evidence in every `V-*`, live-artifact/test-count re-derivation rules, runtime-demonstration reachability, `## Deferred / out of scope (with reason)` carrier (`57vex-wix23`, live pending), `## Approval and execution gate` (all 5 execution contract clauses present, non-stopping scope-fence wording, conditional runner/executor finalize ownership), and `IPD-Q502` (zero disguised prose preconditions).
- Caught and fixed `PR-003`: replaced authored test counts as V-item bars in `V-01`, `V-02`, and `V-03` with re-derivation against the `E-01` pre-edit baseline and explicit pinned behaviors/mechanisms.
- Confirmed runtime-demonstration reachability for `V-01`..`V-04`: `V-01`..`V-03` reach pre/post `pytest -m "" --durations=0` runs and `git diff` on the three declared test files (`E-01`..`E-03`), and `V-04` reaches `mypy`, bare `pytest`, and three `tools/mutation_probe.py::probe` runs against committed `HEAD` (`E-04`).

### Step R3

- Checked: full security and privacy rubric (identity/authorization, trust boundaries, subprocess/file safety, sensitive data minimization, privileged bypasses).
- Caught and fixed `PR-001`: `E-01` item 2 omitted `HOME`/`XDG_CONFIG_HOME`/`AW_HOME` isolation during `_get_research_mismatch_template()`'s `aw install` call, which would write to the host's `<AW_HOME>/config/registry.json` (`agent_workflows/engine.py:10152`).
- Confirmed all remaining test subprocesses use fixed argument lists (no shell interpolation), `_FAKE_HOST_SCRIPT` early exit returns valid JSON `"{}\n"` without mutating files on `--version` / `debug config` probes, and `tests/test_orchestrator_status_gate.py::TestOrchestratorStatusGate.test_agent_record_validation_and_no_absolute_paths` keeps its absolute-path leak check intact.

### Step R4

- Checked: correctness/data integrity, architecture/operability, anti-regression/domain invariants, testing/verification, KISS/principles, right-sizing/conceptual density (4 `E-*` items across 4 task groups, 1 focused concern per item), and `## Spec / documentation sync` (`N/A`, truthful).
- Caught and fixed `PR-002`: (1) switched `_build_runfresh_base_template` compilation to in-process `compileall.compile_dir(..., quiet=1, workers=1)` so stale `.pyc` files (e.g., under `tools/mutation_probe.py`) are refreshed alongside missing ones; (2) specified the seeded lightweight repo, stripped driver `AW_*` env vars, and fresh-copy `detect_host_capabilities` cache wrapper for `_get_prepare_only_options`; and (3) required re-rooting returned paths inside `fixture`, `clean_git_env()` on template commits, lock-file ignore patterns on `shutil.copytree`, and consistent `(setid, orch_id6, child_id6, mutate_active)` cache-key naming.
- Caught and fixed `PR-004`: aligned the Mermaid flowchart with `Depends on: E-01`, split long `## Goal` sentences, and noted updating `_run_cli`'s return type annotation to `tests/support.py::RunResult`.

### Step S5

- Checked: `## Open questions`, `## Approval and execution gate`, `## Deferred / out of scope (with reason)`, and all four findings (`PR-001` through `PR-004`).
- Confirmed zero open questions, zero disguised human preconditions (`IPD-Q502`), deferred allowlist pruning carries valid live pending carrier `57vex-wix23`, and all four findings are `FIXED` in place at `Low` Remediation Risk with no autonomous scope/design trade-offs requiring a `### Decisions` row.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | R3/Security & R4/Correctness | `tests/test_research_index_name_fm_mismatch.py:32-47` (`ResearchIndexNameFmMismatchTests.setUp`); `agent_workflows/engine.py:10152`; `79xez-nug49` `E-01` item 2 | `E-01` item 2 ran `support.run_cli_inproc(["install", ".", "-y", "--preset", "private-target"], ...)` inside `_get_research_mismatch_template()` without isolating `HOME`, `XDG_CONFIG_HOME`, and `AW_HOME` to the template root and without asserting `returncode == 0` on all four setup calls, risking host `<AW_HOME>/config/registry.json` pollution and silent broken-template caching. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` items 2 and 3 (and `## Goal` item 1 / `## Proposed changes` item 1 / `V-01`) to pass an isolated `env` (`HOME`, `XDG_CONFIG_HOME`, `AW_NO_REEXEC="1"`, with `AW_HOME` popped) to all four template-build calls, assert `returncode == 0` before caching, and pop `AW_HOME` in `setUp`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4/Correctness | `tests/test_runfresh_end_to_end.py:318-337` (`_build_runfresh_base_template`), `410-500` (`make_runfresh_fixture`), `766-810` (`_get_prepare_only_options`); `agent_workflows/runner_shared.py:53863-53900` (`_initialize_run_core_once`); `79xez-nug49` `## Goal` item 3 and `E-03` items 2-4 | `E-03` had three correctness gaps: (1) item 2 skipped compiling existing stale `.pyc` files (hazardous under in-place mutation in `tools/mutation_probe.py`); (2) item 3 omitted the seeded plans/reviews/coverage required for `inferred_actions == "execute"` in the lightweight `--prepare-only` repo, omitted stripping driver `AW_*` env vars without adding `light_repo` to `PYTHONPATH`, and left `detect_host_capabilities` caching unspecified; (3) item 4 omitted re-rooting returned paths under `fixture`, `clean_git_env()` on template commits, and lock-file ignore patterns on `shutil.copytree`, while `## Goal` item 3 omitted `mutate_active` from the cache key. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03` items 2, 3, and 4 (plus `## Goal` item 3, `## Proposed changes` item 3, and `V-03`) to use in-process `compileall.compile_dir(..., quiet=1, workers=1)`, specify the lightweight seeded git repo with stripped driver `AW_*` env vars and fresh-copy `detect_host_capabilities` cache wrapper, require re-rooted returned paths and `clean_git_env()` + lock-file ignore patterns, and align the `(setid, orch_id6, child_id6, mutate_active)` cache key. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | R1/References & R2/Executability | `tests/test_orchestrator_status_gate.py:216-604` (13 `def test_*` methods); `79xez-nug49` `## Goal` item 2, `E-02` item 3, `V-01`, `V-02`, `V-03` | `tests/test_orchestrator_status_gate.py` defines 13 `def test_*` methods (11 were `>= 0.5s` in backlog `46fuz-mey44`), not 11; `V-01`..`V-03` also used authored test counts directly as V-item bars and vague `"substantial"`/`"large"` qualifiers instead of requiring re-derivation against the `E-01` pre-edit baseline and observable reduction criteria. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Corrected the authoring context count to 13 `def test_*` methods (11 `>= 0.5s` in `46fuz-mey44`), rewrote `V-01`..`V-03` and `E-01`/`E-02` expected outcomes to require re-deriving collected/passed counts against the `E-01` baseline with explicit pinned behaviors/mechanisms (non-binding function pointers), and replaced `"substantial"`/`"large"` with measurable wall-clock and `>= 0.5s` call-duration reductions. Recommendation strength: strong. |
| PR-004 | LOW | IN-SCOPE | P/Proofread & R4/Correctness | `79xez-nug49` `## Goal`, `E-02` item 2, `## Proposed changes` Mermaid diagram; `tests/test_orchestrator_status_gate.py:206` (`_run_cli`) | The Mermaid flowchart omitted `E-01` baseline-capture prerequisite edges into `E-02` and `E-03` (disagreeing with `Depends on: E-01`, Requirement 12(d)/(e)); `## Goal` items 1-3 were long multi-clause sentences (Requirement 2); and `E-02` item 2 did not note updating `_run_cli`'s return type annotation to `tests/support.py::RunResult`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added the `E-01 step 1` baseline node and prerequisite edges in the Mermaid diagram, split `## Goal` items 1-3 into short complete sentences, and noted updating `_run_cli`'s return type annotation to `tests/support.py::RunResult` in `E-02` item 2. Recommendation strength: medium. |
