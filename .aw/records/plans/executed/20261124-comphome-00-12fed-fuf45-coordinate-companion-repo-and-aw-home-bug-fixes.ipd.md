---
id: 12fed-fuf45
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/12fed-fuf45.jsonl; use `aw show 12fed-fuf45`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate companion repo and AW_HOME bug fixes

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

A targeted `/assess-bugs` audit across `agent_workflows/` scoped strictly to companion `aw` repositories (`records_backend == "companion"`) and `~/.aw/` (`AW_HOME` / `records_backend == "home"` / `clean-delta`) identified 55 verified, open bugs (excluding issues already fixed in commits `b77c6ef43`, `70f911304`, and `c8a130148`, and excluding `emit_index_write_result` deleted in `19bip-xat53`). These span six architectural layers: core storage/context/placement switching, installer and policy persistence, metadata/selectors/self-commit locking, CLI record verbs and attention/check engine, pre-commit hooks and run monitoring, and runner execution/question inbox/`~/.aw/` lanes.

## Scope

Coordinate six right-sized child IPDs (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) that remediate every confirmed companion and `~/.aw/` bug with behavioral regression coverage. This orchestrator performs no code edits of its own and retires once all six children reach `executed/`.

## Goal

Remediate all 55 confirmed companion-repository and `~/.aw/` (`AW_HOME`) bugs found by `/assess-bugs` through six focused, parallelizable child IPDs with full behavioral test coverage.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Confirm all child IPDs reach executed

- [ ] E-01 CONFIRM 88tus-jaw51 REACHED executed
  - Depends on: none
  - Expected outcome: `aw find plans 88tus-jaw51` reports `88tus-jaw51` under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-02 CONFIRM 79yok-goh99 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 79yok-goh99` reports `79yok-goh99` under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-03 CONFIRM 15nar-jad44 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 15nar-jad44` reports `15nar-jad44` under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-04 CONFIRM 80cix-juv94 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 80cix-juv94` reports `80cix-juv94` under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-05 CONFIRM 16kuf-fet40 REACHED executed
  - Depends on: E-01
  - Expected outcome: `aw find plans 16kuf-fet40` reports `16kuf-fet40` under `.aw/records/plans/executed/`.
  - Execution state: pending

- [ ] E-06 CONFIRM 75yov-gej68 REACHED executed
  - Depends on: E-01, E-03, E-05
  - Expected outcome: `aw find plans 75yov-gej68` reports `75yov-gej68` under `.aw/records/plans/executed/`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | ID | Filename | Summary | Depends on |
|---:|---|---|---|---|
| 01 | `88tus-jaw51` | `20261124-comphome-01-88tus-jaw51-fix-companion-and-aw-home-core-storage-context-placement-swi.ipd.md` | Fix core storage, `AW_HOME` unification, companion security/local.json sync, placement-switch rollback, `record_placement`, `artifact_core.git_mv`, and `project_layout`. | `none` |
| 02 | `79yok-goh99` | `20261124-comphome-02-79yok-goh99-fix-installer-clean-delta-hijack-companion-project-policy-di.ipd.md` | Fix `engine._clean_delta_home_trees` hijack, `public-target-private-companion` policy/attachment gaps (`install_wizard`, `project_context`, `project_schema`, `placement_switch`), `aw install --diff`, local-lane migration crash, and `leak_sanitizer` allowlist path. | `executed:88tus-jaw51` |
| 03 | `15nar-jad44` | `20261124-comphome-03-15nar-jad44-fix-metadata-selectors-self-commit-routing-companion-locking.ipd.md` | Fix `status_set` self-commit routing, `commit_lock` vs `ipd_lifecycle` companion locking, finalize staged-lane/worktree/runs fixes, `selectors` records-relative paths, and `artifact_meta._git_target_root` (legacy `write_legacy`/`load_legacy_artifact` retired by `m0001` `5079765c0`). | `executed:88tus-jaw51` |
| 04 | `80cix-juv94` | `20261124-comphome-04-80cix-juv94-fix-rename-archive-partition-attention-board-search-and-chec.ipd.md` | Fix `aw rename`, `aw group`, `aw archive`, `aw partition`, `aw ipd board`, `aw search`, `attention.scan` `.data/` and path-join bugs, `plan_readiness`, `artifact_refs`, `ipd_authoring`, and `check_engine` logical-path rules. | `executed:88tus-jaw51` |
| 05 | `16kuf-fet40` | `20261124-comphome-05-16kuf-fet40-fix-pre-commit-hooks-staged-gates-runners-monitor-run-viewer.ipd.md` | Fix companion pre-commit hooks (`executed_transition_gate`, `meta_log_append_gate`, `ipd_dependency_statement_gate`, staged `check_engine` gates), `runners_monitor`, `run_viewer`, `checkup`, `attention.inbox_waiting`, `set_records`, and clean-delta `aw adopt` inbox. | `executed:88tus-jaw51` |
| 06 | `75yov-gej68` | `20261124-comphome-06-75yov-gej68-fix-runner-question-inbox-untooled-finalize-gate-backlog-clo.ipd.md` | Fix `consume_answers` companion/home commit rollback, untooled `executed/` move gate bypass, `process_backlog_close`, `read_zero_work_evidence`, companion review/carrier helpers, and `~/.aw/` (`home`) lane staging/routing/merge guard. | `executed:88tus-jaw51`, `executed:15nar-jad44`, `executed:16kuf-fet40` |

```mermaid
flowchart LR
  C01["01 88tus-jaw51: Core storage & context"]
  C02["02 79yok-goh99: Installer & leak allowlist"]
  C03["03 15nar-jad44: Metadata, commits & finalize"]
  C04["04 80cix-juv94: CLI verbs, attention & check_engine"]
  C05["05 16kuf-fet40: Hooks, staged gates & monitors"]
  C06["06 75yov-gej68: Runner, inbox, backlog close & home lanes"]
  C01 --> C02
  C01 --> C03
  C01 --> C04
  C01 --> C05
  C01 --> C06
  C03 --> C06
  C05 --> C06
