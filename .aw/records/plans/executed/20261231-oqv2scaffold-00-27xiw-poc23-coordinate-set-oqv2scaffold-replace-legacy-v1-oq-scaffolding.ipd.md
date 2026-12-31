---
id: 27xiw-poc23
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/27xiw-poc23.jsonl; use `aw show 27xiw-poc23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate Set oqv2scaffold: replace legacy v1 OQ scaffolding with aw.question/v2

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate four ordered child Implementation Plan Documents (IPDs) in Set `oqv2scaffold` to graduate open backlog item `28wet-toy35`: stop scaffolding legacy version 1 (v1) Markdown `### OQ-01: TODO` Open Question (OQ) stubs, register the `open_questions_v2` cutover and enforce `aw.question/v2` (`IPD-Q503`) in lint and status transitions, document `aw oq` across agent authoring surfaces within the 8,192-byte managed-block budget, and update runner preflight to skip non-human and non-blocking open questions by default, fail cleanly with `DriverError` on post-cutover `IPD-Q503` violations, and amend specification `21bis-mex58` (`R1.2` and `A1`).

```mermaid
flowchart LR
    C1["86zaq-fez18 (Order 01): IPD scaffold and assess templates"] --> C2["54suy-gox90 (Order 02): open_questions_v2 cutover and IPD-Q503 enforcement"]
    C1 --> C3["79mab-keg49 (Order 03): aw oq docs across authoring surfaces"]
    C2 --> C4["22ses-kos92 (Order 04): runner preflight filtering, spec 21bis-mex58 R1.2/A1, whole-Set verify"]
    C3 --> C4
```

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Confirm child plan completion in dependency order

- [ ] E-01 CONFIRM 86zaq-fez18 REACHED executed
  - Depends on: none
  - Expected outcome: Child plan `86zaq-fez18` resides in `.aw/records/plans/executed/` with `status: executed`, replacing legacy `### OQ-01:` TODO stubs with `None.` plus an `aw oq add <id6> --from-json <FILE|->` HTML comment in `agent_workflows/ipd_authoring.py::build_skeleton` and assess templates, regenerating `tests/fixtures/record_builder/ready_plan_text_golden.json`, and updating authoring tests.
  - Execution state: pending

- [ ] E-02 CONFIRM 54suy-gox90 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `54suy-gox90` resides in `.aw/records/plans/executed/` with `status: executed`, registering `open_questions_v2` in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and `.aw/config/project.json`, adding shared predicates in `agent_workflows/open_questions.py`, enforcing `IPD-Q503` in `agent_workflows/ipd_lint.py` and `agent_workflows/status_set.py`, and passing `tests/test_open_questions_v2_enforcement.py`.
  - Execution state: pending

- [ ] E-03 CONFIRM 79mab-keg49 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child plan `79mab-keg49` resides in `.aw/records/plans/executed/` with `status: executed`, documenting `aw oq` (`aw.question/v2`) across `agent_workflows/engine.py` (restoring `aw ipd coverage <id6>` within 8,192 bytes and updating `RETIRED_SCAFFOLD_README_HASHES["plans"]` via `agent_workflows/manifest.py::hash_content`), `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md`, and `.aw/system/managed-sections.json`.
  - Execution state: pending

- [ ] E-04 CONFIRM 22ses-kos92 REACHED executed
  - Depends on: E-02, E-03
  - Expected outcome: Child plan `22ses-kos92` resides in `.aw/records/plans/executed/` with `status: executed`, updating `agent_workflows/runner_shared.py` preflight filtering (across all three collection branches), raising `runner_shared.DriverError` on post-cutover `IPD-Q503` violations, updating all three `IPD-Q502` production-prompt branches, amending specification `21bis-mex58` (`R1.2` and `A1`), and verifying combined `HEAD`.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `86zaq-fez18` | `20261231-oqv2scaffold-01-86zaq-fez18-stop-scaffolding-legacy-v1-oq-stubs-in-ipd-skeletons-and-ass.ipd.md` | Replace legacy `### OQ-01: TODO` stubs with `None.` plus an `aw oq add <id6> --from-json <FILE\|->` HTML comment in `ipd_authoring.build_skeleton` and assess templates; update golden fixture and authoring tests. | none |
