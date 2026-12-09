---
subject: 96yeb-box15
subject_type: ipd
---
<!-- aw-managed: review metadata lives in .aw/records/meta/96yeb-box15.jsonl; use `aw show 96yeb-box15`; agents read .aw/AGENT_QUICKSTART.md -->
# Review findings: ipd 96yeb-box15

## Subject-Path

.aw/records/plans/pending/20261209-runsanswer-01-96yeb-box15-fix-off-by-one-choice-indexing-in-aw-runs-answer.ipd.md

## Round 1

Pre-execution plan review conducted 2026-12-09 at `standard` tier against the current repository state. Structural preflight `aw ipd lint --phase author --agent` passed (exit 0, `outcome: clean`, 0 findings). All cited code, tests, docs, specs, and records (`agent_workflows/run_cli.py`, `agent_workflows/cli.py`, `agent_workflows/question_inbox.py`, `agent_workflows/runner_shared.py`, `agent_workflows/notify/telegram.py`, `agent_workflows/notify/core.py`, `agent_workflows/command_surface.py`, `tests/test_runs_answer.py`, `docs/cli-output-contract.md`, spec `21bis-mex58`, backlog item `69toq-vaf16`, and executed plan `80pih-beh89`) were verified directly from repository files and narrow read-only checks. Four findings (`PR-001` through `PR-004`: 1 `MEDIUM`, 3 `LOW`) were identified and fixed in place. Post-revision `aw ipd lint --phase review-finalize --agent` passed cleanly (exit 0, 0 findings). Zero open blocking questions remain.

### Proofreading

#### Changes

| Location | Old text summary | New text summary | Reason |
|---|---|---|---|
| `## Goal` | Described backlog item `69toq-vaf16` as "open backlog item `69toq-vaf16`" | Describes it as "graduated backlog item `69toq-vaf16`" | Check P factual accuracy (`PR-003`) |
| `E-01`, `E-02`, `E-03` | Packed multiple actions and outcomes into long multi-clause sentences; cited `_runs_answer_mode` without naming `agent_workflows/cli.py::_build_parser_impl` | Split `E-01` and `E-03` into concise complete sentences while preserving all obligations; qualified `agent_workflows/cli.py::_build_parser_impl` | Check P Requirement 2 clarity and Section 11.1 citation accuracy (`PR-004`) |
| `## Project conventions discovered (Step 0)`, `## Findings` row 3, `## Proposed changes` item 2, `OQ-01`, `OQ-02` | Cited bare `agent_workflows/runner_shared.py`, `agent_workflows/cli.py`, and short module names in `OQ-01`/`OQ-02`; attributed detailed exit-code routing only to `docs/cli-output-contract.md` and `agent_workflows/cli.py`; cited nonexistent `answers/rejections.jsonl` in `OQ-02` | Qualified `agent_workflows/runner_shared.py::drain_parked_questions`, `agent_workflows/cli.py::_build_parser_impl`, and `agent_workflows/run_cli.py::_run_answer`; standardized repo-relative symbol paths; corrected `answers/rejections.jsonl` to `answers/<qid>.rejected.jsonl` | Check R1 path/symbol citation accuracy (`PR-002`, `PR-004`) |
| `## Proposed changes` item 3, point 3 | Specified `"--choice", "2"` on `qid_choice2` without `--json`, leaving happy-path `--choice` in `--json` mode unspecified relative to `E-03` clause (a) | Specified `"--choice", "2", "--json"` on `qid_choice2` asserting exit `0`, JSON `answer.status == "recorded"`, and on-disk `"answer": "B"` and `"choice": 1` | Check R2/R4 alignment between `E-03` and step-by-step test instructions (`PR-001`) |

#### Issues

| ID | Location | Ambiguity | Information needed | Recommended answer | Recommendation strength |
|---|---|---|---|---|---|
| (none) | | | | | |

### Step T

- Checked: `.aw/records/meta/96yeb-box15.jsonl` (`plan_role: child`, `order: 1`, `set: runsanswer`, `from_backlog: 69toq-vaf16`, `blocks_release: next`, `item_dependencies: none`, `work_kind: bug`, 4 `scope_paths`), plan file (4 `E-*` items across 4 task groups, 4 `V-*` items, 2 resolved non-blocking open questions).

1. Yes - changes the public CLI behavior of `aw runs answer --choice N` from 0-based passthrough to 1-based option indexing and changes CLI human and `--agent`/`--json` out-of-range refusal messages.
2. No - touches `agent_workflows/run_cli.py`, `agent_workflows/cli.py`, `agent_workflows/question_inbox.py`, and `tests/test_runs_answer.py`; does not touch private data sanitization, commits, worktree isolation, merges to main, or sandbox code.
3. No - focused 4-item bugfix plan across 4 task groups in 3 production modules and 1 test file.
4. Yes - `scope_paths` in `.aw/records/meta/96yeb-box15.jsonl` lists `agent_workflows/run_cli.py`, `agent_workflows/cli.py`, `agent_workflows/question_inbox.py`, and `tests/test_runs_answer.py`.
5. Yes - a mistake in option indexing or exit-code handling would deliver the wrong human decision to a resumed worker or break CLI/agent callers relying on `aw runs answer`.