```

## Completion criteria (the whole Set is done only when)

- Every child IPD in `## Child IPDs, sequence, and dependencies` (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) is in `.aw/records/plans/executed/` with `status: executed` (verified via `aw show <id6>` and front-matter mirror) and all `V-*` checks passing.
- Each child IPD landed with behavioral regression coverage (zero code-pinning source-inspection tests), passing targeted `pytest` suites (including `-m ""` for `slow`-marked suites in `88tus-jaw51` and `79yok-goh99`) and the bare core-tier `python3 -m pytest` merge gate, clean `mypy` on its modified modules, and clean `aw sanitize --agent`.
- This orchestrator performs no code edits of its own and retires automatically once all six children are `executed`.

## Cross-IPD validation

- Order 01 (`88tus-jaw51`) establishes the unified `AW_HOME` resolver, companion `.gitignore`/`local.json` sync, and `git_mv` primitives required by Orders 02-06.
- Orders 02 (`79yok-goh99`), 03 (`15nar-jad44`), 04 (`80cix-juv94`), and 05 (`16kuf-fet40`) validate independently after `88tus-jaw51` lands.
- Order 06 (`75yov-gej68`) validates end-to-end companion and `~/.aw/` (`home`) runner execution, question inbox, backlog close, and lane containment after `88tus-jaw51`, `15nar-jad44`, and `16kuf-fet40` land.

## Project conventions discovered (Step 0)

- Run record lives locally (gitignored) under `.aw/workflow-artifacts/assess-bugs/20261124-213000/`.
- Each child IPD is reviewed at `complex` depth with behavioral regression tests only (no code-pinning source-inspection tests): Order 03 (`15nar-jad44`) carries `- Size assessment: standard`, while Orders 01 (`88tus-jaw51`), 02 (`79yok-goh99`), 04 (`80cix-juv94`), 05 (`16kuf-fet40`), and 06 (`75yov-gej68`) carry `- Size assessment: exception` with documented cohesion rationales under `IPD-Z603`.
- Runner retirement retires this orchestrator automatically once all six children in `## Child IPDs, sequence, and dependencies` are `executed` on disk.

## Findings

