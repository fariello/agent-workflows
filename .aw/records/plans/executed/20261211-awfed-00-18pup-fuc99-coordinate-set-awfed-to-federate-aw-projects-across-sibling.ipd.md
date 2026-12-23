---
id: 18pup-fuc99
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/18pup-fuc99.jsonl; use `aw show 18pup-fuc99`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set awfed to federate AW projects across sibling repositories

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate seven child Implementation Plan Documents (IPDs) in Set `awfed` to graduate open backlog item `41gun-meg27`, enabling read-only federation across sibling agent-workflows (AW) repositories with portable federation names, automatic install registration, project-qualified `Item-Dependencies`, qualified orchestrator child tracking, multi-project `aw attention`, and cross-host runner integration (requirements R1 through R7, decisions D1 through D12, and acceptance evidence steps 1 through 16).
Child `43rup-tad23` (Order 01) adds the portable and machine-local federation config schema, `ProjectRegistryEntry.federation_name` and prune helpers, read-only 3-tier peer resolver (`agent_workflows/federation.py`), and git-plumbing ref artifact reader.
Child `70qiz-veg50` (Order 02) wires idempotent AW_HOME registry registration into `aw install`, adds `--name` and `--no-register`, adds `aw config` federation setters with D8(b) backend guards, and adds `aw project list [--prune]` and `aw project peers [--public]`.
Child `88nir-mam44` (Order 03) extends `Item-Dependencies` grammar with optional project qualifiers, implements the shared lazy federated dependency evaluator with `undeclared-peer`, `unavailable`, `ambiguous-peer`, `--require-peers`, D4/D8(b) config checks, and D9 self-qualification normalization across `aw check`, `aw ipd lint`, and `aw ipd dependencies set`.
Child `92zed-meq66` (Order 04) extends orchestrator `CONFIRM <name>/<id6> REACHED <status>` rows and `## Child IPDs` table IDs, updates IPD-S408 readiness and coverage recognition for qualified children, and surfaces peer children read-only in `aw ipd board` and `aw ipd execute-set`.
Child `46gay-suz87` (Order 05) adds `aw attention --federation`, `--projects`, `--check-peers`, and `--public` with `QualifiedId(project, id6)` dependency depths, collision-safe cycle detection, unavailable peer headers, and JSON `project` and `peers` fields.
Child `71nib-dif59` (Order 06) integrates qualified dependency preflight, peer-ref satisfaction gating, `--allow-unavailable-peers '<why>'` recorded in `aw runs`, federated orchestrator retirement refusals (`peer-children-unfinished`, `peer-unavailable`), and run-start qualified-dependency reporting across `runner_shared.py` and host runners (`oc`, `agy`, `codex`, `kiro`) with identical `aw oc run` and `aw agy run` outcomes.
Child `99boc-jij54` (Order 07) updates CLI documentation, plan README, and shell completions, authors the normative federation specification (`to-review`), adds `tests/test_federation_e2e.py`, captures all 16 live acceptance evidence scenarios, and runs whole-Set verification across both bare `python3 -m pytest` and `make test-all`.

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set awfed children

- [ ] E-01 CONFIRM 43rup-tad23 REACHED executed
  - Depends on: none
  - Expected outcome: Child `43rup-tad23` delivers the federation policy/local config schema, `ProjectRegistryEntry.federation_name` and prune/list helpers, read-only 3-tier peer resolver (`agent_workflows/federation.py`), git-ref artifact reader, passing unit tests, and clean `mypy`, and reaches `executed`.
  - Execution state: pending

- [ ] E-02 CONFIRM 70qiz-veg50 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `70qiz-veg50` delivers `aw install` auto-registration, `--name` and `--no-register`, `aw config` federation setters with D8(b) backend guards, `aw project list [--prune]` and `aw project peers [--public]`, passing tests, and clean `mypy`, and reaches `executed`.
  - Execution state: pending

- [ ] E-03 CONFIRM 88nir-mam44 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `88nir-mam44` delivers project-qualified `Item-Dependencies` grammar, shared federated dependency resolution (`undeclared-peer`, `unavailable`, `ambiguous-peer`, `--require-peers`, D9 normalization), D4/D8(b) config checks across `aw check`, `aw ipd lint`, and `aw ipd dependencies set`, passing tests, and clean `mypy`, and reaches `executed`.
  - Execution state: pending

