---
id: 83giy-nag36
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/83giy-nag36.jsonl; use `aw show 83giy-nag36`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Close remaining aw host prompt gaps from spec 76hik-sih74

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Coordinate backlog item `26wog-yab82` (`Build aw <host> prompt (--text/--file) one-shot verb from spec 76hik-sih74 1.3`) across three sequential child Implementation Plan Documents (IPDs) scoped strictly to the remaining gaps on current `main` (where `aw {oc,agy,kiro} prompt` and `aw prompt run` already ship): (1) adding the `--text <text>` flag with single-source mutual exclusion and tab completion across all three hosts (`79qed-xof87`), (2) enforcing a distinct non-run-and-verify exit code (`EXIT_PROMPT_TRANSPORT_OK = 10`) and unverified transport-only contract while adapting internal callers (`23qup-qot76`), and (3) aligning `command_surface.py`, host prompt help text, `docs/cli-output-contract.md`, and the stale preamble snapshot of specification `76hik-sih74` (`32wub-tic83`).

## Detailed Implementation Checklist (TODO)


> Its own E-*/V-* items were NOT performed; the runner superseded them by enforcing the ordering, the isolation and the per-child merge gate.

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Coordinate Set hostprompt children

- [ ] E-01 CONFIRM 79qed-xof87 REACHED executed
  - Depends on: none
  - Expected outcome: Child `79qed-xof87` adds `--text <text>` to `aw oc prompt`, `aw agy prompt`, and `aw kiro prompt`, enforces three-way single-source mutual exclusion in `agent_workflows/runner_shared.py`, registers `oc prompt` and `agy prompt` tab completion in `agent_workflows/completion.py`, and validates `--text` behavior across all three hosts.
  - Execution state: pending
- [ ] E-02 CONFIRM 23qup-qot76 REACHED executed
  - Depends on: E-01
  - Expected outcome: Child `23qup-qot76` enforces `runner_shared.EXIT_PROMPT_TRANSPORT_OK = 10` (with collision guard remapping child exit `10` to `1`), stamps `verification_status="unavailable"` (never `"verified"`), emits a transport-only stdout notice, guarantees zero lifecycle transitions, adapts `agent_workflows/prompt_run.py` and `agent_workflows/research_run.py`, and validates all five prompt/caller test suites.
  - Execution state: pending
- [ ] E-03 CONFIRM 32wub-tic83 REACHED executed
  - Depends on: E-02
  - Expected outcome: Child `32wub-tic83` updates `agent_workflows/command_surface.py` (`exit_contract=(0, 1, 2, 10)`), adds allowlist entries in `tests/test_exit_vocabulary_boundary.py`, updates `--help` descriptions on `oc`/`agy`/`kiro`, updates `docs/cli-output-contract.md`, corrects the stale preamble snapshot in specification `76hik-sih74`, and runs whole-Set validation.
  - Execution state: pending

## Child IPDs, sequence, and dependencies

| Order | Id | File | What it does | Depends on |
|---|---|---|---|---|
| 01 | `79qed-xof87` | `20261207-hostprompt-01-79qed-xof87-add-text-flag-and-single-source-prompt-resolution-across-aw.ipd.md` | Adds `--text <text>` flag, three-way single-source validation in `runner_shared.py`, and `oc`/`agy` prompt tab completion. | none |
| 02 | `23qup-qot76` | `20261207-hostprompt-02-23qup-qot76-enforce-distinct-transport-only-exit-code-and-unverified-con.ipd.md` | Enforces distinct `EXIT_PROMPT_TRANSPORT_OK = 10` and unverified transport-only contract on `aw {oc,agy,kiro} prompt`, and adapts `prompt_run` and `research_run`. | 01 |
| 03 | `32wub-tic83` | `20261207-hostprompt-03-32wub-tic83-align-command-surface-host-prompt-help-output-contract-and-s.ipd.md` | Declares exit `10` in `command_surface.py` and allowlist, updates host prompt `--help` text and `docs/cli-output-contract.md`, corrects spec `76hik-sih74` preamble snapshot, and runs whole-Set validation. | 02 |

```mermaid
flowchart LR
    B["Backlog 26wog-yab82"] --> C1["01 79qed-xof87 (--text flag & completion)"]
    C1 --> C2["02 23qup-qot76 (exit 10 & unverified contract)"]
    C2 --> C3["03 32wub-tic83 (command_surface, docs & spec 76hik-sih74)"]
```

## Completion criteria (the whole Set is done only when)

- `aw oc prompt`, `aw agy prompt`, and `aw kiro prompt` each accept `--text <text>` as literal inline prompt text, enforce single-source mutual exclusion across positional prompt, `--text`, and `--file` (plus `--verify-only` refusal), and expose `--text` in shell completion. Owner: `79qed-xof87`.
- `aw oc prompt`, `aw agy prompt`, and `aw kiro prompt` each return `runner_shared.EXIT_PROMPT_TRANSPORT_OK` (`10`) on transport completion instead of run-and-verify exit `0`, remap colliding child exit `10` to `1`, record `verification_status="unavailable"` (never `"verified"`), perform zero lifecycle transitions, and keep `aw prompt run` and `aw research run` functioning cleanly. Owner: `23qup-qot76`.
- `agent_workflows/command_surface.py` declares `exit_contract=(0, 1, 2, 10)` for `"oc prompt"`, `"agy prompt"`, and `"kiro prompt"` with allowlist entries in `tests/test_exit_vocabulary_boundary.py`, host `--help` descriptions and `docs/cli-output-contract.md` document the transport-only exit-`10` contract without em or en dashes, the stale preamble snapshot in specification `76hik-sih74` is corrected, and whole-Set validation passes. Owner: `32wub-tic83`.

