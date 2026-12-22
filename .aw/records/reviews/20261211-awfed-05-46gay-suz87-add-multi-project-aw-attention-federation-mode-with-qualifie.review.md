---
subject: 46gay-suz87
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/46gay-suz87.jsonl; use `aw show 46gay-suz87`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 46gay-suz87

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal`, `## Approval and execution gate` | Described backlog `41gun-meg27` as "open" and gate item 1 still asked for `OQ-03` confirmation despite its 2026-12-21 resolution | Updated `## Goal` to "backlog item `41gun-meg27`" (status is `graduated`) and updated gate item 1 to record the 2026-12-21 `OQ-03` resolution (Option 1: `"name"`) | Matches actual backlog status and recorded maintainer decision (`PR-001`, `PR-005`) |
| `E-01`, `V-01`, `## Project conventions discovered`, `## Findings`, `## Proposed changes` | Cited non-existent `ScanResult`, left `_order_key` `QualifiedId` lookup, `sort_items_with_notices` `QualifiedId` cycle-string `TypeError`, self-edge colliding-ID guard, and `None`-safe tie-breaking unspecified | Replaced `ScanResult` with additive `PeerSummary` (proposed) / `FEDERATION_PEER_STATUSES` (proposed) in `attention_contract.py` and `FederatedScanResult` (proposed) / `scan_federation` (proposed) in `attention.py`, and specified `QualifiedId(project, id6)` lookup in `_order_key`, `f"{n.project}/{n.id6}"` cycle formatting in `sort_items_with_notices`, `target_key == item_key` self-edge check, and `(it.project or "", it.path, it.id)` tie-breaking | Eliminates non-existent symbol, `-o depth` zero-depth bug, and `TypeError` on cross-project cycles (`PR-001`, `PR-002`) |
| `E-02`, `V-02`, `## Proposed changes` | Left `scan()` return-signature preservation, `_scan_db_first` bypass, `(project, id6)`/`(project, path)` map keying, `local_drift` vs. `peer_drift` separation, non-failing `unavailable` status, and undeclared `--projects` handling implicit | Kept `scan()` returning `(items, drift)` unchanged, added `scan_federation` separating `local_drift` from `peer_drift`, keyed internal maps by `(project, id6)`/`(project, path)`, treated `unavailable` peers as non-failing under `--check`, and refused undeclared `--projects` names with exit 2 (D1) | Prevents caller regressions, D2 colliding-ID overwrites, and R6.3 `--check` leaks (`PR-002`, `PR-004`) |
| `E-03`, `V-03`, `E-04`, `V-04`, `E-05`, `V-05`, `## Proposed changes`, `## Required tests / validation` | Left `render_table` `Project` column, `--agent` `data` fields, full-surface `--public` redaction (including `reason`, `violations`, headers/footers), Mermaid `erDiagram`, and regression test suites unspecified | Specified `[<project>]` plain/markdown labels and leading `Project` column in `render_table`, JSON/`--agent` `"project"` and `"peers"` keyed by `"name"` (omitted in single-project mode), full-surface `--public` redaction via `agent_schema.redact_home_paths` + root scrubbing, Mermaid `erDiagram`, and `tests/test_attention.py`, `tests/test_attention_contract.py`, `tests/test_attention_output_safety.py` regression runs | Closes path-leak vectors under `--public`, satisfies Technical Writing Requirement 12(a), and pins single-project compatibility (`PR-003`, `PR-005`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguity remains. | None | None | strong |

### Step T

1. Yes. Adds four public CLI options (`--federation`, `--projects`, `--check-peers`, `--public`) on `aw next` / `attention` / `att` / `todo`, extends `attention.Item` and `attention.dependency_depths` to `QualifiedId(project, id6)`, adds `"project"` and `"peers"` (keyed by `"name"` per resolved `OQ-03`) to JSON and `--agent` payloads, and adds frozen federation peer contract types to `attention_contract.py`.
2. Yes. Implements `--public` absolute-path redaction across human, JSON, and `--agent` outputs (guarding local filesystem path privacy across `peers[].reason`, `items[]`, `violations[]`, and headers) and enforces read-only peer scanning (R4.6); touches none of the `quickpipe.excluded_paths` files.
3. Yes. Five execution items across three task groups touching core attention contract, scanner/renderers, CLI parser, and tests inside the seven-child Set `awfed` (feeding downstream Order 06 `71nib-dif59` and Order 07 `99boc-jij54`).
4. Yes. `scope_paths` is declared in `.aw/records/meta/46gay-suz87.jsonl` (4 concrete files, unchanged in Round 1).
5. Yes. Changing `attention.scan()`'s 2-tuple return type breaks callers across `cli.py` and tests; omitting `QualifiedId` handling in `_order_key` and `sort_items_with_notices` breaks `-o depth` or raises `TypeError` on cross-project cycles; keying internal maps by bare `id6`/`path` drops colliding items; and incomplete `--public` redaction leaks local paths.
- Selected tier: `complex` (all five questions are yes; full `R1` through `R7` checks applied).

AW-TIER: complex

### Step R1

- Checked: backlog `41gun-meg27` (`.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`, requirements R4.6, R6.1-R6.3, decisions D1, D2, D6, D8, D11, acceptance steps 5 and 10, scope limits), `agent_workflows/attention_contract.py` (`ORDER_KEYS` line 87, `CLASS_MAPS` line 330, `RULE_IDS` line 1043, output-safety helpers), `agent_workflows/attention.py` (`Item` line 113, `scan` line 2164, `dependency_depths` line 2731, `_order_key` line 2795, `sort_items_with_notices` line 2949, `render_json` line 4788, `render_table` line 6847, `render_board` line 7130, `run` line 8191, `_run_with_scan_once` line 8387), `agent_workflows/cli.py` (`p_attention` lines 7742-7995, `scan` callers lines 12750 and 15489), `tests/test_attention.py`, `tests/test_attention_contract.py`, `tests/test_attention_output_safety.py`, and Set `awfed` orchestrator `18pup-fuc99` plus siblings `43rup-tad23`, `70qiz-veg50`, `88nir-mam44`, `92zed-meq66`, `71nib-dif59`, and `99boc-jij54`.
- Pre-edit `aw check citations` reported 0 unresolved citations across 52 checked, and manual code audit caught non-existent `ScanResult` in `E-01` (`PR-001`) plus missing `_order_key` / `sort_items_with_notices` / `_run_with_scan_once` multi-project fixes (`PR-002`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` <-> `V-01`..`V-05`), `scope_paths` (4 concrete paths in `.aw/records/meta/46gay-suz87.jsonl`, within the 8-path `IPD-Z603` guideline), `item_dependencies: executed:92zed-meq66`, absence of hardcoded test counts or live-artifact counts, runtime-demonstration reachability of all `V-*` items, `## Deferred / out of scope` carrier subfields (`43rup-tad23`, `71nib-dif59`, `99boc-jij54`), `## Approval and execution gate` execution contract (updated item 1 for resolved `OQ-03`, scope fence without STOP directive, honesty rule, path-scoped `aw commit`, conditional runner/executor finalize ownership), absence of disguised human preconditions (`IPD-Q502`), and deterministic lint checkpoints.
- Lint: `aw ipd lint --phase author --agent` returned `outcome: clean`, exit 0, 0 errors, 0 warnings; `aw ipd lint --phase review-finalize --agent` after revisions returned `outcome: clean`, exit 0, 0 errors, 0 warnings.

### Step R3

- Checked (full form):
  - Privacy and local-path leak prevention: `--public` scrubs ALL absolute filesystem paths (reusing `agent_schema.redact_home_paths` plus scrubbing `repo_root` and peer roots) across `peers[].reason`, `items[]`, `violations[]`/`drift[]`, `--agent` diagnostics, and human board/table headers and footers, and never emits raw `peer_root` or candidate paths (`PR-003`).
  - Default-deny peer selection and read-only boundary: `--projects` refuses undeclared peer names with exit 2 (D1); `--check-peers` refuses exit 2 without `--federation` or `--projects`; peer inspection delegates exclusively to read-only `federation.resolve_peer` and `federation.inventory_peer_at_ref` with zero writes to peer repositories (R4.6).
- No unresolved security or privacy finding remains.

### Step R4

- Checked:
  - Correctness and data integrity: preserved `attention.scan()` 2-tuple return type via additive `scan_federation` -> `FederatedScanResult` (`PR-001`); fixed `_order_key` `QualifiedId` lookup, `sort_items_with_notices` `QualifiedId` cycle formatting, cross-project colliding-ID self-edge check, and `(project, id6)`/`(project, path)` internal map keying (`PR-002`); separated `local_drift` from `peer_drift` for R6.3 `--check-peers` while keeping `unavailable` peers non-failing (`PR-004`).
  - Architecture and operability: reuses `federation.QualifiedId`, `federation.resolve_peer`, `federation.inventory_peer_at_ref` (Order 01 `43rup-tad23`), `ipd_schema.item_dependency_cycles` (Order 03 `88nir-mam44`), `attention_contract.class_of`, and `agent_schema.redact_home_paths`.
  - Anti-regression and domain invariants: non-federated `aw attention` omits `"project"`, `"peers"`, and the `Project` table column so single-project human, JSON, and `--agent` outputs remain byte-identical; `Item.project` is trailing and defaults to `None`; single-project `dependency_depths` keeps bare `str` keys.
  - Testing and verification: P16-compliant behavioral tests in `tests/test_federation_attention.py` plus regression suites `tests/test_attention.py`, `tests/test_attention_contract.py`, `tests/test_attention_output_safety.py`, and `python3 -m mypy agent_workflows`.
  - KISS, right-sizing, and spec/doc sync: five cohesive E-items across 4 work `scope_paths`; user docs, shell completions, and normative federation specification are properly carried by Order 07 (`99boc-jij54`).

### Step R5

- Checked: evaluated through all eight personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`:
  1. **QA / QC**: caught non-existent `ScanResult` (`PR-001`), `_order_key` / `sort_items_with_notices` `QualifiedId` lookup and `TypeError` bugs (`PR-002`), colliding `(project, id6)`/`(project, path)` map overwrites (`PR-002`), and `--public` path-leak surfaces (`PR-003`).
  2. **Testing & regression**: added coverage for plain/table/JSON/`--agent` federated output, `id6` and relative-path collisions, cross-project cycle notice formatting, undeclared `--projects` exit-2 refusal, `--check-peers` without federation exit-2 refusal, full `--public` redaction, and three existing attention regression suites (`PR-005`).
  3. **UI / UX**: clear `[<project>]` tags in plain/markdown mode, automatic leading `Project` column in `render_table` (omitted in single-project mode), and visible unavailable-peers header line.
  4. **Architect**: clean separation of frozen `PeerSummary` contract in stdlib-only `attention_contract.py` from `scan_federation` in `attention.py`, keeping `scan()` callers untouched.
  5. **Software engineer**: exact `FederatedScanResult`, `PeerSummary` (`"name"` key per resolved `OQ-03`), `local_drift`/`peer_drift` split, and `_order_key` lookup rules eliminate guesswork during implementation.
  6. **Power user**: `--projects alpha,beta` implicitly enables federation mode and works across all `p_attention` aliases (`next`, `attention`, `att`, `todo`), with `-o depth` ordering cross-repo chains accurately.
  7. **Novice**: added Mermaid `erDiagram` alongside the updated `flowchart TD` and updated stale `## Goal` and gate `OQ-03` prose (`PR-001`, `PR-005`).
  8. **Stakeholder**: faithfully delivers `41gun-meg27` R6.1-R6.3, R4.6, D1, D2, D6, D8, D11, and the 2026-12-21 maintainer resolution of `OQ-03`.

### Step R6

- Checked: evaluated size, conceptual density, and scope (5 E-items across 3 task groups and 4 work `scope_paths`, well within the 8-path `IPD-Z603` guideline). `46gay-suz87` is already Order 05 of the 7-child Set `awfed` and cleanly scopes the multi-project `aw attention` feature into one cohesive child plan.
- Split-Recommended: no

### Step R7

- Checked: Set `awfed` orchestrator `18pup-fuc99` (Order 00), reviewed predecessors `43rup-tad23` (Order 01), `70qiz-veg50` (Order 02), `88nir-mam44` (Order 03), and `92zed-meq66` (Order 04), and downstream siblings `71nib-dif59` (Order 06) and `99boc-jij54` (Order 07).
- Cross-plan alignment:
  - Consumes `federation.QualifiedId`, `federation.resolve_peer`, and `federation.inventory_peer_at_ref` (`PeerArtifact` with `item_dependencies`, `priority`, `plan_role`, `status`, `rel_path` from Order 01 `43rup-tad23`) and `QualifiedId`-aware `ipd_schema.item_dependency_cycles` (Order 03 `88nir-mam44`), sequencing cleanly via `item_dependencies: executed:92zed-meq66`.
  - Delivers `--federation`, `--projects`, `--check-peers`, `--public`, `"project"` on JSON/agent items, and `"peers"` keyed by `"name"` (resolved `OQ-03`) ahead of Order 06 (`71nib-dif59`, depending on `executed:92zed-meq66, executed:46gay-suz87`) and Order 07 (`99boc-jij54`, documenting and testing acceptance steps 5 and 10).

### Step S5

- Checked: `OQ-03` (`Blocking: no`, `Status: resolved`, `Owner: maintainer`, resolved 2026-12-21 by the user via `/askme` as Option 1: `"name"`), all five findings raised in Round 1 (`PR-001`..`PR-005`), and whether any decision requires human input.
- All five findings have `Overall: Low` remediation risk and were fixed in place from verified repository evidence, approved backlog `41gun-meg27` decisions, and the 2026-12-21 `OQ-03` resolution. Zero findings remain `OPEN` or `DEFERRED`, zero `Reversible: no` reviewer decisions exist, and zero human questions are required (`questions: []` in the outcome JSON).

### Step S6

- Checked: Pass 1 added or removed zero `E-*` or `V-*` items, changed zero `scope_paths` or `item_dependencies`, introduced zero new findings or ambiguities, and passed `aw ipd lint --phase review-finalize --agent` cleanly. No Pass 2 is required.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Non-existent `ScanResult` citation, `scan()` return-type preservation, and stale `OQ-03` gate text (R1/R4) | `.aw/records/plans/pending/20261211-awfed-05-46gay-suz87-add-multi-project-aw-attention-federation-mode-with-qualifie.ipd.md` `E-01`, `E-02`, `## Open questions` (`OQ-03`), `## Approval and execution gate`; `agent_workflows/attention.py::scan:2164`; `agent_workflows/cli.py:12750,15489` | Neither `attention.py` nor `attention_contract.py` defines `ScanResult` (`scan()` returns `Tuple[List[Item], List[core.Drift]]` consumed across `cli.py` and tests). Additionally, `OQ-03` was resolved on 2026-12-21 (Option 1: `"name"`), yet `## Approval and execution gate` item 1 still asked for confirmation and `E-02` deferred key naming to `OQ-03`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `ScanResult` with additive `PeerSummary` (proposed) / `FEDERATION_PEER_STATUSES` (proposed) in `attention_contract.py` and `FederatedScanResult` (proposed) / `scan_federation` (proposed) in `attention.py` (leaving `scan()` unchanged), standardized `"name"` per resolved `OQ-03`, and updated gate item 1. |
| PR-002 | BLOCKER | IN-SCOPE | `_order_key` depth lookup, `sort_items_with_notices` `QualifiedId` cycle `TypeError`, colliding-ID self-edge guard, and `_run_with_scan_once` bare-key overwrites (R4) | `agent_workflows/attention.py::dependency_depths:2731-2793`, `_order_key:2842-2845`, `sort_items_with_notices:2989-3055`, `_run_with_scan_once:8520,8600,9246,9296` | `_order_key` looks up bare `it.id` in `depths` (returning 0 for every item when `dependency_depths` returns `Dict[QualifiedId, int]`), `sort_items_with_notices` runs `" -> ".join(cyc)` (raising `TypeError` on `QualifiedId` nodes), comparing bare `edge.id6 == it.id` wrongly drops cross-project edges between colliding IDs, and `_run_with_scan_once` keys `all_items_by_id`, `blocker_keys`, and `review_contexts` by bare `id`/`path` (losing colliding items across projects) and runs single-repo `_scan_db_first`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `E-02`, `V-01`, and `V-02` to look up `QualifiedId(it.project, it.id)` in `_order_key`, format `QualifiedId` cycle nodes as `f"{n.project}/{n.id6}"`, guard self-edges with `target_key == item_key`, include `it.project or ""` in tie-breaking, bypass single-repo `_scan_db_first` in federated mode, and key internal maps by `(it.project, it.id)` / `(it.project, it.path)`. |
| PR-003 | HIGH | IN-SCOPE | Incomplete `--public` absolute-path redaction surface and missing `render_table` / `--agent` federated schema details (R3/R4) | `agent_workflows/attention.py::render_json:4788-4895`, `render_table:6847-7125`, `render_board:7130-7330`, `_run_with_scan_once:9070-9215` | `E-03` did not specify full-surface `--public` path scrubbing across `peers[].reason`, `items[]`, `violations[]`/`drift[]`, `--agent` diagnostics, and human headers/footers, nor did it specify the `render_table` `Project` column, `--agent` `data` fields, or omitting `"project"`/`"peers"` in non-federated JSON/agent output to stay byte-identical. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-03`, `V-03`, and `## Proposed changes` to require full-surface `--public` scrubbing via `agent_schema.redact_home_paths` + root scrubbing across all formats, specify `[<project>]` / `Project` column and JSON/`--agent` `"project"` + `"peers"` (keyed by `"name"`), and omit those fields in single-project mode. |
| PR-004 | HIGH | IN-SCOPE | Unspecified `local_drift` vs. `peer_drift` separation, non-failing `unavailable` status under `--check`, and undeclared `--projects` peer validation (R1/R4) | `agent_workflows/attention.py::render_json:4820`, `_run_with_scan_once:9073,9646`; `.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md` R3.3, R6.1, R6.3, D1 | `E-02`/`E-04` did not specify separating `local_drift` from `peer_drift` (so JSON `valid` and `--check` exit code stay governed by `local_drift` unless `--check-peers` is set), keeping `unavailable` peers non-failing under `--check`, handling `--federation` with no declared peers, or refusing undeclared peer names in `--projects` with exit 2 (D1). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, `E-04`, `V-02`, and `V-04` to keep `local_drift` separate from `peer_drift`, treat `unavailable` peers as non-failing under `--check`, handle zero declared peers cleanly, and fail exit 2 on undeclared `--projects` peer names or `--check-peers` without federation mode. |
| PR-005 | MEDIUM | IN-SCOPE | Stale backlog status in `## Goal`, missing Mermaid `erDiagram`, and missing attention regression suites in `## Required tests / validation` (P/R4) | `.aw/records/plans/pending/20261211-awfed-05-46gay-suz87-add-multi-project-aw-attention-federation-mode-with-qualifie.ipd.md` `## Goal`, `## Proposed changes`, `## Required tests / validation`; `.aw/records/backlog/graduated/20261101-awfed-01-41gun-meg27-federate-projects-across-repos.backlog.md`; `tests/test_attention_contract.py`; `tests/test_attention_output_safety.py` | `## Goal` called graduated backlog `41gun-meg27` "open"; `## Proposed changes` had no `erDiagram` (Technical Writing Requirement 12(a)); and `## Required tests / validation` omitted `tests/test_attention_contract.py` and `tests/test_attention_output_safety.py`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to "backlog item `41gun-meg27`", added Mermaid `erDiagram` in `## Proposed changes`, and added `tests/test_attention.py`, `tests/test_attention_contract.py`, and `tests/test_attention_output_safety.py` to `E-05`, `V-05`, and `## Required tests / validation`. |
