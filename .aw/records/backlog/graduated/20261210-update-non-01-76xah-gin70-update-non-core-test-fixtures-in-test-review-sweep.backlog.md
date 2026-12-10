---
id: 76xah-gin70
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/76xah-gin70.jsonl; use `aw show 76xah-gin70`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Summary

Update two non-core test suites whose fixtures predate the isolated overlapping-dirty-path and `HEAD`-status-drift preflight gates added by implementation plan `39teh-xoj62` (under specification `50wuq-buw14` R5.4):

1. `tests/test_review_sweep_lane_refusal_isolation.py::test_deferred_review_is_parked_next_review_lands_and_retry_integrates` (`oc` and `agy`): the test dirties `plans[0]` in `main` before calling `execute_item` to trigger an integration-time `merge-retry` deferral. Under `39teh-xoj62`, `execute_item_core` now refuses unconsented pre-launch overlapping dirt on isolated review items (`fail-gate`). Pass `"allow_dirty_base": True` in `state["options"]` (since `--allow-dirty-base` does not waive the integration-time `dirty_tree_overlap` refusal) or dirty `plans[0]` during the fake review turn so the test exercises integration-time deferral as intended.
2. `tests/test_prompt_runner.py::test_type_prompt_all_and_named_selectors_and_mismatch_refusal` and `tests/test_prompt_runner.py::test_mixed_type_gate_with_prompts_and_resolve_selected_artifact_paths` (`oc` and `agy`): both tests initialize a Git repository with an initial `HEAD` commit, write uncommitted new prompt, plan, and specification files without committing them, and then invoke `initialize_run(..., --prepare-only)`. Under `39teh-xoj62`, `enforce_overlapping_dirty_base_gate` fails closed unconditionally when isolated artifacts are absent at `HEAD`. Commit the seeded artifacts in those fixtures before invoking `initialize_run`.

## Acceptance criteria

- Both parametrized test functions in `tests/test_review_sweep_lane_refusal_isolation.py` and `tests/test_prompt_runner.py` pass under `python3 -m pytest` on `oc` and `agy`.