## Cross-IPD validation

- Child `79qed-xof87` proves `--text` input resolution, single-source mutual exclusion, and tab completion across all three host parsers before child `23qup-qot76` modifies the shared exit code in `agent_workflows/runner_shared.py`. Owner: `79qed-xof87`.
- Child `23qup-qot76` builds on `79qed-xof87` and proves that every host prompt invocation (including `--text`, `--file`, and positional inputs) returns `EXIT_PROMPT_TRANSPORT_OK` (`10`) on transport completion while `aw prompt run` and `aw research run` translate exit `10` cleanly without regressing tracked prompt execution or research participant lanes. Owner: `23qup-qot76`.
- Child `32wub-tic83` builds on `23qup-qot76` and proves across the combined Set that `command_surface.py`, `tests/test_exit_vocabulary_boundary.py`, host `--help`, `docs/cli-output-contract.md`, and specification `76hik-sih74` agree with the shipped code, and runs whole-Set mypy, conformance suites, bare core pytest (`python3 -m pytest`), `aw check all --agent`, and `aw sanitize --agent`. Owner: `32wub-tic83`.

## Deferred / out of scope (with reason)

- Rebuilding `aw {oc,agy,kiro} prompt` or `aw prompt run` from scratch: already shipped by `61qef-zed35` and `650402f8b`; this Set addresses only the three remaining gaps.
  - Carrier-Declined: base verbs already exist on `main`; no duplicate implementation is needed.
- Admitting `--type prompt` on `aw <host> run` and aligning `--type` refusal text with specification `76hik-sih74` Section 2.1: tracked separately in graduated backlog item `88wuz-zar83` (Set `runtypes`, child `67gir-mun66`).
  - Carrier: 88wuz-zar83

## Scope check

- Over-scope: this orchestrator owns coordination only and modifies no production code, docs, specs, or tests.
- Under-scope: none. Every remaining gap of backlog item `26wog-yab82` (`--text` flag, distinct non-run-and-verify exit/contract, and specification `76hik-sih74` preamble alignment) is assigned to a child row in `## Child IPDs, sequence, and dependencies` (`79qed-xof87`, `23qup-qot76`, or `32wub-tic83`).

## Required tests / validation

This orchestrator runs no tests directly. Child `32wub-tic83` performs whole-Set validation (`mypy` across all Set-modified modules, CLI conformance suites, bare `python3 -m pytest`, `aw check all --agent`, and `aw sanitize --agent`) after children `79qed-xof87` and `23qup-qot76` land.

## Open questions

None open on this orchestrator. (Child `23qup-qot76` owns `OQ-01` for maintainer confirmation of the public transport-only exit code integer, defaulting to `EXIT_PROMPT_TRANSPORT_OK = 10`; child `32wub-tic83` reflects the confirmed value.)

## Validation and cross-check (verify before reporting the Set complete)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'.

- [ ] V-01 validates E-01
  - Required evidence: paste `aw show 79qed-xof87` (or `aw ipd board --set hostprompt`) confirming child `79qed-xof87` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: paste `aw show 23qup-qot76` (or `aw ipd board --set hostprompt`) confirming child `23qup-qot76` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: paste `aw show 32wub-tic83` (or `aw ipd board --set hostprompt`) confirming child `32wub-tic83` reached `executed` under `.aw/records/plans/executed/` with `V-01`..`V-05` evidence recorded.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: orchestration only.

Execute only after human approval and after `aw ipd coverage 83giy-nag36` records that every parent obligation is child-covered. Open questions: none open on this orchestrator (child `23qup-qot76` owns `OQ-01` on `EXIT_PROMPT_TRANSPORT_OK`). Note for unattended Set execution: child `32wub-tic83` edits the dated preamble snapshot of approved specification `76hik-sih74`, so running Set `hostprompt` unattended requires `--ack-spec-edits <justification>` (specification `76hik-sih74` Section 2.5c). Scope fence (declared in `.aw/records/meta/83giy-nag36.jsonl`): `.aw/records/plans/pending/20261207-hostprompt-00-83giy-nag36-close-remaining-aw-host-prompt-gaps-from-spec-76hik-sih74.ipd.md`; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for any verification claimed in `V-01`..`V-03`; never claim child execution or test success without verifying it on disk. Commit only scoped changes with `aw commit 83giy-nag36 -- <paths>`; never push. Under a managed runner, the runner retires this orchestrator automatically once all three children in `## Child IPDs, sequence, and dependencies` (`79qed-xof87`, `23qup-qot76`, `32wub-tic83`) are `executed` on disk; outside a managed runner lane, finalize only through `aw ipd finalize 83giy-nag36 --actor <agent/model> --message <summary> --apply` after all three children are `executed` and every validation item passes (never use a raw `git mv` to `executed/`).
