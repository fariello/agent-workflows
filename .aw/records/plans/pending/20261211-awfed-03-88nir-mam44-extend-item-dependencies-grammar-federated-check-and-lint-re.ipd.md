---
id: 88nir-mam44
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/88nir-mam44.jsonl; use `aw show 88nir-mam44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extend Item-Dependencies grammar, federated check and lint resolver, and dependency setter

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Extend the cross-IPD `Item-Dependencies` grammar with optional project qualifiers, implement the lazy federated dependency index and verdict evaluator shared by `aw check`, `aw ipd lint`, and `aw ipd dependencies set`, enforce D4 and D8(b) federation config checks, and normalize self-qualified edges for open backlog item `41gun-meg27` (requirements R4.1 through R4.3, R4.5, R4.6, and decisions D1, D2, D4, D5, D6, D8(b), D9, and D11). This Implementation Plan Document (IPD) is Order 03 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Orders 01 (`43rup-tad23`) and 02 (`70qiz-veg50`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Qualified `Item-Dependencies` grammar and rule vocabulary

- [ ] E-01 Extend `agent_workflows/ipd_schema.py` (`ItemDependency`, `_parse_item_dependency_edge`, `parse_item_dependencies`, `canonical_item_dependencies`, and `item_dependency_cycles`) to support optional project qualifiers after the condition (`executed:<name>/<id6>`, `exists:<type>:<name>/<id6>`, `state:<type>:<status>:<name>/<id6>`, and Set targets `<name>/set/<setid>` per R4.1 and `OQ-02`). Add `project: Optional[str] = None` and Set-target support to `ItemDependency` with deterministic `canonical()` round-tripping, `_sort_key()` ordering, `project_schema.validate_federation_name` validation, `normalize_self_qualified(edge, local_project)` (D9), `QualifiedId(project, id6)` cycle-detection support (D2), and the shared rule IDs `RULE_IPD_DEP_UNDECLARED_PEER`, `RULE_IPD_DEP_PEER_UNAVAILABLE`, `RULE_IPD_DEP_AMBIGUOUS_PEER`, `RULE_IPD_DEP_SELF_QUALIFIED`, `RULE_FEDERATION_INVALID_CONFIG`, and `RULE_FEDERATION_UNSUPPORTED_BACKEND`.
  - Depends on: none
  - Expected outcome: Unqualified edges parse and format identically to today; qualified artifact and Set edges parse, validate, round-trip through `canonical()`, and sort deterministically; self-qualified edges normalize to unqualified form via `normalize_self_qualified`.
  - Execution state: pending

### Task group 2: Shared federated dependency evaluator and config checks

- [ ] E-02 Update `agent_workflows/check_engine.py` (`build_dependency_index`, `_resolve_edge`, `evaluate_ipd_dependencies`, and `run_checks`) to add a lazy federated dependency index (`build_federated_dependency_index`) keyed by `QualifiedId(project, id6)` (D2) that indexes only declared peers referenced by edges using `federation.resolve_peer` and `federation.inventory_peer_at_ref` (D6, read-only per R4.6). Update `_resolve_edge` / `_resolve_federated_edge` so that: (1) self-qualified edges emit a warning `RULE_IPD_DEP_SELF_QUALIFIED` offering the unqualified rewrite (D9) and resolve locally; (2) the declared-peer check runs FIRST from tracked `project.json` `federation.peers` only, returning `undeclared-peer` (ALWAYS an error, D1); (3) resolved peers check target existence/ambiguity against the peer's ref inventory; (4) missing or unsupported-backend peers return `unavailable` (warning by default, error when `require_peers=True`, D1); and (5) multi-repo registry collisions return `ambiguous-peer` (error naming candidates and `local.json` pin remedy, D5). Also add tracked `project.json` federation checks in `check_engine` enforcing D4 (missing `federation.name` or invalid peers) and D8(b) (`federation-unsupported-backend:<backend>` for any non-`repository` backend carrying a `federation` block). Keep single-project repositories with no `federation` block completely unchanged.
  - Depends on: E-01
  - Expected outcome: `evaluate_ipd_dependencies` and `aw check` report `undeclared-peer` as an error on every machine regardless of peer presence, `unavailable` as a warning by default and an error with `require_peers=True`, `ambiguous-peer` as an error, self-qualified edges as a warning with rewrite hint, and hand-written `federation` blocks in unsupported backends as `federation-unsupported-backend:<backend>`.
  - Execution state: pending

### Task group 3: Lint, setter, and CLI `--require-peers` wiring

- [ ] E-03 Update `agent_workflows/ipd_lint.py` and `agent_workflows/cli.py` to thread `--require-peers` into `aw check` and `aw ipd lint`, surface `undeclared-peer` and `ambiguous-peer` as errors, `unavailable` as warning by default or error under `--require-peers`, and `RULE_IPD_DEP_SELF_QUALIFIED` as a warning offering the unqualified rewrite (R4.3, D1, D9).
  - Depends on: E-02
  - Expected outcome: `aw ipd lint` and `aw check` accept `--require-peers`, report identical verdicts from the one shared `check_engine` evaluator, warn on `unavailable` without `--require-peers`, fail non-zero on `unavailable` with `--require-peers`, and always fail non-zero on `undeclared-peer` and `ambiguous-peer`.
  - Execution state: pending

- [ ] E-04 Update `agent_workflows/status_set.py` (`resolve_dependency_edge_targets` and `run_dependencies_set_command`) to delegate to the shared federated resolver in `check_engine` (preserving spec `76hik-sih74` Section 2.10 single-evaluator authority): normalize self-qualified edges to their unqualified form before writing (with an info notice, D9); refuse `undeclared-peer` and `ambiguous-peer` unconditionally even when `--allow-dangling` is passed (R4.5, D1, D5); and refuse `unavailable` by default while permitting `unavailable` with a loud warning when `--allow-dangling` is passed (R4.5).
  - Depends on: E-02
  - Expected outcome: `aw ipd dependencies set` accepts valid qualified edges, writes self-qualified edges in unqualified form, always rejects undeclared or ambiguous peers (even with `--allow-dangling`), and admits `unavailable` peers only under `--allow-dangling` with an explicit warning.
  - Execution state: pending

### Task group 4: Behavioral tests and type check

- [ ] E-05 Author `tests/test_federation_dependencies.py` covering: qualified edge grammar parsing, canonicalization, and deterministic sort order; `undeclared-peer` error with peer both present and absent on disk (D1); `unavailable` warning by default and error with `--require-peers` (D1, acceptance step 2); `ambiguous-peer` vs. same-repo worktree collapse (D5, acceptance step 13); self-qualified edge lint warning and setter rewrite to unqualified form (D9, acceptance step 13); `aw ipd dependencies set` rejection of undeclared peers and `--allow-dangling` handling for unavailable peers (acceptance step 3); `aw check` reporting hand-written `federation` blocks in companion/home projects as `federation-unsupported-backend:<backend>` (D8(b), acceptance step 16); cross-project cycle detection keyed by `(project, id6)` with deliberate id6 collision (D2); and unchanged behavior for single-project repos with no `federation` block. Run `python3 -m pytest tests/test_federation_dependencies.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_dependencies.py` pass with 0 failures and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_schema.py::ItemDependency` is currently a 4-field `NamedTuple(kind, target_type, status, id6)` parsed by `_parse_item_dependency_edge` and `parse_item_dependencies`.
- `agent_workflows/status_set.py::resolve_dependency_edge_targets` explicitly delegates to `check_engine.build_dependency_index` and `check_engine._resolve_edge` (spec `76hik-sih74` Section 2.10: one shared evaluator for checker, lint, pre-commit hook, and setter).
- `agent_workflows/ipd_schema.py::ITEM_DEP_TYPES` currently holds `("ipd", "spec", "backlog")`; Set targets (`<name>/set/<setid>`) extend the target grammar cleanly without breaking existing artifact types.
- `agent_workflows/check_engine.py::evaluate_ipd_dependencies` caches dependency graphs inside `selectors.current_scan_cache()`; federated peer indexes must cache lazily per `(peer_root, ref_commit)` without leaking across repos.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/ipd_schema.py::_parse_item_dependency_edge` rejects any target containing `/` (project qualifier), preventing cross-repository edges from parsing. |
| F-02 | High | Medium | Correctness | `agent_workflows/check_engine.py::build_dependency_index` inventories only `repo_root` keyed by bare `id6`, causing cross-repo edges to fail as dangling and colliding identical IDs across sibling repositories (D2). |
| F-03 | Medium | Low | Correctness | `agent_workflows/status_set.py::run_dependencies_set_command` has no `undeclared-peer`, `unavailable`, `ambiguous-peer`, or self-qualification normalization path (D1, D5, D9). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    Edge["Parse edge in ipd_schema._parse_item_dependency_edge"] --> Qual{"Has project qualifier?"}
    Qual -->|No| Local["Resolve in local project index"]
    Qual -->|Yes| Self{"qualifier == local federation.name?"}
    Self -->|Yes| Norm["Warn self-qualified (D9); normalize to local"]
    Norm --> Local
    Self -->|No| Decl{"qualifier in tracked federation.peers?"}
    Decl -->|No| Undec["Verdict: undeclared-peer (ALWAYS error, D1)"]
    Decl -->|Yes| Res["federation.resolve_peer(repo, qualifier)"]
    Res --> State{"Peer resolution status"}
    State -->|ambiguous-peer| Ambig["Verdict: ambiguous-peer (error + local.json remedy, D5)"]
    State -->|unavailable| Unav["Verdict: unavailable (warn; error with --require-peers, D1)"]
    State -->|resolved| Inv["Lookup target in lazy peer ref inventory (D6)"]
    Inv --> Match{"Matches 0, 1, or >1?"}
    Match -->|0| Dang["Verdict: dangling"]
    Match -->|1| Ok["Verdict: ok"]
    Match -->|>1| AmbId["Verdict: ambiguous"]
```

