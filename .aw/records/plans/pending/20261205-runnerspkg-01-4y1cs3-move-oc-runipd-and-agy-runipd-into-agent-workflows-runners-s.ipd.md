---
id: 4y1cs3
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/4y1cs3.jsonl; use `aw show 4y1cs3`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move oc_runipd and agy_runipd into agent_workflows/runners subpackage

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create the `agent_workflows/runners/` subpackage, relocate `agent_workflows/oc_runipd.py` to `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` to `agent_workflows/runners/agy.py`, remove both legacy root modules without compatibility shims (per maintainer ruling `a1piov` `OQ-01`), update every internal import, observability fallback, reachability scanner, tool shim, and test reference, and verify that the built wheel imports `agent_workflows.runners.oc` and `agent_workflows.runners.agy` cleanly (`h8nr6q` Requirements 1, 2, 4, and 5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Subpackage creation and driver relocation

- [ ] E-01 Create `agent_workflows/runners/__init__.py` and move `agent_workflows/oc_runipd.py` to `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` to `agent_workflows/runners/agy.py`, removing the two legacy root files immediately without shims.
  - Depends on: none
  - Expected outcome: `agent_workflows/runners/__init__.py` documents the canonical `agent_workflows/runners/<host>.py` driver subpackage (one module per canonical runner ID in `runner_profiles.RUNNER_REGISTRY` and `run_dispatch.RUNNER_ADAPTERS`), `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` exist via `git mv` with intact runtime behavior, and `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` no longer exist on disk.
  - Execution state: pending

### Task group 2: Runtime imports, observability, reachability, and tool updates

- [ ] E-02 Update all runtime imports, observability fallbacks, reachability discovery, and repository tool references from `oc_runipd`/`agy_runipd` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy` while keeping historical run records readable.
  - Depends on: E-01
  - Expected outcome:
    - Runtime importers in `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/run_dispatch.py`, and `agent_workflows/run_viewer.py` import `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
    - `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS` maps `"oc.py": "oc_runipd"` and `"agy.py": "agy_runipd"` alongside retained historical keys `"oc_runipd.py": "oc_runipd"` and `"agy_runipd.py": "agy_runipd"` so both historical and new run records resolve without returning `GENERATION_UNKNOWN`; `OC_HOST_LABELS.id` (`"oc_runipd"`) and `AGY_HOST_LABELS.id` (`"agy_runipd"`) remain unchanged to preserve run-corpus compatibility.
    - `agent_workflows/run_viewer.py` and `agent_workflows/aw_profile.py::_infer_host` recognize both legacy driver paths (`oc_runipd`, `agy_runipd`) and new subpackage paths (`runners/oc.py`, `runners/agy.py`, or basename `oc.py`/`agy.py` under `runners/`).
    - `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES` and `_build_reachability_graph` recurse into `agent_workflows/runners/*.py` (keying dotted module names such as `runners.oc` and `runners.agy`) so reachability analysis inspects both relocated drivers rather than missing them under a flat `package_dir.glob("*.py")`.
    - `tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`, `tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`, and `tools/README.md` point at `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
  - Execution state: pending

### Task group 3: Test suite import migration and behavioral guards

- [ ] E-03 Update all test imports, `mock.patch` module strings, `-m agent_workflows.*` subprocess invocations, and `tests/slow_allowlist.txt` entries from `agent_workflows.oc_runipd` and `agent_workflows.agy_runipd` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, and add behavioral tests for new-path attribution and reachability.
  - Depends on: E-02
  - Expected outcome:
    - Every test module under `tests/` (including `tests/test_oc_runipd.py::_DRIVER_CMD`, `tests/test_runner_delegation_and_host_independence.py`, `tests/test_hostdedup_third_host.py`, `tests/test_platform_lock.py`, `tests/test_runner_stop_triggers_e2e.py`, `tests/test_runner_bare_verb_shim.py`, `tests/test_failed_safely_live_writers.py`, `tests/test_typed_queue_entries.py`, `tests/test_red_ci_stop.py`, and `tests/slow_allowlist.txt`) imports and patches `agent_workflows.runners.oc` and `agent_workflows.runners.agy` with zero residual imports of `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd`.
    - Behavioral tests in `tests/test_hostdedup_third_host.py` (or a dedicated test method) verify dual-era attribution: pre-cutover `driver.path` ending in `oc_runipd.py`/`agy_runipd.py` AND post-cutover `driver.path` ending in `runners/oc.py`/`runners/agy.py` both attribute correctly in `run_analytics_sources`, `run_viewer`, and `aw_profile._infer_host`.
    - A behavioral test verifies `run_evidence` reachability resolves `runners.oc` and `runners.agy`.
  - Execution state: pending

### Task group 4: Packaging and wheel verification

- [ ] E-04 Verify `pyproject.toml` wheel and sdist discovery includes `agent_workflows.runners` and run a clean wheel build plus isolated import smoke check alongside the full repository test, type-check, and hygiene gates.
  - Depends on: E-03
  - Expected outcome: `pyproject.toml` (`[tool.hatch.build.targets.wheel]` `packages = ["agent_workflows"]` and `[tool.hatch.build.targets.sdist]` `include = ["/agent_workflows", ...]`) includes `agent_workflows/runners/__init__.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` in a freshly built wheel; installing or importing from the built wheel outside the source checkout cleanly imports `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, and `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent` all exit 0.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::OC_HOST_LABELS` and `AGY_HOST_LABELS` define stable driver identifiers `id="oc_runipd"` and `id="agy_runipd"`. `agent_workflows/run_analytics_sources.py::driver_generation` prefers `driver.id` and falls back to `DRIVER_GENERATIONS[Path(driver.path).name]`. Keeping `HostLabels.id` stable while adding `"oc.py"` and `"agy.py"` to `DRIVER_GENERATIONS` preserves compatibility with every existing `.aw/records/runs/*/state.json` record.
- `agent_workflows/run_evidence.py::_build_reachability_graph` currently scans `package_dir.glob("*.py")` (non-recursive) against `DEFAULT_ENTRYPOINT_MODULES = ("oc_runipd", "agy_runipd", "runner_shared")`. Moving the drivers into a subpackage requires recursive subpackage discovery and dotted entrypoint names (`runners.oc`, `runners.agy`).
- `agent_workflows/host_sandbox_profile.py` imports the two drivers lazily inside functions (`_capture_turn_argv`, `_probe_host_event_renderer`) to avoid an import-time cycle because `oc` imports `host_sandbox_profile` at module level. Keep those imports function-local when updating them to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
- `tests/test_runner_delegation_and_host_independence.py` blocks peer imports via a fresh-subprocess `sys.meta_path` finder; update its `HOST_TABLE` module names (`agent_workflows.runners.oc` and `agent_workflows.runners.agy`) so the peer-independence guard stays strict.
- `tests/test_oc_runipd.py::_DRIVER_CMD` invokes `[sys.executable, "-m", "agent_workflows.oc_runipd"]`, and `tests/slow_allowlist.txt` lists parametrized IDs containing `agent_workflows.oc_runipd` and `agent_workflows.agy_runipd`.
- Per `GUIDING_PRINCIPLES.md` P16, tests must assert observable behavior and outcomes, never AST/source-text pins.

## Findings

Inspecting the repository on 2026-12-05 shows:
1. Only six production modules in `agent_workflows/` import `oc_runipd` or `agy_runipd` (`attention.py`, `cli.py`, `completion.py`, `host_sandbox_profile.py`, `run_dispatch.py`, `run_viewer.py`), plus two tool shims (`tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`) and two scan scripts (`tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`).
2. Four runtime modules inspect driver filenames or module stems (`run_analytics_sources.py::DRIVER_GENERATIONS`, `run_viewer.py::load_run_summary`, `aw_profile.py::_infer_host`, and `run_evidence.py::_build_reachability_graph`) and must recognize the new `runners/oc.py` and `runners/agy.py` paths while continuing to read legacy `oc_runipd.py` and `agy_runipd.py` records.
3. Approximately 160 test files import or `mock.patch` `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd`. Because maintainer ruling `a1piov` `OQ-01` removes both legacy root files immediately without shims, all importers and tests must move atomically in this plan so no commit leaves broken imports.
4. `pyproject.toml` uses Hatchling with `packages = ["agent_workflows"]`, which discovers Python subpackages containing `__init__.py` automatically; building a wheel and importing from it verifies packaging directly.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CLI["cli.py, run_dispatch.py, completion.py<br/>attention.py, host_sandbox_profile.py"] --> PKG["agent_workflows/runners/__init__.py"]
    TOOLS["tools/ipdrunner/{runipd,runagy}.py"] --> PKG
    PKG --> OC["agent_workflows/runners/oc.py<br/>(from oc_runipd.py)"]
    PKG --> AGY["agent_workflows/runners/agy.py<br/>(from agy_runipd.py)"]
    OC --> SHARED["agent_workflows/runner_shared.py"]
    AGY --> SHARED
    OC --> OBS["run_analytics_sources, run_viewer,<br/>aw_profile, run_evidence"]
    AGY --> OBS
```

1. **Create `agent_workflows/runners/` and move drivers (E-01):**
   - Create `agent_workflows/runners/__init__.py` documenting the canonical driver subpackage layout.
   - Move `agent_workflows/oc_runipd.py` -> `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` -> `agent_workflows/runners/agy.py` with `git mv`. Do not leave shims at the old paths.
2. **Update runtime importers, attribution, reachability, and tools (E-02):**
   - Rewrite imports in `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py` (keeping function-local imports to prevent cycles), `agent_workflows/run_dispatch.py`, and `agent_workflows/run_viewer.py`.
   - Extend `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS`, `agent_workflows/run_viewer.py::load_run_summary`, and `agent_workflows/aw_profile.py::_infer_host` to recognize both `runners/oc.py`/`runners/agy.py` and legacy `oc_runipd.py`/`agy_runipd.py`.
   - Update `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES` and `_build_reachability_graph` to recurse into `agent_workflows/runners/*.py` with dotted module keys (`runners.oc`, `runners.agy`).
   - Update `tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`, `tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`, and `tools/README.md`.
3. **Update all test references and add dual-era behavioral coverage (E-03):**
   - Update every `tests/` import, `mock.patch` target string, `-m` module invocation, and `tests/slow_allowlist.txt` entry to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
   - Add behavioral tests proving dual-era driver-path attribution (`oc_runipd.py` and `runners/oc.py`, `agy_runipd.py` and `runners/agy.py`) and `run_evidence` reachability over `runners.oc`/`runners.agy`.
4. **Verify wheel packaging and repository gates (E-04):**
   - Build a wheel into a temporary directory, assert `agent_workflows/runners/{__init__,oc,agy}.py` appear in the wheel archive and import cleanly from an extracted/installed wheel outside the repo checkout, and run `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Porting `agent_workflows/agy_run.py` capabilities (`--add-dir`, Turn-2 prompt audit, `write_to_file` downgrade) and removing `agent_workflows/agy_run.py` is owned by sibling child `468le0`.
  - Carrier: 468le0
- Relocating shared runner support modules (`runner_shared.py`, `runner_profiles.py`, `runner_stop.py`, `runner_shutdown.py`, `runners_monitor.py`) is excluded so this plan stays strictly scoped to host driver modules (`h8nr6q` Requirement 5).
  - Carrier-Declined: shared modules remain at `agent_workflows/` root in this Set.
- Landing Kiro at `agent_workflows/runners/kiro.py` is owned by Set `kirorunner` (`wt8vnk`, `rgyb50`, `j3qvfz`, `gct15n`).
  - Carrier: wt8vnk

## Scope check

- Over-scope: no changes to `agent_workflows/agy_run.py`, `aw agy exec`, `agent_workflows/compat_migration.py`, or Kiro runner implementation.
- Under-scope: none. Subpackage creation, legacy removal, all runtime/tool/test imports, dual-era attribution, `run_evidence` subpackage reachability, and wheel packaging verification are all included.

## Required tests / validation

- Import hygiene check: `git grep -n -E 'agent_workflows\.(oc|agy)_runipd|from agent_workflows import.*\b(oc|agy)_runipd\b' -- agent_workflows/ tools/ tests/` returns zero matches (excluding historical fixture/literal test cases for legacy `state.json` `driver.path` strings).
- Focused suites: `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_hostdedup_third_host.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_bare_verb_shim.py tests/test_completion.py tests/test_cli_verbs.py tests/test_run_viewer.py tests/test_run_analytics.py tests/test_aw_profile.py tests/test_agy_tools_graduation.py`.
- Packaging check: build wheel (`python3 -m pip wheel --no-deps --no-build-isolation -w <tmp> .` or `python3 -m build --wheel --outdir <tmp>`) and verify zip contents plus isolated `PYTHONPATH=<wheel> python3 -c "import agent_workflows.runners.oc, agent_workflows.runners.agy"`.
- Full gates: `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `tools/README.md` (reference to packaged `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, no em or en dashes per `GUIDING_PRINCIPLES.md` P13). No specification governs internal Python module paths for OpenCode and Antigravity; Set `kirorunner` (`wt8vnk`..`gct15n`) and spec `pplqzh` are updated alongside graduation of `h8nr6q` to depend on this Set.

## Open questions

### OQ-01: Should `HostLabels.id` (`"oc_runipd"`, `"agy_runipd"`) stay unchanged when the files move to `runners/oc.py` and `runners/agy.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Existing `.aw/records/runs/*/state.json` corpora and `run_analytics_sources.py::_GENERATION_HOSTS` key historical generations on `"oc_runipd"` and `"agy_runipd"`. Preserving `OC_HOST_LABELS.id` and `AGY_HOST_LABELS.id` while adding `"oc.py"` and `"agy.py"` to `DRIVER_GENERATIONS` keeps analytics and run viewers backward-compatible without breaking existing corpora.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `git status --short` / `ls -la agent_workflows/runners/` confirming `agent_workflows/runners/__init__.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` exist while `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` are absent.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste (1) `git grep` output confirming zero remaining runtime/tool imports of `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd` across `agent_workflows/` and `tools/`, and (2) `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_run_viewer.py tests/test_run_analytics.py tests/test_aw_profile.py tests/test_completion.py tests/test_cli_verbs.py` output showing dual-era attribution, CLI dispatch, completion, and `run_evidence` reachability passing.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Paste (1) `git grep` output confirming zero remaining imports or `mock.patch` targets of `agent_workflows.oc_runipd` / `agent_workflows.agy_runipd` across `tests/` (including `tests/slow_allowlist.txt`), and (2) `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_bare_verb_shim.py` passing.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Paste actual command output from (1) building a wheel into a temp directory and verifying `agent_workflows/runners/{__init__,oc,agy}.py` are packaged and importable outside the repo checkout (`python3 -c "import agent_workflows.runners.oc, agent_workflows.runners.agy"`), (2) full `python3 -m pytest`, (3) `make typecheck`, and (4) `aw check all --agent` and `aw sanitize --agent` returning exit 0.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Maintainer ruling `a1piov` `OQ-01` removes `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` immediately with no shims, so relocating both drivers and updating all runtime modules, tool shims, and ~160 test files must land atomically in one plan so the repository never passes through a broken-import state.

Execute only after human approval (`item_dependencies: none`). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/4y1cs3.jsonl`): `agent_workflows/runners/`, `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, `agent_workflows/attention.py`, `agent_workflows/aw_profile.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/run_evidence.py`, `agent_workflows/run_viewer.py`, `pyproject.toml`, `tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`, `tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`, `tools/README.md`, `tests/`, and `.aw/records/plans/pending/20261205-runnerspkg-01-4y1cs3-move-oc-runipd-and-agy-runipd-into-agent-workflows-runners-s.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste actual runner output for every check claimed in `V-01`..`V-04`; never claim success you did not run. Commit only scoped changes with `aw commit 4y1cs3 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 4y1cs3 --actor <agent/model> --message <summary> --apply` after every validation item passes.
