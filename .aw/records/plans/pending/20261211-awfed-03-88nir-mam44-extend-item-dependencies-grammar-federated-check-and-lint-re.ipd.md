---
id: 88nir-mam44
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/88nir-mam44.jsonl; use `aw show 88nir-mam44`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Extend Item-Dependencies grammar, federated check and lint resolver, and dependency setter

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Extend the cross-IPD `Item-Dependencies` grammar with optional project qualifiers and Set targets, implement the lazy federated dependency index and verdict evaluator shared by `aw check`, `aw ipd lint`, the pre-commit dependency gate, and `aw ipd dependencies set`, enforce D4 and D8(b) federation config checks, and normalize self-qualified edges for backlog item `41gun-meg27` (requirements R4.1 through R4.3, R4.5, R4.6, and decisions D1, D2, D4, D5, D6, D8(b), D9, and D11). This Implementation Plan Document (IPD) is Order 03 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Orders 01 (`43rup-tad23`) and 02 (`70qiz-veg50`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Qualified `Item-Dependencies` grammar and rule vocabulary

- [x] E-01 Extend `agent_workflows/ipd_schema.py` (`ItemDependency`, `_parse_item_dependency_edge`, `parse_item_dependencies`, `canonical_item_dependencies`, and `item_dependency_cycles`) to support optional project qualifiers after the condition and Set targets per R4.1 and resolved `OQ-02` (Option 1): (a) artifact edges `executed:<id6>` / `executed:<name>/<id6>`, `exists:<type>:<id6>` / `exists:<type>:<name>/<id6>`, and `state:<type>:<status>:<id6>` / `state:<type>:<status>:<name>/<id6>` where `<type>` is in `ITEM_DEP_TYPES` (`"ipd"`, `"spec"`, `"backlog"`); and (b) Set-target edges `executed:set/<setid>` / `executed:<name>/set/<setid>` and `exists:set:set/<setid>` / `exists:set:<name>/set/<setid>`, rejecting `state:set:...`, type/target mismatches (such as `exists:ipd:set/<setid>` or `exists:set:<id6>`), and malformed slash forms. Validate `<name>` with `project_schema.validate_federation_name` and `<setid>` with `\A[a-z0-9]+(?:-[a-z0-9]+)*\Z` (`re.ASCII`, matching `artifact_naming._LEGACY_KEBAB_SETID_RE` so both mnemonic and legacy/singleton setids parse while rejecting traversal, uppercase, whitespace, and trailing newlines). Keep `ItemDependency` backward-compatible for 4-argument callers by adding `project: Optional[str] = None` as the fifth `NamedTuple` field, representing Set targets with `target_type="set"` and `id6=<setid>` (keeping `id6` a `str` so `artifact_meta.parse_item_dependencies_field` and `ipd_lint._format_dep_entry` round-trip qualified and Set edges without editing `artifact_meta.py`), and adding `is_set_target` and `set_id` properties, deterministic `canonical()` round-tripping, and a `None`-safe `_sort_key()` using `self.project or ""` (so unqualified edges preserve their exact existing order and never raise `TypeError` comparing `None` to `str`). Add `normalize_self_qualified(edge, local_project)` (D9), extend `item_dependency_cycles` to accept both legacy `Dict[str, List[str]]` and `QualifiedId(project, id6)` (imported from `agent_workflows/federation.py` from Order 01 `43rup-tad23`, using a `None`-safe sort key `(project or "", id6)` per D2), and define the six shared rule ID constants: `RULE_IPD_DEP_UNDECLARED_PEER = "check.ipd-dependency-undeclared-peer"`, `RULE_IPD_DEP_PEER_UNAVAILABLE = "check.ipd-dependency-peer-unavailable"`, `RULE_IPD_DEP_AMBIGUOUS_PEER = "check.ipd-dependency-ambiguous-peer"`, `RULE_IPD_DEP_SELF_QUALIFIED = "check.ipd-dependency-self-qualified"`, `RULE_FEDERATION_INVALID_CONFIG = "check.federation-invalid-config"`, and `RULE_FEDERATION_UNSUPPORTED_BACKEND = "check.federation-unsupported-backend"`.
  - Depends on: none
  - Expected outcome: Unqualified edges parse, format, and sort identically to today; qualified artifact edges and local/peer Set-target edges (`executed:[<name>/]set/<setid>`, `exists:set:[<name>/]set/<setid>`) parse, reject `state:set:...` and malformed targets, round-trip through `canonical()` and `artifact_meta.parse_item_dependencies_field`, and sort deterministically; self-qualified edges normalize via `normalize_self_qualified`; and `item_dependency_cycles` handles both bare `str` and `QualifiedId(project, id6)` graphs safely.
  - Execution state: performed

### Task group 2: Shared federated dependency evaluator and config checks

- [x] E-02 Update `agent_workflows/check_engine.py` (`RULE_REGISTRY`, `_DepIndex`, `build_dependency_index`, `_resolve_edge`, `evaluate_ipd_dependencies`, `check_ipd_dependencies`, `check_content`, `check_type`, and `check_types`) to register all six new rule IDs in `RULE_REGISTRY` (`RULE_IPD_DEP_UNDECLARED_PEER` and `RULE_IPD_DEP_AMBIGUOUS_PEER` as `"error"`, `I-08`; `RULE_IPD_DEP_PEER_UNAVAILABLE` and `RULE_IPD_DEP_SELF_QUALIFIED` as `"warning"`, `I-08`; `RULE_FEDERATION_INVALID_CONFIG` and `RULE_FEDERATION_UNSUPPORTED_BACKEND` as `"error"`, `""`), extend `_DepIndex` (with an optional default `sets` map populated from `ArtifactRecord.set_id` for `plans` records so existing 1-arg `_DepIndex(owners)` callers keep working), and add a lazy federated dependency index (`build_federated_dependency_index` (proposed)) keyed by `QualifiedId(project, id6)` (D2) that indexes only declared peers referenced by edges using `federation.resolve_peer` and `federation.inventory_peer_at_ref` (D6, read-only per R4.6, caching peer inventories by `(str(peer_root.resolve()), commit_hash)` inside `selectors.current_scan_cache()` without cross-repo leakage). Add `_resolve_federated_edge` (proposed) and update `_resolve_edge` / `evaluate_ipd_dependencies` (adding keyword `require_peers: bool = False`, threaded through `check_ipd_dependencies`, `check_content`, `check_type`, and `check_types`) so that: (1) self-qualified edges emit `RULE_IPD_DEP_SELF_QUALIFIED` (`severity="warning"`, offering the unqualified rewrite, D9) and resolve locally; (2) local self-dependency checks (`e.id6 == oid`) apply only to local artifact edges (`e.project is None and not e.is_set_target`), never colliding peer IDs (D2) or singleton Set targets; (3) the declared-peer check runs FIRST from tracked `project.json` `federation.peers` only, returning `undeclared-peer` (`RULE_IPD_DEP_UNDECLARED_PEER`, ALWAYS `"error"`, D1); (4) multi-repo registry collisions return `ambiguous-peer` (`RULE_IPD_DEP_AMBIGUOUS_PEER`, `"error"` naming candidates and the `local.json` pin remedy, D5); (5) missing, context-failed, ref-failed, or unsupported-backend peers return `unavailable` (`RULE_IPD_DEP_PEER_UNAVAILABLE`, `"warning"` by default and stamped `severity="error"` when `require_peers=True`, D1); (6) resolved peers validate artifact targets (`id6` + `artifact_type`) and Set targets (`PeerArtifact.artifact_type == "plans"` and `set_id == e.set_id`, matching local Set resolution against `_DepIndex.sets`) returning `ok`, `dangling`, or `ambiguous`; (7) for peer `executed:` edges, check retired targets (`superseded`/`not-executed`) against the peer's `PeerArtifact` rather than local `index.owners`, and skip local `_findings_blocks_for(repo_root, e.id6, ...)` for peer and Set edges so colliding IDs never trigger false local findings (D2); and (8) cross-project cycle detection builds a bounded `QualifiedId(project, id6)` graph from local plans and lazily visited resolved peers (`PeerArtifact.item_dependencies`, resolving each peer's own edges relative to that peer's project per D2). Also add `check_federation_config(repo_root)` (proposed), invoked once per `check_types` run when `collisions or "plans" in target` (never double-reported), locating `project.json` via `project_context.resolve_project_context` (with fallback to `<repo>/.aw/config/project.json` when malformed policy raises `ValueError`) to enforce D4 (`RULE_FEDERATION_INVALID_CONFIG` for missing `federation.name`, invalid `peers`, or invalid `ref`) and D8(b) (`RULE_FEDERATION_UNSUPPORTED_BACKEND`, including exact token `federation-unsupported-backend:<backend>` from `project_schema.check_federation_backend_supported` whenever any non-`repository` backend carries a `federation` block). Keep single-project repositories with no `federation` block completely unchanged.
  - Depends on: E-01
  - Expected outcome: `evaluate_ipd_dependencies` and `aw check` report `undeclared-peer` as `"error"` on every machine regardless of peer presence, `unavailable` as `severity="warning"` by default and `severity="error"` with `require_peers=True` (following `artifact_core.drift_exit_code`, where both `warning` and `error` exit 1 and only `info` exits 0), `ambiguous-peer` as `"error"`, self-qualified edges as `"warning"` with rewrite hint, local and peer Set targets accurately, cross-project cycles and `id6` collisions accurately under D2, and hand-written `federation` blocks in unsupported backends with `federation-unsupported-backend:<backend>`.
  - Execution state: performed

### Task group 3: Lint, pre-commit gate, setter, and CLI `--require-peers` wiring

- [x] E-03 Update `agent_workflows/ipd_lint.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, and `agent_workflows/cli.py` to thread `--require-peers` into `aw check` (`p_check` -> `_run_check` -> `check_engine.check_types`) and `aw ipd lint` (`p_ipd_lint` -> `ipd_lint.run_lint` -> `ipd_lint.lint_file` -> `check_engine.evaluate_ipd_dependencies`). In `agent_workflows/ipd_lint.py`: add `require_peers: bool = False` to `lint_file`; add `RULE_IPD_DEP_PEER_UNAVAILABLE` and `RULE_IPD_DEP_SELF_QUALIFIED` to `_ALWAYS_VISIBLE_ADVISORY_CODES` so warnings print visibly without `--detail`; and invoke the shared federated dependency rules from `check_engine.evaluate_ipd_dependencies` across ALL non-terminal evaluated checkpoints (`author`, `review-finalize`, `pre-execution`, `pre-transition`) whenever `result.disposition in (DISPOSITION_CONFORMING, DISPOSITION_ERROR)` (while keeping local `dangling`/`ambiguous`/`cycle`/`retired-target`/`missing` gated to `_DEP_BLOCKING_CHECKPOINTS` so existing `--phase author` draft behavior is unchanged), routing `RULE_IPD_DEP_UNDECLARED_PEER` and `RULE_IPD_DEP_AMBIGUOUS_PEER` always to blocking `diagnostics` (`DISPOSITION_ERROR`, exit 1), routing `RULE_IPD_DEP_PEER_UNAVAILABLE` to `advisories` (`DISPOSITION_CONFORMING`, exit 0) by default or blocking `diagnostics` (`DISPOSITION_ERROR`, exit 1) under `--require-peers`, and routing `RULE_IPD_DEP_SELF_QUALIFIED` always to `advisories` (`DISPOSITION_CONFORMING`, exit 0, D9). In `agent_workflows/hooks/ipd_dependency_statement_gate.py`, add `RULE_IPD_DEP_UNDECLARED_PEER` and `RULE_IPD_DEP_AMBIGUOUS_PEER` to `hard_rules` (keeping the opt-in pre-commit hook aligned with the single evaluator per spec `76hik-sih74` Section 2.10 without hard-refusing `unavailable` or `self-qualified` warnings).
  - Depends on: E-02
  - Expected outcome: `aw ipd lint` (at default `--phase author` and blocking phases alike) and `aw check` accept `--require-peers` and report identical verdicts from the one shared `check_engine` evaluator: `aw ipd lint` prints always-visible advisories and exits 0 on `unavailable` (without `--require-peers`) and `self-qualified`, fails exit 1 on `unavailable` with `--require-peers`, and always fails exit 1 on `undeclared-peer` and `ambiguous-peer`; `aw check` reports `severity="warning"` (`warnings >= 1, errors == 0`) on `unavailable` without `--require-peers` and `severity="error"` (`errors >= 1`) with `--require-peers`; and the pre-commit gate refuses staged `undeclared-peer` and `ambiguous-peer` edges.
  - Execution state: performed

- [x] E-04 Update `agent_workflows/status_set.py` (`resolve_dependency_edge_targets`, `run_dependencies_set_command`, and `run_dependencies_remove_command`) to delegate target resolution to the shared federated resolver in `check_engine` (preserving spec `76hik-sih74` Section 2.10 single-evaluator authority): normalize self-qualified edges via `ipd_schema.normalize_self_qualified(edge, local_project)` before resolving and writing (emitting an info notice naming the rewrite, deduplicating any duplicate created by normalization, and re-sorting canonically, D9); normalize self-qualified edges in `run_dependencies_remove_command` as well so operators can remove a normalized edge using either spelling; refuse `undeclared-peer`, `ambiguous-peer` (naming candidates and the `local.json` pin remedy), and `ambiguous` targets unconditionally with exit 2 and `"Refusing before making changes."` even when `--allow-dangling` is passed (R4.5, D1, D5); and refuse `unavailable` by default (exit 2) while admitting `unavailable` when `--allow-dangling` is passed with a loud warning naming the edge, peer, and `RULE_IPD_DEP_PEER_UNAVAILABLE` (R4.5).
  - Depends on: E-02
  - Expected outcome: `aw ipd dependencies set` accepts valid qualified artifact and Set-target edges (round-tripping cleanly through `.aw/records/meta/<id6>.jsonl`), writes self-qualified edges in deduplicated unqualified form with an info notice, always rejects undeclared or ambiguous peers (even with `--allow-dangling`), and admits `unavailable` peers only under `--allow-dangling` with an explicit warning; `aw ipd dependencies remove` removes qualified and self-qualified edges cleanly.
  - Execution state: performed

### Task group 4: Behavioral tests and type check

- [x] E-05 Author `tests/test_federation_dependencies.py` covering: qualified artifact and resolved `OQ-02` Set-target edge grammar (`executed:[<name>/]set/<setid>`, `exists:set:[<name>/]set/<setid>`, `state:set:...` and type/target mismatch rejection), canonicalization, `artifact_meta.parse_item_dependencies_field` round-trip, and `None`-safe deterministic sort order; `undeclared-peer` error with peer both present and absent on disk (D1); `unavailable` behavior in `aw ipd lint` (always-visible advisory, exit 0 at `--phase author` and blocking phases vs. exit 1 under `--require-peers`) and in `aw check` (`severity="warning"` vs. `severity="error"` under `--require-peers`, verifying `artifact_core.drift_exit_code` contrast per D1 and acceptance step 2); `ambiguous-peer` error vs. same-repo worktree collapse (D5, acceptance step 13); self-qualified edge lint always-visible advisory (exit 0), `aw check` warning, and `aw ipd dependencies set` rewrite/deduplication to unqualified form plus `remove` consistency (D9, acceptance step 13); `aw ipd dependencies set` rejection of undeclared/ambiguous peers (even with `--allow-dangling`) and `--allow-dangling` handling for unavailable peers (acceptance step 3); `hooks/ipd_dependency_statement_gate.py` refusing staged `undeclared-peer`/`ambiguous-peer` without hard-refusing `unavailable`/`self-qualified`; `aw check` reporting D4 invalid `federation` config (`RULE_FEDERATION_INVALID_CONFIG`) and hand-written `federation` blocks in companion, home, and `repository-untracked` projects with `federation-unsupported-backend:<backend>` (D8(b), acceptance step 16); local and peer Set-target resolution (`ok` vs. `dangling`, singleton `setid == id6` not falsely flagged as self-dependency); cross-project cycle detection keyed by `QualifiedId(project, id6)` with deliberate `id6` collision confirming zero false self-dependency, retired-target, or local review-findings bleed (D2); and unchanged behavior for single-project repos with no `federation` block. Run `python3 -m pytest tests/test_federation_dependencies.py tests/test_check_engine.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_dependencies.py`, `tests/test_check_engine.py`, `tests/test_ipd_dependency_check.py`, and `tests/test_ipd_dependency_statement_gate.py` pass with 0 failures and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/ipd_schema.py::ItemDependency` is currently a 4-field `NamedTuple(kind, target_type, status, id6)` parsed by `_parse_item_dependency_edge` and `parse_item_dependencies`; `agent_workflows/artifact_meta.py::parse_item_dependencies_field` requires `target_type`, `target_id6`, and `raw` to be `str`, and `agent_workflows/ipd_lint.py::_format_dep_entry` prefers `raw`, so keeping `target_type="set"` and `id6=<setid>` with optional `project: Optional[str] = None` preserves full backward compatibility without touching `artifact_meta.py`.
- `agent_workflows/status_set.py::resolve_dependency_edge_targets`, `agent_workflows/ipd_lint.py::lint_file`, and `agent_workflows/hooks/ipd_dependency_statement_gate.py::check` all delegate to `agent_workflows/check_engine.py` (`build_dependency_index`, `_resolve_edge`, and `evaluate_ipd_dependencies`), enforcing spec `76hik-sih74` Section 2.10 (one shared evaluator across check, lint, pre-commit hook, and setter).
- `agent_workflows/ipd_schema.py::ITEM_DEP_TYPES` currently holds `("ipd", "spec", "backlog")`; keeping `"set"` outside `ITEM_DEP_TYPES` keeps `state:set:...` rejected while supporting resolved `OQ-02` Set targets (`executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`).
- `agent_workflows/artifact_core.py::drift_exit_code` returns `1` for both `error` and `warning` findings and `0` only for `info` or clean results; `aw check` therefore distinguishes `unavailable` by severity (`warning` vs. `error` under `--require-peers`), whereas `aw ipd lint` routes `unavailable` (without `--require-peers`) and `self-qualified` to `_ALWAYS_VISIBLE_ADVISORY_CODES` (`advisories`, `conforming`/exit 0) and upgrades `unavailable` under `--require-peers` to `diagnostics` (`error`/exit 1).
- `agent_workflows/check_engine.py::evaluate_ipd_dependencies` caches dependency graphs inside `selectors.current_scan_cache()`; federated peer indexes must cache lazily per `(str(peer_root.resolve()), commit_hash)` without leaking across repos.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/ipd_schema.py::_parse_item_dependency_edge` rejects any target containing `/` (project qualifier or Set target), preventing cross-repository and Set edges from parsing. |
| F-02 | High | Medium | Correctness | `agent_workflows/check_engine.py::build_dependency_index` and `evaluate_ipd_dependencies` inventory only `repo_root` keyed by bare `id6` without Set indexing or peer isolation, causing cross-repo edges to fail as dangling and colliding identical IDs across sibling repositories (D2). |
| F-03 | Medium | Low | Correctness | `agent_workflows/status_set.py::run_dependencies_set_command`, `agent_workflows/ipd_lint.py::lint_file`, and `agent_workflows/hooks/ipd_dependency_statement_gate.py::check` have no `undeclared-peer`, `unavailable`, `ambiguous-peer`, or self-qualification normalization path (D1, D5, D9). |

## Proposed changes (ordered, validatable)

### Federated dependency entities and resolution flow

```mermaid
erDiagram
    IPD_SCHEMA ||--o{ ITEM_DEPENDENCY : parses
    FEDERATION_RESOLVER ||--o{ PEER_INVENTORY : reads_at_ref
    CHECK_ENGINE ||--|| IPD_SCHEMA : validates_edges_with
    CHECK_ENGINE ||--|| FEDERATION_RESOLVER : lazily_indexes_peers
    CHECK_ENGINE ||--o{ FEDERATION_CONFIG_CHECK : enforces_d4_d8b
    IPD_LINT ||--|| CHECK_ENGINE : delegates_verdicts_to
    PRECOMMIT_GATE ||--|| CHECK_ENGINE : delegates_verdicts_to
    STATUS_SET ||--|| CHECK_ENGINE : delegates_resolution_to
    CLI ||--|| CHECK_ENGINE : threads_require_peers_to
    CLI ||--|| IPD_LINT : threads_require_peers_to
```

```mermaid
flowchart TD
    Edge["Parse edge in ipd_schema._parse_item_dependency_edge (artifact or OQ-02 set target)"] --> Qual{"Has project qualifier?"}
    Qual -->|No| Local["Resolve in local project index (id6 or _DepIndex.sets)"]
    Qual -->|Yes| Self{"qualifier == local federation.name?"}
    Self -->|Yes| Norm["Warn self-qualified (D9); normalize to local"]
    Norm --> Local
    Self -->|No| Decl{"qualifier in tracked federation.peers?"}
    Decl -->|No| Undec["Verdict: undeclared-peer (ALWAYS error, D1)"]
    Decl -->|Yes| Res["federation.resolve_peer(repo, qualifier)"]
    Res --> State{"Peer resolution status"}
    State -->|ambiguous-peer| Ambig["Verdict: ambiguous-peer (error + local.json remedy, D5)"]
    State -->|unavailable| Unav["Verdict: unavailable (check: warning/error; lint: advisory/error with --require-peers, D1)"]
    State -->|resolved| Inv["Lookup artifact or Set target in lazy peer ref inventory (D6)"]
    Inv --> Match{"Matches 0, 1, or >1?"}
    Match -->|0| Dang["Verdict: dangling"]
    Match -->|1| Ok["Verdict: ok (peer retired check on PeerArtifact; no local findings bleed)"]
    Match -->|>1| AmbId["Verdict: ambiguous"]
```

1. **`agent_workflows/ipd_schema.py` (Remediation Risk: Medium):** Extend `ItemDependency` (`project: Optional[str] = None`, Set targets with `target_type="set"` and `id6=<setid>` per resolved `OQ-02`), edge parser, canonical renderer, `None`-safe `_sort_key()`, self-qualification normalizer, `QualifiedId(project, id6)` cycle helper, and six canonical rule ID constants.
2. **`agent_workflows/check_engine.py` (Remediation Risk: Medium):** Register all six rules in `RULE_REGISTRY`, add `_DepIndex.sets`, implement lazy federated index (`build_federated_dependency_index` (proposed)), `_resolve_federated_edge` (proposed), D1/D2/D5/D9 edge resolution and bounded cross-project cycle detection, `check_federation_config` (proposed) enforcing D4/D8(b), and `require_peers` threading through `check_types` -> `check_type` -> `check_content` -> `check_ipd_dependencies` -> `evaluate_ipd_dependencies`.
3. **`agent_workflows/ipd_lint.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, and `agent_workflows/cli.py` (Remediation Risk: Low):** Wire `--require-peers`, expose federated verdicts across all evaluated lint checkpoints (including default `--phase author`) with `_ALWAYS_VISIBLE_ADVISORY_CODES` for `unavailable` (default) and `self-qualified`, and refuse staged `undeclared-peer`/`ambiguous-peer` in the pre-commit gate.
4. **`agent_workflows/status_set.py` (Remediation Risk: Low):** Update `resolve_dependency_edge_targets`, `run_dependencies_set_command`, and `run_dependencies_remove_command` to share the federated resolver, normalize/deduplicate self-qualified edges, and enforce D1/D5/R4.5 refusal rules.
5. **`tests/test_federation_dependencies.py` (Remediation Risk: Low):** Add comprehensive behavioral tests for all verdicts, resolved `OQ-02` Set targets, `id6` collisions, `--require-peers`, pre-commit gate, and D4/D8(b) config rules.

## Deferred / out of scope (with reason)

- Peer resolution primitives and git-ref reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
  - Carrier-Evidence: .aw/records/plans/executed/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md
- Orchestrator qualified `CONFIRM` rows, child table IDs, IPD-S408, `aw ipd board`, and `aw ipd execute-set`: owned by Order 04 (`92zed-meq66`).
  - Carrier: 92zed-meq66
- Multi-project `aw attention --federation`: owned by Order 05 (`46gay-suz87`).
  - Carrier: 46gay-suz87
- Runner runtime satisfaction (`edge_satisfied`), preflight refusal, and `--allow-unavailable-peers`: owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59

## Scope check

- Over-scope: none. Declared `scope_paths` contain 7 concrete files (`agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/cli.py`, and `tests/test_federation_dependencies.py`, within the 8-path `IPD-Z603` bound) covering edge grammar, shared checker/lint/pre-commit-hook/setter evaluation, and tests.
- Under-scope: none. Every static grammar, resolved `OQ-02` Set-target, resolution, config-check, pre-commit alignment, and setter requirement of R4.1 through R4.3, R4.5, D1, D2, D4, D5, D8(b), and D9 is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_dependencies.py` with 0 failures.
- `python3 -m pytest tests/test_check_engine.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py` confirming zero regression in single-project dependency checks and the pre-commit dependency gate.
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

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "grammar or canonical or cycle"` confirming qualified `executed:`, `exists:`, `state:`, and resolved `OQ-02` Set-target edges (`executed:[<name>/]set/<setid>`, `exists:set:[<name>/]set/<setid>`, rejecting `state:set:...` and type/target mismatches) parse, round-trip through `canonical()` and `artifact_meta.parse_item_dependencies_field`, sort deterministically with `None`-safe keys, normalize self-qualified edges, and detect cross-project cycles keyed by `QualifiedId(project, id6)` alongside legacy `str` graphs. Code path: `agent_workflows/ipd_schema.py::_parse_item_dependency_edge`, `parse_item_dependencies`, `normalize_self_qualified` (proposed), and `item_dependency_cycles` (updated by E-01).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_dependencies.py -k "grammar or canonical or cycle"
    ....                                                                     [100%]
    NOTE: 4 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 1.95s
    ```
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "check_engine or verdict or unsupported_backend or collision"` confirming `RULE_REGISTRY` severity registration, `undeclared-peer` error (peer present and absent), `unavailable` `severity="warning"` vs. `severity="error"` under `--require-peers` (plus `artifact_core.drift_exit_code` contrast), `ambiguous-peer` error, self-qualified warning, local and peer Set-target resolution, D2 `id6`-collision isolation (no false self-dependency, retired-target, or local review-findings bleed), D4 invalid `federation` config findings, and D8(b) `federation-unsupported-backend:<backend>` check findings across `companion`, `home`, and `repository-untracked` backends. Code path: `agent_workflows/check_engine.py::build_federated_dependency_index` (proposed), `_resolve_federated_edge` (proposed), `_resolve_edge`, `evaluate_ipd_dependencies`, `check_federation_config` (proposed), and `check_types` (updated by E-02).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_dependencies.py -k "check_engine or verdict or unsupported_backend or collision"
    ...                                                                      [100%]
    NOTE: 5 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    3 passed in 2.35s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "lint_cli or require_peers or precommit"` confirming `aw ipd lint` (at default `--phase author` and blocking phases alike) emits always-visible advisories with exit 0 on `unavailable` (without `--require-peers`) and `self-qualified`, fails exit 1 on `unavailable` with `--require-peers`, and always fails exit 1 on `undeclared-peer` and `ambiguous-peer`; `aw check` honors `--require-peers` with matching verdicts and severities; and `hooks/ipd_dependency_statement_gate.py` refuses staged `undeclared-peer` and `ambiguous-peer` without hard-refusing `unavailable` or `self-qualified`. Code path: `agent_workflows/ipd_lint.py::lint_file`, `agent_workflows/hooks/ipd_dependency_statement_gate.py::check`, and `agent_workflows/cli.py::_run_check` (updated by E-03).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_dependencies.py -k "lint_cli or require_peers or precommit"
    .                                                                        [100%]
    NOTE: 7 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1 passed in 2.48s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_dependencies.py -k "dependencies_set or dependencies_remove"` confirming `aw ipd dependencies set` accepts valid qualified artifact and Set-target edges (persisting cleanly into `.aw/records/meta/<id6>.jsonl`), normalizes and deduplicates self-qualified edges to unqualified form with an info notice, refuses `undeclared-peer` and `ambiguous-peer` even with `--allow-dangling`, and admits `unavailable` only with `--allow-dangling` plus a warning naming `RULE_IPD_DEP_PEER_UNAVAILABLE`; and `aw ipd dependencies remove` removes qualified and self-qualified edges cleanly. Code path: `agent_workflows/status_set.py::resolve_dependency_edge_targets`, `run_dependencies_set_command`, and `run_dependencies_remove_command` (updated by E-04).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_dependencies.py -k "dependencies_set or dependencies_remove"
    .                                                                        [100%]
    NOTE: 7 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    1 passed in 2.61s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_dependencies.py tests/test_check_engine.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_dependencies.py` (created by E-05).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_dependencies.py tests/test_check_engine.py tests/test_ipd_dependency_check.py tests/test_ipd_dependency_statement_gate.py
    ........................................................................ [ 73%]
    ..........................                                               [100%]
    NOTE: 2 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus'); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    98 passed in 4.91s

    $ python3 -m mypy agent_workflows
    Success: no issues found in 252 source files

    $ aw suite
    3832 passed, 1 skipped, 7 warnings in 49.76s
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 88nir-mam44 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-02` is resolved (2026-12-21 maintainer decision, Option 1: support `executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`, reject `state:set:...` as malformed).
2. Scope fence: declared `scope_paths` are `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`, `agent_workflows/hooks/ipd_dependency_statement_gate.py`, `agent_workflows/cli.py`, and `tests/test_federation_dependencies.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 88nir-mam44 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 88nir-mam44 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
