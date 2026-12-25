---
id: 31buw-sig98
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/31buw-sig98.jsonl; use `aw show 31buw-sig98`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

Running `aw agy review <spec-id>` in a repository configured with `records_backend: companion` (`public-target-private-companion`) fails with a spurious `fail-gate` even when the reviewer succeeds, and sweep retirement then removes the worktree that the run marked preserved.

```mermaid
flowchart TD
    A[Review lane moves spec to-review to reviewed] --> B[reconcile_disposition calls queue_artifact_path]
    B --> C[Resolves pre-move to-review path in companion repo]
    C --> D[resolve_companion_lane_path refuses to resurrect moved lane file]
    D --> E[staged_spec.is_file is False; falls back to companion to-review path]
    E --> F[Reads stale status to-review -> spurious fail-gate]
    F --> G[Marks item worktree-preserved]
    G --> H[teardown_review_sweep_lane destroys worktree]
```

### Defect 1: `reconcile_disposition` reads the untouched companion file after a lane move

In `agent_workflows/runner_shared.py::reconcile_disposition`, the spec review gate runs:

1. `spec_path = queue_artifact_path(source, item)` resolves the spec through `discover_specs`. Under `records_backend: companion`, `discover_specs` returns the pre-move path in the external companion repository (`records/specs/to-review/...`), because companion integration has not run yet.
2. `agent_workflows/lane_containment.py::resolve_companion_lane_path` translates that path literally to `<lane>/.aw/records/specs/to-review/...` and deliberately refuses to resurrect it because it appears in the lane staged baseline and was moved to `<lane>/.aw/records/specs/reviewed/...` by `aw specs set reviewed`.
3. Because `staged_spec.is_file()` is `False`, `reconcile_disposition` keeps `spec_path` pointing at the untouched companion file and reads `status = "to-review"`, returning `spec-review-refused` (`spec status still 'to-review' (expected 'reviewed')`) before companion integration can run.

### Defect 2: `retire_review_sweep_lane` tears down a lane after `worktree-preserved`

After the spurious `fail-gate`, `execute_item_core` logs `worktree-preserved` (`review-turn-failed`) and records the worktree path in `execution-report.md`. Immediately afterward, `agent_workflows/runner_shared.py::retire_review_sweep_lane` invokes `agent_workflows/lane_containment.py::teardown_review_sweep_lane`, which ignores item `preserved_retention_reasons` and unintegrated companion-staged edits under gitignored `.aw/records/`, classifies the lane as clean, emits `review-sweep-lane-retired`, and deletes the worktree containing the reviewer's uncommitted companion files.

## Expected behavior

1. In `agent_workflows/runner_shared.py::reconcile_disposition`, when `source` is a companion-staged lane, resolve the spec and its metadata log inside `<lane>/.aw/records/` by `id6` (finding the relocated `specs/reviewed/...` file and lane-local `meta/<id6>.jsonl`) instead of falling back to the unintegrated companion repository path.
2. In `agent_workflows/lane_containment.py::teardown_review_sweep_lane` (and `inventory_lane`), refuse teardown when any participating item recorded `preserved_retention_reasons` or when the lane holds unintegrated companion-staged modifications under `<lane>/.aw/records/`.

## Acceptance criteria

- Regression test in a `public-target-private-companion` fixture verifying `reconcile_disposition` returns `reviewed` when a review lane relocates a spec from `to-review/` to `reviewed/` and writes `.aw/records/reviews/*.review.md` plus `.aw/records/meta/<id6>.jsonl` inside `<lane>/.aw/records/`, allowing companion integration to land cleanly.
- Regression test verifying `teardown_review_sweep_lane` preserves the worktree when a participating review item is marked `worktree-preserved` (`review-turn-failed`) or holds unintegrated companion-staged `.aw/records/` edits.
