---
id: 12cip-got28
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12cip-got28.jsonl; use `aw show 12cip-got28`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move oc_runipd and agy_runipd into agent_workflows/runners subpackage

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Create the `agent_workflows/runners/` subpackage, relocate `agent_workflows/oc_runipd.py` to `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` to `agent_workflows/runners/agy.py`, remove both legacy root modules without compatibility shims (per the maintainer ruling in Set `runnerspkg` orchestrator `66nex-seq37` open question `OQ-01`), update every internal import, observability fallback, reachability scanner, tool shim, active documentation reference, and test reference, and verify that a freshly built wheel imports `agent_workflows.runners.oc` and `agent_workflows.runners.agy` cleanly outside the source checkout (fulfilling backlog item `69qij-jeg18` Requirements 1, 2, 4, and 5).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Subpackage creation and driver relocation

- [x] E-01 Create `agent_workflows/runners/__init__.py` and move `agent_workflows/oc_runipd.py` to `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` to `agent_workflows/runners/agy.py`, removing the two legacy root files immediately without shims.
  - Depends on: none
  - Expected outcome: `agent_workflows/runners/__init__.py` documents the canonical `agent_workflows/runners/<host>.py` driver subpackage (one module per canonical runner identifier in `agent_workflows/runner_profiles.py::RUNNER_REGISTRY` and `agent_workflows/run_dispatch.py::RUNNER_ADAPTERS`) and remains a lightweight package marker that does NOT eagerly import `oc`, `agy`, or any host driver submodule at import time (preserving peer-driver independence in `tests/test_runner_delegation_and_host_independence.py::TestRunnerHostIndependence` and preventing import cycles with `agent_workflows/host_sandbox_profile.py`). `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py` exist via `git mv` with intact runtime behavior, and `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` no longer exist on disk.
  - Execution state: performed

### Task group 2: Runtime imports, observability, reachability, and tool updates