Tier: `standard`.

### Step R1

- Checked: `agent_workflows/run_cli.py` imports (`L38-48`, confirming `re` and `Optional` are already imported), `_emit_answer_record` (`L350-393`), `_run_answer` (`L396-542` non-interactive/write branches and `L678-885` interactive branch confirming `selected_choice = val_int - 1` at `L821`); `agent_workflows/cli.py::_build_parser_impl` (`L2001`, `_p_runs_answer` `L4707-4761`, `_runs_answer_mode` `L4855-4866`, `help="Option number to select."` at `L4865`, epilog `--choice 1` at `L4727`); `agent_workflows/question_inbox.py` (`GroupAnswerResult` `L857-896`, `_record_rejection` `L1368-1409` writing `answers/<qid>.rejected.jsonl` at `L1383`, `write_answer` `L1437-1660` validating `0 <= choice < len(opt_labels)` and emitting `choice index {choice} outside options (count: {len(opt_labels)})` at `L1523-1524`, `write_group_answer` `L2478-2568`, `ingest_answers_file` `L2871-2930` with `selected_choice = val_int - 1` at `L2930`); `agent_workflows/runner_shared.py::drain_parked_questions` (`L32608`, `L32827` `selected_choice = val_int - 1`); `agent_workflows/notify/telegram.py` (`L459`, `L491`, `L532`) and `agent_workflows/notify/core.py::apply_inbound` (`L392`, `L450`, `L459`); `agent_workflows/command_surface.py` (`L1504-1513`, `runs answer` exit contract `(0, 1, 2)`); `docs/cli-output-contract.md` (`L201`); spec `21bis-mex58` (`R9.2` `L456-469`, `R9.5` `L481-494`); backlog `69toq-vaf16` (`status: graduated`); executed plan `80pih-beh89` (`L263`, `L370`); repo-wide grep for `--choice`, `write_answer`, `write_group_answer`, `choice index`, and `runs answer`; all 6 test functions in `tests/test_runs_answer.py` (`L146`, `L290`, `L359`, `L594`, `L791`, `L926`) and existence of targeted test files (`test_question_inbox.py`, `test_question_drain.py`, `test_question_resume.py`, `test_notify_*.py`) and `conftest.py`. Found and fixed `PR-002`, `PR-003`, and `PR-004`.

### Step R2

- Checked: E/V 1:1 bijection (`E-01..E-04` <-> `V-01..V-04`), `scope_paths` exact match with `.aw/records/meta/96yeb-box15.jsonl`, `item_dependencies: none`, concrete non-tautological evidence in `V-01..V-04`, no hardcoded mutable record counts or collected test counts, complete execution contract in `## Approval and execution gate` (resolved open questions, declaration-only scope fence with finalize reconciliation, pasted-output honesty rule, `aw commit` discipline and never-push, conditional runner/standalone lifecycle transition without manual `git mv`), Technical Writing Standard Requirement 12 Mermaid flowchart alignment with `_run_answer` branches and exit codes, and absence of disguised prose preconditions (`IPD-Q502`). Aligned `## Proposed changes` item 3 point 3 with `E-03` clause (a) (`PR-001`).

### Step R3

- Checked: `_run_answer` continues passing all writes through `question_inbox.write_answer` and `question_inbox.write_group_answer` (preserving `QID_RE` traversal protection, `actor="human"` enforcement under `RL-E051`, per-question and group file locks, length/control-character bounds, and atomic writes); `_emit_answer_record` and `_print_human` preserve redaction/sanitization choke points; `_format_cli_choice_reason` matches only the bounded anchored regex `^choice index -?\d+ outside options \(count: (\d+)\)$` on an internal writer string and formats integers only (no injection, no ReDoS, no secret exposure); `aw sanitize --agent` included in `E-04`/`V-04`. Zero security or privacy findings.

### Step R4

- Checked: Engineering rubric A (explicit `choice_flag is not None` check ensures `--choice 0` converts to `-1` instead of falling through as `None`; preserves 0-based `answers/<qid>.json` schema, `write_answer`/`write_group_answer` signatures, `events.jsonl` and `answers/<qid>.rejected.jsonl` logging, per-question locking, first-answer-wins, and `--replace` semantics where out-of-range `--choice --replace` rejects before locking/overwriting), C (reuses existing `question_inbox` writers, `_emit_answer_record`, `_print_human`, and `re`/`Optional` imports with zero new dependencies), D (fixes the sole 1-based/0-based mismatch without disturbing interactive `aw runs answer`, `answers.md` ingestion, interactive drain, Telegram buttons, or exit-2 precedence for malformed/unknown `question_id` and unknown `group_id`), E (covers 1-based single-question and `--group` happy paths, `--replace`, human/`--agent`/`--json` outputs after `PR-001`, out-of-range `0`/`-1`/`3`/`99`, deduplicated group refusal reasons, zero-option questions, and `--help` with zero source-inspection pins per `GUIDING_PRINCIPLES.md` P16), F (KISS, self-documenting `--help` and 1-based CLI error range `1..N` preventing silent wrong-option selection), right-sizing (4 focused E-items across 4 cohesive files, no split needed), and `## Spec / documentation sync` (repo-wide grep confirmed spec `21bis-mex58` R9.5, `docs/`, `README.md`, and `.aw/AGENT_QUICKSTART.md` contain no 0-based `--choice` documentation).

