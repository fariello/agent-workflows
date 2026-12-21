---
id: 46gay-suz87
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/46gay-suz87.jsonl; use `aw show 46gay-suz87`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Add multi-project aw attention federation mode with qualified dependency depths

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Add multi-project scanning and cross-repository dependency-depth ordering to `aw attention` (`--federation`, `--projects a,b,c`, `--check-peers`, and `--public`) keyed by `QualifiedId(project, id6)` so operators can inspect work and dependency chains across sibling repositories without colliding artifact IDs or leaking local absolute paths (open backlog item `41gun-meg27`, requirements R6.1 through R6.3, R4.6, and decisions D2, D6, D8, and D11). This Implementation Plan Document (IPD) is Order 05 of plan Set `awfed` (orchestrated by `18pup-fuc99`) and depends on Order 04 (`92zed-meq66`).

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Multi-project attention contract and qualified depth calculation

- [ ] E-01 Update `agent_workflows/attention_contract.py` and `agent_workflows/attention.py` (`Item`, `ScanResult`, and `dependency_depths`) to support optional `project: Optional[str] = None` on `Item` and a top-level `peers` summary list in federated views. Update `dependency_depths` (and cycle detection) so that when items span more than one project, nodes are keyed by `QualifiedId(project, id6)` (imported from `agent_workflows/federation.py`) and every `Item-Dependencies` edge resolves relative to the declaring item's own project (an unqualified edge inside peer `beta` resolves to `(beta, id6)` and a qualified edge `executed:alpha/<id6>` resolves to `(alpha, id6)`, per D2). Leave single-project `dependency_depths` keyed by bare `id6` and byte-identical when no federation mode is active.
  - Depends on: none
  - Expected outcome: Two projects holding distinct artifacts with the same `id6` remain separate nodes in `dependency_depths` and cycle detection, a cross-repository chain `gamma -> beta -> alpha` computes depths `alpha=0`, `beta=1`, `gamma=2`, and single-project calls retain identical bare-id6 keys and output.
  - Execution state: pending

### Task group 2: Federated scan, peer header, JSON schema, and `--check-peers`

- [ ] E-02 Add federated scanning (`scan_federation` or `federation` / `projects` parameters on `scan`) in `agent_workflows/attention.py`. Scan the current project normally and resolve each selected peer (all declared `federation.peers` under `--federation`, or the named subset under `--projects a,b,c`) via `federation.resolve_peer` (D8(a), read-only). For each resolved peer, read its tracked items from the peer's integration ref (`federation.inventory_peer_at_ref`, D6) without mutating the peer repository (R4.6), tagging every item with its federation name (`project`). Collect peer summaries `{name, status, root_source, ref_name, commit_hash, reason}` (see `OQ-03` for key naming) and surface unavailable or ambiguous peers in a visible board header line (R6.1). Ensure `--check` fails closed only on the current project's drift violations unless `--federation --check-peers` is explicitly passed (R6.3).
  - Depends on: E-01
  - Expected outcome: `scan` in federation mode returns items from the current project and all resolved peers labeled by federation name, lists unavailable peers in the header, never modifies any peer repository, and limits `--check` failure to the current project unless `--check-peers` is requested.
  - Execution state: pending

- [ ] E-03 Update human, JSON, and `--agent` renderers in `agent_workflows/attention.py` so federated output labels each row with its federation name, emits `project` on every JSON item, emits the top-level `peers` list in JSON output (R6.2), and strips all absolute filesystem paths whenever `--public` is passed (never emitting absolute paths in tracked or `--public` output, R6.2).
  - Depends on: E-02
  - Expected outcome: `aw attention --federation --format json` includes `project` on every item and a top-level `peers` array; `aw attention --federation --public` (text and JSON) contains zero absolute filesystem paths; and default non-federated `aw attention` output is unchanged.
  - Execution state: pending

### Task group 3: CLI flag wiring and behavioral tests

- [ ] E-04 Add `--federation`, `--projects` (comma-separated federation names), `--check-peers`, and `--public` flags to `p_attention` (`next`, `attention`, `att`, `todo`) and its handler in `agent_workflows/cli.py`, validating that `--check-peers` requires `--federation` or `--projects` and forwarding all flags cleanly to `attention.py`.
  - Depends on: E-02, E-03
  - Expected outcome: `aw attention --federation`, `aw attention --projects alpha,beta`, `aw attention --federation --format json --public`, and `aw attention --federation --check --check-peers` execute cleanly through the CLI.
  - Execution state: pending

