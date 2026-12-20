---
id: 66bot-sod24
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/66bot-sod24.jsonl; use `aw show 66bot-sod24`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Coordinate relocating aw reviews record under aw meta and retiring top-level aw reviews

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `28jiz-mif11` across five child Implementation Plan Documents (IPDs) in Set `renamerevie` before release `60zop-sep21` (2.0.0): (1) relocate the schema-2 review-event writer (`agent_workflows/reviews.py::run_record`, formerly `aw reviews record`) to `aw meta log-review` and remove top-level `aw reviews` (`66kos-fij26`), (2) update `/plan-review`, `/spec-review`, and template workflow prompts (`60feb-gig31`), (3) update `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/AGENT_QUICKSTART.md`, and remaining code comments (`88net-zih61`), (4) update user documentation under `docs/`, records tree READMEs, and `CHANGELOG.md` (`80dew-xag29`), and (5) align implemented specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, `12com-duv52`), clean remaining test fixtures, and run whole-Set validation (`62gaz-ver17`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set renamerevie children

- [ ] E-01 CONFIRM 66kos-fij26 REACHED executed
  - Depends on: none
  - Expected outcome: Child `66kos-fij26` relocates the review-event writer to `aw meta log-review`, removes top-level `aw reviews` from `agent_workflows/cli.py`, updates `agent_workflows/reviews.py`, `agent_workflows/command_surface.py`, and `agent_workflows/meta_cli.py`, and updates the four breaking test suites (`tests/test_reviews_record_walkthrough_new.py`, `tests/test_review_decisions.py`, `tests/test_completion.py`, `tests/test_artifact_id_callees.py`).
  - Execution state: pending

- [ ] E-02 CONFIRM 60feb-gig31 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `60feb-gig31` updates all seven workflow and template files under `.aw/system/workflows/` (`plan-review/`, `spec-review/`, and `templates/plans-README.md`) to invoke `aw meta log-review` shipped by `66kos-fij26`.
  - Execution state: pending

- [ ] E-03 CONFIRM 88net-zih61 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `88net-zih61` updates `agent_workflows/engine.py`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, syncs `.aw/AGENT_QUICKSTART.md`, and cleans remaining stale `aw reviews` docstrings and comments in `agent_workflows/ipd_schema.py` and `agent_workflows/check_engine.py`.
  - Execution state: pending

- [ ] E-04 CONFIRM 80dew-xag29 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `80dew-xag29` updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/run-analytics.md`, `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, `.aw/records/reviews/README.md`, and `CHANGELOG.md` with zero stale `aw reviews record` references and zero em or en dashes.
  - Execution state: pending

- [ ] E-05 CONFIRM 62gaz-ver17 REACHED executed
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Child `62gaz-ver17` documents `aw meta log-review` in specifications `45xew-rij49`, `37fer-pey79`, `41tav-mey84`, and `12com-duv52`, updates the remaining three synthetic `actor.tool` test fixtures, verifies zero stale `aw reviews record` or `reviews-record.` hits across the combined Set, and runs whole-Set validation (`python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`).
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `66kos-fij26` | `20261210-renamerevie-01-66kos-fij26-relocate-review-event-writer-under-aw-meta-and-remove-top-le.ipd.md` | Relocates `aw reviews record` to `aw meta log-review`, removes top-level `aw reviews` parser and dispatch, updates `reviews.py`, `command_surface.py`, `meta_cli.py`, and the four CLI/completion test suites. | none |
| 02 | `60feb-gig31` | `20261210-renamerevie-02-60feb-gig31-update-plan-review-and-spec-review-workflow-prompts-for-relo.ipd.md` | Replaces all `aw reviews record` references across `.aw/system/workflows/plan-review/`, `.aw/system/workflows/spec-review/`, and `.aw/system/workflows/templates/plans-README.md`. | 01 |
| 03 | `88net-zih61` | `20261210-renamerevie-03-88net-zih61-update-engine-templates-agents-md-quickstart-and-code-commen.ipd.md` | Updates `agent_workflows/engine.py`, regenerates `AGENTS.md` and `.aw/system/managed-sections.json`, syncs `.aw/AGENT_QUICKSTART.md`, and cleans remaining `aw reviews` comments in `ipd_schema.py` and `check_engine.py`. | 01 |
| 04 | `80dew-xag29` | `20261210-renamerevie-04-80dew-xag29-update-user-documentation-records-readmes-and-changelog-for.ipd.md` | Updates `docs/artifact-lifecycles.md`, `docs/cli-output-contract.md`, `docs/run-analytics.md`, `.aw/records/plans/README.md`, `.aw/records/specs/README.md`, `.aw/records/reviews/README.md`, and `CHANGELOG.md`. | 01 |
| 05 | `62gaz-ver17` | `20261210-renamerevie-05-62gaz-ver17-align-implemented-specs-clean-test-fixtures-and-run-whole-se.ipd.md` | Aligns implemented specifications (`45xew-rij49`, `37fer-pey79`, `41tav-mey84`, `12com-duv52`), updates the remaining three synthetic `actor.tool` test fixtures, and runs whole-Set validation for `28jiz-mif11`. | 01, 02, 03, 04 |

```mermaid
flowchart LR
    B["Backlog 28jiz-mif11"] --> C1["01 66kos-fij26<br/>(aw meta log-review & retire aw reviews)"]
    C1 --> C2["02 60feb-gig31<br/>(Workflow prompts)"]
    C1 --> C3["03 88net-zih61<br/>(Engine, AGENTS.md, code comments)"]
    C1 --> C4["04 80dew-xag29<br/>(Docs, records READMEs, CHANGELOG)"]
    C2 --> C5["05 62gaz-ver17<br/>(Specs, test fixtures, whole-Set validation)"]
    C3 --> C5
    C4 --> C5
```

## Completion criteria (the whole Set is done only when)

- Running `aw reviews` and `aw reviews record` exits 2 as an unrecognized command, `aw --help` lists no top-level `reviews` command (leaving singular `aw review` at top level), `aw meta log-review` emits `cmd == "meta log-review"`, `actor.tool == "aw meta log-review"`, and `meta-log-review.*` diagnostic rules, passes all behavioral, usage-refusal, completion, and conformance tests (`tests/test_reviews_record_walkthrough_new.py`, `tests/test_usage_refusal_agent_record.py`, `tests/test_review_decisions.py`, `tests/test_completion.py`, `tests/test_artifact_id_callees.py`, and `tests/test_family_root_agent_conformance.py`), and `command_surface.py` matches the live parser. Owner: `66kos-fij26`.
- Every `/plan-review`, `/spec-review`, and `plans-README.md` template file under `.aw/system/workflows/` uses `aw meta log-review` with zero stale `aw reviews`, `reviews record`, or `reviews-record` references remaining. Owner: `60feb-gig31`.
- `agent_workflows/engine.py`, `AGENTS.md`, `.aw/system/managed-sections.json`, `.aw/AGENT_QUICKSTART.md` (byte-for-byte parity with `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`), `agent_workflows/ipd_schema.py`, and `agent_workflows/check_engine.py` use `aw meta log-review` with `python3 -m tools.regen_agents_block --check` exiting 0 and zero stale `aw reviews`, `reviews record`, or `reviews-record` references remaining in `agent_workflows/`, `AGENTS.md`, or `.aw/AGENT_QUICKSTART.md`. Owner: `88net-zih61`.
- User documentation under `docs/`, tracked records READMEs (`.aw/records/plans/README.md`, `.aw/records/specs/README.md`, `.aw/records/reviews/README.md`), and `CHANGELOG.md` (under `## 2.0.0 (pending) - AW project layout, storage backends, install wizard, and operational state`) document `aw meta log-review` and the removal of top-level `aw reviews` with zero stale `aw reviews`, `reviews record`, or `reviews-record` references and zero em or en dashes introduced. Owner: `80dew-xag29`.
- Specifications `45xew-rij49` (Sections 4.1a, 4.2, and 4.8), `37fer-pey79`, `41tav-mey84`, and `12com-duv52` document `aw meta log-review` with zero new `spec.prose-dash` notices, the remaining three synthetic `actor.tool` test fixtures are updated, zero stale `aw reviews record` or `reviews-record.` references remain across `agent_workflows/`, `.aw/system/workflows/`, `tests/`, `docs/`, `AGENTS.md`, `.aw/AGENT_QUICKSTART.md`, and `.aw/records/*/README.md`, and whole-Set `python3 -m pytest`, `python3 -m mypy agent_workflows`, `aw specs check`, `aw attention --check`, `aw check all --agent` (exit 0, `"outcome"` in `{"clean", "conforms"}` with 0 error and 0 warning findings), and `aw sanitize --agent` pass cleanly. Owner: `62gaz-ver17`.

## Cross-IPD validation

- Child `66kos-fij26` establishes the `aw meta log-review` Command-Line Interface (CLI) surface, `command_surface.py` declaration, `reviews.py` runtime output, and completion behavior before children `60feb-gig31`, `88net-zih61`, and `80dew-xag29` update prompts, instructions, and documentation to match it. Owner: `66kos-fij26`.
- Children `60feb-gig31`, `88net-zih61`, and `80dew-xag29` operate on disjoint file scopes (`.aw/system/workflows/`, engine/agent instructions/code comments, and `docs/`/records READMEs/`CHANGELOG.md`) and each verifies zero stale `aw reviews`, `reviews record`, or `reviews-record` hits in its own tree against `aw meta log-review`. Owners: `60feb-gig31`, `88net-zih61`, `80dew-xag29`.
- Child `62gaz-ver17` runs after all four preceding children land, updates the four implemented specifications and remaining three test fixtures, and executes the combined whole-Set stale-reference sweep (`aw reviews record|reviews-record\.`), live CLI acceptance checks, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent` (exit 0, 0 error/warning findings), and `aw sanitize --agent`. Owner: `62gaz-ver17`.

## Deferred / out of scope (with reason)

- Rewriting historical `.aw/records/meta/*.jsonl` logs, executed plans, archived reviews, or historical `CHANGELOG.md` entries from earlier releases: those records preserve historical facts and remain valid under schema 2.
  - Carrier-Declined: historical record immutability rule (spec `45xew-rij49` Section 4.2).
- Modifying `"reviews record"` record-type noun assertions in `tests/test_reviews_type_noun_surface.py` and `tests/test_selector_resolver_matrix.py`: those assertions test the `.aw/records/reviews/` record type noun rather than the retired CLI command.
  - Carrier-Declined: unrelated record-type behavior must stay intact.

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, workflow prompts, documentation, specifications, or tests.
- Under-scope: none. Every requirement and acceptance criterion of backlog item `28jiz-mif11` is assigned to one of the five child rows in `## Child IPDs, sequence, and dependencies` (`66kos-fij26`, `60feb-gig31`, `88net-zih61`, `80dew-xag29`, `62gaz-ver17`).

## Required tests / validation

This orchestrator runs no tests directly. Child `62gaz-ver17` performs whole-Set validation (`git grep` stale-reference sweep, live CLI checks, `tests/test_reviews_record_walkthrough_new.py`, `tests/test_usage_refusal_agent_record.py`, `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, `aw specs check`, `aw attention --check`, `aw check all --agent`, and `aw sanitize --agent`) after children `66kos-fij26`, `60feb-gig31`, `88net-zih61`, and `80dew-xag29` reach `executed`.

## Open questions

None open on this orchestrator. (Child `66kos-fij26` owns non-blocking `OQ-01` (`Status: resolved`, `Owner: plan author`, confirmed or overridden by the maintainer at approval) selecting `aw meta log-review` over `aw meta record-review`; downstream children `60feb-gig31`, `88net-zih61`, `80dew-xag29`, and `62gaz-ver17` depend on `executed:66kos-fij26` and match the shipped subcommand.)

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 66kos-fij26` (optionally supplemented by `aw ipd board --set renamerevie`) confirming child `66kos-fij26` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 60feb-gig31` (optionally supplemented by `aw ipd board --set renamerevie`) confirming child `60feb-gig31` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 88net-zih61` (optionally supplemented by `aw ipd board --set renamerevie`) confirming child `88net-zih61` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste `aw show 80dew-xag29` (optionally supplemented by `aw ipd board --set renamerevie`) confirming child `80dew-xag29` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-04` evidence recorded.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: paste `aw show 62gaz-ver17` (optionally supplemented by `aw ipd board --set renamerevie`) confirming child `62gaz-ver17` reached `executed` under `.aw/records/plans/executed/` with `V-01` through `V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval (`Status: approved`) and after `aw ipd coverage 66bot-sod24` records that every parent obligation is child-covered. Open questions: none open on this orchestrator (child `66kos-fij26` owns non-blocking `OQ-01`, `Status: resolved`, `Owner: plan author`, selecting `aw meta log-review`). Note for unattended Set execution: child `62gaz-ver17` edits four implemented specification files under `.aw/records/specs/implemented/`, so running Set `renamerevie` unattended requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Scope fence (declared `scope_paths` in `.aw/records/meta/66bot-sod24.jsonl`, inspected with `aw show 66bot-sod24`): `.aw/records/plans/pending/20261210-renamerevie-00-66bot-sod24-coordinate-relocating-aw-reviews-record-under-aw-meta-and-re.ipd.md`; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for any verification claimed in `V-01` through `V-05`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 66bot-sod24 -- <paths>`; never push. Under a managed runner, the runner retires this orchestrator automatically once all five children in `## Child IPDs, sequence, and dependencies` (`66kos-fij26`, `60feb-gig31`, `88net-zih61`, `80dew-xag29`, `62gaz-ver17`) are `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 66bot-sod24 --actor <agent/model> --message "<summary>" --apply` after all five children are `executed` and every validation item passes (never use a raw `git mv` to `executed/`).
