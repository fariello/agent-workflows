---
id: 40puz-wod72
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/40puz-wod72.jsonl; use `aw show 40puz-wod72`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

During run-20261222T023343Z-432420 (Set awfed), plan 71nib-dif59 failed merge-gate type checking with '[Errno 28] No space left on device' even though /tmp had 48 GB free, because /tmp tmpfs hit 100% inode usage (1,048,450 / 1,048,576 inodes; 126 free). Top offenders measured across 47,288 /tmp entries were 36,826 uncleaned tmpXXXXXXXX directories containing .aw (670,213 inodes), 3,100 aw_depgate_* directories (153,334 inodes, from tests/test_ipd_dependency_statement_gate.py), 4,745 aw_depchk_* directories (73,986 inodes, from tests/test_ipd_dependency_check.py), and 1,790 aw_depgate_inst_* directories (50,357 inodes, from tests/test_ipd_dependency_statement_gate.py), plus template temp directories (aw_installed_tpl_*, aw_seeded_template_*, aw-test-home-*, etc.). Audit test files using tempfile.mkdtemp without guaranteed teardown (addCleanup, TemporaryDirectory, or tmp_path) so pytest suites clean up after themselves and long runner sessions cannot exhaust /tmp inodes.
