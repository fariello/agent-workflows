---
subject: 28reh-guc14
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/28reh-guc14.jsonl; use aw show 28reh-guc14; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 28reh-guc14

## Round 1

This review ran in an isolated review-sweep lane worktree (`review-sweep-run-20261121T064614Z-2150223`). The target plan `.aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md` was committed and clean, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`0` errors, `0` warnings, `2` non-blocking `IPD-C802` info advisories on template prose). Inspection of backlog item `76wuk-xij49`, commit `5ca9a65a2` (2026-11-20), `agent_workflows/artifact_meta.py` (`legacy_context` plus all 13 `ctx.logical_roots["state"]` entry points including `resolve_mirror_at` and `read_path_at`), `agent_workflows/meta_cli.py` (`meta_context`), `agent_workflows/project_context.py` (`resolve_project_context`, `_stored_physical_classes`, `project_records_dir`), `agent_workflows/project_schema.py` (`ProjectContext`, `Provenance`), `agent_workflows/ipd_lint.py` (`_meta_context_and_state_map`), `tests/test_records_root_accessor.py`, and `tests/test_artifact_meta_shapes.py` surfaced three `HIGH`, one `MEDIUM`, and one `LOW` finding (`PR-001..PR-005`), all fixed in place. Pass 2 re-checked `Concern`, `Scope`, `Goal`, `E-01..E-04`, `Step 0`, `Findings`, `Proposed changes`, the Mermaid flowchart, `Required tests / validation`, `Open questions`, `V-01..V-04`, and `Approval and execution gate` for full internal consistency.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Concern`, `Scope`, `Goal`, `E-01`, `Findings`, `Proposed changes`, `V-01` | Described pre-`5ca9a65a2` `legacy_context` as failing `test_home_records_reproduction_backlog` and proposed leaving `companion` on `<target>/.aw/state` | Updated premise for post-`5ca9a65a2` HEAD, resolved `resolve_project_context` first so explicit `local.json` `state_root` overrides work on external roots, and preserved `<companion>/state` clean-target routing for `companion` records (`D-1`) | PR-001, `steps/r1-references.md`, `steps/r4-engineering.md` |
| `Scope`, `E-01`, `F-04`, `Proposed changes`, `V-01` | Listed only 11 `artifact_meta.py` state-root entry points and subscripted `provenance["records_backend"]["source"]` directly | Added the 2 missed entry points (`resolve_mirror_at`, `read_path_at`, covering all 13 sites) and used defensive dict/attribute `Provenance` source access | PR-002, `steps/r1-references.md`, `steps/r4-engineering.md` |
| `Approval and execution gate` | Omitted resolved-OQ precondition, `--scope-reason`/`--scope-ack` scope fence, shared-checkout safety, explicit hand-`git mv` prohibition, no-code-pinning-tests rule, and explicit conditional runner/standalone finalize ownership | Rewrote `Approval and execution gate` with all required execution-contract clauses and conditional runner/standalone `aw ipd finalize 28reh-guc14` ownership | PR-003, `steps/r2-executability.md`, `steps/s7-finalize.md` |
| `E-03`, `E-04`, `Required tests / validation`, `V-03`, `V-04` | Omitted direct `ProjectContext` `artifact_meta.query` test, `aw index rebuild` clean-target test, `companion` parity + `local.json` `state_root` test, `tests/test_artifact_meta_shapes.py`, `aw sanitize --agent`, and zero-source-inspection check | Added all missing behavioral test cases, zero-source-inspection constraint (`rg` check), `tests/test_artifact_meta_shapes.py`, and `aw sanitize --agent` | PR-004, `steps/r4-engineering.md` |
| `E-04`, `F-05`, `Scope`, `Goal`, `Proposed changes` | Left `E-NEW` template line, authoring-time count in `F-05`, unqualified symbol citations, and pre-revision Mermaid diagram | Removed `E-NEW` line, clarified `F-05` as authoring-time context, qualified citations to `path::Symbol`, and synchronized the Mermaid flowchart with `E-01` | PR-005, `steps/p-proofread.md` Section 11.1, technical writing standard Requirement 12(d)/(e) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

1. No; internal `artifact_meta` / `meta_cli` state-root routing fix keeping `agent_workflows/project_context.py::resolve_project_context` and `spec 20260810-22moq-row81-01` Section 5 unchanged without altering any CLI option, output format, or file format.
2. No; touches only metadata state/lock/cache path resolution in `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, and `tests/test_records_root_accessor.py`, with no private-data sanitizer, commit helper, worktree isolation, merge-to-main, or sandbox code.
3. No; small and focused (`4` E-items in `1` task group across `2` production files and `1` test file).
4. Yes; `- Scope-Paths:` explicitly lists `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `tests/test_records_root_accessor.py`, and this IPD.
5. Yes; `artifact_meta.legacy_context` and `_meta_state_root` govern lock and SQLite cache placement for every metadata reader and writer across all backends (`home`, `companion`, `repository`, `repository-untracked`, `clean-delta`, and unconfigured), so a wrong redirect could split locks from `index.db`, drop `local.json` `state_root` overrides, or regress clean-target isolation.

AW-TIER: standard

### Step R1

- Checked: backlog `.aw/records/backlog/graduated/20261117-lock2awhome-01-76wuk-xij49-backlog-new-home-records-target-state-lock.backlog.md`, commit `5ca9a65a2`, `agent_workflows/artifact_meta.py` (`legacy_context` and all 13 `ctx.logical_roots["state"]` call sites), `agent_workflows/meta_cli.py` (`meta_context`), `agent_workflows/project_context.py` (`resolve_project_context`, `_stored_physical_classes`, `project_records_dir`), `agent_workflows/project_schema.py` (`ProjectContext`, `Provenance`), `agent_workflows/ipd_lint.py` (`_meta_context_and_state_map`), `tests/test_records_root_accessor.py`, and `tests/test_artifact_meta_shapes.py`.
- Found that commit `5ca9a65a2` (2026-11-20) had already modified `legacy_context` for external records roots (making `F-01`/`F-02` stale and introducing a `local.json` `state_root` bypass and `companion` preservation requirement, `PR-001`), and that two new `artifact_meta.py` functions (`resolve_mirror_at`, `read_path_at`) also read `ctx.logical_roots["state"]` (`PR-002`). All fixed in place.

### Step R2

- Checked: `E-*`/`V-*` bijection (`4/4`: `E-01..E-04` <-> `V-01..V-04`, `- Highest E allocated: 04`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04`), `- Scope-Paths:` completeness, `- Item-Dependencies: none`, runtime reachability of `V-01..V-04` (all demand git diffs, Python/pytest outputs, `rg`, or `aw` CLI outputs, reachable by construction), and `Approval and execution gate`.
- Found non-conforming execution contract in `Approval and execution gate` (`PR-003`) and leftover `E-NEW` template text (`PR-005`). Both fixed in place.

