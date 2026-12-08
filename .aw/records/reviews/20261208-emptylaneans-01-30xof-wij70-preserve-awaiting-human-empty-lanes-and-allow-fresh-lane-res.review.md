---
subject: 30xof-wij70
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/30xof-wij70.jsonl; use `aw show 30xof-wij70`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 30xof-wij70

## Subject-Path

.aw/records/plans/pending/20261208-emptylaneans-01-30xof-wij70-preserve-awaiting-human-empty-lanes-and-allow-fresh-lane-res.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-08 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, fixtures, specifications, and records (`agent_workflows/runner_shared.py`, `agent_workflows/lanes_cli.py`, `agent_workflows/lane_containment.py`, `agent_workflows/worktree_lease.py`, `agent_workflows/lifecycle_style.py`, `agent_workflows/attention.py`, `tests/test_question_resume.py`, `tests/test_question_parking.py`, `tests/test_lane_reclaim_decision_order.py`, `tests/test_lanes_prune.py`, `tests/test_production_fix_it.py`, `tests/test_runner_shared.py`, `tests/fixtures/runner_shared_premove_fingerprints.json`, backlog `31bar-ror67`, specification `21bis-mex58`, and `87yak-hif96`) were verified directly from repository files. Four findings (`PR-001`..`PR-004`) were identified, all with `Low` overall Remediation Risk, and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Spec / documentation sync`, `## Approval and execution gate` | Called graduated backlog `31bar-ror67` bare "backlog item"; opened `## Spec / documentation sync` with `"N/A:"`; used legacy `Status: approved` | Names `31bar-ror67` as graduated and includes `LANE_STALE`; replaces `"N/A:"` with explicit plain language; updates `Status: approved` to `status: approved` | Check P technical writing and factual accuracy (`PR-001`, `PR-004`) |
| `E-01` items 1, 3, 4 | Compared raw `branch == prior_branch`, reconstructed `WorktreeHandle`, backfilled `record_preserved_lane_state` only when `preserved_lane_id`/`preserved_worktree` were missing, and called `runner_shared_premove_fingerprints.json` actively pinned | Strips leading `"refs/heads/"` on branch comparison, reuses the loop's existing `handle`, backfills `record_preserved_lane_state` whenever `preserved_reason` or `RETENTION_AWAITING_HUMAN` is missing as well, and notes `runner_shared_premove_fingerprints.json` is a retained historical fixture | Check R1 accuracy and R4 durability (`PR-002`, `PR-003`) |
| `E-02` item 1, `E-04` item 4, `## Project conventions discovered`, `V-02` | Accepted only `state == worktree_lease.LANE_EMPTY` in `_prior_lane_was_reclaimed_empty` and cited bare `record_lane_preserved` | Accepts `state in (worktree_lease.LANE_EMPTY, worktree_lease.LANE_STALE)` with `not bool(ev.get("merged_into_target"))`, adds `STALE` test coverage, and cites `agent_workflows/lane_containment.py::record_lane_preserved` | Check R1 citations and R4 edge-case correctness (`PR-001`, `PR-003`) |
| `E-04` item 6 | Called `run_prune(..., apply=True)` as a keyword argument | Calls `lanes_cli.run_prune(argparse.Namespace(dir=str(repo), apply=True, ...))` matching `lanes_cli.py::run_prune`'s signature | Check R1 & R2 signature accuracy (`PR-003`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/30xof-wij70.jsonl` (`plan_role: child`, `order: 1`, `set: emptylaneans`, `from_backlog: 31bar-ror67`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 3 `scope_paths`), plan file (5 `E-*` items across 4 task groups, 5 `V-*` items, 0 open questions).

