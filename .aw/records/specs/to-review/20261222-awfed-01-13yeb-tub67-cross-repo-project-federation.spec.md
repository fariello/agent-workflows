---
id: 13yeb-tub67
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/13yeb-tub67.jsonl; use `aw show 13yeb-tub67`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Cross-repository AW project federation

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## 1. Scope and purpose

This specification defines the normative contract for read-only cross-repository agent-workflows (AW) project federation, graduating backlog item `41gun-meg27` (requirements R1 through R7, maintainer decisions D1 through D12, and resolved open questions `OQ-01` through `OQ-03`) as implemented by plan Set `awfed` (orchestrator `18pup-fuc99`, children `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `46gay-suz87`, `71nib-dif59`, and `99boc-jij54`).

Federation connects separate git repositories that each maintain their own AW project, tracked records, Implementation Plan Documents (IPDs), scope fences, isolated worktree lanes, and commits. Federation adds cross-project reads only.

### 1.1 Terminology

- **Federation name:** The portable lowercase ASCII kebab-case identifier stored in a repository's tracked `.aw/config/project.json` under `federation.name` (Decision D11).
- **Project qualifier:** The `<name>/` prefix placed after the edge condition in a qualified dependency or orchestrator child reference (Decision D11).
- **Integration ref:** The git reference on a peer repository from which AW reads peer artifact state via read-only git plumbing (Decision D6 and resolved `OQ-01`).
- **QualifiedId:** The `(project, id6)` tuple (`agent_workflows/federation.py::QualifiedId`) used as the node key whenever more than one project is in view (Decision D2).

### 1.2 Invariants and non-goals

1. **Read-only peer invariant (R4.6):** No federation code path may write, stage, commit, merge, move, or fetch in a peer repository. Every git command run against a peer must operate read-only and must leave `git -C <peer> status --porcelain` and `git -C <peer> log` unchanged.
2. **Single-project compatibility:** A repository without a `federation` block must behave identically to a single-project AW repository. Unqualified edges keep their local meaning and existing on-disk authority.
3. **First-version backend boundary (D8(b)):** First-version federation supports `records_backend: repository` projects only. Projects using `companion`, `home`, or `repository-untracked` backends are refused from declaring federation and resolve as `unavailable` with reason `federation-unsupported-backend:<backend>`. Companion-backed federation is deferred until backlog `80qed-pib34` resolves companion placement.
4. **Out of scope:** Plans whose `scope_paths` span multiple repositories, repository-aliased `scope_paths`, one companion records repository serving multiple code repositories, and git-submodule commit or lane handling remain outside this specification.

## 2. Federation entities and architecture

```mermaid
erDiagram
    PROJECT_POLICY ||--o{ DECLARED_PEER : declares
    LOCAL_BINDING ||--o{ PEER_RESOLUTION : pins
    AW_HOME_REGISTRY ||--o{ PEER_RESOLUTION : locates
    DECLARED_PEER ||--|| PEER_RESOLUTION : resolves_to
    PEER_RESOLUTION ||--o| PEER_REF_RESOLUTION : reads_ref
    PEER_REF_RESOLUTION ||--o| PEER_INVENTORY : builds
    PEER_INVENTORY ||--o{ QUALIFIED_DEPENDENCY : satisfies
    PEER_INVENTORY ||--o{ ATTENTION_ITEM : projects
```

Primary implementation modules:

- Policy and local schemas: `agent_workflows/project_schema.py` (`parse_portable_policy`, `parse_local_binding`, `validate_federation_name`, `validate_federation_ref`, `check_federation_backend_supported`).
- Registry and pruning: `agent_workflows/project_registry.py` (`ProjectRegistryEntry`, `register_or_update_project`, `list_projects`, `prune_registry`).
- Peer resolver and read-only git-ref inventory: `agent_workflows/federation.py` (`QualifiedId`, `PeerResolution`, `PeerRefResolution`, `resolve_peer`, `resolve_all_peers`, `resolve_peer_integration_ref`, `inventory_peer_at_ref`).
- Configuration and CLI: `agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`.
- Dependency grammar, checks, lint, and setter: `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`.
- Orchestrator readiness, board, and Set planning: `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`.
- Multi-project attention: `agent_workflows/attention_contract.py`, `agent_workflows/attention.py`.
- Cross-host runners and run viewer: `agent_workflows/runner_shared.py`, `agent_workflows/run_viewer.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`.

## 3. Configuration schema, install registration, and project verbs

### 3.1 Tracked project policy (`.aw/config/project.json`)

The optional `federation` object in tracked `.aw/config/project.json` carries three keys (R1.1, R3.1, D4, D11):

| Key | Type | Required | Rule |
| --- | --- | --- | --- |
| `federation.name` | `string` | Required whenever `federation` is present | Must match `FEDERATION_NAME_RE` (`\A[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z`). Never auto-derived from directory names, remotes, or `project_id` (D4). |
| `federation.peers` | `list[string]` | Optional (defaults to `[]`) | Each entry must satisfy `validate_federation_name`. Contains federation names only, never filesystem paths. Must not duplicate entries or list the project's own name. |
| `federation.ref` | `string` | Optional | Must satisfy `validate_federation_ref` (valid non-empty git ref name without whitespace, control characters, or traversal tokens). Overrides the peer's default integration ref (D6, `OQ-01`). |

A repository without a `federation` block has no federation name and cannot be referenced by any peer. `aw check` reports malformed tracked federation blocks as `check.federation-invalid-config` (`error` severity).

### 3.2 Machine-local peer bindings (`.aw/config/local.json`)

Untracked `.aw/config/local.json` supports an optional `federation.paths` mapping from peer federation name to an absolute local checkout path (`agent_workflows/project_schema.py::parse_local_binding`). Each key must satisfy `validate_federation_name` and each value must be a non-empty absolute path string. Local path bindings are never tracked in git.

### 3.3 `AW_HOME` registry and `aw install` auto-registration (R2, D5, D10)

1. `ProjectRegistryEntry` in `AW_HOME/config/registry.json` stores `federation_name: Optional[str]` beside `project_id`, `target_paths`, `delivery_mode`, `records_backend`, and `enabled_hosts` (R1.3, D11).
2. Every successful `aw install` or update calls `project_registry.register_or_update_project` idempotently unless `--no-register` is passed (R2.1, D5).
3. If `AW_HOME` cannot be written, `aw install` must succeed (exit `0`) and emit a visible warning naming `aw project attach` as the manual remedy (R2.2).
4. `aw install --name <name>` validates `<name>`, refuses unsupported backends per D8(b), writes `federation.name` into tracked `.aw/config/project.json`, and records `federation_name` in the registry (R1.2). Interactive install may suggest the directory name as a prompt default but must write the accepted value explicitly (D4).
5. `aw install_wizard` and `aw placement_switch` preserve existing `federation` policy blocks when re-writing `project.json`.

### 3.4 `aw config` and `aw project` CLI verbs (R2.3, D10)

- **`aw config` federation keys:** `aw config get`, `set`, and `unset` support `federation.name`, `federation.peers`, `federation.ref`, and `federation.paths.<name>`. `aw config add <peer> to federation.peers`, `aw config remove <peer> from federation.peers` (alias `rm`), and `aw config is <peer> in federation.peers` manage peer membership. Every federation config verb accepts `--dir DIR` to target another checkout, enforces D4 name validation and D8(b) backend guards on writes, and keeps `AW_HOME/config/registry.json` `federation_name` synchronized when `federation.name` changes.
- **`aw project list [--prune]`:** Lists every registered project with `federation_name`, `project_id`, `target_paths`, and per-path existence across human, `--json`, and `--agent` outputs. `--prune` removes entries whose target paths all fail to exist on disk (explicitly invoked only, never automatic; D5).
- **`aw project peers [--dir DIR | --repo DIR] [--public]`:** Resolves every peer declared in `federation.peers` and displays `name`, `status`, `root_source`, `ref_name`, `commit_hash`, `local_ahead_hint`, and `reason` across human, `--json`, and `--agent` outputs. `--public` omits and redacts all local absolute filesystem paths.

## 4. Peer resolution and read-only git-ref authority

### 4.1 Three-tier peer resolution (R3.2, R3.3, D4, D5, D8)

```mermaid
flowchart TD
    Start["Resolve declared peer name"] --> Tier1{"Tier 1: local.json federation.paths.name set?"}
    Tier1 -->|Yes| Verify1["Verify security, backend D8(b), and tracked name D4"]
    Verify1 -->|Pass| Resolved["status: resolved (local-binding)"]
    Verify1 -->|Fail| UnavailPin["status: unavailable (fail closed on broken pin)"]
    Tier1 -->|No| Tier2["Tier 2: collect AW_HOME registry candidates"]
    Tier2 --> Filter["Drop missing paths and D4 name mismatches; collapse by git common_dir (D5)"]
    Filter --> Count{"Distinct valid candidates?"}
    Count -->|1| ResolvedReg["status: resolved (registry)"]
    Count -->|"> 1"| Ambig["status: ambiguous-peer (list candidates)"]
    Count -->|0| Tier3{"Tier 3: sibling dir named peer exists and passes D4/D8(b)?"}
    Tier3 -->|Yes| ResolvedSib["status: resolved (sibling-dir)"]
    Tier3 -->|No| Unavail["status: unavailable"]
```

1. **Tier 1 (`local-binding`):** If `.aw/config/local.json` (on the current checkout or, when inside a linked worktree, on the main worktree) defines `federation.paths.<name>`, resolution checks only that pinned path. A broken or mismatched explicit pin fails closed as `unavailable` rather than silently falling through to lower tiers.
2. **Tier 2 (`registry`):** Collects `AW_HOME/config/registry.json` target paths matching `federation_name == <name>`, drops nonexistent paths and candidates whose tracked `federation.name` does not match (D4), collapses linked git worktrees sharing a git `common_dir` to their main worktree so runner lanes (`.aw/worktrees/<id6>`) never create false ambiguity (D5), and returns `ambiguous-peer` listing the conflicting roots if more than one distinct repository remains.
3. **Tier 3 (`sibling-dir`):** Checks `<main-checkout-parent>/<name>` when neither Tier 1 nor Tier 2 matched.
4. **Context delegation and security (D8(a), D8(b)):** Every candidate path must pass `project_registry._check_registry_path_security` containment rules, resolve its records root via `project_context.resolve_project_context` (never assuming `<peer>/.aw/records`), verify `records_backend == repository` (else `unavailable` with reason `federation-unsupported-backend:<backend>`), and confirm that its own tracked `federation.name` equals the requested name.

### 4.2 Four-step integration-ref precedence (D6, resolved `OQ-01`)

```mermaid
flowchart TD
    RefStart["Resolve peer integration ref (read-only)"] --> S1{"1. Peer federation.ref configured?"}
    S1 -->|Yes| Check1["Resolve exact configured ref"]
    S1 -->|No| S2{"2. Peer has remote origin?"}
    S2 -->|Yes| Origin["Try origin/HEAD, then origin/main, then origin/master (no local fallback)"]
    S2 -->|No| S3{"3. Peer has exactly one non-origin remote?"}
    S3 -->|Yes| Sole["Resolve sole remote HEAD"]
    S3 -->|No| S4["4. Zero remotes: try refs/heads/main, then refs/heads/master"]
    Check1 --> Hint["Check read-only local_ahead_hint when remote-tracking ref trails local main/master"]
    Origin --> Hint
    Sole --> Hint
    S4 --> Done["Return PeerRefResolution (ref_name, commit_hash, local_ahead_hint)"]
    Hint --> Done
```

1. **No writes, no fetch:** Resolution never invokes `git fetch`, and v1 exposes no `--fetch-peers` flag (`OQ-01`). All git invocations pass read-only environment settings (`GIT_OPTIONAL_LOCKS=0`).
2. **No silent local fallback when `origin` exists:** If the peer configures an `origin` remote and none of `origin/HEAD`, `origin/main`, or `origin/master` exist locally, resolution fails closed with `peer-ref-not-found` rather than silently reading unpushed local `main`.
3. **Read-only `local_ahead_hint`:** When a remote-tracking integration ref (`refs/remotes/...`) resolves to an ancestor behind local `refs/heads/main` or `refs/heads/master`, `PeerRefResolution.local_ahead_hint` records a human-readable hint naming the local branch and commit difference.
4. **Git-plumbing artifact inventory:** `agent_workflows/federation.py::inventory_peer_at_ref` reads the peer tree at `commit_hash` via `git ls-tree -r` and `git cat-file --batch`, replaying `.aw/records/meta/<id6>.jsonl` logs at that commit and reading tracked record paths without touching the peer working tree. Working-tree edits or uncommitted file moves in a peer checkout never change peer edge satisfaction.

## 5. Project-qualified `Item-Dependencies` grammar and verdicts

### 5.1 Edge grammar (R4.1, D9, resolved `OQ-02`)

`agent_workflows/ipd_schema.py` extends `ItemDependency` with `project: Optional[str]` (and `target_type == "set"` for Set targets), preserving canonical ordering and round-tripping:

| Form | Local (unqualified) | Federated (qualified) | Satisfaction rule at target authority |
| --- | --- | --- | --- |
| Plan executed | `executed:<id6>` | `executed:<name>/<id6>` | Target plan is in `plans/executed/` (local on disk; peer at integration ref). |
| Artifact exists | `exists:<type>:<id6>` | `exists:<type>:<name>/<id6>` | Target artifact of `<type>` exists (not retired/superseded/not-executed where applicable). |
| Artifact state | `state:<type>:<status>:<id6>` | `state:<type>:<status>:<name>/<id6>` | Target artifact of `<type>` has exact logged status `<status>`. |
| Set executed (`OQ-02`) | `executed:set/<setid>` | `executed:<name>/set/<setid>` | Set's Order-00 orchestrator is in `plans/executed/`, or every child plan in the Set is in `plans/executed/` when no orchestrator exists. |
| Set exists (`OQ-02`) | `exists:set:set/<setid>` | `exists:set:<name>/set/<setid>` | At least one plan belonging to `<setid>` exists. |

`state:set:...` is rejected as malformed (`OQ-02`). Every unqualified edge in any plan resolves relative to the declaring plan's own project (Decision D2).

### 5.2 Shared lazy federated resolution and verdicts (R4.2, R4.3, R4.5, D1, D5, D9)

`agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, and `agent_workflows/status_set.py` share one lazy federated resolver that resolves peers only for project qualifiers referenced by edges:

| Verdict | Check rule ID | Default severity (`aw check` / `aw ipd lint`) | Under `--require-peers` | `aw ipd dependencies set` behavior |
| --- | --- | --- | --- | --- |
| `undeclared-peer` | `check.ipd-dependency-undeclared-peer` | `error` (exit `1`) | `error` (exit `1`) | Always refused, even with `--allow-dangling` (D1). |
| `ambiguous-peer` | `check.ipd-dependency-ambiguous-peer` | `error` (exit `1`) | `error` (exit `1`) | Always refused, even with `--allow-dangling` (D5). |
| `unavailable` | `check.ipd-dependency-peer-unavailable` | `warning` in `aw check`; visible advisory (exit `0`) in `aw ipd lint` | `error` (exit `1`) in both | Refused by default; accepted with `--allow-dangling` naming the unavailable peer (R4.5). |
| `self-qualified` | `check.ipd-dependency-self-qualified` | `warning` (non-blocking) | `warning` (non-blocking) | Automatically rewritten to unqualified form with a notice (D9). |

The `undeclared-peer` check always runs FIRST using tracked `.aw/config/project.json` alone before touching the filesystem or registry, ensuring identical typo protection on every machine and in CI (D1).

## 6. Qualified orchestrator rows and Set views (R5, D3)

1. **Per-repository Sets:** A Set belongs to one repository. A matching `setid` in another repository is a distinct Set (D3).
2. **Typed child rows and table:** An orchestrator may track a child plan in a declared peer using `- [ ] E-NN CONFIRM <name>/<id6> REACHED <status>` paired with a matching `` `<name>/<id6>` `` cell in `## Child IPDs` (`agent_workflows/orchestrator_readiness.py`).
3. **Lint `IPD-S408`:** Resolves qualified child rows through the federated resolver. An `unavailable` declared peer emits a visible `IPD-S408` `info` note and keeps lint exit `0` rather than reporting `child-unauthored`. An `undeclared-peer`, `ambiguous-peer`, missing, draft, or retired peer child fails closed (`IPD-S408` error).
4. **Coverage gate:** Work an orchestrator assigns in prose or checklist items to a qualified child declared in its `## Child IPDs` table counts as covered (D3).
5. **Read-only board and Set execution:** `aw ipd board` (`agent_workflows/plans.py`) and `aw ipd execute-set` (`agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`) display qualified peer children read-only with their peer status and never open lanes or execute plans in peer repositories.

## 7. Multi-project `aw attention` contract (R6, D2, resolved `OQ-03`)

1. **Flags:** `aw attention` (aliases `aw next`, `aw att`, `aw todo`) provides:
   - `--federation`: scans the current project and every peer in `federation.peers` read-only at each peer's integration ref.
   - `--projects a,b`: scans a comma-separated subset of declared federation names (implicitly enables `--federation`; exits `2` if any name is not the current project or a declared peer).
   - `--check-peers`: includes resolved peers' contract violations in `--check` fail-closed gating (requires `--federation` or `--projects`; `unavailable` peers never fail `--check`; R6.3).
   - `--public`: scrubs all local absolute filesystem paths from text, JSON, and `--agent` outputs.
2. **Collision-safe graph computation (D2):** In federated mode, `dependency_depths` and cycle detection key every node by `QualifiedId(project, id6)`. Two projects sharing the same `id6` remain distinct nodes with independent depths, and multi-hop chains such as `gamma -> beta -> alpha` order prerequisites first.
3. **Output contract (`OQ-03`, D11):** Human output labels each item with its federation name and prints unavailable peers in a header line. JSON output (`--format json` / `--json`) attaches `"project": "<name>"` to each item and adds a top-level `"peers"` array whose objects use `agent_workflows/attention_contract.py::PeerSummary.to_dict`:
   - `"name"` (canonical peer identifier key per resolved `OQ-03` and D11, never `"alias"`),
   - `"status"` (`"resolved"`, `"unavailable"`, or `"ambiguous-peer"`),
   - `"root_source"` (`"local-binding"`, `"registry"`, `"sibling-dir"`, or `null`),
   - `"ref"`, `"commit"`, `"local_ahead_hint"`, and `"reason"`.
   `PeerSummary.to_dict` omits local `peer_root` and raw candidate paths by design, and `--public` scrubs all local paths across any remaining error or diagnostic text.

## 8. Cross-host runner semantics and overrides (R4.4, R7, D3, D7, D12)

All host runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) delegate federated preflight, peer gating, orchestrator retirement, and run-start reporting to `agent_workflows/runner_shared.py`:

1. **Preflight (D1, D5):** Fails closed before creating lanes if any queued plan carries an `undeclared-peer` or `ambiguous-peer` dependency. An `unavailable` declared peer does not abort the whole run.
2. **Run-start report (R7.1):** When queued items carry qualified dependencies, prints each qualified dependency at run start with its peer status, resolved integration ref, commit hash, and any `local_ahead_hint`. Stays silent when no qualified dependencies exist.
3. **Dispatch gating (R4.4, R4.6):** Evaluates qualified dependencies at the peer's integration ref. An unmet peer edge holds only the dependent item (`peer-unavailable:<name>` when the peer is unavailable, or `dependency-blocked` when the peer is resolved and the target has not reached the required state) while independent items proceed. Peer repositories are never modified.
4. **Orchestrator retirement (D3):** Refuses to retire an orchestrator with `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` (`peer-children-unfinished`) while any qualified peer child has not reached its required status at the peer integration ref, and with `RETIRE_REFUSED_PEER_UNAVAILABLE` (`peer-unavailable`) while any referenced peer is unavailable. Retires once all local children are terminal and all qualified peer rows are satisfied at the peer integration ref.
5. **Run-scoped override (`--allow-unavailable-peers '<why>'`, D7):** Requires a non-empty justification (refuses missing, empty, or whitespace-only values), never waives `undeclared-peer` or `ambiguous-peer`, writes no waiver field into any plan, releases items held on unavailable peers for that run, and records the justification visibly in `aw runs` (`agent_workflows/run_viewer.py`) across human, `--json`, and `--agent` outputs.
6. **Host parity (D12):** `aw oc run` and `aw agy run` must produce identical hold, override, and release outcomes for identical federated queues, and `codex` plus `kiro` accept and forward `--allow-unavailable-peers`.

## 9. Security and privacy controls

- Peer candidate paths are validated through `project_registry._check_registry_path_security` before any file read or git invocation; symlinks or paths escaping containment are rejected.
- Federation reads only the peer's `.aw/config/project.json` (via `resolve_project_context`) and git objects under the peer's tracked records directory at the resolved integration ref.
- Machine-local absolute paths live exclusively in gitignored `.aw/config/local.json` and `AW_HOME/config/registry.json`, never in tracked `.aw/config/project.json` or `--public` outputs.

## 10. Traceability and verification requirements

| Requirement or decision | Contract section | Implementing plan(s) |
| --- | --- | --- |
| R1, D4, D11 (federation name schema, never derived) | Sections 3.1, 3.3 | `43rup-tad23`, `70qiz-veg50`, `88nir-mam44` |
| R2, D5, D10 (install auto-register, prune, `aw project list`/`peers`) | Sections 3.3, 3.4, 4.1 | `43rup-tad23`, `70qiz-veg50` |
| R3, D8(a)/(b) (3-tier resolution, `resolve_project_context`, backend guard) | Sections 1.2, 4.1 | `43rup-tad23`, `70qiz-veg50`, `88nir-mam44` |
| R4, D1, D6, D9, `OQ-01`, `OQ-02` (edge and Set grammar, 4-step ref, verdicts) | Sections 4.2, 5.1, 5.2 | `43rup-tad23`, `88nir-mam44`, `71nib-dif59` |
| R5, D3 (qualified orchestrator rows, `IPD-S408`, coverage, board, retirement) | Sections 6, 8 | `92zed-meq66`, `71nib-dif59` |
| R6, D2, `OQ-03` (`aw attention --federation`, `QualifiedId`, `peers[].name`) | Section 7 | `46gay-suz87` |
| R7, D7, D12 (run-start report, `--allow-unavailable-peers`, dual-host & dual-tier) | Section 8 | `71nib-dif59`, `99boc-jij54` |

Whole-Set verification requires (1) passing `tests/test_federation_e2e.py` covering all 15 behavioral acceptance scenarios (backlog `41gun-meg27` steps 1 through 8 and 10 through 16) plus dynamic federation completion, (2) passing bare `python3 -m pytest` (core tier within its 30.00s budget) and `make test-all` (thorough tier, step 9, D12), (3) `python3 -m mypy agent_workflows` with zero issues, and (4) clean `aw specs check`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`.
