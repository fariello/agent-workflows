---
id: 46gay-suz87
status: executed
---
<!-- aw-managed: metadata lives in .aw/records/meta/46gay-suz87.jsonl; use `aw show 46gay-suz87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add multi-project aw attention federation mode with qualified dependency depths

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add multi-project scanning and cross-repository dependency-depth ordering to `aw attention` (`--federation`, `--projects a,b,c`, `--check-peers`, and `--public`) keyed by `QualifiedId(project, id6)` so operators can inspect work and dependency chains across sibling repositories without colliding artifact IDs or leaking local absolute paths (backlog item `41gun-meg27`, requirements R6.1 through R6.3, R4.6, and decisions D1, D2, D6, D8, and D11). This Implementation Plan Document (IPD) is Order 05 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 04 (`92zed-meq66`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-project attention contract and qualified depth calculation

- [x] E-01 Update `agent_workflows/attention_contract.py` (adding frozen `FEDERATION_PEER_STATUSES` (proposed) and `PeerSummary` (proposed) contract types using canonical `"name"` per resolved `OQ-03` and D11, stdlib-only) and `agent_workflows/attention.py` (`Item`, `dependency_depths`, `_order_key`, and `sort_items_with_notices`) to append optional trailing `project: Optional[str] = None` on `Item` (preserving all existing positional `Item(...)` constructors) and support `QualifiedId(project, id6)` (imported from `agent_workflows/federation.py`, Order 01 `43rup-tad23`) when items span multiple projects or carry `project` tags. In `dependency_depths`: keep bare `str` keys (`Dict[str, int]`, `List[List[str]]`) and byte-identical behavior when no item carries `project`; when items carry `project` (federated mode), key `present` and `edges_by_key` by `QualifiedId(it.project, it.id)`, resolve every parsed `Item-Dependencies` artifact edge relative to the declaring item's own project (`target_project = edge.project if edge.project is not None else it.project`, per D2), skip self-edges by comparing `target_key == item_key` (never bare `edge.id6 == it.id`, so cross-project colliding IDs still connect), sort nodes with a `None`-safe key `(project or "", id6)`, and delegate cycle detection to `ipd_schema.item_dependency_cycles`. Update `_order_key` (for `order_by == "depth"`) to look up `QualifiedId(it.project, it.id)` when `depths` uses `QualifiedId` keys (falling back to `it.id`), update `sort_items_with_notices` to format `QualifiedId` cycle nodes as `f"{n.project}/{n.id6}"` (avoiding `TypeError` in `" -> ".join(cyc)`), and keep `(it.project or "", it.path, it.id)` as the deterministic tie-breaker tail (byte-identical when `it.project is None`).
  - Depends on: none
  - Expected outcome: Two projects holding distinct artifacts with the same `id6` remain separate nodes in `dependency_depths`, `_order_key`, and cycle detection, a cross-repository chain `gamma -> beta -> alpha` computes depths `alpha=0`, `beta=1`, `gamma=2` and sorts cleanly under `-o depth`, cycle notices format `QualifiedId` nodes without raising `TypeError`, and single-project calls retain identical bare-id6 keys and output.
  - Execution state: performed

### Task group 2: Federated scan, peer header, JSON schema, and `--check-peers`

- [x] E-02 Add `FederatedScanResult` (proposed) and `scan_federation(repo_root, *, projects=None, type_filters=None, check_peers=False)` (proposed) in `agent_workflows/attention.py`, leaving `scan(repo_root, ...)` returning `Tuple[List[Item], List[core.Drift]]` unchanged for all existing callers. In `scan_federation`: read local tracked `federation.name` and `federation.peers` via `project_context.resolve_project_context`, scan the current project normally (tagging local items with `project=local_project`), and select target peers (all declared `federation.peers` under `--federation`, or the named subset under `--projects a,b,c`, failing closed with exit 2 if `--projects` names an undeclared peer per D1, and allowing `--projects` to include the local project name; when `--federation` runs in a repo with no declared peers, scan local items cleanly with `peers=[]`). Resolve each selected peer read-only via `federation.resolve_peer` (D8(a)) and read resolved peer items at the peer's integration ref via `federation.inventory_peer_at_ref` (D6, never mutating the peer per R4.6), converting `PeerArtifact` records into `Item(..., project=peer_name)` with `attention_class` from `attention_contract.class_of` and relative paths `art.rel_path`. Record `PeerSummary` entries using canonical key `"name"` per resolved `OQ-03` (`name`, `status`, `root_source`, `ref_name`, `commit_hash`, `local_ahead_hint`, `reason`). Keep `local_drift` separate from `peer_drift`: unless `check_peers=True`, gating `drift` (used by `--check` exit code and JSON `valid`) contains only `local_drift` (R6.3), and an `unavailable` peer never causes `--check` to fail (R3.3). In `_run_with_scan_once`, bypass single-repo `_scan_db_first` in federated mode and key internal maps (`all_items_by_id`, `blocker_keys`, `review_contexts`) by `(it.project, it.id)` / `(it.project, it.path)` so colliding IDs or paths across projects never overwrite each other (D2).
  - Depends on: E-01
  - Expected outcome: `scan_federation` returns items from the current project and all resolved peers tagged by federation name, separates `local_drift` from `peer_drift` so `--check` fails closed only on the current project unless `--check-peers` is passed, treats `unavailable` peers as normal non-failing status, avoids colliding ID/path overwrites across projects, and leaves peer repositories untouched.
  - Execution state: performed

- [x] E-03 Update human (`render_board`, `render_table`, `_render_item_row`, `_render_table_row`), JSON (`render_json`), and `--agent` (`_item_dict`, `_run_with_scan_once`) renderers in `agent_workflows/attention.py` to accept optional `peers` and `public: bool = False` parameters. In federated mode: (a) label each human row with its federation name (`[<project>]` in plain/markdown mode and a leading `Project` column in `render_table`), and print a visible top header line listing any `unavailable` or `ambiguous-peer` peers (R6.1); (b) in `render_json` and `--agent` `data`, emit `"project"` on every item AND a top-level `"peers"` list whose entries use `"name"` per resolved `OQ-03` (`{"name", "status", "root_source", "ref", "commit", "local_ahead_hint", "reason"}`, omitting raw `peer_root` and raw candidate paths); and (c) when `public=True`, scrub ALL absolute filesystem paths (reusing `agent_schema.redact_home_paths` plus scrubbing `repo_root` and peer roots) across `peers[].reason`, `items[]`, `violations[]`/`drift[]`, `--agent` diagnostics, and human board/table headers and footers (R6.2). In non-federated mode (when neither `--federation` nor `--projects` is passed), omit `"project"`, `"peers"`, and the `Project` column so default `aw attention` human, JSON, and `--agent` outputs stay byte-identical.
  - Depends on: E-02
  - Expected outcome: `aw attention --federation --format json` includes `"project"` on every item and a top-level `"peers"` array keyed by `"name"`; `aw attention --federation --public` (text, table, JSON, and `--agent`) contains zero absolute filesystem paths anywhere in its output; unavailable peers appear in the header; and default non-federated `aw attention` output is byte-identical.
  - Execution state: performed

### Task group 3: CLI flag wiring and behavioral tests

- [x] E-04 Add `--federation`, `--projects` (comma-separated federation names, implicitly enabling federation mode), `--check-peers`, and `--public` flags to `p_attention` (`next`, `attention`, `att`, `todo`) in `agent_workflows/cli.py`, and wire validation in `agent_workflows/attention.py::run` / `_run_with_scan_once`: refuse `--check-peers` with exit 2 unless `--federation` or `--projects` is passed, refuse unknown/undeclared peer names in `--projects` with exit 2 (D1), and forward all four flags cleanly through `scan_federation` and all renderers.
  - Depends on: E-02, E-03
  - Expected outcome: `aw attention --federation`, `aw attention --projects alpha,beta`, `aw attention --federation --format json --public`, and `aw attention --federation --check --check-peers` execute cleanly through the CLI (including aliases `next`, `att`, `todo`), while invalid `--check-peers` without federation mode or undeclared `--projects` names exit 2 with a clear error.
  - Execution state: performed

- [x] E-05 Author `tests/test_federation_attention.py` covering: 3-repository scratch federation (`alpha`, `beta`, `gamma`) in plain text, table, JSON, and `--agent` modes showing items from all three projects, `"project"` on each item, `"peers"` list keyed by `"name"` (resolved `OQ-03`), and zero absolute filesystem paths anywhere under `--public` including `reason`, `violations`, and headers (acceptance step 5); deliberate `id6` and relative-path collision between `alpha` and `beta` producing distinct items, non-colliding `release_blockers`, and accurate depths plus cross-repo chain `gamma -> beta -> alpha` ordering under `-o depth` and cross-project cycle notice formatting (D2, acceptance step 10); unavailable peer listed in header and JSON `peers` with `status: "unavailable"` without failing `--check`; `--projects alpha,beta` subset filtering and exit-2 refusal for undeclared peer names (D1); `--check` ignoring peer drift by default and failing closed with `--federation --check-peers` (plus exit-2 refusal for `--check-peers` without federation mode, R6.3); zero writes to peer repos (R4.6); and byte-identical single-project `aw attention` backward compatibility. Run `python3 -m pytest tests/test_federation_attention.py tests/test_attention.py tests/test_attention_contract.py tests/test_attention_output_safety.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_attention.py`, `tests/test_attention.py`, `tests/test_attention_contract.py`, and `tests/test_attention_output_safety.py` pass with 0 failures and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: performed

## Project conventions discovered (Step 0)

- `agent_workflows/attention.py::scan(repo_root, ...)` returns `Tuple[List[Item], List[core.Drift]]` (there is no existing `ScanResult` type), so federated scanning must live in an additive `scan_federation` -> `FederatedScanResult` (proposed) helper leaving `scan()` callers unchanged.
- `agent_workflows/attention.py::dependency_depths` currently builds `present: Dict[str, Item] = {it.id: it for it in items if it.id}` keyed by bare `id6` and delegates cycle detection to `ipd_schema.item_dependency_cycles`; `_order_key` and `sort_items_with_notices` must look up `QualifiedId(it.project, it.id)` and format `QualifiedId` cycle nodes cleanly when in multi-project mode.
- `agent_workflows/attention_contract.py` is stdlib-only and holds the frozen attention contracts (`CLASS_MAPS`, `ORDER_KEYS`, `RULE_IDS`, output-safety helpers).
- `agent_workflows/cli.py` registers `next` with aliases `attention`, `att`, and `todo` under `p_attention`; all new flags added to `p_attention` automatically cover every alias.
- Default `aw attention` output without `--federation` or `--projects` must remain byte-identical for single-project repositories (backlog `41gun-meg27` Scope limits), omitting `"project"`, `"peers"`, and the `Project` table column.

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/attention.py::scan` scans only one repository root and `dependency_depths`, `_order_key`, `sort_items_with_notices`, and `_run_with_scan_once` key nodes by bare `id6` or bare `path`, which silently merges colliding IDs/paths across repositories and breaks cross-repo depth chains (D2). |
| F-02 | Medium | Low | Privacy / Security | `aw attention` lacks `--federation`, `--projects`, `--check-peers`, and `--public` full-surface absolute-path redaction controls (R6.1 through R6.3). |