### Step R3

- Checked: security and privacy lens (`steps/r3-security.md` full form). Routing `artifact_meta` locks, journals, and `index.db` under `<AW_HOME>/projects/<project_id>/state` (for `home`) and `<companion>/state` (for `companion`) prevents leaking private metadata identifiers (`meta-<id6>.lock`, `index.db`) into a clean public target repository working tree, while respecting explicit `local.json` `state_root` overrides preserves operator-configured trust boundaries. No secrets, outbound calls, or privileged bypasses are introduced.

### Step R4

- Checked: correctness and data integrity (`PR-001` honors `local.json` `state_root` first and preserves `5ca9a65a2`'s clean-target routing for `companion`; `PR-002` closes all 13 `artifact_meta.py` `logical_roots["state"]` sites including `resolve_mirror_at` and `read_path_at`), anti-regression and testing (`PR-004` adds direct `ProjectContext` `artifact_meta.query`, `aw index rebuild`, `companion` + `local.json` `state_root` parity, zero-source-inspection check, `tests/test_artifact_meta_shapes.py`, and `aw sanitize --agent`), right-sizing (`4` E-items, `4` Scope-Paths, cohesive single bugfix), and `## Spec / documentation sync` (`None` verified truthful against `spec 45xew-rij49` Section 4.5 and `spec 20260810-22moq-row81-01` Section 5).

### Step S5

- Checked: `## Open questions` (`OQ-01` and `OQ-02`, both `Blocking: no`, `Status: resolved`, `Owner: plan author`, verified against `agent_workflows/project_context.py::resolve_project_context:2190-2216`). Every finding (`PR-001..PR-005`) has `Overall:Low` Remediation Risk and is settled by repository evidence. Recorded `D-1` (`Reversible: yes`) in `### Decisions`. Zero blocking or human-owned questions remain.

### Pass 2

- Re-checked the complete revised plan across `Concern`, `Scope`, `Goal`, `E-01..E-04`, `Step 0`, `Findings`, `Proposed changes`, Mermaid flowchart, `Deferred / out of scope`, `Scope check`, `Required tests / validation`, `Spec / documentation sync`, `Open questions`, `V-01..V-04`, and `Approval and execution gate`.
- Verified `4/4` E/V bijection, `- Highest E allocated: 04`, zero unresolved questions, and clean `aw ipd lint --phase review-finalize --agent` disposition.
- `AW-REVIEW: DONE`

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R1 / R4 / Post-`5ca9a65a2` premise, `local.json` `state_root`, and `companion` preservation | .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md:5-6,38-41,74-76,91-93; agent_workflows/artifact_meta.py::legacy_context:6028-6060 | Commit `5ca9a65a2` (2026-11-20) added `if not records_res.is_relative_to(root): state = records_res.parent / "state"` to `legacy_context`, so `F-01`/`F-02` are stale at HEAD, `5ca9a65a2`'s shortcut silently ignores explicit `local.json` `state_root` overrides on external records roots, and reverting `companion` back to `<target>/.aw/state` as `28reh-guc14` originally wrote would regress `5ca9a65a2`'s clean-target protection for `companion` repos. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Concern`, `Scope`, `Goal`, `E-01`, `Findings` (`F-01`, `F-02`), `Proposed changes` (and Mermaid flowchart), and `V-01` to resolve `resolve_project_context` first (honoring explicit `local.json` `state_root`), redirect default `<repo>/.aw/state` to `<AW_HOME>/projects/<project_id>/state` for stored `home`, and preserve `<companion>/state` for external `companion` records (`D-1`). Recommendation strength: very strong. |
| PR-002 | HIGH | UNDER-SCOPE | R1 / R4 / Missing `artifact_meta.py` state-root sites | .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md:38,77,82; agent_workflows/artifact_meta.py::resolve_mirror_at:5381; agent_workflows/artifact_meta.py::read_path_at:5517 | `E-01` and `F-04` listed 11 `artifact_meta.py` state-root entry points and missed `resolve_mirror_at` and `read_path_at` (all 13 `ctx.logical_roots["state"]` call sites), and subscripted `provenance["records_backend"]["source"]` without guarding `Provenance` objects. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `resolve_mirror_at` and `read_path_at` to `Scope`, `E-01`, `F-04`, `Proposed changes`, and `V-01`, and used defensive dict/attribute `Provenance` source extraction. Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R2 / S7 / Approval and execution gate | .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md:162-167; .aw/system/workflows/plan-review/steps/r2-executability.md:57-60; .aw/system/workflows/plan-review/steps/s7-finalize.md:31-46 | `Approval and execution gate` omitted the resolved-blocking-open-questions precondition, `--scope-reason`/`--scope-ack` scope-fence variance rule, shared-checkout safety, explicit prohibition on hand-`git mv` to `executed/`, no-code-pinning-tests rule, and explicit conditional runner-versus-standalone `aw ipd finalize 28reh-guc14` ownership. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `Approval and execution gate` with all required execution-contract clauses and conditional runner/standalone finalize ownership. Recommendation strength: very strong. |
| PR-004 | MEDIUM | UNDER-SCOPE | R4 / Behavioral testing and verification coverage | .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md:48-56,152-160; tests/test_artifact_meta_shapes.py:166-180; agent_workflows/ipd_lint.py::_meta_context_and_state_map:600 | `E-03` did not test direct `ProjectContext` `artifact_meta.query` clean-target routing, `aw index rebuild --dir <target>` on `home_records_env`, or `companion` default + `local.json` `state_root` parity, and omitted the no-code-pinning check; `E-04` omitted `tests/test_artifact_meta_shapes.py` and `aw sanitize --agent`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Expanded `E-03`/`V-03` with direct `ProjectContext` `artifact_meta.query`, `aw index rebuild`, `companion` parity, and zero-source-inspection verification, and added `tests/test_artifact_meta_shapes.py` and `aw sanitize --agent` to `E-04`/`V-04`. Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Proofreading / R1 / Technical writing standard | .aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md:6,58,78,80-96 | Plan contained a leftover `E-NEW` template instruction, unqualified symbol references, stale authoring-time test count in `F-05`, and a Mermaid flowchart needing alignment with the refined `E-01` logic. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Removed the `E-NEW` template line, qualified citations to `path::Symbol`, reframed `F-05` as authoring-time context, and synchronized the Mermaid diagram with `E-01`. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-1 | How should `artifact_meta.legacy_context` and `artifact_meta._meta_state_root` handle `companion` external records roots and explicit `local.json` `state_root` overrides post-`5ca9a65a2`? | Resolve `project_context` first so any explicit `local.json` `state_root` override (`state != repo_root/.aw/state`) is honored on all backends, then redirect default tracked `<repo>/.aw/state` to `<AW_HOME>/projects/<project_id>/state` for stored `home` and preserve `<companion>/state` (`records_res.parent / "state"`) for external `companion` records across `legacy_context`, `meta_context`, and all 13 `artifact_meta` entry points. | Restrict the override to `home` only and revert `companion` back to `<target>/.aw/state` (rejected: regresses commit `5ca9a65a2`'s clean-target protection for `companion` repositories), or keep `5ca9a65a2`'s `if not records_res.is_relative_to(root)` shortcut untouched (rejected: ignores explicit `local.json` `state_root` overrides and leaves `meta_cli.meta_context` and all 13 direct `ProjectContext` `artifact_meta` sites broken). | `agent_workflows/artifact_meta.py::legacy_context:6028-6060` (commit `5ca9a65a2`), `agent_workflows/project_context.py::resolve_project_context:2190-2216`, `agent_workflows/meta_cli.py::meta_context:72-93` | yes |


## Round 2

This re-review ran non-interactively in an isolated review-sweep lane worktree (run `run-20261204T173847Z-3288032`, HEAD `0766e8779`) after `28reh-guc14` was demoted from `approved` to `to-review` (`stale-review`) following the `metadata_schema: 2` cutover (`aw migrate metadata`, `2026-12-03T23:51:24Z`). The target plan `.aw/records/plans/pending/20261119-lock2awhome-01-28reh-guc14-route-artifact-meta-state-and-lock-paths-to-aw-home-when-rec.ipd.md` was committed and unmodified, so the pre-review snapshot commit was skipped unchanged. Before edits, `aw ipd lint --phase author --agent` returned `clean` (`0` errors, `0` warnings, `3` info advisories: `IPD-Z603` on `E-04` and two `IPD-C802` em dashes on line 144). After revisions, `aw ipd lint --phase review-finalize --agent` returned `clean` with `0` findings.

Inspection of `agent_workflows/artifact_meta.py` (commits `c8a130148` 2026-11-24, `25d2b8ea0` 2026-11-25, `5079765c0` 2026-12-03, `03a1835f7`, `1021c523`, `fbc074c8a`, `3ff285dbf`, `ce1d41186`), `agent_workflows/meta_cli.py`, `agent_workflows/project_context.py`, `agent_workflows/ipd_lint.py`, and `tests/test_records_root_accessor.py` surfaced four material findings (`PR-006` BLOCKER, `PR-007` HIGH, `PR-008` HIGH, `PR-009` MEDIUM), all fixed in place.

`AW-TIER: standard`
`AW-REVIEW: DONE`

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `Concern`, `Scope`, `Goal`, `E-01`, `F-01`, `F-02`, `Proposed changes`, Mermaid flowchart, `E-03`, `V-01`, `V-02`, `V-03` | Proposed redirecting `companion` records to `<companion>/state` (pre-`c8a130148`/`25d2b8ea0`) and used two helpers (`_meta_state_root` + `_external_records_state_override`) without mentioning `_SCAN_ONCE_LEGACY_CTX` or `_resolved_records_dir` | Aligned with commits `c8a130148` and `25d2b8ea0`: keep `companion` on its resolved state root (never writing untracked `state/` inside a companion git repo), unify through single helper `_meta_state_root(ctx)` preserving `_SCAN_ONCE_LEGACY_CTX` and `_resolved_records_dir`, and preserve explicit `local.json` `state_root` overrides both outside and inside `<target>` (`D-2`) | PR-006 |
| `Concern`, `Scope`, `E-01`, `F-03`, `F-04`, `Proposed changes`, `V-01` | Listed 13 `artifact_meta.py` state-root call sites including deleted `write_legacy` | Updated to all 19 current state-root call sites (`read`, `history`, `last_history_batch`, `resolve`, `query`, `query_lineage`, `body_metrics_batch`, `query_research_citations`, `_open_existing_staleness_db`, `query_review_files`, `query_review_file_paths`, `query_unindexed_record_files`, `review_rows`, `resolve_mirror_at`, `read_path_at`, `read_at`, `append`, `create`, `repair`) and removed `write_legacy` | PR-007 |
| `E-04`, `Step 0`, `Proposed changes`, `Required tests / validation`, `V-04` | Named deleted `tests/test_artifact_meta_legacy_writer.py` and listed 9 test files in `E-04` (`IPD-Z603`) | Replaced with surviving `tests/test_artifact_meta_write.py` and `tests/test_artifact_meta_body_cache.py` across 8 focused test modules (clearing `IPD-Z603`; bare `python3 -m pytest` covers the rest of the core suite) | PR-008 |
| `E-04`, `Proposed changes`, `Required tests / validation`, `V-04`, `Validation-state rule`, `Approval and execution gate` | Ran `aw ipd lint --phase pre-transition 28reh-guc14` inside `E-04`/`V-04` (self-gate deadlock); cited legacy metadata-v1 bullets (`- Status:`, `- Scope-Paths:`, `- Blocks-Release:`, `- From-Backlog:`); omitted standalone `aw ipd begin`; carried two em dashes (`IPD-C802`) | Moved pre-transition lint out of `E-04`/`V-04` into the post-gate lifecycle clause, updated gate to metadata-v2 field citations (`aw show 28reh-guc14`) and standalone `aw ipd begin` + `aw ipd finalize`, and replaced the two em dashes with parentheses | PR-009 |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | - | None remaining after revision. | - | - | - |

### Step T

1. No: internal `artifact_meta` / `meta_cli` state-root routing fix keeping `agent_workflows/project_context.py::resolve_project_context` and `spec 20260810-22moq-row81-01` Section 5 unchanged without altering any CLI option, output format, or file format.
2. No: touches only metadata state/lock/cache path resolution in `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, and `tests/test_records_root_accessor.py`, with no private-data sanitizer, commit helper, worktree isolation, merge-to-main, or sandbox code.
3. No: 4 execution items (`E-01`..`E-04`) in 1 task group across 2 production files and 1 test file.
4. Yes: `scope_paths` in `.aw/records/meta/28reh-guc14.jsonl` (inspected with `aw show 28reh-guc14`) lists `agent_workflows/artifact_meta.py`, `agent_workflows/meta_cli.py`, `tests/test_records_root_accessor.py`, and this IPD.
5. Yes: `artifact_meta.legacy_context` and `_meta_state_root` govern lock, journal, and SQLite cache (`index.db`) placement across all 19 `artifact_meta` call sites and all backends (`home`, `companion`, `repository`, `repository-untracked`, `clean-delta`, and unconfigured); a wrong redirect would pollute companion git repositories, split locks from `index.db`, drop `local.json` `state_root` overrides, or pollute clean target working trees.

Tier: standard.

### Step R1

- Checked: backlog `76wuk-xij49` (`.aw/records/backlog/graduated/20261117-lock2awhome-01-76wuk-xij49-backlog-new-home-records-target-state-lock.backlog.md`), commits `5ca9a65a2`, `c8a130148`, `25d2b8ea0`, and `5079765c0`, `agent_workflows/artifact_meta.py` (`legacy_context` and every `logical_roots["state"]` site via AST scan), `agent_workflows/meta_cli.py` (`MetaContext`, `meta_context`), `agent_workflows/project_context.py` (`resolve_project_context`, live check on `companion` tracked/clean-delta and `home` tracked with in-target `local.json` `state_root`), `agent_workflows/ipd_lint.py` (`_meta_context_and_state_map`), cited writer symbols (`backlog.run_new`, `backlog.run_note`, `specs.run_new`, `prompts.run_new`, `research_cmd._research_legacy_context`, `set_records._records_legacy_context`), specs `22moq-row81` Section 5 and `45xew-rij49` Section 4.5, and all cited test files.
- Found three major drift defects since Round 1: `legacy_context` now deliberately preserves the resolved state root for `companion` repos (`c8a130148`/`25d2b8ea0`) and uses `_SCAN_ONCE_LEGACY_CTX` + `_resolved_records_dir` (`PR-006`); `artifact_meta.py` now has 19 state-root sites instead of 13 and deleted `write_legacy` (`PR-007`); and `tests/test_artifact_meta_legacy_writer.py` was deleted in `5079765c0` (`PR-008`). All fixed in place.
- Confirmed live that on a stored `records_backend: "home"` (`delivery_mode: "tracked"`) repository at HEAD `0766e8779`, `artifact_meta.legacy_context` returns `<AW_HOME>/projects/<id>/state` while `meta_cli.meta_context` and `project_context.resolve_project_context` still return `<target>/.aw/state`, and that an explicit in-target `local.json` `state_root` is currently overridden by `25d2b8ea0`'s `cand_state_res.is_relative_to(root)` check.

### Step R2

- Checked: `E-*`/`V-*` bijection (`4/4`: `E-01`..`E-04` <-> `V-01`..`V-04`, `highest_e_allocated: 04`), dependency chain (`E-01 -> E-02 -> E-03 -> E-04`), `scope_paths` completeness, `item_dependencies: []`, reachability of `V-01`..`V-04`, and `Approval and execution gate`.
- Found that `E-04`/`V-04` still required `aw ipd lint --phase pre-transition 28reh-guc14` inside the item it gates (deadlocking while `E-04`/`V-04` are `pending`), and that `Approval and execution gate` still cited removed metadata-v1 bullets (`- Status:`, `- Scope-Paths:`, `- Blocks-Release:`, `- From-Backlog:`) and omitted standalone `aw ipd begin` (`PR-009`). Fixed in place.

### Step R3

- Checked: security and privacy lens (`steps/r3-security.md` full form). Routing `artifact_meta` locks, journals, and `index.db` under `<AW_HOME>/projects/<project_id>/state` for stored `records_backend: "home"` prevents leaking private metadata identifiers (`meta-<id6>.lock`, `index.db`) into a clean public target repository working tree, keeping `companion` on its resolved state root prevents leaking untracked `state/` into companion git repositories, and honoring explicit `local.json` `state_root` bindings (outside or inside `<target>`) preserves operator-configured trust boundaries. No secrets, outbound calls, or privileged bypasses are introduced.

### Step R4

- Checked: correctness and data integrity (`PR-006` prevents a companion-repo git pollution regression against `c8a130148`/`25d2b8ea0`, preserves `_SCAN_ONCE_LEGACY_CTX` caching and `_resolved_records_dir`, and simplifies to a single shared `_meta_state_root(ctx)` helper per KISS; `PR-007` closes all 19 current `artifact_meta.py` state-root sites so SQLite queries and writers never split across `<target>/.aw/state` and `AW_HOME`), testing and verification (`PR-008` replaces deleted `test_artifact_meta_legacy_writer.py` with `test_artifact_meta_write.py` + `test_artifact_meta_body_cache.py` and clears `IPD-Z603`), right-sizing (`4` E-items, `4` `scope_paths`, cohesive single bugfix), and `## Spec / documentation sync` (`None`, verified against `spec 45xew-rij49` Section 4.5 and `spec 20260810-22moq-row81-01` Section 5).

### Step S5

- Checked: `OQ-01` and `OQ-02` remain `Blocking: no`, `Status: resolved`, `Owner: plan author`, backed by repository evidence. All deferred items carry `- Carrier-Declined:` or `- Carrier-Evidence:`. Recorded `D-2` (`Reversible: yes`) in `### Decisions`. Zero blocking or human-owned questions remain.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-006 | BLOCKER | IN-SCOPE | R1 / R4 / Anti-regression on `companion` state (`c8a130148`, `25d2b8ea0`), `local.json` `state_root`, and `LegacyContext` caching | `agent_workflows/artifact_meta.py::legacy_context:7783-7830` (commits `c8a130148`, `25d2b8ea0`, `03a1835f7`, `ce1d41186`); `28reh-guc14` `Concern`, `Scope`, `Goal`, `E-01`, `E-03`, `F-01`, `F-02`, `Proposed changes`, `V-01`, `V-02`, `V-03` | Commits `c8a130148` and `25d2b8ea0` deliberately stopped returning `<companion>/state` for `companion` repos so untracked `state/` is never created inside a companion git repo, and perf commits added `_SCAN_ONCE_LEGACY_CTX` caching and `_resolved_records_dir` on `LegacyContext`. Executing `28reh-guc14` as written would regress `c8a130148`/`25d2b8ea0` on companion repos and risk dropping the scan cache; meanwhile `25d2b8ea0`'s `cand_state_res.is_relative_to(root)` still overrides custom in-target `local.json` `state_root` paths. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `Concern`, `Scope`, `Goal`, `E-01`, `E-03`, `F-01`, `F-02`, `Proposed changes`, Mermaid flowchart, and `V-01`..`V-03` to unify on one helper `_meta_state_root(ctx)`, keep `companion` on its resolved state root, preserve `_SCAN_ONCE_LEGACY_CTX` and `_resolved_records_dir`, and redirect only default `<target>/.aw/state` for stored `home` so both external and in-target `local.json` `state_root` overrides are honored (`D-2`). Recommendation strength: very strong. |
| PR-007 | HIGH | UNDER-SCOPE | R1 / R4 / Missing 7 new `artifact_meta.py` state-root sites and deleted `write_legacy` | `agent_workflows/artifact_meta.py` (`last_history_batch:5947`, `body_metrics_batch:6592`, `query_research_citations:6655`, `_open_existing_staleness_db:6718`, `query_review_files:6880`, `query_review_file_paths:6932`, `query_unindexed_record_files:6978`, plus 12 surviving sites; `write_legacy` deleted in `5079765c0`) | `E-01`, `Scope`, `F-04`, `Proposed changes`, and `V-01` listed 13 sites including deleted `write_legacy` and missed 7 new SQLite/cache reader functions, which would still write/read `<target>/.aw/state/index.db` when given a `ProjectContext`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced the stale 13-function list (`write_legacy` removed) with all 19 current functions across `Concern`, `Scope`, `E-01`, `F-03`, `F-04`, `Proposed changes`, and `V-01`. Recommendation strength: very strong. |
| PR-008 | HIGH | IN-SCOPE | R1 / R2 / Deleted test file `tests/test_artifact_meta_legacy_writer.py` and `IPD-Z603` | `git log -n 1 -- tests/test_artifact_meta_legacy_writer.py` (deleted in `5079765c0`); `28reh-guc14` `E-04`, `Step 0`, `Required tests / validation`, `V-04` | `E-04`, `Required tests / validation`, and `V-04` invoke pytest on deleted `tests/test_artifact_meta_legacy_writer.py`, guaranteeing execution failure; `E-04` also listed 9 files (`IPD-Z603`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `tests/test_artifact_meta_legacy_writer.py` with `tests/test_artifact_meta_write.py` and `tests/test_artifact_meta_body_cache.py` in an 8-module targeted suite (clearing `IPD-Z603`; bare `python3 -m pytest` covers the rest of the core suite), and updated `Step 0` bullet 4. Recommendation strength: very strong. |
| PR-009 | MEDIUM | IN-SCOPE | R2 / S7 / Pre-transition lint self-gate deadlock, metadata-v1 bullet references, and `IPD-C802` | `28reh-guc14` `E-04:57`, `V-04:162`, `Validation-state rule:144`, `Approval and execution gate:171-177`; `.aw/config/project.json` (`metadata_schema: 2`) | `E-04`/`V-04` required `aw ipd lint --phase pre-transition 28reh-guc14` inside the item it gates (deadlocking while `pending`); the gate still cited removed legacy bullets (`- Status:`, `- Scope-Paths:`, `- Blocks-Release:`, `- From-Backlog:`) and omitted standalone `aw ipd begin`; line 144 carried two em dashes (`IPD-C802`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Moved pre-transition lint out of `E-04`/`V-04` into the post-gate lifecycle clause, updated the gate to metadata-v2 field names (`aw show 28reh-guc14`) and standalone `aw ipd begin` + `aw ipd finalize`, and replaced the two em dashes with parentheses. Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
|---|---|---|---|---|---|
| D-2 | How should `artifact_meta._meta_state_root` and `legacy_context` handle `companion` repos and explicit `local.json` `state_root` overrides post-`c8a130148`/`25d2b8ea0`? (Supersedes Round 1 `D-1` on `companion` routing.) | Honor the resolved `logical_roots["state"]` for `companion` repos (never writing `<companion>/state/` inside a companion git repo); redirect default tracked `<target>/.aw/state` (`state.resolve() == (target_repo / ".aw" / "state").resolve()`) to `<AW_HOME>/projects/<project_id>/state` only for stored `records_backend == "home"`, preserving explicit `local.json` `state_root` overrides whether outside or inside `<target>` through one shared `_meta_state_root(ctx)` helper. | Keep Round 1 `D-1` returning `<companion>/state` (rejected: directly regresses commits `c8a130148` and `25d2b8ea0` and creates untracked `state/` inside companion git repositories), or keep `25d2b8ea0`'s `cand_state_res.is_relative_to(root)` check (rejected: overrides custom in-target `local.json` `state_root` bindings and leaves `meta_cli.meta_context` plus all 19 direct `ProjectContext` `artifact_meta` call sites broken). | `agent_workflows/artifact_meta.py::legacy_context:7799-7816` (commits `c8a130148`, `25d2b8ea0`), live verification of `resolve_project_context` on `companion` and in-target `local.json` `state_root`, `agent_workflows/meta_cli.py::meta_context:74-95` | yes |

### Plans reviewed and not reviewed

- ELIGIBLE: 28reh-guc14 (reviewed; APPROVE WITH REVISIONS APPLIED; PR-006..PR-009 FIXED)
- NOT REVIEWED: (none)
