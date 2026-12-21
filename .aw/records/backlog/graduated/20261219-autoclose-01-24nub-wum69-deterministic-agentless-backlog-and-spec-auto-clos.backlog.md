---
id: 24nub-wum69
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/24nub-wum69.jsonl; use `aw show 24nub-wum69`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

Today, `agent_workflows/runner_shared.py::process_backlog_close` runs only inside the runner merge path when a runner lands a plan carrying `from_backlog`. Two deterministic closeout gaps remain that leave completed records open until a human or an agent manually closes them:

1. **Backlog closeout gaps outside the runner merge path:** When the final carrier of a `graduated` or `open` backlog item reaches a terminal state via manual `aw ipd finalize`, hand retirement (`aw ipd set superseded` or `aw ipd set not-executed`), or Set orchestrator retirement (`ipd_lifecycle.retire_orchestrator`), no deterministic hook evaluates whether all linked carriers are now terminal and closes the backlog item to `done` with cited evidence.
2. **No deterministic spec auto-closeout:** When every implementing plan linked to an `approved` or `implementing` specification (via `from_spec` or `graduated_to`) reaches `executed` (or an accepted terminal disposition with all required work executed), nothing advances the specification deterministically to `implemented` with the executed plan or orchestrator cited as `--evidence`. As a result, completed specs (for example `76yeh-wib20` and `72zaw-gop28`) sit indefinitely at `approved` until an operator closes them by hand.

Both checks are pure graph and metadata predicates over tracked `.aw/records/` state. They require zero LLM or agent turns.

## Process flow

```mermaid
flowchart TD
    A["Final plan transition lands (runner merge, aw ipd finalize, retirement, or orchestrator retire)"] --> B{"All linked carriers of parent backlog terminal with required work executed?"}
    B -->|Yes| C["Deterministically close backlog to done with cited executed IPD paths and commit SHA"]
    B -->|No| D["Leave backlog open or graduated; record remaining carriers"]
    C --> E{"All linked implementing plans of parent spec terminal with required work executed?"}
    D --> E
    E -->|Yes and gates satisfied| F["Deterministically advance spec implementing -> implemented with cited executed IPD evidence"]
    E -->|No or gate/deferred IDs remain| G["Leave spec active and record blocking reason"]
```

## Expected outcome

Whenever a plan or orchestrator reaches a terminal state through either a managed runner or a direct `aw ipd` lifecycle command (`aw ipd finalize`, `aw ipd set superseded`, `aw ipd set not-executed`, or `retire_orchestrator`), `aw` runs a deterministic, zero-agent closeout pass:

1. **Backlog items:** If every linked carrier (`from_backlog` and `graduated_to`) is terminal, required work reached `executed`, and all release-gate and close-gate checks pass (`check_engine.evaluate_blocking_close`), transition the backlog item to `done` automatically with cited executed IPD paths and commit SHA, emitting zero agent turns.
2. **Specifications:** If every linked implementing plan (`from_spec` and `graduated_to`) is terminal with required work `executed`, and the spec carries no unresolved deferred IDs or open blocking gates (`specs._deferred_ids_refusal`), advance the spec deterministically through `implementing -> implemented` with the executed orchestrator or plan path as `--evidence`, emitting zero agent turns.
3. **Fail-closed safety:** If any sibling carrier is still non-terminal, if a required carrier ended in `not-executed` without a live replacement, or if a gate refuses closeout, leave the parent artifact untouched and emit a concise diagnostic naming what remains.
4. **Update `AGENTS.md` and docs** so the spec-closeout ownership rule aligns with deterministic tool-owned closeout.

## Acceptance criteria

- Behavioral tests cover deterministic zero-agent backlog closeout on both the runner merge path and manual `aw ipd finalize` / `aw ipd set` retirement paths, proving `done` transition with cited evidence when the last carrier lands and refusal (staying `graduated`) while any sibling remains pending.
- Behavioral tests cover deterministic zero-agent spec closeout (`approved -> implementing -> implemented` and `implementing -> implemented`) when the final linked plan or orchestrator reaches `executed`, proving `--evidence` resolves to the executed plan and verifying fail-closed refusal when any linked plan is pending or when deferred IDs remain unresolved.
- No LLM, subprocess agent, or network call is invoked during closeout evaluation.
- `python3 -m mypy agent_workflows`, bare `python3 -m pytest`, and `aw check` pass with 0 regressions.
