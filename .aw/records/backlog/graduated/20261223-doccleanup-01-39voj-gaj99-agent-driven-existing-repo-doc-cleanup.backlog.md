---
id: 39voj-gaj99
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/39voj-gaj99.jsonl; use `aw show 39voj-gaj99`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

# Add agent-driven cleanup workflow for customized or legacy docs in existing `aw` repositories

## Problem

When `aw install` upgrades an existing repository (such as across dozens of active consumer repositories), it replaces the managed `AGENTS.md` block and upgrades every unmodified stock README whose hash appears in `agent_workflows/engine.py::RETIRED_SCAFFOLD_README_HASHES` and sibling `RETIRED_*_README_HASHES` sets. However, any `.aw/records/*/README.md` or historical documentation file that was customized by hand or predates hash tracking is preserved untouched so user content is not overwritten. Over time, those preserved files accumulate stale `.agents/` paths, removed filenames, and outdated guidance, leaving older installed repositories visibly inconsistent with fresh installs.

## Workflow flow

```mermaid
flowchart TD
    A["Run aw doctor on existing repo"] --> B{"Customized or legacy doc drift found?"}
    B -->|No| C["Repo matches fresh-install baseline"]
    B -->|Yes| D["Launch guided agent-driven cleanup workflow"]
    D --> E["Inspect each stale link or legacy section against live repo and current templates"]
    E --> F{"Safe mechanical update or user choice?"}
    F -->|Mechanical| G["Update path or sync stock section while preserving repo-specific notes"]
    F -->|Ambiguous| H["Ask maintainer via /aw-askme before editing"]
    G --> I["Verify aw doctor --json reports 0 doctor.dangling-doc-reference findings"]
    H --> I
```

## Requirements

1. **Detect parity drift cleanly**: Extend `agent_workflows/doctor.py` (and `/aw-setup-repo` conformance checks in `.aw/system/workflows/setup-repo/setup-repo.md`) to distinguish unmodified retired stock READMEs (upgradable via `aw install`) from customized or legacy-diverged READMEs that contain stale links or legacy `.agents/` references.
2. **Agent-driven cleanup workflow**: Provide a guided, idempotent cleanup workflow (either a dedicated workflow or an opt-in mode of `/aw-setup-repo` / `aw doctor`) that inspects each flagged doc in an existing repository, updates broken or legacy paths to their real current targets, reconciles outdated boilerplate with the current templates in `.aw/system/workflows/templates/` without discarding repository-specific project notes, and asks the maintainer via `/aw-askme` whenever a customized section has ambiguous intent.
3. **Safety and verification**: Keep `aw install` strictly non-destructive on customized user files. Require the cleanup workflow to run inside git-tracked diff review (never silently discard custom content) and verify that `aw doctor --json` reports zero `doctor.dangling-doc-reference` findings after cleanup.

## Acceptance criteria

1. On a repository fixture containing customized `.aw/records/*/README.md` files with stale `.agents/` links and outdated boilerplate, `aw doctor --json` classifies the drift clearly and points to the cleanup procedure.
2. Running the cleanup procedure updates stale links and legacy boilerplate while preserving repository-specific notes, leaving `aw doctor --json` with zero `doctor.dangling-doc-reference` findings.
3. Running the cleanup procedure a second time produces zero changes (idempotent).
4. Bare `python3 -m pytest`, `python3 -m mypy agent_workflows`, and `aw check --agent` pass with zero failures.