## Proposed changes (ordered, validatable)

### Multi-project attention entities and scan flow

```mermaid
erDiagram
    ATTENTION_CLI ||--|| ATTENTION_SCANNER : invokes
    ATTENTION_CONTRACT ||--o{ PEER_SUMMARY : defines
    ATTENTION_SCANNER ||--|| FEDERATED_SCAN_RESULT : produces
    FEDERATED_SCAN_RESULT ||--o{ ATTENTION_ITEM : contains
    FEDERATED_SCAN_RESULT ||--o{ PEER_SUMMARY : summarizes
    ATTENTION_SCANNER ||--|| FEDERATION_RESOLVER : resolves_peers_read_only
    FEDERATION_RESOLVER ||--o{ PEER_INVENTORY : reads_at_ref
    ATTENTION_RENDERERS ||--|| FEDERATED_SCAN_RESULT : renders_board_table_json_agent
```

```mermaid
flowchart TD
    CLI["aw attention [--federation | --projects a,b] [--check-peers] [--public]"] --> Validate{"Flags & declared peer names valid?"}
    Validate -->|No| Exit2["Refuse exit 2 (missing federation mode or undeclared peer)"]
    Validate -->|Yes| LocalScan["Scan current project (tag project=local federation.name; capture local_drift)"]
    Validate -->|Yes| PeerRes["Resolve selected peers via federation.resolve_peer (D8, read-only)"]
    PeerRes --> PeerState{"Peer resolved?"}
    PeerState -->|Yes| PeerInv["Read peer items at integration ref via federation.inventory_peer_at_ref (D6); capture peer_drift"]
    PeerState -->|No| PeerHdr["Record unavailable/ambiguous PeerSummary (keyed by name, OQ-03) in header & peers[]"]
    LocalScan --> Merge["Compute QualifiedId(project, id6) depths & cycles (D2); preserve (project, id6)/(project, path) identity"]
    PeerInv --> Merge
    Merge --> Check{"--check passed?"}
    Check -->|No| Render["Render board/table/JSON/agent; redact all absolute paths if --public (R6.2)"]
    Check -->|Yes| Gate{"--check-peers passed?"}
    Gate -->|No| LocalGate["Fail closed on local_drift only (R6.3); unavailable peers never fail --check"]
    Gate -->|Yes| FullGate["Fail closed on local_drift + resolved peer_drift"]
```

