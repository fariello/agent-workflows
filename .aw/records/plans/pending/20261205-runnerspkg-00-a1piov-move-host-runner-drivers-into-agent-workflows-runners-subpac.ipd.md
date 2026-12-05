---
id: a1piov
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/a1piov.jsonl; use `aw show a1piov`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Move host runner drivers into agent_workflows/runners subpackage with runner parity

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `h8nr6q` (`Move host runner drivers into agent_workflows/runners/<host>.py subpackage`) across two sequential child plans so that: (1) `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` move into `agent_workflows/runners/{oc,agy}.py` with immediate removal of the legacy root modules, and (2) the remaining unique capabilities of `agent_workflows/agy_run.py` (`--add-dir`, same-session Turn-2 prompt audit, and Antigravity's benign `write_to_file` rejection downgrade) are ported for runner parity before removing `agent_workflows/agy_run.py` and its legacy wrappers. This Set lands before Set `kirorunner` (`wt8vnk`..`gct15n`) so Kiro lands directly at `agent_workflows/runners/kiro.py`.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set runnerspkg children

- [ ] E-01 CONFIRM 4y1cs3 REACHED executed
  - Depends on: none
  - Expected outcome: Child `4y1cs3` moves `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` into `agent_workflows/runners/oc.py` and `agent_workflows/runners/agy.py`, deletes both legacy root modules without compatibility shims, updates all internal imports, analytics/viewer/profile/reachability registrations, and tests, and proves the built wheel imports both modules cleanly.
  - Execution state: pending
- [ ] E-02 CONFIRM 468le0 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `468le0` packages the prompt-audit templates in `agent_workflows/data/`, ports repeatable `--add-dir` and Turn-2 prompt audit (`--audit` and `--verify-only`) across `agent_workflows/runner_shared.py`, `agent_workflows/runners/agy.py`, and `agent_workflows/runners/oc.py`, ports Antigravity's `_is_sandboxed_repo_write_rejection` downgrade into `agent_workflows/runners/agy.py`, removes `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and `tools/awphysical/agy-*.md`, updates `agent_workflows/compat_migration.py`, and validates the whole Set.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `4y1cs3` | `20261205-runnerspkg-01-4y1cs3-move-oc-runipd-and-agy-runipd-into-agent-workflows-runners-s.ipd.md` | Moves `oc_runipd.py` and `agy_runipd.py` to `agent_workflows/runners/{oc,agy}.py`, deletes legacy root files, updates all imports and observability/reachability wiring, and verifies wheel packaging. | none |
| 02 | `468le0` | `20261205-runnerspkg-02-468le0-port-agy-run-capabilities-across-runners-and-remove-legacy-a.ipd.md` | Ports `--add-dir`, shared Turn-2 prompt audit, and Antigravity `write_to_file` downgrade for runner parity, removes `agent_workflows/agy_run.py` and legacy wrappers, and runs whole-Set validation. | 01 |

```mermaid
flowchart LR
    B["Backlog h8nr6q"] --> C1["01 4y1cs3 (runners/oc.py & runners/agy.py)"]
    C1 --> C2["02 468le0 (runner parity port & remove agy_run.py)"]
    C2 --> K["Downstream Set kirorunner (rgyb50 -> j3qvfz -> gct15n)<br/>lands directly at agent_workflows/runners/kiro.py"]
```

## Completion criteria (the whole Set is done only when)

- `agent_workflows/runners/__init__.py`, `agent_workflows/runners/oc.py`, and `agent_workflows/runners/agy.py` exist, `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` are deleted with zero remaining imports, and a built wheel imports both modules cleanly. Owner: `4y1cs3`.
- Historical run records (`driver.id = "oc_runipd"` / `"agy_runipd"`, `driver.path = ".../oc_runipd.py"` / `".../agy_runipd.py"`) and new run records (`driver.path = ".../runners/oc.py"` / `".../runners/agy.py"`) both attribute cleanly across analytics, run viewer, `aw-profile`, and reachability checks. Owner: `4y1cs3`.
- Repeatable `--add-dir <DIR>` and shared same-session Turn-2 prompt audit (`--audit`, `--verify-only`) work across both `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py`, and Antigravity's benign `write_to_file` rejection downgrade works in `agent_workflows/runners/agy.py`. Owner: `468le0`.
- `agent_workflows/agy_run.py`, `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` prompt files are removed with `agent_workflows/compat_migration.py` updated to `STATUS_REMOVED`, and the full repository test, type-check, and hygiene gates pass. Owner: `468le0`.

## Cross-IPD validation

- Child `468le0` modifies `agent_workflows/runners/agy.py` and `agent_workflows/runners/oc.py` created by child `4y1cs3` and proves that zero references to `agent_workflows/oc_runipd.py`, `agent_workflows/agy_runipd.py`, or `agent_workflows/agy_run.py` remain in runtime code or active tests. Owner: `468le0`.
- Child `468le0` runs the whole-Set test suite (`python3 -m pytest`, `make test-all`), static type gate (`make typecheck`), wheel import smoke test, `aw check all --agent`, and `aw sanitize --agent` after both children land. Owner: `468le0`.

## Deferred / out of scope (with reason)

- Migrating shared runner support modules (`runner_shared.py`, `runner_profiles.py`, `runner_stop.py`, `runner_shutdown.py`, `runners_monitor.py`) into `agent_workflows/runners/` is excluded from this Set so the host-driver relocation and `agy_run.py` retirement stay bounded (per `h8nr6q` Requirement 5).
  - Carrier-Declined: keep shared runner modules at their current package paths in this Set; relocate them only in a separate follow-up if needed.
- Implementing the Kiro driver at `agent_workflows/runners/kiro.py` (with `--add-dir` and `aw kiro prompt` Turn-2 audit parity) is owned by Set `kirorunner` (`wt8vnk`, `rgyb50`, `j3qvfz`, `gct15n`), which depends on `executed:4y1cs3` and `executed:468le0`.
  - Carrier: wt8vnk

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code or tests.
- Under-scope: none. Every delivery obligation of this Set (`h8nr6q` Requirements 1 through 5 and maintainer rulings `OQ-01` and `OQ-02`) is assigned to a child row in `## Child IPDs, sequence, and dependencies` (`4y1cs3` or `468le0`). Downstream Kiro delivery is deferred to Set `kirorunner` (`Carrier: wt8vnk` above), whose plan dependencies on `4y1cs3` and `468le0` were already recorded during graduation (no child of this Set edits `kirorunner`).

## Required tests / validation

This orchestrator runs no tests directly. Child `468le0` performs whole-Set validation (`python3 -m pytest`, `make test-all`, `make typecheck`, built-wheel import check, `aw check all --agent`, and `aw sanitize --agent`) after both children land.

## Open questions

### OQ-01: Should compatibility shims remain at `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` (`h8nr6q` Requirement 2)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-05 by maintainer ruling: remove `agent_workflows/oc_runipd.py` and `agent_workflows/agy_runipd.py` immediately without compatibility shims, and update all internal imports across `agent_workflows/`, `tools/ipdrunner/`, and `tests/` to `agent_workflows.runners.oc` and `agent_workflows.runners.agy`. Historical run records stay readable via `driver.id` and `DRIVER_GENERATIONS`.

### OQ-02: How should `agent_workflows/agy_run.py` be dispositioned (`h8nr6q` Requirement 3)?

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: RESOLVED 2026-12-05 by maintainer ruling: remove `agent_workflows/agy_run.py` completely (no shim, no alias, remove `aw agy exec`, `tools/agy_run.py`, `tools/antigravity_execute_ipd.py`, and the six `tools/awphysical/agy-*.md` files) after porting its three unique capabilities (`--add-dir`, Turn-2 same-session prompt audit `--audit`/`--verify-only`, and Antigravity's `_is_sandboxed_repo_write_rejection` downgrade) across `runners/agy.py`, `runners/oc.py`, and (in Set `kirorunner`) `runners/kiro.py` for runner parity.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Paste `aw show 4y1cs3` (or `aw ipd board --set runnerspkg`) confirming child `4y1cs3` reached `executed` under `.aw/records/plans/executed/` with V-01..V-04 evidence recorded (subpackage move, legacy removal, observability/reachability updates, and wheel import check).
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Paste `aw show 468le0` (or `aw ipd board --set runnerspkg`) confirming child `468le0` reached `executed` under `.aw/records/plans/executed/` with V-01..V-05 evidence recorded (`--add-dir`, Turn-2 prompt audit, `write_to_file` downgrade, `agy_run.py` removal, `compat_migration.py` update, and full-Set validation).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage a1piov` records that every parent obligation is child-covered. All open questions (`OQ-01` and `OQ-02`) are resolved. Scope fence (declared in `.aw/records/meta/a1piov.jsonl`): `.aw/records/plans/pending/20261205-runnerspkg-00-a1piov-move-host-runner-drivers-into-agent-workflows-runners-subpac.ipd.md`; do not expand scope casually, and justify any required edit outside the declared paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for any verification claimed in `V-01`..`V-02`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit a1piov -- <paths>`. Do not push. Under a managed runner, the runner retires this orchestrator automatically once both children in `## Child IPDs, sequence, and dependencies` are `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize a1piov --actor <agent/model> --message <summary> --apply` after both children are `executed` and every validation item passes.
