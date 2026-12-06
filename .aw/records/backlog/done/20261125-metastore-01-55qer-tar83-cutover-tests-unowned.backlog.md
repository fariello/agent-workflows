---
id: 55qer-tar83
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/55qer-tar83.jsonl; use `aw show 55qer-tar83`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

Found by 70pav-qiq66 (run run-20261125T162650Z-1337442, attempt 1) in a scratch worktree holding HEAD c7eed9a50 plus both cutover patches (docs base tree f88e0ca4f).

Observed: on the switched tree every test import fails at tests/record_builder.py:103 (artifact_meta._LEGACY_BULLET_LABEL raises AttributeError, reached through tests/support.py:34). The code patch removes LegacyRender, LegacyTarget, render_legacy_text, set_legacy_bullet_line, _LEGACY_BULLET_LABEL, _format_legacy_value, _RESEARCH_YAML_KEY, _format_yaml_value and _PROMPT_COMMENT_KEY. They are still used by tests/record_builder.py, tools/fixture_codemod.py:1094 and 31 test modules (for example tests/test_artifact_meta_legacy_write.py with 23 uses).

Measured: with the builder kept on the legacy format via copies of the removed helpers, the switched tree gives 567 failed, 2348 passed, 1 skipped, 66 errors across 71 modules. The failures are 385 schema-1 refusals (the builder writes bullet records, so the fixture repo reads as unmigrated), about 131 assertion failures, 104 removed-API errors and 6 DriverError. Builder usage the log switch must handle: text_only=True 1692 calls in 311 files (about 700 written to disk by the caller afterwards, which a log-format reader cannot see without a meta/<id6>.jsonl), raw_fields= 442, history= 796.

Cause: 70pav-qiq66 was sized as five small steps on the premise that only the builder and a few exact-spelling rows change. The removed API and the text_only write-then-read pattern make the switch a suite-wide conversion. 20tij-xaq19 (build_skeleton still emits bullets and the history H2; ipd_lint is not log-aware) also blocks any log-format plan builder that must lint as conforming.

Fix: split the work into child plans of the metastore Set ordered before 45mih-hop53: fix 20tij-xaq19 first; then decide what text_only means in the log format (for example create through artifact_meta.create in a throwaway repo and return the mirror plus body, or route lint_text callers to a file form); then convert the builder, fixture_codemod and the 71 failing modules in batches, each batch adding its hunks to .aw/system/cutover/metastore-code.cutover.patch. Per-module failure counts are in the 70pav-qiq66 attempt-1 lane submission evidence/failing-modules.txt.

## Summary

Metastore cutover code patch removes the legacy bullet API that tests/record_builder.py, tools/fixture_codemod.py and 31 test modules still call; no metastore child owns converting them
