---
id: 43rup-tad23
status: approved
---
<!-- aw-managed: metadata lives in .aw/records/meta/43rup-tad23.jsonl; use `aw show 43rup-tad23`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add federation config schema, peer resolver, and git-ref artifact reader

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Establish the core federation data model and read-only resolution primitives for backlog item `41gun-meg27` (requirements R1.1, R1.3, R3.1 through R3.3, R4.4, R4.6, and maintainer decisions D2, D4, D5, D6, D8, and D11). This Implementation Plan Document (IPD) is Order 01 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and supplies the shared configuration schema, registry metadata fields, peer resolver, and git-plumbing artifact reader that Orders 02 through 07 consume.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Portable policy schema and registry fields

- [x] E-01 Extend `agent_workflows/project_schema.py` (`ProjectPolicySchema`, `LocalBindingSchema`, `parse_portable_policy`, and `parse_local_binding`) to recognize and validate the tracked `federation` policy block (`{"name": str, "peers": optional list[str], "ref": optional str}`) and machine-local `federation` binding (`{"paths": optional dict[str, str]}`) per D4, D8(b), and D11, omitting `"federation"` from `to_dict()` when `None` so non-federated configs serialize identically. Add shared validators: (a) `validate_federation_name(name)` using `\A[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z` with `re.ASCII` (rejecting non-strings and trailing newlines); (b) `validate_federation_ref(ref)` rejecting non-strings, empty or whitespace-containing values, leading `-` (preventing git option injection), `..`, `@{`, backslashes, and control characters; and (c) `check_federation_backend_supported(records_backend: Optional[str]) -> Optional[str]` returning `None` only for `RecordsBackend.REPOSITORY.value` and `"federation-unsupported-backend:<backend>"` (using `"unknown"` when `None` or empty) for all other backends (D8(b)). In `parse_portable_policy`, reject non-dict `federation` blocks, require valid `federation.name` whenever a `federation` block exists (never derived, D4), allow omitted `peers` (defaulting to `[]` for `aw install --name` before peers are declared) while requiring every entry in `peers` to pass `validate_federation_name`, and validate optional `ref` via `validate_federation_ref`. In `parse_local_binding`, reject non-dict `federation` or `paths`, require every `paths` key to pass `validate_federation_name`, and require every path value to be a non-empty string with no `..` traversal segment (normalizing `\` to `/`). Update the two callers that rebuild `ProjectPolicySchema` and `LocalBindingSchema` from parsed configs (`agent_workflows/install_wizard.py::write_policy_files` and `agent_workflows/placement_switch.py` config write block) to preserve `parsed_proj.federation` and `parsed_local.federation` (including in their `except ValueError:` fallback paths) so moving `"federation"` out of `unknown_fields` never silently drops federation config on re-install or placement switch.
  - Depends on: none
  - Expected outcome: `parse_portable_policy` and `parse_local_binding` round-trip `federation` blocks losslessly (including `{"name": "alpha"}` with omitted `peers`), reject missing `name`, trailing-newline names, invalid `peers`, unsafe `ref` strings, and `..` path entries; `check_federation_backend_supported` returns `None` for `"repository"` and `"federation-unsupported-backend:<backend>"` for `"companion"`, `"home"`, `"repository-untracked"`, and `None`; and `install_wizard.py` and `placement_switch.py` preserve existing `project.json` and `local.json` `federation` blocks across re-runs.
  - Execution state: performed

- [x] E-02 Extend `agent_workflows/project_registry.py` (`ProjectRegistryEntry`, `to_dict`, `find_project`, and `register_or_update_project`) to persist an optional `federation_name: Optional[str] = None` field beside `project_id` and `target_paths` (R1.3, D11), extracting a shared entry-deserialization helper so existing `registry.json` files lacking `federation_name` load cleanly. In `register_or_update_project`, validate non-empty `federation_name` via `project_schema.validate_federation_name`, preserve `existing.get("federation_name")` when `federation_name is None`, and clear to `None` when `federation_name == ""`. Add `list_registered_projects(aw_home: Optional[str] = None)` (defaulting `aw_home` via `project_context._resolve_effective_aw_home`, returning structured entries with per-target-path existence flags) and `prune_registry(aw_home: Optional[str] = None)` (removing only entries where zero target paths exist on disk while leaving entries with at least one existing target path intact, returning the pruned entries, per D5). Refactor the atomic registry write in `agent_workflows/project_registry.py` around one private unlocked write helper and one locked read-modify-write helper holding `registry.json.lock` (`platform_lock.acquire(..., blocking=True)` as the single blocking registry lock site in the package, avoiding non-re-entrant `LockBusy` self-deadlock and eliminating concurrent load-mutate-save races across `register_or_update_project` and `prune_registry`).
  - Depends on: E-01
  - Expected outcome: `register_or_update_project` stores, validates, preserves, and can clear `federation_name` atomically under one lock acquisition; existing registry entries without `federation_name` still load cleanly; `list_registered_projects` reports existence per target path; and `prune_registry` atomically deletes only entries with zero existing target paths while leaving live and partially-live entries intact.
  - Execution state: performed

### Task group 2: Peer resolver and git-ref artifact reader

- [x] E-03 Create `agent_workflows/federation.py` (stdlib-only) implementing `QualifiedId(project: Optional[str], id6: str)` (D2), peer policy loading via `project_context.resolve_project_context` (D8(a), never hard-coding `<peer>/.aw/records`), and read-only peer resolution (`resolve_peer`, `resolve_all_peers`) returning `PeerResolution(name, status, root_source, peer_root, records_rel, ref_name, commit_hash, local_ahead_hint, reason, candidates)`. Resolve candidates in the exact R3.2 precedence order using `main_repo = project_context.checkout_main_root(current_repo) or current_repo` so linked runner worktrees (`.aw/worktrees/<id6>`) resolve identically to their main checkout: (1) machine-local `local.json` `federation.paths.<name>` (falling back from the worktree's `local.json` to `main_repo/.aw/config/local.json`, matching `project_context.py`; when a pin is configured for `<name>` but fails existence, security, name, backend, or ref checks, fail closed as `unavailable` with that specific reason rather than silently falling through); (2) `AW_HOME` (the agent-workflows user home directory) `registry.json` entries matching `federation_name == <name>` whose path exists; and (3) sibling directory `<main_repo.parent>/<name>` holding `.aw/`. Implement D4 candidate verification (read the peer's tracked `project.json` at `ctx.physical_classes[RootClass.CONFIG_PROJECT.value]` and confirm `federation.name == <name>`), D5 candidate filtering and deduplication (drop missing paths and name mismatches, collapse candidates sharing a git `common_dir` via `project_registry.get_git_common_dir` and `project_context.checkout_main_root` to their main worktree so `.aw/worktrees/<id6>` runner lanes never match as distinct peers, and return `ambiguous-peer` listing candidates and the `local.json` `federation.paths.<name>` remedy when multiple distinct repositories remain), D8(b) backend check via `project_schema.check_federation_backend_supported(ctx.records_backend)` (non-`repository` peers resolve `unavailable` with `reason="federation-unsupported-backend:<backend>"`), and two-layer path security: reject `..` traversal (normalizing `\` to `/`) and invoke `project_registry._check_registry_path_security(aw_home, candidate_path)` on every candidate path, AND verify after `resolve_project_context` that resolved canonical `config_project` and `records` paths remain strictly inside canonical `peer_root` (`relative_to(peer_root_canon)`, rejecting symlink escapes outside `peer_root`). Catch `ProjectContextError`, `PathSecurityError`, `RegistrySecurityError`, and `ValueError` during candidate verification and return `status="unavailable"` with the typed reason (D8(a)). Once verified, call `resolve_peer_integration_ref` (E-04) to populate `ref_name`, `commit_hash`, and `local_ahead_hint` (or return `status="unavailable"` with `reason="peer-ref-not-found: ..."` when ref resolution fails).
  - Depends on: E-01, E-02
  - Expected outcome: `resolve_peer` resolves declared peers deterministically across all three sources (including when called from a linked `.aw/worktrees/<id6>` lane), fails closed on broken `local.json` pins, classifies missing peers and context/security/ref failures as `unavailable` with typed reasons, collapses multiple worktrees of one repository to the main worktree, reports multiple distinct repositories as `ambiguous-peer`, rejects non-`repository` backends with `federation-unsupported-backend:<backend>`, rejects `..` traversals and symlink escapes outside `peer_root`, and performs zero writes to any peer directory.
  - Execution state: performed

- [x] E-04 Add the read-only git-plumbing artifact reader (`PeerArtifact`, `PeerInventory`, `resolve_peer_integration_ref`, `inventory_peer_at_ref`, `read_peer_plan_status_at_ref`) to `agent_workflows/federation.py` (D6, R4.4, R4.6, and resolved `OQ-01`). Implement `resolve_peer_integration_ref(peer_root, configured_ref=None)` in four deterministic steps: (1) if the peer's tracked `federation.ref` is configured, validate it via `project_schema.validate_federation_ref`, resolve `<ref>^{commit}` with `git -C <peer> rev-parse --verify --end-of-options <ref>^{commit}` (recording the symbolic full ref name when available), and fail clearly (`peer-ref-not-found`) if missing; (2) otherwise, inspect `git -C <peer> remote` and if remote `origin` exists, resolve `refs/remotes/origin/HEAD^{commit}`, falling back to `refs/remotes/origin/main^{commit}` (then `refs/remotes/origin/master^{commit}`) only when `origin/HEAD` is unset, and fail clearly (`peer-ref-not-found`, naming `git -C <peer> fetch origin`) if unfetched (never silently fall back to local `refs/heads/main` when `origin` exists); (3) otherwise, if no `origin` exists but one or more other remotes exist, resolve `refs/remotes/<sole-remote>/HEAD^{commit}` when a single remote exists and has `HEAD`, else fail clearly asking for tracked `federation.ref`; (4) otherwise (zero remotes exist, local-only repo), fall back to `refs/heads/main^{commit}` (else `refs/heads/master^{commit}`, else fail clearly asking for `federation.ref`). When the resolved ref is under `refs/remotes/`, run read-only `git -C <peer> rev-list --count <commit_hash>..<local_branch>` against local `refs/heads/main` (or `refs/heads/master`) and populate `local_ahead_hint` when ahead by one or more commits. Implement `inventory_peer_at_ref(peer_root, ref_name, records_rel)` returning `PeerInventory` of `PeerArtifact(id6, artifact_type, rel_path, bucket, status, set_id, order, plan_role, title, priority, item_dependencies)` records so downstream Orders 03 through 06 consume one shared model without modifying `federation.py`: list tracked paths using `git -C <peer> ls-tree -r -z --name-only <commit_hash> -- <records_rel>/` (NUL-delimited to handle non-ASCII paths safely, skipping non-artifact files such as `README.md` and `INDEX.md`, deriving `bucket` from the first directory segment under `plans/`, `specs/`, or `backlog/` so archived shards like `plans/executed/2026-W50/...` classify as `executed`, and extracting artifact IDs via `artifact_core.is_valid_artifact_id` and `artifact_naming.parse_clustered`); batch-read `<records_rel>/meta/<id>.jsonl` blobs (authoritative post-cutover metadata replayed via `artifact_meta.replay`) and markdown front-matter/mirror blobs (fallback via `artifact_meta.parse_artifact_mirror` / legacy header parsing when no meta log exists at `<commit_hash>`) using `git -C <peer> cat-file --batch` in binary mode (`bytes`, slicing exact declared byte lengths before UTF-8 decoding with `errors="replace"`). Implement `read_peer_plan_status_at_ref(peer_root, ref_name, records_rel, id6)` over `inventory_peer_at_ref`. Keep all federation paths strictly read-only with no `--fetch-peers` flag in v1: never invoke `fetch`, `checkout`, `add`, `commit`, `merge`, or any file write in a peer repository (R4.6).
  - Depends on: E-03
  - Expected outcome: `inventory_peer_at_ref` returns complete `PeerArtifact` records (`id6`, `artifact_type`, `rel_path`, `bucket`, `status`, `set_id`, `order`, `plan_role`, `title`, `priority`, `item_dependencies`) exclusively from the peer's integration ref commit (supporting both post-cutover `meta/<id>.jsonl` logs and pre-cutover front matter, plus weekly-sharded `plans/executed/` paths), ignores uncommitted working-tree moves or edits in the peer checkout, populates `ref_name`, `commit_hash`, and read-only `local_ahead_hint`, rejects unsafe `federation.ref` inputs, and leaves `git -C <peer> status --porcelain` and `git -C <peer> log` unchanged.
  - Execution state: performed

### Task group 3: Core unit tests and type check

- [x] E-05 Author `tests/test_federation_core.py` and extend `tests/test_project_registry.py` with behavioral unit tests covering: `ProjectPolicySchema` and `LocalBindingSchema` federation round-trip (including omitted `peers`), D4 missing-name refusal, trailing-newline name refusal, unsafe `federation.ref` refusal, D8(b) `check_federation_backend_supported` results, and lossless `federation` preservation across `install_wizard.write_policy_files` and `placement_switch`; `ProjectRegistryEntry.federation_name` persistence/clearing, legacy `registry.json` loading, `list_registered_projects`, and atomic locked `prune_registry` (including mixed live+dead `target_paths` retention); 3-tier `resolve_peer` precedence (`local-binding` over `registry` over `sibling-dir`), broken `local.json` pin fail-closed behavior, peer resolution from inside a linked `.aw/worktrees/<id6>` lane, D4 mismatched-name rejection, D5 worktree collapse versus distinct-repo `ambiguous-peer`, D8(a) `resolve_project_context` delegation and context-error handling, D8(b) unsupported-backend `unavailable` reason, `..` traversal and symlink-escape-outside-`peer_root` refusal; D6 git-ref inventory distinguishing working-tree moves from committed ref state, 4-step `resolve_peer_integration_ref` + `local_ahead_hint`, post-cutover `meta/<id>.jsonl` replay vs front-matter fallback, weekly-sharded `plans/executed/` buckets, multi-byte UTF-8 binary `cat-file --batch` framing, and zero mutation of peer repositories. Run `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All unit tests in `tests/test_federation_core.py` and `tests/test_project_registry.py` pass with 0 failures, and `python3 -m mypy agent_workflows` reports 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/project_schema.py::ProjectPolicySchema` and `LocalBindingSchema` store tracked portable policy (`.aw/config/project.json`) and machine-local bindings (`.aw/config/local.json`) with `schema_version = 2` and explicit `known_keys` allowlists preserving unknown keys; both `agent_workflows/install_wizard.py::write_policy_files` and `agent_workflows/placement_switch.py` rebuild those dataclasses from parsed configs and must explicitly copy any new known field so it is not silently dropped on re-install or placement switch.
- `agent_workflows/project_registry.py::ProjectRegistryEntry` stores project metadata under `AW_HOME/config/registry.json` using atomic `save_registry` with `platform_lock.acquire(..., blocking=True)` on `registry.json.lock` (the single permitted blocking lock site in the package, and deliberately non-re-entrant per `agent_workflows/platform_lock.py::acquire`). `project_registry._check_registry_path_security` checks `..` in `/`-split segments and `aw_home == target_repo`, but does NOT check backslash normalization or symlink escapes outside a peer root; `federation.py` must add canonical `relative_to(peer_root_canon)` symlink-containment checks matching `project_context._is_safe_subpath` and `project_schema.validate_physical_matrix`.
- `agent_workflows/project_context.py::resolve_project_context` is the single authority for locating `config_project` and `records` roots (and `project_context.checkout_main_root` resolves linked `.aw/worktrees/<id6>` lanes to their main checkout); hard-coding `<peer>/.aw/records` violates D8(a).
- `agent_workflows/artifact_core.py::is_valid_artifact_id` (using `\A...\Z` with `re.ASCII`), `agent_workflows/artifact_naming.py::parse_clustered`, and `agent_workflows/artifact_meta.py::replay` / `parse_artifact_mirror` own artifact ID validation, filename parsing, and metadata-log/front-matter status replay; `agent_workflows/federation.py` must reuse them rather than re-implementing parsers.
- All tests must assert observable behavior and outputs only (`GEMINI.md` Rule 6; no `inspect`, `ast`, or source-text inspection).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Low | Architecture | `ProjectPolicySchema` and `LocalBindingSchema` in `agent_workflows/project_schema.py` have no `federation` schema fields or backend guard, so tracked federation identity (`federation.name`, `federation.peers`, `federation.ref`) and machine-local peer path bindings (`federation.paths`) are unvalidated; moving `federation` into `known_keys` also requires `install_wizard.py` and `placement_switch.py` to preserve it on round-trip. |
| F-02 | High | Low | Reliability | `ProjectRegistryEntry` in `agent_workflows/project_registry.py` records `project_id` (a machine-local path hash) and `target_paths`, but lacks portable `federation_name`, explicit stale-entry pruning (`prune_registry`), and locked read-modify-write atomicity across load and save. |
| F-03 | High | Medium | Security / Architecture | No read-only cross-repository peer resolver or git-plumbing ref reader exists; reading a peer's working tree directly would make dependency satisfaction depend on local branch state and uncommitted edits (violating D6 and R4.4), and unvalidated `federation.ref` or missing symlink-containment checks would create security holes. |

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
    GIT_REF_READER ||--|| PEER_INVENTORY : builds
    PEER_INVENTORY ||--o{ PEER_ARTIFACT : contains
```

```mermaid
flowchart TD
    Start["resolve_peer(current_repo, peer_name)"] --> Main["Resolve main_repo via checkout_main_root(current_repo)"]
    Main --> Pin{"local.json federation.paths pin exists?"}
    Pin -->|Yes| Verify["Step 2: path/symlink security + resolve_project_context + backend=repository + tracked federation.name + resolve_peer_integration_ref"]
    Pin -->|No| Reg{"AW_HOME registry matches federation_name?"}
    Reg -->|Yes| Collapse["Filter missing/mismatched; collapse same common_dir to main worktree"]
    Collapse --> Multi{">1 distinct repo?"}
    Multi -->|Yes| Ambig["Return ambiguous-peer with candidates and local.json remedy"]
    Multi -->|No| One{"1 candidate?"}
    One -->|Yes| Verify
    One -->|No| Sib{"Sibling dir <main_repo.parent>/<peer_name>/.aw exists?"}
    Reg -->|No| Sib
    Sib -->|Yes| Verify
    Sib -->|No| Unavail["Return unavailable"]
    Verify --> Ok{"Checks and ref resolution pass?"}
    Ok -->|Yes| Resolved["Return resolved + provenance (root_source, ref_name, commit_hash, local_ahead_hint)"]
    Ok -->|No| UnavailReason["Return unavailable with typed reason (no silent fallback on broken pin)"]
```

1. **`agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, and `agent_workflows/placement_switch.py` (Remediation Risk: Low):** Add `federation` fields to `ProjectPolicySchema` and `LocalBindingSchema`, `validate_federation_name` (`\A...\Z`, `re.ASCII`), `validate_federation_ref`, strict `federation` parsing enforcing D4 (required `name`, optional `peers`, never derived), `check_federation_backend_supported` enforcing D8(b), and lossless `federation` preservation in `install_wizard.py` and `placement_switch.py`.
2. **`agent_workflows/project_registry.py` (Remediation Risk: Low):** Add optional `federation_name` to `ProjectRegistryEntry` and `register_or_update_project`, plus `list_registered_projects` and atomic locked read-modify-write `prune_registry` under the single `registry.json.lock` helper.
3. **`agent_workflows/federation.py` (Remediation Risk: Medium):** Implement `QualifiedId`, `PeerResolution`, `PeerArtifact`, `PeerInventory`, `resolve_peer`, `resolve_all_peers`, `resolve_peer_integration_ref`, `inventory_peer_at_ref`, and `read_peer_plan_status_at_ref` using stdlib, `resolve_project_context`, `checkout_main_root`, canonical symlink-containment checks, `artifact_meta.replay` / `parse_artifact_mirror`, and binary-framed read-only git plumbing (`ls-tree -z`, `cat-file --batch`).
4. **`tests/test_federation_core.py` and `tests/test_project_registry.py` (Remediation Risk: Low):** Add behavioral tests covering schema/ref validation, `install_wizard`/`placement_switch` preservation, locked registry pruning, all resolution tiers (including linked worktree callers), deduplication, symlink-escape and traversal refusal, backend refusals, and git-ref reading.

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

- Over-scope: none. Declared `scope_paths` contain 7 concrete files (`agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/placement_switch.py`, `agent_workflows/project_registry.py`, `agent_workflows/federation.py`, `tests/test_federation_core.py`, and `tests/test_project_registry.py`), within the 8-path `IPD-Z603` bound.
- Under-scope: none. Every core schema, lossless config round-trip, registry, peer-resolution, and git-ref reading requirement of R1.1, R1.3, R3.1 through R3.3, R4.4, R4.6, D2, D4, D5, D6, D8, and D11 is covered here; downstream CLI, checker, orchestrator, attention, runner, and doc surfaces are owned by Orders 02 through 07.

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

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "schema or backend or roundtrip"` showing 0 failures for `ProjectPolicySchema` and `LocalBindingSchema` federation round-trip (including omitted `peers`), D4 missing-name refusal, trailing-newline name refusal, unsafe `federation.ref` and `..` path refusal, D8(b) `check_federation_backend_supported` returning `None` for `"repository"` and `"federation-unsupported-backend:<backend>"` for `companion`, `home`, `repository-untracked`, and `None`, and lossless preservation of `project.json` and `local.json` `federation` blocks across `install_wizard.write_policy_files` and `placement_switch`. Code paths: `agent_workflows/project_schema.py::parse_portable_policy`, `parse_local_binding`, `validate_federation_name`, `validate_federation_ref`, `check_federation_backend_supported`, `agent_workflows/install_wizard.py::write_policy_files`, and `agent_workflows/placement_switch.py` (updated by E-01).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_core.py -k "schema or backend or roundtrip"
    ......                                                                   [100%]
    NOTE: 6 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    6 passed in 1.96s
    ```
    Note: the actual policy persistence function in `agent_workflows/install_wizard.py` is `persist_project_policy` (the plan prose referred to it as `write_policy_files`), and both normal and `except ValueError:` fallback paths plus `placement_switch.execute_placement_switch` were updated and verified lossless.
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_project_registry.py tests/test_federation_core.py -k "registry"` showing 0 failures for `ProjectRegistryEntry.federation_name` persistence, validation, and clearing, backward-compatible loading of legacy `registry.json` entries without `federation_name`, `list_registered_projects` path-existence flags, and atomic locked `prune_registry` removing only entries with zero existing target paths while leaving live and mixed live+dead entries intact. Code path: `agent_workflows/project_registry.py::register_or_update_project`, `list_registered_projects`, and `prune_registry` (updated by E-02).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_project_registry.py tests/test_federation_core.py -k "registry"
    ...........                                                              [100%]
    NOTE: 11 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    11 passed in 2.65s
    ```
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "resolve_peer or ambiguous or worktree or security"` showing 0 failures across 3-tier resolution precedence (`local-binding` > `registry` > `sibling-dir`), broken `local.json` pin fail-closed behavior, peer resolution from inside a linked `.aw/worktrees/<id6>` lane, D4 mismatched-name rejection, D5 worktree collapse to main worktree vs. distinct-repo `ambiguous-peer`, D8(a) `resolve_project_context` delegation and context-error handling, D8(b) unsupported-backend `unavailable` reason, and both `..` traversal and symlink-escape-outside-`peer_root` refusal. Code path: `agent_workflows/federation.py::resolve_peer` and `resolve_all_peers` (created by E-03).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_core.py -k "resolve_peer or ambiguous or worktree or security"
    ....                                                                     [100%]
    NOTE: 8 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    4 passed in 2.09s
    ```
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_core.py -k "ref_reader or working_tree"` showing 0 failures covering: (a) an uncommitted peer working-tree move into `executed/` leaves the peer ref inventory showing `pending`, (b) committing to the peer's resolved integration ref updates the inventory to `executed` (including weekly-sharded `plans/executed/YYYY-Www/...` paths), (c) `PeerArtifact` populates `id6`, `artifact_type`, `rel_path`, `bucket`, `status`, `set_id`, `order`, `plan_role`, `title`, `priority`, and `item_dependencies` from both post-cutover `meta/<id>.jsonl` logs and pre-cutover front matter with multi-byte UTF-8 binary `cat-file --batch` framing, (d) the 4-step `resolve_peer_integration_ref` rule (tracked `federation.ref` wins and rejects unsafe option-like strings; `origin/HEAD` -> `origin/main` when `origin` exists and clear `peer-ref-not-found` refusal when `origin` is unfetched without falling back to local `main`; non-`origin` remote handling; zero-remote local `refs/heads/main`/`master` fallback), (e) provenance includes `ref_name`, `commit_hash`, and read-only `local_ahead_hint` when applicable, and (f) `git -C <peer> status --porcelain` plus `git -C <peer> log -1` remain unchanged with zero peer writes. Code path: `agent_workflows/federation.py::resolve_peer_integration_ref`, `inventory_peer_at_ref`, and `read_peer_plan_status_at_ref` (created by E-04).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_core.py -k "ref_reader or working_tree"
    ..                                                                       [100%]
    NOTE: 10 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    2 passed in 2.24s
    ```
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code paths: `tests/test_federation_core.py`, `tests/test_project_registry.py` (created/updated by E-05).
  - Observed evidence:
    ```text
    $ python3 -m pytest tests/test_federation_core.py tests/test_project_registry.py
    ......................                                                   [100%]
    ============================== SLOW TESTS REPORT ===============================
    0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).
    22 passed in 2.57s

    $ python3 -m mypy agent_workflows
    agent_workflows/cli.py:1371: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1473: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1497: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1503: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    agent_workflows/cli.py:1563: note: By default the bodies of untyped functions are not checked, consider using --check-untyped-defs  [annotation-unchecked]
    Success: no issues found in 252 source files
    ```
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 43rup-tad23 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-01` is resolved (2026-12-19 maintainer decision: refined remote-first with zero-remote local fallback, strictly read-only, no `--fetch-peers` in v1).
2. Scope fence: declared `scope_paths` are `agent_workflows/project_schema.py`, `agent_workflows/install_wizard.py`, `agent_workflows/placement_switch.py`, `agent_workflows/project_registry.py`, `agent_workflows/federation.py`, `tests/test_federation_core.py`, and `tests/test_project_registry.py`. Do not expand scope casually; if execution genuinely requires a file outside the fence, justify it with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 43rup-tad23 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 43rup-tad23 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