- [ ] E-04 CONFIRM 92zed-meq66 REACHED executed
  - Depends on: E-03
  - Expected outcome: Child `92zed-meq66` delivers qualified orchestrator `CONFIRM <name>/<id6> REACHED <status>` rows and child table IDs, updated IPD-S408 and coverage recognition, read-only peer display in `aw ipd board` and `aw ipd execute-set`, passing tests, and clean `mypy`, and reaches `executed`.
  - Execution state: pending

- [ ] E-05 CONFIRM 46gay-suz87 REACHED executed
  - Depends on: E-04
  - Expected outcome: Child `46gay-suz87` delivers `aw attention --federation`, `--projects`, `--check-peers`, and `--public` with `QualifiedId(project, id6)` dependency depths, collision safety, unavailable peer headers, JSON `project` and `peers` fields, passing tests, and clean `mypy`, and reaches `executed`.
  - Execution state: pending

- [ ] E-06 CONFIRM 71nib-dif59 REACHED executed
  - Depends on: E-05
  - Expected outcome: Child `71nib-dif59` delivers federated runner preflight, peer-ref satisfaction gating, `--allow-unavailable-peers '<why>'` recorded in `aw runs`, federated orchestrator retirement refusals (`peer-children-unfinished`, `peer-unavailable`), run-start qualified-dependency reporting, and identical `aw oc run` and `aw agy run` test parity, and reaches `executed`.
  - Execution state: pending

- [ ] E-07 CONFIRM 99boc-jij54 REACHED executed
  - Depends on: E-06
  - Expected outcome: Child `99boc-jij54` delivers updated user docs and shell completions, the normative federation specification (`to-review`), `tests/test_federation_e2e.py`, live pasted outputs for all 16 acceptance evidence scenarios, and whole-Set verification across bare `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`, and reaches `executed`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `43rup-tad23` | `20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md` | Add portable and local federation config schema, registry `federation_name` and prune helpers, read-only 3-tier peer resolver (`agent_workflows/federation.py`), and git-ref artifact reader. | none |
| 02 | `70qiz-veg50` | `20261211-awfed-02-70qiz-veg50-wire-install-auto-registration-federation-config-setters-and.ipd.md` | Wire idempotent `aw install` auto-registration, `--name` and `--no-register`, `aw config` federation setters with D8(b) guards, and `aw project list [--prune]` and `aw project peers [--public]`. | `executed:43rup-tad23` |
| 03 | `88nir-mam44` | `20261211-awfed-03-88nir-mam44-extend-item-dependencies-grammar-federated-check-and-lint-re.ipd.md` | Extend `Item-Dependencies` grammar with project qualifiers, implement shared lazy federated resolution (`undeclared-peer`, `unavailable`, `ambiguous-peer`, `--require-peers`, D9 normalization), and enforce D4/D8(b) config rules across `aw check`, `aw ipd lint`, and `aw ipd dependencies set`. | `executed:43rup-tad23, executed:70qiz-veg50` |
| 04 | `92zed-meq66` | `20261211-awfed-04-92zed-meq66-support-qualified-orchestrator-child-rows-in-lint-coverage-b.ipd.md` | Support qualified orchestrator `CONFIRM <name>/<id6> REACHED <status>` rows and child table IDs, update IPD-S408 and coverage recognition, and display peer children read-only in `aw ipd board` and `aw ipd execute-set`. | `executed:88nir-mam44` |
| 05 | `46gay-suz87` | `20261211-awfed-05-46gay-suz87-add-multi-project-aw-attention-federation-mode-with-qualifie.ipd.md` | Add `aw attention --federation`, `--projects`, `--check-peers`, and `--public` with `QualifiedId(project, id6)` dependency depths, collision safety, unavailable peer headers, and JSON `project` and `peers` fields. | `executed:92zed-meq66` |
| 06 | `71nib-dif59` | `20261211-awfed-06-71nib-dif59-integrate-federated-preflight-peer-gating-orchestrator-retir.ipd.md` | Integrate federated preflight, peer-ref satisfaction gating, `--allow-unavailable-peers '<why>'`, federated orchestrator retirement refusals, and run-start qualified-dependency reporting across `runner_shared.py` and host runners (`oc`, `agy`, `codex`, `kiro`). | `executed:92zed-meq66, executed:46gay-suz87` |
| 07 | `99boc-jij54` | `20261211-awfed-07-99boc-jij54-author-federation-specification-and-docs-and-execute-whole-s.ipd.md` | Update federation docs and shell completions, author the normative federation specification (`to-review`), add `tests/test_federation_e2e.py`, capture all 16 live acceptance evidence steps, and run bare `python3 -m pytest` plus `make test-all` on combined HEAD. | `executed:71nib-dif59` |

