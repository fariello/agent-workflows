---
subject: 99guv-xow75
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/99guv-xow75.jsonl; use `aw show 99guv-xow75`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 99guv-xow75

## Subject-Path

.aw/records/plans/pending/20261208-revsweep-06-99guv-xow75-skip-implicit-set-orchestrators-under-action-review-and-chec.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, specifications, and records (`agent_workflows/runner_shared.py`, `agent_workflows/run_selection_policy.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/cli.py`, `agent_workflows/partition.py`, `tests/test_rereview_reviewed_plan.py`, `tests/test_artifact_id_runners_and_commit.py`, `CHANGELOG.md`, `GUIDING_PRINCIPLES.md`, backlog `27wep-pej15`, Set `revsweep` executed plans `91kat-jer88`..`22mut-gek28`, and specification `76hik-sih74`) were verified directly from repository files. Five findings (`PR-001`..`PR-005`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Approval and execution gate` | Called backlog item `27wep-pej15` "open" | Calls backlog item `27wep-pej15` "graduated" (`status: graduated`) | Check P & R1 factual accuracy (`PR-003`) |
| `E-02`, `E-03`, `## Proposed changes` | Left `requested_action` / `action_labels` resolution after `enforce_draft_admission_gate`, compared raw `requested_action == "review"`, excluded all non-`"draft"` statuses instead of IPD `"draft"` items, and cited `decide_rereview_admission` without its module | Moves `requested_action`, `normalized_action`, and `action_labels` ahead of the `is_status_selector` branch, scopes E-03's pre-draft exclusion to IPD `"draft"` items (matching `sweep_draft_candidates`), and cites `agent_workflows/run_selection_policy.py::decide_rereview_admission` | Check R2 & R4 ordering/accuracy (`PR-002`) |
| `E-04`, `V-02` | Constructed the empty-after-skipping test case with `executed` children, which `manifest_entry_is_selectable` does not drop | Constructs the empty-after-skipping test case with retired (`superseded`/`not-executed`) children or an orchestrator-only Set so `queue_ids` actually becomes empty | Check R2 & R4 correctness (`PR-001`) |
| `E-04`, `## Required tests / validation`, `V-04` | Omitted `tests/test_artifact_id_runners_and_commit.py` demanded by `V-01` | Adds `tests/test_artifact_id_runners_and_commit.py` to the targeted pytest list | Check R2 validation sync (`PR-004`) |
| `## Proposed changes` | Used `--` double-hyphen separators | Replaces `--` separators with colons | Check P technical writing (`PR-005`) |
| `## Approval and execution gate` | Unconditionally instructed executor to run `aw ipd begin` and `aw ipd finalize`, omitted never-push and open-question checks, and stated strict in-scope-only commit wording | Adds complete execution contract with resolved-OQ check, scope-fence justification rule, validation honesty hard MUST, path-scoped `aw commit` + never-push, and unconditional finalize obligation with conditional standalone vs. managed-runner ownership | Check R2 & S7 execution contract (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/99guv-xow75.jsonl` (`plan_role: child`, `order: 6`, `set: revsweep`, `from_backlog: 27wep-pej15`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 3 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 2 resolved non-blocking OQs `OQ-01` and `OQ-02`).

1. Yes - changes `--action review` Set-selector admission behavior across all runner hosts (`oc`, `agy`, `kiro`), adds `implicit-orchestrator-skipped` events to `events.jsonl`, adds `runner_shared.implicit_set_member_ids`, and moves `--action` legality checks ahead of interactive confirmation prompts (`re-review` and `run drafts`).
2. No - does not touch leak sanitization, commit helpers, commit locks, lane containment, egress policy, or sandbox profiles.
3. No - bounded 4-item bug-fix plan modifying 1 production file (`agent_workflows/runner_shared.py`), 1 new test file (`tests/test_set_review_implicit_orchestrator.py`), and `CHANGELOG.md`.
4. Yes - `scope_paths` in `.aw/records/meta/99guv-xow75.jsonl` declares all 3 modified or created files (`agent_workflows/runner_shared.py`, `tests/test_set_review_implicit_orchestrator.py`, `CHANGELOG.md`).
5. Yes - a defect in `_resolve_selector_token`, `expand_selectors`, `implicit_set_member_ids`, or pre-prompt `enforce_requested_action` could silently bypass legality enforcement for explicitly named orchestrators or specs/backlogs, break `expand_selectors` callers across hosts, or break draft/re-review admission gates.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`EmptyStatusSelection` L318, `resolve_manifest_kind` L18231, `build_dynamic_manifest` L18251-18287, `lookup_manifest_artifact` L18456, `discover_plans` L18483-18529, `expand_selectors` L19352-19699, `is_status_selector` L19950-19961, `RETIRED_PLAN_STATUSES` L20051, `manifest_entry_is_selectable` L20059-20126, `manifest_entry_is_sweepable` L20136-20164, `sweep_draft_candidates` L20213-20252, `prompt_for_gate_phrase` L23462, `enforce_draft_admission_gate` L24332-24427, `_resolve_host_labels` L24557, `action_for` L29969-29988, `enforce_requested_action` L44329-44413, `initialize_run_core` L45457, `_initialize_run_core_once` L45631-46955), `agent_workflows/run_selection_policy.py` (`runner_action` L367-438, `decide_rereview_admission` L1369-1413), `agent_workflows/runners/oc.py` (`expand_selectors` L1744, `initialize_run` L1959), `agent_workflows/runners/agy.py` (`expand_selectors` L2053, `initialize_run` L2220), `agent_workflows/runners/kiro.py` (`expand_selectors` L339, `initialize_run` L2119), `agent_workflows/cli.py` (review alias rewrite L27289-27290), `agent_workflows/partition.py` (`skip_ineligible` L1770-2915), `tests/test_rereview_reviewed_plan.py` (L352-445), `tests/test_artifact_id_runners_and_commit.py` (L528-625), `CHANGELOG.md` (L7), `GUIDING_PRINCIPLES.md` (P16 L157, L171-177), backlog `27wep-pej15` (`graduated`), and specification `76hik-sih74` (Sections 2.1, 2.4a, 2.5a, 2.6 L555-566, 3.2). Fixed the false `executed`-children premise (`PR-001`), module citation for `decide_rereview_admission` (`PR-002`), and graduated backlog wording (`PR-003`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-04` map 1:1 to `V-01`..`V-04`), `scope_paths` (all 3 declared paths match planned changes with zero under-scope or over-scope files), `item_dependencies: none` (Set `revsweep` Orders 01..05 are all already `executed`), concrete behavioral evidence in every `V-*` item (aligned `tests/test_artifact_id_runners_and_commit.py` across `E-04`/`V-01`/`V-04` under `PR-004`; fixed empty-after-skipping fixture under `PR-001`), runtime-demonstration reachability, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and execution contract in `## Approval and execution gate` (`PR-003`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Action legality remains strictly fail-closed via `enforce_requested_action` on every queued item. Explicitly named post-review orchestrators keep their hard legality refusal, implicit orchestrators with `"undetermined"` status fail closed rather than being skipped, empty post-skip selections fail closed before creating any run directory, re-review confirmation (`--yes` or `'re-review'`) and draft admission (`--allow-drafts` or `'run drafts'`) remain intact, and `stderr` notices / `implicit-orchestrator-skipped` events log only repo-internal `id6`, status, action, and a static reason token. No secrets, network calls, or privilege bypasses are introduced.

### Step R4

- Checked: Single shared `_resolve_selector_token` reused by `expand_selectors` and `implicit_set_member_ids` (zero selector-resolution drift, preserving `expand_selectors`'s signature and `list[str]` return type across `oc`, `agy`, and `kiro`); ordering of `requested_action`, `normalized_action`, and `action_labels` ahead of `is_status_selector` and IPD-only draft exclusion matching `sweep_draft_candidates` (`PR-002`); non-interference with `tests/test_rereview_reviewed_plan.py` (which tests explicit `id6` orchestrator refusal and status sweeps); P16 behavioral tests (`E-04`/`V-01`..`V-04`); right-sizing (4 cohesive E-items across 3 declared paths, no split needed); and truthful `## Spec / documentation sync` (`76hik-sih74` Section 2.6 intact, `CHANGELOG.md` `- Fixed:` bullet with zero em/en dashes).

### Step S5

- Checked: Pre-existing resolved `OQ-01` (verified against `76hik-sih74` Section 2.4a and `expand_selectors` L19680-19698) and `OQ-02` (verified against `run_selection_policy.runner_action` and `76hik-sih74` Section 3.2), plus all five findings (`PR-001`..`PR-005`, all `Low` overall Remediation Risk and fixed in place). Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | R2 Executability and R4 Correctness | `agent_workflows/runner_shared.py:18508-18529` (`discover_plans`), `agent_workflows/runner_shared.py:20051-20126` (`RETIRED_PLAN_STATUSES`, `manifest_entry_is_selectable`), plan `E-04` (`L85`) and `V-02` (`L206`) | `E-04` test scenario 2 bullet 4 defined the empty-after-skipping test case using a Set whose children are `executed`. Because `discover_plans` includes `executed/` plans and `manifest_entry_is_selectable` only filters `RETIRED_PLAN_STATUSES` (`superseded`, `not-executed`), `executed` children remain in `queue_ids` after E-02 skips the orchestrator, causing `enforce_requested_action` to fail on `executed` children rather than exercising E-02's empty-selection refusal. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` test scenario 2 bullet 4 and `V-02` to construct the empty-after-skipping case with retired (`superseded`/`not-executed`) children or an orchestrator-only Set (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Executability and R4 Ordering | `agent_workflows/runner_shared.py:44367` (`enforce_requested_action`), `agent_workflows/runner_shared.py:45811-45973` (`_initialize_run_core_once`), `agent_workflows/runner_shared.py:20213-20252` (`sweep_draft_candidates`), `agent_workflows/run_selection_policy.py:1369` (`decide_rereview_admission`) | Three implementation-ordering details in E-02/E-03 were implicit or imprecise: `requested_action` (`:45885`) and `action_labels` (`:45970`) currently sit after `enforce_draft_admission_gate` (`:45811`) and `expand_dependency_closure` (`:45853`), E-02/E-03 compared raw `requested_action == "review"` rather than normalizing like `enforce_requested_action`, E-03 excluded all `"draft"` statuses instead of IPD `"draft"` plans (matching `sweep_draft_candidates`), and E-03 cited `decide_rereview_admission` without its module. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated E-02, E-03, and `## Proposed changes` to resolve `requested_action`, `normalized_action`, and `action_labels` ahead of `is_status_selector`, scope pre-draft exclusion to IPD `"draft"` items, and cite `agent_workflows/run_selection_policy.py::decide_rereview_admission` (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | R2 Executability and S7 Execution Contract | `.aw/system/workflows/plan-review/steps/r2-executability.md:59-62`, `.aw/system/workflows/plan-review/steps/s7-finalize.md:31-46`, `agent_workflows/ipd_lifecycle.py:6149`, `.aw/records/backlog/graduated/20261118-revsweep-01-27wep-pej15-aw-agy-oc-run-action-review-with-a-set-selector-re.backlog.md:3`, plan `L12,L224` | `## Approval and execution gate` unconditionally instructed the executor to run `aw ipd begin` and `aw ipd finalize ... --apply` (violating conditional standalone vs. managed-runner finalize ownership), omitted never-push, resolved-OQ, and `--scope-reason` justification clauses, and both `## Goal` and the gate described already-graduated backlog `27wep-pej15` as "open". | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Rewrote `## Approval and execution gate` with the full execution contract (resolved OQs, scope-fence justification rule, validation honesty hard MUST, path-scoped `aw commit` + never-push, and unconditional finalize obligation with conditional standalone vs. managed-runner ownership) and updated `27wep-pej15` to "graduated" in `## Goal` and the gate (recommendation strength: very strong). |
| PR-004 | MEDIUM | IN-SCOPE | R2 Validation Sync | `tests/test_artifact_id_runners_and_commit.py:528-590`, plan `E-04` (`L94`), `## Required tests / validation` (`L171`), `V-01` (`L202`), `V-04` (`L214`) | `V-01` required pasting pytest output from `tests/test_artifact_id_runners_and_commit.py`, but `E-04`, `## Required tests / validation`, and `V-04` omitted that test file from the targeted pytest module list. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Added `tests/test_artifact_id_runners_and_commit.py` to the targeted pytest module list in `E-04`, `## Required tests / validation`, and `V-04` (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P Technical Writing | `.aw/system/workflows/technical-writing/technical-writing.md:29,44-45`, plan `L153-156` | `## Proposed changes` used `--` double-hyphen separators instead of plain colons and bare module references. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `--` separators with colons in `## Proposed changes` and aligned citations to canonical `path::Symbol` form (recommendation strength: strong). |
