---
id: 99boc-jij54
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/99boc-jij54.jsonl; use `aw show 99boc-jij54`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Author federation specification and docs and execute whole-Set acceptance evidence

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Document the cross-repository project federation contract across user docs, shell completions, and a normative specification record, add an end-to-end federation test suite, and capture all 16 live acceptance evidence steps plus both test tiers (`python3 -m pytest` and `make test-all`) on combined HEAD for open backlog item `41gun-meg27` (decisions D1 through D12 and acceptance steps 1 through 16). This Implementation Plan Document (IPD) is Order 07 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 06 (`71nib-dif59`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Documentation, shell completions, and normative specification

- [ ] E-01 Update `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` to document and complete: `aw install --name` / `--no-register`, `aw config` federation keys (`federation.name`, `federation.peers`, `federation.ref`, `federation.paths.<name>`), `aw project list [--prune]` and `aw project peers [--public]`, project-qualified `Item-Dependencies` grammar (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, `<name>/set/<setid>`), `--require-peers`, qualified orchestrator `CONFIRM <name>/<id6> REACHED <status>` rows, `aw attention --federation` / `--projects` / `--check-peers` / `--public`, and `--allow-unavailable-peers '<why>'`. Write zero em or en dashes in user-facing prose (`GEMINI.md` Rule 3).
  - Depends on: none
  - Expected outcome: User-facing CLI documentation, plan lifecycle README, and shell completions accurately reflect all new federation verbs, flags, grammar tokens, and refusal codes with zero em or en dashes.
  - Execution state: pending

- [ ] E-02 Author the normative cross-repository federation specification using `aw specs new --title "Cross-repository AW project federation" --slug cross-repo-project-federation --from-backlog 41gun-meg27 --apply` (addressing `41gun-meg27`'s requirement that graduation produces a spec for the grammar change, new verdicts, and new config keys), documenting the delivered federation config schema, 3-tier resolution, git-ref authority, edge grammar, verdicts, orchestrator rules, attention mode, and runner semantics (D1 through D12), proofread per `.aw/system/workflows/technical-writing/technical-writing.md` including requirement 12 diagrams, and advance it to `to-review` via `aw specs set to-review <spec-id> --message ...` (never asserting `--by-human` without human sign-off).
  - Depends on: E-01
  - Expected outcome: A conforming specification artifact exists under `.aw/records/specs/` (with its metadata log under `.aw/records/meta/`), links `From-Backlog: 41gun-meg27`, has status `to-review`, and passes `aw specs check` and `aw check`.
  - Execution state: pending

### Task group 2: End-to-end acceptance suite and live 16-step verification

- [ ] E-03 Author `tests/test_federation_e2e.py` implementing automated behavioral end-to-end tests in isolated temporary directories and isolated `AW_HOME` covering all 16 acceptance evidence scenarios of backlog `41gun-meg27`: (1) 3-repo scratch federation `alpha`, `beta`, `gamma` with `aw project list` and `aw project peers` (D10 superseding `aw federation list`); (2) `beta` plan `executed:alpha/<id6>` across pending, finalized-unpushed vs. pushed+fetched (or ref-authority per `OQ-01`), absent-peer warning, and `--require-peers` error; (3) `aw ipd dependencies set` rejecting undeclared peer; (4) `beta` orchestrator `CONFIRM alpha/<id6> REACHED executed` conforming and IPD-S408 `unavailable` info; (5) `aw attention --federation` text, JSON (`project`, `peers`), and `--public` zero absolute paths; (6) `aw oc run` hold (`peer-unavailable:alpha`), release, and unmodified `alpha` (`git status` / `git log`); (7) fresh `aw install` registry write and unwritable `AW_HOME` warning; (8) cross-machine `beta` copy with `local.json` `federation.paths` provenance; (10) `id6` collision between `alpha` and `beta` plus `gamma -> beta -> alpha` depth chain; (11) orchestrator retirement (`peer-children-unfinished`, `peer-unavailable`, retire); (12) ref authority vs. working-tree move and ref/commit provenance; (13) undeclared-peer, `ambiguous-peer` vs. worktree collapse, and self-qualified rewrite + warning; (14) `--allow-unavailable-peers '<why>'` recorded in `aw runs` and refused without justification; (15) identical step 6 scenario through both `aw oc run` and `aw agy run`; and (16) unsupported backend refusal (`public-target-private-companion` and `home`) on `aw install`, `aw config`, `aw check`, and peer resolution.
  - Depends on: E-01
  - Expected outcome: `python3 -m pytest tests/test_federation_e2e.py` passes with 0 failures and exercises every acceptance scenario without touching any file outside temp directories.
  - Execution state: pending

- [ ] E-04 Execute a live scratch-directory walkthrough script against combined HEAD (in a temporary directory with isolated `AW_HOME`, cleaned up after capture) demonstrating actual command outputs for acceptance steps 1 through 8 and 10 through 16 (including `aw project list`, `aw project peers`, `aw ipd lint`, `aw check`, `aw ipd dependencies set`, `aw attention --federation --format json --public`, `aw oc run` and `aw agy run` parity, `aw runs`, and unsupported backend checks), and paste the captured outputs into `V-04`.
  - Depends on: E-02, E-03
  - Expected outcome: Every acceptance evidence step (1 through 8 and 10 through 16) is demonstrated by real pasted command output on combined HEAD.
  - Execution state: pending

### Task group 3: Whole-Set dual-tier test and repository gate verification

- [ ] E-05 Run whole-Set validation on combined HEAD per D12 and repository gates: bare `python3 -m pytest` (core tier), `make test-all` (thorough tier), `python3 -m mypy agent_workflows`, `aw check --agent`, `aw attention --check`, and `aw sanitize --agent`. Paste all runner outputs into `V-05`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: Bare `python3 -m pytest` exits 0, `make test-all` exits 0, `python3 -m mypy agent_workflows` reports 0 issues, and `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` all exit 0 cleanly.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `41gun-meg27` Decision D12 mandates pasting output from BOTH bare `python3 -m pytest` and `make test-all`, plus running acceptance step 6 through BOTH `aw oc run` and `aw agy run` with identical outcomes.
- `41gun-meg27` Decision D10 replaces the pre-decision `aw federation list` wording in Acceptance step 1 with `aw project list` and `aw project peers`; `V-04` demonstrates both `aw project list` and `aw project peers`.
- `41gun-meg27` Scope limits note that graduation needs a specification covering the new grammar, verdicts, and config keys; `aw specs new --from-backlog 41gun-meg27 --apply` creates a conformant spec and metadata log, and agents must never invoke `aw specs set approved --by-human` without explicit human approval.
- `GEMINI.md` Rule 3 forbids em dashes and en dashes in user-facing prose (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`).
- Bare `python3 -m pytest` must never receive `-n0`, extra `-q`, or `-p no:randomly` (`GEMINI.md` Rule 5).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | Medium | Low | Documentation | `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` need synchronized entries for all federation commands, flags, and grammar extensions delivered by Orders 01 through 06. |
| F-02 | High | Low | Governance | Backlog `41gun-meg27` requires a normative specification for the grammar change, new verdicts, and new config keys, and requires pasted outputs from all 16 acceptance steps plus both `python3 -m pytest` and `make test-all` (D12). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    E1["E-01: Update docs/cli-human-guide.md, plans/README.md, completion.py"] --> E2["E-02: Author normative federation spec (to-review)"]
    E1 --> E3["E-03: Author tests/test_federation_e2e.py (16 acceptance scenarios)"]
    E2 --> E4["E-04: Capture live scratch-federation command outputs"]
    E3 --> E4
    E4 --> E5["E-05: Run bare pytest, make test-all, mypy, aw check, aw attention --check, aw sanitize"]
```

1. **`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, and `agent_workflows/completion.py` (Remediation Risk: Low):** Document and complete all federation CLI verbs, flags, config keys, and edge/row grammar with zero em or en dashes.
2. **`.aw/records/specs/` and `.aw/records/meta/` (Remediation Risk: Low):** Author the normative federation specification via `aw specs new --from-backlog 41gun-meg27 --apply` and advance it to `to-review`.
3. **`tests/test_federation_e2e.py` (Remediation Risk: Low):** Automate all 16 acceptance scenarios in isolated temp repositories.
4. **Whole-Set live verification and dual-tier test run (Remediation Risk: Low):** Capture live command outputs for steps 1 through 16 and paste bare `python3 -m pytest`, `make test-all`, `mypy`, `aw check`, `aw attention --check`, and `aw sanitize` results on combined HEAD.

## Deferred / out of scope (with reason)

- Human approval of the newly authored federation specification (`aw specs set approved <spec-id> --by-human`): requires maintainer review after Order 07 lands (`to-review` is the furthest status an unattended worker may set).
  - Carrier-Declined: human approval is a maintainer gate and cannot be executed by an unattended worker.
- Companion-backed federation support: gated separately after `80qed-pib34` and explicitly excluded from first version by backlog `41gun-meg27` D8(b).
  - Carrier-Declined: backlog 41gun-meg27 D8(b) restricts first-version federation to `records_backend: repository` peers only.

## Scope check

- Over-scope: none. Declared `scope_paths` contain 6 concrete paths (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, `.aw/records/specs/`, `.aw/records/meta/`, `tests/test_federation_e2e.py`), within the 8-path `IPD-Z603` bound.
- Under-scope: none. All 16 acceptance evidence steps, dual-tier testing (`pytest` + `make test-all`), dual-host runner verification (`aw oc run` + `aw agy run`), documentation, completions, and normative spec authoring are covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_e2e.py` (0 failures).
- Live scratch-federation command outputs covering all 16 acceptance evidence steps.
- Bare `python3 -m pytest` (core tier, 0 failures) AND `make test-all` (thorough tier, 0 failures) per D12.
- `python3 -m mypy agent_workflows` (0 issues).
- `aw check --agent`, `aw attention --check`, and `aw sanitize --agent` (all exit 0).

## Spec / documentation sync

This plan directly performs the specification and documentation sync for Set `awfed` (`docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, and the new normative federation spec under `.aw/records/specs/`).

## Open questions

No independent open questions. Per the 2026-12-19 maintainer resolution of `OQ-01` in Order 01 (`43rup-tad23`): document and verify the refined remote-first ref rule (`federation.ref` > `origin/HEAD` -> `origin/main` with no silent local fallback when a remote exists > zero-remote local `refs/heads/main`/`master` fallback) and strictly read-only v1 federation (no `--fetch-peers` flag; acceptance step 2 tests a peer with a bare `origin` remote and acceptance step 12 tests a zero-remote local-only peer). No reason was given.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_completion.py` (0 failures) plus `aw sanitize --agent` confirming zero em/en dashes or leaks in `docs/cli-human-guide.md` and `.aw/records/plans/README.md`. Code paths: `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste actual outputs of `aw show <new-spec-id> --history`, `aw specs check`, and `aw check --agent` confirming the new federation specification carries `From-Backlog: 41gun-meg27`, status `to-review`, and passes all checks. Code paths: `.aw/records/specs/` and `.aw/records/meta/` (created by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste actual output of `python3 -m pytest tests/test_federation_e2e.py` showing 0 failures across all 16 acceptance scenarios. Code path: `tests/test_federation_e2e.py` (created by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste actual captured command outputs from the scratch-directory 3-repo (`alpha`, `beta`, `gamma`) verification run covering acceptance steps 1 through 8 and 10 through 16, explicitly demonstrating `aw project list`, `aw project peers`, `aw ipd lint`, `aw check --require-peers`, `aw ipd dependencies set`, orchestrator IPD-S408, `aw attention --federation --format json --public`, `aw oc run` and `aw agy run` parity with empty `git -C alpha status --porcelain`, unwritable `AW_HOME` warning, cross-machine `local.json` binding, `id6` collision, orchestrator retirement refusals and completion, ref authority vs. working-tree move, `ambiguous-peer` vs. worktree collapse, self-qualified rewrite, `--allow-unavailable-peers '<why>'` in `aw runs`, and unsupported backend refusal (`public-target-private-companion`, `home`). Code paths: Orders 01 through 06 modules verified on combined HEAD by E-04.
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual runner outputs on combined HEAD covering all Set `awfed` units (`agent_workflows/federation.py`, `agent_workflows/project_schema.py`, `agent_workflows/project_registry.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_schema.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/orchestrator_readiness.py`, `agent_workflows/attention.py`, `agent_workflows/runner_shared.py`, and `tests/test_federation_e2e.py`): (1) bare `python3 -m pytest` (0 failures), (2) `make test-all` (0 failures, D12), (3) `python3 -m mypy agent_workflows` (0 issues), (4) `aw check --agent` (exit 0), (5) `aw attention --check` (exit 0), and (6) `aw sanitize --agent` (exit 0). Code paths: combined HEAD across Orders 01 through 07 verified by E-05.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 99boc-jij54 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: none (follows `OQ-01` resolution from Order 01 `43rup-tad23`).
2. Scope fence: declared `scope_paths` are `docs/cli-human-guide.md`, `.aw/records/plans/README.md`, `agent_workflows/completion.py`, `.aw/records/specs/`, `.aw/records/meta/`, and `tests/test_federation_e2e.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 99boc-jij54 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 99boc-jij54 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
