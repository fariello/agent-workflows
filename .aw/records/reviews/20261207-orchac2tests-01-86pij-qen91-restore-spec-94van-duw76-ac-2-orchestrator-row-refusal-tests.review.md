---
subject: 86pij-qen91
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/86pij-qen91.jsonl; use `aw show 86pij-qen91`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 86pij-qen91

## Subject-Path

.aw/records/plans/pending/20261207-orchac2tests-01-86pij-qen91-restore-spec-94van-duw76-ac-2-orchestrator-row-refusal-tests.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-07 at `simple` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). The target test file (`tests/test_orchestrator_row_grammar_source.py`), production linter (`agent_workflows/ipd_lint.py`), artifact ID validator (`agent_workflows/artifact_core.py`), approved specification `94van-duw76` (AC-2 and AC-9), and graduated backlog item `82mev-puj97` were verified directly from repository files and narrow read-only probes. Three findings (`PR-001`..`PR-003`) were identified, all with `Low` overall remediation risk, and fixed in place across the plan. Zero blocking open questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal`, `## Findings`, `## Scope check`, `## Approval and execution gate` | Described backlog `82mev-puj97` as `"open"` at `.aw/records/backlog/open/...` and used legacy `- Scope-Paths:` wording | Describes `82mev-puj97` as `graduated` at `.aw/records/backlog/graduated/20261025-specaudit-01-82mev-puj97-94van-duw76-tests-and-ac9.backlog.md` and normalizes `scope_paths` | Check P & Check Q (`PR-003`) |
| `E-01` items 1 & 4, `E-02` item 1, `## Project conventions discovered`, `V-01`, `V-02` | Prescribed invalid canonical 10-character IDs (`"12abc-def34"` and `"99zzz-zzz99"`) that fail `ARTIFACT_ID_PATTERN` CVC-CVC validation, and omitted child-table `Depends on` cell guidance (`none` or numeric Order tokens) | Replaces with verified valid CVC-CVC canonical IDs (`"12bab-def34"` and `"99zaz-zaz99"`) and notes valid child-table `Depends on` cells (`none` or numeric Order tokens) so `parse_child_table` succeeds | Check Q (`PR-001`) |
| `E-01`..`E-03`, `V-01`..`V-03` | Hardcoded `-k "test_01 or ..."` / `-k "test_06 or ..."` / `-k "test_09"` test function names as V-item bars | Treats `test_05`..`test_09` as non-binding suggested names and runs `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -v` verifying pinned behaviors and assertion mechanisms | Re-derivation convention (`PR-002`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/86pij-qen91.jsonl` (`plan_role: child`, `order: 1`, `set: orchac2tests`, `from_backlog: 82mev-puj97`, `from_spec: 94van-duw76`, `item_dependencies: none`, 1 `scope_paths` entry `tests/test_orchestrator_row_grammar_source.py`), plan file (4 `E-*` items in 1 task group, 4 `V-*` items).

1. No — edits only one test module (`tests/test_orchestrator_row_grammar_source.py`); changes no spec, CLI option, output format, file format, configuration key, or production code.
2. No — does not touch code guarding private data, commits, worktree isolation, merges to main, or the sandbox.
3. No — focused 4-item test-only plan in 1 task group touching 1 file.
4. Yes — `scope_paths` declares `tests/test_orchestrator_row_grammar_source.py`.
5. No — adding regression tests to a single test file is trivially reversible and cannot lose data or break production behavior.

Tier: `simple`.

### Step Q

- Checked: `tests/test_orchestrator_row_grammar_source.py` (full file L1-139), `agent_workflows/ipd_lint.py` (`ORCH_ROW_GRAMMAR`, `ORCH_ROW_CHILD_UNKNOWN`, `ORCH_ROW_STATUS_UNKNOWN`, `ORCH_ROW_NO_DEPENDS`, `ORCH_ROW_CANONICAL`, `ORCH_ROW_INVARIANT`, `ORCH_ROW_NO_DELETION`, `ORCH_ROW_REMEDIES`, `C_ORCH_ROW`, `_ORCH_ROW_BLOCKING_CHECKPOINTS`, `orchestrator_row_conformance` L3000-3149, `check_orchestrator_rows` L3152-3167), `agent_workflows/artifact_core.py::is_valid_artifact_id`, spec `94van-duw76` (Section 6 AC-2 L419-422 and AC-9 L440-446), backlog `82mev-puj97` (`graduated`), and live read-only behavioral probes of `orchestrator_row_conformance` and `lint_text` across all three blocking checkpoints (`review-finalize`, `pre-execution`, `pre-transition`).
- Risk assessment: Adding tests to `tests/test_orchestrator_row_grammar_source.py` cannot break production behavior, and existing positional callers of `_check_orchestrator_row_conformance(row)` are preserved by default keyword parameters. However, probing the plan's prescribed fixture IDs exposed a blocker (`PR-001`): `"12abc-def34"` and `"99zzz-zzz99"` fail CVC-CVC `ARTIFACT_ID_PATTERN` validation (`ORCH_ROW_NOT_TYPED` instead of conforming / `ORCH_ROW_CHILD_UNKNOWN`), and putting `"E-01"` into the child table's `Depends on` column triggers `ORCH_ROW_TABLE_UNUSABLE`. Also fixed binding `-k` test-name V-bars (`PR-002`) and the stale `backlog/open/` path (`PR-003`).

### Step S5

- Checked: Pre-existing `OQ-01` (already `- Blocking: no`, `- Status: resolved` by author with verified repository evidence) and all three review findings (`PR-001`..`PR-003`, all `Low` overall Remediation Risk and fixed in place). Zero open or deferred findings remain; zero human decisions required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | BLOCKER | IN-SCOPE | Check Q / R2 Executability | `agent_workflows/ipd_lint.py::ORCH_ROW_GRAMMAR`, `agent_workflows/artifact_core.py::is_valid_artifact_id`, plan `E-01` items 1 & 4 (`L24,L28`), `E-02` item 1 (`L35`), `## Project conventions discovered` (`L76`), `V-02` (`L161`) | Both prescribed canonical 10-character ID examples (`"12abc-def34"` and `"99zzz-zzz99"`) fail CVC-CVC `ARTIFACT_ID_PATTERN` validation (`is_valid_artifact_id == False`). Probing `orchestrator_row_conformance` with `"99zzz-zzz99"` returns `ORCH_ROW_NOT_TYPED` with `('', '', 'none')` instead of `ORCH_ROW_CHILD_UNKNOWN`, guaranteeing test failure if executed as written. In addition, `E-01` item 1 omitted noting that child-table `Depends on` cells must stay `none` (or numeric Order tokens) rather than `"E-01"` so `parse_child_table` does not emit `ORCH_ROW_TABLE_UNUSABLE`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `"12abc-def34"` with verified valid CVC-CVC ID `"12bab-def34"` and `"99zzz-zzz99"` with verified valid CVC-CVC ID `"99zaz-zaz99"` across `E-01`, `E-02`, `## Project conventions discovered`, `V-01`, and `V-02`, and specified `none` (or numeric Order tokens) for the child-table `Depends on` column in `E-01` item 1 (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | R2 Re-derivation Convention | Plan `V-01` (`L156`), `V-02` (`L161`), `V-03` (`L166`), `steps/r2-executability.md:67` | `V-01`, `V-02`, and `V-03` used hardcoded `-k` test function name filters (`-k "test_01 or ..."` / `-k "test_06 or ..."` / `-k "test_09"`) as V-item bars rather than demanding the pinned behaviors and mechanisms with non-binding test-name pointers. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `V-01`..`V-03` to run `python3 -m pytest tests/test_orchestrator_row_grammar_source.py -v` verifying the pinned behaviors and assertion mechanisms, and made `test_05`..`test_09` non-binding examples in `E-01`..`E-03` (recommendation strength: strong). |
| PR-003 | LOW | IN-SCOPE | Check P / R1 References | `.aw/records/backlog/graduated/20261025-specaudit-01-82mev-puj97-94van-duw76-tests-and-ac9.backlog.md:1-4`, plan `## Goal` (`L12`), `## Findings` (`L86`), `## Scope check` (`L129`), `## Approval and execution gate` (`L180`) | `## Goal` described backlog item `82mev-puj97` as `"open"` at `.aw/records/backlog/open/...` although it is now `graduated` at `.aw/records/backlog/graduated/...`; three sections also referred to legacy `- Scope-Paths:` instead of `scope_paths`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to `graduated` with the `.aw/records/backlog/graduated/` path and normalized `scope_paths` across `## Findings`, `## Scope check`, and `## Approval and execution gate` (recommendation strength: strong). |