Summary of the 55 confirmed companion and `~/.aw/` bugs by child owner (full catalog in `.aw/workflow-artifacts/assess-bugs/20261124-213000/findings.csv`):
- `88tus-jaw51` (Order 01): 14 bugs in `agent_workflows/project_context.py`, `agent_workflows/config.py`, `agent_workflows/project_registry.py`, `agent_workflows/storage.py`, `agent_workflows/placement_switch.py`, `agent_workflows/record_placement.py`, `agent_workflows/artifact_core.py`, and `agent_workflows/project_layout.py`.
- `79yok-goh99` (Order 02): 6 bugs in `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, `agent_workflows/project_context.py`, `agent_workflows/project_schema.py`, `agent_workflows/placement_switch.py`, and `agent_workflows/leak_sanitizer.py`.
- `15nar-jad44` (Order 03): 9 bugs in `agent_workflows/status_set.py`, `agent_workflows/git_commit_helper.py`, `agent_workflows/commit_lock.py`, `agent_workflows/ipd_lifecycle.py`, `agent_workflows/selectors.py`, and `agent_workflows/artifact_meta.py` (with two legacy helpers in bug 9, `write_legacy` and `load_legacy_artifact`, retired by `m0001` commit `5079765c0`, leaving `_git_target_root` and the other 8 bugs live).
- `80cix-juv94` (Order 04): 9 bugs in `agent_workflows/artifact_rename.py`, `agent_workflows/research_refs.py`, `agent_workflows/plans_archive.py`, `agent_workflows/research_archive.py`, `agent_workflows/partition.py`, `agent_workflows/attention.py`, `agent_workflows/plan_readiness.py`, `agent_workflows/artifact_refs.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_authoring.py`, and `agent_workflows/cli.py`.
- `16kuf-fet40` (Order 05): 8 bugs in `agent_workflows/hooks/executed_transition_gate.py`, `agent_workflows/hooks/meta_log_append_gate.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/check_engine.py`, `agent_workflows/runners_monitor.py`, `agent_workflows/run_viewer.py`, `agent_workflows/checkup.py`, `agent_workflows/artifact_adopt.py`, `agent_workflows/attention.py`, and `agent_workflows/set_records.py`.
- `75yov-gej68` (Order 06): 9 bugs in `agent_workflows/runner_shared.py`, `agent_workflows/question_inbox.py`, `agent_workflows/review_findings.py`, `agent_workflows/lane_containment.py`, and `agent_workflows/ipd_lifecycle.py`.

*(Note: 5 overlapping bugs reported across subagents were deduplicated; 5 companion lane production/staging bugs were already fixed in commit `c8a130148`; 1 deleted function `emit_index_write_result` was removed by `19bip-xat53`.)*

## Proposed changes (ordered, validatable)

1. Execute Order 01 (`88tus-jaw51`) first to establish unified `AW_HOME`, companion `.gitignore`/`local.json`, and `git_mv` primitives.
2. Execute Orders 02 (`79yok-goh99`), 03 (`15nar-jad44`), 04 (`80cix-juv94`), and 05 (`16kuf-fet40`) in parallel once `88tus-jaw51` lands.
3. Execute Order 06 (`75yov-gej68`) once `88tus-jaw51`, `15nar-jad44`, and `16kuf-fet40` land.
4. Retire `12fed-fuf45` once all six children are `executed`.

## Deferred / out of scope (with reason)

- Backlog `76wuk-xij49` (`aw backlog new --apply` state lock in `tracked`+`home` fixture) is already carried by existing plan `28reh-guc14`.
  - Carrier: 28reh-guc14
  - Carrier-Evidence: .aw/records/plans/executed/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md
- Backend-agnostic `agent_workflows/artifact_meta.py::check_freshness` `ReleaseResolution` attribute mismatch (`rel_outcome.status`/`rel_outcome.candidates` vs `agent_workflows/releases.py::ReleaseResolution` fields `outcome`/`paths`) is outside the companion/`~/.aw/` scope of this assessment (and `88tus-jaw51` explicitly declined carrying it); tracked by open backlog item `31bed-fub55`.
  - Carrier: 31bed-fub55

## Scope check

- Over-scope: none; orchestrator touches only its own plan file and delegates all code edits to Orders 01-06.
- Under-scope: none; all 55 confirmed companion and `~/.aw/` bugs are assigned to concrete child IPDs.

## Required tests / validation

Each child IPD (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) runs its own targeted `python3 -m pytest` suites (including `-m ""` for `slow`-marked suites in `88tus-jaw51` and `79yok-goh99`), the bare core-tier `python3 -m pytest` merge gate, `mypy` on its modified modules, and `aw sanitize --agent`. This orchestrator runs no tests of its own.

## Spec / documentation sync

No spec or user-doc edit is required for this orchestrator or its six reviewed children. During `/plan-review`, all six children (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) checked the governing specs and user docs (including `ARCHITECTURE.md#Storage Policies and Presets` and `README.md#Placement Presets and Storage Backends` for `79yok-goh99`'s resolved `OQ-02`, plus `docs/cli-output-contract.md` and specs `37jip-mej96`, `44hej-nac64`, `45xew-rij49`, `76hik-sih74`, `21bis-mex58`, and `50wuq-buw14`) and confirmed that the fixes restore documented behavior without changing public contracts.

