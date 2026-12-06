---
id: 38mas-yip75
status: to-review
---
<!-- aw-managed: metadata lives in .aw/records/meta/38mas-yip75.jsonl; use `aw show 38mas-yip75`; agents read .aw/AGENT_QUICKSTART.md -->
# IPD: Collect and resolve v2 open questions in runner preflight

> Write and proofread this plan per the technical writing standard, `.aw/system/workflows/technical-writing/technical-writing.md` (`.agents/workflows/technical-writing/technical-writing.md` in a legacy-layout install), including requirement 12 (diagrams).

## Goal

Make the runners (`aw oc run`, `aw agy run`, and any host that uses `runner_shared.run_queue_core`, such as `aw kiro run`) ask and record structured `v2` open questions (spec `95cah-bic45` R-06). Before the queue starts, the runner's preflight step asks the human the open questions of every queued artifact. Today `runner_shared.collect_preflight_questions` reads only Markdown `## Open questions` sections, and `runner_shared.record_oq_answer` writes the answer back by rewriting the Markdown block. After this child, preflight collects `v2` questions from the SQLite `open_questions` table (child `93gim-xeb44`) and loads each payload from the artifact's metadata log; it shows them through the box renderer (child `41yev-hew25`); and it records each answer as an `oq_resolve` event (child `95dor-gud91`) with `"No reason was given."` when the human gives no reason. Legacy Markdown questions keep the existing path.

## Detailed Implementation Checklist (TODO)

Execution-state rule: mark an `E-*` item complete only after performing the action. That mark is not validation. Right-sizing rule: write for a modest executor that cannot hold much in its head. Each E-item is one step (one concern, about one file, executable in one focused pass) and its V-item names each unit it covers with its own check; a plan stays at about 5 E-items and 8 work Scope-Paths, else split it into more child plans (guidance, `IPD-Z603`). Accepted execution states: blocked, failed, pending, performed; terminal gate demands 'performed'.

### Task group 1: Collection

- [ ] E-01 Extend `runner_shared.PreflightQuestion` and `runner_shared.collect_preflight_questions` to collect `v2` questions (`95cah-bic45` R-06).
  - Depends on: none
  - Expected outcome:
    - `PreflightQuestion` gains `format: str = "legacy"`, `payload: Mapping[str, Any] | None = None`, and `set_id: str = ""` with defaults, so every existing constructor call keeps working.
    - For each queued artifact, `collect_preflight_questions` reads `artifact_meta.open_question_rows(artifact_id=<id>, status="open", fmt="v2")` and, for each row, loads the payload with `open_questions.load_question`. It builds a `PreflightQuestion` with `format="v2"`, `oq_id=<qid>`, `heading` from the first line of `subject_and_purpose`, `blocking` from the payload, `line=0`, `artifact_hash` set to the SHA-256 of the metadata log, `detail=""`, and the payload.
    - Legacy entries are still collected from Markdown as today, but a legacy entry whose `qid` also has a `v2` row is skipped, matching the table rule.
    - `--blocking-only` filters both formats. When the cache cannot be read, the function falls back to replaying the artifact's log through `artifact_meta` and never raises.
  - Execution state: pending

### Task group 2: Display and recording

- [ ] E-02 Show preflight groups through the box renderer and carry the `v2` payload into the group records (`95cah-bic45` R-05, R-06).
  - Depends on: E-01
  - Expected outcome:
    - The preflight block in `runner_shared` that builds `q_records` passes, for a `v2` question, the payload fields the renderer needs (`subject_and_purpose`, `evidence`, `options`, `recommendation`, `uncertainty`, `set_id`) and uses `question_schema.question_fingerprint_v2` (child `26mew-ziv99`) for the fingerprint, so identical `v2` questions across artifacts group together.
    - The prompt is `question_render.render_question_box(...)` with `Question <k> of <n>`, followed by `render_answer_hint(...)` and `Answer: `. A legacy question is converted with `question_schema.normalize_v1_question` before rendering, so both formats show the same layout.
    - For a `v2` `choice` question, an option number typed by the human is recorded as that option's label in `answer`; any other text is recorded as free text.
  - Execution state: pending
