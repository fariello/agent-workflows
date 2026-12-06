---
id: 88kev-rur17
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/88kev-rur17.jsonl; use `aw show 88kev-rur17`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

tests/support.py::init_repo sets git config --local user.name Test. agent_workflows/leak_sanitizer.py::derive_warn_tokens derives derived:Test because _GENERIC_DERIVED_TOKENS omits test/tester/test user, causing artifact_meta.validate_new_events (via _writer_ruleset) to refuse titles/messages containing Test (observed in tests/test_generators_writing_standard_pointer.py::test_specs_new_writing_standard_pointer). IPD 11cex-suw20 filtered synthetic test git identities in artifact_meta._writer_ruleset to stay in scope; consider hoisting generic test tokens into leak_sanitizer._GENERIC_DERIVED_TOKENS or adjusting init_repo.

## Summary

Generic test git identity tokens like Test collide with artifact_meta._writer_ruleset when leak_sanitizer._GENERIC_DERIVED_TOKENS omits them