## Open questions

### OQ-01: Canonical default for `AW_HOME` when `XDG_CONFIG_HOME` is set (`88tus-jaw51`)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: `project_context.get_default_aw_home` currently uses `$XDG_CONFIG_HOME/agent-workflows` when `XDG_CONFIG_HOME` is set, whereas `config.get_aw_home` and `project_registry.find_project` always default to `~/.aw`. Order 01 (`88tus-jaw51`) should confirm during `/plan-review` whether to standardize on `~/.aw` (with legacy XDG fallback/warning if existing data is detected) or honor `XDG_CONFIG_HOME` across all three modules. RESOLVED 2026-11-24 by the user via /askme: Always default AW_HOME to ~/.aw, ignoring XDG_CONFIG_HOME (detect and warn if legacy project data already exists under $XDG_CONFIG_HOME/agent-workflows). No reason was given.

### OQ-02: Target-repo tracking policy for `.aw/config/project.json` in `public-target-private-companion` (`79yok-goh99`)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: `install_wizard.get_preset_defaults` sets `config_project="companion-git"`, `project_context` derives `IGNORED`, and `.aw/.gitignore` leaves `/config/project.json` unignored so fresh installs leave `.aw/config/project.json` untracked in the target repo. Order 02 (`79yok-goh99`) should confirm during `/plan-review` whether `.aw/config/project.json` should be `target-git` (committed in target repo) or ignored/stored in the companion repo. RESOLVED 2026-11-24 by the user via /askme: Keep project.json at <target>/.aw/config/project.json and track it in the target repo (target-git). No reason was given.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw find plans 88tus-jaw51` showing `88tus-jaw51` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw find plans 79yok-goh99` showing `79yok-goh99` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw find plans 15nar-jad44` showing `15nar-jad44` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw find plans 80cix-juv94` showing `80cix-juv94` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw find plans 16kuf-fet40` showing `16kuf-fet40` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: paste `aw find plans 75yov-gej68` showing `75yov-gej68` under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract:
1. **Approval & prerequisite gate:** This orchestrator retires only after human approval (`status: approved`, recorded with `aw ipd set approved 12fed-fuf45 --by-human`) and after all six children (`88tus-jaw51`, `79yok-goh99`, `15nar-jad44`, `80cix-juv94`, `16kuf-fet40`, `75yov-gej68`) reach `.aw/records/plans/executed/` with `status: executed` and passing validation. Both `OQ-01` and `OQ-02` are resolved by the maintainer (`2026-11-24`).
2. **Scope fence:** `scope_paths` (recorded in `.aw/records/meta/12fed-fuf45.jsonl`, inspected with `aw show 12fed-fuf45`) declares only `.aw/records/plans/pending/20261124-comphome-00-12fed-fuf45-coordinate-companion-repo-and-aw-home-bug-fixes.ipd.md`; this orchestrator performs no source-code edits of its own. Any unexpected out-of-scope edit or omitted declared path in a standalone retirement must be justified via `--scope-reason` / `--scope-ack` at finalize time.
3. **Validation honesty (hard MUST):** In any standalone retirement, every `V-01..V-06` entry MUST paste the actual command output of `aw find plans <id6>` showing the child under `.aw/records/plans/executed/`. Never mark a `V-*` item `pass` from memory or without real output.
4. **Commit & push hygiene:** Any standalone commit MUST be path-scoped via `aw commit 12fed-fuf45 -- <paths>` (never `git add -A` or `-a`), and MUST NEVER push, tag, or release.
5. **Lifecycle transition (conditional ownership):** When run under a runner (`aw oc run` / `aw agy run`), the runner retires this orchestrator automatically to `.aw/records/plans/executed/` once all six children are `executed` on disk, spending no agent turn; do NOT hand-run `git mv` into `executed/`. In a standalone (non-runner) retirement after all six children are `executed`, run `aw ipd finalize 12fed-fuf45` rather than hand-moving files.
