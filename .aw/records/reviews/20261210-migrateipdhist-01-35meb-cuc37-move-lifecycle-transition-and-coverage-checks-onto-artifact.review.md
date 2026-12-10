---
subject: 35meb-cuc37
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/35meb-cuc37.jsonl; use `aw show 35meb-cuc37`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 35meb-cuc37

## Subject-Path

.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-10 at `complex` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, `findings: 0`). All cited files, symbols, records, test suites, baseline `aw check plans --agent` (`exit: 0`, `error: 0`, `warning: 0`), and a full simulation of `_plan_status_event_groups_from_history` + `validate_transition` across all 12 live pending plans in `.aw/records/plans/pending/` (`0` issues) were verified directly. Three findings (`PR-001` HIGH, `PR-002` MEDIUM, `PR-003` MEDIUM) were identified and fixed in place. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (`L12`) | Cited backlog `74joy-med21` under `.aw/records/backlog/open/` | Updated path to `.aw/records/backlog/graduated/20261121-migrateipdhist-01-74joy-med21-migrate-ipd-lifecycle-plan-status-event-groups-and.backlog.md` | Fix stale pre-graduation backlog path (`PR-002`) |
| `E-01` step 3 (`L31`), `E-01` step 4 (`L40`), `V-01` (`L188`) | Seeded `from_status` on `transition` only when both `legacy_groups` and `structured_groups` were empty | Seeds `from_status` whenever `not structured_groups and from_status in _PLAN_STATUS_VOCAB and (not legacy_groups or not legacy_groups[-1][2])`, with unit test coverage for a post-cutover transition after a collapsed `ordered=False` legacy group | Prevent `_walk_plan_lifecycle_history`'s `unvalidated=True` branch from skipping validation of the first post-cutover transition (`PR-001`) |
| `E-03` step 3 (`L79`), `E-04` step 5 (`L91`), `V-01`..`V-04` (`L188-L203`) | Omitted preserving existing `RecordBuilder` `checkpoint` fields (`scope_paths`) in Case 4 and demanded globally clean `git status --short` after committing only the five `scope_paths` | Specified preserving `RecordBuilder` `checkpoint` fields in Case 4, narrowed post-commit verification to `git show --stat --oneline -1` plus empty scoped `git status --short -- <five scope_paths>`, and added execution-time re-derivation wording across `V-01`..`V-04` | Keep Case 4 reaching `check.lifecycle-transition-invalid`, avoid unsatisfiable global cleanliness check, and enforce Check R2 re-derivation rule (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

- Checked: `.aw/records/meta/35meb-cuc37.jsonl` (`plan_role: child`, `order: 1`, `set: migrateipdhist`, `from_backlog: 74joy-med21`, `item_dependencies: none`, `priority: medium`, `work_kind: followup`, `highest_e_allocated: "04"`, 5 `scope_paths`: `agent_workflows/ipd_lifecycle.py`, `agent_workflows/check_engine.py`, `tests/test_history_order.py`, `tests/test_lifecycle_gate_coverage.py`, `tests/test_ipd_lifecycle_backward_edges.py`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 0 open questions).

1. Yes - changes how `check_lifecycle_transitions` and `check_lifecycle_transition_coverage` (the working-tree lifecycle gates backing `aw check plans` and `aw commit <plan>`) evaluate every schema-2 pending plan across the repository.
2. Yes - modifies lifecycle transition validation gates (`agent_workflows/ipd_lifecycle.py` and `agent_workflows/check_engine.py`) invoked by `aw commit <plan>` and `aw check plans`.
3. No - cohesive 4-item migration across 5 declared `scope_paths` in a single-plan Set (`migrateipdhist`).
4. Yes - `scope_paths` in `.aw/records/meta/35meb-cuc37.jsonl` declares all 5 modified files.
5. Yes - a flaw in event-log status grouping or replay-error surfacing could either block valid pending plans during `aw check plans` / `aw commit` or silently pass unauthorized terminal transitions.

- Selected tier: `complex`

AW-TIER: complex

### Step R1

- Checked: `.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md`; `.aw/records/meta/35meb-cuc37.jsonl`; `.aw/records/backlog/graduated/20261121-migrateipdhist-01-74joy-med21-migrate-ipd-lifecycle-plan-status-event-groups-and.backlog.md`; `agent_workflows/ipd_lifecycle.py` (`_plan_status_event_groups` `L1649-L1725`, `_PLAN_STATUS_VOCAB`, `validate_transition`); `agent_workflows/check_engine.py` (`_walk_plan_lifecycle_history` `L5284-L5361`, `check_lifecycle_transitions` `L5364-L5391`, `check_lifecycle_transition_coverage` `L5394-L5440`); `agent_workflows/artifact_meta.py` (`history` `L7151-L7215`); `tests/test_history_order.py` (`ArtifactMetaHistoryMigrationTests` `L386-L430`); `tests/test_lifecycle_gate_coverage.py` (`L48-L104`, confirming no existing test pins the updated `recovery` wording); `tests/test_ipd_lifecycle_backward_edges.py` (`setUp` `L47-L103`, `test_case_4_controls_unenumerated_backward_edges_still_refused` `L188-L240`); `tests/test_metadata_single_owner.py` (`L258-L265`, confirming `payload.line` sentinel shape); `tests/test_scaffold_history_clock.py`; baseline `aw check plans --agent` (`exit: 0`, `error: 0`, `warning: 0`); and full Python simulation of `_plan_status_event_groups_from_history` + `validate_transition` across all 12 live pending plans in `.aw/records/plans/pending/` (`0` issues).
- Found `PR-002`: `## Goal` (`L12`) cited backlog `74joy-med21` at `.aw/records/backlog/open/...` (already graduated to `graduated/`). Fixed in place.

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection; `scope_paths` alignment across all 5 declared files; `item_dependencies: none` (sole plan in Set `migrateipdhist`); concrete pasted evidence and runtime reachability in `V-01`..`V-04`; Mermaid `flowchart TD` synchronization with text (Technical Writing Standard Requirement 12); `## Approval and execution gate` execution contract (human approval gate, scope fence with `--scope-reason`/`--scope-ack` and no STOP-on-scope, hard-MUST output-pasting honesty rule, path-scoped `aw commit 35meb-cuc37` with never-push/never-tag, and conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership); absence of disguised prose preconditions (`IPD-Q502`); and Check R2 re-derivation convention.
- Found `PR-003`: `E-04` step 5 (`L91`) and `V-04` (`L203`) demanded globally clean `git status --short` after committing only the five `scope_paths`, and `E-03` step 3 (`L79`) did not specify preserving `RecordBuilder` `checkpoint` fields (`scope_paths`) in Case 4 of `tests/test_ipd_lifecycle_backward_edges.py`. Fixed in place (`D-2`).

### Step R3

- Checked (full form, `complex` tier):
  - Authority and tamper resistance: log-backed schema-2 plans never fall back to inline `## Workflow history` (`spec 45xew-rij49` AC-1), preventing an appended fake inline section from overriding `.aw/records/meta/<id6>.jsonl`; replay-rejected `illegal-transition:` / `transition-from-mismatch:` `ValueError` exceptions surface explicitly as `check.lifecycle-transition-invalid` instead of falling back silently; unauthorized terminal transitions (`actor={"tool": "aw set"}`) are rejected via `validate_transition(..., actor=...)`; and `PR-001` closes the bypass where a single unauthorized post-cutover terminal transition immediately following a collapsed `ordered=False` legacy date group would be skipped under `unvalidated=True`.
  - Input safety, secrets, and commits: read-only metadata queries using `@_with_scan_once` (`ephemeral_if_uninitialized()` ensures temp test repos never create stray cache state); no secrets, shell interpolation, or un-scoped mutations; `E-04` runs `aw sanitize --agent` and commits only the five declared `scope_paths` through `aw commit 35meb-cuc37`.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/documentation sync.
- (A) Correctness and data integrity: `PR-001` fixes the collapsed-legacy-to-structured-transition boundary (`not legacy_groups or not legacy_groups[-1][2]`) so the first post-cutover transition after an `ordered=False` legacy group is validated via its explicit `from` field while preserving direct mismatch detection after `ordered=True` legacy groups. Corpus simulation confirmed 0 false positives across all 12 live pending plans.
- (C) Architecture and operability: extracts shared `_group_inline_history_blocks` (zero duplication of block-direction/date-grouping code), reuses `@_with_scan_once` and `_meta_context_for_repo(repo_root)`, and keeps inline fallback strictly for unmigrated plans without log events (`source != "review-file"`).
- (D) Anti-regression and domain invariants: preserves `_plan_status_event_groups(text)` for unmigrated legacy fixtures (including all 6 existing tests in `tests/test_lifecycle_gate_coverage.py`), preserves `payload.line` sentinel handling (`tests/test_metadata_single_owner.py`), and preserves `_FINALIZE_ACTORS` policy.
- (E) Testing and verification: comprehensive unit and end-to-end schema-2 tests covering same-UTC-date `seq` transitions, clock skew, migrated checkpoints, `source="sidecar"` filtering, unauthorized terminal actors, replay-rejected illegal transitions, AC-1 monkeypatch proof, collapsed legacy coverage, and Case 4 backward-edge `aw commit` refusal (`PR-003`), plus `aw check plans`, `aw ipd lint --all`, and bare `python3 -m pytest`.
- (F) KISS and right-sizing: 4 cohesive, single-concern `E-*` items across 5 `scope_paths`.
- Spec/documentation sync: verified truthful (aligns working-tree checkers with already-implemented spec `45xew-rij49` AC-1 and Section 4.2 without changing CLI flags or record formats).

### Step R5

- Checked: evaluated through all eight reviewer personas per `.aw/system/workflows/release-review/00-run-protocol.md#Review mindset: the eight reviewer personas`.
  1. QA / QC: verifies both fresh schema-2 plans (`create` + `transition`) and migrated plans (`checkpoint` + `legacy` + `transition`), clock skew, `sidecar` exclusion, `payload.line` sentinels, replay `ValueError` handling, and post-collapsed-legacy transitions (`PR-001`).
  2. Testing and regression: keeps all 6 legacy coverage tests intact while adding full schema-2 coverage, updates Case 4 backward-edge fixture cleanly (`PR-003`), and verifies 0 false positives on all 12 live pending plans.
  3. UI / UX: updates `check_lifecycle_transition_coverage`'s stale recovery hint (`"wait for spec 45xew-rij49 4.2 per-artifact seq"`) to actionable guidance (`"record transitions via aw set (which assigns monotonic per-artifact seq)"`).
  4. Architect: establishes `artifact_meta.history` as the single source of truth for working-tree lifecycle gates while factoring inline grouping into one shared helper (`_group_inline_history_blocks`).
  5. Software engineer: decorates both checkers with `@_with_scan_once` (matching `_item_close_date`), handles malformed/unmigrated `ValueError` cleanly, and keeps Case 4's `checkpoint` fields intact (`PR-003`).
  6. Power user: same-UTC-date schema-2 plans stop triggering false `check.lifecycle-transition-unvalidated` advisories because monotonic `seq` ordering validates every transition.
  7. Novice: clear error and recovery messages point directly to `aw set <status> <id6>` and `aw ipd finalize`.
  8. Stakeholder: completes the remaining open work of backlog `74joy-med21` so `check_lifecycle_transitions` actually validates schema-2 pending plans instead of silently validating 0 transitions.

### Step R6

- Checked: scope, module coupling, task-group count (4 linear `E-*` items across 4 task groups), and `scope_paths` count (5 files: 2 tightly coupled production modules + 3 test modules, within `IPD-Z603` guidance). Splitting `ipd_lifecycle` grouping from its sole `check_engine` caller would add multi-plan orchestration overhead without reducing risk.
- Split-Recommended: no

### Step R7

- Checked: glob over `.aw/records/plans/**/*migrateipdhist*` confirms `35meb-cuc37` is the sole plan in Set `migrateipdhist` (no sibling child plans or Order-00 orchestrator).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (all three items carry `- Carrier-Declined:`), and all three findings (`PR-001`..`PR-003`).
- All three findings have `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded two reversible reviewer decisions (`D-1`, `D-2`) below. Zero open blocking or non-blocking questions remain, and `{"questions": []}` was written to `.aw/state/lane-submissions/run-20261210T094421Z-4180421/04-35meb-cuc37/attempt-1/outcomes/04-35meb-cuc37.json`.

### Pass 2

- Re-read all edited sections of `.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md` after applying fixes for `PR-001` through `PR-003`.
- Verified structural preservation (no front-matter, H2 order, `E-*`/`V-*` IDs, checkboxes, or `Execution state` values altered), synchronized Mermaid `flowchart TD`, and clean `aw ipd lint --phase review-finalize --agent` disposition. No additional pass is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | HIGH | IN-SCOPE | Check R4-A Correctness / Check R3 Security | `agent_workflows/check_engine.py:5309-5326`; `.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md:31,40` | `E-01` step 3 seeded `from_status` on a `transition` event only when both `legacy_groups` and `structured_groups` were empty. When a migrated plan has a same-date collapsed `legacy_groups` ending in `ordered=False` followed by a single post-cutover `transition`, `_walk_plan_lifecycle_history` sets `unvalidated = True` and skips validating that first post-cutover transition, allowing an unauthorized post-cutover terminal transition to slip past `check_lifecycle_transitions`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` step 3, `E-01` step 4, and `V-01` to seed `from_status` before `to_status` whenever `not structured_groups and from_status in _PLAN_STATUS_VOCAB and (not legacy_groups or not legacy_groups[-1][2])`, with unit test coverage for a post-cutover transition following a collapsed `ordered=False` legacy group (`D-1`). Recommendation strength: very strong. |
| PR-002 | MEDIUM | IN-SCOPE | Check R1 References / Check P Proofreading | `.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md:12`; `.aw/records/backlog/graduated/20261121-migrateipdhist-01-74joy-med21-migrate-ipd-lifecycle-plan-status-event-groups-and.backlog.md` | `## Goal` cited backlog item `74joy-med21` at `.aw/records/backlog/open/...`, which no longer exists on disk because `74joy-med21` graduated to `.aw/records/backlog/graduated/...`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference `.aw/records/backlog/graduated/20261121-migrateipdhist-01-74joy-med21-migrate-ipd-lifecycle-plan-status-event-groups-and.backlog.md`. Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | Check R2 Executability / Shared-checkout safety & re-derivation convention | `.aw/records/plans/pending/20261210-migrateipdhist-01-35meb-cuc37-move-lifecycle-transition-and-coverage-checks-onto-artifact.ipd.md:79,91,188-203`; `tests/test_ipd_lifecycle_backward_edges.py:75-94`; `AGENTS.md` | `E-04` step 5 and `V-04` demanded globally clean `git status --short` immediately after committing only the five `scope_paths` (unsatisfiable while the IPD file holds unsaved execution updates or in a shared checkout), and `E-03` step 3 omitted preserving `RecordBuilder` `checkpoint` fields (notably `scope_paths`) when rewriting `.aw/records/meta/wk0001.jsonl` in Case 4. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Clarified `E-03` step 3 to preserve all `RecordBuilder` `checkpoint` fields (including `scope_paths`), narrowed `E-04` step 5 and `V-04` to `git show --stat --oneline -1` plus empty scoped `git status --short -- <five scope_paths>`, and added execution-time re-derivation wording across `V-01`..`V-04` (`D-2`). Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should `_plan_status_event_groups_from_history` seed `from_status` on the first post-cutover `transition` when `legacy_groups` ends in an `ordered=False` collapsed date group? | Seed `(_history_event_day(ev), [(from_status, "")], True)` before `to_status` whenever `not structured_groups and from_status in _PLAN_STATUS_VOCAB and (not legacy_groups or not legacy_groups[-1][2])`. | Seed `from_status` only when `legacy_groups` is empty (rejected: causes `_walk_plan_lifecycle_history` under `unvalidated=True` to skip validating the first post-cutover transition, missing an unauthorized terminal transition and leaving `validated_count == 0`). | `agent_workflows/check_engine.py:5309-5326`; `35meb-cuc37` `E-01` (`L31`). | yes |
| D-2 | How should `E-04` step 5 and `V-04` verify post-commit cleanliness after committing only the five declared `scope_paths` via `aw commit 35meb-cuc37`? | Verify `git show --stat --oneline -1` lists only the five declared `scope_paths` and `git status --short -- <five scope_paths>` is empty, without requiring global `git status --short` cleanliness. | Keep global `git status --short` cleanliness check (rejected: fails whenever the in-progress IPD file has ticked `E-*`/`V-*` updates before `aw ipd finalize` or when a shared checkout has un-owned edits). | `35meb-cuc37` `E-04` (`L91`), `V-04` (`L203`), `## Approval and execution gate` (`L220`), and `AGENTS.md` shared-checkout rules. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `complex`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 35meb-cuc37 --by-human`)
