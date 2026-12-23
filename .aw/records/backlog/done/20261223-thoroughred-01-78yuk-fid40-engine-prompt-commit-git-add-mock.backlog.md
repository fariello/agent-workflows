---
id: 78yuk-fid40
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/78yuk-fid40.jsonl; use `aw show 78yuk-fid40`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Set testeff3 Order 01 (45yiv-pej81, commit af3ea9ad7) replaced per-path engine.git_add_optional calls in agent_workflows/engine.py::prompt_and_run_commit with _git_add_optional_batch. This bypasses mock.patch.object(engine, 'git_add_optional', ...) in tests/test_install_commit.py::test_prompt_and_run_commit_skips_gitignored_untracked_path_without_failing, causing stage_ignored.txt to be staged and committed and failing make test-all.