- [ ] E-05 Author `tests/test_federation_attention.py` covering: 3-repository scratch federation (`alpha`, `beta`, `gamma`) in text and JSON modes showing items from all three projects, `project` on each item, `peers` list, and zero absolute paths under `--public` (acceptance step 5); deliberate `id6` collision between `alpha` and `beta` producing distinct items and correct depths plus cross-repo chain `gamma -> beta -> alpha` ordering (D2, acceptance step 10); unavailable peer listed in header and JSON `peers` with `status: "unavailable"`; `--projects alpha,beta` subset filtering; `--check` ignoring peer drift by default and failing closed with `--federation --check-peers` (R6.3); and single-project `aw attention` backward compatibility. Run `python3 -m pytest tests/test_federation_attention.py` and `python3 -m mypy agent_workflows`.
  - Depends on: E-01, E-02, E-03, E-04
  - Expected outcome: All tests in `tests/test_federation_attention.py` pass with 0 failures and `python3 -m mypy agent_workflows` exits 0 with 0 issues.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `agent_workflows/attention.py::dependency_depths` currently builds `present: Dict[str, Item] = {it.id: it for it in items if it.id}` keyed by bare `id6` and delegates cycle detection to `ipd_schema.item_dependency_cycles`.
- `agent_workflows/attention_contract.py` defines the shared `aw attention` schema, ordering keys, and output contract.
- `agent_workflows/cli.py` registers `next` with aliases `attention`, `att`, and `todo` under `p_attention`; all new flags added to `p_attention` automatically cover every alias.
- Default `aw attention` output without `--federation` or `--projects` must remain byte-identical for single-project repositories (backlog `41gun-meg27` Scope limits).

## Findings

| ID | Severity | Remediation Risk | Persona | Finding |
|---|---|---|---|---|
| F-01 | High | Medium | Architecture | `agent_workflows/attention.py::scan` scans only one repository root and `dependency_depths` keys nodes by bare `id6`, which silently merges colliding IDs from different repositories and breaks cross-repo depth chains (D2). |
| F-02 | Medium | Low | Privacy / Security | `aw attention` lacks `--federation`, `--projects`, `--check-peers`, and `--public` path-redaction controls (R6.1 through R6.3). |

## Proposed changes (ordered, validatable)

```mermaid
flowchart TD
    CLI["aw attention [--federation | --projects a,b] [--check-peers] [--public]"] --> LocalScan["Scan current project (normal path)"]
    CLI --> PeerRes["Resolve selected peers via federation.resolve_peer (D8)"]
    PeerRes --> PeerState{"Peer resolved?"}
    PeerState -->|Yes| PeerInv["Read peer items at integration ref via federation.inventory_peer_at_ref (D6)"]
    PeerState -->|No| PeerHdr["Record unavailable/ambiguous entry in header and JSON peers[]"]
    LocalScan --> Merge["Tag items with federation name; compute QualifiedId(project, id6) depths & cycles (D2)"]
    PeerInv --> Merge
    Merge --> Check{"--check passed?"}
    Check -->|No| Render["Render text/JSON/agent; redact absolute paths if --public (R6.2)"]
    Check -->|Yes| Gate{"--check-peers passed?"}
    Gate -->|No| LocalGate["Fail closed on current project violations only (R6.3)"]
    Gate -->|Yes| FullGate["Fail closed on current + resolved peer violations"]
```

1. **`agent_workflows/attention_contract.py` and `agent_workflows/attention.py` (`dependency_depths`) (Remediation Risk: Medium):** Add optional `project` field on `Item` and `(project, id6)` keyed depth and cycle computation for multi-project views while keeping single-project bare-id6 paths unchanged.
2. **`agent_workflows/attention.py` (federated scan and rendering) (Remediation Risk: Medium):** Add multi-project scanning via `federation.py`, unavailable peer headers, JSON `project` and `peers` fields, `--public` path redaction, and `--check-peers` gating.
3. **`agent_workflows/cli.py` (Remediation Risk: Low):** Wire `--federation`, `--projects`, `--check-peers`, and `--public` on `p_attention`.
4. **`tests/test_federation_attention.py` (Remediation Risk: Low):** Add behavioral tests covering acceptance steps 5 and 10 plus `--check-peers` and single-project compatibility.

