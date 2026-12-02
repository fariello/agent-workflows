- Id: g3ovsb
- Status: done
- Graduated-To: metastore
- Set: metastore
- Work-Kind: bug
- Priority: high
- Summary: Convert tests/test_show_history_renamed_citations.py to log format in metastore-code.cutover.patch
- Short-Description: Convert tests/test_show_history_renamed_citations.py to log format in metastore-code.cutover.patch
- Blocks-Release: next

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Workflow history
- 2026-12-02 done (aw backlog): closed by aw agy run: IPD 696d5y executed (every IPD carrier is executed and this run executed .aw/records/plans/executed/20261201-metastore-347-696d5y-convert-test-show-history-renamed-citations-to-log-format-in.ipd.md); evidence .aw/records/plans/executed/20261201-metastore-347-696d5y-convert-test-show-history-renamed-citations-to-log-format-in.ipd.md
- 2026-12-02 graduated (aw set): Graduated to metastore Order 347 (696d5y)
- 2026-12-02 created (aw backlog): Convert tests/test_show_history_renamed_citations.py to log format in metastore-code.cutover.patch

Observed during rehearsal plan 5qyba0 (run-20261201T214211Z-960006) on the patched schema-2 clone: 10 of 15 tests in tests/test_show_history_renamed_citations.py fail in both the bare core gate and make test-all with ValueError/exit 2 (invalid record hx0001: orphan: no metadata log meta/hx0001.jsonl). Plan i7wzcf added this test module to main after plan x1mmdp froze test conversions in .aw/system/cutover/metastore-code.cutover.patch. Helper _write_citer writes a legacy bullet-block fixture with RecordBuilder().plan(..., text_only=True) without a companion meta/hx0001.jsonl log, and test_unmigrated_legacy_repo_history_renders_verbatim expects schema-1 legacy bullet reading on a repository with no meta/ directory. Convert tests/test_show_history_renamed_citations.py inside .aw/system/cutover/metastore-code.cutover.patch (rebased cleanly under ruff 0.4.4) so _write_citer writes a schema-2 log-format fixture with imported legacy history events and test_unmigrated_legacy_repo_history_renders_verbatim tests verbatim rendering on a schema-2 repository with no rename events (or explicit schema-1 refusal), bringing all 15 tests to pass on the switched tree.