- [ ] E-03 Make `runner_shared.record_oq_answer` write `oq_resolve` for `v2` questions at both call sites (preflight and the resume path that applies `aw runs answer` replies) (`95cah-bic45` R-06).
  - Depends on: E-02
  - Expected outcome:
    - `record_oq_answer` gains `fmt: str = "legacy"`, `reason: str = ""`, and `artifact_id: str = ""`. For `fmt == "v2"` it checks `expected_hash` against the current metadata log hash (refusing on mismatch, as the Markdown path does), then calls `open_questions.resolve_question(..., answer=answer, reason=reason, resolved_by="user", resolution_source="runner")`, which records `"No reason was given."` when `reason` is empty. It returns `False` and writes nothing when the question is no longer `open`.
    - For `fmt == "legacy"` the existing Markdown rewrite is unchanged.
    - Both call sites pass `fmt`, `artifact_id`, and the log path for a `v2` question, and add the log path (not the `.md` path) to the path-scoped commit list, so the preflight commit and the resume commit contain only the logs they changed.
    - The resume path reads `format` from the parked question record (written by the preflight sweep when it parks an unanswered `v2` question) and defaults to `legacy` for records written before this child.
  - Execution state: pending
- [ ] E-04 Add behavioral tests in `tests/test_question_preflight.py`, `tests/test_question_resume.py`, and a new `tests/test_open_questions_runner_hosts.py` (`95cah-bic45` R-06).
  - Depends on: E-03
  - Expected outcome:
    - Preflight tests build a temporary repository with a queued plan holding two `v2` questions (one blocking) and one legacy question, drive the preflight sweep with a fake TTY stream, and assert: the collected list (format, ids, blocking), the `--blocking-only` filter, the rendered box header, the `oq_resolve` event with `resolution_source: "runner"` and `reason: "No reason was given."`, the unchanged `.md` bytes for the plan, the legacy Markdown rewrite for the legacy question, and a commit containing only the log and the legacy `.md`.
    - A stale-hash test edits the log between collection and recording and asserts `record_oq_answer` returns `False` and writes nothing.
    - Resume tests park an unanswered `v2` preflight question, write an `answers/<qid>.json` reply as `aw runs answer` does, resume, and assert the `oq_resolve` event.
    - `tests/test_open_questions_runner_hosts.py` runs one queue with a `v2` question through `runner_shared.run_queue_core` for each host binding in `agent_workflows/runners/` (`oc`, `agy`, and `kiro`), with the agent subprocess faked so no model is called, and asserts the same `oq_resolve` event on every host.
  - Execution state: pending
- [ ] E-05 Confirm parked unanswered `v2` preflight questions keep their `v2` payload in the run inbox (`95cah-bic45` R-06).
  - Depends on: E-04
  - Expected outcome:
    - When a preflight `v2` question is not answered (timeout, skip, or non-interactive run), the record the sweep parks in `<run_dir>/questions/` is a valid `aw.question/v2` record (child `41vow-paz55`) carrying the payload, `format: "v2"`, the `artifact_id`, and the log hash, so `aw runs answer` and `answers.md` show the same box and the resume path in E-03 can record it.
    - A test in `tests/test_question_preflight.py` runs a non-interactive preflight and asserts the parked record validates through `question_schema.validate_question_v2(scope="run")`.
  - Execution state: pending

## Project conventions discovered (Step 0)

