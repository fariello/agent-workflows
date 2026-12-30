---
id: 13yeb-tub67
status: implementing
---
<!-- aw-managed: metadata lives in .aw/records/meta/13yeb-tub67.jsonl; use `aw show 13yeb-tub67`; agents read .aw/AGENT_QUICKSTART.md -->
# Spec: Cross-repository AW project federation

> Write and proofread this spec per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## 1. Problem, scope, and purpose

### 1.1 Problem statement

A software product split across separate git repositories cannot be coordinated as one body of work in single-project agent-workflows (AW) today. Each repository owns its own tracked records and Implementation Plan Documents (IPDs), leaving four observed gaps documented in backlog item `41gun-meg27`:

1. **No cross-repository dependency edges:** Local `Item-Dependencies` targets resolve only against the current repository's inventory (`agent_workflows/check_engine.py::build_dependency_index`), rejecting references to plans in another repository as dangling.
2. **No cross-repository orchestrator tracking:** Orchestrator `CONFIRM <id6> REACHED <status>` rows fail lint rule `IPD-S408` (`child-unauthored`) when a child plan lives in a sibling repository, forcing teams to record cross-repository handoffs in unchecked prose.
3. **No multi-project visibility:** `aw attention` and host runners inspect only one repository, hiding cross-repository prerequisites and dependency depth chains.
4. **Missing automatic registry population:** `aw install` previously did not register installed projects in the `AW_HOME` (AW user home directory) registry, leaving registry-based peer discovery empty unless an operator manually ran `aw project attach` or `aw project move`.

This problem was observed in multi-repository products where contractor isolation prohibits combining repositories into a monorepo (for example AceLM separating shared design records, website code, and confidential modules into separate repositories).

### 1.2 Scope, provenance, and dependencies

This specification defines the normative contract for read-only cross-repository AW project federation. It records the contract graduated from backlog item `41gun-meg27` (requirements `R1` through `R7`, maintainer decisions `D1` through `D12`, and resolved open questions `OQ-01` through `OQ-03`) and implemented by plan Set `awfed`:

- **Orchestrator:** `.aw/records/plans/executed/20261211-awfed-00-18pup-fuc99-coordinate-set-awfed-to-federate-aw-projects-across-sibling.ipd.md` (`18pup-fuc99`).
- **Implementing children:** `43rup-tad23` (Order 01), `70qiz-veg50` (Order 02), `88nir-mam44` (Order 03), `92zed-meq66` (Order 04), `46gay-suz87` (Order 05), `71nib-dif59` (Order 06), and `99boc-jij54` (Order 07).

Upstream and downstream artifact relationships:

- **Depends on:** Physical layout specification `22moq-row81` (`.aw/records/specs/implemented/20260810-awphysmig-01-22moq-row81-physical-aw-hierarchy-placement-and-migration.spec.md`, Sections 4.1 and 14: machine-local `config/local.json` rules and independent per-repository git transactions) and runner/lifecycle specification `76hik-sih74` (dependency satisfaction, review gates, and orchestrator readiness).
- **Related closed prerequisite:** Backlog `80qed-pib34` (closed `done` via executed plan `65wog-tev34`) resolved the `public-target-private-companion` config-placement contract by amending `22moq-row81`; first-version federation remains scoped to `records_backend: repository` projects, leaving companion-backed federation to a future specification.
- **Release gate:** Neither `41gun-meg27` nor this specification (`13yeb-tub67`) carries a `blocks_release` gate in its metadata log.

Federation connects separate git repositories that each retain their own AW project, tracked records, IPDs, scope fences (`Scope-Paths`), isolated worktree lanes, and commits. Federation adds cross-project reads only.

### 1.3 Terminology

- **Federation name:** The portable lowercase ASCII kebab-case identifier stored in a repository's tracked `.aw/config/project.json` under `federation.name` (Decision `D11`).
- **Project qualifier:** The `<name>/` prefix placed after the edge condition in a qualified dependency or before the artifact identifier in an orchestrator child reference (Decision `D11`).
- **Integration ref:** The git reference on a peer repository from which AW reads peer artifact state through read-only git plumbing (Decision `D6` and resolved `OQ-01`).
- **Artifact identifier (`id6`):** The stable short identifier assigned to each AW artifact (for example `13yeb-tub67`).
- **Set identifier (`setid`):** The short lowercase identifier that groups related plans in one repository (for example `awfed`).
- **QualifiedId:** The `(project, id6)` tuple (`agent_workflows/federation.py::QualifiedId`) used as the collision-safe node key whenever more than one project is in view (Decision `D2`).

### 1.4 Invariants and non-goals

1. **Read-only peer invariant (`FED-R4.6`):** No federation code path MUST write, stage, commit, merge, move, or fetch in a peer repository. Every git command run against a peer MUST operate read-only (passing `GIT_OPTIONAL_LOCKS=0` and `-c core.fsmonitor=false`) and MUST leave `git -C <peer> status --porcelain` and `git -C <peer> log` unchanged.
2. **Single-project compatibility:** A repository without a `federation` block MUST behave identically to a single-project AW repository. Unqualified edges MUST keep their local meaning and existing on-disk authority.
3. **First-version backend boundary (Decision `D8(b)`):** First-version federation MUST support `records_backend: repository` projects only. Projects using `companion`, `home`, or `repository-untracked` backends MUST be refused when declaring federation configuration, MUST be flagged by `aw check` as `check.federation-unsupported-backend` (carrying `federation-unsupported-backend:<backend>`), and MUST resolve as `unavailable` with reason `federation-unsupported-backend:<backend>` when referenced as a peer. Companion-backed federation is deferred to a future specification (backlog `80qed-pib34` has already closed companion placement drift via `65wog-tev34`, without widening v1 federation scope).
4. **Non-goals (out of scope):** Single plans whose `Scope-Paths` span multiple repositories, repository-aliased `Scope-Paths`, one companion records repository serving multiple code repositories, automatic `git fetch` of peer repositories, and git-submodule commit or lane handling are outside this specification.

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

