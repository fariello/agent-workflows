---
id: 18bem-heb92
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/18bem-heb92.jsonl; use `aw show 18bem-heb92`; agents read .aw/AGENT_QUICKSTART.md -->
Restore deleted CLI quality and conformance gates (tests/test_cli_quality_gates.py and tests/test_cli_conformance_matrix.py, removed by 19313eed; see audit 71yur-set87) so tests/conformance_matrix.py and twelve goldens under tests/fixtures/conformance_goldens/ are exercised again (F-04). Refresh unrelated stale remediation strings in check_findings.human.golden (F-05).

## Summary

Restore deleted CLI conformance test gates and refresh stale goldens
