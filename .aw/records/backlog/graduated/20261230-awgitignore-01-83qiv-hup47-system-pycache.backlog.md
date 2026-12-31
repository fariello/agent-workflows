---
id: 83qiv-hup47
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/83qiv-hup47.jsonl; use `aw show 83qiv-hup47`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

# Backlog: Re-ignore `__pycache__/` and `*.pyc` under `.aw/system/` after `!/system/**` in `.aw/.gitignore`

## Observed problem

Running bare `python3 -m pytest` imports `.aw/system/workflows/assess/tools/scan_secrets.py` and `.aw/system/workflows/setup-repo/tools/normalize_plan_names.py`, writing bytecode files under `.aw/system/workflows/assess/tools/__pycache__/` and `.aw/system/workflows/setup-repo/tools/__pycache__/`. Although root `.gitignore` ignores `__pycache__/` and `*.pyc`, `.aw/.gitignore` contains `!/system/**`, which un-ignores those bytecode paths (confirmed by `git check-ignore -v`).

As a result, `git status` reports untracked `__pycache__/` directories after a test run, and `aw commit` emits an advisory `[error] check.scope-drift` warning naming those `.pyc` files as out-of-scope changes (observed during execution of IPD `25moy-rex59`).

## Acceptance criteria

- Re-ignore `__pycache__/` and `*.pyc` under `.aw/system/` after `!/system/**` in `.aw/.gitignore` (and its installer template in `agent_workflows/engine.py`, if generated there).
- Verify `git check-ignore -v .aw/system/workflows/assess/tools/__pycache__/scan_secrets.cpython-314.pyc` matches an ignore rule rather than `!/system/**`.
- Add a behavioral test confirming Python bytecode under `.aw/system/workflows/` is ignored by Git and does not trigger `check.scope-drift` on `aw commit`.
