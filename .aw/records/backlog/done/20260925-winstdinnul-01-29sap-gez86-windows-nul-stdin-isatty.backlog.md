---
id: 29sap-gez86
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/29sap-gez86.jsonl; use `aw show 29sap-gez86`; agents read .aw/AGENT_QUICKSTART.md -->
Found while fixing Windows CI (tests/__init__.py now wraps stdin on win32 so the suite is not fooled). On Windows, NUL is a character device, so sys.stdin.isatty() returns True when stdin is redirected from NUL. git_commit_helper._is_interactive, specs.run_set (which grants --by-human attestation) and status_set trust sys.stdin.isatty() alone. Effect: a Windows invocation run with '< NUL' may treat the human-only approval gate as satisfied, or print an interactive prompt into --json output. engine.is_interactive_session already checks GetConsoleMode and could be reused.

## Summary

Windows: stdin redirected from NUL reports isatty() True, so human-only gates and prompts treat a non-interactive run as interactive
