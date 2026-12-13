---
id: 88net-zih61
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/88net-zih61.jsonl; use `aw show 88net-zih61`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Update engine templates, AGENTS.md, quickstart, and code comments for relocated review-event writer

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Update the managed `AGENTS.md` and `.aw/AGENT_QUICKSTART.md` templates in `agent_workflows/engine.py` to name `aw meta log-review` (shipped by prerequisite child `66kos-fij26`, Order 01), regenerate `AGENTS.md` and `.aw/system/managed-sections.json` via `tools/regen_agents_block.py`, sync `.aw/AGENT_QUICKSTART.md`, and clean the remaining `aw reviews` docstrings and comments in `agent_workflows/ipd_schema.py` and `agent_workflows/check_engine.py` so zero stale `aw reviews` references remain anywhere in `agent_workflows/` or agent-instruction files.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Engine templates and regenerated agent instructions

- [ ] E-01 Update the `AGENTS.md` managed-section generator and `_AGENT_QUICKSTART_TEMPLATE` in `agent_workflows/engine.py`, then regenerate `AGENTS.md` and `.aw/system/managed-sections.json` using `tools/regen_agents_block.py`.
  1. Confirm the shipped subcommand name from `agent_workflows/command_surface.py::COMMAND_INVENTORY` (delivered by `66kos-fij26`; `aw meta log-review`).
  2. In `agent_workflows/engine.py`, replace the `aw reviews record` reference inside `agent_workflows/engine.py::agents_pointer_prose` (execution-contract attestation paragraph) and both `aw reviews record` references inside `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` with `aw meta log-review`.
  3. Run `python3 -m tools.regen_agents_block` to rewrite the `<!-- aw:block -->` region of `AGENTS.md` and update the matching section sha256 entry in `.aw/system/managed-sections.json` (never run `aw install .` on this repo).
  - Depends on: none
  - Expected outcome: `agent_workflows/engine.py`, `AGENTS.md`, and `.aw/system/managed-sections.json` are in step with `aw meta log-review`, and `python3 -m tools.regen_agents_block --check` exits 0.
  - Execution state: pending

- [ ] E-02 Sync `.aw/AGENT_QUICKSTART.md` with `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` so both `aw reviews record` occurrences become `aw meta log-review`.
  1. Update `.aw/AGENT_QUICKSTART.md` to match `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` byte-for-byte (both the attestation rule and the command-to-field table row), ensuring zero em or en dashes are introduced.
  - Depends on: E-01
  - Expected outcome: `.aw/AGENT_QUICKSTART.md` matches `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` byte-for-byte and carries zero `aw reviews record` references.
  - Execution state: pending

### Task group 2: Remaining code comments and docstrings

- [ ] E-03 Update remaining `aw reviews` docstrings and comments in `agent_workflows/ipd_schema.py` and `agent_workflows/check_engine.py`.
  1. In `agent_workflows/ipd_schema.py`, replace all five `aw reviews record` references in module docstrings and comments (`READINESS_VALUES`, `REVIEW_DEPTH_VALUES`, and `readiness` field documentation) with `aw meta log-review`.
  2. In `agent_workflows/check_engine.py` (comment on `"check.review-decision-unescalated"`), replace the stale `aw reviews decisions` comment with `aw show review-decisions`.
  - Depends on: E-01
  - Expected outcome: `git grep -n -E "aw reviews|reviews record|reviews-record" -- agent_workflows/` returns 0 matches across the entire Python package.
  - Execution state: pending

### Task group 3: Validation and scoped commit

