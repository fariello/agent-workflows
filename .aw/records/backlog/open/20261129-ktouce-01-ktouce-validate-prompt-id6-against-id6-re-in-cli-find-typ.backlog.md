- Id: ktouce
- Status: open
- Set: ktouce
- Work-Kind: bug
- Priority: high
- Summary: Validate prompt id6 against ID6_RE in cli._find_type_records before rendering
- Short-Description: Validate prompt id6 against ID6_RE in cli._find_type_records before rendering
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-11-29 created (aw backlog): Validate prompt id6 against ID6_RE in cli._find_type_records before rendering

Observed during unmarked test Batch U04 (qh6a6q) inside .aw/system/cutover/metastore-code.cutover.patch. In agent_workflows/cli.py::_find_type_records, the post-cutover generic branch reads raw_id from artifact_meta.read_text without checking artifact_core.ID6_RE.fullmatch(raw_id), unlike the pre-cutover _find_prompt_id6 helper and cli.py::run_describe. As a result, a staged prompt carrying a malformed id token such as 'prnot-' prints 'prnot-' in the id6 column instead of falling back to filename_slot_id6 and rendering '-'. Reproduces on a minimal schema-2 fixture and blocks tests/test_find_prompts_lane_status.py::test_prompt_id6_rendered_for_existing_fixture_prompts.