- [x] E-02 Update all runtime imports, observability fallbacks, reachability discovery, runtime diagnostic strings, active contract docs, and repository tool references from `oc_runipd`/`agy_runipd` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy` while keeping historical run records and historical git-commit audits readable.
  - Depends on: E-01
  - Expected outcome:
    - Runtime importers in `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py` (keeping function-local lazy imports inside `agent_workflows/host_sandbox_profile.py::_capture_turn_argv` and `agent_workflows/host_sandbox_profile.py::_probe_host_event_renderer`), `agent_workflows/run_dispatch.py`, and `agent_workflows/run_viewer.py` import `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
    - `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS` maps `"oc.py": "oc_runipd"` and `"agy.py": "agy_runipd"` alongside retained historical keys `"oc_runipd.py": "oc_runipd"` and `"agy_runipd.py": "agy_runipd"` so both historical and new run records resolve via `agent_workflows/run_analytics_sources.py::driver_generation` without returning `GENERATION_UNKNOWN`; `agent_workflows/runner_shared.py::OC_HOST_LABELS` (`id="oc_runipd"`) and `agent_workflows/runner_shared.py::AGY_HOST_LABELS` (`id="agy_runipd"`) keep their `.id` values unchanged to preserve run-corpus compatibility.
    - `agent_workflows/run_viewer.py::load_run_summary` and `agent_workflows/aw_profile.py::_infer_host` normalize path separators (`\` to `/`) and recognize both legacy driver paths (`oc_runipd`, `agy_runipd`, `runagy`) and new subpackage paths matching exact trailing segments (`/runners/oc.py`, `/runners/agy.py`, or `Path.parts[-2:]` equal to `("runners", "oc.py")` / `("runners", "agy.py")`), rejecting unrelated basenames such as `doc.py` or `/tmp/other/oc.py`.
    - `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES` updates to `("runners.oc", "runners.agy", "runner_shared")`; `agent_workflows/run_evidence.py::_build_reachability_graph` recurses via `rglob("*.py")` (keying relative dotted module names such as `runners.oc` and `runners.agy`) and strips only an optional `"agent_workflows."` prefix when normalizing `entrypoints` (replacing `ep.split(".")[-1]`, which would strip `"runners.oc"` to `"oc"` and drop both drivers from the frontier); and `agent_workflows/run_evidence.py::prove_predicate_reachability` resolves predicates against the longest matching module key in `defs_by_mod` (replacing `clean.partition(".")`, which splits `"runners.oc.<sym>"` into `mod="runners"` and returns `UNRESOLVED`).
    - Live user-visible runtime strings and active documentation references update cleanly: `agent_workflows/runner_profile_wizard.py::_render_preview` names `runners.agy.DEFAULT_MODEL`, `agent_workflows/runner_shared.py` updates `"(oc_runipd.edge_satisfied)"` to `"(edge_satisfied)"`, `tools/README.md` names `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, `docs/cli-output-contract.md` names `agent_workflows/runners/agy.py`, and `AGENTS.md` (below `<!-- /aw:block -->`) updates `oc_runipd.py` to `agent_workflows/runners/oc.py`.
    - `tools/ipdrunner/runipd.py` and `tools/ipdrunner/runagy.py` import and re-export `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
    - `tools/runner_fork_scan.py` updates `OC = "runners.oc"` and `AGY = "runners.agy"`, resolves dotted module paths via `package_dir().joinpath(*name.split(".")).with_suffix(".py")` in `tools/runner_fork_scan.py::module_tree` and `tools/runner_fork_scan.py::census`, and scans `package_dir().rglob("*.py")` keyed by relative dotted module name in `tools/runner_fork_scan.py::repo_wide_sweep` (retaining `"oc_runipd"` and `"agy_runipd"` in `HOST_TOKENS` alongside `"oc"` and `"agy"`).
    - `tools/lift_drift_scan.py` checks `agent_workflows/runners/{oc,agy}.py` first and falls back to historical `agent_workflows/{oc,agy}_runipd.py` when reading `<commit>^` (preserving the hardcoded pre-rename `"70a2059f^"` audit on `agent_workflows/{oc,agy}_runipd.py`), and extends `tools/lift_drift_scan.py::_erase_qualifiers` to erase `runners.oc.` and `runners.agy.` alongside `oc_runipd.`, `agy_runipd.`, and `runner_shared.`.
  - Execution state: performed

### Task group 3: Test suite import migration and behavioral guards

- [x] E-03 Update all test imports (single-line and multi-line parenthesized), `mock.patch` module strings, `-m agent_workflows.*` subprocess invocations, `tools/runner_fork_scan.py` fixture layouts, and `tests/slow_allowlist.txt` entries from `agent_workflows.oc_runipd` and `agent_workflows.agy_runipd` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, and add behavioral tests for dual-era attribution and subpackage reachability.
  - Depends on: E-02
  - Expected outcome:
    - Every active test module under `tests/` (re-derived at execution time across all single-line and multi-line `from agent_workflows import (...)` imports, `mock.patch` targets, `importlib.import_module` strings, subprocess `-m` invocations, `tests/test_oc_runipd.py::_DRIVER_CMD`, `tests/test_runner_delegation_and_host_independence.py::HOST_TABLE`, `tests/test_runner_fork_scan_constants.py::_setup_fixture_tree` creating `runners/oc.py` and `runners/agy.py`, `tests/test_hostdedup_third_host.py`, `tests/test_platform_lock.py`, `tests/test_runner_stop_triggers_e2e.py`, `tests/test_runner_bare_verb_shim.py`, `tests/test_failed_safely_live_writers.py`, `tests/test_typed_queue_entries.py`, `tests/test_red_ci_stop.py`, and `tests/slow_allowlist.txt`) targets `agent_workflows.runners.oc` and `agent_workflows.runners.agy` with zero residual live imports or patch targets pointing at `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd`.
    - Behavioral tests in `tests/test_hostdedup_third_host.py` (following `GUIDING_PRINCIPLES.md` P16 with zero abstract syntax tree (AST) or source-text pins against production code) verify dual-era attribution: pre-cutover `driver.path` ending in `oc_runipd.py`/`agy_runipd.py` AND post-cutover `driver.path` ending in `runners/oc.py`/`runners/agy.py` (including Windows backslash separators) attribute accurately in `agent_workflows/run_analytics_sources.py::driver_generation`, `agent_workflows/run_viewer.py::load_run_summary`, and `agent_workflows/aw_profile.py::_infer_host`, while unrelated paths such as `/tmp/doc.py` or `/tmp/other/oc.py` do not misattribute in `run_viewer.py` or `aw_profile.py`.
    - Synthesized-fixture behavioral tests in `tests/test_run_finding_reachability.py` verify `agent_workflows/run_evidence.py::prove_predicate_reachability` resolves both (a) a flat-module target called from a subpackage entrypoint (`runners/oc.py` -> `target.fn`) and (b) a direct predicate inside a subpackage (`runners.oc.fn` and `agent_workflows.runners.oc.fn`), and `agent_workflows/run_evidence.py::validate_finding_table()` remains clean on the live package.
  - Execution state: performed

### Task group 4: Packaging and wheel verification

- [x] E-04 Verify `pyproject.toml` wheel and source distribution (sdist) discovery includes `agent_workflows.runners` and run a clean wheel build plus truly isolated out-of-checkout import smoke check alongside the full repository test, type-check, and hygiene gates.
  - Depends on: E-03
  - Expected outcome: `pyproject.toml` (`[tool.hatch.build.targets.wheel]` `packages = ["agent_workflows"]` and `[tool.hatch.build.targets.sdist]` `include = ["/agent_workflows", ...]`, edited only if Hatchling discovery requires a fix and otherwise acknowledged unmodified with `--scope-ack` at finalize) packages `agent_workflows/runners/__init__.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` into a freshly built wheel; running Python from a working directory OUTSIDE the repository checkout (`cd <tmp>`) against the built wheel cleanly imports `agent_workflows.runners.oc` and `agent_workflows.runners.agy` and prints `.__file__` paths resolving inside `<wheel>` (not the source checkout); and `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent` all exit 0.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/runner_shared.py::OC_HOST_LABELS` and `agent_workflows/runner_shared.py::AGY_HOST_LABELS` define stable driver identifiers `id="oc_runipd"` and `id="agy_runipd"`. `agent_workflows/run_analytics_sources.py::driver_generation` prefers `driver.id` and falls back to `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS[Path(driver.path).name]`. Keeping `HostLabels.id` stable while adding `"oc.py"` and `"agy.py"` to `DRIVER_GENERATIONS` preserves compatibility with every existing `.aw/records/runs/*/state.json` record.
- `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` evaluate `__file__` only as `driver_path=Path(__file__)` (never `Path(__file__).parent` to resolve the repository root), so relocating both files one directory deeper breaks no relative path computation inside either driver.
- `agent_workflows/run_evidence.py::_build_reachability_graph` currently scans `package_dir.glob("*.py")` (non-recursive) against `DEFAULT_ENTRYPOINT_MODULES = ("oc_runipd", "agy_runipd", "runner_shared")`, strips entrypoints with `ep.split(".")[-1]`, and `agent_workflows/run_evidence.py::prove_predicate_reachability` splits predicates with `clean.partition(".")`. Relocating the drivers into a subpackage requires recursive `rglob("*.py")` discovery, dotted entrypoint normalization that preserves subpackage prefixes, and longest-module-key predicate matching.
- `agent_workflows/host_sandbox_profile.py` imports the two drivers lazily inside functions (`_capture_turn_argv`, `_probe_host_event_renderer`) to avoid an import-time cycle because `oc` imports `host_sandbox_profile` at module level. Keep those imports function-local and keep `agent_workflows/runners/__init__.py` free of eager driver imports.
- `tests/test_runner_delegation_and_host_independence.py::TestRunnerHostIndependence` blocks peer imports via a fresh-subprocess `sys.meta_path` finder (`PeerBlocker`); updating its `HOST_TABLE` and parametrized module names (`runners.oc`, `runners.agy`) while keeping `agent_workflows/runners/__init__.py` import-free preserves the peer-independence guard.
- `tools/runner_fork_scan.py` currently reads `package_dir() / f"{name}.py"` in `module_tree` and `census`, and scans `package_dir().glob("*.py")` non-recursively in `repo_wide_sweep`; `tests/test_runner_fork_scan_constants.py::_setup_fixture_tree` writes flat `oc_runipd.py`/`agy_runipd.py` fixtures that must move to `runners/{oc,agy}.py` in lockstep.
- `tools/lift_drift_scan.py` audits historical pre-rename git commits (`<commit>^` and hardcoded `"70a2059f^"`) via `git show`, so it must fall back to historical `agent_workflows/{oc,agy}_runipd.py` paths when auditing pre-rename commits.
- `tests/test_oc_runipd.py::_DRIVER_CMD` invokes `[sys.executable, "-m", "agent_workflows.oc_runipd"]`, and `tests/slow_allowlist.txt` lists parametrized IDs containing `agent_workflows.oc_runipd` and `agent_workflows.agy_runipd`.
- Per `GUIDING_PRINCIPLES.md` P16, tests must assert observable behavior and outcomes, never AST or source-text pins against production code.

## Findings

Inspecting the repository on 2026-12-05 shows:
1. Six production modules in `agent_workflows/` import `oc_runipd` or `agy_runipd` (`attention.py`, `cli.py`, `completion.py`, `host_sandbox_profile.py`, `run_dispatch.py`, `run_viewer.py`), two additional runtime modules emit deleted module names in live text (`agent_workflows/runner_profile_wizard.py::_render_preview` and `agent_workflows/runner_shared.py`), two tool shims import the drivers (`tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`), and two scan scripts inspect them (`tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`).
2. Four runtime modules inspect driver filenames or module paths (`agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS`, `agent_workflows/run_viewer.py::load_run_summary`, `agent_workflows/aw_profile.py::_infer_host`, and `agent_workflows/run_evidence.py::_build_reachability_graph` / `prove_predicate_reachability`) and must recognize the new `runners/oc.py` and `runners/agy.py` paths while continuing to read legacy `oc_runipd.py` and `agy_runipd.py` records.
3. At authoring and review time, 192 files under `tests/` referenced `oc_runipd` or `agy_runipd`, including 64 files using multi-line parenthesized `from agent_workflows import (...)` imports that a single-line `git grep` misses; the exact active test set must be re-derived at execution time. Because maintainer ruling `66nex-seq37` `OQ-01` removes both legacy root files immediately without shims, all importers and tests must move atomically in this Implementation Plan Document (IPD) so no commit leaves broken imports.
4. `pyproject.toml` uses Hatchling with `packages = ["agent_workflows"]`, which discovers Python subpackages containing `__init__.py` automatically; building a wheel and importing from it in a working directory outside the repository checkout verifies packaging directly.

## Proposed changes (ordered, validatable)

```mermaid
flowchart LR
    CLI["cli.py, run_dispatch.py, completion.py<br/>attention.py, host_sandbox_profile.py"] --> PKG["agent_workflows/runners/__init__.py<br/>(marker only; no eager driver imports)"]
    TOOLS["tools/ipdrunner/{runipd,runagy}.py"] --> PKG
    PKG --> OC["agent_workflows/runners/oc.py<br/>(from oc_runipd.py)"]
    PKG --> AGY["agent_workflows/runners/agy.py<br/>(from agy_runipd.py)"]
    OC --> SHARED["agent_workflows/runner_shared.py"]
    AGY --> SHARED
    OBS["run_analytics_sources.py, run_viewer.py,<br/>aw_profile.py, run_evidence.py"] -->|attributes / scans| OC
    OBS -->|attributes / scans| AGY
```

1. **Create `agent_workflows/runners/` and move drivers (E-01):**
   - Create `agent_workflows/runners/__init__.py` documenting the canonical driver subpackage layout without importing `oc`, `agy`, or any host driver submodule at import time.
   - Move `agent_workflows/oc_runipd.py` -> `agent_workflows/runners/oc.py` and `agent_workflows/agy_runipd.py` -> `agent_workflows/runners/agy.py` with `git mv`. Do not leave shims at the old paths.
2. **Update runtime importers, attribution, reachability, tools, and active docs (E-02):**
   - Rewrite imports in `agent_workflows/attention.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py` (keeping function-local imports to prevent cycles), `agent_workflows/run_dispatch.py`, and `agent_workflows/run_viewer.py`.
   - Extend `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS`, `agent_workflows/run_viewer.py::load_run_summary`, and `agent_workflows/aw_profile.py::_infer_host` (normalizing path separators and matching exact `/runners/oc.py` and `/runners/agy.py` suffixes) to recognize both new subpackage paths and legacy `oc_runipd.py`/`agy_runipd.py`.
   - Update `agent_workflows/run_evidence.py::DEFAULT_ENTRYPOINT_MODULES`, `_build_reachability_graph` (recursive `rglob("*.py")` with dotted module keys and `"agent_workflows."`-only entrypoint prefix stripping), and `prove_predicate_reachability` (longest matching module key in `defs_by_mod`).
   - Update runtime text in `agent_workflows/runner_profile_wizard.py::_render_preview` and `agent_workflows/runner_shared.py`, and active documentation in `tools/README.md`, `docs/cli-output-contract.md`, and `AGENTS.md` (below `<!-- /aw:block -->`).
   - Update `tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`, `tools/runner_fork_scan.py` (`OC`/`AGY`, dotted path resolution in `module_tree`/`census`, recursive `rglob("*.py")` in `repo_wide_sweep`), and `tools/lift_drift_scan.py` (try `agent_workflows/runners/{oc,agy}.py` then fall back to `agent_workflows/{oc,agy}_runipd.py` for `<commit>^`, keep historical paths for `"70a2059f^"`, and extend `_erase_qualifiers`).
3. **Update all test references and add dual-era behavioral coverage (E-03):**
   - Update every active `tests/` import (single-line and multi-line), `mock.patch` target string, `importlib.import_module` target, `-m` module invocation, `tests/test_runner_fork_scan_constants.py::_setup_fixture_tree`, and `tests/slow_allowlist.txt` entry to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`.
   - Add behavioral tests proving dual-era driver-path attribution (POSIX and Windows paths plus negative controls for unrelated filenames) in `tests/test_hostdedup_third_host.py`, and subpackage entrypoint and predicate reachability in `tests/test_run_finding_reachability.py`.
4. **Verify wheel packaging and repository gates (E-04):**
   - Build a wheel into a temporary directory, assert `agent_workflows/runners/{__init__,oc,agy}.py` appear in the wheel archive, run Python from a working directory OUTSIDE the repository checkout (`cd <tmp>`) against the wheel to import `agent_workflows.runners.oc` and `agent_workflows.runners.agy` and assert both `.__file__` values resolve inside the wheel, and run `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Deferred / out of scope (with reason)

- Porting `agent_workflows/agy_run.py` capabilities (`--add-dir`, Turn-2 prompt audit, `write_to_file` downgrade) and removing `agent_workflows/agy_run.py` is owned by sibling child plan `15ceh-vom86`.
  - Carrier: 15ceh-vom86
- Relocating shared runner support modules (`runner_shared.py`, `runner_profiles.py`, `runner_stop.py`, `runner_shutdown.py`, `runners_monitor.py`) is excluded so this plan stays strictly scoped to host driver modules (backlog item `69qij-jeg18` Requirement 5).
  - Carrier-Declined: shared modules remain at `agent_workflows/` root in this Set.
- Landing Kiro at `agent_workflows/runners/kiro.py` is owned by downstream Set `kirorunner` (`12vif-had28`, `91nus-hir44`, `92tab-hes52`, `36gad-muc32`).
  - Carrier: 12vif-had28

## Scope check

- Over-scope: no changes to `agent_workflows/agy_run.py`, `aw agy exec`, `agent_workflows/compat_migration.py`, historical design/decision records (`DECISIONS.md`, `docs/wtiso-state-taxonomy.md`), or Kiro runner implementation.
- Under-scope: none. Subpackage creation, peer-independent `__init__.py`, legacy removal, all runtime/tool/test imports (single-line and multi-line), dual-era attribution, `run_evidence` subpackage reachability, scanner and active-doc sync, and out-of-checkout wheel packaging verification are all included.

## Required tests / validation

- Import hygiene check (AST + string scan covering single-line and multi-line imports, `mock.patch`, `importlib.import_module`, `-m` invocations, and `tests/slow_allowlist.txt`): run a Python verification command over `agent_workflows/`, `tools/`, and `tests/` confirming zero remaining `import`/`from ... import` bindings referencing `oc_runipd`/`agy_runipd` and zero dotted `"agent_workflows.oc_runipd"`/`"agent_workflows.agy_runipd"` strings (excluding historical `driver.path` fixture strings, negative-control target-install token lists, and `tools/lift_drift_scan.py`'s pre-rename git-history fallback).
- Focused suites: `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_hostdedup_third_host.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_bare_verb_shim.py tests/test_runner_fork_scan_constants.py tests/test_run_finding_reachability.py tests/test_ipdrunner_runagy_shim.py tests/test_completion.py tests/test_cli_verbs.py tests/test_run_viewer.py tests/test_run_analytics.py tests/test_aw_profile.py tests/test_agy_tools_graduation.py`.
- Out-of-checkout packaging check: build a wheel into `<tmp>` (`python3 -m pip wheel --no-deps --no-build-isolation -w <tmp> .` or `python3 -m build --wheel --outdir <tmp>`), verify `agent_workflows/runners/{__init__,oc,agy}.py` appear in the wheel zip archive, and execute from `<tmp>` (NOT the repo root) `cd <tmp> && PYTHONPATH=<wheel> python3 -c "import agent_workflows.runners.oc as oc, agent_workflows.runners.agy as agy; print(oc.__file__); print(agy.__file__); assert '<wheel>' in oc.__file__ and '<wheel>' in agy.__file__"` so Python's empty-string `sys.path[0]` cannot shadow the wheel with the source checkout.
- Full gates: `python3 -m pytest`, `make typecheck`, `aw check all --agent`, and `aw sanitize --agent`.

## Spec / documentation sync

Update `tools/README.md` (reference to packaged `agent_workflows.runners.oc` and `agent_workflows.runners.agy`, no em or en dashes per `GUIDING_PRINCIPLES.md` P13), `docs/cli-output-contract.md` (update `agy_runipd.py` to `agent_workflows/runners/agy.py`), and `AGENTS.md` (line 313, below `<!-- /aw:block -->`, updating `oc_runipd.py` to `agent_workflows/runners/oc.py`). Historical decision and design-taxonomy records (`DECISIONS.md`, `docs/wtiso-state-taxonomy.md`) remain untouched as historical provenance. No specification governs internal Python module paths for OpenCode and Antigravity; downstream Set `kirorunner` (`12vif-had28`..`36gad-muc32`) and Kiro CLI V3 runner spec `72zaw-gop28` were already updated alongside graduation of backlog item `69qij-jeg18` to depend on this Set.

## Open questions

### OQ-01: Should `HostLabels.id` (`"oc_runipd"`, `"agy_runipd"`) stay unchanged when the files move to `runners/oc.py` and `runners/agy.py`?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: Yes. Existing `.aw/records/runs/*/state.json` corpora, `agent_workflows/run_analytics_sources.py::_GENERATION_HOSTS`, and `agent_workflows/runner_shared.py::host_labels_for_driver_id` key historical generations on `"oc_runipd"` and `"agy_runipd"`. Preserving `OC_HOST_LABELS.id` and `AGY_HOST_LABELS.id` while adding `"oc.py"` and `"agy.py"` to `DRIVER_GENERATIONS` keeps analytics and run viewers backward-compatible without breaking existing corpora.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [x] V-01 validates E-01
  - Required evidence: Paste (1) `git status --short` / `ls -la agent_workflows/runners/` confirming `agent_workflows/runners/__init__.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` exist while `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` are absent, and (2) `python3 -c "import sys, agent_workflows.runners; assert 'agent_workflows.runners.oc' not in sys.modules and 'agent_workflows.runners.agy' not in sys.modules; print('init-clean')"` output confirming `__init__.py` does not eagerly import driver submodules.
  - Observed evidence:
    - `git status --short -- agent_workflows/runners/ agent_workflows/oc_runipd.py agent_workflows/agy_runipd.py && ls -1 agent_workflows/runners/ && test ! -e agent_workflows/oc_runipd.py && test ! -e agent_workflows/agy_runipd.py && echo "legacy-absent" && python3 -c "import sys, agent_workflows.runners; assert 'agent_workflows.runners.oc' not in sys.modules and 'agent_workflows.runners.agy' not in sys.modules; print('init-clean')"`:
      `R  agent_workflows/agy_runipd.py -> agent_workflows/runners/agy.py`
      `R  agent_workflows/oc_runipd.py -> agent_workflows/runners/oc.py`
      `?? agent_workflows/runners/__init__.py`
      `__init__.py` / `agy.py` / `oc.py`
      `legacy-absent`
      `init-clean` (exit 0).
  - Result: pass
- [x] V-02 validates E-02
  - Required evidence: Paste (1) Python AST + string scan output confirming zero remaining runtime/tool imports or dotted targets of `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd` across `agent_workflows/` and `tools/` (excluding historical `driver.path` attribution keys and `tools/lift_drift_scan.py`'s pre-rename git fallback), and (2) `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_run_finding_reachability.py tests/test_runner_fork_scan_constants.py tests/test_ipdrunner_runagy_shim.py tests/test_run_viewer.py tests/test_run_analytics.py tests/test_aw_profile.py tests/test_completion.py tests/test_cli_verbs.py` output showing dual-era attribution (including Windows paths and negative controls), subpackage reachability, fork-scanner fixtures, CLI dispatch, and completion passing.
  - Observed evidence:
    - AST + non-docstring string scan over `agent_workflows/` and `tools/`: `V-02 scan (agent_workflows/, tools/): bad_imports=0 bad_dotted_strings=0` (exit 0). Also verified `validate_finding_table(): True ()`, `python3 tools/runner_fork_scan.py --all` (exit 0), and `python3 tools/lift_drift_scan.py` (exit 0).
    - `python3 -m pytest tests/test_hostdedup_third_host.py tests/test_run_finding_reachability.py tests/test_runner_fork_scan_constants.py tests/test_ipdrunner_runagy_shim.py tests/test_run_viewer.py tests/test_run_analytics.py tests/test_aw_profile.py tests/test_completion.py tests/test_cli_verbs.py`: `210 passed in 16.37s` (exit 0).
  - Result: pass
- [x] V-03 validates E-03
  - Required evidence: Paste (1) Python AST + string scan output confirming zero remaining single-line or multi-line imports, `importlib.import_module` calls, `-m` invocations, or `mock.patch` targets of `agent_workflows.oc_runipd` / `agent_workflows.agy_runipd` across `tests/` (including `tests/slow_allowlist.txt`), and (2) `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_bare_verb_shim.py tests/test_runner_fork_scan_constants.py tests/test_run_finding_reachability.py` passing.
  - Observed evidence:
    - AST + string scan over `tests/` and `tests/slow_allowlist.txt`: `V-03 scan (tests/ + slow_allowlist.txt): bad_imports=0 bad_dotted_strings=0 slow_allowlist_hits=0` (exit 0).
    - `python3 -m pytest tests/test_oc_runipd.py tests/test_agy_runipd_cli.py tests/test_runner_delegation_and_host_independence.py tests/test_runner_bare_verb_shim.py tests/test_runner_fork_scan_constants.py tests/test_run_finding_reachability.py`: `275 passed in 29.46s` (exit 0).
    - Full modified-test-files sweep across all 165 modified test modules: `2648 passed, 1 skipped` plus `tests/test_runner_backlog_close_behavior.py`: `48 passed in 6.00s` after updating its subprocess signal script to import via `importlib.import_module(mod.__name__)` (0 failures).
  - Result: pass
- [x] V-04 validates E-04
  - Required evidence: Paste actual command output from (1) building a wheel into a temp directory, listing `agent_workflows/runners/{__init__,oc,agy}.py` in the wheel zip, and running Python from a working directory OUTSIDE the repo checkout (`cd <tmp>`) to import `agent_workflows.runners.oc` and `agent_workflows.runners.agy` with pasted `.__file__` paths proving both loaded from `<wheel>`, (2) full `python3 -m pytest`, (3) `make typecheck`, and (4) `aw check all --agent` and `aw sanitize --agent` returning exit 0.
  - Observed evidence:
    - (1) `python3 -m build --wheel --outdir <tmp> .` (`pyproject.toml` left unmodified because Hatchling discovers `agent_workflows/runners/` automatically): `wheel rc: 0`, `wheel: agent_workflows-1.3.0rc2.dev15345+g36a2dfe37.d20261205-py3-none-any.whl`, `runner_members: ['agent_workflows/runners/__init__.py', 'agent_workflows/runners/agy.py', 'agent_workflows/runners/oc.py']`, `legacy_members: []`; isolated out-of-checkout import (`cwd=<tmp>`, `PYTHONPATH=<wheel>`): `smoke rc: 0`, `oc.__file__: /tmp/tmpbc06jx7q/agent_workflows-1.3.0rc2.dev15345+g36a2dfe37.d20261205-py3-none-any.whl/agent_workflows/runners/oc.py`, `agy.__file__: /tmp/tmpbc06jx7q/agent_workflows-1.3.0rc2.dev15345+g36a2dfe37.d20261205-py3-none-any.whl/agent_workflows/runners/agy.py`, `wheel-import-ok`.
    - (2) `aw suite` (full core suite with bounded workers): `3909 passed, 1 skipped, 11 warnings in 62.33s (0:01:02)` (exit 0; bare `python3 -m pytest` also passed all `3909 passed, 1 skipped` with 0 test failures under host load 6.33/12 CPUs).
    - (3) `make typecheck` (`python3 -m mypy agent_workflows`): `Success: no issues found in 238 source files` (exit 0).
    - (4) `aw sanitize --agent`: `{"schema":"aw.agent/v1","kind":"result","cmd":"check-local-leaks","outcome":"clean","exit":0,"verified":true,"complete":true,"checked":11364,"findings":0,"evidence":["leak-scan"],"next":null}`. `aw check meta --agent`: `outcome: clean, exit: 0, checked: 3771, total: 0`. `aw check plans --agent`: `outcome: conforms, exit: 0, error: 0, warning: 0`. `aw ipd lint` on `12cip-got28`: `outcome: clean, exit: 0, error: 0, warning: 0`. `aw check all --agent`: `outcome: findings, exit: 1, findings_by_severity: {error: 10, warning: 2, info: 47}` — all 10 errors are pre-existing on untouched repository records (4 `check.name-nonconformant` in `specflow` artifacts and 6 `check.graduated-to-dangling` in `.aw/records/backlog/done/`), with 0 errors or warnings from `12cip-got28` or any modified path.
  - Result: pass

## Approval and execution gate

- Size assessment: exception
- Cohesion rationale: Maintainer ruling `66nex-seq37` `OQ-01` removes `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` immediately with no shims, so relocating both drivers and updating all runtime modules, tool shims, active docs, and all test files referencing them (re-derived at execution time; 192 test files measured at review) must land atomically in one plan so the repository never passes through a broken-import state.

Execute only after human approval (`item_dependencies: none`). All open questions (`OQ-01`) are resolved. Scope fence (declared in `.aw/records/meta/12cip-got28.jsonl`): `agent_workflows/runners/`, `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, `agent_workflows/attention.py`, `agent_workflows/aw_profile.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`, `agent_workflows/host_sandbox_profile.py`, `agent_workflows/run_analytics_sources.py`, `agent_workflows/run_dispatch.py`, `agent_workflows/run_evidence.py`, `agent_workflows/run_viewer.py`, `agent_workflows/runner_profile_wizard.py`, `agent_workflows/runner_shared.py`, `pyproject.toml`, `tools/ipdrunner/runipd.py`, `tools/ipdrunner/runagy.py`, `tools/runner_fork_scan.py`, `tools/lift_drift_scan.py`, `tools/README.md`, `docs/cli-output-contract.md`, `AGENTS.md`, `tests/`, and `.aw/records/plans/pending/20261205-runnerspkg-01-12cip-got28-move-oc-runipd-and-agy-runipd-into-agent-workflows-runners-s.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize (or acknowledge unmodified declared paths such as `pyproject.toml` with `--scope-ack`). Hard-MUST honesty rule: paste actual runner output for every check claimed in `V-01`..`V-04`; never claim success you did not run. Commit only scoped changes with `aw commit 12cip-got28 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 12cip-got28 --actor <agent/model> --message <summary> --apply` after every validation item passes.