- `runner_shared.collect_preflight_questions(repo, queue, *, blocking_only=False)` reads each queued artifact's text, parses it with `ipd_lint.parse`, and returns `PreflightQuestion` tuples for `Status: open` entries, with `artifact_hash` from `runner_shared.sha256_file`.
- `runner_shared.PreflightQuestion` is a `NamedTuple` whose last field (`detail`) already has a default.
- `runner_shared.record_oq_answer(repo, path, oq_id, *, answer, who, channel, date, expected_hash=None, artifact_hash=None)` refuses on a hash mismatch and rewrites one Markdown block. It is called from the preflight sweep and from the resume path that applies answers parked in a run.
- The preflight sweep builds `q_records` with `question_fingerprint(q.heading, ())`, groups them with `question_inbox.group_questions`, prompts with `prompt_for_free_text`, and commits changed paths with `git_commit_helper.offer_commit`.
- `runners/oc.py`, `runners/agy.py`, and `runners/kiro.py` all call `runner_shared.run_queue_core`. `tests/test_question_preflight.py::test_host_flag_parity` checks the preflight flags on `oc` and `agy`.
- Cite code by SYMBOL (`module.function`) or by a quoted content string, with a line number only appended to one of those and never alone: an offset expires before this plan executes (advisory `IPD-C801`).

## Findings

| # | Finding | Consequence for this plan |
|---|---|---|
| F-1 | All host runners share `run_queue_core`, so preflight code exists once. | One change covers every host; the host test proves it per binding. |
| F-2 | A `v2` answer changes the metadata log, not the `.md` file. | The stale-check hash and the commit path list must use the log. |
| F-3 | Parked preflight questions are answered later through the resume path. | That path must carry `format` and use the same `v2` recording. |

## Proposed changes (ordered, validatable)

```mermaid
sequenceDiagram
    participant Run as run_queue_core (oc, agy, kiro)
    participant Col as collect_preflight_questions
    participant DB as open_question_rows (index.db)
    participant Log as meta/<id>.jsonl
    participant Box as question_render
    participant Rec as record_oq_answer
    Run->>Col: queue
    Col->>DB: open v2 rows per artifact
    Col->>Log: load_question (payload)
    Col-->>Run: PreflightQuestion (v2 and legacy)
    Run->>Box: render_question_box + hint
    Box-->>Run: answer text
    Run->>Rec: fmt=v2, expected log hash
    Rec->>Log: open_questions.resolve_question (oq_resolve, source runner)
    Run->>Run: offer_commit(log paths only)
```

1. Collect `v2` questions (E-01).
2. Render them through the box and group by `v2` fingerprint (E-02).
3. Record answers as `oq_resolve` at both call sites (E-03).
4. Add preflight, resume, and per-host tests (E-04).
5. Keep parked `v2` preflight questions valid in the run inbox (E-05).

## Deferred / out of scope (with reason)

- Treating a clarification request typed at the prompt as a re-ask is tracked by backlog `14maq-vav20`; spec `95cah-bic45` R-05 requires only that the hint invites one.
  - Carrier-Declined: spec `95cah-bic45` R-05 requires the hint line only; the re-ask loop is backlog `14maq-vav20`.

## Scope check

- Over-scope: none.
- Under-scope: none. Both runner functions named by spec `95cah-bic45` R-06 and every host that shares the runner layer are covered.

## Required tests / validation

- `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py tests/test_open_questions_runner_hosts.py`
- `python3 -m mypy agent_workflows/runner_shared.py`
- `python3 -m pytest` (core tier)

## Spec / documentation sync

N/A. This child implements spec `95cah-bic45` R-06 (runner part) as written.

## Open questions

### OQ-01: Which hash guards a stale v2 answer?

- Blocking: no
- Status: resolved
- Owner: plan author
- Resolution or deferral rationale: The SHA-256 of the artifact's metadata log, because a `v2` answer changes only the log. An unrelated append (for example a status transition) also changes the hash and refuses the answer; this matches the Markdown path, which refuses on any edit, and the human can re-answer with `aw oq resolve`. RESOLVED 2026-12-06 by evidence: `runner_shared.record_oq_answer` (refuses when `sha256_file` differs from `expected_hash`).

## Validation and cross-check (verify before reporting done)

