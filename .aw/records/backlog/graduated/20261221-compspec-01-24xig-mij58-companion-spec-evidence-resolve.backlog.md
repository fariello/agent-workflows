---
id: 24xig-mij58
status: graduated
---
<!-- aw-managed: metadata lives in .aw/records/meta/24xig-mij58.jsonl; use `aw show 24xig-mij58`; agents read .aw/AGENT_QUICKSTART.md -->

> Write and proofread this backlog item per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Problem

When a specification lives in a companion-records repository (`<companion>/records/specs/...`), `agent_workflows/specs.py::_spec_repo_root` falls back to the companion repository root instead of resolving the owning target repository through `agent_workflows/project_context.py::record_owner_root`. In addition, `agent_workflows/specs.py::_evidence_resolvable` joins `repo_root / evidence` directly and checks for `.aw/records/plans/executed` in that string instead of resolving logical `.aw/records/...` paths through the companion records root.

As a result, `aw specs set implemented --evidence .aw/records/plans/executed/...` and deterministic specification auto-closeout refuse companion-repository specifications even when the executed Implementation Plan Document (IPD) exists in the companion repository.

## Expected outcome

- `agent_workflows/specs.py::_spec_repo_root` resolves companion-repository record paths back to their owning target repository (or accepts an explicit repository root).
- `agent_workflows/specs.py::_evidence_resolvable` resolves logical `.aw/records/plans/executed/...` citations through the companion records root and accepts executed IPDs stored in companion repositories.

## Acceptance criteria

- Behavioral tests prove `aw specs set implemented --evidence .aw/records/plans/executed/...` and `runner_shared.process_autoclose` mark a companion-repository specification `implemented` and commit only touched paths in the companion repository without advancing target-repository `HEAD`.
- Invalid, non-executed, or path-traversing `--evidence` arguments continue to fail closed.