## Deferred / out of scope (with reason)

- Peer resolution and git-ref artifact reader: owned by Order 01 (`43rup-tad23`).
  - Carrier: 43rup-tad23
- Runner preflight, gating, orchestrator retirement, and run-start report: owned by Order 06 (`71nib-dif59`).
  - Carrier: 71nib-dif59
- Documentation, completions, and whole-Set acceptance evidence: owned by Order 07 (`99boc-jij54`).
  - Carrier: 99boc-jij54

## Scope check

- Over-scope: none. Declared `scope_paths` contain 4 concrete files (within the 8-path `IPD-Z603` bound) dedicated to multi-project `aw attention`.
- Under-scope: none. Every requirement of R6.1 through R6.3 and D2's attention depth/collision requirements is covered.

## Required tests / validation

- `python3 -m pytest tests/test_federation_attention.py` with 0 failures.
- `python3 -m pytest tests/test_attention.py` (or existing attention suite) confirming zero regression in single-project `aw attention`.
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

- [ ] V-01 validates E-01
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "collision or depth_chain"` confirming two projects with the same `id6` remain distinct nodes and a cross-repo chain `gamma -> beta -> alpha` computes depths 0, 1, and 2 while single-project calls stay unchanged. Code path: `agent_workflows/attention.py::dependency_depths` and `agent_workflows/attention_contract.py` (updated by E-01).
  - Observed evidence:
  - Result: pending

- [ ] V-02 validates E-02
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "scan or check_peers or unavailable"` confirming multi-project scan reads resolved peers at their integration ref, reports unavailable peers in the header, leaves peer repos unmodified, and gates `--check` on current project unless `--check-peers` is passed. Code path: `agent_workflows/attention.py::scan` (updated by E-02).
  - Observed evidence:
  - Result: pending

- [ ] V-03 validates E-03
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "json or public"` confirming JSON output includes `project` on every item and a top-level `peers` list, and `--public` output contains zero absolute paths. Code path: `agent_workflows/attention.py` renderers (updated by E-03).
  - Observed evidence:
  - Result: pending

- [ ] V-04 validates E-04
  - Required evidence: Paste pytest output from `python3 -m pytest tests/test_federation_attention.py -k "cli"` confirming `aw attention --federation`, `--projects`, `--check-peers`, and `--public` work end-to-end through the CLI. Code path: `agent_workflows/cli.py` `p_attention` (updated by E-04).
  - Observed evidence:
  - Result: pending

- [ ] V-05 validates E-05
  - Required evidence: Paste actual outputs of `python3 -m pytest tests/test_federation_attention.py` (0 failures) and `python3 -m mypy agent_workflows` (0 issues). Code path: `tests/test_federation_attention.py` (created by E-05).
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Human review and explicit approval (`aw ipd set approved 46gay-suz87 --by-human --message ...`) are required before execution.

Execution contract:
1. Open questions: `OQ-03` (JSON `peers[]` key name `name` vs. `alias`) should be confirmed by the maintainer at review before approval.
2. Scope fence: declared `scope_paths` are `agent_workflows/attention.py`, `agent_workflows/attention_contract.py`, `agent_workflows/cli.py`, and `tests/test_federation_attention.py`. Do not expand scope casually; justify any outside edit with `--scope-reason` at finalize; acknowledge any unmodified declared path with `--scope-ack`.
3. Honesty rule: you must paste actual command output for every `V-*` item; never claim un-run checks passed.
4. Commit and push: work in an isolated git worktree under `.aw/worktrees/`, commit only your modified paths through `aw commit 46gay-suz87 -- <paths>`, and never push without explicit human instruction.
5. Lifecycle transition on completion: finalization is required once all `E-*` items are `performed` and all `V-*` items have pasted passing evidence. When running under a runner (`AW_EXECUTION_ROLE=worker`), the runner owns `aw ipd finalize` and the worker must not call it; in a standalone session, run `aw ipd finalize 46gay-suz87 --actor <agent/model> --message "<summary>" --apply` (never hand-run `git mv` to `executed/`).
