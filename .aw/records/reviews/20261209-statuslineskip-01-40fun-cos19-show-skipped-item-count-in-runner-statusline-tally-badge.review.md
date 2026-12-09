---
subject: 40fun-cos19
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/40fun-cos19.jsonl; use `aw show 40fun-cos19`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 40fun-cos19

## Subject-Path

.aw/records/plans/pending/20261209-statuslineskip-01-40fun-cos19-show-skipped-item-count-in-runner-statusline-tally-badge.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, docs, and records (`agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`, `agent_workflows/runner_shared.py`, `agent_workflows/runs_watch.py`, `agent_workflows/term.py`, `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, `tests/test_generic_color_depth.py`, `tests/test_run_progress_count.py`, `tests/test_statusline_behavior.py`, backlog item `12nef-qut86`, and executed plan `45mih-hop53`) were verified directly from repository files and narrow read-only checks. Five findings (`PR-001` through `PR-005`: 1 `HIGH`, 2 `MEDIUM`, 2 `LOW`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Referred to backlog item `12nef-qut86` as "open backlog item `12nef-qut86`" | Describes it as "graduated backlog item `12nef-qut86`" | Check P factual accuracy (`PR-005`) |
| `## Project conventions discovered (Step 0)` | Said `initial_queue_status` initializes `action == "skip"` entries to `"not-run"` for `"draft"` or `"open"` | Cites `NON_TERMINAL_QUEUE_STATUSES` (`"draft"` or `"to-review"`) for `"not-run"` and lists `"open"` under `"reviewed"` | Check R1 code behavior accuracy (`PR-004`) |
| `## Proposed changes` item 1, point 3 | Instructed inserting `items_skipped` positionally after `items_dep_blocked` on `format_statusline_lines` and `format_statusline` and adding `items_dep_blocked`/`items_skipped` on `Statusline.__init__` without keyword-only placement | Specifies keyword-only placement (after `*`) on `format_statusline_lines`, `format_statusline`, and `Statusline.__init__` to preserve positional slots | Check R4 API backward compatibility (`PR-003`) |
| `## Proposed changes` item 3, point 2 | Named non-existent test class `TestStopAndTallyBadges` and instructed adding `assert "skip" not in rendered` to `test_print_final_statusline_excludes_pre_executed_skips_from_progress` | Names `TestBadgeFormatters` and replaces `"skip" not in rendered` (which collides with `run_id="run-skip-test"`) with exact badge plus `"↷"` and `" skip]"` absence checks | Check R1 symbol accuracy (`PR-002`) and Check R2/R4 unsatisfiable assertion fix (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/40fun-cos19.jsonl` (`plan_role: child`, `order: 1`, `set: statuslineskip`, `from_backlog: 12nef-qut86`, `item_dependencies: executed:45mih-hop53`, `work_kind: feature`, 5 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 2 resolved non-blocking open questions).

1. Yes - changes the runner statusline bottom-border tally badge format (adding `· ↷ N skip` / `, N skip` when `skipped > 0`) and expands `render_stream.compute_queue_tally_detailed`'s return arity from a 3-tuple to a 4-tuple.
2. No - touches only terminal statusline rendering modules (`agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`) and three statusline test files; does not touch private data sanitization, commits, worktree isolation, merges to main, or sandbox code.
3. No - focused 4-item plan across 4 task groups in 2 production modules and 3 test files.
4. Yes - `scope_paths` in `.aw/records/meta/40fun-cos19.jsonl` lists `agent_workflows/render_stream.py`, `agent_workflows/statusline_layout.py`, `tests/test_statusline_stop_tally.py`, `tests/test_statusline_v2.py`, and `tests/test_generic_color_depth.py`.
5. No - localized rendering and tally change with all four call sites of `compute_queue_tally_detailed` verified and full backward compatibility preserved for `compute_queue_tally` and `Statusline` callers.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/render_stream.py` (`format_tally_badge` `L1961-2007`, `_DEP_BLOCKED_TALLY_STATUSES` `L2011-2013`, `compute_queue_tally_detailed` `L2016-2054`, `compute_queue_tally` `L2057-2075`, `format_statusline_lines` `L2105-2165`, `format_statusline` `L2218-2275`, `Statusline.__init__` `L2420-2509`, `Statusline.update_tally` `L2574-2579`, `Statusline._render_lines_unlocked` `L2669-2795`, `print_final_statusline` `L2950-3126`); `agent_workflows/statusline_layout.py` (`render_option2_statusline_lines` `L877-946`, bottom border `L1142-1185`); `agent_workflows/runner_shared.py::initial_queue_status` (`L30713-30769`, `NON_TERMINAL_QUEUE_STATUSES` verified via Python); `agent_workflows/runs_watch.py` (`L677`, `statusline.update_tally(cur["items_passed"], cur["items_failed"])`); `agent_workflows/term.py::visible_width("↷") == 1`; all repository call sites via `git grep` (`compute_queue_tally_detailed` has exactly 4 call sites, `format_tally_badge` and `render_option2_statusline_lines` match); `tests/test_statusline_stop_tally.py` (`L21`, `L79`, `L258`, `L388`, `L427-477`), `tests/test_statusline_v2.py` (`L834-873`), `tests/test_generic_color_depth.py` (`L727-740`); existence of `tests/test_run_progress_count.py` and `tests/test_statusline_behavior.py`; backlog `12nef-qut86` (`status: graduated`, matching Desired Outcomes 1-4 and Acceptance Criteria 1-4); executed plan `45mih-hop53` (`status: executed` on `2026-12-04`, commit `5079765c0`, `.aw/system/cutover/` absent). Found and fixed `PR-001`, `PR-002`, `PR-004`, and `PR-005`.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`), `scope_paths` alignment with `.aw/records/meta/40fun-cos19.jsonl`, `item_dependencies: executed:45mih-hop53` (satisfied on `main`), execution contract completeness in `## Approval and execution gate` (resolved open questions, declaration-only scope fence allowing out-of-scope edits with finalize reconciliation, pasted-output honesty rule, `aw commit` discipline and never-push, conditional runner/standalone lifecycle transition without manual `git mv`), Technical Writing Standard Requirement 12 Mermaid flowchart accuracy against `compute_queue_tally_detailed` steps 1-6, no hardcoded mutable record counts or test counts, and absence of disguised prose preconditions (`IPD-Q502`). Fixed unsatisfiable test assertion in `## Proposed changes` item 3 point 2 (`PR-001`).

### Step R3

- Checked: Terminal output only (no credentials, secrets, filesystem mutations, SQL queries, or external calls); pure ASCII fallback (`use_unicode=False`) and ANSI-free plain output (`DEPTH_NONE`) verified by design; `aw sanitize --agent` included in `E-04`/`V-04`. Zero security or privacy findings.

### Step R4

- Checked: Engineering rubric A (checking `initial_status == "executed"` before `action == "skip"` and checking `action == "skip"` before the `not-run` filter prevents both pre-executed inflation and double-counting of `reviewed` skip rows; `compute_queue_tally` preserves its 2-tuple return; `format_tally_badge` leaves output unchanged when `skipped == 0`; fixed positional parameter safety on `format_statusline_lines`, `format_statusline`, and `Statusline.__init__` via `PR-003`), C (reuses `_sgr256`, `_effective_color_depth`, `format_tally_badge`, and `_render_border_pair` with zero new dependencies), D (preserves all existing `ok`/`fail`/`dep` behavior, `compute_queue_tally` 2-tuple contract, and `runs_watch.py` 2-arg `update_tally` compatibility), E (covers Unicode, ASCII, color depths `none`/`16`/`vt100`/`256`, `skipped == 0` vs `skipped > 0`, combined `dep_blocked` + `skipped`, graduated skipped backlog item, unattempted `reviewed` item, pre-executed exclusion, live `Statusline`, `print_final_statusline`, and rectangularity with zero source-inspection pins per `GUIDING_PRINCIPLES.md` P16), F (KISS, honors monochrome/ASCII/color-depth accessibility via `_sgr256`, does not add forbidden `▶ N run` count), right-sizing (4 focused E-items across 5 files, no split needed), and `## Spec / documentation sync` (`git grep` confirmed zero mentions of `format_tally_badge`, `compute_queue_tally_detailed`, or tally badge segments in `docs/` or `.aw/records/specs/`).

### Step S5

- Checked: Pre-existing open questions `OQ-01` and `OQ-02` are both `Blocking: no`, `Status: resolved`, `Owner: plan author`, state recommendation strengths (`very strong` and `strong`), and are grounded in verified repository call-site greps and `render_stream.py`/`runs_watch.py` code inspection. All five review findings (`PR-001` through `PR-005`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | HIGH | IN-SCOPE | Check R2/R4 Unsatisfiable Test Assertion | `tests/test_statusline_stop_tally.py:427-477` (`test_print_final_statusline_excludes_pre_executed_skips_from_progress`, `L466`: `"run_id": "run-skip-test"`), plan `## Proposed changes` item 3, point 2 (`L143`) | Instructed adding `assert "skip" not in rendered` to `test_print_final_statusline_excludes_pre_executed_skips_from_progress`. Because that test sets `"run_id": "run-skip-test"` (rendered on the statusline top border), `"skip" in rendered` is always `True` and the assertion is guaranteed to fail even on a correct implementation. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `"skip" not in rendered` in `## Proposed changes` item 3, point 2 with asserting `"[✓ 1 ok · ✗ 1 fail · ⊘ 1 dep]" in rendered`, `"↷" not in rendered`, and `" skip]" not in rendered` (recommendation strength: very strong). |
| PR-002 | MEDIUM | IN-SCOPE | Check R1 Symbol Citation Accuracy | `tests/test_statusline_stop_tally.py:21` (`class TestBadgeFormatters:`), plan `## Proposed changes` item 3, point 2 (`L132`) | Instructed extending a non-existent class `TestStopAndTallyBadges` in `tests/test_statusline_stop_tally.py`. The actual class is `TestBadgeFormatters`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `TestStopAndTallyBadges` with `TestBadgeFormatters` in `## Proposed changes` item 3, point 2 (recommendation strength: very strong). |
| PR-003 | MEDIUM | IN-SCOPE | Check R4 API Backward Compatibility | `agent_workflows/render_stream.py:2127-2135` (`format_statusline_lines`), `L2240-2248` (`format_statusline`), `L2440-2449` (`Statusline.__init__`), plan `## Proposed changes` item 1, point 3 (`L114-115`) | Instructed adding `items_skipped: int = 0` immediately after `items_dep_blocked: int = 0` on `format_statusline_lines` and `format_statusline` (where `items_dep_blocked` precedes `*` and positional-or-keyword `cwd`, `run_id`, `parked_questions`, `stall_timeout`), which would shift positional parameter slots, and did not specify keyword-only placement on `Statusline.__init__`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Proposed changes` item 1, point 3 to place `items_skipped: int = 0` after `*` on `format_statusline_lines` and `format_statusline`, and to place `items_dep_blocked: int = 0` and `items_skipped: int = 0` after `*` at the end of `Statusline.__init__` (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check R1 Code Behavior Accuracy | `agent_workflows/runner_shared.py:30753-30769` (`initial_queue_status`), plan `## Project conventions discovered (Step 0)` (`L50`) | Claimed `initial_queue_status` initializes `action == "skip"` entries to `"not-run"` for `"open"`, whereas `"open"` is not in `NON_TERMINAL_QUEUE_STATUSES` and returns `"reviewed"`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Project conventions discovered (Step 0)` to cite `NON_TERMINAL_QUEUE_STATUSES` (`"draft"` or `"to-review"`) for `"not-run"` and list `"open"` under `"reviewed"` (recommendation strength: very strong). |
| PR-005 | LOW | IN-SCOPE | Check P Factual Accuracy | `.aw/records/backlog/graduated/20261130-statuslineskip-01-12nef-qut86-statusline-tally-badge-skip-count.backlog.md:3`, `.aw/records/meta/12nef-qut86.jsonl:3`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `12nef-qut86` as "open", whereas `12nef-qut86` is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "graduated backlog item `12nef-qut86`" (recommendation strength: very strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (2 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 40fun-cos19 --by-human`)