Validation-state rule: inspect evidence in a separate pass. Do not mark a `V-*` item complete from memory or from the matching execution checkmark. Accepted validation results: blocked, failed, pass, pending; terminal gate demands 'pass'. Runtime-demonstration reachability rule: for each `V-*` item demanding the software be observed acting (such as a run, a dispatch, or a transition)—as distinct from items demanding a diff, a file's content, or a test result, which are reachable by construction—name the code path that produces the observation or the sibling `E-*` that creates it, else the demand is UNDER-SCOPE.

- [ ] V-01 validates E-01
  - Required evidence: Covers `95cah-bic45` AC-05 (preflight collection). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing passing tests that `collect_preflight_questions` returns both `v2` questions and the legacy one with the correct `format`, `oq_id`, and `blocking`; that `--blocking-only` keeps only the blocking ones; that a legacy entry sharing a `qid` with a `v2` row is skipped; and that a missing cache falls back to log replay.
  - Observed evidence:
  - Result: pending
- [ ] V-02 validates E-02
  - Required evidence: Covers `95cah-bic45` AC-05 (preflight display). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing passing tests that the preflight prompt for a `v2` question and for a legacy question both contain the box header `Question 1 of` and `QID:`, the hint, and `Answer: `; that two identical `v2` questions on two artifacts form one group; and that typing `1` on a `choice` question records the first option's label as the answer.
  - Observed evidence:
  - Result: pending
- [ ] V-03 validates E-03
  - Required evidence: Covers `95cah-bic45` AC-05 (answer persistence and `"No reason was given."`). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py tests/test_question_resume.py` output showing passing tests that a preflight answer appends one `oq_resolve` with `resolution_source: "runner"` and `reason: "No reason was given."`; that the plan's `.md` bytes are unchanged; that the legacy question is rewritten in Markdown as before; that the commit contains only the log and the legacy `.md`; that a stale log hash makes `record_oq_answer` return `False` with no write; and that the resume path records a parked `v2` answer as `oq_resolve`.
  - Observed evidence:
  - Result: pending
- [ ] V-04 validates E-04
  - Required evidence: Covers `95cah-bic45` AC-05 (shipped hosts). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_open_questions_runner_hosts.py` output showing one passing test per host binding (`oc`, `agy`, `kiro`), each asserting the same `oq_resolve` event, with no model process started.
  - Observed evidence:
  - Result: pending
- [ ] V-05 validates E-05
  - Required evidence: Covers `95cah-bic45` AC-05 (parked `v2` preflight questions). Paste the actual `python3 -m pytest -o addopts="" -q tests/test_question_preflight.py` output showing a passing test that a non-interactive preflight parks the `v2` question as a record that `question_schema.validate_question_v2(scope="run")` accepts, with `format: "v2"` and the log hash. Also paste the Required tests pytest output with its `N passed` line naming the collection (E-01), display (E-02), recording (E-03), and host (E-04) tests, `python3 -m mypy agent_workflows/runner_shared.py` exiting 0, and the core-tier `python3 -m pytest` summary line.
  - Observed evidence:
  - Result: pending

## Approval and execution gate

- Size assessment: standard
- Cohesion rationale: not required

Execute only after human approval and after children `95dor-gud91`, `93gim-xeb44`, and `41yev-hew25` reach `executed` (`item_dependencies: executed:95dor-gud91, executed:93gim-xeb44, executed:41yev-hew25`). Scope fence (declared in `.aw/records/meta/38mas-yip75.jsonl`): `agent_workflows/runner_shared.py`, `tests/test_question_preflight.py`, `tests/test_question_resume.py`, `tests/test_open_questions_runner_hosts.py`; justify any edit outside these paths with `--scope-reason` at finalize. Hard-MUST honesty rule: paste the actual command output for every test and type-check claimed in the `V-*` items; never claim success you did not run. Commit only scoped changes with `aw commit 38mas-yip75 -- <paths>`. Do not push. Under a managed runner lane, leave lifecycle finalization to the runner after recording evidence and committing; outside a managed runner lane, finalize only through `aw ipd finalize 38mas-yip75 --actor <agent/model> --message <summary> --apply` after every validation item passes.