- [ ] E-04 Run managed-section, installer, type-check, and full repository validation checks, then commit path-scoped with `aw commit 88net-zih61 -- <paths>`.
  1. Run `python3 -m tools.regen_agents_block --check` and confirm exit 0.
  2. Run `git grep -n -E "aw reviews|reviews record|reviews-record" -- agent_workflows/ AGENTS.md .aw/AGENT_QUICKSTART.md` and confirm 0 matches.
  3. Run `python3 -m pytest tests/test_agents_section_records.py tests/test_installer.py tests/test_cutover_log_defects_unmarked_h1.py` and `python3 -m mypy agent_workflows/engine.py agent_workflows/ipd_schema.py agent_workflows/check_engine.py`.
  4. Run bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent`.
  5. Commit only the modified files in declared `scope_paths` (plus this plan) using `aw commit 88net-zih61 -- <paths>`.
  - Depends on: E-02, E-03
  - Expected outcome: All managed-section, installer, mypy, pytest, attention, and sanitizer checks pass cleanly, and a path-scoped commit lands in the lane worktree.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `tests/test_agents_section_records.py::test_live_agents_md_section_records_are_current` enforces that `.aw/system/managed-sections.json` hashes stay current with `AGENTS.md` and `agent_workflows/engine.py`; running `python3 -m tools.regen_agents_block` updates `AGENTS.md` and `.aw/system/managed-sections.json` without touching `GEMINI.md` or unrelated manifest entries.
- `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE` is the template installed to `.aw/AGENT_QUICKSTART.md` in target repositories and checked by `agent_workflows/placement_switch.py`.
- User-facing prose in `AGENTS.md` and `.aw/AGENT_QUICKSTART.md` must contain zero em or en dashes (`AGENTS.md` execution contract).

## Findings

| Id | Evidence | Finding |
|---|---|---|
| F-01 | `agent_workflows/engine.py::agents_pointer_prose` and `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, `AGENTS.md`, `.aw/AGENT_QUICKSTART.md` | Both `AGENTS.md` (1 hit) and `.aw/AGENT_QUICKSTART.md` (2 hits), plus their source strings in `agent_workflows/engine.py` (3 hits), tell agents to run `aw reviews record`. |
| F-02 | `agent_workflows/ipd_schema.py` (5 hits) and `agent_workflows/check_engine.py` (`"check.review-decision-unescalated"` comment, 1 hit) | Remaining stale `aw reviews record` and `aw reviews decisions` docstrings and comments inside `agent_workflows/` violate backlog `28jiz-mif11` Acceptance criteria ("Zero stale `aw reviews record` references remain across `agent_workflows/`"). |

## Proposed changes (ordered, validatable)

1. `E-01`: Update `agent_workflows/engine.py` and run `python3 -m tools.regen_agents_block` to update `AGENTS.md` and `.aw/system/managed-sections.json`.
2. `E-02`: Sync `.aw/AGENT_QUICKSTART.md` with `engine._AGENT_QUICKSTART_TEMPLATE`.
3. `E-03`: Clean remaining `aw reviews` references in `agent_workflows/ipd_schema.py` and `agent_workflows/check_engine.py`.
4. `E-04`: Verify `regen_agents_block --check`, zero-hit grep across `agent_workflows/`, `AGENTS.md`, and `.aw/AGENT_QUICKSTART.md`, targeted pytest, mypy, bare pytest, `aw attention --check`, and `aw sanitize --agent`, then commit path-scoped.

```mermaid
flowchart LR
    C1["Child 66kos-fij26 landed:<br/>aw meta log-review"] --> E1["E-01: engine.py + regen_agents_block<br/>(AGENTS.md & managed-sections.json)"]
    E1 --> E2["E-02: .aw/AGENT_QUICKSTART.md"]
    E1 --> E3["E-03: ipd_schema.py &<br/>check_engine.py comments"]
    E2 --> E4["E-04: regen --check, grep, mypy,<br/>pytest, attention, sanitize"]
    E3 --> E4
```

## Deferred / out of scope (with reason)

- Updating `.aw/system/workflows/`: assigned to sibling child `60feb-gig31` (Order 02).
  - Carrier-Evidence: .aw/records/plans/executed/20261210-renamerevie-02-60feb-gig31-update-plan-review-and-spec-review-workflow-prompts-for-relo.ipd.md
- Updating `docs/`, `.aw/records/*/README.md`, and `CHANGELOG.md`: assigned to sibling child `80dew-xag29` (Order 04).
  - Carrier: 80dew-xag29
- Updating implemented specs and remaining test fixture `actor.tool` strings: assigned to sibling child `62gaz-ver17` (Order 05).
  - Carrier: 62gaz-ver17

## Scope check

- Over-scope: none. Only the engine template source, its regenerated `AGENTS.md` and `.aw/system/managed-sections.json` outputs, `.aw/AGENT_QUICKSTART.md`, and the two remaining Python modules with stale comments are modified.
- Under-scope: none. After this plan executes on top of `66kos-fij26`, zero `aw reviews`, `reviews record`, or `reviews-record` references remain anywhere in `agent_workflows/`, `AGENTS.md`, or `.aw/AGENT_QUICKSTART.md`.