### Set sequence and dependency flow

```mermaid
erDiagram
    BACKLOG_41GUN_MEG27 ||--|| ORCH_18PUP_FUC99 : graduates_to
    ORCH_18PUP_FUC99 ||--o{ CHILD_43RUP_TAD23 : coordinates_order_01
    ORCH_18PUP_FUC99 ||--o{ CHILD_70QIZ_VEG50 : coordinates_order_02
    ORCH_18PUP_FUC99 ||--o{ CHILD_88NIR_MAM44 : coordinates_order_03
    ORCH_18PUP_FUC99 ||--o{ CHILD_92ZED_MEQ66 : coordinates_order_04
    ORCH_18PUP_FUC99 ||--o{ CHILD_46GAY_SUZ87 : coordinates_order_05
    ORCH_18PUP_FUC99 ||--o{ CHILD_71NIB_DIF59 : coordinates_order_06
    ORCH_18PUP_FUC99 ||--o{ CHILD_99BOC_JIJ54 : coordinates_order_07
```

```mermaid
flowchart TD
    O1["Order 01: 43rup-tad23 (schema, registry, peer resolver, git-ref reader)"] --> O2["Order 02: 70qiz-veg50 (install auto-register, config setters, aw project list/peers)"]
    O1 --> O3["Order 03: 88nir-mam44 (qualified Item-Dependencies, check/lint/setter)"]
    O2 --> O3
    O3 --> O4["Order 04: 92zed-meq66 (orchestrator rows, IPD-S408, coverage, board, execute-set)"]
    O4 --> O5["Order 05: 46gay-suz87 (aw attention --federation and QualifiedId depths)"]
    O4 --> O6["Order 06: 71nib-dif59 (runner preflight, gating, retirement, run-start report)"]
    O5 --> O6
    O6 --> O7["Order 07: 99boc-jij54 (docs, normative spec, 16-step acceptance, dual-tier tests)"]
    O7 --> Done{"All 7 children terminal on disk?"}
    Done -->|Yes| Retire["Runner retires orchestrator 18pup-fuc99 to executed"]
    Done -->|No| Hold["Orchestrator remains pending"]
```

## Completion criteria (the whole Set is done only when)

