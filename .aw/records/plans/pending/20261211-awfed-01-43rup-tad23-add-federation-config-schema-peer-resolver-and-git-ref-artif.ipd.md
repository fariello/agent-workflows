---
id: 43rup-tad23
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/43rup-tad23.jsonl; use `aw show 43rup-tad23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add federation config schema, peer resolver, and git-ref artifact reader

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Establish the core federation data model and read-only resolution primitives for open backlog item `41gun-meg27` (requirements R1.1, R1.3, R3.1 through R3.3, R4.6, and maintainer decisions D2, D4, D5, D6, D8, and D11). This Implementation Plan Document (IPD) is Order 01 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and supplies the shared configuration schema, registry metadata fields, peer resolver, and git-plumbing artifact reader that Orders 02 through 07 consume.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Portable policy schema and registry fields

- [ ] E-01 Extend `agent_workflows/project_schema.py` (`ProjectPolicySchema`, `LocalBindingSchema`, `parse_portable_policy`, and `parse_local_binding`) to recognize and validate the tracked `federation` policy block (`{"name": str, "peers": list[str], "ref": optional str}`) and machine-local `federation` binding (`{"paths": dict[str, str]}`) per D4, D8(b), and D11. Add a shared validator `validate_federation_name` enforcing lowercase kebab syntax (`^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$`). Enforce that `federation.name` is required whenever a `federation` block exists and is never derived (D4), that `federation.peers` contains only valid federation names (no paths), and add a helper `check_federation_backend_supported(records_backend)` that refuses any backend other than `RecordsBackend.REPOSITORY.value` with typed code `federation-unsupported-backend:<backend>` (D8(b)).
  - Depends on: none
  - Expected outcome: `parse_portable_policy` and `parse_local_binding` round-trip `federation` blocks losslessly, reject a `federation` block missing `name` or containing invalid peer names, and `check_federation_backend_supported` accepts `"repository"` while refusing `"companion"`, `"home"`, and `"repository-untracked"` with `federation-unsupported-backend:<backend>`.
  - Execution state: pending

- [ ] E-02 Extend `agent_workflows/project_registry.py` (`ProjectRegistryEntry`, `to_dict`, `find_project`, and `register_or_update_project`) to persist an optional `federation_name: Optional[str] = None` field beside `project_id` and `target_paths` (R1.3, D11). Preserve backward compatibility when reading existing `registry.json` files that lack `federation_name`. Add `list_registered_projects(aw_home)` (returning structured entries with per-target-path existence flags) and `prune_registry(aw_home)` (removing entries whose target paths no longer exist on disk, returning the pruned entries and saving atomically under `registry.json.lock`, per D5).
  - Depends on: E-01
  - Expected outcome: `register_or_update_project` stores and preserves `federation_name`, existing registry entries without `federation_name` still load cleanly, `list_registered_projects` reports existence per target path, and `prune_registry` deletes only entries with no existing target path while leaving live entries intact.
  - Execution state: pending

### Task group 2: Peer resolver and git-ref artifact reader

- [ ] E-03 Create `agent_workflows/federation.py` (stdlib-only) implementing `QualifiedId(project: Optional[str], id6: str)` (D2), peer policy loading via `project_context.resolve_project_context` (D8(a), never hard-coding `<peer>/.aw/records`), and read-only peer resolution (`resolve_peer`, `resolve_all_peers`) in the exact R3.2 precedence order: (1) machine-local `local.json` `federation.paths.<name>`, (2) AW_HOME `registry.json` entries matching `federation_name == <name>` whose path exists, and (3) sibling directory `<current_repo.parent>/<name>` holding `.aw/`. Implement D4 candidate verification (confirm candidate's own tracked `federation.name == <name>`), D5 candidate filtering and deduplication (drop missing paths and name mismatches, collapse candidates sharing `common_dir` to their main worktree so `.aw/worktrees/<id6>` runner lanes never match as distinct peers, and return `ambiguous-peer` listing candidates and the `local.json` `federation.paths.<name>` remedy when multiple distinct repositories remain), D8(b) backend check (non-`repository` peers resolve `unavailable` with reason `federation-unsupported-backend:<backend>`), security path checks reusing `project_registry._check_registry_path_security` (rejecting `..` traversal and symlink escapes outside the resolved peer root), and structured provenance (`status`, `root_source`, `peer_root`, `records_rel`, `ref_name`, `commit_hash`, `reason`, `candidates`).
  - Depends on: E-01, E-02
  - Expected outcome: `resolve_peer` resolves declared peers deterministically across all three sources with provenance, classifies missing peers as `unavailable`, collapses multiple worktrees of one repository to the main worktree, reports multiple distinct repositories as `ambiguous-peer`, rejects non-`repository` backends with `federation-unsupported-backend:<backend>`, and performs zero writes to any peer directory.
  - Execution state: pending

- [ ] E-04 Add the read-only git-plumbing artifact reader (`resolve_peer_integration_ref`, `inventory_peer_at_ref`, `read_peer_plan_status_at_ref`) to `agent_workflows/federation.py` (D6, R4.4, R4.6, and resolved `OQ-01`). Resolve the peer's integration ref in four deterministic steps: (1) if the peer's tracked `federation.ref` is configured, resolve that exact ref and fail clearly (`peer-ref-not-found`) if missing; (2) otherwise, if remote `origin` exists, resolve `refs/remotes/origin/HEAD`, falling back to `refs/remotes/origin/main` (then `refs/remotes/origin/master`) only when `origin/HEAD` is unset, and fail clearly (`peer-ref-not-found`, naming `git -C <peer> fetch origin`) if unfetched (never silently fall back to local `refs/heads/main` when `origin` exists); (3) otherwise, if no `origin` exists but one or more other remotes exist, resolve `refs/remotes/<sole-remote>/HEAD` when a single remote exists and has `HEAD`, else fail clearly asking for tracked `federation.ref`; (4) otherwise (zero remotes exist, local-only repo), fall back to `refs/heads/main` (else `refs/heads/master`, else fail clearly asking for `federation.ref`). Resolve the chosen ref to its commit SHA via `git -C <peer> rev-parse --verify <ref>`. Read peer artifact paths from `<ref>` using `git -C <peer> ls-tree -r --name-only <ref> -- <records_rel>/` (identifying bucket directories such as `plans/executed/`, `plans/pending/`, `specs/`, `backlog/`, and artifact IDs from filenames) and read front-matter or `.aw/records/meta/<id>.jsonl` status blobs via `git -C <peer> cat-file --batch` with no checkout and no working-tree reads. Record `ref_name` and `commit_hash` in provenance (plus a read-only local-ahead diagnostic hint when a remote-tracking ref is behind local `main`/`master`). Keep all federation paths strictly read-only with no `--fetch-peers` flag in v1: never invoke `fetch`, `checkout`, `add`, `commit`, `merge`, or any file write in a peer repository (R4.6).
  - Depends on: E-03
  - Expected outcome: `inventory_peer_at_ref` inventories peer plans, specs, and backlog records exclusively from the peer's integration ref commit, ignores uncommitted working-tree moves or edits in the peer checkout, populates `ref_name` and `commit_hash`, and leaves `git -C <peer> status --porcelain` and `git -C <peer> log` unchanged.
  - Execution state: pending

### Task group 3: Core unit tests and type check

- [ ] E-05 Author `tests/test_federation_core.py` and extend `tests/test_project_registry.py` with behavioral unit tests covering: `ProjectPolicySchema` and `LocalBindingSchema` federation round-trip and D4/D8(b) validation; `ProjectRegistryEntry.federation_name` persistence, `list_registered_projects`, and `prune_registry`; 3-tier `resolve_peer` precedence (`local-binding` over `registry` over `sibling-dir`); D4 mismatched-name rejection; D5 worktree collapse versus distinct-repo `ambiguous-peer`; D8(a) `resolve_project_context` delegation and D8(b) unsupported-backend `unavailable` reason; path-traversal refusal; D6 git-ref inventory distinguishing working-tree moves from committed ref state; and zero mutation of peer repositories. Run `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All unit tests in `tests/test_federation_core.py` and `tests/test_project_registry.py` pass with 0 failures, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/project_schema.py::ProjectPolicySchema` and `LocalBindingSchema` store tracked portable policy (`.aw/config/project.json`) and machine-local bindings (`.aw/config/local.json`) with `schema_version = 2` and explicit `known_keys` allowlists preserving unknown keys.
- `agent_workflows/project_registry.py::ProjectRegistryEntry` stores project metadata under `AW_HOME/config/registry.json` using atomic `save_registry` with `platform_lock.acquire(..., blocking=True)` on `registry.json.lock` and `_check_registry_path_security`.
- `agent_workflows/project_context.py::resolve_project_context` is the single authority for locating `config_project` and `records` roots; hard-coding `<peer>/.aw/records` violates D8(a).
- `agent_workflows/artifact_core.py::is_valid_artifact_id` validates both legacy 6-character base36 IDs and human-scannable `MNCuVCu-CuVCuMN` IDs; `agent_workflows/federation.py` must reuse it rather than re-implementing ID patterns.
- All tests must assert observable behavior and outputs only (`GEMINI.md` Rule 6; no `inspect`, `ast`, or source-text inspection).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Architecture | `ProjectPolicySchema` and `LocalBindingSchema` in `agent_workflows/project_schema.py` have no `federation` schema fields or backend guard, so tracked federation identity (`federation.name`, `federation.peers`, `federation.ref`) and machine-local peer path bindings (`federation.paths`) are unvalidated. |
| F-02 | High | Low | Reliability | `ProjectRegistryEntry` in `agent_workflows/project_registry.py` records `project_id` (a machine-local path hash) and `target_paths`, but lacks portable `federation_name` and explicit stale-entry pruning (`prune_registry`). |
| F-03 | High | Medium | Security / Architecture | No read-only cross-repository peer resolver or git-plumbing ref reader exists; reading a peer's working tree directly would make dependency satisfaction depend on local branch state and uncommitted edits (violating D6 and R4.4). |

## Proposed changes (ordered, validatable)

### Federation entities and resolution flow

```mermaid
erDiagram
    PROJECT_POLICY ||--o{ FEDERATION_PEER_DECL : declares
    LOCAL_BINDING ||--o{ PEER_PATH_PIN : overrides
    AW_REGISTRY ||--o{ REGISTRY_ENTRY : stores
    PEER_RESOLVER ||--|| PROJECT_POLICY : reads
    PEER_RESOLVER ||--o| LOCAL_BINDING : checks_first
    PEER_RESOLVER ||--o| AW_REGISTRY : checks_second
    PEER_RESOLVER ||--|| GIT_REF_READER : supplies_peer_root
```

```mermaid
flowchart TD
    Start["resolve_peer(current_repo, peer_name)"] --> Pin{"local.json federation.paths pin exists?"}
    Pin -->|Yes| Verify["Step 2: resolve_project_context + verify backend=repository + tracked federation.name"]
    Pin -->|No| Reg{"AW_HOME registry matches federation_name?"}
    Reg -->|Yes| Collapse["Filter missing/mismatched; collapse same common_dir to main worktree"]
    Collapse --> Multi{">1 distinct repo?"}
    Multi -->|Yes| Ambig["Return ambiguous-peer with candidates and local.json remedy"]
    Multi -->|No| One{"1 candidate?"}
    One -->|Yes| Verify
    One -->|No| Sib{"Sibling dir <parent>/<peer_name>/.aw exists?"}
    Reg -->|No| Sib
    Sib -->|Yes| Verify
    Sib -->|No| Unavail["Return unavailable"]
    Verify --> Ok{"Checks pass?"}
    Ok -->|Yes| Resolved["Return resolved + provenance (root_source, ref_name, commit_hash)"]
    Ok -->|No| UnavailReason["Return unavailable with typed reason"]
```

1. **`agent_workflows/project_schema.py` (Remediation Risk: Low):** Add `federation` fields to `ProjectPolicySchema` and `LocalBindingSchema`, `validate_federation_name`, strict `federation` parsing enforcing D4 (required `name`, never derived), and `check_federation_backend_supported` enforcing D8(b).
2. **`agent_workflows/project_registry.py` (Remediation Risk: Low):** Add optional `federation_name` to `ProjectRegistryEntry` and `register_or_update_project`, plus `list_registered_projects` and atomic `prune_registry`.
3. **`agent_workflows/federation.py` (Remediation Risk: Medium):** Implement `QualifiedId`, `PeerResolution`, `resolve_peer`, `resolve_all_peers`, `resolve_peer_integration_ref`, `inventory_peer_at_ref`, and `read_peer_plan_status_at_ref` using stdlib and read-only git plumbing (`ls-tree`, `cat-file --batch`).
4. **`tests/test_federation_core.py` and `tests/test_project_registry.py` (Remediation Risk: Low):** Add behavioral tests covering all resolution tiers, deduplication, security checks, backend refusals, and git-ref reading.

## Deferred / out of scope (with reason)

- CLI install auto-registration, `aw config` federation writers, and `aw project list|peers`: owned by Order 02 (`70qiz-veg50`).
  - Carrier: 70qiz-veg50
- Project-qualified `Item-Dependencies` grammar, `check_engine` evaluation, `ipd_lint`, and `aw ipd dependencies set`: owned by Order 03 (`88nir-mam44`).
  - Carrier: 88nir-mam44
- Orchestrator qualified child rows, `aw ipd board`, and `aw ipd execute-set`: owned by Order 04 (`92zed-meq66`).
  - Carrier: 92zed-meq66
- Multi-project `aw attention --federation`: owned by Order 05 (`46gay-suz87`).
  - Carrier: 46gay-suz87
- Runner preflight, gating, retirement, and run-start report: owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59
- Documentation, normative specification, and 16-step whole-Set end-to-end acceptance evidence: owned by Order 07 (`99boc-jij54`).
  - Carrier: 99boc-jij54
- Companion-backed, home-backed, or untracked-repository federation peers: explicitly out of scope for first version per D8(b).
  - Carrier-Declined: backlog 41gun-meg27 D8(b) restricts first-version federation to `records_backend: repository` peers only and refuses other backends with `federation-unsupported-backend:<backend>`.

## Scope check

- Over-scope: none. Declared `scope_paths` contain only the 5 core schema, registry, federation module, and test files (within the 8-path `IPD-Z603` bound).
- Under-scope: none. Every core schema, registry, peer-resolution, and git-ref reading requirement of R1.1, R1.3, R3.1 through R3.3, R4.6, D2, D4, D5, D6, D8, and D11 is covered here; downstream CLI, checker, orchestrator, attention, runner, and doc surfaces are owned by Orders 02 through 07.

## Required tests / validation

- `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` with 0 failures.
- `python3 -m mypy agent_workflows` with 0 issues.
- Behavioral verification that `inventory_peer_at_ref` never modifies the peer repository (`git -C <peer> status --porcelain` empty and `git -C <peer> log -1` unchanged).

## Spec / documentation sync

Normative federation specification and CLI guide updates are owned by Order 07 (`99boc-jij54`) once all Set `awfed` implementation orders land.

## Open questions

### OQ-01: Default peer integration ref and `--fetch-peers` (reconciling backlog 41gun-meg27 D6 vs. 2026-11-02 R4.4 amendment)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: **RESOLVED 2026-12-19 by the user via /askme:** Adopt Refined Remote-First with Zero-Remote Local Fallback, strictly read-only (no `--fetch-peers` in v1). Exact 4-step ref-resolution rule: (1) explicit tracked `federation.ref` always wins (fail clearly if missing); (2) if remote `origin` exists, resolve `refs/remotes/origin/HEAD`, falling back to `refs/remotes/origin/main` (then `refs/remotes/origin/master`) only when `origin/HEAD` is unset, and fail clearly (`peer-ref-not-found`) if unfetched (never silently fall back to local `refs/heads/main` when `origin` exists); (3) if no `origin` exists but other remotes exist, resolve `refs/remotes/<sole-remote>/HEAD` for a single remote or else fail clearly asking for tracked `federation.ref`; (4) only when zero remotes exist (local-only repo), fall back to `refs/heads/main` (else `refs/heads/master`). Keep federation 100% read-only in v1 with no `--fetch-peers` flag (any future peer-fetch convenience belongs in a separate explicit command such as `aw project fetch-peers`), and report resolved `ref_name`, `commit_hash`, and a read-only local-ahead hint when a remote-tracking ref is behind local `main`/`master`. Mirrored into Orders 06 (`71nib-dif59`) and 07 (`99boc-jij54`). No reason was given.
- Carrier-Declined: resolved in this plan (and mirrored into Orders 06 and 07) before review and approval.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "schema or backend"` showing 0 failures for `ProjectPolicySchema` and `LocalBindingSchema` federation round-trip, D4 missing-name refusal, invalid peer-name refusal, and D8(b) `federation-unsupported-backend:<backend>` checks for `companion`, `home`, and `repository-untracked`. Code path: `agent_workflows/project_schema.py::parse_portable_policy`, `parse_local_binding`, `validate_federation_name`, and `check_federation_backend_supported` (added by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_project_registry.py tests/test_federation_core.py -k "registry"` showing 0 failures for `ProjectRegistryEntry.federation_name` persistence, backward-compatible loading of legacy `registry.json` entries without `federation_name`, `list_registered_projects` path-existence flags, and atomic `prune_registry` removal of dead-path entries only. Code path: `agent_workflows/project_registry.py::register_or_update_project`, `list_registered_projects`, and `prune_registry` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "resolve_peer or ambiguous or worktree or security"` showing 0 failures across 3-tier resolution precedence (`local-binding` > `registry` > `sibling-dir`), D4 mismatched-name rejection, D5 worktree collapse to main worktree vs. distinct-repo `ambiguous-peer`, D8(a) `resolve_project_context` delegation, D8(b) unsupported-backend `unavailable` reason, and path-traversal refusal. Code path: `agent_workflows/federation.py::resolve_peer` and `resolve_all_peers` (created by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "ref_reader or working_tree"` showing 0 failures covering: (a) an uncommitted peer working-tree move into `executed/` leaves the peer ref inventory showing `pending`, (b) committing to the peer's resolved integration ref updates the inventory to `executed`, (c) the 4-step `resolve_peer_integration_ref` rule (tracked `federation.ref` wins; `origin/HEAD` -> `origin/main` when `origin` exists and clear `peer-ref-not-found` refusal when `origin` is unfetched without falling back to local `main`; non-`origin` remote handling; zero-remote local `refs/heads/main`/`master` fallback), (d) provenance includes `ref_name`, `commit_hash`, and read-only local-ahead hint when applicable, and (e) `git -C <peer> status --porcelain` plus `git -C <peer> log -1` remain unchanged with zero peer writes. Code path: `agent_workflows/federation.py::resolve_peer_integration_ref`, `inventory_peer_at_ref`, and `read_peer_plan_status_at_ref` (created by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code paths: `tests/test_federation_core.py`, `tests/test_project_registry.py` (created/updated by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 43rup-tad23 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-01` is resolved (2026-12-19 maintainer decision: refined remote-first with zero-remote local fallback, strictly read-only, no `--fetch-peers` in v1).
2. Scope fence: declared `scope_paths` are `agent_workflows/project_schema.py`, `agent_workflows/project_registry.py`, `agent_workflows/federation.py`, `tests/test_federation_core.py`, and `tests/test_project_registry.py`. Do not expand scope casually; if execution genuinely requires a file outside the fence, justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 43rup-tad23 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 43rup-tad23 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
