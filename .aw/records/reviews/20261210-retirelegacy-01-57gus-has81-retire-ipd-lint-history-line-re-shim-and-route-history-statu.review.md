---
subject: 57gus-has81
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/57gus-has81.jsonl; use `aw show 57gus-has81`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 57gus-has81

## Subject-Path

.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-10 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, `findings: 0`). All cited files, symbols, records, grep claims, corpus lint (`aw ipd lint --all`), and `artifact_meta.read_text` vs. `artifact_meta.history_section_lines` fence-awareness behaviors were verified directly. Four findings (`PR-001` BLOCKER, `PR-002` BLOCKER, `PR-003` MEDIUM, `PR-004` MEDIUM) were identified and fixed in place. Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
| --- | --- | --- | --- |
| `## Goal` (`L12`) | Cited backlog `67nes-xiw49` under `.aw/records/backlog/open/` | Updated path to `.aw/records/backlog/graduated/20261124-retirelegacy-01-67nes-xiw49-ipd-lint-history-line-re-survives-as-the-non-regex.backlog.md` | Fix stale pre-graduation backlog path (`PR-003`) |
| `E-02` step 2 (`L42-L43`), `## Project conventions discovered` (`L79`), Mermaid diagram (`L108`, `L118`), `## Proposed changes` item 2 (`L131`), `## Deferred / out of scope` (`L142`), `V-02` (`L175`) | Routed `check_engine._has_matching_history_line` through `artifact_meta.read_text(text).history_events` and claimed `_history_block` is fence-aware | Routed `_has_matching_history_line` through fence-aware `artifact_meta.history_section_lines(text)` into `_has_matching_history_row`, documented why `_history_block` is not fence-aware, and swept diagram and prose | Fix broken fence-exclusion behavior that contradicted `E-02` step 3 (`PR-001`) |
| `E-04` step 1 (`L66`), `E-04` Expected outcome (`L73`), `## Proposed changes` item 4 (`L133`), `## Required tests / validation` (`L154`), `V-04` (`L185`) | Demanded `git grep ... -- agent_workflows/ tests/ docs/ tools/` exit `1` with zero matches across `tests/` | Split audit into zero matches (`exit 1`) in `agent_workflows/ docs/ tools/` and only the negative `not hasattr(ipd_lint, ...)` assertions in `tests/test_history_order.py` | Resolve self-contradiction with `E-03` step 4 (`PR-002`) |
| `E-04` step 6 (`L71`), `V-01`..`V-04` (`L170-L185`) | Demanded globally clean `git status --short` after committing only the five `scope_paths` | Narrowed commit verification to `git show --stat --oneline -1` plus empty `git status --short -- <five scope_paths>` and added execution-time re-derivation wording across `V-01`..`V-04` | Avoid unsatisfiable global cleanliness check in-progress / shared checkout and enforce Check R2 re-derivation rule (`PR-004`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
| --- | --- | --- | --- | --- | --- |
| (none) | (none) | No unresolved proofreading ambiguities remain. | None | None | very strong |

### Step T

- Checked: `.aw/records/meta/57gus-has81.jsonl` (`plan_role: child`, `order: 1`, `set: retirelegacy`, `from_backlog: 67nes-xiw49`, `item_dependencies: none`, `priority: low`, `work_kind: followup`, `highest_e_allocated: "04"`, 5 `scope_paths`: `agent_workflows/artifact_meta.py`, `agent_workflows/check_engine.py`, `agent_workflows/ipd_lint.py`, `tests/test_artifact_meta_legacy.py`, `tests/test_history_order.py`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 0 open questions).

1. Yes - adds a new public helper `agent_workflows/artifact_meta.py::history_record_status_token`, retires `agent_workflows/ipd_lint.py::_HISTORY_LINE_RE` and `_LegacyHistoryLineMatcher`, and changes how `check_engine` and `ipd_lint` parse legacy workflow-history status tokens.
2. No - does not touch code guarding private data, git commits, worktree isolation, merges to `main`, or the sandbox (touches internal metadata/lint/check-engine parsing only).
3. No - focused 4-item cleanup across 5 declared `scope_paths` in a single-plan Set (`retirelegacy`).
4. Yes - `scope_paths` in `.aw/records/meta/57gus-has81.jsonl` declares all 5 modified files.
5. No - localized, easily reversible internal parsing refactor protected by unit/integration tests and corpus-wide `aw ipd lint --all`.

- Selected tier: `standard`

AW-TIER: standard

### Step R1

- Checked: `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md`; `.aw/records/meta/57gus-has81.jsonl`; `.aw/records/backlog/graduated/20261124-retirelegacy-01-67nes-xiw49-ipd-lint-history-line-re-survives-as-the-non-regex.backlog.md`; `.aw/records/plans/executed/20261109-metastore-246-13cuh-mam42-delete-the-ipd-module-metadata-regex-literals.ipd.md`; `.aw/records/specs/implemented/20260925-metastore-01-45xew-rij49-artifact-metadata-store.spec.md`; `agent_workflows/artifact_meta.py` (`_HISTORY_RECORD_RE` `L3940`, `_history_block` `L4108-L4152`, `history_section_lines` `L4380-L4396`, `history_record_date` `L4399-L4409`, `is_history_record` `L4412-L4415`, `read_text` `L6635-L6679`); `agent_workflows/check_engine.py` (`_has_matching_history_line` `L4088-L4106`, `_has_matching_history_row` `L4237-L4259`); `agent_workflows/ipd_lint.py` (`_history_line_status_token` `L365-L382`, `_LegacyHistoryLineMatcher` `L385-L405`, `_HISTORY_LINE_RE` `L407`, `check_checkpoint` `L2603-L2628`, `_newest_executed_history` `L2670-L2710`); `tests/test_history_order.py` (`L525-L557`); `tests/test_artifact_meta_legacy.py`; existence of all 7 targeted test modules; `git grep` for `_HISTORY_LINE_RE`, `_LegacyHistoryLineMatcher`, `_history_line_status_token`, and `_has_matching_history_line` outside `.aw/`; baseline `aw ipd lint --all --agent` (`exit: 0`, `error: 0`, `warning: 0`); and direct Python probes of `artifact_meta.read_text` vs. `artifact_meta.history_section_lines` on fenced `## Workflow history` inputs.
- Found `PR-001`: `_history_block` inside `artifact_meta.read_text` calls `_HISTORY_HEADING_RE.search(text)` directly and is NOT fence-aware, contradicting `## Project conventions discovered` (`L79`) and breaking `E-02` step 3 (`L46`) on fenced `## Workflow history` blocks; replaced with fence-aware `artifact_meta.history_section_lines(text)` and swept all plan references.
- Found `PR-003`: `## Goal` (`L12`) cited backlog `67nes-xiw49` at `.aw/records/backlog/open/...` (already moved to `graduated/`). Fixed in place.

### Step R2

- Checked: `E-01`..`E-04` to `V-01`..`V-04` 1:1 bijection; `scope_paths` alignment across all 5 declared files; `item_dependencies: none` (sole plan in Set `retirelegacy`); concrete pasted evidence and runtime reachability; synchronized Mermaid `flowchart TD` (Technical Writing Standard Requirement 12); `## Approval and execution gate` execution contract (human approval gate, scope fence with `--scope-reason`/`--scope-ack` and no STOP-on-scope, hard-MUST output-pasting honesty rule, path-scoped `aw commit 57gus-has81` with never-push/never-tag, and conditional managed-runner vs. standalone `aw ipd begin`/`aw ipd finalize` ownership); absence of disguised prose preconditions (`IPD-Q502`); and Check R2 re-derivation convention.
- Found `PR-002`: `E-03` step 4 (`L58`) adds `not hasattr(ipd_lint, "_HISTORY_LINE_RE")` and `not hasattr(ipd_lint, "_LegacyHistoryLineMatcher")` to `tests/test_history_order.py`, making `E-04` step 1 (`L66`) and `V-04` (`L185`)'s demand that `git grep ... -- agent_workflows/ tests/ docs/ tools/` exit `1` with zero matches self-contradictory and unsatisfiable. Fixed in place (`D-2`).
- Found `PR-004`: `E-04` step 6 (`L71`) and `V-04` (`L185`) demanded globally clean `git status --short` after committing only the five `scope_paths`. Narrowed to `git show --stat --oneline -1` plus empty scoped `git status --short -- <five scope_paths>` and added execution-time re-derivation wording across `V-01`..`V-04` (`D-3`).

### Step R3

- Checked (full form, `standard` tier):
  - Input validation and parsing safety: `history_record_status_token` uses pure linear string splitting with explicit ASCII digit validation (`.isascii()` and `.isdigit()`, rejecting fullwidth Unicode digits) and no regex literal (zero ReDoS risk); `_has_matching_history_row` rejects empty/whitespace `status` early instead of matching blank `row.get("to")`; fence-aware `history_section_lines` (`PR-001`) prevents fenced example code from forging a `## Workflow history` transition in `_has_matching_history_line`.
  - Secrets, commands, and commit safety: no external commands, network calls, or secrets introduced; `E-04` runs `aw sanitize --agent` and commits only the five declared `scope_paths` via `aw commit 57gus-has81`.
- Zero unfixed security or privacy defects.

### Step R4

- Checked: Engineering rubric items A, C, D, E, F, right-sizing/conceptual density, and spec/documentation sync.
- (A) Correctness and data integrity: fixing `PR-001` ensures `_has_matching_history_line` matches the exact fence-aware semantics of `ipd_lint.parse(text).history_lines` (`artifact_meta.history_section_lines`) on both real and fenced-only documents; `history_record_status_token` matches every existing caller's `.rstrip(":").lower()` normalization while cleanly returning `None` on empty/colon-only tokens; early return on empty `want` prevents false matches on blank `to` fields in `_has_matching_history_row`.
- (C) Architecture and operability: consolidates legacy history status-token parsing into `artifact_meta.py` (per spec `45xew-rij49` C5), preserves lazy `artifact_meta` imports inside function bodies in `check_engine.py` and `ipd_lint.py`, and deletes the dead `_LegacyHistoryLineMatcher` / `_HISTORY_LINE_RE` shim completely.
- (D) Anti-regression and domain invariants: preserves structured `transition` and `create` checks in `_has_matching_history_row`, `_HISTORY_ATTRIB_RE` in `ipd_lint._newest_executed_history`, and existing `test_history_order.py` assertions.
- (E) Testing and verification: behavioral unit and regression tests across all 7 relevant test modules, corpus-wide `aw ipd lint --all`, bare `python3 -m pytest`, and non-contradictory zero-reference grep audit (`PR-002`).
- (F) KISS and right-sizing: 4 clean, single-concern `E-*` items across 5 `scope_paths`; no split warranted.
- Spec/documentation sync: verified truthful (spec `45xew-rij49` C5 already designates `artifact_meta.py` as single history grammar owner; internal shim retirement changes no CLI or record format).

### Step S5

- Checked: `## Open questions` (`None.`), `## Deferred / out of scope` (all three items carry `- Carrier-Declined:`), and all four findings (`PR-001`..`PR-004`).
- All four findings have `Overall: Low` Remediation Risk and were fixed directly from authoritative repository evidence. Recorded three reversible reviewer decisions (`D-1`, `D-2`, `D-3`) below. Zero open blocking or non-blocking questions remain, and `{"questions": []}` was written to `.aw/state/lane-submissions/run-20261210T094421Z-4180421/03-57gus-has81/attempt-1/outcomes/03-57gus-has81.json`.

### Pass 2

- Re-read the complete revised `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md` after applying fixes for `PR-001` through `PR-004`, catching and fixing one remaining stale `artifact_meta.read_text` reference at `L142` (`## Deferred / out of scope`).
- Verified structural preservation (no front-matter, H2 order, `E-*`/`V-*` IDs, checkboxes, or `Execution state` values altered), synchronized Mermaid `flowchart TD`, and clean `aw ipd lint --phase review-finalize --agent` disposition. No additional pass is needed.

AW-REVIEW: DONE

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| PR-001 | BLOCKER | IN-SCOPE | Check R1 References / Check R4-A Correctness | `agent_workflows/artifact_meta.py:4150,4380-4396`; `tests/test_history_order.py:525-556`; `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md:42,79,108,131,142,175` | `E-02` step 2 routed `check_engine._has_matching_history_line` through `artifact_meta.read_text(text).history_events` claiming `_history_block` is fence-aware. In fact, `_history_block` runs `_HISTORY_HEADING_RE.search(text)` without fence tracking, matching fenced `## Workflow history` examples (returning `True` on a fenced-only document and missing the real section on `test_history_order.py:525-542`), directly breaking `E-02` step 3. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `E-02` step 2 to extract unfenced lines via fence-aware `artifact_meta.history_section_lines(text)` and delegate `[{"line": line_text} for _lineno, line_text in _meta.history_section_lines(text)]` to `_has_matching_history_row`, and swept `## Project conventions discovered`, Mermaid diagram, `## Proposed changes`, `## Deferred / out of scope`, and `V-02` (`D-1`). Recommendation strength: very strong. |
| PR-002 | BLOCKER | IN-SCOPE | Check R2 Executability (self-contradictory gate) | `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md:58,66,154,185` | `E-03` step 4 adds `not hasattr(ipd_lint, "_HISTORY_LINE_RE")` and `not hasattr(ipd_lint, "_LegacyHistoryLineMatcher")` to `tests/test_history_order.py`, while `E-04` step 1 and `V-04` demanded `git grep -n "_HISTORY_LINE_RE\|_LegacyHistoryLineMatcher\|_history_line_status_token" -- agent_workflows/ tests/ docs/ tools/` exit `1` with zero matches across `tests/`, making `E-04`/`V-04` mathematically unsatisfiable. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Split the grep audit in `E-04` step 1, `## Proposed changes`, `## Required tests / validation`, and `V-04` into `git grep ... -- agent_workflows/ docs/ tools/` (must exit `1` with zero matches) plus `git grep ... -- tests/` (must match only the negative `not hasattr(ipd_lint, ...)` assertions in `tests/test_history_order.py`) (`D-2`). Recommendation strength: very strong. |
| PR-003 | MEDIUM | IN-SCOPE | Check R1 References / Check P Proofreading | `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md:12`; `.aw/records/backlog/graduated/20261124-retirelegacy-01-67nes-xiw49-ipd-lint-history-line-re-survives-as-the-non-regex.backlog.md` | `## Goal` cited backlog item `67nes-xiw49` at `.aw/records/backlog/open/...`, which no longer exists on disk because `67nes-xiw49` graduated to `.aw/records/backlog/graduated/...`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to reference `.aw/records/backlog/graduated/20261124-retirelegacy-01-67nes-xiw49-ipd-lint-history-line-re-survives-as-the-non-regex.backlog.md`. Recommendation strength: very strong. |
| PR-004 | MEDIUM | IN-SCOPE | Check R2 Executability / Shared-checkout safety & re-derivation convention | `.aw/records/plans/pending/20261210-retirelegacy-01-57gus-has81-retire-ipd-lint-history-line-re-shim-and-route-history-statu.ipd.md:71,170-185`; `.aw/system/workflows/plan-review/steps/r2-executability.md:67`; `AGENTS.md` | `E-04` step 6 and `V-04` demanded globally clean `git status --short` immediately after committing only the five `scope_paths`, which fails while the IPD file holds unsaved execution updates or in a shared checkout. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Narrowed `E-04` step 6 and `V-04` to verify `git show --stat --oneline -1` and empty `git status --short -- agent_workflows/artifact_meta.py agent_workflows/check_engine.py agent_workflows/ipd_lint.py tests/test_artifact_meta_legacy.py tests/test_history_order.py`, and added execution-time re-derivation wording across `V-01`..`V-04` (`D-3`). Recommendation strength: very strong. |

### Decisions

| ID | Question | Chosen | Alternatives considered | Basis | Reversible |
| --- | --- | --- | --- | --- | --- |
| D-1 | Which `artifact_meta` reader should `check_engine._has_matching_history_line` use to extract unfenced `## Workflow history` lines? | Use `artifact_meta.history_section_lines(text)` and pass `[{"line": line_text} for _lineno, line_text in _meta.history_section_lines(text)]` to `_has_matching_history_row`. | Use `artifact_meta.read_text(text).history_events` (rejected: `_history_block` is not fence-aware and breaks `E-02` step 3 on fenced `## Workflow history` blocks) or widen scope to rewrite `_history_block` (rejected: out of scope for `67nes-xiw49` and affects all legacy artifact readers). | `agent_workflows/artifact_meta.py:4150,4380-4396`; `tests/test_history_order.py:525-556`. | yes |
| D-2 | How should `E-04` step 1 and `V-04` verify zero surviving shim references while `E-03` step 4 asserts `not hasattr(ipd_lint, ...)` in `tests/test_history_order.py`? | Require `git grep ... -- agent_workflows/ docs/ tools/` to exit `1` (zero matches) and `git grep ... -- tests/` to match only the negative `not hasattr(ipd_lint, ...)` assertions in `tests/test_history_order.py`. | Drop the negative `not hasattr` test or obfuscate attribute names in tests (rejected: obscures the behavioral retirement test and invites brittle string-concatenation tricks). | `57gus-has81` `E-03` step 4 (`L58`), `E-04` step 1 (`L66`), `V-04` (`L185`). | yes |
| D-3 | How should `E-04` step 6 and `V-04` verify post-commit cleanliness after committing only the five declared `scope_paths` via `aw commit 57gus-has81`? | Verify `git show --stat --oneline -1` lists only the five declared `scope_paths` and `git status --short -- <five scope_paths>` is empty, without requiring global `git status --short` cleanliness. | Keep global `git status --short` cleanliness check (rejected: fails whenever the in-progress IPD file has ticked `E-*`/`V-*` updates before `aw ipd finalize` or when a shared checkout has un-owned edits). | `57gus-has81` `E-04` (`L71`), `V-04` (`L185`), `## Approval and execution gate` (`L202`), and `AGENTS.md` shared-checkout rules. | yes |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: none (0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 57gus-has81 --by-human`)