1. **`agent_workflows/ipd_schema.py` (Remediation Risk: Medium):** Extend `ItemDependency`, edge parser, canonical renderer, self-qualification normalizer, `(project, id6)` cycle helper, and shared rule IDs.
2. **`agent_workflows/check_engine.py` (Remediation Risk: Medium):** Implement lazy federated index, D1/D5/D9 edge resolution verdicts, D4/D8(b) config checks, and `require_peers` severity handling.
3. **`agent_workflows/ipd_lint.py` and `agent_workflows/cli.py` (Remediation Risk: Low):** Wire `--require-peers` and surface federated diagnostics uniformly across `aw check` and `aw ipd lint`.
4. **`agent_workflows/status_set.py` (Remediation Risk: Low):** Update `resolve_dependency_edge_targets` and `run_dependencies_set_command` to share the federated resolver, normalize self-qualified edges, and enforce D1/D5/R4.5 refusal rules.
5. **`tests/test_federation_dependencies.py` (Remediation Risk: Low):** Add comprehensive behavioral tests for all verdicts, flags, and config rules.

## Deferred / out of scope (with reason)

- Peer resolution primitives and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
- Orchestrator qualified `CONFIRM` rows, child table IDs, IPD-S408, `aw ipd board`, and `aw ipd execute-set`: owned by Order 04 (`92zed-meq66`).
  - Carrier: 92zed-meq66
