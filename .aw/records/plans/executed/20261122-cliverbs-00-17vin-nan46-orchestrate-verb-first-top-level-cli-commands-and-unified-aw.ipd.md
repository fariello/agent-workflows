---
id: 17vin-nan46
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/17vin-nan46.jsonl; use `aw show 17vin-nan46`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Orchestrate verb-first top-level CLI commands and unified aw show views

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Concern

Deliver verb-first top-level CLI commands (`aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, `aw approve`), Antigravity (`agy`) + OpenCode (`oc`) native `as <profile>` dispatch parity, per-state runner profile routing with single-host `PATH` fallback, unified read-only `aw show` views, and removal of `aw reviews decisions` (keeping `aw reviews record` intact until follow-up backlog `28jiz-mif11`; cutover `45mih-hop53` has now executed) per spec `12com-duv52` Sections 2-4 (`73zeb-gar31`; `12com-duv52` R-15 `aw validate` deferred to backlog `51yuf-boh78`).

## Scope

Coordinate Orders 01 through 03 of Set `cliverbs` (this orchestrator performs no code edits itself):
1. Order 01 (`38xan-quv61`): adds per-state default profile routing, single-host `PATH` fallback, and host-neutral `aw profile`.
2. Order 02 (`15vom-fum68`): unifies read-only views under `aw show` (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history` matching durable `aw show <id6> --history`, `runs`, `artifact`) and removes `aw reviews decisions` while keeping `aw reviews record` intact until follow-up backlog `28jiz-mif11`.
3. Order 03 (`28fod-toq58`): adds native `agy_runipd.py` `as <profile>` + `runner_profiles.resolve` support and simplifies `run_dispatch.py::_dispatch_agy` to match `_dispatch_opencode` (`E-06`), enables `--action execute`, adds the four verb-first top-level CLI commands (`rev`/`review`, `exec`, `plan`/`grad`/`graduate`, `approve`), updates completions/declarations/conformance/docs/`CHANGELOG.md`, and performs whole-Set verification (`E-05`/`V-05`; standalone `--action validate` and `aw validate` deferred to backlog `51yuf-boh78`).

## Goal