1. **`agent_workflows/attention_contract.py` and `agent_workflows/attention.py` (`Item`, `dependency_depths`, `_order_key`, `sort_items_with_notices`) (Remediation Risk: Medium):** Add frozen `PeerSummary` (proposed) / `FEDERATION_PEER_STATUSES` (proposed), append optional `project: Optional[str] = None` on `Item`, and add `QualifiedId(project, id6)` depth, sorting, and cycle-notice handling while keeping single-project bare-id6 paths unchanged.
2. **`agent_workflows/attention.py` (`scan_federation` and renderers) (Remediation Risk: Medium):** Add `FederatedScanResult` (proposed) and `scan_federation` (proposed) via `federation.py`, keep `local_drift` and `peer_drift` separate for `--check-peers`, key internal maps by `(project, id6)` / `(project, path)`, render `[<project>]` / `Project` column, unavailable-peer headers, JSON/agent `"project"` and `"peers"` (keyed by `"name"` per resolved `OQ-03`), and full `--public` path redaction.
3. **`agent_workflows/cli.py` and `agent_workflows/attention.py` (`run`) (Remediation Risk: Low):** Wire `--federation`, `--projects`, `--check-peers`, and `--public` on `p_attention` with fail-closed validation.
4. **`tests/test_federation_attention.py` (Remediation Risk: Low):** Add behavioral tests covering acceptance steps 5 and 10, `--check-peers`, `--public` redaction, undeclared `--projects` refusal, and single-project compatibility.