- Multi-project `aw attention --federation`: owned by Order 05 (`46gay-suz87`).
  - Carrier: 46gay-suz87
- Runner runtime satisfaction (`edge_satisfied`), preflight refusal, and `--allow-unavailable-peers`: owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59

## Scope check

- Over-scope: none. Declared `scope_paths` contain 6 concrete files (within the 8-path `IPD-Z603` bound) covering edge grammar, shared checker/lint/setter evaluation, and tests.
- Under-scope: none. Every static grammar, resolution, config-check, and setter requirement of R4.1 through R4.3, R4.5, D1, D2, D4, D5, D8(b), and D9 is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_dependencies.py` with 0 failures.
- `python3 -m pytest tests/test_check_engine.py` confirming zero regression in single-project dependency checks.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

Grammar and rule-code documentation in `.aw/records/plans/README.md`, `docs/cli-human-guide.md`, and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

### OQ-02: Set-target edge syntax and satisfaction semantics for `<name>/set/<setid>` (R4.1)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Backlog `41gun-meg27` R4.1 states "A Set target is `<alias>/set/<setid>`" alongside `executed:<alias>/<id6>`, `exists:<type>:<alias>/<id6>`, and `state:<type>:<status>:<alias>/<id6>`, but does not state explicitly which condition prefixes admit a Set target or whether `executed:<name>/set/<setid>` checks the Set's Order-0 orchestrator, every child in the Set, or both. **Unresolved (editorial note)**: marked `Blocking: no` at initial authoring so `IPD-Q501` does not block automated `BACKLOG-GRADUATE-IPD` conformance; `/plan-review` and the maintainer should confirm before approval. Candidate choices: (Option 1, recommended) Support `executed:<name>/set/<setid>` (and local `executed:set/<setid>`) satisfied when the Set's Order-0 orchestrator is in `plans/executed/` at the peer integration ref (or, when no orchestrator exists, every child plan of `<setid>` is in `plans/executed/`), plus `exists:set:<name>/set/<setid>` checking that at least one plan in `<setid>` exists at the ref; reject `state:set:...` as malformed. (Option 2) Admit Set targets only under `executed:<name>/set/<setid>` and require every child plan of `<setid>` to be in `plans/executed/` regardless of orchestrator presence. Recommended answer: Option 1. RESOLVED 2026-12-21 by the user via /askme: Option 1 (support executed:<name>/set/<setid> and local executed:set/<setid> satisfied when the set Order 00 orchestrator is in plans/executed/ at the peer integration ref, or every child plan when no orchestrator exists, plus exists:set:<name>/set/<setid> and local exists:set:set/<setid>; reject state:set:... as malformed). No reason was given.
- Carrier-Declined: confirmed in this plan during `/plan-review` and maintainer approval before execution begins.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "grammar or canonical or cycle"` confirming qualified `executed:`, `exists:`, `state:`, and Set-target edges parse, round-trip through `canonical()`, sort deterministically, normalize self-qualified edges, and detect cross-project cycles keyed by `(project, id6)`. Code path: `agent_workflows/ipd_schema.py::_parse_item_dependency_edge`, `parse_item_dependencies`, `normalize_self_qualified`, and `item_dependency_cycles` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "check_engine or verdict or unsupported_backend"` confirming `undeclared-peer` error (peer present and absent), `unavailable` warning vs. `--require-peers` error, `ambiguous-peer` error, self-qualified warning, and `federation-unsupported-backend:<backend>` check findings. Code path: `agent_workflows/check_engine.py::build_federated_dependency_index`, `_resolve_edge`, and `evaluate_ipd_dependencies` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "lint_cli or require_peers"` confirming `aw ipd lint` and `aw check` honor `--require-peers` and agree on all verdicts. Code path: `agent_workflows/ipd_lint.py` and `agent_workflows/cli.py` (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "dependencies_set"` confirming `aw ipd dependencies set` accepts valid qualified edges, normalizes self-qualified edges to unqualified form, refuses `undeclared-peer` and `ambiguous-peer` even with `--allow-dangling`, and admits `unavailable` only with `--allow-dangling` plus warning. Code path: `agent_workflows/status_set.py::resolve_dependency_edge_targets` and `run_dependencies_set_command` (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_dependencies.py tests/test_check_engine.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_dependencies.py` (created by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88nir-mam44 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-02` (Set-target edge semantics) should be confirmed by the maintainer at review before approval.
2. Scope fence: declared `scope_paths` are `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`, `agent_workflows/cli.py`, and `tests/test_federation_dependencies.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 88nir-mam44 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88nir-mam44 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