1. Yes - adds shared preservation predicate `agent_workflows/runner_shared.py::lane_is_awaiting_human_resume`, emits new `answer-resume-fresh-lane` events to `events.jsonl`, and adds verdict `VERDICT_KEEP_AWAITING_HUMAN = "keep: awaiting human"` to `aw lanes list` and `aw lanes prune` JSON/table output.
2. Yes - directly modifies worktree isolation, lane preservation, lane reclamation (`reclaim_lanes_on_interrupt`), lane adoption (`execute_item_core`), and lane pruning (`lanes_cli.py`).
3. No - bounded 5-item plan modifying 2 production files (`agent_workflows/runner_shared.py`, `agent_workflows/lanes_cli.py`) and 1 new test file (`tests/test_empty_lane_answer_resume.py`).
4. Yes - `scope_paths` in `.aw/records/meta/30xof-wij70.jsonl` declares all 3 modified or created files (`agent_workflows/runner_shared.py`, `agent_workflows/lanes_cli.py`, `tests/test_empty_lane_answer_resume.py`).
5. Yes - a bug in `reclaim_lanes_on_interrupt`, `execute_item_core`'s fresh-lane fallback, or `lanes_cli.collect_lane_rows` could delete unmerged user work, allow cross-tree session reuse, or weaken fail-closed `answer-resume-refused` safety.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/runner_shared.py` (`_lane_records_from_state` L1450, `describe_lane` L1495, `lane_is_recovered_and_reclaimable` L1644, `interrupt_lane_item_record` L1719, `allocate_isolation_worktree` L1818, `_norm_lane_worktree_path` L2466, `reclaim_lanes_on_interrupt` L4186-4705, `reclaim_run_lanes` L4708, `build_answer_notice` L8145, `resolve_prior_lane` L42816, `execute_item_core` L53191-56080), `agent_workflows/lanes_cli.py` (`VERDICT_REMOVABLE` L27, `VERDICT_REMOVABLE_SUPERSEDED` L28, `resolve_lane_to_run` L78, `collect_lane_rows` L203-435, `_resolve_lane_verdict` L438-457, `run_prune` L613), `agent_workflows/lane_containment.py` (`RETENTION_AWAITING_HUMAN`, `record_lane_preserved`, `record_preserved_lane_state` L4715, `clear_preserved_lane_state` L4747), `agent_workflows/worktree_lease.py` (`lane_branch_name` L131, `inspect_lane` L411-564, `lane_is_safe_to_adopt` L993, `WorktreeHandle` L1039, `LANE_EMPTY`, `LANE_STALE`, `LANE_ABSENT`), `agent_workflows/lifecycle_style.py` (`WAITING_INPUT`), `agent_workflows/attention.py` (`LANE_AWAITING_HUMAN_RULE`), `tests/test_runner_shared.py` (L11-19), `tests/fixtures/runner_shared_premove_fingerprints.json`, `tests/test_question_resume.py` (`test_preserved_lane_missing_or_unsafe_refusal` L787), `tests/test_lanes_prune.py`, `tests/test_lane_reclaim_decision_order.py`, `tests/test_production_fix_it.py`, backlog `31bar-ror67` (`graduated`), specification `21bis-mex58` (`R3.4` L257, `R4b.4` L374, `R9.4` L474), and `87yak-hif96`. Fixed `run_prune` signature, `record_lane_preserved` module citation, and historical fingerprint fixture note (`PR-003`), plus `31bar-ror67` status wording (`PR-004`).

### Step R2

- Checked: E/V bijection (`E-01`..`E-05` map 1:1 to `V-01`..`V-05`), `scope_paths` (all 3 declared paths match planned changes with zero over-scope or under-scope files), `item_dependencies: none`, concrete behavioral evidence and runtime-demonstration reachability in every `V-*` item, `aw ipd lint --phase author --agent` and `aw ipd lint --phase review-finalize --agent` (both clean, exit 0), and complete execution contract in `## Approval and execution gate` (updated `Status: approved` to `status: approved` under `PR-004`). Not an orchestrator (`plan_role: child`), so `IPD-S407`/`IPD-S408` do not apply.

### Step R3

- Checked: Strict fail-closed invariants are preserved at every trust boundary. `reclaim_lanes_on_interrupt` never deletes, snapshots, or clears an active parked `awaiting-human` or `resume_with_answers` lane, and never suppresses live-owner (`owned_by_other_live_process`) checks. `_prior_lane_was_reclaimed_empty` ignores malformed/non-object JSON lines, resets on any subsequent `worktree-allocated` event for `(id6, branch)`, and requires `state in (LANE_EMPTY, LANE_STALE)` with `not merged_into_target`. Fresh-lane fallback in `execute_item_core` requires `st.state == LANE_ABSENT` (neither worktree nor branch present), `lane_is_safe_to_adopt` passing, and positive reclaimed-empty evidence, and always drops any prior `session_id` (`use_continue = False`) per `87yak-hif96` to prevent cross-tree session reuse. `lanes_cli.py` preserves `owned_by_other_live`, `dirty`, and `is_verified_superseded` checks ahead of `VERDICT_KEEP_AWAITING_HUMAN`. No secrets, outbound calls, or privilege bypasses are introduced.

### Step R4

- Checked: Single shared `lane_is_awaiting_human_resume` predicate reused across `runner_shared.reclaim_lanes_on_interrupt` (all hosts `oc`, `agy`, `kiro`) and `lanes_cli.collect_lane_rows` (zero verdict drift); `LANE_EMPTY`/`LANE_STALE` handling for clean zero-commit lanes cut from older ancestor bases (`PR-001`); complete `RETENTION_AWAITING_HUMAN` backfill and loop-local `handle` reuse (`PR-002`); non-interference with `tests/test_question_resume.py::test_preserved_lane_missing_or_unsafe_refusal`, `tests/test_lane_reclaim_decision_order.py`, and `tests/test_production_fix_it.py`; P16 behavioral tests in `tests/test_empty_lane_answer_resume.py`; right-sizing (5 cohesive E-items across 3 files, no split needed); and truthful `## Spec / documentation sync` (`21bis-mex58` `R3.4`, `R4b.4`, `R9.4` conformance restored without CLI flag changes).