## Required tests / validation

- `python3 -m tools.regen_agents_block --check` (exit 0) (`V-01`, `V-04`).
- `git grep -n -E "aw reviews|reviews record|reviews-record" -- agent_workflows/ AGENTS.md .aw/AGENT_QUICKSTART.md` (0 matches) (`V-03`, `V-04`).
- `python3 -m pytest tests/test_agents_section_records.py tests/test_installer.py tests/test_cutover_log_defects_unmarked_h1.py`, `python3 -m mypy agent_workflows/engine.py agent_workflows/ipd_schema.py agent_workflows/check_engine.py`, bare `python3 -m pytest`, `aw attention --check`, and `aw sanitize --agent` (`V-04`).

## Spec / documentation sync

- Updates `AGENTS.md` and `.aw/AGENT_QUICKSTART.md` via `agent_workflows/engine.py` and `tools/regen_agents_block.py`, plus docstrings in `agent_workflows/ipd_schema.py` and comments in `agent_workflows/check_engine.py`.
- User docs and specifications are updated by sibling children `80dew-xag29` and `62gaz-ver17`.

## Open questions

None open. (Prerequisite child `66kos-fij26` owns non-blocking `OQ-01` confirming `aw meta log-review`; this plan runs after `66kos-fij26` is `executed` and matches the exact subcommand shipped there.)

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition), as distinct from items demanding a diff, a file's content, or a test result which are reachable by construction, name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: paste `python3 -m tools.regen_agents_block --check` output (exit 0) and `git diff agent_workflows/engine.py AGENTS.md .aw/system/managed-sections.json` confirming `AGENTS.md` and its recorded section hash match the updated generator. Code path: `tools/regen_agents_block.py::reconcile` over `agent_workflows/engine.py::agents_managed_sections` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: paste `git diff .aw/AGENT_QUICKSTART.md` and the exit-0 check `python3 -c "from pathlib import Path; from agent_workflows import engine; assert Path('.aw/AGENT_QUICKSTART.md').read_text(encoding='utf-8') == engine._AGENT_QUICKSTART_TEMPLATE; print('exact match')"` confirming byte-for-byte parity with `agent_workflows/engine.py::_AGENT_QUICKSTART_TEMPLATE`, zero `aw reviews record` occurrences, and zero em or en dashes.
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: paste `git diff agent_workflows/ipd_schema.py agent_workflows/check_engine.py` and `git grep -n -E "aw reviews|reviews record|reviews-record" -- agent_workflows/` returning 0 matches across the entire `agent_workflows/` package.
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: paste actual outputs of `python3 -m tools.regen_agents_block --check` (exit 0), `git grep -n -E "aw reviews|reviews record|reviews-record" -- agent_workflows/ AGENTS.md .aw/AGENT_QUICKSTART.md` (0 matches), `python3 -m pytest tests/test_agents_section_records.py tests/test_installer.py tests/test_cutover_log_defects_unmarked_h1.py` (0 failures), `python3 -m mypy agent_workflows/engine.py agent_workflows/ipd_schema.py agent_workflows/check_engine.py` (0 issues), bare `python3 -m pytest` (pass summary), `aw attention --check` (exit 0), `aw sanitize --agent` (`outcome: clean`, `findings: 0`), and the `aw commit 88net-zih61` commit hash.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval (`Status: approved`) and after prerequisite child `66kos-fij26` reaches `executed`; open questions: none open on this child. Work in an isolated git worktree, never directly on `main`. Scope fence (declared `scope_paths` in `.aw/records/meta/88net-zih61.jsonl`, inspected with `aw show 88net-zih61`): only the six declared work files plus this plan file; justify any required edit outside declared `scope_paths` with `--scope-reason` at finalize, and acknowledge any declared path left unmodified with `--scope-ack`. Honesty rule: paste the actual command output for every command named in `V-01` through `V-04`; never claim a check passed without running it. Commit only through `aw commit 88net-zih61 -- <paths>`; never push. Lifecycle transition: after `aw ipd lint --phase pre-transition` conforms and every `V-*` reads `pass` with pasted evidence, stop in a managed runner lane so the runner runs `aw ipd finalize`; in a hand-run session run `aw ipd finalize 88net-zih61 --actor <agent/model> --message "<summary>" --apply` (never use a raw `git mv` to `executed/`).