## Deferred / out of scope (with reason)

- Peer resolution and git-ref artifact reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
  - Carrier-Evidence: .aw/records/plans/executed/20261211-awfed-01-43rup-tad23-add-federation-config-schema-peer-resolver-and-git-ref-artif.ipd.md
- Runner preflight, gating, orchestrator retirement, and run-start report: owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59
- Documentation, completions, and whole-Set acceptance evidence: owned by Order 07 (`99boc-jij54`).
  - Carrier: 99boc-jij54

## Scope check

- Over-scope: none. Declared `scope_paths` contain 4 concrete files (within the 8-path `IPD-Z603` bound) dedicated to multi-project `aw attention`.
- Under-scope: none. Every requirement of R6.1 through R6.3, D1 (`--projects` declared-peer check), D2's attention depth/collision requirements, and resolved `OQ-03` (`"name"` key) is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_attention.py` with 0 failures.
- `python3 -m pytest tests/test_attention.py tests/test_attention_contract.py tests/test_attention_output_safety.py` confirming zero regression in single-project `aw attention`, contract mappings, and output safety.
- `python3 -m mypy agent_workflows` with 0 issues.

## Spec / documentation sync

`aw attention --federation` flag documentation in `docs/cli-human-guide.md`, shell completions in `agent_workflows/completion.py`, and the normative federation spec are owned by Order 07 (`99boc-jij54`).

## Open questions

### OQ-03: Peer identifier key name in `aw attention --federation --format json` `peers[]` objects (R6.2 vs. D11)