### Step S5

- Checked: Pre-existing open questions `OQ-01` and `OQ-02` are both `Blocking: no`, `Status: resolved`, `Owner: plan author`, state recommendation strengths (`very strong` and `strong`), and are grounded in verified repository source, tests, and `docs/cli-output-contract.md` (with `answers/<qid>.rejected.jsonl` corrected in `OQ-02` via `PR-002`). All four review findings (`PR-001` through `PR-004`) have `Low` overall Remediation Risk and were fixed in place. Zero open or deferred findings remain, zero irreversible autonomous decisions were made, and zero human decisions are required.

### Findings

| ID | Severity | Scope | Area | Evidence | Finding | Remediation Risk | Decision | Resolution |
|---|---|---|---|---|---|---|---|---|
| PR-001 | MEDIUM | IN-SCOPE | Check R2/R4 Test Coverage Alignment | `agent_workflows/run_cli.py:389-393` (`_emit_answer_record`), `tests/test_runs_answer.py:486-528` (`test_runs_answer_non_interactive_and_agent`), plan `E-03` (`L34`) vs `## Proposed changes` item 3, point 3 (`L161`) | `E-03` clause (a) requires behavioral regression tests for single-question `--choice 1` and `--choice 2` across human, `--agent`, and `--json` modes, but `## Proposed changes` item 3 only specified `--choice` happy-path calls in human and `--agent` modes (`qid_free` tests `--answer --json`, and point 3's `"--choice", "2"` check on `qid_choice2` omitted `--json`). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Proposed changes` item 3, point 3 to run `"--choice", "2", "--json"` on `qid_choice2` and assert exit `0`, JSON `answer.status == "recorded"` and `answer.question_id == qid_choice2`, and on-disk `"answer": "B"` and `"choice": 1` (recommendation strength: very strong). |
| PR-002 | LOW | IN-SCOPE | Check R1 Citation Accuracy | `agent_workflows/question_inbox.py:1368-1395` (`_record_rejection`, `L1383`: `answers_dir / f"{qid}.rejected.jsonl"`), plan `## Open questions` `OQ-02` (`L213`) | `OQ-02` cited `answers/rejections.jsonl` for writer rejection audit logging, whereas `agent_workflows/question_inbox.py::_record_rejection` writes per-question files at `answers/<qid>.rejected.jsonl`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Replaced `answers/rejections.jsonl` with `answers/<qid>.rejected.jsonl` in `OQ-02` (recommendation strength: very strong). |
| PR-003 | LOW | IN-SCOPE | Check P Factual Accuracy | `.aw/records/backlog/graduated/20261208-runsanswer-01-69toq-vaf16-fix-runs-answer-choice-off-by-one.backlog.md:3`, `.aw/records/meta/69toq-vaf16.jsonl`, plan `## Goal` (`L12`) | `## Goal` referred to backlog item `69toq-vaf16` as "open backlog item `69toq-vaf16`", whereas `aw show 69toq-vaf16` shows it is already `status: graduated` in `.aw/records/backlog/graduated/`. | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Updated `## Goal` to say "graduated backlog item `69toq-vaf16`" (recommendation strength: very strong). |
| PR-004 | LOW | IN-SCOPE | Check P/R1 Citation Completeness & Writing Clarity | `agent_workflows/cli.py:2001` (`_build_parser_impl`), `agent_workflows/run_cli.py:421-522` (`_run_answer`), `agent_workflows/runner_shared.py:32608,32827` (`drain_parked_questions`), plan `E-01..E-03` (`L20-34`), `## Project conventions` (`L53,L56`), `## Findings` row 3 (`L66`) | Three small citation and technical-writing defects: bare module citations omitted `drain_parked_questions`, `_build_parser_impl`, and `_run_answer`; `OQ-01`/`OQ-02` used inconsistent short module names; and `E-01`/`E-03` bundled multiple actions into long multi-clause sentences (Technical Writing Standard Requirement 2). | C:Low; U:Low; S:Low; F:Low; Overall:Low | FIXED | Qualified all symbol citations (`agent_workflows/runner_shared.py::drain_parked_questions`, `agent_workflows/cli.py::_build_parser_impl`, `agent_workflows/run_cli.py::_run_answer`), standardized repo-relative symbol paths in `OQ-01`/`OQ-02`, and split `E-01` and `E-03` into concise complete sentences while preserving every obligation and structural marker unchanged (recommendation strength: strong). |

### Verdict

- Verdict: `APPROVE WITH REVISIONS APPLIED`
- Readiness: `GO - PENDING HUMAN APPROVAL`
- Review depth: `standard`
- Open questions: all resolved (2 resolved, 0 open, 0 blocking)
- Required next step: human approval (`aw ipd set approved 96yeb-box15 --by-human`)