Deliver the verb-first CLI (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`), Antigravity (`agy`) + OpenCode (`oc`) native `as <profile>` dispatch parity, and unified `aw show` surface specified in `12com-duv52` Sections 2-4 (excluding deferred R-15 `aw validate`, tracked in backlog `51yuf-boh78`) by sequencing Orders 01 (`38xan-quv61`), 02 (`15vom-fum68`), and 03 (`28fod-toq58`) and retiring this orchestrator once all three children reach `executed`.

```mermaid
flowchart LR
    C01["Order 01: 38xan-quv61 (per-state profiles + PATH fallback + aw profile)"] --> C03["Order 03: 28fod-toq58 (native agy as-profile parity + top-level verbs + completions + Set verification)"]
    C02["Order 02: 15vom-fum68 (unified aw show views + remove aw reviews decisions)"] --> C03
    C03 --> O00["Order 00: 17vin-nan46 (orchestrator retirement)"]
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Child completion tracking

- [ ] E-01 CONFIRM 38xan-quv61 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `38xan-quv61` (Order 01) has landed in `.aw/records/plans/executed/` with `status: executed` (inspected with `aw show 38xan-quv61`), providing per-state runner profile routing, single-host `PATH` fallback, and host-neutral `aw profile` (`12com-duv52` R-07, R-08).
  - Execution state: pending

- [ ] E-02 CONFIRM 15vom-fum68 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `15vom-fum68` (Order 02) has landed in `.aw/records/plans/executed/` with `status: executed` (inspected with `aw show 15vom-fum68`), consolidating read-only views under `aw show` (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history` matching durable `aw show <id6> --history`, `runs`, `artifact`) and removing `aw reviews decisions` while keeping `aw reviews record` intact until follow-up backlog `28jiz-mif11` (`12com-duv52` R-09..R-11).
  - Execution state: pending

- [ ] E-03 CONFIRM 28fod-toq58 REACHED executed
  - Depends on: E-01, E-02
  - Expected outcome: Child plan `28fod-toq58` (Order 03) has landed in `.aw/records/plans/executed/` with `status: executed` (inspected with `aw show 28fod-toq58`), adding native `agy_runipd.py` `as <profile>` + `runner_profiles.resolve` support and simplified `run_dispatch.py::_dispatch_agy` parity (`E-06`), enabling `--action execute`, exposing `aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, and `aw approve`, updating shell completions/declarations/conformance/docs/`CHANGELOG.md`, and passing whole-Set verification (`E-05`/`V-05`, `12com-duv52` R-07, R-12..R-14, R-16; `aw validate` / R-15 deferred to `51yuf-boh78`).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `38xan-quv61` | `20261122-cliverbs-01-38xan-quv61-add-per-state-runner-profile-routing-path-host-fallback-and.ipd.md` | Extends `runner_profiles.py` and `run_dispatch.py` with per-state default profile config/CLI control (`graduate`/`plan`, `review`, `execute`, `validate`), single-host `PATH` fallback, and host-neutral `aw profile`. | none |
| 02 | `15vom-fum68` | `20261122-cliverbs-02-15vom-fum68-unify-read-only-views-under-aw-show-and-remove-aw-reviews-fo.ipd.md` | Adds reserved `aw show` views (`stale-reviews`, `review-decisions`, `graduation`, `board`, `history` matching durable `aw show <id6> --history`, `runs`) plus `aw show artifact <selector>` escape hatch, and removes `aw reviews decisions` while keeping `aw reviews record` intact until follow-up backlog `28jiz-mif11`. | `executed:45qob-cuk24`, `executed:34pis-dup46` |
| 03 | `28fod-toq58` | `20261122-cliverbs-03-28fod-toq58-add-verb-first-top-level-cli-commands-review-exec-grad-appro.ipd.md` | Adds native `agy_runipd.py` `as <profile>` + `runner_profiles.resolve` support and simplifies `run_dispatch.py::_dispatch_agy` (`E-06`), enables `--action execute`, adds `aw rev`/`review`, `aw exec`, `aw plan`/`grad`/`graduate`, and `aw approve` (TTY auto-attest vs non-TTY `--by-human --message`), updates completions/declarations/conformance/docs/`CHANGELOG.md`, and performs whole-Set verification (`E-05`/`V-05`; `aw validate` deferred to `51yuf-boh78`). | `executed:38xan-quv61`, `executed:15vom-fum68`, `executed:45qob-cuk24` |

## Completion criteria (the whole Set is done only when)

- Per-state default profile routing, single-host `PATH` fallback, and host-neutral `aw profile` satisfy spec `12com-duv52` R-07, R-08, and AC-04. Owner: `38xan-quv61`.
- Unified read-only `aw show` views (`review-decisions`, durable `history`) and removal of `aw reviews decisions` (keeping `aw reviews record` intact until `28jiz-mif11`) satisfy spec `12com-duv52` R-09 through R-11 and AC-05. Owner: `15vom-fum68`.
- Antigravity (`agy`) + OpenCode (`oc`) native `as <profile>` dispatch parity, verb-first top-level commands (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`), completions, declarations, conformance, docs, `CHANGELOG.md`, and whole-Set verification satisfy spec `12com-duv52` R-07, R-12 through R-14, R-16, and AC-06 (excluding deferred R-15 `aw validate`, tracked in backlog `51yuf-boh78`). Owner: `28fod-toq58`.

## Cross-IPD validation

- End-to-end verification combining normalized selectors (`45qob-cuk24`), per-state profile routing (`38xan-quv61`), unified `aw show` views (`15vom-fum68`), Antigravity (`agy`) + OpenCode (`oc`) native `as <profile>` dispatch parity (`28fod-toq58` `E-06` / `V-06`), and all four shipped verb-first top-level commands (`review`/`rev`, `exec`, `plan`/`grad`/`graduate`, `approve`) while confirming `aw run`, `aw oc`, `aw agy`, and `aw set` remain unbroken is performed by `28fod-toq58` (`E-05` / `V-05`).

## Deferred / out of scope (with reason)

- Standalone `--action validate` (`/verify-execution` on already-executed plans) across `runner_shared.py`, `run_selection_policy.py`, `oc_runipd.py`, and `agy_runipd.py` and top-level `aw validate` (spec `12com-duv52` R-15 and the `aw validate` portion of AC-06): omitted from `28fod-toq58` per the 2026-11-27 maintainer ruling on `28fod-toq58` `OQ-01`.
  - Carrier: 51yuf-boh78
- Normalized artifact selector flags across all commands: implemented by prerequisite Set `selectors` (`58saq-qas76`, children `97dup-pot89`, `13nor-yaz62`, `45qob-cuk24`).
  - Carrier: 58saq-qas76
- Review-staleness clearing on human approval and `aw show stale-reviews --diff` core renderer: implemented by prerequisite IPD `34pis-dup46`.
  - Carrier: 34pis-dup46
  - Carrier-Evidence: .aw/records/plans/executed/20261122-rereviewux-01-34pis-dup46-clear-review-staleness-on-human-approval-and-add-aw-show-sta.ipd.md
- Relocating/renaming `aw reviews record` and removing top-level `aw reviews` completely before 2.0.0: tracked separately in follow-up backlog `28jiz-mif11` (its `45mih-hop53` gate has now executed).
  - Carrier: 28jiz-mif11

## Scope check

- Over-scope: none; this orchestrator owns only child completion tracking and delegates all code, tests, completions, and docs to `38xan-quv61`, `15vom-fum68`, and `28fod-toq58`.
- Under-scope: none; every in-scope requirement in spec `12com-duv52` Sections 2-4 (`R-07`..`R-14`, `R-16`) is assigned to a child plan (`38xan-quv61`, `15vom-fum68`, `28fod-toq58`), and `R-15` (`aw validate`) is explicitly deferred to durable backlog carrier `51yuf-boh78` per the 2026-11-27 maintainer ruling on `28fod-toq58` `OQ-01`.

## Required tests / validation

This orchestrator runs no tests directly. Whole-Set validation (targeted suites, bare core-tier `python3 -m pytest`, `mypy`, `aw attention --check`, and `aw sanitize --agent`) is performed by `28fod-toq58` (`E-05` / `V-05`) after Orders 01 and 02 have executed.

## Open questions

None; all five open questions in backlog item `73zeb-gar31` were resolved by the maintainer on 2026-11-22 and codified in spec `12com-duv52`, and all four child-review open questions (`15vom-fum68` `OQ-01`/`OQ-02` and `28fod-toq58` `OQ-01`/`OQ-02`) were resolved by the maintainer on 2026-11-27 and applied across the Set (with follow-up carriers `28jiz-mif11` and `51yuf-boh78`).

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-cliverbs-01-38xan-quv61-add-per-state-runner-profile-routing-path-host-fallback-and.ipd.md` with `status: executed` (inspected with `aw show 38xan-quv61`) and all V-items `pass` (`12com-duv52` AC-04).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-cliverbs-02-15vom-fum68-unify-read-only-views-under-aw-show-and-remove-aw-reviews-fo.ipd.md` with `status: executed` (inspected with `aw show 15vom-fum68`) and all V-items `pass` (`12com-duv52` AC-05).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Confirmed path `.aw/records/plans/executed/20261122-cliverbs-03-28fod-toq58-add-verb-first-top-level-cli-commands-review-exec-grad-appro.ipd.md` with `status: executed` (inspected with `aw show 28fod-toq58`) and all V-items (`V-01..V-06`) `pass`, including whole-Set verification output in `V-05` (`12com-duv52` AC-06, excluding deferred R-15 `aw validate` in `51yuf-boh78`).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute (retire) only after human approval (`status: approved` in `.aw/records/meta/17vin-nan46.jsonl`, recorded with `aw set approved 17vin-nan46 --by-human` and inspected with `aw show 17vin-nan46`) is recorded and all three children (`38xan-quv61`, `15vom-fum68`, `28fod-toq58`) have reached `status: executed` in `.aw/records/plans/executed/`.

Resolved questions: all five `73zeb-gar31` questions and all four child-review questions (`15vom-fum68` `OQ-01`/`OQ-02`, `28fod-toq58` `OQ-01`/`OQ-02`) are resolved by the maintainer; none open.

Scope fence: `.aw/records/meta/17vin-nan46.jsonl` (`scope_paths`, inspected with `aw show 17vin-nan46`) declares only this orchestrator plan and performs no code edits. If an out-of-scope edit proves necessary, make it and justify it at finalize with `--scope-reason <path>`; acknowledge any declared path left unmodified with `--scope-ack <path>`.

Honesty rule: confirm each child's actual executed file path, `status: executed` (via `aw show <id6>`), and passing `V-*` evidence on disk before recording `V-01..V-03` as `pass`; never claim completion of an unexecuted child.

Commits and lifecycle: commit only paths changed for this plan using `aw commit 17vin-nan46 -- <paths>`; never `git add -A`, bare `git add`, or `git commit -a`, and never push. Never hand-roll a `git mv` of this plan into `.aw/records/plans/executed/`. Lifecycle transition is mandatory on completion with conditional ownership: when running inside a managed runner (`aw oc run` or `aw agy run`), the runner retires this orchestrator to `.aw/records/plans/executed/` automatically once every child in `## Child IPDs` is `executed` on disk (spending no agent turn); when retiring standalone outside a managed runner, run `aw ipd finalize 17vin-nan46 --actor <agent/model> --message "<summary>" --apply`.