- Portable `federation` policy (`name`, `peers`, `ref`), machine-local `federation.paths`, `ProjectRegistryEntry.federation_name` and `prune_registry`, read-only 3-tier peer resolution (`local.json` > `registry.json` > sibling directory) with D4 name checks, D5 worktree collapse and `ambiguous-peer`, D8(a) `resolve_project_context` delegation, D8(b) `federation-unsupported-backend:<backend>` guards, and D6 read-only git-plumbing ref inventory are implemented and unit-tested. Owner: `43rup-tad23`.
- `aw install` auto-registers projects in `AW_HOME/config/registry.json` (warning-only on failure, opt-out via `--no-register`, explicit `--name`), `aw config` sets tracked and machine-local federation keys under D4/D8(b) guards, and `aw project list [--prune]` and `aw project peers [--public]` operate across human, `--json`, and `--agent` modes. Owner: `70qiz-veg50`.
- Project-qualified `Item-Dependencies` edges (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, `<name>/set/<setid>`) parse, round-trip, normalize self-qualification (D9), and resolve through one shared lazy federated evaluator across `aw check`, `aw ipd lint`, and `aw ipd dependencies set` with `undeclared-peer` always an error, `unavailable` warning by default and error under `--require-peers`, `ambiguous-peer` an error, and D4/D8(b) config checks enforced. Owner: `88nir-mam44`.
- Orchestrators support qualified `CONFIRM <name>/<id6> REACHED <status>` rows and qualified `## Child IPDs` IDs, IPD-S408 reports `unavailable` peer children as info rather than `child-unauthored`, the coverage gate counts work assigned to qualified children in the table (D3), and `aw ipd board` plus `aw ipd execute-set` display peer children read-only without executing them locally. Owner: `92zed-meq66`.
- `aw attention --federation`, `--projects`, `--check-peers`, and `--public` scan current and resolved peer repositories read-only, compute collision-safe `(project, id6)` dependency depths and cycles (D2), display unavailable peers in the header, emit `project` and `peers` in JSON with zero absolute paths under `--public`, and fail `--check` on peer violations only with `--check-peers`. Owner: `46gay-suz87`.
- `runner_shared.py` and host runners (`oc`, `agy`, `codex`, `kiro`) fail preflight on `undeclared-peer` and `ambiguous-peer`, evaluate qualified edges at the peer integration ref with `peer-unavailable:<name>` holds and read-only guarantees, support `--allow-unavailable-peers '<why>'` visible in `aw runs` (D7), gate orchestrator retirement on qualified peer rows (`peer-children-unfinished`, `peer-unavailable`, D3), print the run-start qualified-dependency report (R7.1), and prove identical outcomes on `aw oc run` and `aw agy run` (D12). Owner: `71nib-dif59`.
- User docs (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`), shell completions (`agent_workflows/completion.py`), and the normative federation specification (`to-review`, linked `From-Backlog: 41gun-meg27`) are written, `tests/test_federation_e2e.py` passes, all 16 acceptance evidence scenarios are pasted from live scratch runs, and combined HEAD passes both bare `python3 -m pytest` and `make test-all` (D12), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `99boc-jij54`.

## Cross-IPD validation

- Orders 01 through 07 sequence cleanly across shared CLI and core modules (`agent_workflows/federation.py`, `agent_workflows/cli.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/runner_shared.py`) so each child builds on committed, type-checked interfaces from its prerequisites and avoids merge collisions. Owners: `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, `71nib-dif59`, `99boc-jij54`.
- Child `71nib-dif59` verifies that the static federated resolver (Order 03 `88nir-mam44`), qualified orchestrator child rows (Order 04 `92zed-meq66`), and peer git-ref reader (Order 01 `43rup-tad23`) integrate seamlessly across both `aw oc run` and `aw agy run` with identical outcomes (D12). Owner: `71nib-dif59`.
- Child `99boc-jij54` validates final combined HEAD across all 16 live acceptance evidence steps, `tests/test_federation_e2e.py`, bare `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Owner: `99boc-jij54`.

## Deferred / out of scope (with reason)

- Single plan whose `Scope-Paths` span multiple repositories, repository-aliased `Scope-Paths`, one companion records repository serving multiple code targets, and submodule-aware commits/lanes: explicitly out of scope in backlog `41gun-meg27` Scope limits.
  - Carrier-Declined: backlog 41gun-meg27 explicitly excludes cross-repo Scope-Paths, shared companion records, and submodule-aware commits as separate future specifications.
- Federation support for non-`repository` records backends (`companion`, `home`, `repository-untracked`): explicitly deferred past first version by backlog `41gun-meg27` D8(b), which mandates refusing them as `federation-unsupported-backend:<backend>`.
  - Carrier-Declined: backlog 41gun-meg27 D8(b) restricts first-version federation to `records_backend: repository` peers only.

## Scope check

- Over-scope: none. This orchestrator owns no source files; its sole declared path is its own plan file, and every requirement of backlog `41gun-meg27` is executed by children `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, `71nib-dif59`, and `99boc-jij54`.
- Under-scope: none. Every requirement (R1 through R7), maintainer decision (D1 through D12), acceptance evidence step (1 through 16), documentation update, and normative specification obligation of backlog `41gun-meg27` is assigned to a concrete child plan in this Set.

## Required tests / validation

This orchestrator runs no tests directly; each child owns its own validation:

- Child `43rup-tad23`: `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` and `python3 -m mypy agent_workflows`.
- Child `70qiz-veg50`: `python3 -m pytest tests/test_federation_install_and_project_cli.py`, `leaf_probe` check for `project list` and `project peers`, and `python3 -m mypy agent_workflows`.
- Child `88nir-mam44`: `python3 -m pytest tests/test_federation_dependencies.py tests/test_check_engine.py` and `python3 -m mypy agent_workflows`.
- Child `92zed-meq66`: `python3 -m pytest tests/test_federation_orchestrator.py tests/test_ipd_lint.py` and `python3 -m mypy agent_workflows`.
- Child `46gay-suz87`: `python3 -m pytest tests/test_federation_attention.py tests/test_attention.py` and `python3 -m mypy agent_workflows`.
- Child `71nib-dif59`: `python3 -m pytest tests/test_federation_runners.py tests/test_orchestrator_retirement.py` (including both `aw oc run` and `aw agy run` parity per D12) and `python3 -m mypy agent_workflows`.
- Child `99boc-jij54`: `python3 -m pytest tests/test_federation_e2e.py tests/test_completion.py`, live 16-step scratch-federation acceptance evidence capture, bare `python3 -m pytest`, `make test-all` (D12), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.

## Open questions

### OQ-01: Default peer integration ref and `--fetch-peers` (reconciling D6 vs. 2026-11-02 R4.4 amendment)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Tracked and detailed in child `43rup-tad23` (`OQ-01`), with downstream consumers `71nib-dif59` and `99boc-jij54` following its resolution before approval. RESOLVED 2026-12-19 by the user via /askme in carrier `43rup-tad23`: adopt refined remote-first with zero-remote local fallback (`federation.ref` > `origin/HEAD` -> `origin/main`/`origin/master` with clear `peer-ref-not-found` if unfetched and no silent fallback to local `main` when `origin` exists > sole non-`origin` remote `HEAD` > zero-remote local `refs/heads/main`/`master`), strictly read-only with no `--fetch-peers` flag in v1, and report resolved `ref_name`, `commit_hash`, and a read-only local-ahead hint when a remote-tracking ref is behind local `main`/`master`. No reason was given.
- Carrier: 43rup-tad23

### OQ-02: Set-target edge syntax and satisfaction semantics for `<name>/set/<setid>` (R4.1)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Tracked and detailed in child `88nir-mam44` (`OQ-02`) for maintainer confirmation during `/plan-review` before approval. RESOLVED 2026-12-21 by the user via /askme: Option 1 (support executed:<name>/set/<setid> and local executed:set/<setid> satisfied when the set Order 00 orchestrator is in plans/executed/ at the peer integration ref, or every child plan when no orchestrator exists, plus exists:set:<name>/set/<setid> and local exists:set:set/<setid>; reject state:set:... as malformed). No reason was given.
- Carrier: 88nir-mam44

### OQ-03: Peer identifier key name in `aw attention --federation --format json` `peers[]` objects (R6.2 vs. D11)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Tracked and detailed in child `46gay-suz87` (`OQ-03`) for maintainer confirmation during `/plan-review` before approval. RESOLVED 2026-12-21 by the user via /askme: Option 1 (use "name" as the canonical peer identifier key in peers[] objects in aw attention --federation --format json, per Decision D11). No reason was given.
- Carrier: 46gay-suz87

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: Pasted `aw show 43rup-tad23 --history` output confirming `43rup-tad23` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 43rup-tad23`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Pasted `aw show 70qiz-veg50 --history` output confirming `70qiz-veg50` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 70qiz-veg50`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Pasted `aw show 88nir-mam44 --history` output confirming `88nir-mam44` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 88nir-mam44`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Pasted `aw show 92zed-meq66 --history` output confirming `92zed-meq66` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 92zed-meq66`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Pasted `aw show 46gay-suz87 --history` output confirming `46gay-suz87` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 46gay-suz87`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-06 validates E-06
  - Required evidence: Pasted `aw show 71nib-dif59 --history` output confirming `71nib-dif59` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 71nib-dif59`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`.
  - Observed evidence:
  - Result: pending

- [ ] V-07 validates E-07
  - Required evidence: Pasted `aw show 99boc-jij54 --history` output confirming `99boc-jij54` transitioned to `executed`, plus confirmation from the executed child plan file (`aw show 99boc-jij54`, or the runner's automated retirement check) that `V-01` through `V-05` recorded `Result: pass`, including all 16 acceptance evidence scenarios, bare `python3 -m pytest`, `make test-all`, `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 18pup-fuc99 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-01` (`43rup-tad23`) was resolved on 2026-12-19 by the maintainer (refined remote-first with zero-remote local fallback, strictly read-only, no `--fetch-peers` in v1); `OQ-02` (`88nir-mam44`) and `OQ-03` (`46gay-suz87`) remain carried by their respective children for maintainer confirmation during `/aw-plan-review` before approval.
2. Scope fence: this orchestrator owns no source files; its sole declared path is `.aw/records/plans/pending/20261211-awfed-00-18pup-fuc99-coordinate-set-awfed-to-federate-aw-projects-across-sibling.ipd.md`, and all implementation work is performed by children `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, `71nib-dif59`, and `99boc-jij54`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command outputs when verifying child completion; never claim un-run checks passed.
4. Commit and push: commit only path-scoped changes via `aw commit 18pup-fuc99 -- <paths>`; never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once every child (`43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, `71nib-dif59`, `99boc-jij54`) reaches a terminal status on disk. When running under a runner (`AW_EXECUTION_ROLE=worker` or an automated Set run), the runner retires `18pup-fuc99` to `executed` automatically and a worker must not call `aw ipd finalize`; in a standalone session outside a runner, run `aw ipd finalize 18pup-fuc99 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
