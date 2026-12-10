---
subject: 31xew-duy87
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/31xew-duy87.jsonl; use `aw show 31xew-duy87`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 31xew-duy87

## Round 1

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (L12) | Said "Graduate open backlog item `97cux-jud43`" citing `.aw/records/backlog/open/...` in one 87-word sentence | Updated to graduated backlog item `97cux-jud43` at `.aw/records/backlog/graduated/20261126-awrunfrontier-01-97cux-jud43-runner-unsatisfiable-dep-runnable-frontier-ux.backlog.md` and split into short active-voice sentences | Stale pre-graduation path (`PR-001`) and `technical-writing.md` requirements 2 and 3 (`PR-005`) |
| `E-01`, `## Proposed changes` item 1, `E-03`, `V-02` | Kept `action == "orchestrate"` items in `runnable_frontier_ids` even when their Set had blocked/non-dispatchable children, required `entry.get("status") == "queued"` unconditionally in `_is_dispatchable_entry`, and omitted Category A/B `run_preflight` findings and transitive dependents of failing items from frontier exclusion | Excluded orchestrators whose Set has non-runnable queue members (`orchestrator_blocked_ids`, `reason="orchestrator-with-blocked-children"`), fell back to `initial_queue_status` when `"initial_status"` is absent for unit-test compatibility, and excluded Category A/B `run_preflight` findings, non-deferred IPD diagnostics, and downstream dependents of failing items from the advertised runnable frontier | Prevent falsely advertising unretirable orchestrators (`PR-002`), prevent advertising unrunnable items alongside structural/preflight failures (`PR-003`), and preserve compatibility with hand-built freeze-refusal unit tests (`PR-004`) |
| `E-02`, Mermaid flowchart, `## Proposed changes` item 2, `E-03`, `V-02` | Printed the narrowed-run `stderr` notice before `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` ran, and did not clarify that a dispatchable root blocker (such as a `to-review` plan queued for `review`) stays in `runnable_frontier_ids` | Deferred the narrowed-run `stderr` notice until after `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` pass, synced the Mermaid flowchart (`N`/`P`), and documented that dispatchable root blockers stay in `runnable_frontier_ids` while their blocked `execute` dependents are skipped | Prevent misleading `stderr` notices on refused narrowed runs and clarify skip-set membership (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

1. Public interface, spec, contract, or workflow instructions: **Yes** - adds `--skip-unsatisfiable` (alias `--runnable`) to `RUN_POLICY_FLAGS`, updates `[RUN-DEPENDENCY-UNSATISFIABLE]` refusal output with root-blocker grouping and runnable-frontier reporting, records `state["skipped_unsatisfiable"]` and `"runnable-frontier-narrowed"` in `events.jsonl`, adds a skipped-items section to `execution-report.md`, and updates `CHANGELOG.md`.
2. Sensitive/private data, git commits, worktree isolation, merges to `main`, or sandbox boundaries: **No** - operates strictly on freeze-time queue dependency analysis, policy flag parsing, and report rendering in `agent_workflows/runner_shared.py` ahead of any lane worktree, commit, or agent turn.
3. Large or cross-cutting scope: **No** - single-plan Set (`awrunfrontier`) with 4 `E-*` items across 2 task groups and 3 declared `scope_paths`.
4. All modified files listed in `scope_paths`: **Yes** - `agent_workflows/runner_shared.py`, `tests/test_runner_runnable_frontier.py`, and `CHANGELOG.md` are all declared in `.aw/records/meta/31xew-duy87.jsonl`.
5. Risk of data loss, breaking existing behavior, or hard-to-reverse drift: **Yes** - `enforce_freeze_time_refusal` and `initialize_run_core` gate every run across all four host runners; a defect could break fail-closed whole-run refusal, weaken structural gates, falsely advertise unrunnable items or unretirable orchestrators, or break `--poll-for-deps` and existing refusal tests.
- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md`, `.aw/records/meta/31xew-duy87.jsonl`, `.aw/records/backlog/graduated/20261126-awrunfrontier-01-97cux-jud43-runner-unsatisfiable-dep-runnable-frontier-ux.backlog.md`, `agent_workflows/runner_shared.py`, `agent_workflows/run_preflight.py`, `agent_workflows/runners/oc.py`, `agent_workflows/runners/agy.py`, `agent_workflows/runners/codex.py`, `agent_workflows/runners/kiro.py`, `agent_workflows/status_set.py`, `agent_workflows/partition.py`, `CHANGELOG.md`, `tests/test_freeze_time_refusal.py`, `tests/test_dep_recovery_and_orch_approval_warning.py`, and `tests/test_poll_for_deps.py`.
- Found `PR-001`: `## Goal` cited `.aw/records/backlog/open/20261126-awrunfrontier-01-97cux-jud43-...backlog.md`, which already moved to `.aw/records/backlog/graduated/`. Fixed in place.
- Confirmed all existing code symbols (`RUN_POLICY_FLAGS`, `RUN_POLICY_FLAGS_BY_FLAG`, `RUN_POLICY_FLAGS_BY_DEST`, `register_run_policy_flags`, `refuse_frozen_flags_on_resume`, `freeze_run_policy_flags`, `RunFlagRefusal`, `enforce_freeze_time_refusal`, `_is_waitable_external_dep`, `WaitableExternalDependencies`, `edge_satisfied`, `action_can_satisfy_edge`, `initial_queue_status`, `initialize_run_core`, `_initialize_run_core_once`, `write_report`, `run_preflight.evaluate_queue_preflight`, `PreflightReport`), all four host runners inheriting the shared registration/initialization/report path, `--skip-refused` / `--skip-ineligible` precedent, `CHANGELOG.md` `## 2.0.0 (pending)` heading, and `60guf-cah10` precedent.
- Verified empirically with Python `argparse.BooleanOptionalAction` that passing `("--skip-unsatisfiable", "--runnable")` accepts all four spellings (`--skip-unsatisfiable`, `--no-skip-unsatisfiable`, `--runnable`, `--no-runnable`) with `default=None` on `resume`.

### Step R2

- Checked: `E-01` through `E-04`, `V-01` through `V-04`, `## Required tests / validation`, `## Deferred / out of scope`, `## Open questions`, and `## Approval and execution gate`.
- Verified `E-*`/`V-*` 1:1 bijection (`4/4`), declared `scope_paths` (all 3 files in `.aw/records/meta/31xew-duy87.jsonl`), `item_dependencies=none`, concrete non-tautological evidence demands in every `V-*`, runtime reachability of all `V-*` checks, zero hardcoded live-artifact or test counts, zero code-pinning test demands (`GEMINI.md` Rule 6), valid `- Carrier-Declined:` lines on all three `## Deferred / out of scope` entries, and zero disguised prose preconditions (`IPD-Q502`).
- Verified `## Approval and execution gate` includes explicit human approval, scope fence with `--scope-reason`/`--scope-ack` (no STOP-on-scope clause), honesty rule, path-scoped `aw commit 31xew-duy87` with never-push/never-tag, and conditional managed-runner vs. standalone `aw ipd finalize` ownership.
- Ran `aw ipd lint --phase author --agent` before edits (exit 0, clean) and `aw ipd lint --phase review-finalize --agent` after edits (exit 0, clean).

### Step R3

- Checked (full form, `standard` tier):
  - Default fail-closed safety: without `--skip-unsatisfiable` / `--runnable`, whole-run refusal remains mandatory and creates zero durable state; under `--skip-unsatisfiable`, every remaining structural, undetermined-action, Category A/B `run_preflight`, orchestrator-shape, red-CI, typecheck, and spec-edit gate still runs fail-closed on the narrowed queue before any durable state or agent turn.
  - Flag freeze and mutual-exclusion integrity: `--skip-unsatisfiable` / `--runnable` is `RESUME_REFUSE` so resumed runs cannot silently alter their frozen queue; combining `--skip-unsatisfiable` with `--poll-for-deps` refuses via `RunFlagRefusal` before durable state.
  - Honest frontier advertisement (`PR-003`): excluding Category A repo-wide failures, Category B item findings, non-deferred structural errors, and downstream dependents of failing items ensures the refusal footer never suggests running items that would immediately fail preflight.
  - Shell safety in copyable next command: selectors are quoted with `shlex.join(selectors)` and `pal` emits zero ANSI escapes when `color=False`.

### Step R4

- Checked: fixed-point dependency propagation, cycle-safe root-blocker traversal, orchestrator retirement semantics, compatibility with existing single-item refusal tests and hand-built unit-test dicts, `write_report` backward compatibility (byte-identical when `skipped_unsatisfiable` is absent), right-sizing (`4` E-items, `3` `scope_paths`, `standard`), `## Spec / documentation sync`, and Mermaid flowchart alignment (`technical-writing.md` requirement 12).
- Found and fixed `PR-002` (unretirable Order 00 orchestrators surviving into `runnable_frontier_ids` when Set children are blocked).
- Found and fixed `PR-003` (`direct_failing_ids` missing Category A/B `run_preflight` findings, non-deferred IPD diagnostics, and transitive dependents of failing items).
- Found and fixed `PR-004` (`_is_dispatchable_entry` hand-built unit-test dict compatibility, deferring narrowed-run `stderr` notice until after freeze-time and shape gates pass, and clarifying dispatchable root-blocker retention in `runnable_frontier_ids`).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (all three items carry valid `- Carrier-Declined:`), and all five findings (`PR-001` through `PR-005`).
- All five findings had `Overall:Low` remediation risk and were fixed in place. Recorded three evidence-backed design decisions (`D-1` through `D-3`, all `Reversible: yes`) in `### Decisions` below. No blocking or human-decision questions remain; wrote `{"questions": []}` to `.aw/state/lane-submissions/run-20261210T150254Z-1795391/04-31xew-duy87/attempt-1/outcomes/04-31xew-duy87.json`.

### Pass 2

- Re-read `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md` in full after all edits.
- Verified all 5 findings (`PR-001`..`PR-005`) are reconciled across `## Goal`, `E-01`..`E-03`, the Mermaid flowchart, `## Proposed changes`, and `V-02`, no structural metadata, heading order, `E-*`/`V-*` IDs, or execution/result states were altered, and `aw ipd lint --phase review-finalize --agent` passes clean (exit 0, 0 findings).

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | MEDIUM | IN-SCOPE | R1 / Check P / Stale backlog path in `## Goal` | `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md:12`; `.aw/records/backlog/graduated/20261126-awrunfrontier-01-97cux-jud43-runner-unsatisfiable-dep-runnable-frontier-ux.backlog.md:1-10` | `## Goal` described backlog item `97cux-jud43` as open and cited `.aw/records/backlog/open/...`, which no longer exists on disk because `97cux-jud43` moved to `graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to cite graduated backlog item `97cux-jud43` at `.aw/records/backlog/graduated/20261126-awrunfrontier-01-97cux-jud43-runner-unsatisfiable-dep-runnable-frontier-ux.backlog.md`. Recommendation strength: very strong. |
| PR-002 | HIGH | IN-SCOPE | R4 / R2 / Unretirable orchestrators surviving into `runnable_frontier_ids` | `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md:22,27,89-100`; `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:28725-28783` | Order 00 orchestrators (`action == "orchestrate"`, `dependencies == []`) survived the dependency fixed-point loop even when every child in their Set was blocked or non-dispatchable, falsely advertising an unretirable orchestrator as a non-empty runnable frontier and letting `--skip-unsatisfiable` start an orchestrator-only run instead of refusing an empty frontier. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01`, `## Proposed changes` items 1 and 2, `E-03`, and `V-02` to exclude any `action == "orchestrate"` entry from `runnable_frontier_ids` when its Set has non-runnable members in `queue` (recorded as `orchestrator_blocked_ids` / `reason="orchestrator-with-blocked-children"` without emitting a spurious dependency error on the orchestrator) and added an orchestrator-only empty-frontier test case (`D-1`). Recommendation strength: very strong. |
| PR-003 | HIGH | IN-SCOPE | R4 / R3 / Incomplete frontier exclusion for `run_preflight` and transitive structural failures | `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md:22,111-113`; `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:28264-28451,28677-28873`; `agent_workflows/run_preflight.py::PreflightReport:49-65` | `enforce_freeze_time_refusal`'s `direct_failing_ids` tracking omitted Category A repo-wide `preflight_report.repo_findings` (which make the entire frontier empty), Category B `preflight_report.item_findings` (`f.item_id`), non-deferred IPD diagnostics (`remaining_ipd_diags`, `collapsed_s408_by_orch`), and downstream queued dependents of structurally failing items. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-01` and `## Proposed changes` item 1 to collect `direct_failing_ids` from all four non-dependency failure sources (excluding `deferred_stale_orchs`), propagate exclusion to downstream dependents (and affected Set orchestrators) in the advertised frontier, and advertise an empty frontier when Category A `preflight_report.repo_findings` is non-empty (`D-2`). Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | R4 / `_is_dispatchable_entry` unit-test compatibility, `stderr` notice timing, and dispatchable root blockers | `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md:89,124-132`; `tests/test_freeze_time_refusal.py:797-805,854-864,911-923`; `agent_workflows/runner_shared.py::initial_queue_status:32329-32386` | Requiring `entry.get("status") == "queued"` unconditionally broke compatibility with hand-constructed unit-test entries lacking `"initial_status"` (e.g. `{"status": "approved", "action": "execute"}`); printing the narrowed-run `stderr` summary before `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` ran would emit a misleading notice on refused runs; and item 2 did not explicitly note that a dispatchable root blocker (such as a `to-review` plan queued for `review`) stays in `runnable_frontier_ids`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02`, Mermaid flowchart, `## Proposed changes` items 1 and 2, `E-03`, and `V-02` to use `initial_queue_status` fallback when `"initial_status"` is absent, defer the narrowed-run `stderr` notice until after `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` pass, and note retention of dispatchable root blockers (`D-3`). Recommendation strength: strong. |
| PR-005 | LOW | IN-SCOPE | Check P / Technical writing clarity | `.aw/records/plans/pending/20261210-awrunfrontier-01-31xew-duy87-group-unsatisfiable-dependency-blockers-and-add-runnable-fro.ipd.md:12,22,27` | `## Goal`, `E-01`, and `E-02` contained 75-110 word multi-clause sentences that reduced readability (`technical-writing.md` requirements 2 and 3). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split the dense paragraphs into short, complete active-voice sentences while preserving every symbol, obligation, and requirement. Recommendation strength: strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Should an Order 00 orchestrator (`action == "orchestrate"`, `dependencies == []`) stay in `runnable_frontier_ids` when its Set has blocked or non-dispatchable children in `queue`? | Exclude it from `runnable_frontier_ids` (`orchestrator_blocked_ids`, skipped with `reason="orchestrator-with-blocked-children"` when narrowing) without emitting a spurious `[RUN-DEPENDENCY-UNSATISFIABLE]` finding on the orchestrator itself. | Keep it in `runnable_frontier_ids` (rejected: falsely advertises an unretirable orchestrator as runnable and lets `--skip-unsatisfiable` start an orchestrator-only run instead of refusing an empty frontier). | `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:28725-28783`; `AGENTS.md` orchestrator retirement rules. | yes |
| D-2 | Which non-dependency freeze-time findings should exclude items from the advertised runnable frontier in `enforce_freeze_time_refusal`? | Exclude undetermined-action findings, missing-file/structural/non-IPD findings, non-deferred IPD diagnostics (`direct_failing_ipd_ids`, `remaining_ipd_diags`, `collapsed_s408_by_orch`), Category B `preflight_report.item_findings`, and their downstream queued dependents; treat Category A `preflight_report.repo_findings` as making the entire advertised frontier empty. | Exclude only direct IPD lint failures (rejected: would still advertise Category B failing items, dependents of failing items, or any item under a repo-wide Category A failure as runnable). | `agent_workflows/runner_shared.py::enforce_freeze_time_refusal:28264-28873`; `agent_workflows/run_preflight.py::PreflightReport:49-65`. | yes |
| D-3 | When should `_initialize_run_core_once` print the `--skip-unsatisfiable` narrowed-queue notice to `sys.stderr`? | Print it immediately after `enforce_freeze_time_refusal` and `enforce_orchestrator_shape_gate` pass on the narrowed queue. | Print it before `enforce_freeze_time_refusal` runs (rejected: prints a misleading narrowed-run notice when a structural or shape gate immediately refuses the run with zero durable state). | `agent_workflows/runner_shared.py::_initialize_run_core_once:49172-49183`; `31xew-duy87` `E-02` and `E-03` scenario (6). | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `go-pending-approval`
- Review depth: `standard`