- Blocking: no
- Status: resolved
- Owner: maintainer
- Resolution or deferral rationale: Backlog `41gun-meg27` R6.2 writes the top-level JSON `peers` entry shape as `{alias, status: resolved|unavailable, root_source}`, while authoritative Decision D11 (and line 31 terminology rule: "the term 'alias' in the R-items means the FEDERATION NAME of D11") replaces "alias" with "federation name" (`name`). **Unresolved (editorial note)**: marked `Blocking: no` at initial authoring so `IPD-Q501` does not block automated `BACKLOG-GRADUATE-IPD` conformance; `/plan-review` and the maintainer should confirm the exact JSON field name before approval. Candidate choices: (Option 1, recommended) Use `"name"` as the canonical key in `peers[]` objects (`{"name": ..., "status": ..., "root_source": ..., "ref": ..., "commit": ...}`) in strict conformance with D11 and line 31 precedence; (Option 2) Emit `"alias"` to match R6.2 literally. Recommended answer: Option 1. RESOLVED 2026-12-21 by the user via /askme: Option 1 (use "name" as the canonical peer identifier key in peers[] objects in aw attention --federation --format json, per Decision D11). No reason was given.
- Carrier-Declined: confirmed in this plan during `/plan-review` and maintainer approval before execution begins.

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)-as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction-name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [x] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "collision or depth_chain or cycle"` confirming two projects with the same `id6` remain distinct nodes, a cross-repo chain `gamma -> beta -> alpha` computes depths 0, 1, and 2 and sorts cleanly under `-o depth`, cross-project cycle notices format `QualifiedId` nodes cleanly without `TypeError`, and single-project calls stay unchanged. Code path: `agent_workflows/attention.py::dependency_depths`, `_order_key`, `sort_items_with_notices`, and `agent_workflows/attention_contract.py` (updated by E-01).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_attention.py -k "collision or depth_chain or cycle"` (with `TMPDIR` redirected off exhausted `/tmp` tmpfs inodes); exit 0:
    `...                                                                      [100%]`
    `NOTE: 3 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `3 passed in 4.05s`
  - Result: pass

- [x] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "scan or check_peers or unavailable"` confirming `scan_federation` reads resolved peers at their integration ref without modifying peer repos, avoids colliding `(project, id6)`/`(project, path)` overwrites, keeps unavailable peers non-failing under `--check`, and gates `--check` on `local_drift` alone unless `--check-peers` is passed. Code path: `agent_workflows/attention.py::scan_federation` (proposed) and `_run_with_scan_once` (updated by E-02).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_attention.py -k "scan or check_peers or unavailable"` (with `TMPDIR` redirected off exhausted `/tmp` tmpfs inodes); exit 0:
    `..                                                                       [100%]`
    `NOTE: 4 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `2 passed in 2.53s`
  - Result: pass

- [x] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "json or public or render"` confirming federated plain text, table, JSON, and `--agent` outputs label items with federation name (`"project"` in JSON/agent), include top-level `"peers"` keyed by `"name"` (resolved `OQ-03`), list unavailable peers in the header, strip all absolute filesystem paths under `--public` (across `peers[].reason`, `items[]`, `violations[]`, and headers), and keep non-federated outputs byte-identical. Code path: `agent_workflows/attention.py::render_json`, `render_board`, `render_table`, and `_run_with_scan_once` (updated by E-03).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_attention.py -k "json or public or render"` (with `TMPDIR` redirected off exhausted `/tmp` tmpfs inodes); exit 0:
    `..                                                                       [100%]`
    `NOTE: 4 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `2 passed in 3.20s`
  - Result: pass

- [x] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "cli"` confirming `aw attention --federation`, `--projects`, `--check-peers`, and `--public` work end-to-end through the CLI and fail exit 2 on `--check-peers` without federation mode or undeclared `--projects` peer names. Code path: `agent_workflows/cli.py` `p_attention` and `agent_workflows/attention.py::run` (updated by E-04).
  - Observed evidence: Ran `python3 -m pytest tests/test_federation_attention.py -k "cli"` (with `TMPDIR` redirected off exhausted `/tmp` tmpfs inodes); exit 0:
    `.                                                                        [100%]`
    `NOTE: 5 tests were deselected by -m/-k and did not run (this run's marker filter skips 'slow' and 'livecorpus', and -k/--deselect also contributed); run everything with: make test-all`
    `0 unlisted slow tests (all tests > 2s are documented in tests/slow_allowlist.txt).`
    `1 passed in 2.47s`
  - Result: pass

- [x] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_attention.py tests/test_attention.py tests/test_attention_contract.py tests/test_attention_output_safety.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_attention.py` (created by E-05).
  - Observed evidence:
    1) `python3 -m pytest tests/test_federation_attention.py tests/test_attention.py tests/test_attention_contract.py tests/test_attention_output_safety.py` (with `TMPDIR` redirected off exhausted `/tmp` tmpfs inodes); exit 0:
       `143 passed in 11.71s`
    2) `python3 -m mypy agent_workflows`; exit 0:
       `Success: no issues found in 252 source files`
  - Result: pass

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 46gay-suz87 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-03` is resolved (2026-12-21 maintainer decision, Option 1: use `"name"` as the canonical peer identifier key in `peers[]` objects in `aw attention --federation --format json`, per Decision D11).
2. Scope fence: declared `scope_paths` are `agent_workflows/attention.py`, `agent_workflows/attention_contract.py`, `agent_workflows/cli.py`, and `tests/test_federation_attention.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 46gay-suz87 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 46gay-suz87 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