| 02 | `54suy-gox90` | `20261231-oqv2scaffold-02-54suy-gox90-enforce-aw-question-v2-and-reject-non-human-oq-owners-on-pos.ipd.md` | Register `open_questions_v2` cutover in `config.py` and `.aw/config/project.json`; add shared non-human owner and post-cutover predicates in `open_questions.py`; enforce `IPD-Q503` in `ipd_lint.py` and `status_set.py`; add behavioral tests. | `executed:86zaq-fez18` |
| 03 | `79mab-keg49` | `20261231-oqv2scaffold-03-79mab-keg49-document-aw-oq-v2-commands-across-authoring-surfaces-within.ipd.md` | Document `aw oq add\|revise\|list\|show\|resolve\|defer\|check` (`aw.question/v2`) across `engine.py` (restoring `aw ipd coverage <id6>` and staying `<= 8192` bytes), `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `plans-README.md`, `assess.md`, and `managed-sections.json` (`manifest.hash_content`). | `executed:86zaq-fez18` |
| 04 | `22ses-kos92` | `20261231-oqv2scaffold-04-22ses-kos92-filter-non-human-and-non-blocking-oqs-from-preflight-and-ref.ipd.md` | Update `runner_shared.py` preflight to skip non-human owners and `Blocking: no` by default, add `--include-non-blocking`, raise `DriverError` on post-cutover `IPD-Q503` violations, update all three `IPD-Q502` prompt branches, amend spec `21bis-mex58` (`R1.2` and `A1`), and run whole-Set verification. | `executed:54suy-gox90`, `executed:79mab-keg49` |

## Completion criteria (the whole Set is done only when)

- Newly scaffolded child and orchestrator IPDs and `/aw-assess` IPD templates emit `None.` plus an HTML comment pointing to `aw oq add <id6> --from-json <FILE|->` (`aw.question/v2`) instead of the legacy `### OQ-01:` TODO stub, with updated golden fixtures and passing authoring tests. Owner: `86zaq-fez18`.
- `open_questions_v2` is registered in `agent_workflows/config.py::KNOWN_FEATURE_CUTOVERS` and stamped in `.aw/config/project.json`, and both `agent_workflows/ipd_lint.py` and `agent_workflows/status_set.py` enforce `IPD-Q503` on post-cutover plans against legacy Markdown `### OQ-*` blocks and non-human (`executor`/`agent`) owners while grandfathering pre-cutover plans. Owner: `54suy-gox90`.
- `aw oq add|revise|list|show|resolve|defer|check` (`aw.question/v2`, per `/aw-askme`) is documented across `agent_workflows/engine.py` (with `AGENTS.md` managed block strictly `<= 8,192` UTF-8 bytes and `aw ipd coverage <id6>` restored), `AGENTS.md`, `GEMINI.md`, `.aw/AGENT_QUICKSTART.md`, `.aw/system/workflows/templates/plans-README.md`, `.aw/records/plans/README.md`, `.aw/system/workflows/assess/assess.md`, and `.aw/system/managed-sections.json` (`agent_workflows/manifest.py::hash_content`). Owner: `79mab-keg49`.
- Runner preflight in `agent_workflows/runner_shared.py` skips non-human owners and `Blocking: no` items by default across all three collection branches, raises `DriverError` with `IPD-Q503` on post-cutover legacy Markdown `### OQ-*` blocks or forbidden non-human owners, updates all three `IPD-Q502` production-prompt branches, amends spec `21bis-mex58` (`R1.2` and `A1`), and passes whole-Set verification on combined `HEAD`. Owner: `22ses-kos92`.

## Cross-IPD validation

