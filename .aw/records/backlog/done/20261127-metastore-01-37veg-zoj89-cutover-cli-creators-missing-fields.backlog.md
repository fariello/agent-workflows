---
id: 37veg-zoj89
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/37veg-zoj89.jsonl; use `aw show 37veg-zoj89`; agents read .aw/AGENT_QUICKSTART.md -->
> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

In .aw/system/cutover/metastore-code.cutover.patch, four CLI creating commands omit registry fields that legacy format inferred from H1 or filenames: ipd_authoring.py::run_scaffold omits title; specs.py::run_new omits set and order; releases.py::_create_release_via_meta omits title, set, and order; prompts.py::run_new omits order. Because post-cutover artifact_meta.read reads only meta/<id6>.jsonl, these fields return None and break tests/test_record_builder_slow.py::RecordBuilderParityTests.

## Summary

Post-cutover CLI creators (ipd_authoring, specs, releases, prompts) omit title, set, or order in artifact_meta.create fields