- Policy and machine-local schemas: `agent_workflows/project_schema.py` (`FEDERATION_NAME_RE`, `parse_portable_policy`, `parse_local_binding`, `validate_federation_name`, `validate_federation_ref`, `check_federation_backend_supported`).
- Registry, listing, and pruning: `agent_workflows/project_registry.py` (`ProjectRegistryEntry`, `RegisteredProjectInfo`, `register_or_update_project`, `list_registered_projects`, `prune_registry`).
- Peer resolver and read-only git-ref inventory: `agent_workflows/federation.py` (`QualifiedId`, `PeerResolution`, `PeerRefResolution`, `PeerArtifact`, `PeerInventory`, `resolve_peer`, `resolve_all_peers`, `resolve_peer_integration_ref`, `inventory_peer_at_ref`).
- Configuration, installation, placement preservation, command-line interface (CLI), and shell completions: `agent_workflows/config.py`, `agent_workflows/engine.py`, `agent_workflows/install_wizard.py`, `agent_workflows/placement_switch.py`, `agent_workflows/cli.py`, `agent_workflows/completion.py`.
- Dependency grammar, checks, lint, and setter: `agent_workflows/ipd_schema.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `agent_workflows/status_set.py`.
- Orchestrator readiness, board, and Set planning: `agent_workflows/orchestrator_readiness.py`, `agent_workflows/plans.py`, `agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`.
- Multi-project attention: `agent_workflows/attention_contract.py`, `agent_workflows/attention.py`.
- Cross-host runners and run viewer: `agent_workflows/runner_shared.py`, `agent_workflows/run_viewer.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`.

## 3. Configuration schema, install registration, and project verbs (`FED-R1`, `FED-R2`)

### 3.1 Tracked project policy (`.aw/config/project.json`)

- **`FED-R1.1` (Portable federation block):** The optional `federation` object in tracked `.aw/config/project.json` MUST conform to the following schema (Decisions `D4`, `D11`):

| Key | Type | Requirement | Normative rule |
| --- | --- | --- | --- |
| `federation.name` | `string` | Required whenever `federation` is present | MUST match `FEDERATION_NAME_RE` (`\A[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z`, ASCII). MUST NEVER be auto-derived from directory names, git remotes, or `project_id` (`D4`). |
| `federation.peers` | `list[string]` | Optional (defaults to `[]`) | MUST be a list of strings where each entry satisfies `validate_federation_name`. Contains federation names only, never filesystem paths. `aw config set` and `aw config add` deduplicate entries on write; authors SHOULD NOT write duplicate entries or list the project's own name in tracked `project.json`. |
| `federation.ref` | `string` | Optional | MUST satisfy `validate_federation_ref` (non-empty git ref name without leading `-`, whitespace, control characters, `..`, `@{`, `\\`, `//`, leading or trailing `/`, trailing `.`, or revision metacharacters `~ ^ : ? * [`). Overrides the peer's default integration ref (`D6`, `OQ-01`). |

- **`FED-R1.2` (Absence and validation checks):** A repository without a `federation` block has no federation name and MUST NOT be referenced by any peer. `aw check` (`agent_workflows/check_engine.py::check_federation_config`) MUST report:
  - malformed tracked `federation` blocks as `check.federation-invalid-config` (`error` severity), and
  - a tracked `federation` block on any non-`repository` backend as `check.federation-unsupported-backend` (`error` severity, including the token `federation-unsupported-backend:<backend>`).

### 3.2 Machine-local peer bindings (`.aw/config/local.json`)

- **`FED-R3.2a` (Local path pins):** Untracked `.aw/config/local.json` MAY carry an optional `federation.paths` object mapping peer federation names to local checkout paths (`agent_workflows/project_schema.py::parse_local_binding`). Each key MUST satisfy `validate_federation_name`, and each value MUST be a non-empty string containing no control characters and no `..` path-traversal segments. Operators SHOULD configure absolute paths; local path bindings MUST NEVER be tracked in git.

### 3.3 `AW_HOME` registry and `aw install` auto-registration (`FED-R1.3`, `FED-R2.1`, `FED-R2.2`)

1. **`FED-R1.3`:** `ProjectRegistryEntry` in `AW_HOME/config/registry.json` MUST store `federation_name: Optional[str]` beside `project_id`, `target_paths`, `delivery_mode`, `records_backend`, and `enabled_hosts` (`D11`).
2. **`FED-R2.1`:** Every successful `aw install` or update MUST call `agent_workflows/project_registry.py::register_or_update_project` idempotently unless `--no-register` is passed (`D5`).
3. **`FED-R2.2`:** If `AW_HOME` cannot be written during install, `aw install` MUST still succeed (exit `0`) and MUST emit a visible warning naming `aw project attach` as the manual remedy.
4. **`FED-R1.2a`:** `aw install --name <name>` MUST validate `<name>`, refuse unsupported backends per `D8(b)`, write `federation.name` into tracked `.aw/config/project.json`, and record `federation_name` in `AW_HOME/config/registry.json`. Interactive installation MAY suggest the repository directory name as a prompt default, but MUST write any accepted value explicitly into `.aw/config/project.json` (`D4`). `--name` MUST be refused when installing into multiple repositories (`aw install all` or multiple targets).
5. **Config preservation:** Both `agent_workflows/install_wizard.py` and `agent_workflows/placement_switch.py` MUST preserve existing tracked `federation` blocks in `project.json` and machine-local `federation` blocks in `local.json` when rewriting configuration files.

### 3.4 `aw config` and `aw project` CLI verbs (`FED-R2.3`, Decision `D10`)

- **`aw config` federation keys:** `aw config get`, `set`, and `unset` MUST support `federation.name`, `federation.peers`, `federation.ref`, and `federation.paths.<name>` (`agent_workflows/config.py`). `aw config add <peer> to federation.peers`, `aw config remove <peer> from federation.peers` (alias `rm`), and `aw config is <peer> in federation.peers` MUST manage peer membership. Every federation config verb MUST accept `--dir DIR` to target another checkout, enforce `D4` name validation and `D8(b)` backend guards on tracked writes, refuse setting `federation.peers` or `federation.ref` before `federation.name` is set, refuse unsetting `federation.name` while `federation.peers` or `federation.ref` remains configured, and keep `AW_HOME/config/registry.json` `federation_name` synchronized (warning-only on registry write failure) when `federation.name` changes.
- **`aw project list [--prune]`:** MUST list every registered project with `federation_name`, `project_id`, `target_paths`, and per-path existence across human, `--json`, and `--agent` outputs (`agent_workflows/project_registry.py::list_registered_projects`). `--prune` (`prune_registry`) MUST atomically remove only entries whose target paths all fail to exist on disk and MUST run only when explicitly requested (`D5`).
- **`aw project peers [--dir DIR | --repo DIR] [--public]`:** MUST resolve every peer declared in `federation.peers` and display `name`, `status`, `root_source`, `ref_name`, `commit_hash`, `local_ahead_hint`, and `reason` across human, `--json`, and `--agent` outputs. Specifying conflicting `--dir` and `--repo` paths MUST fail with exit `2`. `--public` MUST omit `peer_root` and redact all local absolute filesystem paths from outputs and diagnostic text.

## 4. Peer resolution and read-only git-ref authority (`FED-R3`, `FED-R4`)

### 4.1 Three-tier peer resolution (`FED-R3.2`, `FED-R3.3`, Decisions `D4`, `D5`, `D8`)

```mermaid
flowchart TD
    Start["Resolve declared peer name"] --> Tier1{"Tier 1: local.json federation.paths.name set?"}
    Tier1 -->|Yes| Verify1["Verify security, backend D8(b), tracked name D4, and integration ref"]
    Verify1 -->|Pass| Resolved["status: resolved (local-binding)"]
    Verify1 -->|Fail| UnavailPin["status: unavailable (fail closed on broken pin)"]
    Tier1 -->|No| Tier2["Tier 2: collect AW_HOME registry candidates"]
    Tier2 --> Filter["Drop missing paths and D4 name mismatches; collapse by git common_dir (D5)"]
    Filter --> Count{"Distinct valid candidates?"}
    Count -->|1| Verify2["Verify security, backend D8(b), tracked name D4, and integration ref"]
    Verify2 -->|Pass| ResolvedReg["status: resolved (registry)"]
    Verify2 -->|Fail| UnavailReg["status: unavailable"]
    Count -->|"> 1"| Ambig["status: ambiguous-peer (list candidates)"]
    Count -->|0| Tier3{"Tier 3: sibling dir named peer with .aw/ exists?"}
    Tier3 -->|Yes| Verify3["Verify security, backend D8(b), tracked name D4, and integration ref"]
    Verify3 -->|Pass| ResolvedSib["status: resolved (sibling-dir)"]
    Verify3 -->|Fail| UnavailSib["status: unavailable"]
    Tier3 -->|No| Unavail["status: unavailable (peer-not-found)"]
```

1. **Tier 1 (`local-binding`):** If `.aw/config/local.json` (on the current checkout or, when inside a linked worktree, on the main worktree resolved via `checkout_main_root`) defines `federation.paths.<name>`, resolution MUST check only that pinned path. A broken, invalid, or mismatched explicit pin MUST fail closed as `unavailable` rather than silently falling through to lower tiers.
2. **Tier 2 (`registry`):** Resolution MUST collect `AW_HOME/config/registry.json` target paths matching `federation_name == <name>`, drop nonexistent paths and candidates whose tracked `federation.name` does not match (`D4`), collapse linked git worktrees sharing a git `common_dir` to their main worktree so runner lanes (`.aw/worktrees/<id6>`) never create false ambiguity (`D5`), and return `ambiguous-peer` listing the conflicting roots if more than one distinct repository remains.
3. **Tier 3 (`sibling-dir`):** When neither Tier 1 nor Tier 2 matches, resolution MUST check `<main-checkout-parent>/<name>` if that directory exists and contains `.aw/`.
4. **Verification gates (`D8(a)`, `D8(b)`, `D4`, `D6`):** Every candidate path MUST pass:
   - Layer 1 path security (`agent_workflows/project_registry.py::_check_registry_path_security`, traversal, and control-character checks);
   - Context resolution via `agent_workflows/project_context.py::resolve_project_context` (never assuming `<peer>/.aw/records`);
   - Backend verification (`records_backend == repository`, else `unavailable` with reason `federation-unsupported-backend:<backend>`);
   - Layer 2 symlink containment verifying that canonical `config_project` and `records` paths remain inside `peer_root`;
   - Tracked `federation.name == <requested peer name>` verification (`D4`); and
   - Read-only integration-ref resolution (`resolve_peer_integration_ref`).

### 4.2 Four-step integration-ref precedence (`FED-R4.4`, Decision `D6`, resolved `OQ-01`)

```mermaid
flowchart TD
    RefStart["Resolve peer integration ref (read-only)"] --> S1{"1. Peer federation.ref configured?"}
    S1 -->|Yes| Check1{"Configured ref resolves to commit?"}
    Check1 -->|Yes| Hint["Compute read-only local_ahead_hint if remote-tracking ref trails local main/master"]
    Check1 -->|No| Fail["ok: false (peer-ref-not-found)"]
    S1 -->|No| S2{"2. Peer has remote origin?"}
    S2 -->|Yes| Origin{"origin/HEAD, or (if HEAD unset) origin/main or origin/master resolves?"}
    Origin -->|Yes| Hint
    Origin -->|No| Fail
    S2 -->|No| S3{"3. Peer has any non-origin remote?"}
    S3 -->|Exactly one with fetched HEAD| Hint
    S3 -->|Multiple remotes or missing HEAD| Fail
    S3 -->|Zero remotes| S4{"4. Local refs/heads/main or refs/heads/master resolves?"}
    S4 -->|Yes| Done["Return PeerRefResolution (ref_name, commit_hash, local_ahead_hint)"]
    S4 -->|No| Fail
    Hint --> Done
```

1. **No writes, no fetch:** Resolution MUST NEVER invoke `git fetch`, and v1 MUST NOT expose a `--fetch-peers` flag (`OQ-01`). All peer git invocations MUST pass `GIT_OPTIONAL_LOCKS=0` and `-c core.fsmonitor=false`.
2. **No silent local fallback when a remote exists:**
   - When remote `origin` exists and `refs/remotes/origin/HEAD` does not resolve (and if `origin/HEAD` is unset, neither `refs/remotes/origin/main` nor `refs/remotes/origin/master` resolves), resolution MUST fail closed with `peer-ref-not-found` naming `git -C <peer> fetch origin` rather than reading unpushed local `main`.
   - When `origin` is absent and one non-`origin` remote lacks a fetched `HEAD`, or multiple non-`origin` remotes exist, resolution MUST fail closed with `peer-ref-not-found` instructing the operator to set tracked `federation.ref`.
   - Only when zero remotes exist MAY resolution fall back to local `refs/heads/main` and then `refs/heads/master`.
3. **Read-only `local_ahead_hint`:** When a remote-tracking integration ref (`refs/remotes/...`) resolves behind local `refs/heads/main` or `refs/heads/master`, `PeerRefResolution.local_ahead_hint` MUST record a human-readable hint naming the local branch and commit count difference.
4. **Git-plumbing artifact inventory:** `agent_workflows/federation.py::inventory_peer_at_ref` MUST read the peer tree at `commit_hash` via `git ls-tree -r -z --name-only` and binary-framed `git cat-file --batch`, replaying `.aw/records/meta/<id6>.jsonl` logs at that commit (with mirror front-matter and legacy bullet-header fallback) without touching the peer working tree. Working-tree edits or uncommitted file moves in a peer checkout MUST NEVER alter peer edge satisfaction.

## 5. Project-qualified `Item-Dependencies` grammar and verdicts (`FED-R4`)

### 5.1 Edge grammar (`FED-R4.1`, Decision `D9`, resolved `OQ-02`)

`agent_workflows/ipd_schema.py::ItemDependency` carries `project: Optional[str]` (and `target_type == "set"` for Set targets), preserving canonical ordering and round-tripping:

| Form | Local (unqualified) | Federated (qualified) | Satisfaction rule at target authority |
| --- | --- | --- | --- |
| Plan executed | `executed:<id6>` | `executed:<name>/<id6>` | Target plan is in `plans/executed/` (local on disk; peer at integration ref). Live plans targeting a retired (`superseded` or `not-executed`) plan raise `check.ipd-dependency-retired-target`. |
| Artifact exists | `exists:<type>:<id6>` | `exists:<type>:<name>/<id6>` | At least one artifact of `<type>` with `<id6>` exists at the target authority (local inventory or peer integration ref). |
| Artifact state | `state:<type>:<status>:<id6>` | `state:<type>:<status>:<name>/<id6>` | Target artifact of `<type>` has exact logged status `<status>` (with review-turn relaxation matching single-project rules when the consuming action is `review`). |
| Set executed (`OQ-02`) | `executed:set/<setid>` | `executed:<name>/set/<setid>` | The Set's Order-00 orchestrator is in `plans/executed/` (or every child plan in the Set is in `plans/executed/` when no orchestrator exists). |
| Set exists (`OQ-02`) | `exists:set:set/<setid>` | `exists:set:<name>/set/<setid>` | At least one plan belonging to `<setid>` exists at the target authority. |

`state:set:...` MUST be rejected as malformed (`OQ-02`). Every unqualified edge in any plan MUST resolve relative to the declaring plan's own project (Decision `D2`).

### 5.2 Shared lazy federated resolution and verdicts (`FED-R4.2`, `FED-R4.3`, `FED-R4.5`, Decisions `D1`, `D5`, `D9`)

`agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, and `agent_workflows/status_set.py` MUST share one lazy federated resolver (`build_federated_dependency_index` and `_resolve_federated_edge`) that resolves peers only for project qualifiers referenced by edges:

| Verdict | Check rule ID | Default severity (`aw check` / `aw ipd lint`) | Under `--require-peers` | `aw ipd dependencies set` behavior |
| --- | --- | --- | --- | --- |
| `undeclared-peer` | `check.ipd-dependency-undeclared-peer` | `error` (exit `1`) | `error` (exit `1`) | Always refused (exit `2`), even with `--allow-dangling` (`D1`). |
| `ambiguous-peer` | `check.ipd-dependency-ambiguous-peer` | `error` (exit `1`) | `error` (exit `1`) | Always refused (exit `2`), even with `--allow-dangling` (`D5`). |
| `unavailable` | `check.ipd-dependency-peer-unavailable` | `warning` in `aw check`; visible advisory (exit `0`) in `aw ipd lint` | `error` (exit `1`) in both | Refused by default (exit `2`); accepted with `--allow-dangling` naming the unavailable peer (`FED-R4.5`). |
| `self-qualified` | `check.ipd-dependency-self-qualified` | `warning` (non-blocking in lint) | `warning` (non-blocking in lint) | Automatically rewritten to unqualified form with a notice (`D9`). |

The `undeclared-peer` check MUST run FIRST using tracked `.aw/config/project.json` alone before touching the filesystem or registry, ensuring identical typo protection on every machine and in continuous integration (CI) (`D1`).

## 6. Qualified orchestrator rows and Set views (`FED-R5`, Decision `D3`)

1. **`FED-R5.1a` (Per-repository Sets):** A Set belongs to exactly one repository. A matching `setid` in another repository names a distinct, unrelated Set (`D3`).
2. **`FED-R5.1b` (Typed child rows and table):** An orchestrator MAY track a child plan in a declared peer using `- [ ] E-NN CONFIRM <name>/<id6> REACHED <status>` paired with a matching `` `<name>/<id6>` `` cell in `## Child IPDs` (`agent_workflows/orchestrator_readiness.py`).
3. **`FED-R5.1c` (Lint `IPD-S408`):** `IPD-S408` MUST resolve qualified child rows through the federated resolver. An `unavailable` declared peer MUST emit a visible `IPD-S408` advisory note (`peer-unavailable: <name>/<id6>`) and keep lint exit `0` rather than reporting `child-unauthored`. An `undeclared-peer`, `ambiguous-peer`, missing (`child-unauthored`), non-ready (`draft`), or retired (`superseded` / `not-executed`) peer child MUST fail closed at `review-finalize` and `pre-execution` checkpoints (and emit advisories at `author`).
4. **`FED-R5.1d` (Coverage gate):** Work an orchestrator assigns in prose or checklist items to a qualified child declared in its `## Child IPDs` table MUST count as covered (`D3`).
5. **`FED-R5.2` (Read-only board and Set execution):** `aw ipd board` (`agent_workflows/plans.py`) and `aw ipd execute-set` (`agent_workflows/ipd_set_plan.py`, `agent_workflows/ipd_set_executor.py`) MUST display qualified peer children read-only with their peer status as external gates and MUST NEVER open lanes or execute plans in peer repositories.

## 7. Multi-project `aw attention` contract (`FED-R6`, Decision `D2`, resolved `OQ-03`)

1. **`FED-R6.1` (CLI flags):** `aw attention` (aliases `aw next`, `aw att`, `aw todo`) MUST provide:
   - `--federation`: scans the current project and every peer in `federation.peers` read-only at each peer's integration ref.
   - `--projects a,b`: scans a comma-separated subset of declared federation names (implicitly enables `--federation`; MUST exit `2` if any name is neither the current project nor a declared peer).
   - `--check-peers`: includes resolved peers' contract violations in `--check` fail-closed gating (MUST exit `2` if used without `--federation` or `--projects`; `unavailable` peers MUST NOT fail `--check`; `FED-R6.3`).
   - `--public`: scrubs all local absolute filesystem paths from text, JavaScript Object Notation (JSON), and `--agent` outputs.
2. **`FED-R6.1a` (Collision-safe graph computation, `D2`):** In federated mode, `dependency_depths` and cycle detection MUST key every node by `QualifiedId(project, id6)`. Two projects sharing the same `id6` MUST remain distinct nodes with independent depths, and multi-hop chains (for example `gamma -> beta -> alpha`) MUST order prerequisites before dependents.
3. **`FED-R6.2` (Output contract, `OQ-03`, `D11`):** Human output MUST label each item with its federation name and print unavailable peers in a header line. JSON output (`--format json` / `--json`) MUST attach `"project": "<name>"` to each item and MUST add a top-level `"peers"` array whose objects use `agent_workflows/attention_contract.py::PeerSummary.to_dict`:
   - `"name"` (canonical peer identifier key per resolved `OQ-03` and `D11`, never `"alias"`),
   - `"status"` (`"resolved"`, `"unavailable"`, or `"ambiguous-peer"`),
   - `"root_source"` (`"local-binding"`, `"registry"`, `"sibling-dir"`, or `null`),
   - `"ref"`, `"commit"`, `"local_ahead_hint"`, and `"reason"`.
   `PeerSummary.to_dict` MUST omit local `peer_root` and raw candidate paths by design, and `--public` MUST scrub all local paths across any remaining error or diagnostic text.

## 8. Cross-host runner semantics and overrides (`FED-R4.4`, `FED-R7`, Decisions `D3`, `D7`, `D12`)

All host runners (`agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, and `agent_workflows/runners/kiro.py`) MUST delegate federated preflight, peer gating, orchestrator retirement, and run-start reporting to `agent_workflows/runner_shared.py`:

1. **Preflight (`D1`, `D5`):** Runners MUST fail closed before creating lanes if any queued plan carries an `undeclared-peer` or `ambiguous-peer` dependency. An `unavailable` declared peer MUST NOT abort unrelated items in the run.
2. **Run-start report (`FED-R7.1`):** When queued items carry qualified peer dependencies, runners MUST print each qualified dependency at run start (`emit_run_start_qualified_dependencies`) with its peer status, resolved integration ref, commit hash, and any `local_ahead_hint`. Output MUST stay silent when no qualified peer dependencies exist.
3. **Dispatch gating (`FED-R4.4`, `FED-R4.6`):** Runners MUST evaluate qualified dependencies at the peer's integration ref. An unmet peer edge MUST hold only the dependent item under canonical status `fail-depend` (legacy alias `dependency-blocked`) with reason `peer-unavailable:<name>` when the peer is unavailable, or with the unmet target status and ref details when the peer is resolved, while independent items proceed. Peer repositories MUST NEVER be modified.
4. **Orchestrator retirement (`D3`):** Runners MUST refuse to retire an orchestrator with `RETIRE_REFUSED_PEER_CHILDREN_UNFINISHED` (`peer-children-unfinished`) while any qualified peer child has not reached its required status at the peer integration ref, and with `RETIRE_REFUSED_PEER_UNAVAILABLE` (`peer-unavailable`) while any referenced peer is unavailable. Runners MUST retire the orchestrator once all local children are terminal and all qualified peer rows are satisfied at the peer integration ref.
5. **Run-scoped override (`--allow-unavailable-peers '<why>'`, `D7`):** MUST require a non-empty justification (refusing missing, empty, or whitespace-only values), MUST NEVER waive `undeclared-peer` or `ambiguous-peer`, MUST write no waiver field into any plan, MUST release items held on unavailable peers for that run, and MUST record the justification visibly in `aw runs` (`agent_workflows/run_viewer.py`) across human, `--json`, and `--agent` outputs.
6. **Host parity (`D12`):** `aw oc run` and `aw agy run` MUST produce identical hold, override, and release outcomes for identical federated queues, and `codex` plus `kiro` MUST accept and forward `--allow-unavailable-peers` through `runner_shared.register_run_policy_flags`.

## 9. Security, privacy, compatibility, and honest limits

### 9.1 Security and privacy controls

- **Two-layer path containment:** Layer 1 validates candidate paths through `agent_workflows/project_registry.py::_check_registry_path_security`, rejecting `..` traversal, control characters, and unsafe `AW_HOME` containment before reading any files. Layer 2 (`agent_workflows/federation.py::_verify_peer_candidate`) verifies that canonical resolved `config_project` and `records` paths remain strictly inside `peer_root`, rejecting symlink escapes.
- **Read-only surface and option-injection defense:** Federation reads only the peer's tracked `project.json` (via `resolve_project_context`) and git objects under the peer's tracked records directory at the resolved integration ref, passing `GIT_OPTIONAL_LOCKS=0`, `-c core.fsmonitor=false`, and `--end-of-options`. `validate_federation_ref` rejects leading `-` and git revision metacharacters.
- **No tracked machine paths:** Machine-local absolute paths MUST live exclusively in gitignored `.aw/config/local.json` and `AW_HOME/config/registry.json`, never in tracked `.aw/config/project.json` or `--public` outputs.

### 9.2 Compatibility and migration

- **Zero-migration backward compatibility:** Single-project repositories without a `federation` block require no configuration or plan changes and incur zero peer-resolution I/O. Existing `AW_HOME/config/registry.json` entries without `federation_name` deserialize cleanly as `federation_name: null`. Pre-cutover peer artifacts lacking `.aw/records/meta/<id6>.jsonl` remain readable through `inventory_peer_at_ref`'s front-matter and legacy bullet-header fallback.

### 9.3 Honest limits

1. **Stale remote-tracking refs:** Because federation never runs `git fetch`, a peer whose `origin` remote has not been fetched locally may appear unsatisfied (or `peer-ref-not-found`) until the operator fetches. For monotonic `executed:` edges, staleness fails safely (false-unsatisfied rather than false-satisfied); for non-monotonic `state:` edges, a stale fetched ref can reflect an older status until fetched.
2. **No cross-repository atomicity:** Each repository maintains independent commits, lanes, and finalizations (`22moq-row81` Section 14). Federation never provides multi-repository atomic commits or cross-repository rollback.
3. **Bounded cross-project cycle detection:** Transitive peer cycle traversal in `agent_workflows/check_engine.py` is bounded (`_MAX_FEDERATED_CYCLE_PEERS`) and skips unavailable peers. A cycle crossing an unavailable peer or exceeding the peer-hop bound cannot be detected on a machine that lacks those checkouts.
4. **No remote peer review-findings gating:** `check.ipd-dependency-findings-blocked` inspects local `.aw/records/reviews/` records only; qualified peer `executed:` edges do not evaluate review records stored inside a peer repository.
5. **Advisory schema limits on hand-edited configs:** `parse_portable_policy` validates syntax and types of `federation.peers` entries without rejecting duplicate or self-named entries in hand-edited `project.json` files (while `aw config` deduplicates on write and `D9` normalizes self-qualified edges). `parse_local_binding` rejects empty values, control characters, and `..` traversal in `federation.paths`, without enforcing `is_absolute()` on hand-edited `local.json` files.

## 10. Decisions, irreversible commitments, and open questions

### 10.1 Recorded decisions and rejected alternatives

| Decision | Choice | Rejected alternative(s) | Basis | Irreversible? |
| --- | --- | --- | --- | --- |
| `D1` | Split `undeclared-peer` (always error, checked first from tracked config) from `unavailable` (warning by default, error with `--require-peers`). | Single combined missing-peer verdict. | Prevents typo severity from depending on which peers happen to be cloned locally (`41gun-meg27`). | No |
| `D2` | Key multi-project graphs by `QualifiedId(project, id6)` and resolve unqualified edges relative to the declaring plan's project. | Bare `id6` keys or hashing project names into `id6`. | Prevents collisions across independent repos without breaking existing `id6` references. | No |
| `D3` | Keep Sets per repository; link cross-repo children via explicit qualified orchestrator rows that gate retirement (`peer-children-unfinished`, `peer-unavailable`). | Shared global Set namespace across repos. | Makes Set membership deterministic regardless of which peers are cloned locally. | **Yes** (orchestrator row syntax) |
| `D4`, `D11` | Track explicit `federation.name` (lowercase kebab-case) inside `.aw/config/project.json`; never auto-derive; use `federation_name` in registry and `<name>/` project qualifier. | Deriving names from directory names, remote URLs, or path-hashed `project_id`; reusing overloaded term `alias`. | Survives clones, forks, mirrors, and cross-machine checkouts without colliding with `local_aliases`. | **Yes** (tracked config & registry schema) |
| `D5` | Drop missing/mismatched registry candidates, collapse shared `common_dir` worktrees, refuse multiple distinct repos as `ambiguous-peer`; explicit `aw project list --prune` and `aw install --no-register`. | Most-recently-seen-wins or automatic pruning. | Prevents silent selection of scratch clones and avoids deleting entries on temporarily unmounted drives. | No |
| `D6`, `OQ-01` | Read peer state strictly read-only at a 4-step integration ref (`federation.ref` > `origin` remote ref > sole remote `HEAD` > zero-remote local `main`/`master`), no `--fetch-peers` in v1, plus read-only `local_ahead_hint`. | Reading peer working trees or running `git fetch`. | Preserves `FED-R4.6` read-only invariant and prevents uncommitted working-tree edits from falsifying satisfaction. | No |
| `D7` | Route contractor dependencies through shared repos; provide run-scoped `--allow-unavailable-peers '<why>'` recorded in `aw runs` with no plan-file waiver. | Persistent waiver field in IPDs or exported peer status snapshots. | Prevents forgeable hand-written waivers and avoids leaking confidential peer records. | No |
| `D8(a)/(b)` | Delegate peer discovery to `resolve_project_context`; restrict v1 to `records_backend: repository` peers (`federation-unsupported-backend:<backend>`). | Hardcoded `<peer>/.aw/records` or partial companion support. | Keeps placement single-sourced and fails closed on non-repository backends. | No |
| `D9` | Normalize self-qualified edges (`<self>/<id6>` -> `<id6>`) in `aw ipd dependencies set` with a non-blocking lint warning. | Refusing self-qualified edges or keeping two canonical forms. | Preserves canonical ordering and deduplication without punishing copied edges. | No |
| `D10` | Place registry and peer views under `aw project list` and `aw project peers`. | New top-level `aw federation` noun. | Reuses `aw project` ownership of registry operations and avoids CLI sprawl. | **Yes** (public CLI surface) |
| `D12` | Require identical runner outcomes across `aw oc run` and `aw agy run` and passing validation in both bare `python3 -m pytest` and `make test-all`. | Single-host or core-tier-only verification. | Prevents drift across runner hosts and catches cross-surface regressions. | No |
| `OQ-02` | Support `executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`; reject `state:set:...`. | Allowing `state:set:...` or omitting Set targets. | Provides deterministic Set completion semantics across repos (`88nir-mam44`). | **Yes** (tracked edge grammar) |
| `OQ-03` | Use `"name"` as the canonical peer identifier key in `aw attention --federation --format json` `peers[]` objects. | Using `"alias"` in JSON `peers[]`. | Aligns JSON contract with Decision `D11` (`46gay-suz87`). | **Yes** (JSON output contract) |

Irreversible commitments called out above (tracked `.aw/config/project.json` `federation` schema, tracked `Item-Dependencies` qualified and Set-target grammar, orchestrator qualified child-row syntax, `AW_HOME/config/registry.json` `federation_name`, `aw project list`/`peers` CLI surface, and `aw attention --federation` JSON `project` and `peers[].name` keys) are published interfaces that other repositories and automation depend on; future changes MUST remain backward-compatible or carry an explicit versioned migration.

### 10.2 Open questions

No open questions remain. All three open questions raised during Set `awfed` planning were resolved by the maintainer:

- **`OQ-01` (Default peer integration ref and `--fetch-peers`):** Resolved 2026-12-19 by maintainer in carrier `43rup-tad23` (refined 4-step remote-first precedence with zero-remote local fallback, strictly read-only, no `--fetch-peers` in v1, plus read-only `local_ahead_hint`).
- **`OQ-02` (Set-target edge syntax and semantics):** Resolved 2026-12-21 by maintainer in carrier `88nir-mam44` (`executed:[<name>/]set/<setid>` and `exists:set:[<name>/]set/<setid>`, rejecting `state:set:...`).
- **`OQ-03` (`aw attention` JSON `peers[]` identifier key):** Resolved 2026-12-21 by maintainer in carrier `46gay-suz87` (canonical `"name"` key per Decision `D11`).

Note on metadata provenance: `from_backlog=41gun-meg27` is intentionally omitted from `.aw/records/meta/13yeb-tub67.jsonl` (seq 5-6) per maintainer Option 2 on `08-99boc-jij54-a1-awfed-spec-graduation-gate` so `aw check` stays clean while `13yeb-tub67` completes independent spec review and human approval.

## 11. Traceability and acceptance criteria

### 11.1 Requirement traceability

| Requirement or decision | Contract section | Implementing plan(s) |
| --- | --- | --- |
| `FED-R1` (`R1`, `D4`, `D11`) | Sections 3.1, 3.3 | `43rup-tad23`, `70qiz-veg50`, `88nir-mam44` |
| `FED-R2` (`R2`, `D5`, `D10`) | Sections 3.3, 3.4, 4.1 | `43rup-tad23`, `70qiz-veg50` |
| `FED-R3` (`R3`, `D8(a)/(b)`) | Sections 1.4, 3.2, 4.1 | `43rup-tad23`, `70qiz-veg50`, `88nir-mam44` |
| `FED-R4` (`R4`, `D1`, `D6`, `D9`, `OQ-01`, `OQ-02`) | Sections 4.2, 5.1, 5.2 | `43rup-tad23`, `88nir-mam44`, `71nib-dif59` |
| `FED-R5` (`R5`, `D3`) | Sections 6, 8 | `92zed-meq66`, `71nib-dif59` |
| `FED-R6` (`R6`, `D2`, `OQ-03`) | Section 7 | `46gay-suz87` |
| `FED-R7` (`R7`, `D7`, `D12`) | Section 8 | `71nib-dif59`, `99boc-jij54` |

### 11.2 Acceptance criteria

| AC ID | Covers | Observable criterion (happy and failure/refusal paths) | Verification evidence |
| --- | --- | --- | --- |
| `AC-01` | `FED-R1`, `FED-R2.3`, `D10` | Three isolated repositories (`alpha`, `beta`, `gamma`) installed with `--name` and declared peers appear in `aw project list` and `aw project peers`, and `--public` omits all local paths. | `tests/test_federation_e2e.py`, live scratch output (`99boc-jij54` `V-04` step 1). |
| `AC-02` | `FED-R4.1`..`FED-R4.4`, `OQ-01` | `executed:alpha/<id6>` against `alpha` with bare `origin` remote: unsatisfied while pending, unsatisfied with `local_ahead_hint` when finalized locally but unpushed, satisfied once pushed and fetched, advisory/warning when `alpha` is absent, and error (exit `1`) under `--require-peers` in both `aw ipd lint` and `aw check`. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 2. |
| `AC-03` | `FED-R4.3`, `FED-R4.5`, `D1` | `aw ipd dependencies set` refuses an `undeclared-peer` edge (exit `2`) even when `--allow-dangling` is passed. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 3. |
| `AC-04` | `FED-R5.1`, `FED-R5.2`, `D3` | An orchestrator with `CONFIRM alpha/<id6> REACHED executed` lints conforming when `alpha` is present, emits an `IPD-S408` `peer-unavailable` info note (exit `0`) when `alpha` is absent, fails closed on `undeclared-peer`/`ambiguous-peer`/retired peer children, and displays read-only in `aw ipd board` and `aw ipd execute-set`. | `tests/test_federation_e2e.py`, `tests/test_federation_orchestrator.py`, `99boc-jij54` `V-04` step 4. |
| `AC-05` | `FED-R6.1`..`FED-R6.3`, `OQ-03` | `aw attention --federation` lists items from all resolved projects with `"project"` and top-level `"peers"` using `"name"`, scrubs all absolute paths under `--public`, exits `2` on undeclared `--projects` or standalone `--check-peers`, and gates peer drift only under `--check-peers`. | `tests/test_federation_e2e.py`, `tests/test_federation_attention.py`, `99boc-jij54` `V-04` step 5. |
| `AC-06` | `FED-R4.4`, `FED-R4.6`, `FED-R7.1` | `aw oc run` prints the run-start qualified-dependency report, holds the dependent item (`fail-depend` with `peer-unavailable:alpha`) when `alpha` is absent, releases it once `alpha` satisfies the edge, and leaves `git -C alpha status --porcelain` empty and `git -C alpha log` unchanged. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 6. |
| `AC-07` | `FED-R2.1`, `FED-R2.2` | Fresh `aw install` writes the `AW_HOME` registry entry with `federation_name`; an unwritable `AW_HOME` still exits `0` and prints a warning naming `aw project attach`. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 7. |
| `AC-08` | `FED-R3.2`, `FED-R3.3` | Copying a repo to a second location with no registry entry and pinning `.aw/config/local.json` `federation.paths.<peer>` resolves with `root_source: local-binding`; a broken pin fails closed as `unavailable` without falling through. | `tests/test_federation_e2e.py`, `tests/test_federation_core.py`, `99boc-jij54` `V-04` step 8. |
| `AC-09` | `D12` | Combined repository passes bare `python3 -m pytest` (core tier within 30.00s budget), `make test-all` (thorough tier), `python3 -m mypy agent_workflows`, `aw specs check`, `aw check --agent`, `aw check citations`, `aw attention --check`, and `aw sanitize --agent`. | `99boc-jij54` `V-05`. |
| `AC-10` | `FED-R4.1`, `FED-R6.1a`, `D2`, `OQ-02` | Deliberate `id6` collision across `alpha` and `beta` stays distinct with correct depths in `aw attention --federation`, multi-hop chain `gamma -> beta -> alpha` orders prerequisites first, `executed:<name>/set/<setid>` and `exists:set:<name>/set/<setid>` resolve per `OQ-02`, and `state:set:...` is rejected as malformed. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 10. |
| `AC-11` | `FED-R5`, `D3` | Orchestrator retirement is refused with `peer-children-unfinished` while a qualified peer child is pending, refused with `peer-unavailable` while the peer is absent, and succeeds once local children are terminal and peer children satisfy their required status at the peer integration ref. | `tests/test_federation_e2e.py`, `tests/test_federation_runners.py`, `99boc-jij54` `V-04` step 11. |
| `AC-12` | `FED-R4.4`, `D6`, `OQ-01` | Moving a peer plan to `executed/` in the working tree without committing leaves the edge unsatisfied; committing on a zero-remote peer's `refs/heads/main` satisfies it with ref and commit hash in provenance; multiple non-origin remotes without `federation.ref` fail closed with `peer-ref-not-found`. | `tests/test_federation_e2e.py`, `tests/test_federation_core.py`, `99boc-jij54` `V-04` step 12. |
| `AC-13` | `FED-R4.2`, `FED-R4.3`, `D1`, `D5`, `D9` | `undeclared-peer` errors whether or not the peer exists; two distinct registered repos yield `ambiguous-peer` while two worktrees of one repo collapse to `resolved`; a self-qualified edge emits a lint warning and is rewritten to unqualified form by `aw ipd dependencies set`. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 13. |
| `AC-14` | `FED-R7`, `D7` | `--allow-unavailable-peers '<why>'` releases items held on unavailable peers and appears in `aw runs` across human, `--json`, and `--agent` outputs; missing or empty justifications are refused; `undeclared-peer` and `ambiguous-peer` are never waived. | `tests/test_federation_e2e.py`, `tests/test_federation_runners.py`, `99boc-jij54` `V-04` step 14. |
| `AC-15` | `FED-R7`, `D12` | The hold, override, and release scenario of `AC-06` executes through both `aw oc run` and `aw agy run` with identical outcomes, and `codex` plus `kiro` accept `--allow-unavailable-peers`. | `tests/test_federation_e2e.py`, `tests/test_federation_runners.py`, `99boc-jij54` `V-04` step 15. |
| `AC-16` | `FED-R1`, `FED-R3`, `D8(b)` | `aw install --name` and `aw config set federation.*` refuse `companion` and `home` backends; `aw check` reports hand-written `federation` blocks there as `check.federation-unsupported-backend` (`federation-unsupported-backend:<backend>`); referencing such a peer resolves `unavailable` with that reason. | `tests/test_federation_e2e.py`, `99boc-jij54` `V-04` step 16. |