### Step S5

- Checked: Plan has zero pre-existing open questions (`## Open questions`: `None.`). All four findings (`PR-001`..`PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | R4 Correctness and Edge Cases | `agent_workflows/worktree_lease.py:524-538` (`inspect_lane`, `LANE_EMPTY`, `LANE_STALE`), `agent_workflows/runner_shared.py:4635-4645,4675-4685` (`reclaim_lanes_on_interrupt`), plan `E-02` (`L49`) | `E-02` item 1 bullet 4 matched only `ev.get("state") == worktree_lease.LANE_EMPTY`. In `worktree_lease.inspect_lane`, a clean zero-commit lane (`commits_ahead == 0`, `dirty == False`) whose base SHA is an ancestor of a newer `requested_base` (for example after a sibling item advanced `main` before reclaim) is classified as `worktree_lease.LANE_STALE`. Accepting only `LANE_EMPTY` would falsely refuse fresh-lane answer-resume for a provably empty pre-fix lane reclaimed as `STALE`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` item 1 bullet 4, `E-04`, `## Project conventions discovered`, `## Goal`, and `V-02` to accept `ev.get("state") in (worktree_lease.LANE_EMPTY, worktree_lease.LANE_STALE)` with `not bool(ev.get("merged_into_target"))`, while keeping `LANE_HOLDS_WORK`, missing `state`, and `merged_into_target=True` strictly refused (recommendation strength: strong). |
| PR-002 | MEDIUM | IN-SCOPE | R4 Correctness and Durability | `agent_workflows/runner_shared.py:4376-4384` (`reclaim_lanes_on_interrupt`), `agent_workflows/lane_containment.py:4715` (`record_preserved_lane_state`), plan `E-01` (`L24-25`, `L30-32`) | In `E-01` item 3, backfilling `record_preserved_lane_state` only when `preserved_lane_id` or `preserved_worktree` is missing would fail to persist `RETENTION_AWAITING_HUMAN` onto `item_for_lane["preserved_retention_reasons"]` if an earlier preservation recorded another reason code while setting `preserved_lane_id`/`preserved_worktree`; reconstructing `WorktreeHandle` also duplicated the handle already built at `L4376-4381`. In `E-01` item 1, comparing raw branch names without stripping `"refs/heads/"` risked ref-format mismatch. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` item 1 to strip any leading `"refs/heads/"` prefix before comparing branch names, and updated `E-01` item 3 to sit right after the loop's existing `handle` construction (before `lane_is_recovered_and_reclaimable`) and backfill via `record_preserved_lane_state` whenever `preserved_lane_id`, `preserved_worktree`, `preserved_reason`, or `RETENTION_AWAITING_HUMAN` in `preserved_retention_reasons` is absent while preserving existing non-empty reason and codes (recommendation strength: strong). |
| PR-003 | MEDIUM | IN-SCOPE | R1 References and R2 Executability | `agent_workflows/lanes_cli.py:613` (`run_prune`), `tests/test_runner_shared.py:11-19`, `agent_workflows/runner_shared.py:56050` (`lane_containment.record_lane_preserved`), plan `E-01` (`L36`), `E-04` (`L101`), `## Project conventions discovered` (`L115`, `L118`) | Three citation inaccuracies: `E-04` item 6 invoked `run_prune(..., apply=True)` whereas `lanes_cli.run_prune` takes an `argparse.Namespace`; `E-01` item 4 and `## Project conventions discovered` L118 described `tests/fixtures/runner_shared_premove_fingerprints.json` as an active byte-for-byte test pin although its reading harness was removed in `19313eed`; and L115 cited `record_lane_preserved` without its module (`agent_workflows/lane_containment.py`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-04` item 6 to pass `argparse.Namespace(dir=str(repo), apply=True, ...)` to `lanes_cli.run_prune`; updated `E-01` item 4 and `## Project conventions discovered` L118 to describe `runner_shared_premove_fingerprints.json` accurately as a retained historical artifact; qualified `agent_workflows/lane_containment.py::record_lane_preserved` in L115 (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check P Technical Writing and R2 Contract | `.aw/system/workflows/technical-writing/technical-writing.md:29-37`, `.aw/records/backlog/graduated/20261122-emptylaneans-01-31bar-ror67-answer-resume-refused-after-empty-lane-reclaim.backlog.md:3`, plan `L12`, `L174`, `L210` | `## Goal` called graduated backlog `31bar-ror67` bare "backlog item"; `## Spec / documentation sync` opened with abbreviated `"N/A:"`; `## Approval and execution gate` used legacy capitalized `Status: approved` instead of the YAML mirror key `status: approved`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Named `31bar-ror67` as graduated in `## Goal`, replaced `"N/A:"` with explicit plain language in `## Spec / documentation sync`, and updated `Status: approved` to `status: approved` in `## Approval and execution gate` (recommendation strength: strong). |
