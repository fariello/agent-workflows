---
id: 30vot-sew21
status: done
---
<!-- aw-managed: metadata lives in .aw/records/meta/30vot-sew21.jsonl; use `aw show 30vot-sew21`; agents read .aw/AGENT_QUICKSTART.md -->
## Summary

a subprocess CLI test in a lane imports the main checkout unless it pins PYTHONPATH, and only one test file does

## What is wrong

The repository is installed EDITABLE, so the `.pth` names an ABSOLUTE path to the main checkout. A
test that shells out with `[sys.executable, "-m", "agent_workflows", ...]` from a lane worktree
therefore imports the MAIN checkout's modules, and every CLI-level assertion in it measures code the
change under test never touched.

`tests/test_awnaming_grammar_and_producers.py` already knows this and documents it verbatim: its
`SetAssignOrderTests._run_cli` prepends `REPO_ROOT` to `PYTHONPATH` with the comment "Measured while
executing 23tub-baq26 ... a CLI-level assertion silently tests code the change never touched". But the
SHARED fixture in the same file, `_RepoBackendCLIFixture._run_cli`, does NOT pin it, and neither do
the other subprocess-CLI call sites elsewhere in the suite.

## Why it matters, measured

Hit twice while executing plan `90noc-joc23` (2026-09-23). First, an interactive check of the new
`aw check --strict-setid-length` flag reported `unrecognized arguments` because the `aw` entry point
resolved to the main checkout, which does not have the flag; the flag was in fact registered
correctly. Second, the same effect would have made the new authoring-guard tests pass vacuously had
they used the unpinned shared fixture, so they define their own pinned runner instead. A test that
passes against the wrong tree is worse than no test.

## Suggested direction (not a design decision)

Pin `PYTHONPATH` in ONE place (the shared fixture, or a `tests/support` helper every subprocess CLI
test uses) rather than per test class, so a new CLI test cannot forget. It is a no-op when the suite
runs from the main checkout, which is why the omission is invisible there and only bites in a lane.