- Confirm that newly scaffolded plans produced by `86zaq-fez18` pass the post-cutover `IPD-Q503` checks added by `54suy-gox90` with zero errors on `aw ipd lint` and `aw ipd set to-review`. Owner: `54suy-gox90`.
- Confirm that `agent_workflows/ipd_lint.py` and `agent_workflows/status_set.py` (`54suy-gox90`) and `agent_workflows/runner_shared.py` (`22ses-kos92`) share the single `open_questions.is_non_human_oq_owner` and `open_questions.plan_requires_v2_open_questions` predicates and emit the same `IPD-Q503` / `aw oq add <id6> --from-json <FILE|->` remediation. Owner: `22ses-kos92`.
- Confirm that `.aw/system/managed-sections.json` incorporates `agent_workflows/manifest.py::hash_content` normalized digests from both `86zaq-fez18` (assess IPD templates) and `79mab-keg49` (managed pointer block, `plans-README.md`, `assess.md`) with zero drift (`python3 tools/regen_agents_block.py --check` exits 0) and that `AGENTS.md` stays `<= 8,192` bytes for the managed block and `<= 32,768` bytes overall. Owner: `79mab-keg49`.
- Confirm combined `HEAD` after `86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, and `22ses-kos92` passes bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`. Owner: `22ses-kos92`.

## Deferred / out of scope (with reason)

- Migrating historical pre-cutover plans in `.aw/records/plans/` from legacy Markdown OQs to `aw.question/v2`, which remains strictly opt-in via `aw migrate questions` under spec `95cah-bic45` R-07.
  - Carrier-Evidence: .aw/records/specs/implemented/20261206-runneroq-01-95cah-bic45-standardized-open-questions-and-runner-prompt.spec.md

## Scope check

- Over-scope: none. This orchestrator modifies no product, test, specification, or documentation files; all edits live in child plans `86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, and `22ses-kos92`.
- Under-scope: none. All four root causes and proposed fixes from backlog item `28wet-toy35` are assigned to Orders 01 through 04 with non-overlapping parallel file scopes between Orders 02 and 03.

## Required tests / validation

This orchestrator executes no tests directly; child plan `22ses-kos92` executes whole-Set verification on combined `HEAD` (targeted preflight/lint/scaffold/doc suites, bare `python3 -m pytest`, `aw check all`, `aw check citations`, and `aw sanitize --agent`), building on authoring tests in `86zaq-fez18`, cutover/lint/transition tests in `54suy-gox90`, and managed-block/doc-parity checks in `79mab-keg49`.

## Open questions

No open questions.

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition; as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction), name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: `aw show 86zaq-fez18` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: `aw show 54suy-gox90` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: `aw show 79mab-keg49` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: `aw show 22ses-kos92` reports `status: executed` and the file resides under `.aw/records/plans/executed/`.
  - Observed evidence:
  - Result: pending


## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execution contract (orchestrator coordination plan; do not execute product work directly from this plan):

1. **Open questions:** No open questions remain.
2. **Scope fence:** Declared `scope_paths` is `.aw/records/plans/**/20261231-oqv2scaffold-00-27xiw-poc23-coordinate-set-oqv2scaffold-replace-legacy-v1-oq-scaffolding.ipd.md` (orchestrator coordination only; all product, test, spec, and doc edits live in children `86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, and `22ses-kos92`). Do not expand scope casually; if the work genuinely requires a file outside the fence, make the edit and justify it in the two-way scope reconciliation at finalize.
3. **Honesty rule:** Confirm each child reached `executed` through `aw show <child-id6>` before retiring this orchestrator; never claim un-run tests or un-executed children succeeded.
4. **Path-scoped commits:** Commit only this plan's changed files via `aw commit 27xiw-poc23 -- <paths>`. Never run `git add -A`, bare `git add`, or `git commit -a`, and never push without explicit human direction.
5. **Lifecycle transition:** Once all four children (`86zaq-fez18`, `54suy-gox90`, `79mab-keg49`, and `22ses-kos92`) reach `executed`, in a managed lane (`AW_EXECUTION_ROLE=worker`) report results and let the runner perform rollup retirement (`agent_workflows/ipd_lifecycle.py::retire_orchestrator`); outside a managed lane, run `aw ipd finalize 27xiw-poc23 --actor <agent/model> --message "<summary>" --apply`. Never hand-move this file with `git mv`.
