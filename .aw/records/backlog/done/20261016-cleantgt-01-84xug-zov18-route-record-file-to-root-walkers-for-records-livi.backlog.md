---
id: 84xug-zov18
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/84xug-zov18.jsonl; use `aw show 84xug-zov18`; agents read .aw/AGENT_QUICKSTART.md -->
Record-file-to-root walkers (`artifact_core.repo_root_of`, `specs._repo_root_of`, `status_set._repo_root_of`, `record_placement._find_repo_root`, `ipd_lint.lint_file`, `orchestrator_readiness.run_coverage`, `check_engine._identity_rename_hint`) climb parent directories looking for `.aw`, `.agents`, or `.git`. When records live under `AW_HOME/projects/<id>/records/` (e.g. clean-target mode with `records_backend: home`), climbing upward from a record file does not encounter the target repository root. They need a mechanism to reverse-map or resolve the owning repository root when starting from a record path under `AW_HOME`.

## Summary

route record-file-to-root walkers for records living under AW_HOME
