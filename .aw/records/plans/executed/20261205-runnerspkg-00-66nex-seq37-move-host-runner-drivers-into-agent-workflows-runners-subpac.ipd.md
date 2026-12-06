---
id: 66nex-seq37
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/66nex-seq37.jsonl; use `aw show 66nex-seq37`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move host runner drivers into agent_workflows/runners subpackage with runner parity

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `69qij-jeg18` (`Move host runner drivers into agent_workflows/runners/<host>.py subpackage`) across two sequential child Implementation Plan Documents (IPDs) so that: (1) `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` move into `agent_workflows/runners/{oc,agy}.py` with immediate removal of the legacy root modules, and (2) the remaining unique capabilities of `agent_workflows/agy_run.py` (`--add-dir`, same-session Turn-2 prompt audit, and Antigravity's benign `write_to_file` rejection downgrade) are ported for runner parity before removing `agent_workflows/agy_run.py` and its legacy wrappers. This Set lands before downstream Set `kirorunner` (`12vif-had28`, `91nus-hir44`, `92tab-hes52`, `36gad-muc32`) so Kiro lands directly at `agent_workflows/runners/kiro.py`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set runnerspkg children

- [ ] E-01 CONFIRM 12cip-got28 REACHED executed
  - Depends on: none
  - Expected outcome: Child `12cip-got28` creates a lightweight, import-free `agent_workflows/runners/__init__.py`, moves `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` into `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`, deletes both legacy root modules without compatibility shims, updates all internal imports, analytics/viewer/profile/reachability registrations, tool scanners, active docs, and tests, and proves a freshly built wheel imports both modules cleanly outside the repository checkout.
  - Execution state: pending
- [ ] E-02 CONFIRM 15ceh-vom86 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `15ceh-vom86` packages the host-neutral, project-agnostic prompt-audit template (`agent_workflows/data/prompt-audit.md`), ports repeatable `--add-dir` and shared Turn-2 prompt audit (`--audit` and `--verify-only`) across `agent_workflows/runner_shared.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/lane_containment.py`, ports Antigravity's `agent_workflows/agy_run.py::_is_sandboxed_repo_write_rejection` downgrade (with fail-closed exit-0 terminal result classification) into `agent_workflows/runners/agy.py::run_agy_turn`, removes `agent_workflows/agy_run.py`, the `aw agy exec` command-line interface (CLI) subcommand, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and `tools/awphysical/agy-*.md`, updates `agent_workflows/command_surface.py` and `agent_workflows/compat_migration.py`, and validates the whole Set.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `12cip-got28` | `20261205-runnerspkg-01-12cip-got28-move-oc-runipd-and-agy-runipd-into-agent-workflows-runners-s.ipd.md` | Moves `oc_runipd.py` and `agy_runipd.py` to `agent_workflows/runners/{oc,agy}.py`, deletes legacy root files, updates all imports, observability/reachability wiring, tools, and tests, and verifies out-of-checkout wheel packaging. | none |
| 02 | `15ceh-vom86` | `20261205-runnerspkg-02-15ceh-vom86-port-agy-run-capabilities-across-runners-and-remove-legacy-a.ipd.md` | Ports `--add-dir`, shared Turn-2 prompt audit, and Antigravity `write_to_file` downgrade for runner parity, removes `agent_workflows/agy_run.py` and legacy wrappers, updates `command_surface.py`/`compat_migration.py`, and runs whole-Set validation. | 01 |

```mermaid
flowchart LR
    B["Backlog 69qij-jeg18"] --> C1["01 12cip-got28 (runners/oc.py & runners/agy.py)"]
    C1 --> C2["02 15ceh-vom86 (runner parity port & remove agy_run.py)"]
    C2 --> K["Downstream Set kirorunner (91nus-hir44 -> 92tab-hes52 -> 36gad-muc32)<br/>lands directly at agent_workflows/runners/kiro.py"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/runners/__init__.py` (import-free), `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` exist, `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` are deleted with zero remaining live imports or patch targets, and a built wheel imports both modules cleanly outside the repository checkout. Owner: `12cip-got28`.
- Historical run records (`driver.id = "oc_runipd"` / `"agy_runipd"`, `driver.path = ".../oc_runipd.py"` / `".../agy_runipd.py"`) and new run records (`driver.path = ".../runners/oc.py"` / `".../runners/agy.py"`) both attribute cleanly across analytics, run viewer, `aw-profile`, and reachability checks. Owner: `12cip-got28`.
- Repeatable `--add-dir <DIR>` and shared same-session Turn-2 prompt audit (`--audit`, `--verify-only`, loading `agent_workflows/data/prompt-audit.md`) work across both `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py`, and Antigravity's exit-0 terminal result classification with benign `write_to_file` rejection downgrade works in `agent_workflows/runners/agy.py::run_agy_turn`. Owner: `15ceh-vom86`.
- `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files are removed with `agent_workflows/command_surface.py` cleaned (keeping top-level `aw exec` intact) and `agent_workflows/compat_migration.py` updated to `STATUS_REMOVED`, and the full repository test, type-check, and hygiene gates pass. Owner: `15ceh-vom86`.

## Cross-IPD validation

- Child `12cip-got28` proves zero live module imports, `mock.patch` targets, or CLI invocations of `agent_workflows.oc_runipd` or `agent_workflows.agy_runipd` remain across `agent_workflows/`, `tools/`, and `tests/` (preserving only historical `driver.path` attribution keys, pre-rename git-history lookups in `tools/lift_drift_scan.py`, and historical dual-era fixture strings). Owner: `12cip-got28`.
- Child `15ceh-vom86` builds on `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` created by child `12cip-got28`, proves zero live references to `agent_workflows.agy_run`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, or `tools/awphysical/agy-*.md` remain outside the explicit `STATUS_REMOVED` compatibility-contract row and its test, and runs the whole-Set test suite (`python3 -m pytest`, `make test-all`), static type gate (`make typecheck`), out-of-checkout wheel import smoke test, `aw check all --agent`, and `aw sanitize --agent` after both children land. Owner: `15ceh-vom86`.

## Deferred / out of scope (with reason)

- Migrating shared runner support modules (`runner_shared.py`, `runner_profiles.py`, `runner_stop.py`, `runner_shutdown.py`, `runners_monitor.py`) into `agent_workflows/runners/` is excluded from this Set so the host-driver relocation and `agy_run.py` retirement stay bounded (per backlog item `69qij-jeg18` Requirement 5).
  - Carrier-Declined: keep shared runner modules at their current package paths in this Set; relocate them only in a separate follow-up if needed.
- Implementing the Kiro driver at `agent_workflows/runners/kiro.py` (with `--add-dir` and `aw kiro prompt` Turn-2 audit parity) is owned by downstream Set `kirorunner` (`12vif-had28`, `91nus-hir44`, `92tab-hes52`, `36gad-muc32`), which depends on `executed:12cip-got28` and `executed:15ceh-vom86`.
  - Carrier: 12vif-had28

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code or tests.
- Under-scope: none. Every delivery obligation of this Set (`69qij-jeg18` Requirements 1 through 5 and maintainer rulings `OQ-01` and `OQ-02`) is assigned to a child row in `## Child IPDs, sequence, and dependencies` (`12cip-got28` or `15ceh-vom86`). Downstream Kiro delivery is deferred to Set `kirorunner` (`Carrier: 12vif-had28` above), whose plan dependencies on `12cip-got28` and `15ceh-vom86` were already recorded during graduation (no child of this Set edits `kirorunner`).

## Required tests / validation

This orchestrator runs no tests directly. Child `15ceh-vom86` performs whole-Set validation (`python3 -m pytest`, `make test-all`, `make typecheck`, out-of-checkout built-wheel import check, `aw check all --agent`, and `aw sanitize --agent`) after both children land.

## Open questions

### OQ-01: Should compatibility shims remain at `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` (`69qij-jeg18` Requirement 2)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-05 by maintainer ruling: remove `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` immediately without compatibility shims, and update all internal imports across `agent_workflows/`, `tools/`, and `tests/` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`. Historical run records stay readable via `driver.id` and `agent_workflows/run_analytics_sources.py::DRIVER_GENERATIONS`.

### OQ-02: How should `agent_workflows/agy_run.py` be dispositioned (`69qij-jeg18` Requirement 3)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-05 by maintainer ruling: remove `agent_workflows/agy_run.py` completely (no shim, no alias, remove `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` files) after porting its three unique capabilities (`--add-dir`, Turn-2 same-session prompt audit `--audit`/`--verify-only`, and Antigravity's `agent_workflows/agy_run.py::_is_sandboxed_repo_write_rejection` downgrade) across `agent_workflows/runners/agy.py`, `agent_workflows/runners/oc.py`, and (in Set `kirorunner`) `agent_workflows/runners/kiro.py` for runner parity.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 12cip-got28` (or `aw ipd board --set runnerspkg`) confirming child `12cip-got28` reached `executed` under `.aw/records/plans/executed/` with V-01..V-04 evidence recorded (subpackage move, import-free `__init__.py`, legacy removal, observability/reachability/scanner updates, and out-of-checkout wheel import check).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 15ceh-vom86` (or `aw ipd board --set runnerspkg`) confirming child `15ceh-vom86` reached `executed` under `.aw/records/plans/executed/` with V-01..V-05 evidence recorded (`--add-dir`, Turn-2 prompt audit, exit-0 result / `write_to_file` downgrade, `agy_run.py` removal, `command_surface.py`/`compat_migration.py` updates, and full-Set validation).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage 66nex-seq37` records that every parent obligation is child-covered. All open questions (`OQ-01` and `OQ-02`) are resolved. Scope fence (declared in `.aw/records/meta/66nex-seq37.jsonl`): `.aw/records/plans/pending/20261205-runnerspkg-00-66nex-seq37-move-host-runner-drivers-into-agent-workflows-runners-subpac.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for any verification claimed in `V-01`..`V-02`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 66nex-seq37 -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator automatically once both children in `## Child IPDs, sequence, and dependencies` are `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 66nex-seq37 --actor <agent/model> --message <summary> --apply` after both children are `executed` and every validation item passes.
