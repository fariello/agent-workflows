---
id: 19wag-goh32
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/19wag-goh32.jsonl; use `aw show 19wag-goh32`; agents read .aw/AGENT_QUICKSTART.md -->
Measured at HEAD 2a22b4ae2 while authoring plan 12xoj-nar57 (from backlog 14dup-feb55). Plan 12xoj-nar57 fixes the argparse-level refusal path CLI-wide and the four MISSING-REQUIRED handler refusals that the 99zab-zog87 mutation sweep hits (backlog new --priority/--work-kind and --summary, specs new --title, prompts new --slug). It deliberately does NOT convert the OTHER early refusals in the same handlers, which remain silent or non-JSON under --agent: (1) aw specs new --title x --date bad --agent exits 2 with 0 stdout bytes; (2) aw backlog new --priority low --work-kind bug --summary 'bad<newline>summary' --agent exits 2 with empty stdout, and tests/test_backlog_descriptive_safety.py test_agent_mode_refusal_shape currently PINS out == '' for that case, so the fix must change that assertion; (3) aw ipd scaffold --kind child --title '' --set x --order 1 --priority low --work-kind bug --agent prints the human line 'error: --title is required' to STDOUT, which is neither empty nor a valid record (ipd_authoring.run_scaffold uses print, not stderr). The remedy is to route each through the shared refusal emitter 12xoj-nar57 introduces (renderers.emit_usage_refusal). Gate a complete fix with a behavioral sweep that drives each refusal branch under --agent rather than a hand list.

## Summary

handler-level early refusals in backlog new, specs new, prompts new and ipd scaffold still emit no aw.agent/v1 record under --agent
